"""YouTube (Data API v3 resumable upload) and Google Business Profile local posts."""
from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from networks_fake import MP4
from networks_fixtures import env, fake, own_media  # noqa: F401

YT = "https://www.googleapis.com/youtube/v3"
UP = "https://www.googleapis.com/upload/youtube/v3/videos"
SESSION = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&upload_id=XYZ"


def yt():
    return base.get("youtube")


def gbp():
    return base.get("google_business")


def test_google_auth_url_asks_for_offline_access_with_pkce(env):
    url = yt().auth_url("ST", "https://app.example.com/cb", code_challenge="CH")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert q["access_type"] == ["offline"] and q["prompt"] == ["consent"] and q["code_challenge"] == ["CH"]
    assert q["scope"] == ["https://www.googleapis.com/auth/youtube.upload "
                          "https://www.googleapis.com/auth/youtube.readonly"]
    q2 = parse_qs(urlparse(gbp().auth_url("ST", "https://app.example.com/cb")).query)
    assert q2["scope"] == ["https://www.googleapis.com/auth/business.manage"] and q2["client_id"] == ["g-id"]


def test_google_refresh_keeps_the_refresh_token_and_maps_invalid_grant(fake):
    fake.on("POST", "https://oauth2.googleapis.com/token", once=True,
            json={"access_token": "ya29.new", "expires_in": 3599, "scope": "x", "token_type": "Bearer"})
    t = yt().refresh(TokenSet(access_token="ya29.old", refresh_token="1//rt"))
    assert t.access_token == "ya29.new" and t.refresh_token == "1//rt"
    fake.on("POST", "https://oauth2.googleapis.com/token", status=400,
            json={"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
    import pytest

    from adpilot.publish.networks._common import NetworkError

    with pytest.raises(NetworkError) as e:
        yt().refresh(TokenSet(access_token="ya29.old", refresh_token="1//rt"))
    assert e.value.kind == "auth"


def test_youtube_channels_are_targets(fake):
    fake.on("GET", f"{YT}/channels", json={"items": [{"id": "UC1", "snippet": {"title": "Acme TV",
                                                                               "customUrl": "@acme"}}]})
    ts = yt().list_targets(TokenSet(access_token="ya29"))
    assert [(t.id, t.name) for t in ts] == [("UC1", "Acme TV")]
    assert fake.calls[0].params == {"part": "snippet", "mine": "true", "maxResults": "50"}


def test_youtube_short_upload_with_synthetic_media_disclosure(fake):
    fake.on("POST", UP, headers={"location": SESSION})
    fake.on("PUT", UP, json={"id": "dQw4w9WgXcQ", "status": {"uploadStatus": "uploaded"}})
    res = yt().publish(Target(id="UC1"), "ya29", PostPayload(caption="Spring <sale> is here\nAll week #sale",
                                                             link="https://acme.example", format="reel",
                                                             video_url=own_media("video")))
    assert res.ok, res.error
    assert res.permalink == "https://www.youtube.com/shorts/dQw4w9WgXcQ"
    init = fake.find("POST", UP)[0]
    assert init.params == {"uploadType": "resumable", "part": "snippet,status"}
    assert init.headers["x-upload-content-length"] == str(len(MP4))
    meta = init.json
    assert meta["snippet"]["title"] == "Spring sale is here #Shorts"
    assert "<" not in meta["snippet"]["description"] and meta["snippet"]["description"].endswith("https://acme.example")
    assert meta["snippet"]["tags"] == ["sale"]
    assert meta["status"]["containsSyntheticMedia"] is True and meta["status"]["privacyStatus"] == "public"
    assert meta["status"]["selfDeclaredMadeForKids"] is False
    put = fake.find("PUT", UP)[0]
    assert put.body == MP4 and put.url == SESSION


def test_youtube_native_schedule_and_quota_error(fake):
    later = int(time.time()) + 3 * 3600
    fake.on("POST", UP, headers={"location": SESSION}, once=True)
    fake.on("PUT", UP, json={"id": "abcdefghijk"})
    res = yt().publish(Target(id="UC1"), "ya29", PostPayload(caption="Later", scheduled_unix=later,
                                                             video_url=own_media("video")))
    assert res.ok and res.scheduled is True and res.permalink.endswith("watch?v=abcdefghijk")
    st = fake.find("POST", UP)[0].json["status"]
    assert st["privacyStatus"] == "private" and st["publishAt"].endswith("Z")
    fake.on("POST", UP, status=403, json={"error": {"code": 403, "message": "quota",
                                                    "errors": [{"reason": "quotaExceeded"}]}})
    res = yt().publish(Target(id="UC1"), "ya29", PostPayload(video_url=own_media("video")))
    assert res.raw["error_kind"] == "rate" and "quota" in res.error


def test_youtube_needs_exactly_one_video(fake):
    res = yt().publish(Target(id="UC1"), "ya29", PostPayload(image_url="https://cdn.example/a.png"))
    assert not res.ok and "video" in res.error and fake.calls == []


def test_gbp_locations_are_targets(fake):
    fake.on("GET", "https://mybusinessaccountmanagement.googleapis.com/v1/accounts",
            json={"accounts": [{"name": "accounts/10", "accountName": "Acme Group"}, {"name": "weird"}]})
    fake.on("GET", "https://mybusinessbusinessinformation.googleapis.com/v1/accounts/10/locations",
            json={"locations": [{"name": "locations/20", "title": "Acme Soho"}]})
    ts = gbp().list_targets(TokenSet(access_token="ya29"))
    assert [(t.id, t.name) for t in ts] == [("accounts/10/locations/20", "Acme Soho")]
    assert fake.calls[1].params["readMask"] == "name,title"


def test_gbp_local_post_with_photo_and_cta(fake):
    fake.on("POST", "https://mybusiness.googleapis.com/v4/accounts/10/locations/20/localPosts",
            json={"name": "accounts/10/locations/20/localPosts/abc", "state": "LIVE",
                  "searchUrl": "https://local.google.com/place?id=1&use=posts&lpsid=abc"})
    url = own_media("image")
    res = gbp().publish(Target(id="accounts/10/locations/20"), "ya29",
                        PostPayload(caption="Open late today", link="https://acme.example/menu", image_url=url,
                                    extra={"cta": "order"}))
    assert res.ok and res.remote_id.endswith("/localPosts/abc") and res.permalink.startswith("https://local.google")
    b = fake.calls[0].json
    assert b == {"languageCode": "en", "summary": "Open late today", "topicType": "STANDARD",
                 "callToAction": {"actionType": "ORDER", "url": "https://acme.example/menu"},
                 "media": [{"mediaFormat": "PHOTO", "sourceUrl": url}]}


def test_gbp_refuses_video_and_bad_targets_and_maps_rejection(fake):
    r = gbp().publish(Target(id="accounts/10/locations/20"), "ya29", PostPayload(video_url="https://a/v.mp4",
                                                                                 caption="x"))
    assert not r.ok and "photos only" in r.error
    r = gbp().publish(Target(id="accounts/10/../x"), "ya29", PostPayload(caption="x"))
    assert not r.ok and "location" in r.error
    assert fake.calls == []
    fake.on("POST", "https://mybusiness.googleapis.com/v4/accounts/10/locations/20/localPosts",
            json={"name": "accounts/10/locations/20/localPosts/q", "state": "REJECTED"})
    r = gbp().publish(Target(id="accounts/10/locations/20"), "ya29", PostPayload(caption="x"))
    assert not r.ok and "policy" in r.error
    fake.on("DELETE", "https://mybusiness.googleapis.com/v4/accounts/10/locations/20/localPosts/q", json={})
    assert gbp().delete(Target(id="accounts/10/locations/20"), "ya29", "accounts/10/locations/20/localPosts/q")
    assert gbp().delete(Target(id="x"), "ya29", "accounts/10/locations/20/../../x") is False
