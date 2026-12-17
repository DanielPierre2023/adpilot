"""Facebook Pages + Instagram publishing on the NetworkConnector contract, the post
queue (claim, retries, dead-letter, native scheduling) and the publish API.

Every Graph call goes to tests/graph_fake.py (an httpx MockTransport): nothing
reaches Meta and nothing is ever posted.
"""
from __future__ import annotations

import io
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from graph_fake import FakeGraph, graph_error

ORIGIN = "https://app.example.test"


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    monkeypatch.delenv("ADPILOT_FB_NATIVE_SCHEDULE", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish.meta import INSTAGRAM

    monkeypatch.setattr(INSTAGRAM, "sleep", lambda s: None)
    fake = FakeGraph(monkeypatch)
    from adpilot.api.app import app

    c = TestClient(app)
    c.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example", "languages": ["en"]})
    return c, fake


def _L(caption: str) -> str:
    """A media post's caption as it goes out: the brand site on a "find out more" line
    (adpilot/publish/link_line.py), since a photo or video post can carry no link card."""
    from adpilot.publish import link_line

    return link_line.apply(caption, "https://demo.example", "en")


def _png(w=1080, h=1350) -> bytes:
    from PIL import Image

    b = io.BytesIO()
    Image.new("RGBA", (w, h), (10, 120, 140, 255)).save(b, format="PNG")
    return b.getvalue()


def _image(account=None, w=1080, h=1350) -> str:
    from adpilot import gallery

    return gallery.save(_png(w, h), account)[1]


def _connect(account="default", page="111", ig="1784", name="Page One"):
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": f"PT-{page}", "target": page, "name": name,
                                 "kind": "page"}, account)
    if ig:
        connections.save_connection({"platform": "instagram", "token": f"PT-{page}", "target": ig,
                                     "name": "@demo", "kind": "ig_business", "parent": f"meta:{page}"}, account)
    connections.invalidate()


def _ig_happy(fake, ig="1784", container="C1", media="M1"):
    fake.on("GET", f"{ig}/content_publishing_limit", {"data": [{"quota_usage": 2, "config": {"quota_total": 100}}]})
    fake.on("POST", f"{ig}/media", {"id": container})
    fake.on("GET", container, {"status_code": "FINISHED"})
    fake.on("POST", f"{ig}/media_publish", {"id": media})
    fake.on("GET", media, {"permalink": f"https://www.instagram.com/p/{media}/"})


def _mp4(seconds: float, w=1080, h=1920) -> bytes:
    import struct

    def box(t, payload):
        return struct.pack(">I4s", 8 + len(payload), t) + payload

    mvhd = box(b"mvhd", bytes(4) + struct.pack(">IIII", 0, 0, 1000, int(seconds * 1000)) + bytes(80))
    tkhd = box(b"tkhd", bytes(76) + struct.pack(">II", w << 16, h << 16))
    return box(b"ftyp", b"isom") + box(b"moov", mvhd + box(b"trak", tkhd))


