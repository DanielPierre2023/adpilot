"""Regression tests for issues found in the independent review of the networks track:

* a post the network accepted (2xx) without returning an id is a success, never a
  retry (a retry would publish it twice);
* reconnecting keeps the page / board / channel the owner chose, when the sign-in can
  still post there;
* listing and choosing a TikTok target keeps the creator's open_id;
* a malformed network option fails the post with a clear message, and "false" means
  false for boolean options;
* an X post with media and no caption sends no empty ``text``;
* an already-signed /m/ URL is only used for the account that owns the media;
* GET /networks tells the panel whether the caller may manage connections.
"""
from __future__ import annotations

import time

import pytest

from adpilot.publish.base import PostPayload, Target, TokenSet
from networks_fake import MP4, PNG
from networks_fixtures import ORIGIN, env, fake, own_media  # noqa: F401  (fixtures)

PIN = "https://api.pinterest.com/v5"
TT = "https://open.tiktokapis.com/v2"


def _signup(app, email):
    from fastapi.testclient import TestClient

    c = TestClient(app, base_url="https://testserver")
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c, r.json()


@pytest.fixture()
def users(fake):
    from adpilot.api.app import app

    _signup(app, "admin@x.com")
    a, me_a = _signup(app, "a@x.com")
    return a, me_a["accountId"]


# --------------------------------------------------------------------------- #
# accepted without an id -> success, not a retry
# --------------------------------------------------------------------------- #
def test_post_accepted_without_id_is_not_retried(fake):
    from adpilot.publish import connections, publishers

    connections.save_connection({"platform": "x", "token": "AT", "target": "777"}, "acme")
    fake.on("POST", "https://api.x.com/2/tweets", status=201, json={"data": {}})
    res = publishers.publish_post({"accountId": "acme", "platform": "x", "caption": "Hi"})
    assert res["ok"] is True and not res.get("retry"), res
    assert res["remote_id"] is None and "accepted" in res["raw"]["note"]


@pytest.mark.parametrize("net,setup", [
    ("linkedin", lambda f: f.on("POST", "https://api.linkedin.com/rest/posts", status=201, json={})),
    ("pinterest", lambda f: f.on("POST", f"{PIN}/pins", status=201, json={})),
    ("google_business", lambda f: f.on("POST", "https://mybusiness.googleapis.com/v4/accounts/1/locations/2/localPosts",
                                       json={})),
])
def test_every_network_treats_an_accepted_post_without_id_as_posted(fake, net, setup):
    from adpilot.publish import base

    setup(fake)
    target = {"linkedin": "urn:li:organization:5", "pinterest": "123",
              "google_business": "accounts/1/locations/2"}[net]
    media = [{"type": "image", "url": "https://cdn.example/a.png"}] if net == "pinterest" else []
    res = base.get(net).publish(Target(id=target), "AT", PostPayload(caption="Hello", media_urls=media))
    assert res.ok is True and res.remote_id is None, res


def test_scheduler_keeps_an_accepted_post_posted_and_charged(fake):
    from adpilot import accounts
    from adpilot import entitlements as e
    from adpilot.publish import connections, publishers, scheduler

    accounts.get_or_create("acme")
    connections.save_connection({"platform": "x", "token": "AT", "target": "777"}, "acme")
    fake.on("POST", "https://api.x.com/2/tweets", status=201, json={"data": {}})
    scheduler.save_post({"accountId": "acme", "brand": "demo", "platform": "x", "caption": "p",
                         "status": "pending", "id": "p9"})
    scheduler.process_due(publisher=publishers.publish_post)
    post = scheduler.get_post("p9", "acme")
    assert post["status"] == "posted" and post.get("attempts") == 1
    assert len(fake.find("POST", "https://api.x.com/2/tweets")) == 1
    assert e.snapshot("acme")["publishes"]["used"] == 1


# --------------------------------------------------------------------------- #
# reconnect keeps the chosen target
# --------------------------------------------------------------------------- #
def _boards(fake, ids=("1", "2")):
    fake.on("GET", f"{PIN}/user_account", json={"username": "acme"})
    fake.on("GET", f"{PIN}/boards", json={"items": [{"id": i, "name": f"Board {i}"} for i in ids]})


def test_reconnect_keeps_the_chosen_board(fake):
    from adpilot.publish import base, connections

    connections.save_connection({"platform": "pinterest", "token": "OLD", "target": "2", "name": "Board 2"},
                                "acme")
    _boards(fake)
    base.get("pinterest").connect("acme", TokenSet(access_token="NEW", refresh_token="R"))
    conn = connections.get_connection("pinterest", "acme")
    assert conn["target"] == "2" and conn["token"] == "NEW"


