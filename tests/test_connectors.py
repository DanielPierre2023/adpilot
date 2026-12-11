"""The NetworkConnector contract: registry, Meta connector, and the generic
/connect/{network}/start|callback OAuth routes (state bound to user + account +
network, single use, PKCE)."""
from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from adpilot.publish import base


class FakeConnector(base.NetworkConnector):
    name = "fakenet"
    display = "FakeNet"
    scopes = ("post",)
    supports = {"organic_image": True}
    uses_pkce = True

    def __init__(self):
        self.exchanged = []

    def auth_url(self, state, redirect_uri, code_challenge=None):
        return f"https://fakenet.example/oauth?state={state}&redirect_uri={redirect_uri}&cc={code_challenge}"

    def exchange_code(self, code, redirect_uri, code_verifier=None):
        if code == "bad":
            raise base.ConnectorError("refused tok_SECRET")
        self.exchanged.append((code, redirect_uri, code_verifier))
        return base.TokenSet(access_token="tok_SECRET", refresh_token="ref_SECRET")

    def list_targets(self, token):
        return [base.Target(id="acct-1", name="Fake Page", kind="page")]

    def publish(self, target, token, payload):
        return base.PublishResult(ok=True, remote_id="r1", permalink="https://fakenet.example/p/r1")


@pytest.fixture()
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    fake = FakeConnector()
    base.register(fake)
    from adpilot.api.app import app as _app

    yield _app, fake
    base._REGISTRY.pop("fakenet", None)


def _signup(app, email):
    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200
    return c, r.json()


def test_registry_and_describe():
    meta = base.get("meta")
    assert meta is not None and meta.name == "meta" and base.get("META") is meta
    d = meta.describe()
    assert set(d["supports"]) == set(base.SUPPORT_KEYS) and d["supports"]["organic_image"] is True
    with pytest.raises(ValueError):
        class Bad(FakeConnector):
            name = "Bad Name"
        base.register(Bad())
    assert "tok" not in repr(base.TokenSet(access_token="tok_SECRET"))


def test_pkce_connect_flow_stores_a_sealed_connection(app):
    _app, fake = app
    _signup(_app, "admin@x.com")
    owner, me = _signup(_app, "o@x.com")
    r = owner.get("/connect/fakenet/start")
    assert r.status_code == 200, r.text
    q = parse_qs(urlparse(r.json()["url"]).query)
    state, challenge = q["state"][0], q["cc"][0]
    r = owner.get(f"/connect/fakenet/callback?code=c0de&state={state}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/app?connect=fakenet&status=connected"
    code, redirect_uri, verifier = fake.exchanged[0]
    assert redirect_uri.endswith("/connect/fakenet/callback")
    assert base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=") == challenge
    from adpilot.publish import connections

    conn = connections.get_connection("fakenet", me["accountId"])
    assert conn["token"] == "tok_SECRET" and conn["target"] == "acct-1"
    raw = str(connections._store().list_records("connections", me["accountId"]))
    assert "acct-1" in raw
    assert "tok_SECRET" not in raw and "ref_SECRET" not in raw            # sealed at rest
    # the same state can't be replayed
    r = owner.get(f"/connect/fakenet/callback?code=c0de&state={state}", follow_redirects=False)
    assert r.headers["location"].endswith("status=badstate")


def test_state_is_bound_to_the_user_and_network(app):
    _app, fake = app
    _signup(_app, "admin@x.com")
    a, _ = _signup(_app, "a@x.com")
    b, _ = _signup(_app, "b@x.com")
    state = parse_qs(urlparse(a.get("/connect/fakenet/start").json()["url"]).query)["state"][0]
    r = b.get(f"/connect/fakenet/callback?code=x&state={state}", follow_redirects=False)
    assert r.headers["location"].endswith("status=badstate") and fake.exchanged == []
    r = a.get(f"/connect/meta/callback?code=x&state={state}", follow_redirects=False)
    assert r.headers["location"].endswith("status=badstate")
    state2 = parse_qs(urlparse(a.get("/connect/fakenet/start").json()["url"]).query)["state"][0]
    r = a.get(f"/connect/fakenet/callback?error=access_denied&state={state2}", follow_redirects=False)
    assert r.headers["location"].endswith("status=denied")
    state3 = parse_qs(urlparse(a.get("/connect/fakenet/start").json()["url"]).query)["state"][0]
    r = a.get(f"/connect/fakenet/callback?code=bad&state={state3}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=fakenet&status=error"       # no provider text in URL


def test_connect_needs_the_account_owner(app):
    _app, _ = app
    admin, _ = _signup(_app, "admin@x.com")
    owner, me = _signup(_app, "o@x.com")
    assert admin.post(f"/admin/api/accounts/{me['accountId']}/plan", json={"plan": "business"}).status_code == 200
    assert owner.post("/account/members", json={"email": "m@x.com", "password": "memberpass1",
                                                "permissions": ["campaigns.manage"]}).status_code == 200
    member = TestClient(_app)
    assert member.post("/auth/login", json={"email": "m@x.com", "password": "memberpass1"}).status_code == 200
    assert member.get("/connect/fakenet/start").status_code == 403
    assert TestClient(_app).get("/connect/fakenet/start").status_code == 401
    assert owner.get("/connect/nope/start").status_code == 404
    nets = {n["name"]: n for n in owner.get("/connect/networks").json()["networks"]}
    assert "meta" in nets and nets["fakenet"]["pkce"] is True


def test_meta_connector_publish_and_auth_url(monkeypatch):
    from adpilot.publish import oauth
    from adpilot.publish.meta import META

    monkeypatch.setenv("META_GRAPH_VERSION", "v26.0")
    monkeypatch.setattr(oauth, "get_config", lambda: {"app_id": "app1", "app_secret": "s", "source": "env"})
    url = META.auth_url("st4te", "https://x.test/connect/meta/callback")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.facebook.com/v26.0/dialog/oauth?")
    assert q["state"] == ["st4te"] and q["client_id"] == ["app1"] and "pages_manage_posts" in q["scope"][0]
    import time

    from graph_fake import FakeGraph

    fake = FakeGraph(monkeypatch).on("POST", "123/photos", {"id": "ph1", "post_id": "123_98"})
    when = int(time.time()) + 3600
    res = META.publish(base.Target(id="123"), "tok", base.PostPayload(caption="hi", image_url="https://cdn.x/a.png",
                                                                     scheduled_unix=when))
    assert res.ok and res.remote_id == "123_98" and res.scheduled and res.permalink.endswith("123_98")
    (method, path, sent), = fake.calls
    assert path == "123/photos" and fake.paths() == ["123/photos"]
    assert sent["published"] == "false" and sent["url"] == "https://cdn.x/a.png"
    assert sent["scheduled_publish_time"] == str(when) and sent["access_token"] == "tok"
    assert META.publish(base.Target(id="123"), "", base.PostPayload()).ok is False