# --------------------------------------------------------------------------- #
# Facebook connector
# --------------------------------------------------------------------------- #
def test_facebook_photo_post_reads_permalink(env):
    c, fake = env
    _connect()
    # one picture + the brand's site = a link post is tried first; here Facebook refuses the
    # creative on the card (the domain is not the Page's), so the photo post follows
    fake.on("POST", "111/feed", graph_error(100, "(#100) Only owners of the URL have the ability to specify "
                                                "the picture, name, thumbnail or description params."))
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    img = _image()
    r = c.post("/publish", json={"brand": "demo", "caption": "Hi", "media": [{"url": img}],
                                 "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["remote_id"] == "111_9"
    assert post["permalink"] == "https://www.facebook.com/111/posts/9"
    sent = fake.sent("POST", "111/photos")[0]
    assert sent["url"].startswith(ORIGIN + "/m/image/") and "sig=" in sent["url"]
    assert sent["caption"] == _L("Hi") and sent["access_token"] == "PT-111"   # the brand site, behind a CTA
    assert "published" not in sent and "scheduled_publish_time" not in sent
    # the signed URL really serves the bytes, with no session
    path = sent["url"][len(ORIGIN):]
    got = TestClient(c.app).get(path)
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"


def test_facebook_multi_photo_uses_attached_media(env):
    import json

    c, fake = env
    _connect()
    fake.on("POST", "111/photos", [{"id": "a"}, {"id": "b"}])
    fake.on("POST", "111/feed", {"id": "111_5"})
    fake.on("GET", "111_5", {"permalink_url": "/111/posts/5"})
    r = c.post("/publish", json={"brand": "demo", "caption": "Two", "destinations": ["meta:111"],
                                 "media": [{"url": _image()}, {"url": _image()}]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "carousel"
    assert post["permalink"] == "https://www.facebook.com/111/posts/5"
    photos = fake.sent("POST", "111/photos")
    assert [p["published"] for p in photos] == ["false", "false"] and "temporary" not in photos[0]
    feed = fake.sent("POST", "111/feed")[0]
    assert json.loads(feed["attached_media[0]"]) == {"media_fbid": "a"}
    assert json.loads(feed["attached_media[1]"]) == {"media_fbid": "b"} and feed["message"] == _L("Two")


def test_facebook_video_and_link_posts(env):
    from adpilot import gallery

    c, fake = env
    _connect()
    vid = gallery.save_video(_mp4(20), None)[1]
    fake.on("POST", "111/videos", {"id": "v1"})
    fake.on("GET", "v1", {"permalink_url": "/demo/videos/v1/"})
    r = c.post("/publish", json={"brand": "demo", "caption": "Watch", "destinations": ["meta:111"],
                                 "media": [{"url": vid}]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["permalink"] == "https://www.facebook.com/demo/videos/v1/"
    sent = fake.sent("POST", "111/videos")[0]
    assert sent["file_url"].startswith(ORIGIN + "/m/video/") and sent["description"] == _L("Watch")
    assert post["media"][0]["duration"] == 20.0
    fake.on("POST", "111/feed", {"id": "111_7"})
    fake.on("GET", "111_7", {"permalink_url": "https://www.facebook.com/111/posts/7"})
    r = c.post("/publish", json={"brand": "demo", "caption": "Read", "link": "https://demo.example/x",
                                 "destinations": ["meta:111"]})
    assert r.json()["posts"][0]["status"] == "posted"
    assert fake.sent("POST", "111/feed")[0]["link"] == "https://demo.example/x"


def test_facebook_connector_never_sends_a_past_or_too_near_schedule(env):
    from adpilot.publish import base
    from adpilot.publish.meta import META

    _c, fake = env
    for when in (int(time.time()) - 60, int(time.time()) + 120, int(time.time()) + 31 * 86400):
        res = META.publish(base.Target(id="111"), "tok", base.PostPayload(caption="x", scheduled_unix=when))
        assert res.ok is False
    assert fake.calls == []


# --------------------------------------------------------------------------- #
# Facebook scheduling: native handoff vs publish-at-due (PUB-05)
# --------------------------------------------------------------------------- #
def test_scheduled_facebook_post_is_handed_to_facebook(env):
    c, fake = env
    _connect()
    fake.on("POST", "111/feed", {"id": "111_8"})
    when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0)
    r = c.post("/publish", json={"brand": "demo", "caption": "Later", "destinations": ["meta:111"],
                                 "scheduled_for": when.isoformat()})
    post = r.json()["posts"][0]
    assert post["status"] == "scheduled_remote" and post["remote_id"] == "111_8" and post["native"] is True
    sent = fake.sent("POST", "111/feed")[0]
    assert sent["published"] == "false" and int(sent["scheduled_publish_time"]) == int(when.timestamp())
    # cancelling deletes it on Facebook and gives the publish back
    fake.on("DELETE", "111_8", {"success": True})
    r = c.delete(f"/publish/posts/{post['id']}")
    assert r.status_code == 200 and r.json()["remote_deleted"] is True
    assert fake.paths("DELETE") == ["111_8"]


def test_due_post_is_published_without_scheduling_fields(env):
    """Regression (PUB-05): a post whose time has come is never sent with a
    scheduled_publish_time (Meta rejects past times)."""
    from adpilot.publish import publishers, scheduler

    _c, fake = env
    _connect()
    fake.on("POST", "111/feed", {"id": "111_1"})
    fake.on("GET", "111_1", {"permalink_url": "https://www.facebook.com/111/posts/1"})
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    p = scheduler.enqueue("demo", "meta", "was due", scheduled_for=past.isoformat(), connection_id="meta:111")
    out = scheduler.process_due(publisher=publishers.publish_post)
    assert out["posted"] == 1 and scheduler.get_post(p["id"])["status"] == "posted"
    sent = fake.sent("POST", "111/feed")[0]
    assert "scheduled_publish_time" not in sent and "published" not in sent


def test_native_refusal_falls_back_to_publish_at_due(env):
    from adpilot.publish import publishers, scheduler

    _c, fake = env
    _connect()
    fake.on("POST", "111/feed", graph_error(100, "Invalid parameter"))
    when = datetime.now(timezone.utc) + timedelta(hours=2)
    p = scheduler.enqueue("demo", "meta", "x", scheduled_for=when.isoformat(), connection_id="meta:111")
    scheduler.process_due(publisher=publishers.publish_post)
    rec = scheduler.get_post(p["id"])
    assert rec["status"] == "scheduled" and rec["native_failed"] is True and rec["attempts"] == 0
    assert scheduler.is_due(rec) is False                       # waits for its time now
    assert scheduler.is_due(rec, now=when + timedelta(seconds=1)) is True


def test_native_scheduling_can_be_turned_off(env, monkeypatch):
    from adpilot.publish import scheduler

    monkeypatch.setenv("ADPILOT_FB_NATIVE_SCHEDULE", "0")
    c, fake = env
    _connect()
    when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0)
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"],
                                 "scheduled_for": when.isoformat()})
    assert r.json()["posts"][0]["status"] == "scheduled" and fake.calls == []
    assert scheduler.due_posts() == []


# --------------------------------------------------------------------------- #
# Instagram connector
# --------------------------------------------------------------------------- #
def test_instagram_feed_image_is_jpeg_container_then_publish(env):
    c, fake = env
    _connect()
    _ig_happy(fake)
    r = c.post("/publish", json={"brand": "demo", "caption": "Hello #ig", "destinations": ["instagram:1784"],
                                 "media": [{"url": _image(), "alt": "a teal square"}]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["remote_id"] == "M1"
    assert post["permalink"] == "https://www.instagram.com/p/M1/"
    created = fake.sent("POST", "1784/media")[0]
    assert created["image_url"].startswith(ORIGIN + "/m/jpeg/") and created["caption"] == _L("Hello #ig")
    assert created["alt_text"] == "a teal square" and "media_type" not in created
    assert fake.sent("POST", "1784/media_publish")[0]["creation_id"] == "C1"
    assert fake.paths("GET")[0] == "1784/content_publishing_limit"
    jpg = TestClient(c.app).get(created["image_url"][len(ORIGIN):])
    assert jpg.status_code == 200 and jpg.headers["content-type"] == "image/jpeg"
    assert jpg.content[:2] == b"\xff\xd8"


def test_instagram_carousel_reel_and_story(env):
    from adpilot import gallery

    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("POST", "1784/media", [{"id": "K1"}, {"id": "K2"}, {"id": "CAR"}])
    for cid in ("K1", "K2", "CAR"):
        fake.on("GET", cid, {"status_code": "FINISHED"})
    r = c.post("/publish", json={"brand": "demo", "caption": "Swipe", "destinations": ["instagram:1784"],
                                 "media": [{"url": _image()}, {"url": _image(w=1080, h=1080)}]})
    assert r.json()["posts"][0]["status"] == "posted"
    kids, parent = fake.sent("POST", "1784/media")[:2], fake.sent("POST", "1784/media")[2]
    assert all(k["is_carousel_item"] == "true" and "caption" not in k for k in kids)
    assert parent["media_type"] == "CAROUSEL" and parent["children"] == "K1,K2" and parent["caption"] == _L("Swipe")

    fake.calls.clear()
    fake.on("POST", "1784/media", {"id": "R1"})
    fake.on("GET", "R1", {"status_code": "FINISHED"})
    vid = gallery.save_video(_mp4(12), None)[1]
    r = c.post("/publish", json={"brand": "demo", "caption": "Reel", "destinations": ["instagram:1784"],
                                 "media": [{"url": vid}]})
    assert r.json()["posts"][0]["format"] == "reel"
    reel = fake.sent("POST", "1784/media")[0]
    assert reel["media_type"] == "REELS" and reel["video_url"].startswith(ORIGIN + "/m/video/")
    assert reel["share_to_feed"] == "true"

    fake.calls.clear()
    fake.on("POST", "1784/media", {"id": "S1"})
    fake.on("GET", "S1", {"status_code": "FINISHED"})
    r = c.post("/publish", json={"brand": "demo", "format": "story", "destinations": ["instagram:1784"],
                                 "media": [{"url": _image(w=1080, h=1920)}]})
    assert r.json()["posts"][0]["status"] == "posted"
    story = fake.sent("POST", "1784/media")[0]
    assert story["media_type"] == "STORIES" and "caption" not in story


def test_instagram_processing_container_is_resumed_not_recreated(env):
    from adpilot.publish import publishers, scheduler
    from adpilot.publish.meta import INSTAGRAM

    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("GET", "C1", {"status_code": "IN_PROGRESS"})
    img = _image()
    r = c.post("/publish", json={"brand": "demo", "caption": "slow", "destinations": ["instagram:1784"],
                                 "media": [{"url": img}]})
    post = r.json()["posts"][0]
    assert post["status"] == "processing" and post["ig_container"] == "C1" and post["attempts"] == 1
    assert scheduler.process_due(publisher=publishers.publish_post)["processed"] == 0   # waits a minute
    fake.on("GET", "C1", {"status_code": "FINISHED"})
    later = datetime.now(timezone.utc) + timedelta(minutes=2)
    out = scheduler.process_due(now=later, publisher=publishers.publish_post)
    assert out["posted"] == 1
    assert len(fake.sent("POST", "1784/media")) == 1           # one container, never a duplicate
    rec = scheduler.get_post(post["id"])
    assert rec["status"] == "posted" and rec["attempts"] == 1 and rec["ig_container"] is None
    assert INSTAGRAM.supports["reel"] and INSTAGRAM.supports["story"]


def test_instagram_limit_reached_retries_later(env):
    from adpilot.publish import scheduler

    c, fake = env
    _connect()
    fake.on("GET", "1784/content_publishing_limit", {"data": [{"quota_usage": 100, "config": {"quota_total": 100}}]})
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["instagram:1784"],
                                 "media": [{"url": _image()}]})
    post = r.json()["posts"][0]
    assert post["status"] == "retrying" and post["error_kind"] == "rate"
    assert post["next_attempt_at"] - time.time() >= 3500 and fake.sent("POST", "1784/media") == []
    assert scheduler.get_post(post["id"])["status"] == "retrying"


def test_instagram_container_error_fails(env):
    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("GET", "C1", {"status_code": "ERROR"})
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["instagram:1784"],
                                 "media": [{"url": _image()}]})
    post = r.json()["posts"][0]
    assert post["status"] == "failed" and post["error_kind"] == "permanent"
    assert fake.sent("POST", "1784/media_publish") == []


