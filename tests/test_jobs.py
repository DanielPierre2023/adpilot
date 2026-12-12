"""Background jobs: registry, tenant scoping, idempotency, retries with backoff,
atomic claims, progress, the cron runner and GET /jobs/{id}."""
from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, jobs, users

    users.invalidate()
    accounts.invalidate()
    saved = dict(jobs._HANDLERS)
    yield jobs
    jobs._HANDLERS.clear()
    jobs._HANDLERS.update(saved)


def test_enqueue_run_and_tenant_scoped_get(env):
    jobs = env
    seen = {}

    @jobs.register("t.echo")
    def echo(ctx):
        from adpilot import request_ctx

        seen["acct"] = request_ctx.get_account()
        ctx.progress(50, "half")
        return {"echo": ctx.payload["x"], "attempt": ctx.attempt}

    j = jobs.enqueue("t.echo", {"x": 7}, "acme")
    assert j["status"] == "queued" and jobs.get(j["id"], "globex") is None
    out = jobs.run_pending(limit=5)
    assert out["succeeded"] == 1
    done = jobs.get(j["id"], "acme")
    assert done["status"] == "succeeded" and done["result"] == {"echo": 7, "attempt": 1}
    assert done["progress"]["pct"] == 100 and seen["acct"] == "acme"   # ran in the job's tenant
    assert "payload" not in jobs.public(done)


def test_unknown_kind_and_large_payload_rejected(env):
    jobs = env
    with pytest.raises(jobs.JobError):
        jobs.enqueue("nope", {}, "acme")
    with pytest.raises(jobs.JobError):
        jobs.register("Bad Kind!")

    @jobs.register("t.x")
    def x(ctx):
        return {}

    with pytest.raises(jobs.JobError):
        jobs.enqueue("t.x", {"blob": "a" * (70 * 1024)}, "acme")


def test_idempotency_key(env):
    jobs = env

    @jobs.register("t.once")
    def once(ctx):
        return {}

    a = jobs.enqueue("t.once", {}, "acme", idempotency_key="k1")
    b = jobs.enqueue("t.once", {}, "acme", idempotency_key="k1")
    c = jobs.enqueue("t.once", {}, "globex", idempotency_key="k1")
    assert a["id"] == b["id"] and c["accountId"] == "globex"


def test_retry_with_backoff_then_fail(env, monkeypatch):
    jobs = env
    clock = [1000.0]
    monkeypatch.setattr(jobs, "_now", lambda: clock[0])

    @jobs.register("t.flaky")
    def flaky(ctx):
        raise RuntimeError("boom")

    j = jobs.enqueue("t.flaky", {}, "acme", max_attempts=2)
    assert jobs.run_pending()["retried"] == 1
    r = jobs.get(j["id"], "acme")
    assert r["status"] == "queued" and r["attempts"] == 1 and r["runAfter"] == 1030.0
    assert jobs.run_pending()["ran"] == 0                     # not due yet
    clock[0] = 1031.0
    assert jobs.run_pending()["failed"] == 1
    r = jobs.get(j["id"], "acme")
    assert r["status"] == "failed" and "boom" in r["error"] and r["attempts"] == 2


def test_permanent_error_does_not_retry(env):
    jobs = env

    @jobs.register("t.perm")
    def perm(ctx):
        raise jobs.PermanentError("bad input")

    j = jobs.enqueue("t.perm", {}, "acme", max_attempts=5)
    jobs.run_pending()
    assert jobs.get(j["id"], "acme")["status"] == "failed"


def test_a_job_attempt_runs_once_across_concurrent_runners(env):
    jobs = env
    count = []

    @jobs.register("t.count")
    def cnt(ctx):
        count.append(1)
        return {}

    for _ in range(4):
        jobs.enqueue("t.count", {}, "acme")
    threads = [threading.Thread(target=jobs.run_pending, kwargs={"limit": 10}) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(count) == 4


def test_stale_running_job_is_retried(env, monkeypatch):
    jobs = env
    clock = [5000.0]
    monkeypatch.setattr(jobs, "_now", lambda: clock[0])

    @jobs.register("t.ok")
    def ok(ctx):
        return {"attempt": ctx.attempt}

    j = jobs.enqueue("t.ok", {}, "acme")
    jobs._update(jobs.get(j["id"], "acme"), status="running", attempts=1, leaseUntil=clock[0] - 1)
    jobs._store().add_counter(jobs.CLAIMS, j["id"], "a1", 1, "acme")   # the dead runner's claim
    clock[0] += 31                                                      # stale -> retried after backoff
    jobs.run_pending()
    clock[0] += 60
    jobs.run_pending()
    assert jobs.get(j["id"], "acme")["result"] == {"attempt": 2}


def test_deadline_stops_starting_new_jobs(env):
    jobs = env

    @jobs.register("t.q")
    def q(ctx):
        return {}

    jobs.enqueue("t.q", {}, "acme")
    assert jobs.run_pending(deadline=0)["ran"] == 0


def _app(monkeypatch, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    from adpilot.api.app import app

    return app


def test_cron_runner_fails_closed(env, monkeypatch):
    monkeypatch.delenv("ADPILOT_CRON_SECRET", raising=False)
    c = TestClient(_app(monkeypatch))
    assert c.post("/jobs/run").status_code == 503
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "s3cret-value")
    assert c.post("/jobs/run").status_code == 401
    assert c.post("/jobs/run", headers={"X-Cron-Secret": "wrong"}).status_code == 401
    r = c.post("/jobs/run", headers={"X-Cron-Secret": "s3cret-value"}, json={"limit": 5})
    assert r.status_code == 200 and set(r.json()) >= {"ran", "succeeded", "failed"}


def test_get_job_is_tenant_scoped_over_http(env, monkeypatch):
    jobs = env

    @jobs.register("t.http")
    def h(ctx):
        return {"ok": True}

    app = _app(monkeypatch)
    admin, a, b = TestClient(app), TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"}).json()["accountId"]
    b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"})
    j = jobs.enqueue("t.http", {"secret": "internal"}, aid)
    r = a.get(f"/jobs/{j['id']}")
    assert r.status_code == 200 and r.json()["status"] == "queued" and "payload" not in r.json()
    assert b.get(f"/jobs/{j['id']}").status_code == 404
    assert TestClient(app).get(f"/jobs/{j['id']}").status_code == 401
    assert a.get("/jobs/..%2F..%2Fetc").status_code == 404
