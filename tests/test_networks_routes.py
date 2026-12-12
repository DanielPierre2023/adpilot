"""The /networks routes (status, target choice, disconnect), the publish path for the
new networks (/publish extras, own media signed per account, payload passthrough) and
the scheduler's retry of temporary failures."""
from __future__ import annotations

import time

import pytest

from adpilot.publish.networks import NETWORKS
from networks_fake import MP4, PNG
from networks_fixtures import ORIGIN, env, fake, own_media  # noqa: F401  (fixtures)

PIN = "https://api.pinterest.com/v5"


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


def _store(platform, account, **kw):
    from adpilot.publish import connections

    rec = {"platform": platform, "token": "AT-secret", "refresh_token": "RT-secret", "target": "1",
           "name": "Old board", **kw}
    return connections.save_connection(rec, account)


def _boards(fake):
    fake.on("GET", f"{PIN}/user_account", json={"username": "acme"})
    fake.on("GET", f"{PIN}/boards", json={"items": [{"id": "1", "name": "Old board"},
                                                     {"id": "2", "name": "Spring"}]})


# --------------------------------------------------------------------------- #
# /networks
# --------------------------------------------------------------------------- #
def test_networks_lists_every_network_and_only_the_callers_connection(users):
    a, aid, b, bid = users
    _store("pinterest", aid, expires_at=time.time() + 86400 * 20)
    rows = {n["name"]: n for n in a.get("/networks").json()["networks"]}
    assert list(rows) == list(NETWORKS)
    pin = rows["pinterest"]
    assert pin["configured"] is True and pin["glyph"] and pin["target_label"] == "Board"
    assert pin["connection"]["connected"] is True and pin["connection"]["target"] == "1"
    assert rows["x"]["connection"] is None
    body = a.get("/networks").text
    assert "AT-secret" not in body and "RT-secret" not in body
    other = {n["name"]: n for n in b.get("/networks").json()["networks"]}
    assert other["pinterest"]["connection"] is None                 # tenant isolation


def test_targets_list_and_choose_within_the_signed_in_account(users, fake):
    a, aid, b, bid = users
    _store("pinterest", aid)
    _boards(fake)
    r = a.get("/networks/pinterest/targets")
    assert r.status_code == 200, r.text
    assert r.json()["targets"] == [{"id": "1", "name": "Old board", "kind": "board", "selected": True},
                                   {"id": "2", "name": "Spring", "kind": "board", "selected": False}]
    assert all(c.headers["authorization"] == "Bearer AT-secret" for c in fake.calls)
    r = a.post("/networks/pinterest/target", json={"id": "2"})
    assert r.status_code == 200 and r.json()["connection"]["target"] == "2"
    assert "AT-secret" not in r.text
    from adpilot.publish import connections

    conn = connections.get_connection("pinterest", aid)
    assert conn["target"] == "2" and conn["name"] == "Spring"
    assert conn["token"] == "AT-secret" and conn["refresh_token"] == "RT-secret"   # kept, still sealed at rest
    # an id the sign-in cannot post to is refused
    r = a.post("/networks/pinterest/target", json={"id": "999"})
    assert r.status_code == 404 and connections.get_connection("pinterest", aid)["target"] == "2"
    # another account has no connection to re-point
    assert b.get("/networks/pinterest/targets").status_code == 409
    assert b.post("/networks/pinterest/target", json={"id": "2"}).status_code == 409


def test_targets_report_a_revoked_sign_in_as_409(users, fake):
    a, aid, _, _ = users
    _store("pinterest", aid)
    fake.on("GET", f"{PIN}/user_account", status=401, json={"code": 2, "message": "Authentication failed"})
    r = a.get("/networks/pinterest/targets")
    assert r.status_code == 409 and "Pinterest" in r.json()["detail"]


def test_unknown_network_and_disconnect(users):
    a, aid, _, _ = users
    assert a.get("/networks/myspace/targets").status_code == 404
    assert a.delete("/networks/meta/connections").status_code == 404      # Meta has its own routes
    _store("x", aid)
    assert a.delete("/networks/x/connections").json() == {"ok": True, "network": "x"}
    from adpilot.publish import connections

    assert connections.get_connection("x", aid) is None