# --------------------------------------------------------------------------- #
# Validation against network specs (PUB-24)
# --------------------------------------------------------------------------- #
def test_validation_blocks_bad_posts_before_queueing(env):
    c, fake = env
    _connect()
    img = _image()
    cases = [
        ({"caption": "x" * 2201, "media": [{"url": img}]}, "caption_length"),
        ({"caption": " ".join(f"#t{i}" for i in range(31)), "media": [{"url": img}]}, "hashtags"),
        ({"caption": "no media"}, "media_required"),
        ({"caption": "wide", "media": [{"url": _image(w=2000, h=800)}]}, "aspect"),
        ({"caption": "many", "media": [{"url": img}] * 21}, None),
        ({"format": "reel", "caption": "img reel", "media": [{"url": img}]}, "reel_video"),
    ]
    for body, code in cases:
        r = c.post("/publish", json={"brand": "demo", "destinations": ["instagram:1784"], **body})
        if code is None:
            assert r.status_code == 422      # pydantic: more than 20 media
            continue
        assert r.status_code == 422, (code, r.text)
        issues = r.json()["detail"]["destinations"][0]["issues"]
        assert code in [i["code"] for i in issues], (code, issues)
    assert c.get("/publish/posts").json()["posts"] == [] and fake.calls == []


def test_preview_and_dry_run_return_issues_without_queueing(env):
    c, fake = env
    _connect()
    body = {"brand": "demo", "caption": "Hello", "destinations": ["meta:111", "instagram:1784"],
            "captions": {"instagram": "Hello IG #tag"}}
    r = c.post("/publish/preview", json=body)
    assert r.status_code == 200
    d = {x["network"]: x for x in r.json()["destinations"]}
    assert d["meta"]["issues"] == [] and d["instagram"]["caption"] == "Hello IG #tag"
    assert "media_required" in [i["code"] for i in d["instagram"]["issues"]] and r.json()["ok"] is False
    assert c.post("/publish", json={**body, "dry_run": True}).json()["dry_run"] is True
    assert c.get("/publish/posts").json()["posts"] == [] and fake.calls == []