def test_reconnect_falls_back_to_the_first_target_when_the_old_one_is_gone(fake):
    from adpilot.publish import base, connections

    connections.save_connection({"platform": "pinterest", "token": "OLD", "target": "9"}, "acme")
    _boards(fake)
    base.get("pinterest").connect("acme", TokenSet(access_token="NEW"))
    assert connections.get_connection("pinterest", "acme")["target"] == "1"


# --------------------------------------------------------------------------- #
# TikTok target keeps its open_id
# --------------------------------------------------------------------------- #
def test_tiktok_targets_keep_the_open_id(users, fake):
    a, aid = users
    from adpilot.publish import connections

    connections.save_connection({"platform": "tiktok", "token": "AT", "refresh_token": "RT",
                                 "target": "open-123", "name": "Acme",
                                 "expires_at": time.time() + 86000}, aid)
    fake.on("POST", f"{TT}/post/publish/creator_info/query/",
            json={"data": {"creator_username": "acme", "creator_nickname": "Acme",
                           "privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}})
    r = a.get("/networks/tiktok/targets")
    assert r.status_code == 200, r.text
    assert r.json()["targets"] == [{"id": "open-123", "name": "Acme", "kind": "creator", "selected": True}]
    assert a.post("/networks/tiktok/target", json={"id": "open-123"}).status_code == 200
    assert connections.get_connection("tiktok", aid)["target"] == "open-123"


# --------------------------------------------------------------------------- #
# options
# --------------------------------------------------------------------------- #
def test_malformed_option_fails_the_post_with_a_clear_message(fake, monkeypatch):
    from adpilot.publish import base

    pin = base.get("pinterest")

    def boom(*a, **k):
        return int("abc")

    monkeypatch.setattr(pin, "_publish", boom)
    res = pin.publish(Target(id="1"), "AT", PostPayload(caption="x"))
    assert res.ok is False and res.raw["error_kind"] == "permanent"
    assert "option" in res.error and "invalid literal" not in res.error


def test_boolean_options_read_false_strings_as_false():
    from adpilot.publish.networks.youtube import YouTubeConnector

    meta, _ = YouTubeConnector.metadata(PostPayload(caption="c", extra={"made_for_kids": "false",
                                                                         "shorts": "false"}), ai=True)
    assert meta["status"]["selfDeclaredMadeForKids"] is False
    assert "#Shorts" not in meta["snippet"]["title"]
    meta, _ = YouTubeConnector.metadata(PostPayload(caption="c", extra={"made_for_kids": "true"}), ai=True)
    assert meta["status"]["selfDeclaredMadeForKids"] is True


# --------------------------------------------------------------------------- #
# X: no empty text
# --------------------------------------------------------------------------- #
def test_x_media_post_without_caption_sends_no_empty_text(fake):
    from adpilot.publish import base

    url = own_media("image", "acme")
    fake.on("POST", "https://api.x.com/2/media/upload/initialize", json={"data": {"id": "55"}})
    fake.on("POST", "https://api.x.com/2/media/upload/55/append", json={})
    fake.on("POST", "https://api.x.com/2/media/upload/55/finalize", json={"data": {"id": "55"}})
    fake.on("POST", "https://api.x.com/2/tweets", status=201, json={"data": {"id": "9"}})
    res = base.get("x").publish(Target(id="1"), "AT", PostPayload(caption="", image_url=url))
    assert res.ok is True, res
    body = fake.find("POST", "https://api.x.com/2/tweets")[0].json
    assert "text" not in body and body["media"] == {"media_ids": ["55"]}


# --------------------------------------------------------------------------- #
# signed URLs only for their own account
# --------------------------------------------------------------------------- #
def test_signed_media_urls_are_used_only_for_the_owning_account(env):
    from adpilot import gallery, media_urls
    from adpilot.publish import publishers

    mid, _ = gallery.save(PNG, account_id="acme")
    rel = media_urls.sign(mid, "image", ttl=3600)
    absu = media_urls.absolute(rel)
    for u in (rel, absu):
        assert publishers._payload({"accountId": "acme", "image": u}).image_url == u
        assert publishers._payload({"accountId": "rival", "image": u}).image_url is None
        assert publishers._payload({"accountId": "rival", "media": [u]}).media_urls == []
    vid, _ = gallery.save_video(MP4, account_id="acme")
    vurl = media_urls.absolute(media_urls.sign(vid, "video", ttl=3600))
    assert publishers._payload({"accountId": "rival", "video": vurl}).video_url is None
    # an external https URL that is not on AdPilot's origin passes through
    assert publishers._payload({"accountId": "rival", "image": "https://cdn.example/a.png"}).image_url \
        == "https://cdn.example/a.png"
    assert absu.startswith(ORIGIN)


# --------------------------------------------------------------------------- #
# can_manage
# --------------------------------------------------------------------------- #
def test_networks_status_says_who_may_manage(fake, monkeypatch):
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient

    from adpilot.api import deps, routes_networks
    from adpilot.publish.networks import NETWORKS

    monkeypatch.setattr(deps, "_bootstrap_open", lambda: False)
    people = {"owner": {"id": "o", "role": "owner", "accountId": "acme", "permissions": []},
              "editor": {"id": "e", "role": "editor", "accountId": "acme", "permissions": []},
              "viewer": {"id": "v", "role": "viewer", "accountId": "acme", "permissions": []}}
    app = FastAPI()

    @app.middleware("http")
    async def fake_auth(request: Request, call_next):
        request.state.user = people[request.headers["x-test-user"]]
        return await call_next(request)

    app.include_router(routes_networks.router)
    c = TestClient(app)
    for who, can in (("owner", True), ("editor", False), ("viewer", False)):
        d = c.get("/networks", headers={"x-test-user": who}).json()
        assert d["can_manage"] is can and len(d["networks"]) == len(NETWORKS), who
    assert c.get("/networks/x/targets", headers={"x-test-user": "editor"}).status_code == 403


# --------------------------------------------------------------------------- #
# token refresh race across lock windows
# --------------------------------------------------------------------------- #
def test_a_refresh_refused_after_another_runner_rotated_the_token_keeps_the_connection(fake):
    """X rotates refresh tokens. A runner in the next lock window holding the old
    record is refused (its refresh token was just revoked by the first refresh); it must
    pick up the first runner's tokens, not mark the connection for reconnect."""
    from adpilot.publish import connections
    from adpilot.publish.networks import tokens

    now = time.time()
    conn = connections.save_connection({"platform": "x", "token": "old-access", "refresh_token": "old-refresh",
                                        "target": "777", "expires_at": now + 30}, "acme")
    conn = connections.get_connection("x", "acme")

    def token_endpoint(call):
        if call.form.get("refresh_token") == "old-refresh" and not token_endpoint.used:
            token_endpoint.used = True
            return 200, {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 7200}
        return 400, {"error": "invalid_request", "error_description": "Value passed for the token was invalid."}

    token_endpoint.used = False
    fake.on("POST", "https://api.x.com/2/oauth2/token", handler=token_endpoint)
    first = tokens.ensure_fresh(dict(conn), "acme", now=now)
    assert first["token"] == "new-access"
    second = tokens.ensure_fresh(dict(conn), "acme", now=now + 3 * tokens._LOCK_BUCKET_S)
    assert second["token"] == "new-access" and second.get("status") != "needs_reconnect"
    stored = connections.get_connection("x", "acme")
    assert stored["status"] == "connected" and stored["refresh_token"] == "new-refresh"


# --------------------------------------------------------------------------- #
# taking a published post down
# --------------------------------------------------------------------------- #
def test_delete_a_live_post_from_its_network(users, fake):
    a, aid = users
    from adpilot.publish import connections, scheduler

    connections.save_connection({"platform": "x", "token": "AT", "target": "777"}, aid)
    live = scheduler.save_post({"accountId": aid, "brand": "demo", "platform": "x", "caption": "p",
                                "status": "posted", "id": "live1", "result": {"ok": True, "remote_id": "1234"}})
    pending = scheduler.save_post({"accountId": aid, "brand": "demo", "platform": "x", "caption": "p",
                                   "status": "pending", "id": "pend1"})
    other = scheduler.save_post({"accountId": "rival", "brand": "demo", "platform": "x", "caption": "p",
                                 "status": "posted", "id": "rival1", "result": {"ok": True, "remote_id": "99"}})
    fake.on("DELETE", "https://api.x.com/2/tweets/1234", json={"data": {"deleted": True}})
    assert a.delete("/networks/x/posts/rival1").status_code == 404          # another account's post
    assert a.delete("/networks/pinterest/posts/live1").status_code == 404   # not that network's post
    assert a.delete("/networks/x/posts/pend1").status_code == 409           # not live yet
    r = a.delete("/networks/x/posts/live1")
    assert r.status_code == 200 and r.json() == {"ok": True, "network": "x", "post": "live1"}, r.text
    assert fake.find("DELETE", "https://api.x.com/2/tweets/1234")[0].headers["authorization"] == "Bearer AT"
    assert scheduler.get_post("live1", aid)["status"] == "removed"
    assert scheduler.get_post("rival1", "rival")["status"] == "posted"
    assert live and pending and other


def test_delete_on_a_network_without_a_delete_api_says_so(users, fake):
    a, aid = users
    from adpilot.publish import connections, scheduler

    connections.save_connection({"platform": "threads", "token": "AT", "target": "5",
                                 "expires_at": time.time() + 30 * 86400}, aid)
    scheduler.save_post({"accountId": aid, "brand": "demo", "platform": "threads", "caption": "p",
                         "status": "posted", "id": "th1", "result": {"ok": True, "remote_id": "88"}})
    r = a.delete("/networks/threads/posts/th1")
    assert r.status_code == 400 and "Threads" in r.json()["detail"]
    assert fake.calls == []
