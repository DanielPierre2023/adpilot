"""Snapchat Public Profile API connector (encrypted multipart media, Stories,
Spotlight) against a scripted fake: no request leaves the process."""
from __future__ import annotations

import base64
import re
import time
from urllib.parse import parse_qs, urlparse

import pytest

from adpilot.publish import base, specs
from adpilot.publish.base import PostPayload, Target, TokenSet
from adpilot.publish.networks import snapchat as sc
from adpilot.publish.networks import tokens
from networks_fake import MP4, PNG
from networks_fixtures import ORIGIN, env, fake, own_media  # noqa: F401  (fixtures)

API = "https://businessapi.snapchat.com"
TOKEN = "https://accounts.snapchat.com/login/oauth2/access_token"
PID = "62d2298b-925b-4953-9cb0-b3a492d51d0c"
MID = "abed133c-0b1b-3676-8808-3dd6cc164909"
PROFILE = Target(id=PID, name="Acme", kind="public_profile")
UPLOAD = f"{API}/us/v1/public_profiles/{PID}/media/{MID}/multipart-upload"


def snap():
    return base.get("snapchat")


def _media_routes(fake, path=f"/us/v1/public_profiles/{PID}/media/{MID}/multipart-upload"):
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/media",
            json={"request_status": "SUCCESS", "media_id": MID, "add_path": path, "finalize_path": path})
    fake.on("POST", UPLOAD, json={"request_status": "SUCCESS"})


def _form_parts(call) -> dict:
    """``{name: [bytes, ...]}`` from a multipart request body."""
    boundary = call.headers["content-type"].split("boundary=", 1)[1].encode()
    out: dict = {}
    for seg in call.body.split(b"--" + boundary)[1:-1]:
        head, _, value = seg.partition(b"\r\n\r\n")
        name = re.search(rb'name="([^"]+)"', head).group(1).decode()
        out.setdefault(name, []).append(value[:-2])
    return out


def _decrypt(blob: bytes, key: bytes, iv: bytes) -> bytes:
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = dec.update(blob) + dec.finalize()
    un = padding.PKCS7(128).unpadder()
    return un.update(padded) + un.finalize()


# --------------------------------------------------------------------------- #
# OAuth
# --------------------------------------------------------------------------- #
def test_auth_url_and_code_exchange(fake):
    q = parse_qs(urlparse(snap().auth_url("ST", ORIGIN + "/connect/snapchat/callback", "CHAL")).query)
    assert q["client_id"] == ["sc-id"] and q["scope"] == ["snapchat-profile-api"] and q["state"] == ["ST"]
    assert "code_challenge" not in q                         # Snap documents no PKCE; state is checked
    fake.on("POST", TOKEN, json={"access_token": "SAT", "refresh_token": "SRT", "expires_in": 3600,
                                 "token_type": "Bearer", "scope": "snapchat-profile-api"}, once=True)
    t = snap().exchange_code("CODE", ORIGIN + "/connect/snapchat/callback")
    c = fake.calls[0]
    assert c.form["client_id"] == "sc-id" and c.form["client_secret"] == "sc-secret" and c.form["code"] == "CODE"
    assert t.access_token == "SAT" and t.refresh_token == "SRT" and t.expires_at > time.time() + 3000
    fake.on("POST", TOKEN, json={"access_token": "SAT2", "refresh_token": "SRT2", "expires_in": 3600})
    t2 = snap().refresh(t)
    assert fake.calls[-1].form["grant_type"] == "refresh_token" and fake.calls[-1].form["refresh_token"] == "SRT"
    assert t2.access_token == "SAT2" and t2.refresh_token == "SRT2"


def test_a_revoked_refresh_marks_the_connection_for_reconnect(fake):
    from adpilot.publish import connections

    fake.on("POST", TOKEN, status=400, json={"error": "invalid_grant", "error_description": "revoked"})
    conn = connections.save_connection({"platform": "snapchat", "token": "old", "refresh_token": "SRT",
                                        "target": PID, "name": "Acme", "expires_at": time.time() - 5}, "acme")
    assert tokens.ensure_fresh(conn, "acme")["status"] == "needs_reconnect"


def test_the_public_profile_is_the_target(fake):
    fake.on("GET", f"{API}/v1/public_profiles/my_profile", json={
        "request_status": "SUCCESS", "public_profile": {"id": PID, "display_name": "Acme",
                                                        "snap_user_name": "acme"}})
    ts = snap().list_targets(TokenSet(access_token="SAT"))
    assert [(t.id, t.name, t.kind) for t in ts] == [(PID, "Acme", "public_profile")]
    assert fake.calls[0].headers["authorization"] == "Bearer SAT"


