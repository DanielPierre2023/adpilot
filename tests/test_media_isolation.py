"""Generated media belongs to the account that made it: /gallery and /video/file serve
it to that account (or the platform admin) only; social platforms fetch through
HMAC-signed expiring /m/ URLs; uploads must be real images."""
from __future__ import annotations

import base64
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _png(color=(10, 120, 140)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(b, format="PNG")
    return b.getvalue()


def _data_url(raw: bytes, mime="image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


@pytest.fixture
def tenants(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    def signup(email):
        c = TestClient(app, base_url="https://testserver")   # Secure cookie (https origin)
        r = c.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200, r.text
        return c

    admin = signup("admin@x.com")
    return admin, signup("a@acme.com"), signup("b@globex.com"), TestClient(app, base_url="https://testserver")


def test_uploaded_image_is_private_to_its_account(tenants):
    admin, acme, globex, anon = tenants
    r = acme.post("/media/upload", json={"image": _data_url(_png())})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    got = acme.get(url)
    assert got.status_code == 200 and got.headers["cache-control"].startswith("private")
    assert globex.get(url).status_code == 404
    assert anon.get(url).status_code == 401
    assert admin.get(url).status_code == 200                       # platform admin oversees


def test_upload_rejects_non_images_and_reencodes(tenants):
    _admin, acme, _g, _a = tenants
    assert acme.post("/media/upload", json={"image": _data_url(b"not an image at all")}).status_code == 400
    assert acme.post("/media/upload", json={"image": "data:text/html;base64,PGI+"}).status_code == 400
    jpg = io.BytesIO()
    Image.new("RGB", (4, 4), (1, 2, 3)).save(jpg, format="JPEG")
    r = acme.post("/media/upload", json={"image": _data_url(jpg.getvalue(), "image/jpeg")})
    assert r.status_code == 200
    body = acme.get(r.json()["url"]).content
    assert body.startswith(b"\x89PNG")                              # re-encoded


def test_video_is_private_to_its_account(tenants):
    from adpilot import gallery, request_ctx
    from adpilot.auth import parse_token  # noqa: F401  (import check)

    _admin, acme, globex, _a = tenants
    aid = acme.get("/auth/me").json()["accountId"]
    request_ctx.set_account(aid)
    try:
        vid, url = gallery.save_video(b"\x00\x00\x00\x18ftypmp42fake")
    finally:
        request_ctx.set_account(None)
    assert acme.get(url).status_code == 200
    assert globex.get(url).status_code == 404
    assert acme.get("/video/file/..%2F..%2Fetc").status_code == 404
    # HEAD is served by the same handler (outside the OpenAPI schema)
    h = acme.head(url)
    assert h.status_code == 200 and h.content == b""
    assert globex.head(url).status_code == 404


def test_signed_url_lets_a_platform_fetch_without_a_session(tenants):
    from adpilot import gallery, media_urls, request_ctx

    _admin, acme, _g, anon = tenants
    aid = acme.get("/auth/me").json()["accountId"]
    request_ctx.set_account(aid)
    try:
        mid, _url = gallery.save(_png())
    finally:
        request_ctx.set_account(None)
    path = media_urls.sign(mid, "image", ttl=60)
    assert media_urls.absolute(path).startswith("https://app.example/m/image/")
    r = anon.get(path)
    assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
    tampered = path.replace("sig=", "sig=x")
    assert anon.get(tampered).status_code == 404
    other_kind = path.replace("/m/image/", "/m/video/")
    assert anon.get(other_kind).status_code == 404
    expired = media_urls.sign(mid, "image", ttl=1, now=0)
    assert anon.get(expired).status_code == 404


def test_legacy_unowned_media_policy(tenants, monkeypatch):
    from adpilot import gallery

    _admin, acme, globex, _a = tenants
    # bytes on disk with no ownership record (saved before ownership existed)
    import os
    import secrets

    mid = secrets.token_hex(16)
    (gallery._dir() / f"{mid}.png").write_bytes(_png())
    assert globex.get(f"/gallery/{mid}.png").status_code == 200       # default: still readable
    monkeypatch.setenv("ADPILOT_SERVE_LEGACY_MEDIA", "0")
    assert globex.get(f"/gallery/{mid}.png").status_code == 404
    assert os.path.exists(gallery._dir() / f"{mid}.png")