# --------------------------------------------------------------------------- #
# /publish and the payload the connectors receive
# --------------------------------------------------------------------------- #
def test_publish_queues_new_networks_with_video_media_and_options(users):
    """POST /publish (the publish track's route) takes the new networks' fields: a
    video, a carousel given as URLs or {url, alt}, the format and flat network
    options. Posts need a connected destination and own media, like every network."""
    from adpilot import gallery

    a, aid, _, bid = users
    assert a.post("/brands", json={"name": "Demo", "slug": "demo"}).status_code == 200
    _store("pinterest", aid)
    vid, _ = gallery.save_video(MP4, account_id=aid)
    theirs, _ = gallery.save_video(MP4, account_id=bid)
    body = {"brand": "demo", "platform": "pinterest", "caption": "Hi", "video": f"/video/file/{vid}",
            "format": "video", "scheduled_for": "2099-01-01T09:00:00+00:00",
            "options": {"privacy_level": "SELF_ONLY", "ai_generated": True, "poll_budget_s": 300}}
    r = a.post("/publish", json={**body, "scheduled_for": "2027-06-01T09:00:00+00:00"})
    assert r.status_code == 200, r.text
    rec = r.json()["posts"][0]
    assert rec["platform"] == "pinterest" and rec["format"] == "post" and rec["status"] == "scheduled"
    assert rec["media"] == [{"type": "video", "media_id": vid, "bytes": len(MP4)}] or \
        rec["media"][0]["media_id"] == vid
    assert rec["options"] == {"privacy_level": "SELF_ONLY", "ai_generated": True}   # runner tuning dropped
    car = a.post("/publish", json={"brand": "demo", "platform": "pinterest", "caption": "Hi", "dry_run": True,
                                   "media": ["https://cdn.example/a.png",
                                             {"url": "https://cdn.example/b.png", "alt": "B"}]})
    assert car.status_code == 200, car.text
    d = car.json()["destinations"][0]
    assert d["format"] == "carousel" and d["network"] == "pinterest" and not d["issues"]
    for bad in ({"options": {"Bad Key": 1}}, {"options": {"x": {"nested": 1}}}, {"format": "hologram"},
                {"media": [{"url": "https://cdn.example/a.png", "type": "pdf"}]}, {"platform": "myspace"},
                {"video": f"/video/file/{theirs}"}):                    # another workspace's media
        body = {"brand": "demo", "platform": "pinterest", "caption": "Hi", **bad}
        assert a.post("/publish", json=body).status_code in (400, 422), bad


def test_payload_signs_own_media_only_for_the_posts_account(env):
    from adpilot import gallery
    from adpilot.publish import publishers

    img, _ = gallery.save(PNG, account_id="acme")
    vid, _ = gallery.save_video(MP4, account_id="acme")
    p = publishers._payload({"accountId": "acme", "caption": "c", "image": f"/gallery/{img}.png",
                             "video": f"{ORIGIN}/video/file/{vid}", "options": {"privacy_level": "SELF_ONLY"},
                             "media": [f"/gallery/{img}.png", "https://cdn.example/x.mp4", "http://plain/a.png"],
                             "format": "reel"})
    assert p.image_url.startswith(f"{ORIGIN}/m/image/{img}?exp=") and "sig=" in p.image_url
    assert p.video_url.startswith(f"{ORIGIN}/m/video/{vid}?exp=")
    assert [m["type"] for m in p.media_urls] == ["image", "video"]           # plain http is dropped
    assert p.extra == {"privacy_level": "SELF_ONLY"} and p.format == "reel"
    from adpilot.publish.networks import _media

    assert _media.load(p.video_url, kind="video", max_bytes=10 * 1024 * 1024).data == MP4
    # another workspace's media id never becomes a signed URL
    q = publishers._payload({"accountId": "rival", "caption": "c", "image": f"/gallery/{img}.png",
                             "video": f"/video/file/{vid}"})
    assert q.image_url is None and q.video_url is None
    # a foreign host serving an own-looking path is an external URL, not own media
    r = publishers._payload({"accountId": "rival", "image": f"https://evil.example/gallery/{img}.png"})
    assert r.image_url == f"https://evil.example/gallery/{img}.png"


def test_scheduler_publishes_own_video_to_youtube_end_to_end(fake):
    from adpilot import gallery
    from adpilot.publish import connections, publishers, scheduler

    vid, _ = gallery.save_video(MP4, account_id="acme")
    connections.save_connection({"platform": "youtube", "token": "ya29", "target": "UC1", "name": "Acme TV",
                                 "expires_at": time.time() + 3000}, "acme")
    up = "https://www.googleapis.com/upload/youtube/v3/videos"
    session = up + "?upload_id=s1"
    fake.on("POST", up, headers={"location": session})
    fake.on("PUT", up, json={"id": "abcdefghijk"})
    rec = scheduler.save_post({"accountId": "acme", "brand": "demo", "platform": "youtube", "caption": "Spring",
                               "video": f"/video/file/{vid}", "format": "short", "status": "pending"})
    res = publishers.publish_post(rec)
    assert res["ok"] is True and res["remote_id"] == "abcdefghijk", res
    assert fake.find("PUT", up)[0].body == MP4


