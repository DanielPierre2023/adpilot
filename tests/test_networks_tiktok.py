"""TikTok Content Posting API connector against a scripted fake."""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import _common, tiktok
from networks_fake import MP4
from networks_fixtures import env, fake, own_media  # noqa: F401

API = "https://open.tiktokapis.com/v2"
OK = {"code": "ok", "message": "", "log_id": "L"}
INFO = {"data": {"creator_username": "acme", "creator_nickname": "Acme",
                 "privacy_level_options": ["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"],
                 "comment_disabled": False, "duet_disabled": True, "stitch_disabled": False,
                 "max_video_post_duration_sec": 600}, "error": OK}


def tt():
    return base.get("tiktok")


def _info(fake, info=INFO):
    fake.on("POST", f"{API}/post/publish/creator_info/query/", json=info)


def _status(fake, *states, extra=None):
    it = iter(states)

    def h(call):
        st = next(it)
        d = {"status": st, **(extra or {})} if st == "PUBLISH_COMPLETE" else {"status": st}
        if st == "FAILED":
            d["fail_reason"] = "duration_check_failed"
        return 200, {"data": d, "error": OK}

    fake.on("POST", f"{API}/post/publish/status/fetch/", handler=h)


def test_auth_url_uses_client_key_and_comma_scopes(env):
    q = parse_qs(urlparse(tt().auth_url("ST", "https://app.example.com/cb")).query)
    assert q["client_key"] == ["tt-key"] and q["scope"] == ["user.info.basic,video.publish"]
    assert "client_id" not in q


def test_code_exchange_and_refresh(fake):
    fake.on("POST", f"{API}/oauth/token/", json={"access_token": "act.1", "expires_in": 86400, "open_id": "OPEN1",
                                                 "refresh_token": "rft.1", "refresh_expires_in": 31536000,
                                                 "scope": "user.info.basic,video.publish", "token_type": "Bearer"},
            once=True)
    t = tt().exchange_code("C", "https://app.example.com/cb")
    assert t.access_token == "act.1" and t.extra["open_id"] == "OPEN1" and t.refresh_token == "rft.1"
    assert fake.calls[0].form["client_key"] == "tt-key" and fake.calls[0].form["client_secret"] == "tt-secret"
    fake.on("POST", f"{API}/oauth/token/", json={"access_token": "act.2", "expires_in": 86400,
                                                 "refresh_token": "rft.2", "open_id": "OPEN1"})
    t2 = tt().refresh(t)
    assert t2.access_token == "act.2" and t2.refresh_token == "rft.2"
    assert fake.calls[-1].form["grant_type"] == "refresh_token" and fake.calls[-1].form["refresh_token"] == "rft.1"


def test_list_targets_from_creator_info(fake):
    _info(fake)
    ts = tt().list_targets(TokenSet(access_token="act", extra={"open_id": "OPEN1"}))
    assert [(t.id, t.name, t.extra["username"]) for t in ts] == [("OPEN1", "Acme", "acme")]


def test_video_file_upload_with_disclosures(fake):
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/",
            json={"data": {"publish_id": "v_pub_1", "upload_url": "https://open-upload.tiktokapis.com/video/?x=1"},
                  "error": OK})
    fake.on("PUT", "https://open-upload.tiktokapis.com/video/", status=201)
    _status(fake, "PROCESSING_UPLOAD", "PUBLISH_COMPLETE", extra={"publicaly_available_post_id": [7123]})
    res = tt().publish(Target(id="OPEN1", extra={"username": "acme"}), "act",
                       PostPayload(caption="Spring drop #sale", video_url=own_media("video")))
    assert res.ok, res.error
    assert res.remote_id == "7123" and res.permalink == "https://www.tiktok.com/@acme/video/7123"
    init = fake.find("POST", f"{API}/post/publish/video/init/")[0].json
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": len(MP4), "chunk_size": len(MP4),
                                   "total_chunk_count": 1}
    pi = init["post_info"]
    assert pi["privacy_level"] == "PUBLIC_TO_EVERYONE" and pi["is_aigc"] is True
    assert pi["brand_organic_toggle"] is True and pi["brand_content_toggle"] is False
    assert pi["disable_duet"] is True and pi["disable_stitch"] is False and pi["title"] == "Spring drop #sale"
    put = fake.find("PUT", "https://open-upload.tiktokapis.com/")[0]
    assert put.body == MP4 and put.headers["content-range"] == f"bytes 0-{len(MP4) - 1}/{len(MP4)}"


def test_pull_from_url_only_for_own_media_on_a_verified_origin(fake, monkeypatch):
    monkeypatch.setenv("TIKTOK_PULL_FROM_URL", "1")
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/", json={"data": {"publish_id": "p2"}, "error": OK})
    _status(fake, "PROCESSING_DOWNLOAD")
    url = own_media("video")
    res = tt().publish(Target(id="OPEN1"), "act",
                       PostPayload(caption="x", video_url=url, extra={"poll_budget_s": 0, "ai_generated": False,
                                                                       "privacy_level": "SELF_ONLY"}))
    assert res.ok and res.remote_id == "p2" and res.raw["state"] == "processing"
    init = fake.find("POST", f"{API}/post/publish/video/init/")[0].json
    assert init["source_info"] == {"source": "PULL_FROM_URL", "video_url": url}
    assert init["post_info"]["is_aigc"] is False and init["post_info"]["privacy_level"] == "SELF_ONLY"


