"""X API v2 connector (posts + media upload v2) against a scripted fake."""
from __future__ import annotations

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import x as xmod
from networks_fake import MP4, PNG
from networks_fixtures import env, fake, own_media  # noqa: F401

API = "https://api.x.com/2"


def xc():
    return base.get("x")


def _upload_routes(fake, mid="1880000000000000001", processing=None):
    fake.on("POST", f"{API}/media/upload/initialize", json={"data": {"id": mid, "media_key": "3_1",
                                                                      "expires_after_secs": 86400}})
    fake.on("POST", f"{API}/media/upload/{mid}/append", status=204)
    fin = {"data": {"id": mid, "size": 1}}
    if processing:
        fin["data"]["processing_info"] = {"state": "pending", "check_after_secs": 1}
    fake.on("POST", f"{API}/media/upload/{mid}/finalize", json=fin)
    if processing:
        it = iter(processing)
        fake.on("GET", f"{API}/media/upload", handler=lambda c: {"data": {"id": mid, "processing_info": next(it)}})


def test_code_exchange_uses_basic_auth_and_the_pkce_verifier(fake):
    fake.on("POST", f"{API}/oauth2/token", json={"access_token": "AT", "refresh_token": "RT", "expires_in": 7200,
                                                 "scope": "tweet.write users.read", "token_type": "bearer"})
    t = xc().exchange_code("C", "https://app.example.com/cb", code_verifier="V" * 50)
    call = fake.calls[0]
    assert call.headers["authorization"] == "Basic eC1pZDp4LXNlY3JldA=="       # base64("x-id:x-secret")
    assert call.form == {"grant_type": "authorization_code", "code": "C",
                         "redirect_uri": "https://app.example.com/cb", "code_verifier": "V" * 50}
    assert t.refresh_token == "RT" and t.expires_at


def test_text_post_fits_280_and_keeps_the_link_whole(fake):
    fake.on("POST", f"{API}/tweets", status=201, handler=lambda c: (201, {"data": {"id": "1", "text": ""}}))
    long = "word " * 80
    res = xc().publish(Target(id="9"), "AT", PostPayload(caption=long, link="https://acme.example/very/long/path"))
    assert res.ok and res.permalink == "https://x.com/i/web/status/1"
    text = fake.calls[0].json["text"]
    assert text.endswith("…\n\nhttps://acme.example/very/long/path") and xmod.weighted_len(text) <= 280
    assert "media" not in fake.calls[0].json


def test_weighted_length():
    assert xmod.weighted_len("abc") == 3
    assert xmod.weighted_len("see https://a.example/" + "x" * 100) == 4 + 23
    assert xmod.weighted_len("日本") == 4


def test_image_post_uses_chunked_upload_v2(fake):
    _upload_routes(fake)
    fake.on("POST", f"{API}/tweets", status=201, json={"data": {"id": "2"}})
    res = xc().publish(Target(id="9"), "AT", PostPayload(caption="pic", image_url=own_media("image")))
    assert res.ok, res.error
    init = fake.find("POST", f"{API}/media/upload/initialize")[0].json
    assert init == {"media_type": "image/png", "total_bytes": len(PNG), "media_category": "tweet_image"}
    app = fake.find("POST", f"{API}/media/upload/1880000000000000001/append")[0]
    assert b'name="segment_index"' in app.body and PNG in app.body
    assert fake.find("POST", f"{API}/tweets")[0].json == {"text": "pic",
                                                          "media": {"media_ids": ["1880000000000000001"]}}


def test_video_waits_for_processing(fake):
    _upload_routes(fake, processing=[{"state": "in_progress", "check_after_secs": 2}, None])
    fake.on("POST", f"{API}/tweets", status=201, json={"data": {"id": "3"}})
    res = xc().publish(Target(id="9"), "AT", PostPayload(caption="vid", video_url=own_media("video")))
    assert res.ok, res.error
    assert fake.find("POST", f"{API}/media/upload/initialize")[0].json["media_category"] == "tweet_video"
    status = fake.find("GET", f"{API}/media/upload")
    assert len(status) == 2 and status[0].params == {"command": "STATUS", "media_id": "1880000000000000001"}
    assert fake.slept and fake.slept[0] == 1


def test_failed_media_processing_is_permanent(fake):
    _upload_routes(fake, processing=[{"state": "failed", "error": {"message": "InvalidMedia"}}])
    res = xc().publish(Target(id="9"), "AT", PostPayload(video_url=own_media("video")))
    assert not res.ok and res.raw["error_kind"] == "permanent" and "InvalidMedia" in res.error
    assert fake.find("POST", f"{API}/tweets") == []


def test_duplicate_and_credit_errors(fake):
    fake.on("POST", f"{API}/tweets", status=403, once=True,
            json={"detail": "You are not allowed to create a Tweet with duplicate content.", "status": 403})
    fake.on("POST", f"{API}/tweets", status=402, once=True, json={"title": "CreditsDepleted"})
    r1 = xc().publish(Target(id="9"), "AT", PostPayload(caption="same"))
    assert r1.raw["error_kind"] == "permanent" and "duplicate" in r1.error
    r2 = xc().publish(Target(id="9"), "AT", PostPayload(caption="same"))
    assert r2.raw["error_kind"] == "permission" and "allowance" in r2.error


def test_too_many_images_refused_locally(fake):
    urls = [{"type": "image", "url": "https://a.example/i.png"}] * 5
    res = xc().publish(Target(id="9"), "AT", PostPayload(media_urls=urls))
    assert not res.ok and fake.calls == []


def test_list_targets_and_delete(fake):
    fake.on("GET", f"{API}/users/me", json={"data": {"id": "9", "name": "Acme", "username": "acme"}})
    ts = xc().list_targets(TokenSet(access_token="AT"))
    assert [(t.id, t.extra["username"]) for t in ts] == [("9", "acme")]
    fake.on("DELETE", f"{API}/tweets/55", json={"data": {"deleted": True}})
    assert xc().delete(Target(id="9"), "AT", "55") is True
    assert xc().delete(Target(id="9"), "AT", "../users") is False
