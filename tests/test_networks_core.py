"""Shared network plumbing: registry + metadata, host pinning, error mapping, media
loading (signed own media / SSRF-guarded external), token refresh at the point of use,
the generic /connect routes for the new networks, and the scheduler path."""
from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

import pytest

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import NETWORKS, _common, _media, tokens
from networks_fake import MP4, PNG
from networks_fixtures import ORIGIN, env, fake, own_media  # noqa: F401  (fixtures)


def test_every_network_is_registered_with_ui_metadata(env):
    names = {c.name for c in base.all_connectors()}
    assert set(NETWORKS) <= names and "meta" in names
    for n in NETWORKS:
        d = base.get(n).describe()
        assert d["configured"] is True                        # creds set by the fixture
        assert d["glyph"] and d["brand_color"].startswith("#") and d["target_label"]
        assert d["caption_max"] and d["formats"]
        req = base.get(n).media_requirements()
        assert req["label"] and req["caption_max"] == d["caption_max"]


def test_unconfigured_network_says_so(monkeypatch, env):
    monkeypatch.delenv("PINTEREST_APP_SECRET")
    c = base.get("pinterest")
    assert c.is_configured() is False and c.describe()["configured"] is False
    from adpilot.publish.base import ConnectorError

    monkeypatch.delenv("PINTEREST_APP_ID")
    with pytest.raises(ConnectorError):
        c.auth_url("st", "https://app.example.com/cb")


def test_http_is_pinned_to_the_network_hosts(fake):
    h = base.get("linkedin").http
    for bad in ("https://evil.example/x", "http://api.linkedin.com/rest/posts",
                "https://user:pw@api.linkedin.com/x", "https://api.linkedin.com.evil.example/x"):
        with pytest.raises(_common.NetworkError):
            h.request("GET", bad)
    # an upload URL may be on the network's upload domains, but only when flagged as upload
    with pytest.raises(_common.NetworkError):
        h.request("PUT", "https://www.linkedin.com.evil.example/dms-uploads/x", upload=True)
    with pytest.raises(_common.NetworkError):
        h.request("PUT", "https://media.licdn.com/up")                    # not flagged upload
    assert fake.calls == []


def test_transport_errors_are_transient(fake):
    import httpx

    def boom(request):
        raise httpx.ConnectTimeout("slow")

    _common.set_transport(httpx.MockTransport(boom))
    res = base.get("x").publish(Target(id="1"), "tok", PostPayload(caption="hi"))
    assert res.ok is False and res.raw["error_kind"] == "transient" and "tok" not in res.error


def test_error_kinds_from_http_status(fake):
    x = base.get("x")
    fake.on("POST", "https://api.x.com/2/tweets", status=429, json={"title": "Too Many Requests"},
            headers={"retry-after": "120"}, once=True)
    fake.on("POST", "https://api.x.com/2/tweets", status=401, json={"title": "Unauthorized"}, once=True)
    fake.on("POST", "https://api.x.com/2/tweets", status=503, json={}, once=True)
    r1 = x.publish(Target(id="1"), "tok", PostPayload(caption="a"))
    assert r1.raw["error_kind"] == "rate" and r1.raw["retry_after"] == 120
    r2 = x.publish(Target(id="1"), "tok", PostPayload(caption="b"))
    assert r2.raw["error_kind"] == "auth" and r2.raw["needs_connect"] is True and "reconnect" in r2.error
    r3 = x.publish(Target(id="1"), "tok", PostPayload(caption="c"))
    assert r3.raw["error_kind"] == "transient"


def test_publish_without_token_never_calls_the_network(fake):
    for n in NETWORKS:
        res = base.get(n).publish(Target(id="1"), "", PostPayload(caption="x"))
        assert res.ok is False and res.raw.get("needs_connect") is True
    assert fake.calls == []


# --------------------------------------------------------------------------- #
# media loading
# --------------------------------------------------------------------------- #
def test_media_from_a_signed_own_url_is_read_locally(fake):
    url = own_media("image")
    m = _media.load(url, kind="image", max_bytes=10 * 1024 * 1024)
    assert m.data == PNG and m.mime == "image/png" and fake.calls == []
    v = _media.load(own_media("video"), kind="video", max_bytes=10 * 1024 * 1024)
    assert v.data == MP4 and v.mime == "video/mp4"
    assert _media.is_own_signed(url) is True