# --------------------------------------------------------------------------- #
# posting
# --------------------------------------------------------------------------- #
def test_image_story_is_encrypted_uploaded_in_parts_and_posted(fake, monkeypatch):
    monkeypatch.setattr(sc, "PART", 16)                       # several parts from a small PNG
    _media_routes(fake)
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", json={"request_status": "SUCCESS"})
    res = snap().publish(PROFILE, "SAT", PostPayload(caption="Spring", image_url=own_media("image"),
                                                     link="https://acme.example/spring"))
    assert res.ok and res.remote_id is None and res.raw["kind"] == "story" and res.raw["media_id"] == MID
    create = fake.find("POST", f"{API}/v1/public_profiles/{PID}/media")[0].json
    assert create["type"] == "IMAGE"
    key, iv = base64.b64decode(create["key"]), base64.b64decode(create["iv"])
    assert len(key) == 32 and len(iv) == 16
    calls = fake.find("POST", UPLOAD)
    adds, fin = calls[:-1], calls[-1]
    assert len(adds) > 1 and _form_parts(fin) == {"action": [b"FINALIZE"]}
    blob = b""
    for i, c in enumerate(adds, start=1):
        p = _form_parts(c)
        assert p["action"] == [b"ADD"] and p["part_number"] == [str(i).encode()]
        blob += p["file"][0]
    assert PNG not in blob and _decrypt(blob, key, iv) == PNG        # the parts decrypt to the original
    story = fake.find("POST", f"{API}/v1/public_profiles/{PID}/stories")[0].json
    assert story == {"media_id": MID, "link": "https://acme.example/spring"}


def test_video_spotlight_with_description_and_locale(fake, monkeypatch):
    monkeypatch.setenv("SNAPCHAT_DEFAULT_LOCALE", "fr-fr")
    _media_routes(fake)
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/spotlights",
            json={"request_status": "SUCCESS", "spotlight_id": "spot_12345678"})
    res = snap().publish(PROFILE, "SAT", PostPayload(caption="x" * 300, video_url=own_media("video"),
                                                     format="reel"))
    assert res.ok and res.remote_id == "spot_12345678"
    assert fake.find("POST", f"{API}/v1/public_profiles/{PID}/media")[0].json["type"] == "VIDEO"
    body = fake.find("POST", f"{API}/v1/public_profiles/{PID}/spotlights")[0].json
    assert body["media_id"] == MID and body["locale"] == "fr_FR" and len(body["description"]) == 160
    res = snap().publish(PROFILE, "SAT", PostPayload(caption="Hi", video_url=own_media("video"), format="reel",
                                                     extra={"locale": "de_DE"}))
    assert fake.find("POST", f"{API}/v1/public_profiles/{PID}/spotlights")[-1].json["locale"] == "de_DE"
    fake.on("DELETE", f"{API}/v1/public_profiles/{PID}/spotlights/spot_12345678", status=200, json={})
    assert snap().delete(PROFILE, "SAT", "spot_12345678") is True
    assert snap().delete(PROFILE, "SAT", "") is False                 # Stories have no id to delete


def test_a_spotlight_needs_one_video_and_bad_targets_are_refused_without_calls(fake):
    r = snap().publish(PROFILE, "SAT", PostPayload(caption="Hi", image_url=own_media("image"), format="reel"))
    assert not r.ok and "Spotlight needs a video" in r.error
    r = snap().publish(PROFILE, "SAT", PostPayload(caption="Text only"))
    assert not r.ok and "exactly one" in r.error
    r = snap().publish(Target(id="../x"), "SAT", PostPayload(image_url=own_media("image")))
    assert not r.ok and "Public Profile" in r.error
    assert fake.calls == []


def test_an_upload_address_off_the_profile_path_is_refused(fake):
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/media",
            json={"request_status": "SUCCESS", "media_id": MID, "add_path": "//evil.example/upload"})
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert not r.ok and "upload address" in r.error
    assert all(c.url.startswith(API) for c in fake.calls)


def test_permission_denied_and_validation_errors(fake):
    from adpilot.publish import connections, publishers

    fake.on("POST", f"{API}/v1/public_profiles/{PID}/media", status=403, json={
        "request_status": "ERROR", "error_code": "AUTHORIZATION_PERMISSION_DENIED"}, once=True)
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert not r.ok and r.raw["error_kind"] == "permission" and "Owner or Admin" in r.error
    _media_routes(fake)
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", status=400, json={
        "request_status": "ERROR", "error_code": "VALIDATION_ERROR_LINK_NOT_ACCEPTED"}, once=True)
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image"), link="https://acme.example"))
    assert not r.ok and r.raw["error_kind"] == "permanent" and "did not accept the link" in r.error
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", status=400, json={
        "request_status": "ERROR", "error_code": "VALIDATION_ERROR_SOMETHING_NEW", "display_message": "Nope"},
        once=True)
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert r.raw["error_kind"] == "permanent" and "Nope" in r.error
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", status=429, headers={"retry-after": "30"},
            json={"request_status": "ERROR"}, once=True)
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert r.raw["error_kind"] == "rate" and r.raw["retry_after"] == 30
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", status=401, json={}, once=True)
    connections.save_connection({"platform": "snapchat", "token": "SAT", "refresh_token": "SRT", "target": PID,
                                 "name": "Acme", "expires_at": time.time() + 86400}, "acme")
    out = publishers.publish_post({"accountId": "acme", "platform": "snapchat", "image": own_media("image"),
                                   "caption": "Hi"})
    assert out["needs_connect"] is True and out["retry"] is False