def test_mp4_reader_and_video_duration_limits():
    from adpilot.publish import specs
    from adpilot.publish.media import MediaRef, mp4_info

    assert mp4_info(_mp4(42.5, 720, 1280)) == {"duration": 42.5, "width": 720, "height": 1280}
    assert mp4_info(b"not an mp4") == {}
    story = MediaRef(type="video", media_id="x" * 10, duration=75, width=1080, height=1920)
    codes = [i["code"] for i in specs.validate("instagram", "story", "", [story])]
    assert "duration" in codes
    reel = MediaRef(type="video", media_id="x" * 10, duration=2, width=1080, height=1920)
    assert "duration" in [i["code"] for i in specs.validate("instagram", "reel", "", [reel])]


# --------------------------------------------------------------------------- #
# Tenant isolation of media and posts
# --------------------------------------------------------------------------- #
def test_publishing_another_accounts_media_is_refused(env):
    c, fake = env
    _connect()
    other = _image(account="globex")
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"],
                                 "media": [{"url": other}]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "bad_media"
    for bad in ("javascript:alert(1)", "http://insecure.example/a.png", "file:///etc/passwd"):
        r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"],
                                     "media": [{"url": bad}]})
        assert r.status_code == 400, bad
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"],
                                 "link": "javascript:alert(1)"})
    assert r.status_code == 400
    assert fake.calls == []


def test_tenants_cannot_touch_each_others_posts_or_destinations(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    FakeGraph(monkeypatch)
    from adpilot.api.app import app

    def signup(email):
        cl = TestClient(app)
        r = cl.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200
        return cl, r.json()["accountId"]

    signup("admin@x.com")
    a, aid = signup("a@acme.com")
    b, bid = signup("b@globex.com")
    a.post("/brands", json={"name": "Acme", "slug": "acme", "url": "https://acme.example"})
    _connect(aid, page="777", ig=None)
    pid = a.post("/publish", json={"brand": "acme", "caption": "A", "destinations": ["meta:777"],
                                   "sync": False}).json()["posts"][0]["id"]
    assert b.get(f"/publish/posts/{pid}").status_code == 404
    assert b.patch(f"/publish/posts/{pid}", json={"caption": "pwned"}).status_code == 404
    assert b.delete(f"/publish/posts/{pid}").status_code == 404
    assert b.post(f"/publish/posts/{pid}/retry").status_code == 404
    assert b.get("/publish/destinations").json()["destinations"] == []
    b.post("/brands", json={"name": "Globex", "slug": "globex", "url": "https://globex.example"})
    r = b.post("/publish", json={"brand": "globex", "caption": "B", "destinations": ["meta:777"]})
    assert r.status_code == 404                                    # A's Page is not B's destination
    assert b.delete("/publish/connections/meta:777").status_code == 404
    assert a.get(f"/publish/posts/{pid}").json()["caption"] == "A"


# --------------------------------------------------------------------------- #
# Scheduler mechanics (PUB-15)
# --------------------------------------------------------------------------- #
def test_claim_means_one_send_even_with_overlapping_runners(env):
    from adpilot.publish import scheduler

    _connect()
    p = scheduler.enqueue("demo", "meta", "once", connection_id="meta:111")
    sent = []
    first = scheduler.process_post(p, lambda rec: sent.append(rec["id"]) or {"ok": True, "remote_id": "R"})
    second = scheduler.process_post(p, lambda rec: sent.append(rec["id"]) or {"ok": True, "remote_id": "R"})
    assert first["status"] == "posted" and second is None and sent == [p["id"]]


def test_transient_errors_back_off_then_dead_letter(env):
    from adpilot import entitlements
    from adpilot.publish import scheduler

    from adpilot import accounts

    accounts.get_or_create("acme")                       # a metered plan (free: 3 publishes)
    _connect("acme", ig=None)
    p = scheduler.enqueue("demo", "meta", "flaky", connection_id="meta:111", account_id="acme")
    before = entitlements.snapshot("acme")["publishes"]["remaining"]
    now = datetime.now(timezone.utc)
    delays = []
    for _ in range(scheduler.MAX_ATTEMPTS):
        rec = scheduler.get_post(p["id"], "acme")
        out = scheduler.process_post(rec, lambda r: {"ok": False, "error": "HTTP 500", "error_kind": "transient"},
                                     now=now)
        if out["status"] == "retrying":
            delays.append(out["next_attempt_at"] - now.timestamp())
            now = datetime.fromtimestamp(out["next_attempt_at"] + 1, timezone.utc)
    assert delays == [60.0, 120.0, 240.0, 480.0]
    rec = scheduler.get_post(p["id"], "acme")
    assert rec["status"] == "failed" and rec["dead_letter"] is True and rec["attempts"] == 5
    snap = entitlements.snapshot("acme")["publishes"]
    assert snap["remaining"] == before and snap["used"] == 0     # every failed attempt refunded


def test_auth_error_marks_post_and_connection_needs_reconnect(env):
    from adpilot.publish import connections, publishers, scheduler

    c, fake = env
    _connect()
    fake.on("POST", "111/feed", graph_error(190, "Error validating access token", subcode=460))
    p = scheduler.enqueue("demo", "meta", "x", connection_id="meta:111")
    scheduler.process_due(publisher=publishers.publish_post)
    assert scheduler.get_post(p["id"])["status"] == "needs_reconnect"
    connections.invalidate()
    conn = connections.get_by_id("meta:111", "default")
    assert conn["status"] == "needs_reconnect"
    # the publish sheet then refuses that destination until it is reconnected
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"]})
    assert r.status_code == 422 and "needs_reconnect" in r.text


def test_stale_publishing_post_is_not_resent(env):
    from adpilot.publish import scheduler

    _connect()
    p = scheduler.enqueue("demo", "meta", "x", connection_id="meta:111")
    scheduler.save_post({**p, "status": "publishing", "lease_until": time.time() - 1})
    sent = []
    out = scheduler.process_due(publisher=lambda r: sent.append(r) or {"ok": True})
    assert out["interrupted"] == 1 and sent == []
    rec = scheduler.get_post(p["id"])
    assert rec["status"] == "failed" and rec["interrupted"] is True


def test_unreadable_stored_time_is_never_sent(env):
    from adpilot.publish import scheduler

    _connect()
    p = scheduler.enqueue("demo", "meta", "x", connection_id="meta:111")
    scheduler.save_post({**p, "status": "scheduled", "scheduled_for": "next tuesday"})
    sent = []
    scheduler.process_due(publisher=lambda r: sent.append(r) or {"ok": True})
    assert sent == [] and scheduler.get_post(p["id"])["status"] == "failed"
    with pytest.raises(scheduler.ScheduleError):
        scheduler.enqueue("demo", "meta", "x", scheduled_for="2030-01-01T10:00:00")     # naive


def test_runner_is_fair_across_accounts(env):
    from adpilot.publish import scheduler

    for i in range(5):
        scheduler.save_post({"brand": "d", "platform": "meta", "caption": f"a{i}", "status": "pending",
                             "accountId": "acme"})
    scheduler.save_post({"brand": "d", "platform": "meta", "caption": "g0", "status": "pending",
                         "accountId": "globex"})
    order = []
    scheduler.process_due(publisher=lambda r: order.append(r["accountId"]) or {"ok": True}, limit=3, per_account=2)
    assert sorted(order) == ["acme", "acme", "globex"]


def test_publish_quota_is_charged_whoever_made_the_media(env, monkeypatch):
    """R5: BYO keys skip credits but publishing is hard-capped by the plan."""
    from adpilot import accounts, entitlements
    from adpilot.publish import scheduler

    accounts.get_or_create("acme")                       # free plan: 3 publishes
    _connect("acme", ig=None)
    sent = []
    for i in range(4):
        p = scheduler.enqueue("demo", "meta", f"p{i}", connection_id="meta:111", account_id="acme")
        scheduler.process_post(p, lambda r: sent.append(r["id"]) or {"ok": True, "remote_id": "R"})
    assert len(sent) == 3
    snap = entitlements.snapshot("acme")["publishes"]
    assert snap["remaining"] == 0 and snap["used"] == 3
    last = scheduler.list_posts(account_id="acme", status="failed")[0]
    assert last["error_kind"] == "quota" and last["result"]["code"] == "quota_exceeded"


# --------------------------------------------------------------------------- #
# Calendar API: reschedule, retry, idempotency, last-used destinations
# --------------------------------------------------------------------------- #
def test_reschedule_retry_and_calendar_window(env):
    c, fake = env
    _connect()
    when = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    pid = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["instagram:1784"],
                                   "media": [{"url": _image()}], "scheduled_for": when.isoformat()}
                 ).json()["posts"][0]["id"]
    new = when + timedelta(days=1, hours=2)
    r = c.patch(f"/publish/posts/{pid}", json={"scheduled_for": new.isoformat(), "caption": "moved"})
    assert r.status_code == 200 and r.json()["scheduled_for"] == new.isoformat() and r.json()["caption"] == "moved"
    assert c.patch(f"/publish/posts/{pid}", json={"scheduled_for": "2001-01-01T00:00:00Z"}).status_code == 400
    assert c.patch(f"/publish/posts/{pid}", json={"caption": "y" * 2201}).status_code == 422
    start = (new - timedelta(hours=1)).isoformat()
    end = (new + timedelta(hours=1)).isoformat()
    rows = c.get("/publish/posts", params={"start": start, "end": end}).json()["posts"]
    assert [p["id"] for p in rows] == [pid]
    assert c.get("/publish/posts", params={"end": start}).json()["posts"] == []
    # a failed post can be retried and goes out at once
    from adpilot.publish import scheduler

    scheduler.save_post({**scheduler.get_post(pid), "status": "failed", "scheduled_for": None})
    _ig_happy(fake)
    r = c.post(f"/publish/posts/{pid}/retry")
    assert r.status_code == 200 and r.json()["status"] == "posted"
    assert c.post(f"/publish/posts/{pid}/retry").status_code == 409


