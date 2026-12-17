"""The website logo on every creative and video, whatever its format
(render/logo.py: ``ensure_brand_logo``, ``find_site_logo``, the version-aware cache).

The user's rule: the logo is ALWAYS taken from the website (SVG, PNG, JPEG, WebP, ICO,
GIF) and placed on every generated picture and video. Nothing here touches the network.
"""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" '
       b'rx="12" fill="#0504AA"/><circle cx="32" cy="32" r="14" fill="#ffffff"/></svg>')
BADGE = "https://mouflon.top/media/mouflon-badge.svg"


def _png(w=320, h=120, color=(200, 30, 30, 255)) -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://studio.example")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, request_ctx, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    cust = TestClient(app, base_url="https://testserver")
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert cust.post("/brands", json={"name": "Mouflon", "slug": "mouflon", "url": "https://mouflon.top",
                                      "tagline": "Stories from the mountain", "languages": ["en"]}).status_code == 200
    request_ctx.set_account(aid)
    return cust, aid


def _brand(aid):
    from adpilot.config import load_brands

    return load_brands(account_id=aid)["mouflon"]


def test_a_failure_remembered_by_an_older_decoder_is_retried(env, monkeypatch):
    """Before SVG support a site's SVG badge failed and the failure was remembered for a
    day. The new decoder does not honour that memory: it fetches again, and reads it."""
    from adpilot import gallery
    from adpilot.render import logo as _logo
    from adpilot.store import get_store

    if not _logo.svg_available():
        pytest.skip("resvg not installed")
    cust, aid = env
    import hashlib

    key = hashlib.sha256(BADGE.encode()).hexdigest()[:40]
    get_store().put_record(_logo.CACHE, key, {"asset_id": None, "url": BADGE}, aid)      # no version: old decoder
    calls = []
    monkeypatch.setattr(_logo, "fetch", lambda url: (calls.append(url), (SVG, "image/svg+xml"))[1])
    asset = _logo.logo_asset(BADGE, aid)
    assert asset and gallery.can_access(asset, aid) and calls == [BADGE]
    assert get_store().get_record(_logo.CACHE, key, aid)["v"] == _logo.VERSION
    # a failure of THIS decoder is still remembered (no fetch storm)
    monkeypatch.setattr(_logo, "fetch", lambda url: (calls.append(url), (b"", ""))[1])
    get_store().put_record(_logo.CACHE, key, {"asset_id": None, "url": BADGE, "v": _logo.VERSION}, aid)
    assert _logo.logo_asset(BADGE, aid) is None and len(calls) == 1


def test_the_creative_logo_is_found_on_the_website_when_the_brand_has_none(env, monkeypatch):
    from adpilot import gallery
    from adpilot.render import logo as _logo
    from adpilot.store import get_store

    if not _logo.svg_available():
        pytest.skip("resvg not installed")
    cust, aid = env
    b = _brand(aid)
    b.logo_url = None                                   # the extractor of the day found nothing
    get_store().save_brand(b, aid)
    looked = []
    monkeypatch.setattr(_logo, "find_site_logo", lambda site, **kw: (looked.append(site), BADGE)[1])
    monkeypatch.setattr(_logo, "fetch", lambda url: (SVG, "image/svg+xml"))
    asset = _logo.ensure_brand_logo(b, aid)
    assert asset and gallery.can_access(asset, aid)
    assert looked == ["https://mouflon.top"]
    assert b.logo_url == f"/gallery/{asset}"                      # the brand now owns the kit asset
    assert _brand(aid).logo_url == f"/gallery/{asset}"            # ... and it is saved
    png = gallery.load_image(asset)
    im = Image.open(io.BytesIO(png))
    assert im.format == "PNG" and im.mode == "RGBA" and min(im.size) >= 300
    # the next creative needs no lookup and no fetch
    assert _logo.ensure_brand_logo(b, aid) == asset and looked == ["https://mouflon.top"]
    # the generate core's wrapper and the composer loader see the same asset
    from adpilot.api.app import _rp_ensure_logo
    from adpilot.generate.compose import _load_logo

    assert _rp_ensure_logo(b, aid) == asset
    assert _load_logo(b.logo_url, 150, aid).size[0] <= 150


def test_a_website_without_a_logo_is_looked_at_once_an_hour(env, monkeypatch):
    from adpilot.render import logo as _logo
    from adpilot.store import get_store

    cust, aid = env
    b = _brand(aid)
    b.logo_url = None
    get_store().save_brand(b, aid)
    looked = []
    monkeypatch.setattr(_logo, "find_site_logo", lambda site, **kw: (looked.append(site), None)[1])
    assert _logo.ensure_brand_logo(b, aid) is None
    assert _logo.ensure_brand_logo(b, aid) is None and looked == ["https://mouflon.top"]
    assert b.logo_url is None                                      # nothing invented


def test_an_unreadable_logo_url_falls_back_to_the_website_lookup(env, monkeypatch):
    """The brand points at a logo file that cannot be read (gone, HTML page): the
    website itself is asked again and its real logo is taken."""
    from adpilot import gallery
    from adpilot.render import logo as _logo
    from adpilot.store import get_store

    if not _logo.svg_available():
        pytest.skip("resvg not installed")
    cust, aid = env
    b = _brand(aid)
    b.logo_url = "https://mouflon.top/old-logo.png"
    get_store().save_brand(b, aid)
    monkeypatch.setattr(_logo, "find_site_logo", lambda site, **kw: BADGE)
    monkeypatch.setattr(_logo, "fetch", lambda url: (SVG, "image/svg+xml") if url == BADGE else (b"<html>", "text/html"))
    asset = _logo.ensure_brand_logo(b, aid)
    assert asset and gallery.can_access(asset, aid) and b.logo_url == f"/gallery/{asset}"


