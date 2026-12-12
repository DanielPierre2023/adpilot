"""One-click Facebook connect (Meta OAuth). The live Graph calls are mocked, so the URL
building, CSRF state, token exchange and connection storage are all verified offline."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_ALLOWED_ORIGINS", "adpilot.daniel-dobos.workers.dev")
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    c = TestClient(app)
    # the Meta app config is platform-admin only: the first sign-up is the platform admin
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    return c


def _meta_app(monkeypatch, app_id="123", secret="shh"):
    """The Meta app is configured with Cloudflare secrets, i.e. the environment."""
    monkeypatch.setenv("META_APP_ID", app_id)
    monkeypatch.setenv("META_APP_SECRET", secret)


def test_config_is_env_only_and_the_secret_never_leaves_the_server(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    g = c.get("/connections/facebook/config").json()
    assert g["configured"] is False and g["source"] == "none" and "legacy_stored_ignored" not in g
    # pasting an app id/secret into the console is retired: keys live in Cloudflare only
    r = c.post("/connections/facebook/config", json={"app_id": "123", "app_secret": "shh"})
    assert r.status_code == 410 and "META_APP_SECRET" in r.json()["detail"] and "shh" not in r.text
    assert c.get("/connections/facebook/config").json()["configured"] is False
    _meta_app(monkeypatch)
    g = c.get("/connections/facebook/config").json()
    assert g["configured"] is True and g["app_id"] == "123" and g["source"] == "env"
    assert "app_secret" not in g and "shh" not in c.get("/connections/facebook/config").text


def test_a_legacy_stored_meta_app_is_ignored_but_reported(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    from adpilot.publish import oauth
    from adpilot.store import get_store

    get_store().set_setting(oauth._APP_ID_KEY, "old")
    get_store().set_setting(oauth._APP_SECRET_KEY, "old-secret")
    assert oauth.get_config() == {"app_id": "", "app_secret": "", "source": "none"}
    g = c.get("/connections/facebook/config").json()
    assert g["configured"] is False and g["legacy_stored_ignored"] is True
    assert c.get("/connections/facebook/oauth/start").status_code == 400


def test_oauth_start_requires_config_then_builds_url(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.get("/connections/facebook/oauth/start").status_code == 400  # not configured yet
    _meta_app(monkeypatch)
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
    _meta_app(monkeypatch)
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
    _meta_app(monkeypatch)
    from adpilot.publish import oauth

    st = oauth.new_state(user_id=c.get("/auth/me").json()["id"])   # bound to this user
    monkeypatch.setattr(oauth, "exchange_and_connect", lambda code, redir, account_id=None: {"facebook": {"page_id": "P"}})
    r = c.get(f"/connections/facebook/callback?code=CODE&state={st}", follow_redirects=False)
    assert r.status_code == 303 and "fb=connected" in r.headers["location"]


def test_callback_rejects_state_minted_for_another_user(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    from adpilot.publish import oauth

    st = oauth.new_state(user_id="someone-else")              # same account, other user
    monkeypatch.setattr(oauth, "exchange_and_connect", lambda *a, **k: {})
    r = c.get(f"/connections/facebook/callback?code=CODE&state={st}", follow_redirects=False)
    assert "fb=badstate" in r.headers["location"]


def test_env_meta_app_is_what_customers_and_oauth_see(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    monkeypatch.setenv("META_APP_ID", "999")
    monkeypatch.setenv("META_APP_SECRET", "envsecret")
    g = c.get("/connections/facebook/config").json()
    assert g == {"configured": True, "app_id": "999", "source": "env"}
    url = c.get("/connections/facebook/oauth/start").json()["url"]
    assert "client_id=999" in url
    # customers only learn whether one-click login is available
    assert c.get("/connections").json()["facebook_oauth"] == {"configured": True}


def test_customer_cannot_touch_meta_app(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    from adpilot.api.app import app

    cust = TestClient(app)
    assert cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).status_code == 200
    assert cust.post("/connections/facebook/config", json={"app_id": "1", "app_secret": "x"}).status_code == 403
    assert cust.get("/connections/facebook/config").status_code == 403
