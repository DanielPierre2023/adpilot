"""One-click Facebook connect (Meta OAuth). The live Graph calls are mocked, so the URL
building, CSRF state, token exchange and connection storage are all verified offline."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_ALLOWED_ORIGINS", "adpilot.daniel-dobos.workers.dev")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def test_config_secret_write_only(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/connections/facebook/config", json={"app_id": "123", "app_secret": "shh"})
    body = r.json()
    assert body["configured"] is True and body["app_id"] == "123"
    assert "app_secret" not in body
    g = c.get("/connections/facebook/config").json()
    assert g["configured"] is True and g["app_id"] == "123" and "app_secret" not in g


def test_oauth_start_requires_config_then_builds_url(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.get("/connections/facebook/oauth/start").status_code == 400  # not configured yet
    c.post("/connections/facebook/config", json={"app_id": "123", "app_secret": "shh"})
    r = c.get("/connections/facebook/oauth/start")
    assert r.status_code == 200
    url = r.json()["url"]
    assert "facebook.com" in url and "dialog/oauth" in url
    assert "client_id=123" in url
    assert "redirect_uri=https%3A%2F%2Fadpilot.daniel-dobos.workers.dev%2Fconnections%2Ffacebook%2Fcallback" in url
    assert "response_type=code" in url and "state=" in url and "scope=" in url


def test_state_is_single_use(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)
    from adpilot.publish import oauth

    st = oauth.new_state()
    assert oauth.check_state(st) is True
    assert oauth.check_state(st) is False          # consumed on first use (CSRF)


def test_exchange_and_connect_stores_page_and_ig(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/connections/facebook/config", json={"app_id": "123", "app_secret": "shh"})
    from adpilot.publish import connections as conn
    from adpilot.publish import oauth

    def fake_get_json(url, params):
        if url.endswith("/oauth/access_token") and "fb_exchange_token" in params:
            return {"access_token": "LONGLIVED"}
        if url.endswith("/oauth/access_token"):
            return {"access_token": "SHORT"}
        if url.endswith("/me/accounts"):
            return {"data": [{"id": "PAGE1", "name": "My Page", "access_token": "PAGETOKEN",
                              "instagram_business_account": {"id": "IG1"}}]}
        return {}

    monkeypatch.setattr(oauth, "_get_json", fake_get_json)
    out = oauth.exchange_and_connect("CODE", "https://x/callback")
    assert out["facebook"]["page_id"] == "PAGE1" and out["instagram"]["ig_id"] == "IG1"
    conn.invalidate()
    meta, ig = conn.get_connection("meta"), conn.get_connection("instagram")
    assert meta["token"] == "PAGETOKEN" and meta["target"] == "PAGE1"
    assert ig["token"] == "PAGETOKEN" and ig["target"] == "IG1"


def test_callback_bad_state_redirects(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.get("/connections/facebook/callback?code=x&state=nope", follow_redirects=False)
    assert r.status_code == 303 and "fb=badstate" in r.headers["location"]


def test_callback_success_redirects_connected(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/connections/facebook/config", json={"app_id": "123", "app_secret": "shh"})
    from adpilot.publish import oauth

    st = oauth.new_state()
    monkeypatch.setattr(oauth, "exchange_and_connect", lambda code, redir: {"facebook": {"page_id": "P"}})
    r = c.get(f"/connections/facebook/callback?code=CODE&state={st}", follow_redirects=False)
    assert r.status_code == 303 and "fb=connected" in r.headers["location"]
