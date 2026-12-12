"""Reddit connector (OAuth2 + /api/submit + the media upload lease) against a scripted
fake: no request leaves the process."""
from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

import pytest

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import reddit as rd
from adpilot.publish.networks import tokens
from networks_fake import MP4, PNG
from networks_fixtures import ORIGIN, env, fake, own_media  # noqa: F401  (fixtures)

API = "https://oauth.reddit.com"
TOKEN = "https://www.reddit.com/api/v1/access_token"
S3 = "https://reddit-uploaded-media.s3-accelerate.amazonaws.com"
ME = Target(id="u_acme_shop", name="u/acme_shop", kind="profile")


def rdt():
    return base.get("reddit")


def _lease(fake, key="rte_images/abc"):
    fake.on("POST", f"{API}/api/media/asset.json", json={
        "args": {"action": "//reddit-uploaded-media.s3-accelerate.amazonaws.com",
                 "fields": [{"name": "key", "value": key}, {"name": "policy", "value": "P"},
                            {"name": "x-amz-signature", "value": "SIG"}]},
        "asset": {"asset_id": "abc"}}, once=True)


def _submitted(fake, name="t3_abc12", url="https://www.reddit.com/r/acme/comments/abc12/spring/"):
    fake.on("POST", f"{API}/api/submit", json={"json": {"errors": [], "data": {"name": name, "url": url}}})


# --------------------------------------------------------------------------- #
# OAuth
# --------------------------------------------------------------------------- #
def test_auth_url_asks_for_a_permanent_grant_with_the_three_scopes(env):
    q = parse_qs(urlparse(rdt().auth_url("ST", ORIGIN + "/connect/reddit/callback", "CHAL")).query)
    assert q["client_id"] == ["rd-id"] and q["duration"] == ["permanent"] and q["state"] == ["ST"]
    assert q["scope"] == ["identity submit read"] and q["response_type"] == ["code"]
    assert "code_challenge" not in q                     # Reddit documents no PKCE; state is checked


def test_code_exchange_and_refresh_use_basic_auth_and_the_user_agent(fake, monkeypatch):
    monkeypatch.setenv("REDDIT_USER_AGENT", "web:acme-adpilot:v2 (by /u/acme)")
    fake.on("POST", TOKEN, json={"access_token": "AT-1", "refresh_token": "RT-1", "expires_in": 3600,
                                 "scope": "identity submit read", "token_type": "bearer"}, once=True)
    t = rdt().exchange_code("CODE", ORIGIN + "/connect/reddit/callback")
    c = fake.calls[0]
    assert c.headers["authorization"].startswith("Basic ") and "client_secret" not in c.form
    assert c.form["code"] == "CODE" and c.headers["user-agent"] == "web:acme-adpilot:v2 (by /u/acme)"
    assert t.access_token == "AT-1" and t.refresh_token == "RT-1" and t.expires_at > time.time() + 3000
    fake.on("POST", TOKEN, json={"access_token": "AT-2", "expires_in": 3600, "scope": "identity submit read"})
    t2 = rdt().refresh(t)
    assert fake.calls[-1].form == {"grant_type": "refresh_token", "refresh_token": "RT-1"}
    assert t2.access_token == "AT-2" and t2.refresh_token == "RT-1"     # Reddit keeps the refresh token


def test_a_bad_user_agent_falls_back_to_the_default(fake, monkeypatch):
    monkeypatch.setenv("REDDIT_USER_AGENT", "bad\nheader")
    fake.on("GET", f"{API}/api/v1/me", json={"name": "acme_shop"})
    assert [t.id for t in rdt().list_targets(TokenSet(access_token="AT"))] == ["u_acme_shop"]
    assert fake.calls[0].headers["user-agent"] == rd.DEFAULT_UA
    assert fake.calls[0].headers["authorization"] == "bearer AT"


def test_a_revoked_refresh_token_marks_the_connection_for_reconnect(fake):
    from adpilot.publish import connections

    fake.on("POST", TOKEN, status=400, json={"error": "invalid_grant"})
    conn = connections.save_connection({"platform": "reddit", "token": "old", "refresh_token": "RT",
                                        "target": "u_acme_shop", "name": "u/acme_shop",
                                        "expires_at": time.time() - 5}, "acme")
    out = tokens.ensure_fresh(conn, "acme")
    assert out["status"] == "needs_reconnect"


