"""Rate limiting shared through the store, and login throttling that cannot be used
to lock a known user out."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    return app


def test_backend_defaults(monkeypatch):
    from adpilot import ratelimit

    monkeypatch.delenv("ADPILOT_RATELIMIT_BACKEND", raising=False)
    monkeypatch.setenv("ADPILOT_ENV", "development")
    assert ratelimit.backend() == "memory"
    monkeypatch.setenv("ADPILOT_ENV", "production")
    assert ratelimit.backend() == "store"
    monkeypatch.setenv("ADPILOT_RATELIMIT_BACKEND", "memory")
    assert ratelimit.backend() == "memory"


def test_store_backend_is_shared_across_instances(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_RATELIMIT_BACKEND="store")
    from adpilot import ratelimit

    assert all(ratelimit.allow("k1", 3) for _ in range(3))
    ratelimit.reset()                        # a second container: no in-process state
    assert ratelimit.allow("k1", 3) is False
    assert ratelimit.allow("k2", 3) is True  # other keys unaffected


def test_store_backend_rearms_a_new_window(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_RATELIMIT_BACKEND="store")
    from adpilot import ratelimit

    now = [1_000_000.0]
    monkeypatch.setattr(ratelimit.time, "time", lambda: now[0])
    assert ratelimit.allow("w", 1) and not ratelimit.allow("w", 1)
    now[0] += 61
    assert ratelimit.allow("w", 1)


def test_limiter_fails_open_when_store_is_down(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_RATELIMIT_BACKEND="store")
    from adpilot import ratelimit
    from adpilot.store.jsonstore import JSONStore

    def down(*a, **k):
        raise ConnectionError("down")

    monkeypatch.setattr(JSONStore, "get_counters", down)
    assert ratelimit.allow("k", 1) is True
    assert ratelimit.login_wait("a@b.com", "1.2.3.4") == 0


def test_store_keys_are_hashed(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_RATELIMIT_BACKEND="store")
    from adpilot import ratelimit

    ratelimit.login_failed("victim@example.com", "203.0.113.9")
    ratelimit.allow("login-ip:203.0.113.9", 5)
    blob = "".join(p.read_text() + p.name for p in (tmp_path / "data").rglob("*.json"))
    assert "victim" not in blob and "203.0.113.9" not in blob


def test_login_throttle_delays_the_attacking_pair_only(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_RATELIMIT_BACKEND="store")
    from adpilot import ratelimit

    for _ in range(ratelimit.FREE_FAILURES):
        assert ratelimit.login_wait("v@x.com", "6.6.6.6") == 0
        ratelimit.login_failed("v@x.com", "6.6.6.6")
    assert ratelimit.login_wait("v@x.com", "6.6.6.6") > 0          # attacker slowed down
    assert ratelimit.login_wait("v@x.com", "1.1.1.1") == 0          # the real user is not
    ratelimit.login_succeeded("v@x.com", "6.6.6.6")
    assert ratelimit.login_wait("v@x.com", "6.6.6.6") == 0


def test_delays_grow_and_cap(monkeypatch):
    from adpilot import ratelimit

    d = [ratelimit._delay(n, 3, 900) for n in range(0, 20)]
    assert d[:3] == [0, 0, 0] and d[3] == 2 and d[4] == 4 and d[5] == 8 and max(d) == 900


def test_login_endpoint_does_not_lock_out_the_real_user(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    c = TestClient(app)
    c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    c.post("/auth/signup", json={"email": "victim@x.com", "password": "rightpass1"})
    attacker = TestClient(app)
    codes = [attacker.post("/auth/login", json={"email": "victim@x.com", "password": "nope-nope"},
                           headers={"cf-connecting-ip": "6.6.6.6"}).status_code for _ in range(6)]
    assert codes[:3] == [401, 401, 401] and 429 in codes[3:]
    r = attacker.post("/auth/login", json={"email": "victim@x.com", "password": "nope-nope"},
                      headers={"cf-connecting-ip": "6.6.6.6"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    owner = TestClient(app)
    r = owner.post("/auth/login", json={"email": "victim@x.com", "password": "rightpass1"},
                   headers={"cf-connecting-ip": "1.1.1.1"})
    assert r.status_code == 200


def test_unknown_email_takes_a_password_hash(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import auth

    calls = []
    real = auth.verify_password
    monkeypatch.setattr(auth, "verify_password", lambda p, h: calls.append(h) or real(p, h))
    try:
        auth.login("nobody@x.com", "whatever1")
    except auth.AuthError:
        pass
    assert calls == [auth._DUMMY_HASH]