def test_idempotency_key_and_last_used_destinations(env):
    c, fake = env
    _connect()
    _connect(page="222", ig=None, name="Page Two")
    body = {"brand": "demo", "caption": "x", "destinations": ["meta:111", "meta:222"], "sync": False,
            "idempotency_key": "card-7", "timezone": "Europe/Nicosia"}
    one = c.post("/publish", json=body).json()["posts"]
    two = c.post("/publish", json=body).json()["posts"]
    assert [p["id"] for p in one] == [p["id"] for p in two] and len(one) == 2
    assert len(c.get("/publish/posts").json()["posts"]) == 2
    d = c.get("/publish/destinations", params={"brand": "demo"}).json()
    assert d["last_used"] == ["meta:111", "meta:222"] and d["timezone"] == "Europe/Nicosia"
    assert [x["id"] for x in d["destinations"]][:2] == ["meta:111", "meta:222"]
    # no destinations given: the last-used ones are reused ("Generate -> Publish")
    r = c.post("/publish", json={"brand": "demo", "caption": "again", "sync": False})
    assert {p["connection_id"] for p in r.json()["posts"]} == {"meta:111", "meta:222"}


def test_connection_brand_mapping_limits_destinations(env):
    c, _fake = env
    _connect()
    c.post("/brands", json={"name": "Other", "slug": "other", "url": "https://other.example"})
    r = c.put("/publish/connections/meta:111", json={"brands": ["other"]})
    assert r.status_code == 200 and r.json()["brands"] == ["other"]
    ids = [x["id"] for x in c.get("/publish/destinations", params={"brand": "demo"}).json()["destinations"]]
    assert "meta:111" not in ids and "instagram:1784" in ids
    r = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "destination_brand"
    assert c.put("/publish/connections/meta:111", json={"brands": ["nope"]}).status_code == 400
    assert c.delete("/publish/connections/meta:111").status_code == 200
    assert c.delete("/publish/connections/meta:111").status_code == 404


