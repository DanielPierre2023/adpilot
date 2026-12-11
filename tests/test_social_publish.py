"""Social publishing (Phase 4): connections, scheduler, and the publish API.

No real network: the Meta publisher is only ever reached through its token gate
(which returns before any HTTP call), and the scheduler is exercised with an
injected fake publisher.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish import connections as _conn

    _conn.invalidate()                       # the 10s cache must not leak across tests
    from adpilot.api.app import app

    return TestClient(app)


def _brand(c):
    c.post("/brands", json={"name": "Demo", "slug": "demo",
                            "url": "https://demo.example", "languages": ["en"]})


# --------------------------------------------------------------------------- #
# Connections
# --------------------------------------------------------------------------- #
def test_connections_start_all_disconnected(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    js = c.get("/connections").json()
    plats = {p["platform"]: p for p in js["platforms"]}
    assert set(plats) == {"meta", "instagram", "linkedin", "tiktok", "x"}
    assert all(not p["connected"] for p in js["platforms"])


def test_connect_and_disconnect_meta(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/connections/meta", json={"token": "EAAG-secret", "target": "12345",
                                          "name": "Demo Page"})
    assert r.status_code == 200
    pub = r.json()
    assert pub["connected"] is True and pub["target"] == "12345" and pub["name"] == "Demo Page"

    live = {p["platform"]: p for p in c.get("/connections").json()["platforms"]}
    assert live["meta"]["connected"] is True

    assert c.delete("/connections/meta").status_code == 200
    live = {p["platform"]: p for p in c.get("/connections").json()["platforms"]}
    assert live["meta"]["connected"] is False


def test_connection_token_never_returned(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/connections/meta", json={"token": "EAAG-secret", "target": "12345"})
    # neither the connect response nor the list ever carries the token
    assert "token" not in c.post("/connections/meta",
                                 json={"token": "EAAG-secret", "target": "12345"}).json()
    body = c.get("/connections").text
    assert "EAAG-secret" not in body


def test_connect_unknown_platform_400(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/connections/myspace", json={"token": "x"}).status_code == 400


# --------------------------------------------------------------------------- #
# Publish queue
# --------------------------------------------------------------------------- #
def test_publish_needs_a_connected_destination(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    r = c.post("/publish", json={"brand": "demo", "platform": "meta", "caption": "Hello world"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "needs_connect"


def test_publish_now_queues_when_not_sent_inline(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    c.post("/connections/meta", json={"token": "tok", "target": "123", "name": "Demo Page"})
    r = c.post("/publish", json={"brand": "demo", "platform": "meta", "caption": "Hello world",
                                 "link": "https://demo.example", "sync": False})
    assert r.status_code == 200, r.text
    rec = r.json()["posts"][0]
    assert rec["status"] == "pending" and rec["scheduled_for"] is None and rec["id"]
    assert rec["connection_id"] == "meta:123" and rec["target_name"] == "Demo Page"

    posts = c.get("/publish/posts").json()["posts"]
    assert len(posts) == 1 and posts[0]["caption"] == "Hello world"


def test_publish_scheduled_is_scheduled(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    c.post("/connections/instagram", json={"token": "tok", "target": "1784"})
    when = (datetime.now(timezone.utc) + timedelta(days=1)).replace(microsecond=0)
    rec = c.post("/publish", json={"brand": "demo", "platform": "instagram", "caption": "Later",
                                   "image": "https://cdn.example/a.jpg",
                                   "scheduled_for": when.isoformat(), "timezone": "Europe/Bucharest"}).json()
    post = rec["posts"][0]
    assert post["status"] == "scheduled" and post["scheduled_for"] == when.isoformat()
    assert post["timezone"] == "Europe/Bucharest"


def test_publish_rejects_bad_times(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    c.post("/connections/meta", json={"token": "tok", "target": "123"})
    naive = (datetime.now() + timedelta(days=1)).replace(microsecond=0).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    for bad in ("next tuesday", naive, past):
        r = c.post("/publish", json={"brand": "demo", "platform": "meta", "caption": "x", "scheduled_for": bad})
        assert r.status_code == 400 and r.json()["detail"]["code"] == "bad_schedule", bad
    assert c.get("/publish/posts").json()["posts"] == []


def test_publish_unknown_brand_404(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/publish", json={"brand": "nope", "platform": "meta",
                                    "caption": "hi"}).status_code == 404


def test_publish_delete(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    c.post("/connections/meta", json={"token": "tok", "target": "123"})
    pid = c.post("/publish", json={"brand": "demo", "platform": "meta",
                                   "caption": "bye", "sync": False}).json()["posts"][0]["id"]
    assert c.delete(f"/publish/posts/{pid}").status_code == 200
    assert c.delete(f"/publish/posts/{pid}").status_code == 404   # gone
    assert c.get("/publish/posts").json()["posts"] == []


# --------------------------------------------------------------------------- #
# run-due endpoint (cron) — secret-gated, no network
# --------------------------------------------------------------------------- #
def test_run_due_disabled_without_secret(monkeypatch, tmp_path):
    monkeypatch.delenv("ADPILOT_CRON_SECRET", raising=False)
    c = _client(monkeypatch, tmp_path)
    assert c.post("/publish/run-due").status_code == 503


def test_run_due_rejects_bad_secret(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "s3cret")
    c = _client(monkeypatch, tmp_path)
    assert c.post("/publish/run-due").status_code == 401
    assert c.post("/publish/run-due", headers={"x-cron-secret": "wrong"}).status_code == 401


def test_run_due_processes_due_posts_gated(monkeypatch, tmp_path):
    # meta is NOT connected, so the real publisher returns needs_connect BEFORE any
    # network call; the due post is recorded as failed. This proves the cron path
    # end-to-end without touching the Graph API.
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "s3cret")
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    from adpilot.publish import scheduler

    scheduler.enqueue("demo", "meta", "now")
    r = c.post("/publish/run-due", headers={"x-cron-secret": "s3cret"})
    assert r.status_code == 200
    out = r.json()
    assert out["processed"] == 1 and out["posted"] == 0 and out["needs_reconnect"] == 1

    post = c.get("/publish/posts").json()["posts"][0]
    assert post["status"] == "needs_reconnect"
    assert post["result"]["needs_connect"] is True


# --------------------------------------------------------------------------- #
# Scheduler unit (injected fake publisher — the real test of timing)
# --------------------------------------------------------------------------- #
def test_scheduler_publishes_due_leaves_future(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish import scheduler

    now = datetime.now(timezone.utc)
    due = scheduler.enqueue("demo", "linkedin", "due",
                            scheduled_for=(now - timedelta(minutes=1)).isoformat())
    future = scheduler.enqueue("demo", "linkedin", "future",
                               scheduled_for=(now + timedelta(days=1)).isoformat())

    sent = []

    def fake_pub(rec):
        sent.append(rec["id"])
        return {"ok": True, "remote_id": "R1"}

    summary = scheduler.process_due(now=now, publisher=fake_pub)
    assert (summary["processed"], summary["posted"], summary["failed"]) == (1, 1, 0)
    assert sent == [due["id"]]                                   # only the due one

    assert scheduler.get_post(due["id"])["status"] == "posted"
    assert scheduler.get_post(future["id"])["status"] == "scheduled"   # untouched


def test_scheduler_immediate_is_always_due(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish import scheduler

    scheduler.enqueue("demo", "x", "no schedule")               # no scheduled_for
    assert len(scheduler.due_posts()) == 1


# --------------------------------------------------------------------------- #
# Publisher gating (no network under any of these)
# --------------------------------------------------------------------------- #
def test_publisher_gated_without_connection(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)                              # resets store + cache
    from adpilot.publish.publishers import publish_post

    res = publish_post({"platform": "meta", "brand": "demo", "caption": "hi"})
    assert res["ok"] is False and res["needs_connect"] is True


def test_instagram_rides_on_meta_connection(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    # a legacy single-slot meta connection also authorises instagram posts
    c.post("/connections/meta", json={"token": "tok", "target": "99"})
    from adpilot.publish import connections
    connections.invalidate()
    from adpilot.publish.publishers import _resolve_connection

    assert _resolve_connection("instagram")["target"] == "99"


def test_meta_scheduled_unix(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)
    from adpilot.publish.publishers import _scheduled_unix

    assert _scheduled_unix({"scheduled_for": None}) is None
    ts = _scheduled_unix({"scheduled_for": "2030-01-01T00:00:00+00:00"})
    assert isinstance(ts, int) and ts > 1_800_000_000