def test_media_refuses_forged_expired_unsigned_and_wrong_kind(fake, monkeypatch):
    url = own_media("image")
    forged = url.replace("sig=", "sig=AA")
    for bad in (forged, url.split("?")[0], "/gallery/" + "a" * 32):
        with pytest.raises(_common.NetworkError):
            _media.load(bad, kind="image", max_bytes=10_000_000)
    with pytest.raises(_common.NetworkError):          # an image is not a video
        _media.load(url, kind="video", max_bytes=10_000_000)
    with pytest.raises(_common.NetworkError):          # over the cap
        _media.load(url, kind="image", max_bytes=10)
    # same path on another origin is NOT own media: it goes through the SSRF guard
    other = url.replace(ORIGIN, "https://other.example")
    from adpilot import netguard

    def refuse(u, **kw):
        raise netguard.UnsafeURLError("no")

    monkeypatch.setattr(netguard, "safe_get", refuse)
    with pytest.raises(_common.NetworkError) as e:
        _media.load(other, kind="image", max_bytes=10_000_000)
    assert "non-public" in e.value.message
    with pytest.raises(_common.NetworkError):
        _media.load("http://example.com/a.png", kind="image", max_bytes=10_000_000)


def test_external_media_goes_through_netguard_with_a_byte_cap(fake, monkeypatch):
    from adpilot import netguard

    seen = []

    class Resp:
        status_code = 200
        headers = {"content-length": str(len(PNG))}

        def iter_content(self, chunk_size):
            yield PNG[:10]
            yield PNG[10:]

        def close(self):
            pass

    def safe_get(url, **kw):
        seen.append((url, kw.get("stream")))
        return Resp()

    monkeypatch.setattr(netguard, "safe_get", safe_get)
    m = _media.load("https://cdn.example.com/a.png", kind="image", max_bytes=1000)
    assert m.data == PNG and seen == [("https://cdn.example.com/a.png", True)]
    with pytest.raises(_common.NetworkError):
        _media.load("https://cdn.example.com/a.png", kind="image", max_bytes=20)


# --------------------------------------------------------------------------- #
# token refresh at the point of use
# --------------------------------------------------------------------------- #
def _store_conn(platform, account="acme", **kw):
    from adpilot.publish import connections

    rec = {"platform": platform, "token": "old-access", "refresh_token": "old-refresh", "target": "42",
           "name": "Acme", **kw}
    return connections.save_connection(rec, account)


def _x_token_route(fake, access="new-access", refresh="new-refresh"):
    fake.on("POST", "https://api.x.com/2/oauth2/token",
            json={"access_token": access, "refresh_token": refresh, "expires_in": 7200,
                  "scope": "tweet.read tweet.write"})


def test_ensure_fresh_refreshes_near_expiry_and_seals_the_new_tokens(fake):
    from adpilot.publish import connections

    _x_token_route(fake)
    conn = _store_conn("x", expires_at=time.time() + 60)
    out = tokens.ensure_fresh(conn, "acme")
    assert out["token"] == "new-access" and out["refresh_token"] == "new-refresh"
    assert out["expires_at"] > time.time() + 7000 and out["status"] == "connected"
    call = fake.find("POST", "https://api.x.com/2/oauth2/token")[0]
    assert call.form == {"grant_type": "refresh_token", "refresh_token": "old-refresh"}
    assert call.headers["authorization"].startswith("Basic ")          # confidential client
    again = connections.get_connection("x", "acme")
    assert again["token"] == "new-access"
    raw = str(connections._store().get_record("connections", out.get("id") or "x", "acme"))
    assert "new-access" not in raw and "new-refresh" not in raw         # sealed at rest
    # a fresh token is left alone
    assert tokens.ensure_fresh(again, "acme")["token"] == "new-access"
    assert len(fake.find("POST", "https://api.x.com/2/oauth2/token")) == 1


def test_ensure_fresh_lock_prevents_a_double_refresh(fake):
    _x_token_route(fake)
    now = time.time()
    conn = _store_conn("x", expires_at=now + 30)
    first = tokens.ensure_fresh(dict(conn), "acme", now=now)
    assert first["token"] == "new-access"
    # a second runner holding the STALE record in the same lock window does not refresh
    second = tokens.ensure_fresh(dict(conn), "acme", now=now)
    assert second["token"] == "new-access"
    assert len(fake.find("POST", "https://api.x.com/2/oauth2/token")) == 1


def test_refused_refresh_marks_the_connection_for_reconnect(fake):
    fake.on("POST", "https://api.x.com/2/oauth2/token", status=400,
            json={"error": "invalid_request", "error_description": "Value passed for the token was invalid."})
    conn = _store_conn("x", expires_at=time.time() - 5)
    out = tokens.ensure_fresh(conn, "acme")
    assert out["status"] == "needs_reconnect" and out["token"] == "old-access"


