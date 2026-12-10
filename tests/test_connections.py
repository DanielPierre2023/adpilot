"""Social connections (Settings → Connect social accounts): store a token + target,
keep the token server-side, preserve it when only the target is edited, disconnect."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def test_connect_stores_token_server_side(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/connections/meta", json={"token": "EAAG-secret", "target": "123456", "name": "My Page"})
    assert r.status_code == 200
    body = r.json()
    assert body["platform"] == "meta" and body["connected"] is True and body["target"] == "123456"
    assert "token" not in body                       # token is never returned to the browser
    plats = c.get("/connections").json()["platforms"]
    meta = next(p for p in plats if p["platform"] == "meta")
    assert meta["connected"] is True and "token" not in meta


def test_update_target_preserves_token(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/connections/meta", json={"token": "tok1", "target": "111"})
    c.post("/connections/meta", json={"target": "222"})       # edit target only, no token
    from adpilot.publish import connections as conn

    conn.invalidate()
    rec = conn.get_connection("meta")
    assert rec["target"] == "222" and rec["token"] == "tok1"  # token preserved, not wiped


def test_disconnect(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/connections/meta", json={"token": "tok", "target": "111"})
    r = c.delete("/connections/meta")
    assert r.status_code == 200 and r.json()["connected"] is False
    plats = c.get("/connections").json()["platforms"]
    meta = next(p for p in plats if p["platform"] == "meta")
    assert meta["connected"] is False


def test_instagram_connect(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/connections/instagram", json={"token": "igtok", "target": "17841400000000000"})
    assert r.status_code == 200 and r.json()["connected"] is True


def test_unknown_platform_rejected(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/connections/myspace", json={"token": "x", "target": "y"}).status_code == 400
