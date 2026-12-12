"""LinkedIn connector against a scripted fake of the versioned REST API."""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from adpilot.publish import base
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import linkedin
from networks_fake import MP4, PNG
from networks_fixtures import env, fake, own_media  # noqa: F401

API = "https://api.linkedin.com/rest"
ORG = "urn:li:organization:5515715"


def li():
    return base.get("linkedin")


def test_auth_url_and_code_exchange(fake):
    url = li().auth_url("ST", "https://app.example.com/connect/linkedin/callback")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.linkedin.com/oauth/v2/authorization?")
    assert q["scope"] == ["r_organization_admin w_organization_social"] and q["client_id"] == ["li-id"]
    assert "code_challenge" not in q
    fake.on("POST", "https://www.linkedin.com/oauth/v2/accessToken",
            json={"access_token": "AT", "expires_in": 5184000, "refresh_token": "RT",
                  "refresh_token_expires_in": 31536000, "scope": "r_organization_admin,w_organization_social"})
    t = li().exchange_code("CODE", "https://app.example.com/cb")
    assert t.access_token == "AT" and t.refresh_token == "RT"
    assert t.scopes == ("r_organization_admin", "w_organization_social") and t.extra["refresh_expires_at"]
    form = fake.calls[0].form
    assert form == {"grant_type": "authorization_code", "code": "CODE", "redirect_uri": "https://app.example.com/cb",
                    "client_id": "li-id", "client_secret": "li-secret"}


def test_code_exchange_error_is_a_clean_connector_error(fake):
    fake.on("POST", "https://www.linkedin.com/oauth/v2/accessToken", status=400,
            json={"error": "invalid_request", "error_description": "Unable to retrieve access token"})
    with pytest.raises(base.ConnectorError) as e:
        li().exchange_code("CODE", "https://app.example.com/cb")
    assert "LinkedIn refused the sign-in" in str(e.value) and "li-secret" not in str(e.value)


def test_list_targets_keeps_pages_the_member_can_post_to(fake):
    fake.on("GET", f"{API}/organizationAcls", json={"elements": [
        {"role": "ADMINISTRATOR", "organization": ORG, "state": "APPROVED"},
        {"role": "CONTENT_ADMINISTRATOR", "organizationTarget": "urn:li:organization:2", "state": "APPROVED"},
        {"role": "ANALYST", "organization": "urn:li:organization:3", "state": "APPROVED"},
        {"role": "ADMINISTRATOR", "organization": "urn:li:organization:4", "state": "REQUESTED"},
    ]})
    fake.on("GET", f"{API}/organizations/5515715", json={"localizedName": "Acme Ltd", "vanityName": "acme"})
    fake.on("GET", f"{API}/organizations/2", status=403, json={"code": "ACCESS_DENIED"})
    ts = li().list_targets(TokenSet(access_token="AT"))
    assert [(t.id, t.name) for t in ts] == [(ORG, "Acme Ltd"), ("urn:li:organization:2", "2")]
    acl = fake.calls[0]
    assert acl.params["q"] == "roleAssignee" and acl.headers["linkedin-version"] == linkedin.DEFAULT_VERSION
    assert acl.headers["x-restli-protocol-version"] == "2.0.0" and acl.headers["authorization"] == "Bearer AT"


def test_text_post_escapes_little_format_and_keeps_hashtags(fake):
    fake.on("POST", f"{API}/posts", status=201, headers={"x-restli-id": "urn:li:share:1"})
    res = li().publish(Target(id=ORG), "AT", PostPayload(caption="50% off (today) #sale @here",
                                                         link="https://acme.example/s"))
    assert res.ok and res.remote_id == "urn:li:share:1"
    assert res.permalink == "https://www.linkedin.com/feed/update/urn:li:share:1/"
    body = fake.calls[0].json
    assert body["author"] == ORG and body["lifecycleState"] == "PUBLISHED"
    assert body["commentary"] == "50% off \\(today\\) #sale \\@here\n\nhttps://acme.example/s"
    assert body["distribution"]["feedDistribution"] == "MAIN_FEED" and "content" not in body


def test_image_post_uploads_then_posts(fake):
    fake.on("POST", f"{API}/images", json={"value": {"uploadUrl": "https://www.linkedin.com/dms-uploads/abc",
                                                     "image": "urn:li:image:IMG1"}})
    fake.on("PUT", "https://www.linkedin.com/dms-uploads/abc", status=201)
    fake.on("POST", f"{API}/posts", status=201, headers={"x-restli-id": "urn:li:share:2"})
    res = li().publish(Target(id=ORG), "AT", PostPayload(caption="New", image_url=own_media("image"),
                                                         extra={"alt": "A red shoe"}))
    assert res.ok, res.error
    init, put, post = fake.calls
    assert init.params == {"action": "initializeUpload"} and init.json == {"initializeUploadRequest": {"owner": ORG}}
    assert put.body == PNG and put.headers["content-type"] == "image/png"
    assert post.json["content"] == {"media": {"id": "urn:li:image:IMG1", "altText": "A red shoe"}}


def test_multi_image_post(fake):
    n = {"i": 0}

    def slot(call):
        n["i"] += 1
        return 200, {"value": {"uploadUrl": f"https://www.linkedin.com/dms-uploads/{n['i']}",
                               "image": f"urn:li:image:I{n['i']}"}}

    fake.on("POST", f"{API}/images", handler=slot)
    fake.on("PUT", "https://www.linkedin.com/dms-uploads/*", status=201)
    fake.on("POST", f"{API}/posts", status=201, headers={"x-restli-id": "urn:li:share:3"})
    urls = [{"type": "image", "url": own_media("image")} for _ in range(3)]
    res = li().publish(Target(id=ORG), "AT", PostPayload(caption="Set", media_urls=urls))
    assert res.ok
    assert fake.find("POST", f"{API}/posts")[0].json["content"]["multiImage"]["images"] == [
        {"id": "urn:li:image:I1", "altText": ""}, {"id": "urn:li:image:I2", "altText": ""},
        {"id": "urn:li:image:I3", "altText": ""}]