def test_instagram_delete_is_local_with_a_note(env):
    c, fake = env
    _connect()
    _ig_happy(fake)
    pid = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["instagram:1784"],
                                   "media": [{"url": _image()}]}).json()["posts"][0]["id"]
    r = c.delete(f"/publish/posts/{pid}")
    assert r.status_code == 200 and r.json()["remote_deleted"] is False and "Instagram" in r.json()["note"]


def test_facebook_remote_delete_failure_keeps_the_post(env):
    c, fake = env
    _connect()
    fake.on("POST", "111/feed", {"id": "111_3"})
    fake.on("GET", "111_3", {"permalink_url": "https://www.facebook.com/111/posts/3"})
    pid = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"]}
                 ).json()["posts"][0]["id"]
    fake.on("DELETE", "111_3", graph_error(1, "unknown", status=500))
    assert c.delete(f"/publish/posts/{pid}").status_code == 502
    assert c.get(f"/publish/posts/{pid}").status_code == 200
    r = c.delete(f"/publish/posts/{pid}?force=true")
    assert r.status_code == 200 and r.json()["remote_deleted"] is False


def test_status_and_specs_endpoints(env, monkeypatch):
    c, _ = env
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "s")
    st = c.get("/publish/status").json()
    assert st["scheduler_configured"] is True and st["public_origin_configured"] is True
    assert st["meta_app_configured"] is False
    sp = c.get("/publish/specs").json()["networks"]
    assert sp["instagram"]["caption_max"] == 2200 and sp["meta"]["formats"] == ["post", "link", "carousel"]


# --------------------------------------------------------------------------- #
# Meta connect: every Page, every linked IG account, scope validation (PUB-17/18)
# --------------------------------------------------------------------------- #
def test_meta_connect_stores_every_page_and_validates_scopes(env, monkeypatch):
    from adpilot.publish import connections, oauth
    from adpilot.publish.base import TokenSet
    from adpilot.publish.meta import META

    def fake_get_json(url, params):
        if url.endswith("/me/accounts"):
            return {"data": [
                {"id": "P1", "name": "One", "access_token": "PAGE-TOKEN-ONE",
                 "instagram_business_account": {"id": "IG1", "username": "one.ig"}},
                {"id": "P2", "name": "Two", "access_token": "PAGE-TOKEN-TWO"}]}
        if url.endswith("/me/permissions"):
            return {"data": [{"permission": p, "status": "granted"} for p in
                             ("pages_show_list", "pages_manage_posts", "pages_read_engagement", "instagram_basic")]
                    + [{"permission": "instagram_content_publish", "status": "declined"}]}
        if url.endswith("/me"):
            return {"id": "FBUSER1"}
        return {}

    monkeypatch.setattr(oauth, "_get_json", fake_get_json)
    out = META.connect("default", TokenSet(access_token="USER", expires_at=time.time() + 86400 * 60))
    assert out["pages"] == 2 and len(out["connected"]) == 3
    connections.invalidate()
    rows = {r["id"]: r for r in connections.list_connections("default")}
    assert set(rows) == {"meta:P1", "meta:P2", "instagram:IG1"}
    assert rows["meta:P2"]["token"] == "PAGE-TOKEN-TWO" and rows["meta:P1"]["status"] == "connected"
    ig = rows["instagram:IG1"]
    assert ig["status"] == "needs_reconnect" and ig["missing_scopes"] == ["instagram_content_publish"]
    assert ig["username"] == "one.ig" and ig["parent"] == "meta:P1" and ig["meta_user_id"] == "FBUSER1"
    c, _ = env
    body = c.get("/publish/connections").text
    assert "PAGE-TOKEN" not in body and "instagram_content_publish" in body


def test_token_health_check_marks_expiring_and_revoked(env, monkeypatch):
    from adpilot.api import routes_publish
    from adpilot.publish import connections, oauth

    c, fake = env
    monkeypatch.setattr(oauth, "get_config", lambda: {"app_id": "A", "app_secret": "S", "source": "env"})
    _connect()
    soon = int(time.time()) + 3 * 86400
    fake.on("GET", "debug_token", {"data": {"is_valid": True, "expires_at": 0, "data_access_expires_at": soon,
                                            "scopes": ["pages_manage_posts", "instagram_content_publish"]}})
    r = c.post("/publish/connections/meta:111/check")
    assert r.status_code == 200 and r.json()["status"] == "expiring"
    assert fake.sent("GET", "debug_token")[0]["input_token"] == "PT-111"
    fake.on("GET", "debug_token", {"data": {"is_valid": False, "scopes": []}})
    assert c.post("/publish/connections/meta:111/check").json()["status"] == "needs_reconnect"
    # the cron re-checks connections it has not checked for a day
    connections.update_connection("instagram:1784", {"checked_at": "2020-01-01T00:00:00+00:00"}, "default")
    assert routes_publish.check_stale_connections() >= 1