def test_photo_post_needs_a_verified_jpeg_source(fake, monkeypatch):
    _info(fake)
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(caption="x", image_url=own_media("image")))
    assert not res.ok and "verified" in res.error
    assert fake.find("POST", f"{API}/post/publish/content/init/") == []


def test_photo_post_body(fake, monkeypatch):
    """With a verified origin and a JPEG rendition kind available, photos are posted with
    PULL_FROM_URL, a <=90 char title, the description and top-level is_aigc."""
    from adpilot import media_urls

    monkeypatch.setenv("TIKTOK_PULL_FROM_URL", "1")
    monkeypatch.setattr(media_urls, "KINDS", ("image", "video", "jpeg"))
    _info(fake)
    fake.on("POST", f"{API}/post/publish/content/init/", json={"data": {"publish_id": "ph1"}, "error": OK})
    _status(fake, "PUBLISH_COMPLETE")
    urls = [{"type": "image", "url": own_media("image")} for _ in range(2)]
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(caption="T" * 120 + "\nbody", media_urls=urls))
    assert res.ok, res.error
    body = fake.find("POST", f"{API}/post/publish/content/init/")[0].json
    assert body["media_type"] == "PHOTO" and body["post_mode"] == "DIRECT_POST" and body["is_aigc"] is True
    assert body["source_info"]["source"] == "PULL_FROM_URL" and len(body["source_info"]["photo_images"]) == 2
    assert all("/m/jpeg/" in u for u in body["source_info"]["photo_images"])
    assert len(body["post_info"]["title"]) <= 90 and body["post_info"]["privacy_level"] == "PUBLIC_TO_EVERYONE"


def test_privacy_must_be_offered_by_the_creator(fake):
    _info(fake)
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(video_url=own_media("video"),
                                                              extra={"privacy_level": "FOLLOWER_OF_CREATOR"}))
    assert not res.ok and "not available" in res.error
    assert fake.find("POST", f"{API}/post/publish/video/init/") == []
    assert tiktok.TikTokConnector.choose_privacy(["SELF_ONLY"], None) == "SELF_ONLY"
    with pytest.raises(_common.NetworkError):
        tiktok.TikTokConnector.choose_privacy([], None)


def test_branded_content_cannot_be_private(fake):
    _info(fake)
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(
        video_url=own_media("video"), extra={"privacy_level": "SELF_ONLY", "brand_content_toggle": True}))
    assert not res.ok and "branded" in res.error


def test_unaudited_app_error_is_explained(fake):
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/", status=403,
            json={"error": {"code": "unaudited_client_can_only_post_to_private_accounts", "message": "..."}})
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(video_url=own_media("video")))
    assert res.raw["error_kind"] == "permission" and "Only me" in res.error
    assert res.raw["code"] == "unaudited_client_can_only_post_to_private_accounts"


def test_failed_processing_reports_the_reason(fake):
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/",
            json={"data": {"publish_id": "p3", "upload_url": "https://open-upload.tiktokapis.com/u"}, "error": OK})
    fake.on("PUT", "https://open-upload.tiktokapis.com/u", status=201)
    _status(fake, "FAILED")
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(video_url=own_media("video")))
    assert not res.ok and "too long or too short" in res.error


def test_init_is_rate_limited_client_side(fake):
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/", json={"data": {"publish_id": "p"}, "error": OK})
    _status(fake, *(["PUBLISH_COMPLETE"] * 10))
    for _ in range(6):
        tiktok.INIT_WINDOW.take(_common.token_key("act"))
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(video_url=own_media("video")))
    assert res.raw["error_kind"] == "rate" and res.raw["retry_after"] >= 1
    assert fake.find("POST", f"{API}/post/publish/video/init/") == []


def test_chunk_plan_follows_the_media_transfer_rules():
    MB = 1024 * 1024
    assert tiktok.plan_chunks(3 * MB) == (3 * MB, 1)
    assert tiktok.plan_chunks(64 * MB) == (64 * MB, 1)
    chunk, count = tiktok.plan_chunks(105 * MB + 7)
    assert chunk == 10 * MB and count == 10                     # last chunk takes the remainder (15 MB)
    assert (105 * MB + 7) - chunk * (count - 1) <= 128 * MB


def test_multi_chunk_upload_ranges(fake, monkeypatch):
    big = MP4 + b"\x00" * (70 * 1024 * 1024)
    from adpilot import gallery, media_urls

    mid, _ = gallery.save_video(big, account_id="acme")
    url = media_urls.absolute(media_urls.sign(mid, "video"))
    _info(fake)
    fake.on("POST", f"{API}/post/publish/video/init/",
            json={"data": {"publish_id": "p4", "upload_url": "https://open-upload.tiktokapis.com/m"}, "error": OK})
    fake.on("PUT", "https://open-upload.tiktokapis.com/m", status=206)
    _status(fake, "PUBLISH_COMPLETE")
    res = tt().publish(Target(id="OPEN1"), "act", PostPayload(video_url=url))
    assert res.ok, res.error
    puts = fake.find("PUT", "https://open-upload.tiktokapis.com/m")
    init = fake.find("POST", f"{API}/post/publish/video/init/")[0].json["source_info"]
    assert len(puts) == init["total_chunk_count"] == len(big) // (10 * 1024 * 1024)
    assert b"".join(p.body for p in puts) == big
    assert puts[-1].headers["content-range"].endswith(f"-{len(big) - 1}/{len(big)}")