def test_media_already_posting_is_accepted_not_retried(fake):
    _media_routes(fake)
    fake.on("POST", f"{API}/v1/public_profiles/{PID}/stories", status=409, json={
        "request_status": "ERROR", "error_code": "MEDIA_POSTING_ALREADY_IN_PROGRESS"})
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert r.ok and r.raw["state"] == "processing"


def test_until_snap_approves_the_app_nothing_is_called(fake, monkeypatch):
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED")
    d = snap().describe()
    assert d["availability"] == "approval_required" and "Needs Snap partner approval" in d["availability_note"]
    r = snap().publish(PROFILE, "SAT", PostPayload(image_url=own_media("image")))
    assert not r.ok and r.raw["code"] == "approval_required" and fake.calls == []
    monkeypatch.setenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", "true")
    assert snap().describe()["availability"] == "available"
    monkeypatch.delenv("SNAPCHAT_CLIENT_SECRET")
    assert snap().describe()["availability"] == "unconfigured"


# --------------------------------------------------------------------------- #
# specs + routes
# --------------------------------------------------------------------------- #
def test_specs_map_a_post_to_a_story_and_limit_spotlight_text(env):
    img = specs.MediaRef(type="image", url="https://cdn.example/a.png", width=1080, height=1920)
    vid = specs.MediaRef(type="video", url="https://cdn.example/a.mp4", width=1080, height=1920, duration=20)
    assert specs.resolve_format("snapchat", "post", [img]) == "story"
    assert specs.resolve_format("snapchat", "reel", [vid]) == "reel"
    codes = lambda out: {e["code"] for e in out if e["level"] == "error"}      # noqa: E731
    assert codes(specs.validate("snapchat", "post", "x" * 300, [img])) == set()   # a Story caption is not limited
    assert "caption_length" in codes(specs.validate("snapchat", "reel", "x" * 300, [vid]))
    assert "media_required" in codes(specs.validate("snapchat", "post", "Hi", []))
    assert specs.public_specs()["snapchat"]["label"] == "Snapchat"
    assert specs.public_specs()["reddit"]["label"] == "Reddit"
    assert codes(specs.validate("reddit", "post", "Title\n\nbody", [])) == set()   # a text post needs no media
    req = snap().media_requirements()
    assert req["caption_max"] == 160 and req["video_types"] == ["mp4"] and req["story"]["max_s"] == 300


def _signup(app, email):
    from fastapi.testclient import TestClient

    c = TestClient(app, base_url="https://testserver")
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c, r.json()


def test_connect_routes_check_the_state_and_keep_connections_per_account(fake, monkeypatch):
    from adpilot.api.app import app
    from adpilot.publish import connections

    _signup(app, "admin@x.com")
    a, me_a = _signup(app, "a@x.com")
    b, me_b = _signup(app, "b@x.com")
    url = a.get("/connect/snapchat/start").json()["url"]
    assert url.startswith("https://accounts.snapchat.com/login/oauth2/authorize?")
    state = parse_qs(urlparse(url).query)["state"][0]
    assert b.get(f"/connect/snapchat/callback?code=c&state={state}",
                 follow_redirects=False).headers["location"].endswith("status=badstate")
    assert not fake.find("POST", TOKEN)
    fake.on("POST", TOKEN, json={"access_token": "SAT", "refresh_token": "SRT", "expires_in": 3600})
    fake.on("GET", f"{API}/v1/public_profiles/my_profile", json={
        "request_status": "SUCCESS", "public_profile": {"id": PID, "display_name": "Acme"}})
    r = a.get(f"/connect/snapchat/callback?code=c&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/app?connect=snapchat&status=connected"
    assert connections.get_connection("snapchat", me_a["accountId"])["target"] == PID
    assert connections.get_connection("snapchat", me_b["accountId"]) is None
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED")
    r = a.get("/connect/snapchat/start")
    assert r.status_code == 400 and "Needs Snap partner approval" in r.json()["detail"]