# --------------------------------------------------------------------------- #
# Meta app-review callbacks + legal pages (PUB-25)
# --------------------------------------------------------------------------- #
def _signed(payload: dict, secret: str) -> str:
    import base64
    import hashlib
    import hmac
    import json

    p = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    s = base64.urlsafe_b64encode(hmac.new(secret.encode(), p.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{s}.{p}"


def test_deauthorize_and_data_deletion_callbacks(env, monkeypatch):
    from adpilot.publish import connections, oauth

    c, _ = env
    monkeypatch.setattr(oauth, "get_config", lambda: {"app_id": "A", "app_secret": "S3", "source": "env"})
    connections.save_connection({"platform": "meta", "token": "PT", "target": "P1", "meta_user_id": "U1"}, "acme")
    connections.save_connection({"platform": "meta", "token": "PT9", "target": "P9", "meta_user_id": "U9"}, "acme")
    anon = TestClient(c.app)
    good = {"algorithm": "HMAC-SHA256", "user_id": "U1", "issued_at": int(time.time())}
    assert anon.post("/meta/deauthorize", data={"signed_request": _signed(good, "wrong")}).status_code == 400
    assert anon.post("/meta/deauthorize", data={"signed_request": "garbage"}).status_code == 400
    r = anon.post("/meta/deauthorize", data={"signed_request": _signed(good, "S3")})
    assert r.status_code == 200 and r.json()["connections"] == 1
    connections.invalidate()
    conn = connections.get_by_id("meta:P1", "acme")
    assert not conn.get("token") and conn["status"] == "needs_reconnect"
    r = anon.post("/meta/data-deletion", data={"signed_request": _signed(good, "S3")})
    assert r.status_code == 200
    body = r.json()
    assert body["url"].startswith(ORIGIN + "/meta/data-deletion/status?code=") and body["confirmation_code"]
    connections.invalidate()
    assert connections.get_by_id("meta:P1", "acme") is None
    assert connections.get_by_id("meta:P9", "acme")["token"] == "PT9"          # other users untouched
    page = anon.get("/meta/data-deletion/status", params={"code": body["confirmation_code"]})
    assert page.status_code == 200 and "completed" in page.text
    assert "No deletion request" in anon.get("/meta/data-deletion/status?code=<script>").text


def test_privacy_and_terms_pages_are_public(env):
    c, _ = env
    anon = TestClient(c.app)
    for path in ("/privacy", "/terms"):
        r = anon.get(path)
        assert r.status_code == 200 and "ADD Individual Solutions Ltd" in r.text
        assert "pending legal review by counsel" in r.text           # the visible draft note
    assert "/meta/data-deletion" in anon.get("/privacy").text


# --------------------------------------------------------------------------- #
# Review regressions
# --------------------------------------------------------------------------- #
def test_instagram_lost_publish_reply_never_creates_a_second_container(env):
    """media_publish answered 5xx (Meta may still have published): the retry checks
    the same container and finds it PUBLISHED instead of posting again."""
    from adpilot.publish import publishers, scheduler

    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("POST", "1784/media_publish", graph_error(2, "service unavailable", status=503))
    post = c.post("/publish", json={"brand": "demo", "caption": "once", "destinations": ["instagram:1784"],
                                    "media": [{"url": _image()}]}).json()["posts"][0]
    assert post["status"] == "retrying" and post["ig_container"] == "C1"
    fake.on("GET", "C1", {"status_code": "PUBLISHED"})
    later = datetime.now(timezone.utc) + timedelta(hours=2)
    out = scheduler.process_due(now=later, publisher=publishers.publish_post)
    assert out["posted"] == 1
    assert len(fake.sent("POST", "1784/media")) == 1
    assert len(fake.sent("POST", "1784/media_publish")) == 1
    assert scheduler.get_post(post["id"])["status"] == "posted"


def test_instagram_expired_or_errored_container_is_not_reused(env):
    from adpilot.publish import publishers, scheduler

    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("GET", "C1", {"status_code": "IN_PROGRESS"})
    post = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["instagram:1784"],
                                    "media": [{"url": _image()}]}).json()["posts"][0]
    assert post["status"] == "processing" and post["ig_container"] == "C1"
    fake.on("GET", "C1", {"status_code": "EXPIRED"})
    later = datetime.now(timezone.utc) + timedelta(minutes=2)
    scheduler.process_due(now=later, publisher=publishers.publish_post)
    rec = scheduler.get_post(post["id"])
    assert rec["status"] == "retrying" and rec["ig_container"] is None
    fake.on("POST", "1784/media", {"id": "C2"})
    fake.on("GET", "C2", {"status_code": "FINISHED"})
    out = scheduler.process_due(now=later + timedelta(hours=2), publisher=publishers.publish_post)
    assert out["posted"] == 1 and fake.sent("POST", "1784/media_publish")[-1]["creation_id"] == "C2"


def test_moving_a_failed_post_to_a_new_time_requeues_it(env):
    from adpilot.publish import publishers, scheduler

    c, fake = env
    _connect()
    fake.on("POST", "111/feed", graph_error(100, "bad parameter"))
    post = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"]}
                  ).json()["posts"][0]
    assert post["status"] == "failed"
    when = (datetime.now(timezone.utc) + timedelta(minutes=5)).replace(microsecond=0)
    r = c.patch(f"/publish/posts/{post['id']}", json={"scheduled_for": when.isoformat()})
    assert r.status_code == 200, r.text
    moved = r.json()
    assert moved["status"] == "scheduled" and moved["attempts"] == 0 and moved["error"] is None
    fake.on("POST", "111/feed", {"id": "111_8"})
    fake.on("GET", "111_8", {"permalink_url": "https://www.facebook.com/111/posts/8"})
    out = scheduler.process_due(now=when + timedelta(seconds=1), publisher=publishers.publish_post)
    assert out["posted"] == 1 and scheduler.get_post(post["id"])["status"] == "posted"


