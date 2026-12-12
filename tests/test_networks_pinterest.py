"""Pinterest API v5 connector against a scripted fake."""
from __future__ import annotations

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from networks_fake import MP4
from networks_fixtures import env, fake, own_media  # noqa: F401

API = "https://api.pinterest.com/v5"
S3 = "https://pinterest-media-upload.s3-accelerate.amazonaws.com/"


def pin():
    return base.get("pinterest")


def test_token_exchange_with_basic_auth(fake):
    fake.on("POST", f"{API}/oauth/token", json={"access_token": "pina_1", "refresh_token": "pinr_1",
                                                "expires_in": 2592000, "refresh_token_expires_in": 5184000,
                                                "scope": "boards:read pins:write"})
    t = pin().exchange_code("C", "https://app.example.com/cb")
    c = fake.calls[0]
    assert c.headers["authorization"].startswith("Basic ") and "client_secret" not in c.form
    assert t.refresh_token == "pinr_1" and t.extra["refresh_expires_at"]


def test_boards_are_the_targets_with_paging(fake):
    fake.on("GET", f"{API}/user_account", json={"username": "acme"})
    pages = iter([{"items": [{"id": "111", "name": "Spring"}], "bookmark": "B2"},
                  {"items": [{"id": "222", "name": "Summer"}, {"id": "bad", "name": "x"}], "bookmark": None}])
    fake.on("GET", f"{API}/boards", handler=lambda c: next(pages))
    ts = pin().list_targets(TokenSet(access_token="pina"))
    assert [(t.id, t.name, t.kind) for t in ts] == [("111", "Spring", "board"), ("222", "Summer", "board")]
    assert fake.find("GET", f"{API}/boards")[1].params["bookmark"] == "B2"


def test_image_pin_body(fake):
    fake.on("POST", f"{API}/pins", status=201, json={"id": "987"})
    url = own_media("image")
    res = pin().publish(Target(id="111"), "pina", PostPayload(caption="Spring look\nfresh colours",
                                                              link="https://acme.example/p", image_url=url,
                                                              extra={"alt": "A dress"}))
    assert res.ok and res.permalink == "https://www.pinterest.com/pin/987/"
    b = fake.calls[0].json
    assert b["board_id"] == "111" and b["title"] == "Spring look" and b["link"] == "https://acme.example/p"
    assert b["media_source"] == {"source_type": "image_url", "url": url} and b["alt_text"] == "A dress"
    assert b["ai_disclosures"] == {"values": ["AI_MODIFIED"]}


def test_carousel_pin(fake):
    fake.on("POST", f"{API}/pins", status=201, json={"id": "988"})
    urls = [{"type": "image", "url": own_media("image")} for _ in range(3)]
    res = pin().publish(Target(id="111"), "pina", PostPayload(caption="Set", media_urls=urls,
                                                              extra={"ai_generated": False}))
    assert res.ok
    b = fake.calls[0].json
    assert b["media_source"]["source_type"] == "multiple_image_urls" and len(b["media_source"]["items"]) == 3
    assert "ai_disclosures" not in b


def test_video_pin_registers_uploads_waits_then_pins(fake):
    fake.on("POST", f"{API}/media", status=201, json={
        "media_id": "12345", "media_type": "video", "upload_url": S3,
        "upload_parameters": {"key": "uploads/1", "policy": "P", "x-amz-signature": "S"}})
    fake.on("POST", S3, status=204)
    states = iter(["registered", "succeeded"])
    fake.on("GET", f"{API}/media/12345", handler=lambda c: {"media_id": "12345", "status": next(states)})
    fake.on("POST", f"{API}/pins", status=201, json={"id": "989"})
    res = pin().publish(Target(id="111"), "pina", PostPayload(caption="Clip", video_url=own_media("video")))
    assert res.ok, res.error
    up = fake.find("POST", S3)[0]
    assert b'name="key"' in up.body and b"uploads/1" in up.body and MP4 in up.body
    assert "authorization" not in up.headers                     # the bearer token never goes to S3
    src = fake.find("POST", f"{API}/pins")[0].json["media_source"]
    assert src == {"source_type": "video_id", "media_id": "12345", "cover_image_key_frame_time": 1}


def test_failed_video_and_non_public_image(fake):
    fake.on("POST", f"{API}/media", status=201, json={"media_id": "5", "upload_url": S3, "upload_parameters": {}})
    fake.on("POST", S3, status=204)
    fake.on("GET", f"{API}/media/5", json={"status": "failed"})
    r = pin().publish(Target(id="111"), "pina", PostPayload(video_url=own_media("video")))
    assert not r.ok and r.raw["error_kind"] == "permanent"
    r = pin().publish(Target(id="111"), "pina", PostPayload(image_url="/gallery/abc"))
    assert not r.ok and "https" in r.error


def test_errors_and_delete(fake):
    fake.on("POST", f"{API}/pins", status=401, json={"code": 2, "message": "Authentication failed."})
    r = pin().publish(Target(id="111"), "pina", PostPayload(image_url="https://cdn.example/a.jpg"))
    assert r.raw["error_kind"] == "auth"
    r = pin().publish(Target(id="not-a-board"), "pina", PostPayload(image_url="https://cdn.example/a.jpg"))
    assert not r.ok and "board" in r.error
    fake.on("DELETE", f"{API}/pins/987", status=204)
    assert pin().delete(Target(id="111"), "pina", "987") is True
