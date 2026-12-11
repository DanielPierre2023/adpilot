"""Integration of the publish track (multi-destination /publish, specs, scheduler)
with the networks track (LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google
Business connectors)."""
from __future__ import annotations

from networks_fake import PNG
from networks_fixtures import ORIGIN, env, fake  # noqa: F401  (fixtures)


def test_specs_use_each_connectors_own_limits(env):
    from adpilot.publish import specs
    from adpilot.publish.media import MediaRef

    pub = specs.public_specs()
    for net in ("meta", "instagram", "pinterest", "youtube", "threads", "google_business", "x"):
        assert net in pub, net
    assert pub["x"]["caption_max"] == 280 and pub["pinterest"]["caption_max"] == 800
    # YouTube publishes videos only
    issues = specs.validate("youtube", "post", "Hi", [MediaRef(type="image", url="https://cdn.example/a.png")])
    assert any(i["code"] == "video_required" for i in specs.errors(issues))
    assert not specs.errors(specs.validate("youtube", "reel", "Hi",
                                           [MediaRef(type="video", url="https://cdn.example/a.mp4")]))
    # an X post over 280 characters is refused before it is queued
    assert specs.errors(specs.validate("x", "post", "y" * 281, []))


def test_payload_from_a_queued_record_reaches_the_connector_with_options(env):
    from adpilot import gallery
    from adpilot.publish import publishers

    mid, _ = gallery.save(PNG, account_id="acme")
    rec = {"accountId": "acme", "platform": "tiktok", "caption": "c", "format": "post",
           "media": [{"type": "image", "media_id": mid}], "options": {"privacy_level": "SELF_ONLY"}}
    p = publishers._payload(rec, "tiktok")
    assert p.image_url.startswith(f"{ORIGIN}/m/image/{mid}?exp=") and p.extra["privacy_level"] == "SELF_ONLY"
    # the same stored record in another account never signs that media
    q = publishers._payload({**rec, "accountId": "rival"}, "tiktok")
    assert q.image_url is None and q.media_urls == []
    # Instagram images are signed as the JPEG rendition
    ig = publishers._payload({**rec, "platform": "instagram"}, "instagram")
    assert f"/m/jpeg/{mid}?" in ig.image_url


def test_choosing_a_target_makes_it_the_primary_connection(env):
    from adpilot.publish import connections

    a = connections.save_connection({"platform": "pinterest", "token": "T", "target": "1"}, "acme")
    b = connections.save_connection({"platform": "pinterest", "token": "T", "target": "2"}, "acme")
    assert connections.get_connection("pinterest", "acme")["target"] == "1"
    connections.set_primary(b["id"], "acme")
    assert connections.get_connection("pinterest", "acme")["target"] == "2"
    connections.set_primary(a["id"], "acme")
    assert connections.get_connection("pinterest", "acme")["target"] == "1"
    assert connections.set_primary("pinterest:nope", "acme") is None


def test_scheduler_sends_a_new_network_post_through_its_connector(fake):
    from adpilot import accounts
    from adpilot import entitlements as e
    from adpilot.publish import connections, publishers, scheduler

    accounts.get_or_create("acme")
    c = connections.save_connection({"platform": "x", "token": "AT", "target": "777"}, "acme")
    fake.on("POST", "https://api.x.com/2/tweets", status=201, json={"data": {"id": "42"}})
    post = scheduler.enqueue("demo", "x", "Hello", connection_id=c["id"], target="777", account_id="acme",
                             options={"reply_settings": "following"})
    assert post["options"] == {"reply_settings": "following"}
    scheduler.process_due(publisher=publishers.publish_post)
    done = scheduler.get_post(post["id"], "acme")
    assert done["status"] == "posted" and done["remote_id"] == "42", done
    assert e.snapshot("acme")["publishes"]["used"] == 1
