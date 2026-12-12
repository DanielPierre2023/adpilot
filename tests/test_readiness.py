"""Enterprise observability: the /readyz probe + graceful store-outage handling.

These lock in the behaviour that turned an opaque "Internal Server Error" into a
diagnosable, operator-visible state: a public readiness probe that reports whether the
data store is actually reachable, and auth endpoints that return a clear 503 (not a 500)
when the store is down.
"""
from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    import adpilot.config as cfg
    cfg._settings = cfg.Settings()
    from adpilot.api.app import app
    return TestClient(app)


def _raise(*_a, **_k):
    raise RuntimeError("data store is down")


def test_readyz_ok_on_json_store(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.get("/readyz")
    assert r.status_code == 200
    body = r.json()
    assert body["ready"] is True and body["status"] == "ok" and body["backend"] == "json"


def test_readyz_503_and_classified_when_store_unreachable(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    import adpilot.store as store

    class _Broken:
        def health(self):
            return {"backend": "convex", "ready": False, "status": "unreachable"}

    monkeypatch.setattr(store, "get_store", lambda *a, **k: _Broken())
    r = c.get("/readyz")
    assert r.status_code == 503
    assert r.json()["status"] == "unreachable"   # the operator sees the CAUSE, not a blank 500


def test_auth_config_503_on_store_outage(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    import adpilot.users as users
    monkeypatch.setattr(users, "bootstrap_state", _raise)
    r = c.get("/auth/config")
    assert r.status_code == 503
    assert r.json().get("store_unavailable") is True


def test_signup_returns_503_not_500_on_store_error(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    import adpilot.auth as auth
    monkeypatch.setattr(auth, "signup", _raise)
    r = c.post("/auth/signup", json={"email": "x@example.com", "password": "password123", "name": "X"})
    assert r.status_code == 503   # clear "temporarily unavailable", not an opaque 500


def test_convex_error_classification():
    from adpilot.store.convex_store import ConvexStore
    assert ConvexStore._classify("unauthorized: missing or bad backend key") == "unauthorized"
    assert ConvexStore._classify("server misconfigured: ADPILOT_BACKEND_KEY is not set") == "misconfigured"
    assert ConvexStore._classify("Could not find public function accounts:saveAccount") == "function_missing"
    assert ConvexStore._classify("some other failure") == "error"
