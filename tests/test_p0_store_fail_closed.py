"""Phase 0: the Convex store must never be treated as ready without the backend key,
and the public readiness probe must not leak internal error text."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_convex_health_not_ready_without_backend_key(monkeypatch):
    monkeypatch.delenv("ADPILOT_BACKEND_KEY", raising=False)
    from adpilot.store.convex_store import ConvexStore

    s = ConvexStore(url="https://example-123.convex.cloud")
    called = []
    monkeypatch.setattr(s, "_query", lambda *a, **k: called.append(a))
    h = s.health()
    assert h["ready"] is False and h["status"] == "misconfigured"
    assert h["backend_key_configured"] is False
    assert not called                      # does not even try the open store


def test_convex_health_ready_with_key(monkeypatch):
    monkeypatch.setenv("ADPILOT_BACKEND_KEY", "k" * 40)
    from adpilot.store.convex_store import ConvexStore

    s = ConvexStore(url="https://example-123.convex.cloud")
    monkeypatch.setattr(s, "_query", lambda *a, **k: None)
    assert s.health()["ready"] is True


def test_convex_store_sends_backend_key_and_bounded_timeout(monkeypatch):
    monkeypatch.setenv("ADPILOT_BACKEND_KEY", "the-key")
    from adpilot.store.convex_store import ConvexStore

    s = ConvexStore(url="https://example-123.convex.cloud")
    seen = {}

    class _R:
        status_code = 200

        def json(self):
            return {"status": "success", "value": None}

    def _post(url, json=None, headers=None):
        seen["args"] = json["args"]
        return _R()

    monkeypatch.setattr(s._client, "post", _post)
    s.get_setting("x")
    assert seen["args"]["auth"] == "the-key"
    t = s._client.timeout
    assert t.connect is not None and t.connect <= 5 and t.read is not None and t.read <= 10


def test_readyz_503_when_convex_without_key(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ADPILOT_BACKEND_KEY", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    import adpilot.store as store
    from adpilot.store.convex_store import ConvexStore

    monkeypatch.setattr(store, "get_store", lambda *a, **k: ConvexStore(url="https://example-123.convex.cloud"))
    from adpilot.api.app import app

    r = TestClient(app).get("/readyz")
    assert r.status_code == 503
    body = r.json()
    assert body == {"ready": False, "status": "misconfigured", "backend": "convex"}


def test_readyz_public_view_hides_error_text(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    import adpilot.store as store

    class _Broken:
        def health(self):
            return {"backend": "convex", "ready": False, "status": "error",
                    "message": "settings:getSetting: internal detail https://x.convex.cloud"}

    monkeypatch.setattr(store, "get_store", lambda *a, **k: _Broken())
    from adpilot.api.app import app

    r = TestClient(app).get("/readyz")
    assert r.status_code == 503
    assert "message" not in r.json() and "convex.cloud" not in r.text