def test_editing_a_processing_instagram_post_drops_its_container(env):
    from adpilot.publish import publishers, scheduler

    c, fake = env
    _connect()
    _ig_happy(fake)
    fake.on("GET", "C1", {"status_code": "IN_PROGRESS"})
    post = c.post("/publish", json={"brand": "demo", "caption": "old", "destinations": ["instagram:1784"],
                                    "media": [{"url": _image()}]}).json()["posts"][0]
    assert post["status"] == "processing"
    r = c.patch(f"/publish/posts/{post['id']}", json={"caption": "new"})
    assert r.status_code == 200 and r.json()["status"] == "pending" and r.json().get("ig_container") is None
    fake.on("POST", "1784/media", {"id": "C2"})
    fake.on("GET", "C2", {"status_code": "FINISHED"})
    out = scheduler.process_due(publisher=publishers.publish_post)
    assert out["posted"] == 1
    assert fake.sent("POST", "1784/media")[-1]["caption"] == "new"
    assert fake.sent("POST", "1784/media_publish")[-1]["creation_id"] == "C2"


def test_instagram_jpeg_is_capped_at_1440px_and_png_size_does_not_block(env):
    from PIL import Image

    from adpilot.publish import specs
    from adpilot.publish.media import MediaRef

    c, fake = env
    _connect()
    _ig_happy(fake)
    post = c.post("/publish", json={"brand": "demo", "caption": "4k", "destinations": ["instagram:1784"],
                                    "media": [{"url": _image(w=2880, h=3600)}]}).json()["posts"][0]
    assert post["status"] == "posted"
    url = fake.sent("POST", "1784/media")[0]["image_url"]
    jpg = TestClient(c.app).get(url[len(ORIGIN):])
    with Image.open(io.BytesIO(jpg.content)) as im:
        assert im.format == "JPEG" and im.size == (1440, 1800)
    big_own = MediaRef(type="image", media_id="abcdefgh12", width=4000, height=5000, bytes=30 * 1024 * 1024)
    big_url = MediaRef(type="image", url="https://cdn.example/x.jpg", width=4000, height=5000,
                       bytes=30 * 1024 * 1024)
    assert not specs.errors(specs.validate("instagram", "post", "x", [big_own]))
    assert [i["code"] for i in specs.errors(specs.validate("instagram", "post", "x", [big_url]))] == ["image_size"]
    assert [i["code"] for i in specs.errors(specs.validate("meta", "post", "x", [big_own]))] == ["image_size"]


def test_facebook_delete_not_confirmed_is_not_reported_as_deleted(env):
    c, fake = env
    _connect()
    fake.on("POST", "111/feed", {"id": "111_4"})
    fake.on("GET", "111_4", {"permalink_url": "https://www.facebook.com/111/posts/4"})
    pid = c.post("/publish", json={"brand": "demo", "caption": "x", "destinations": ["meta:111"]}
                 ).json()["posts"][0]["id"]
    fake.on("DELETE", "111_4", {"success": False})
    assert c.delete(f"/publish/posts/{pid}").status_code == 502
    assert c.get(f"/publish/posts/{pid}").status_code == 200


def test_deleting_a_facebook_post_after_it_went_live_keeps_its_publish(env):
    """Regression: a post handed to Facebook's scheduler stays ``scheduled_remote``
    after Facebook publishes it; deleting it then gave its publish back although it
    had gone live. Before its time it is still given back."""
    from adpilot import entitlements
    from adpilot.publish import scheduler

    c, fake = env
    _connect()
    entitlements.change_plan("default", "creator")                          # a metered plan
    left = lambda acct: entitlements.snapshot(acct)["publishes"]["remaining"]  # noqa: E731
    pids = []
    for i, rid in enumerate(("111_21", "111_22")):
        fake.on("POST", "111/feed", {"id": rid})
        when = (datetime.now(timezone.utc) + timedelta(hours=3 + i)).replace(microsecond=0)
        post = c.post("/publish", json={"brand": "demo", "caption": f"Later {i}", "destinations": ["meta:111"],
                                        "scheduled_for": when.isoformat()}).json()["posts"][0]
        assert post["status"] == "scheduled_remote"
        pids.append(post["id"])
    rec = scheduler.get_post(pids[0])
    acct = rec["accountId"]
    scheduler.save_post({**rec, "scheduled_for": (datetime.now(timezone.utc) - timedelta(hours=1))
                         .replace(microsecond=0).isoformat()})               # Facebook published it
    before = left(acct)
    fake.on("DELETE", "111_21", {"success": True})
    assert c.delete(f"/publish/posts/{pids[0]}").status_code == 200
    assert left(acct) == before                                              # it was published
    fake.on("DELETE", "111_22", {"success": True})
    assert c.delete(f"/publish/posts/{pids[1]}").status_code == 200
    assert left(acct) == before + 1                                          # not live yet: given back


def test_delete_of_a_scheduled_facebook_post_is_kept_when_facebook_keeps_it(env):
    """Regression: DELETE /publish/posts/{id} with ?force=true dropped a post handed to
    Facebook's scheduler although Facebook refused the delete, so it still went live
    with no trace here. It is now kept and the reason given, as in the batch Undo."""
    from adpilot.publish import scheduler

    c, fake = env
    _connect()
    fake.on("POST", "111/feed", {"id": "111_9"})
    when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0)
    post = c.post("/publish", json={"brand": "demo", "caption": "Later", "destinations": ["meta:111"],
                                    "scheduled_for": when.isoformat()}).json()["posts"][0]
    assert post["status"] == "scheduled_remote"
    fake.on("DELETE", "111_9", graph_error(1, "unknown", status=500))
    for path in (f"/publish/posts/{post['id']}", f"/publish/posts/{post['id']}?force=true"):
        r = c.delete(path)
        assert r.status_code == 409 and r.headers["X-AdPilot-Code"] == "remote_delete_kept", r.text
        assert "would still go live" in str(r.json()["detail"])
    assert scheduler.get_post(post["id"])["status"] == "scheduled_remote"
    # once Facebook confirms the delete it goes
    fake.on("DELETE", "111_9", {"success": True})
    r = c.delete(f"/publish/posts/{post['id']}")
    assert r.status_code == 200 and r.json()["remote_deleted"] is True
    assert scheduler.get_post(post["id"]) is None