# --------------------------------------------------------------------------- #
# scheduler retries
# --------------------------------------------------------------------------- #
def _acct(account="acme"):
    from adpilot import accounts

    accounts.get_or_create(account)


def test_temporary_failures_are_retried_with_backoff_then_fail(env):
    from adpilot import entitlements as e
    from adpilot.publish import scheduler

    _acct()
    scheduler.save_post({"accountId": "acme", "brand": "demo", "platform": "x", "caption": "p",
                         "status": "pending", "id": "p1"})
    outcomes = []

    def publisher(rec):
        outcomes.append(rec.get("attempts", 0))
        return {"ok": False, "error": "X rate limit reached", "error_kind": "rate", "retry": True,
                "retry_after": 30}

    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    for i in range(scheduler.MAX_ATTEMPTS):
        scheduler.process_due(now=now + timedelta(days=i + 1), publisher=publisher)
        post = scheduler.get_post("p1", "acme")
        if i < scheduler.MAX_ATTEMPTS - 1:
            assert post["status"] == "retrying" and post["attempts"] == i + 1
            assert post["error"] == "X rate limit reached"
    assert outcomes == list(range(1, scheduler.MAX_ATTEMPTS + 1))
    post = scheduler.get_post("p1", "acme")
    assert post["status"] == "failed" and post["result"]["error_kind"] == "rate" and post["dead_letter"]
    assert e.snapshot("acme")["publishes"]["used"] == 0                    # every attempt refunded


def test_retry_backoff_and_permanent_failures(env):
    from adpilot.publish import scheduler

    assert scheduler._backoff(1) == scheduler.BACKOFF_BASE_S
    assert scheduler._backoff(2) == 2 * scheduler.BACKOFF_BASE_S
    assert scheduler._backoff(1, retry_after=3600) == 3600                 # the network's hint wins
    assert scheduler._backoff(30) == scheduler.BACKOFF_MAX_S


def test_connector_failures_carry_the_retry_hint(fake):
    from adpilot.publish import connections, publishers

    connections.save_connection({"platform": "x", "token": "AT", "target": "777"}, "acme")
    fake.on("POST", "https://api.x.com/2/tweets", status=429, json={"title": "Too Many Requests"},
            headers={"retry-after": "60"})
    res = publishers.publish_post({"accountId": "acme", "platform": "x", "caption": "Hi"})
    assert res["ok"] is False and res["retry"] is True and res["error_kind"] == "rate"
    assert res["retry_after"] == 60
    fake.routes.clear()
    fake.on("POST", "https://api.x.com/2/tweets", status=401, json={"title": "Unauthorized"})
    res = publishers.publish_post({"accountId": "acme", "platform": "x", "caption": "Hi"})
    assert res["retry"] is False and res["needs_connect"] is True


def test_worker_hands_every_network_credential_to_the_container():
    """The Cloudflare Worker copies only allow-listed env names into the container; a
    network whose credentials are missing from that list could never be configured."""
    import re
    from pathlib import Path

    from adpilot.publish import base

    src = (Path(__file__).resolve().parent.parent / "deploy" / "cloudflare" / "worker" / "index.ts").read_text()
    block = src[src.index("CONTAINER_ENV_KEYS"):src.index("];", src.index("CONTAINER_ENV_KEYS"))]
    allowed = set(re.findall(r'"([A-Z0-9_]+)"', block))
    for name in NETWORKS:
        c = base.get(name)
        assert c.client_id_env in allowed and c.client_secret_env in allowed, name
    for extra in ("LINKEDIN_API_VERSION", "TIKTOK_PULL_FROM_URL", "TIKTOK_DEFAULT_PRIVACY",
                  "ADPILOT_PUBLISH_MAX_VIDEO_MB", "REDDIT_USER_AGENT", "REDDIT_API_APPROVED",
                  "SNAPCHAT_PUBLIC_PROFILE_APPROVED", "SNAPCHAT_DEFAULT_LOCALE"):
        assert extra in allowed


def test_pasted_tokens_are_refused_for_oauth_networks(users):
    """LinkedIn, TikTok and X connect only through their OAuth flow (verified target,
    refresh); the legacy paste route still serves Meta / Instagram."""
    a, aid, _, _ = users
    for p in ("linkedin", "tiktok", "x"):
        r = a.post(f"/connections/{p}", json={"target": "urn:li:organization:1", "token": "pasted"})
        assert r.status_code == 400 and "Connect button" in r.json()["detail"], p
    from adpilot.publish import connections

    assert connections.get_connection("x", aid) is None
    assert a.post("/connections/meta", json={"target": "123", "token": "page-token"}).status_code == 200