def test_find_site_logo_reads_the_svg_icon_of_a_page_with_no_img(monkeypatch):
    from adpilot.brand import extractor as _ex
    from adpilot.render import logo as _logo

    class Resp:
        status_code = 200
        url = "https://mouflon.top/"
        text = ('<!doctype html><html><head><title>Mouflon</title>'
                '<link rel="icon" type="image/svg+xml" href="/media/mouflon-badge.svg"></head>'
                '<body><h1>Stories</h1></body></html>')

    monkeypatch.setattr(_ex, "_get", lambda url, timeout=15, **kw: Resp())
    monkeypatch.setattr(_ex, "_probe_logo", lambda *a, **k: None)
    monkeypatch.setattr(_ex, "_manifest_logo", lambda *a, **k: None)
    assert _logo.find_site_logo("https://mouflon.top", render=False) == BADGE
    assert _logo.find_site_logo("not a url") is None
    monkeypatch.setattr(_ex, "_get", lambda url, timeout=15, **kw: (_ for _ in ()).throw(TimeoutError("slow")))
    assert _logo.find_site_logo("https://mouflon.top", render=False) is None      # never raises


def test_normalize_reads_webp_ico_and_gif_logos():
    from adpilot.render import logo as _logo

    for fmt, ctype in (("WEBP", "image/webp"), ("ICO", "image/x-icon"), ("GIF", "image/gif"), ("JPEG", "image/jpeg")):
        im = Image.new("RGBA", (128, 128), (10, 120, 140, 255))
        buf = io.BytesIO()
        (im.convert("RGB") if fmt == "JPEG" else im).save(buf, format=fmt)
        png = _logo.normalize(buf.getvalue(), ctype)
        assert png, fmt
        out = Image.open(io.BytesIO(png))
        assert out.format == "PNG" and out.mode == "RGBA" and max(out.size) >= 320, fmt


def test_the_video_brand_kit_carries_the_website_logo(env, monkeypatch):
    from adpilot import gallery
    from adpilot.render import logo as _logo
    from adpilot.store import get_store
    from adpilot.video import pipeline as vp

    if not _logo.svg_available():
        pytest.skip("resvg not installed")
    cust, aid = env
    b = _brand(aid)
    b.logo_url = None
    get_store().save_brand(b, aid)
    monkeypatch.setattr(_logo, "find_site_logo", lambda site, **kw: BADGE)
    monkeypatch.setattr(_logo, "fetch", lambda url: (SVG, "image/svg+xml"))
    kit = vp._brand_kit({"brand": "mouflon"}, {"id": aid}, aid)
    assert kit.logo_png and Image.open(io.BytesIO(kit.logo_png)).format == "PNG"
    saved = _brand(aid)
    assert gallery.ref_id(saved.logo_url) and kit.logo_png == gallery.load_image(gallery.ref_id(saved.logo_url))


# --------------------------------------------------------------------------- #
# Regression: netguard's safe_get returns a SafeResponse (the whole, bounded body;
# no ``raw`` stream). The logo fetch read ``r.raw`` and so raised on EVERY website
# logo, remembered the failure for a day and left every creative without the logo.
# --------------------------------------------------------------------------- #
def test_fetch_reads_netguards_safe_response(monkeypatch):
    from adpilot import netguard
    from adpilot.render import logo as _logo

    seen: dict = {}

    def fake_safe_get(url, **kw):
        seen.update(kw)
        return netguard.SafeResponse(200, {"content-type": "image/svg+xml"}, SVG, url)

    monkeypatch.setattr(netguard, "safe_get", fake_safe_get)
    data, ctype = _logo.fetch("https://brand.example/logo.svg")
    assert data == SVG and ctype == "image/svg+xml"
    assert "stream" not in seen and seen.get("max_bytes") == _logo.MAX_BYTES

    def too_big(url, **kw):
        raise netguard.FetchLimitError("response larger than 3145728 bytes")

    monkeypatch.setattr(netguard, "safe_get", too_big)
    assert _logo.fetch("https://brand.example/huge.png") == (b"", "")

    monkeypatch.setattr(netguard, "safe_get",
                        lambda url, **kw: netguard.SafeResponse(404, {}, b"", url))
    assert _logo.fetch("https://brand.example/missing.png") == (b"", "")


def test_a_website_logo_reaches_the_gallery_through_netguard(env, monkeypatch):
    """End to end with the real SafeResponse: the SVG badge becomes a gallery PNG
    asset (nothing is faked between logo_asset and the fetch)."""
    from adpilot import netguard
    from adpilot.render import logo as _logo

    monkeypatch.setattr(netguard, "safe_get",
                        lambda url, **kw: netguard.SafeResponse(200, {"content-type": "image/svg+xml"}, SVG, url))
    aid = _logo.logo_asset("https://brand.example/media/logo-light.svg", "acct-1")
    assert aid, "the website logo was not stored"
    from adpilot import gallery
    png = gallery.load_image(aid)
    assert png and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_a_failure_remembered_by_the_stream_reading_decoder_is_retried(env, monkeypatch):
    """v2 could not read netguard's response at all, so a logo failure it remembered
    (every website logo, for a day) is retried by this decoder."""
    from adpilot import netguard
    from adpilot.render import logo as _logo
    from adpilot.store import get_store

    url = "https://brand.example/logo.svg"
    key = __import__("hashlib").sha256(url.encode()).hexdigest()[:40]
    get_store().put_record(_logo.CACHE, key, {"asset_id": None, "url": url, "v": 2}, "acct-1")
    monkeypatch.setattr(netguard, "safe_get",
                        lambda u, **kw: netguard.SafeResponse(200, {"content-type": "image/svg+xml"}, SVG, u))
    assert _logo.logo_asset(url, "acct-1")
