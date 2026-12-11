"""Threads API connector against a scripted fake."""
from __future__ import annotations

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from networks_fixtures import env, fake, own_media  # noqa: F401

G = "https://graph.threads.com"
API = f"{G}/v1.0"


def th():
    return base.get("threads")


def test_code_exchange_then_long_lived_token(fake):
    fake.on("POST", f"{G}/oauth/access_token", json={"access_token": "THQshort", "user_id": 17841400000000001})
    fake.on("GET", f"{G}/access_token", json={"access_token": "THQlong", "token_type": "bearer",
                                              "expires_in": 5183944})
    t = th().exchange_code("C", "https://app.example.com/cb")
    assert t.access_token == "THQlong" and t.extra["user_id"] == "17841400000000001" and t.expires_at
    ex = fake.calls[1]
    assert ex.params["grant_type"] == "th_exchange_token" and ex.params["access_token"] == "THQshort"
    assert fake.calls[0].form["client_id"] == "th-id"


def test_refresh_uses_the_access_token(fake):
    fake.on("GET", f"{G}/refresh_access_token", json={"access_token": "THQnew", "expires_in": 5184000})
    t = th().refresh(TokenSet(access_token="THQlong"))
    assert t.access_token == "THQnew" and fake.calls[0].params == {"grant_type": "th_refresh_token",
                                                                   "access_token": "THQlong"}


def test_list_targets(fake):
    fake.on("GET", f"{API}/me", json={"id": "1784", "username": "acme", "name": "Acme"})
    ts = th().list_targets(TokenSet(access_token="T"))
    assert [(t.id, t.extra["username"]) for t in ts] == [("1784", "acme")]
    assert fake.calls[0].headers["authorization"] == "Bearer T" and "access_token" not in fake.calls[0].params


def _publish_routes(fake, container_ids, statuses):
    ids = iter(container_ids)
    fake.on("POST", f"{API}/1784/threads", handler=lambda c: {"id": next(ids)})
    st = iter(statuses)
    fake.on("GET", f"{API}/*", handler=lambda c: {"permalink": "https://www.threads.com/@acme/post/XYZ"}
            if c.params.get("fields") == "permalink" else {"status": next(st), "id": "c"})
    fake.on("POST", f"{API}/1784/threads_publish", json={"id": "1799"})


def test_image_post_waits_for_the_container_and_labels_ai(fake):
    _publish_routes(fake, ["111"], ["IN_PROGRESS", "FINISHED"])
    url = own_media("image")
    res = th().publish(Target(id="1784"), "T", PostPayload(caption="New in", image_url=url))
    assert res.ok and res.remote_id == "1799" and res.permalink.endswith("/post/XYZ")
    c = fake.find("POST", f"{API}/1784/threads")[0].form
    assert c == {"media_type": "IMAGE", "image_url": url, "text": "New in", "is_made_with_ai": "true"}
    assert fake.find("POST", f"{API}/1784/threads_publish")[0].form == {"creation_id": "111"}


def test_text_post_with_link_attachment(fake):
    _publish_routes(fake, ["112"], ["FINISHED"])
    res = th().publish(Target(id="1784"), "T", PostPayload(caption="Read this", link="https://acme.example/b"))
    assert res.ok
    c = fake.find("POST", f"{API}/1784/threads")[0].form
    assert c == {"media_type": "TEXT", "text": "Read this", "link_attachment": "https://acme.example/b"}


def test_carousel_children_then_parent(fake):
    _publish_routes(fake, ["201", "202", "203"], ["FINISHED"] * 3)
    urls = [{"type": "image", "url": own_media("image")}, {"type": "video", "url": own_media("video")}]
    res = th().publish(Target(id="1784"), "T", PostPayload(caption="Duo", media_urls=urls))
    assert res.ok, res.error
    kids, parent = fake.find("POST", f"{API}/1784/threads")[:2], fake.find("POST", f"{API}/1784/threads")[2]
    assert kids[0].form["is_carousel_item"] == "true" and kids[1].form["media_type"] == "VIDEO"
    assert "is_made_with_ai" not in kids[0].form
    assert parent.form["media_type"] == "CAROUSEL" and parent.form["children"] == "201,202"
    assert parent.form["is_made_with_ai"] == "true"


def test_container_error_and_expired_token(fake):
    _publish_routes(fake, ["300"], ["ERROR"])
    r = th().publish(Target(id="1784"), "T", PostPayload(image_url=own_media("image")))
    assert not r.ok and r.raw["error_kind"] == "permanent"
    assert fake.find("POST", f"{API}/1784/threads_publish") == []
    fake.routes.clear()
    fake.on("POST", f"{API}/1784/threads", status=400,
            json={"error": {"message": "Error validating access token", "type": "OAuthException", "code": 190}})
    r = th().publish(Target(id="1784"), "T", PostPayload(caption="x"))
    assert r.raw["error_kind"] == "auth" and "reconnect" in r.error


def test_relative_media_is_refused(fake):
    r = th().publish(Target(id="1784"), "T", PostPayload(image_url="/gallery/abc"))
    assert not r.ok and "https" in r.error and fake.calls == []