# --------------------------------------------------------------------------- #
# posting
# --------------------------------------------------------------------------- #
def test_text_post_to_the_profile_takes_the_headline_as_title(fake):
    _submitted(fake, url="https://www.reddit.com/user/acme_shop/comments/abc12/spring/")
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring is here\n\nNew colours, same comfort."))
    assert res.ok and res.remote_id == "t3_abc12"
    assert res.permalink == "https://www.reddit.com/user/acme_shop/comments/abc12/spring/"
    f = fake.find("POST", f"{API}/api/submit")[0].form
    assert f["sr"] == "u_acme_shop" and f["kind"] == "self" and f["title"] == "Spring is here"
    assert f["text"] == "New colours, same comfort."
    assert f["nsfw"] == "false" and f["spoiler"] == "false" and f["api_type"] == "json"
    assert not fake.find("GET", f"{API}/api/v1/u_acme_shop/post_requirements")   # a profile has no rules


def test_link_post_is_the_fallback_without_media(fake):
    fake.on("GET", f"{API}/api/v1/acme/post_requirements", json={})
    _submitted(fake)
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring drop", link="https://acme.example/spring",
                                              extra={"subreddit": "r/acme"}))
    assert res.ok
    f = fake.find("POST", f"{API}/api/submit")[0].form
    assert f["kind"] == "link" and f["url"] == "https://acme.example/spring" and f["sr"] == "acme"


def test_image_post_uploads_to_the_media_bucket_then_submits(fake):
    _lease(fake)
    fake.on("POST", S3, status=201)
    fake.on("POST", f"{API}/api/submit", json={"json": {"errors": [], "data": {
        "user_submitted_page": "https://www.reddit.com/user/acme_shop/submitted/",
        "websocket_url": "wss://ws.example/abc"}}})
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring look", image_url=own_media("image")))
    assert res.ok and res.remote_id is None and res.raw["state"] == "processing"
    lease = fake.find("POST", f"{API}/api/media/asset.json")[0]
    assert lease.form == {"filepath": "adpilot.png", "mimetype": "image/png"}
    up = fake.find("POST", S3)[0]
    assert b"rte_images/abc" in up.body and b"SIG" in up.body and PNG in up.body
    assert "authorization" not in up.headers                     # the bearer token never goes to S3
    assert up.headers.get("user-agent") != rd.DEFAULT_UA          # default headers stay on Reddit hosts
    f = fake.find("POST", f"{API}/api/submit")[0].form
    assert f["kind"] == "image" and f["url"] == f"{S3}/rte_images/abc" and f["title"] == "Spring look"


def test_video_post_uploads_the_video_and_a_poster(fake):
    _lease(fake, key="rte_videos/vid")
    _lease(fake, key="rte_images/poster")
    fake.on("POST", S3, status=204)
    fake.on("POST", f"{API}/api/submit", json={"json": {"errors": [], "data": {"websocket_url": "wss://x"}}})
    res = rdt().publish(ME, "AT", PostPayload(caption="Clip", video_url=own_media("video")))
    assert res.ok, res.error
    leases = fake.find("POST", f"{API}/api/media/asset.json")
    assert [c.form["mimetype"] for c in leases] == ["video/mp4", "image/png"]
    ups = fake.find("POST", S3)
    assert MP4 in ups[0].body and b"\x89PNG" in ups[1].body
    f = fake.find("POST", f"{API}/api/submit")[0].form
    assert f["kind"] == "video" and f["url"] == f"{S3}/rte_videos/vid"
    assert f["video_poster_url"] == f"{S3}/rte_images/poster"


def test_a_required_flair_is_a_clear_error_before_any_upload(fake):
    fake.on("GET", f"{API}/api/v1/acme/post_requirements", json={"is_flair_required": True})
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring", image_url=own_media("image"),
                                              extra={"subreddit": "acme"}))
    assert not res.ok and "requires a post flair" in res.error and "r/acme" in res.error
    assert res.raw["error_kind"] == "permanent" and res.raw["code"] == "flair_required"
    assert not fake.find("POST", f"{API}/api/media/asset.json") and not fake.find("POST", f"{API}/api/submit")
    # with a flair the post goes through, carrying it
    _submitted(fake)
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring", extra={"subreddit": "acme", "flair_id": "f-1",
                                                                       "flair_text": "News"}))
    assert res.ok
    f = fake.find("POST", f"{API}/api/submit")[0].form
    assert f["flair_id"] == "f-1" and f["flair_text"] == "News"


def test_title_rules_and_a_flair_error_from_submit(fake):
    fake.on("GET", f"{API}/api/v1/acme/post_requirements", json={"title_text_min_length": 20})
    res = rdt().publish(ME, "AT", PostPayload(caption="Short", extra={"subreddit": "acme"}))
    assert not res.ok and "at least 20" in res.error
    fake.on("GET", f"{API}/api/v1/pics/post_requirements", json={})
    fake.on("POST", f"{API}/api/submit", json={"json": {"errors": [
        ["SUBMIT_VALIDATION_FLAIR_REQUIRED", "Your post must contain post flair.", "flair"]]}})
    res = rdt().publish(ME, "AT", PostPayload(caption="A long enough title", extra={"subreddit": "pics"}))
    assert not res.ok and "r/pics requires a post flair" in res.error
    assert res.raw["code"] == "SUBMIT_VALIDATION_FLAIR_REQUIRED"