def test_video_post_multipart_upload_finalize_and_wait(fake):
    fake.on("POST", f"{API}/videos", handler=lambda c: (200, {"value": {
        "video": "urn:li:video:V1", "uploadToken": "UT",
        "uploadInstructions": [{"uploadUrl": "https://www.linkedin.com/dms-uploads/v1p0", "firstByte": 0,
                                "lastByte": 99},
                               {"uploadUrl": "https://www.linkedin.com/dms-uploads/v1p1", "firstByte": 100,
                                "lastByte": len(MP4) - 1}]}}) if c.params.get("action") == "initializeUpload"
            else (200, {}))
    fake.on("PUT", "https://www.linkedin.com/dms-uploads/v1p0", headers={"etag": "E0"})
    fake.on("PUT", "https://www.linkedin.com/dms-uploads/v1p1", headers={"etag": "E1"})
    states = iter(["PROCESSING", "AVAILABLE"])
    fake.on("GET", f"{API}/videos/urn%3Ali%3Avideo%3AV1", handler=lambda c: {"status": next(states)})
    fake.on("POST", f"{API}/posts", status=201, headers={"x-restli-id": "urn:li:ugcPost:9"})
    res = li().publish(Target(id=ORG), "AT", PostPayload(caption="Watch", video_url=own_media("video"),
                                                         extra={"title": "Launch"}))
    assert res.ok, res.error
    init = fake.find("POST", f"{API}/videos")[0]
    assert init.json["initializeUploadRequest"]["fileSizeBytes"] == len(MP4)
    p0, p1 = fake.find("PUT", "https://www.linkedin.com/dms-uploads/")
    assert p0.body + p1.body == MP4
    fin = fake.find("POST", f"{API}/videos")[1]
    assert fin.params == {"action": "finalizeUpload"}
    assert fin.json["finalizeUploadRequest"] == {"video": "urn:li:video:V1", "uploadToken": "UT",
                                                 "uploadedPartIds": ["E0", "E1"]}
    assert fake.find("POST", f"{API}/posts")[0].json["content"]["media"] == {"id": "urn:li:video:V1",
                                                                            "title": "Launch"}


def test_video_processing_failure_is_permanent(fake):
    fake.on("POST", f"{API}/videos", handler=lambda c: (200, {"value": {
        "video": "urn:li:video:V2", "uploadToken": "", "uploadInstructions": [
            {"uploadUrl": "https://www.linkedin.com/dms-uploads/x", "firstByte": 0, "lastByte": len(MP4) - 1}]}})
        if c.params.get("action") == "initializeUpload" else (200, {}))
    fake.on("PUT", "https://www.linkedin.com/dms-uploads/x", headers={"etag": "E"})
    fake.on("GET", f"{API}/videos/urn%3Ali%3Avideo%3AV2", json={"status": "PROCESSING_FAILED",
                                                               "processingFailureReason": "codec"})
    res = li().publish(Target(id=ORG), "AT", PostPayload(video_url=own_media("video")))
    assert not res.ok and res.raw["error_kind"] == "permanent" and "codec" in res.error
    assert fake.find("POST", f"{API}/posts") == []


def test_upload_url_off_linkedin_is_refused(fake):
    fake.on("POST", f"{API}/images", json={"value": {"uploadUrl": "https://evil.example/up",
                                                     "image": "urn:li:image:X"}})
    res = li().publish(Target(id=ORG), "AT", PostPayload(image_url=own_media("image")))
    assert not res.ok and "evil.example" in res.error
    assert fake.find("PUT", "https://evil.example") == []


def test_access_denied_maps_to_a_clear_permission_message(fake):
    fake.on("POST", f"{API}/posts", status=403, json={"status": 403, "code": "ACCESS_DENIED",
                                                      "message": "Not enough permissions"})
    res = li().publish(Target(id=ORG), "AT", PostPayload(caption="x"))
    assert res.raw["error_kind"] == "permission" and "admin" in res.error


def test_mixed_media_and_bad_target_are_refused_without_calls(fake):
    r = li().publish(Target(id=ORG), "AT", PostPayload(media_urls=[{"type": "video", "url": "https://a/v.mp4"},
                                                                   {"type": "image", "url": "https://a/i.png"}]))
    assert not r.ok and r.raw["error_kind"] == "permanent"
    r = li().publish(Target(id="12345"), "AT", PostPayload(caption="x"))
    assert not r.ok and "reconnect" in r.error
    assert fake.calls == []


def test_delete_and_version_override(fake, monkeypatch):
    monkeypatch.setenv("LINKEDIN_API_VERSION", "202612")
    fake.on("DELETE", f"{API}/posts/urn%3Ali%3Ashare%3A1", status=204)
    assert li().delete(Target(id=ORG), "AT", "urn:li:share:1") is True
    assert fake.calls[0].headers["linkedin-version"] == "202612"
    assert fake.calls[0].headers["x-restli-method"] == "DELETE"
    monkeypatch.setenv("LINKEDIN_API_VERSION", "junk")
    assert linkedin.LinkedInConnector.version() == linkedin.DEFAULT_VERSION