def test_transient_refresh_failure_keeps_the_connection(fake):
    fake.on("POST", "https://api.x.com/2/oauth2/token", status=503, json={})
    conn = _store_conn("x", expires_at=time.time() - 5)
    out = tokens.ensure_fresh(conn, "acme")
    assert out["status"] == "connected" and out["token"] == "old-access"


def test_connections_without_expiry_or_refresh_are_untouched(fake):
    conn = _store_conn("linkedin")                                     # no expires_at
    assert tokens.ensure_fresh(conn, "acme") is conn
    meta = _store_conn("meta", expires_at=time.time() - 5)             # Meta cannot refresh
    assert tokens.ensure_fresh(meta, "acme")["token"] == "old-access"
    assert fake.calls == []


# --------------------------------------------------------------------------- #
# routes and the scheduler path
# --------------------------------------------------------------------------- #
def _signup(app, email):
    from fastapi.testclient import TestClient

    c = TestClient(app, base_url="https://testserver")        # Secure cookies with a public origin
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c, r.json()


def test_connect_routes_drive_a_new_network_end_to_end(fake):
    """/connect/x/start → X consent URL with PKCE; the callback exchanges the code with
    the verifier, lists the profile and stores a sealed connection with expires_at."""
    from adpilot.api.app import app
    from adpilot.publish import connections

    _signup(app, "admin@x.com")
    owner, me = _signup(app, "o@x.com")
    nets = {n["name"]: n for n in owner.get("/connect/networks").json()["networks"]}
    assert set(NETWORKS) <= set(nets) and nets["x"]["pkce"] is True and nets["x"]["glyph"] == "X"
    url = owner.get("/connect/x/start").json()["url"]
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://x.com/i/oauth2/authorize?")
    assert q["client_id"] == ["x-id"] and q["code_challenge_method"] == ["S256"]
    assert q["scope"] == ["tweet.read tweet.write users.read media offline.access"]
    assert q["redirect_uri"] == [ORIGIN + "/connect/x/callback"]
    fake.on("POST", "https://api.x.com/2/oauth2/token",
            json={"access_token": "AT-1", "refresh_token": "RT-1", "expires_in": 7200, "scope": "tweet.write"})
    fake.on("GET", "https://api.x.com/2/users/me", json={"data": {"id": "777", "name": "Acme", "username": "acme"}})
    r = owner.get(f"/connect/x/callback?code=abc&state={q['state'][0]}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=x&status=connected"
    tok_call = fake.find("POST", "https://api.x.com/2/oauth2/token")[0]
    assert tok_call.form["code"] == "abc" and len(tok_call.form["code_verifier"]) >= 43
    conn = connections.get_connection("x", me["accountId"])
    assert conn["token"] == "AT-1" and conn["refresh_token"] == "RT-1" and conn["target"] == "777"
    assert conn["expires_at"] > time.time() + 7000 and conn["username"] == "acme"
    assert "AT-1" not in r.headers["location"]


def test_connect_start_refuses_an_unconfigured_network(fake, monkeypatch):
    from adpilot.api.app import app

    monkeypatch.delenv("THREADS_APP_SECRET")
    _signup(app, "admin@x.com")
    owner, _ = _signup(app, "o@x.com")
    r = owner.get("/connect/threads/start")
    assert r.status_code == 400 and "not configured" in r.json()["detail"]


def test_scheduler_publishes_through_a_new_connector_with_a_refreshed_token(fake):
    """publishers.publish_post resolves the connector from the registry, refreshes an
    expiring token first, and records the network's post id."""
    from adpilot.publish import publishers, scheduler

    _store_conn("x", account="acme", expires_at=time.time() + 30, target="777")
    _x_token_route(fake, access="fresh-AT")
    fake.on("POST", "https://api.x.com/2/tweets",
            handler=lambda call: (201, {"data": {"id": "1900", "text": call.json["text"]}}))
    rec = scheduler.save_post({"accountId": "acme", "brand": "acme", "platform": "x", "caption": "Hello",
                               "status": "pending"})
    res = publishers.publish_post(rec)
    assert res["ok"] is True and res["remote_id"] == "1900"
    tweet = fake.find("POST", "https://api.x.com/2/tweets")[0]
    assert tweet.headers["authorization"] == "Bearer fresh-AT"
    assert tweet.json == {"text": "Hello"}


def test_scheduler_reports_unknown_networks_cleanly(fake):
    from adpilot.publish import publishers

    _store_conn("myspace", account="acme")
    res = publishers.publish_post({"accountId": "acme", "platform": "myspace", "caption": "x"})
    assert res["ok"] is False and res["error"] == "not_implemented"