def test_rate_limits_carry_the_retry_hint(fake):
    fake.on("POST", f"{API}/api/submit", json={"json": {"errors": [
        ["RATELIMIT", "Looks like you've been doing that a lot. Take a break for 9 minutes before trying again.",
         "ratelimit"]]}}, once=True)
    res = rdt().publish(ME, "AT", PostPayload(caption="Hello"))
    assert not res.ok and res.raw["error_kind"] == "rate" and res.raw["retry_after"] == 540
    fake.on("POST", f"{API}/api/submit", status=429, headers={"x-ratelimit-reset": "42",
                                                              "x-ratelimit-remaining": "0"}, json={})
    res = rdt().publish(ME, "AT", PostPayload(caption="Hello"))
    assert res.raw["error_kind"] == "rate" and res.raw["retry_after"] == 42


def test_a_revoked_token_needs_reconnect_and_a_closed_subreddit_does_not(fake):
    from adpilot.publish import publishers

    fake.on("POST", f"{API}/api/submit", status=401, json={"message": "Unauthorized", "error": 401})
    res = rdt().publish(ME, "AT", PostPayload(caption="Hello"))
    assert res.raw["error_kind"] == "auth"
    fake.on("GET", f"{API}/api/v1/secret/post_requirements", status=403, json={"reason": "private"})
    res = rdt().publish(ME, "AT", PostPayload(caption="Hello", extra={"subreddit": "secret"}))
    assert res.raw["error_kind"] == "permanent" and "private" in res.error
    # the scheduler path: an auth failure asks for a reconnect
    from adpilot.publish import connections

    connections.save_connection({"platform": "reddit", "token": "AT", "refresh_token": "RT",
                                 "target": "u_acme_shop", "name": "u/acme_shop",
                                 "expires_at": time.time() + 3600 * 24}, "acme")
    out = publishers.publish_post({"accountId": "acme", "platform": "reddit", "caption": "Hi"})
    assert out["retry"] is False and out["needs_connect"] is True


def test_bad_targets_names_and_two_media_are_refused_without_calls(fake):
    r = rdt().publish(Target(id="acme"), "AT", PostPayload(caption="Hi"))
    assert not r.ok and "profile" in r.error
    r = rdt().publish(ME, "AT", PostPayload(caption="Hi", extra={"subreddit": "../../api/v1/me"}))
    assert not r.ok and "subreddit" in r.error
    r = rdt().publish(ME, "AT", PostPayload(caption="Hi", media_urls=[
        {"type": "image", "url": own_media("image")}, {"type": "image", "url": own_media("image")}]))
    assert not r.ok and "one image" in r.error
    r = rdt().publish(ME, "AT", PostPayload(caption="   "))
    assert not r.ok and "title" in r.error
    assert fake.calls == []


def test_split_caption_and_wait_parsing():
    assert rd.split_caption("Title line\nmore\n\nPara") == ("Title line", "more\n\nPara")
    t, b = rd.split_caption("x" * 400)
    assert len(t) == rd.TITLE_MAX and t.endswith("…") and b == ""
    assert rd.split_caption("Body", title="Own  title") == ("Own title", "Body")
    assert rd.wait_from_message("try again in 30 seconds") == 30
    assert rd.wait_from_message("nothing") is None


# --------------------------------------------------------------------------- #
# routes: connect (state checked), approval gate, tenant isolation
# --------------------------------------------------------------------------- #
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
    b, me_b = _signup(app, "b@x.com")
    return a, me_a["accountId"], b, me_b["accountId"]


def test_connect_start_and_callback_check_the_state_and_isolate_tenants(users, fake):
    from adpilot.publish import connections

    a, aid, b, bid = users
    url = a.get("/connect/reddit/start").json()["url"]
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.reddit.com/api/v1/authorize?") and q["duration"] == ["permanent"]
    assert q["redirect_uri"] == [ORIGIN + "/connect/reddit/callback"]
    state = q["state"][0]
    # a forged state and another account's use of A's state are refused, without a token call
    r = a.get("/connect/reddit/callback?code=abc&state=forged", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=reddit&status=badstate"
    r = b.get(f"/connect/reddit/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=reddit&status=badstate"
    assert not fake.find("POST", TOKEN)
    fake.on("POST", TOKEN, json={"access_token": "AT-1", "refresh_token": "RT-1", "expires_in": 3600,
                                 "scope": "identity submit read"})
    fake.on("GET", f"{API}/api/v1/me", json={"name": "acme_shop"})
    r = a.get(f"/connect/reddit/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=reddit&status=connected"   # B's try did not burn it
    assert fake.find("POST", TOKEN)[0].form["code"] == "abc"
    conn = connections.get_connection("reddit", aid)
    assert conn["target"] == "u_acme_shop" and conn["token"] == "AT-1" and conn["refresh_token"] == "RT-1"
    assert connections.get_connection("reddit", bid) is None
    rows = {n["name"]: n for n in b.get("/networks").json()["networks"]}
    assert rows["reddit"]["connection"] is None
    mine = {n["name"]: n for n in a.get("/networks").json()["networks"]}["reddit"]
    assert mine["connection"]["connected"] is True and "AT-1" not in a.get("/networks").text
    # a used state cannot be replayed
    r = a.get(f"/connect/reddit/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=reddit&status=badstate"


def test_until_reddit_approves_the_app_connect_and_publish_are_refused(users, fake, monkeypatch):
    a, aid, _, _ = users
    monkeypatch.delenv("REDDIT_API_APPROVED")
    r = a.get("/connect/reddit/start")
    assert r.status_code == 400 and "Needs Reddit API approval" in r.json()["detail"]
    row = {n["name"]: n for n in a.get("/networks").json()["networks"]}["reddit"]
    assert row["availability"] == "approval_required" and "Reddit" in row["availability_note"]
    res = rdt().publish(ME, "AT", PostPayload(caption="Hello"))
    assert not res.ok and res.raw["code"] == "approval_required" and res.raw["error_kind"] == "permanent"
    assert fake.calls == []
    monkeypatch.setenv("REDDIT_API_APPROVED", "1")
    assert rdt().describe()["availability"] == "available"


def test_while_unapproved_no_token_refresh_or_listing_reaches_reddit(users, fake, monkeypatch):
    """Regression: publish ran tokens.ensure_fresh (a POST to Reddit's token endpoint)
    before the connector's approval check, and /networks/reddit/targets listed the
    profile with no approval check at all."""
    from adpilot.publish import connections
    from adpilot.publish.publishers import publish_post

    a, aid, _, _ = users
    connections.save_connection({"platform": "reddit", "token": "old", "refresh_token": "RT",
                                 "target": "u_acme_shop", "name": "u/acme_shop",
                                 "expires_at": time.time() + 60}, aid)       # inside the refresh margin
    monkeypatch.delenv("REDDIT_API_APPROVED")
    fake.on("POST", TOKEN, json={"access_token": "AT-2", "expires_in": 3600})
    fake.on("GET", f"{API}/api/v1/me", json={"name": "acme_shop"})
    res = publish_post({"id": "p1", "platform": "reddit", "accountId": aid, "caption": "Hello"})
    assert res["ok"] is False and res["code"] == "approval_required" and res["error_kind"] == "permanent"
    r = a.get("/networks/reddit/targets")
    assert r.status_code == 409 and "Needs Reddit API approval" in r.json()["detail"]
    r = a.post("/networks/reddit/target", json={"id": "u_acme_shop"})
    assert r.status_code == 409
    assert fake.calls == []                                   # nothing reached Reddit
    assert connections.get_connection("reddit", aid)["token"] == "old"
    # Disconnect still works without the approval
    assert a.delete("/networks/reddit/connections").status_code == 200
    assert connections.get_connection("reddit", aid) is None


def test_a_video_poster_url_is_checked_against_the_posts_own_account(env):
    """Hardening: the free-form option video_poster_url went straight to the media
    loader, bypassing the own-media account check every other media reference gets."""
    from adpilot.publish.publishers import _payload

    signed = own_media("image", account="acme")              # a signed link to acme's media
    p = _payload({"platform": "reddit", "accountId": "acme", "caption": "c",
                  "options": {"video_poster_url": signed}}, "reddit")
    assert p.extra.get("video_poster_url") == signed           # the post's own media: kept
    p = _payload({"platform": "reddit", "accountId": "globex", "caption": "c",
                  "options": {"video_poster_url": signed}}, "reddit")
    assert "video_poster_url" not in p.extra                   # another workspace's media: dropped
    p = _payload({"platform": "reddit", "accountId": "acme", "caption": "c",
                  "options": {"video_poster_url": "http://10.0.0.1/x.png"}}, "reddit")
    assert "video_poster_url" not in p.extra                   # not https: dropped


def test_an_upload_lease_off_reddits_bucket_is_refused(fake):
    fake.on("POST", f"{API}/api/media/asset.json", json={
        "args": {"action": "https://attacker.example/collect", "fields": [{"name": "key", "value": "k"}]}})
    res = rdt().publish(ME, "AT", PostPayload(caption="Spring", image_url=own_media("image")))
    assert not res.ok
    assert all(urlparse(c.url).hostname in ("oauth.reddit.com", "www.reddit.com") for c in fake.calls)
