"""Brand logo ingestion: fetch once (SSRF-guarded), rasterise SVG, store as a gallery asset.

``logo_asset(url, account_id) -> asset_id | None``

* The URL is fetched through :func:`adpilot.netguard.safe_get` (public hosts only,
  redirects re-checked), at most 3 MB.
* SVG logos are rasterised with resvg (``resvg-py``) when it is installed. Before
  rasterising, the SVG is sanitised: no DOCTYPE/ENTITY declarations, and every
  ``<image>`` / external ``href`` that is not an inline ``data:image`` is removed, so a
  hostile SVG cannot make the renderer read local files.
* Raster logos are decoded with Pillow (pixel bound), transparent margins trimmed,
  small logos (favicons) upscaled to a usable size; anything under 40 px is rejected
  (the layout then uses the brand-name wordmark instead of a blurry favicon).
* The result is saved to the account's gallery as PNG and cached per account+URL in
  the ``logo_assets`` records collection, so a logo is fetched once, not per creative.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re
import time
from typing import Optional

_log = logging.getLogger("adpilot.render.logo")

MAX_BYTES = 3 * 1024 * 1024
MIN_SIDE = 40
TARGET_LONG = 800
CACHE = "logo_assets"
_UA = "Mozilla/5.0 (compatible; AdPilotBrandBot/1.0)"
# the decoder's version: a remembered failure from an older decoder (no SVG, no ICO;
# v2 could not read netguard's response at all) is not a failure of THIS one, so it is
# retried instead of honoured for a day
VERSION = 3
_SITE_RETRY_S = 3600


def sanitize_svg(svg: str) -> str:
    s = re.sub(r"<!--[\s\S]*?-->", "", svg)          # comments carry nothing a logo needs
    s = re.sub(r"<!DOCTYPE[^\[>]*(\[[\s\S]*?\])?\s*>", "", s, flags=re.I)
    s = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)[A-Za-z_][\w.-]*;", "", s)
    s = re.sub(r"<!ENTITY[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<\?xml-stylesheet[^>]*\?>", "", s, flags=re.I)

    def _img(m: "re.Match") -> str:
        tag = m.group(0)
        href = re.search(r"""(?:xlink:)?href\s*=\s*["']([^"']*)["']""", tag, flags=re.I)
        if href and href.group(1).strip().lower().startswith("data:image/") \
                and not href.group(1).strip().lower().startswith("data:image/svg"):
            return tag
        return ""

    s = re.sub(r"<image\b[^>]*?(/>|>[\s\S]*?</image\s*>)", _img, s, flags=re.I)
    # external references in <use>, <feImage>, style url(...) to non-fragment targets
    s = re.sub(r"""((?:xlink:)?href\s*=\s*["'])(?!#)[^"']*(["'])""", r"\1#\2", s, flags=re.I)
    s = re.sub(r"url\(\s*['\"]?(?!#)[^)'\"]*['\"]?\s*\)", "none", s, flags=re.I)
    s = re.sub(r"@import[^;]*;", "", s, flags=re.I)
    return s


def svg_available() -> bool:
    try:
        import resvg_py  # noqa: F401

        return True
    except Exception:
        return False


def rasterize_svg(data: bytes, long_side: int = TARGET_LONG) -> Optional[bytes]:
    """PNG bytes for an SVG logo, or None (resvg missing, invalid SVG)."""
    if not svg_available():
        return None
    try:
        import resvg_py

        svg = sanitize_svg(data.decode("utf-8", "replace"))
        # Render ONCE, fitted into a long_side x long_side box: resvg scales the SVG's
        # own size (whatever it declares) into that box, so the canvas is bounded by
        # construction. A zoom computed from our own reading of the size is not safe:
        # a decoy "<svg width=1>" in a comment or a nested <svg> made us compute a huge
        # zoom, and resvg aborts the whole process when an allocation fails.
        side = max(1, int(long_side))
        png = resvg_py.svg_to_bytes(svg_string=svg, skip_system_fonts=True, width=side, height=side)
        return bytes(png)
    except Exception as e:
        _log.info("svg logo could not be rasterised: %s", type(e).__name__)
        return None


_UNITS = {"": 1.0, "px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0,
          "em": 16.0, "ex": 8.0}


def _length(v: Optional[str]) -> Optional[float]:
    m = re.match(r"^\s*([0-9]*\.?[0-9]+(?:e[+-]?\d+)?)\s*([a-z]*)\s*$", v or "", flags=re.I)
    if not m or m.group(2).lower() not in _UNITS:
        return None                               # missing, percentage or unknown unit
    n = float(m.group(1)) * _UNITS[m.group(2).lower()]
    return n if n > 0 else None


def svg_intrinsic_size(svg: str) -> tuple[float, float]:
    """The size resvg would render the root ``<svg>`` at (width/height, else the
    viewBox, else the CSS default 300x150)."""
    root = re.search(r"<svg\b[^>]*>", svg or "", flags=re.I)
    tag = root.group(0) if root else ""

    def attr(name: str) -> Optional[str]:
        m = re.search(r"""\s%s\s*=\s*["']([^"']*)["']""" % name, tag, flags=re.I)
        return m.group(1) if m else None

    w, h = _length(attr("width")), _length(attr("height"))
    vb = [float(x) for x in re.findall(r"-?[0-9]*\.?[0-9]+(?:e[+-]?\d+)?", attr("viewBox") or "")][:4]
    vw, vh = (vb[2], vb[3]) if len(vb) == 4 and vb[2] > 0 and vb[3] > 0 else (None, None)
    if w and h:
        return w, h
    if vw and vh:
        if w:
            return w, w * vh / vw
        if h:
            return h * vw / vh, h
        return vw, vh
    return (w or 300.0), (h or 150.0)


def is_svg(data: bytes, content_type: str = "") -> bool:
    head = data[:512].lstrip().lower()
    return "svg" in (content_type or "").lower() or head.startswith(b"<svg") or (
        head.startswith(b"<?xml") and b"<svg" in data[:4096].lower())


def normalize(data: bytes, content_type: str = "") -> Optional[bytes]:
    """Any supported logo file -> trimmed RGBA PNG, or None when unusable."""
    from PIL import Image

    if is_svg(data, content_type):
        data = rasterize_svg(data) or b""
        if not data:
            return None
    try:
        im = Image.open(io.BytesIO(data))
        if im.width * im.height > 25_000_000:
            return None
        if getattr(im, "n_frames", 1) > 1:
            im.seek(0)
        im = im.convert("RGBA")
    except Exception:
        return None
    bbox = im.getchannel("A").getbbox()
    if bbox:
        im = im.crop(bbox)
    if min(im.size) < 8 or max(im.size) < MIN_SIDE:
        return None
    if max(im.size) < 320:                        # small raster/favicons: upscale, gently
        scale = min(4.0, 320 / max(im.size))
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    elif max(im.size) > 1600:
        im.thumbnail((1600, 1600), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()


def fetch(url: str) -> tuple[bytes, str]:
    """(bytes, content-type) of the logo at ``url``; (b"", "") when it is not there,
    is larger than MAX_BYTES or cannot be fetched safely. netguard's ``safe_get``
    returns the whole (bounded) body: there is no stream to read, so the byte limit
    is passed to it (a larger answer raises FetchLimitError, caught here)."""
    from ..netguard import FetchLimitError, safe_get

    try:
        r = safe_get(url, headers={"User-Agent": _UA, "Accept": "image/*,*/*;q=0.5"}, timeout=10,
                     max_bytes=MAX_BYTES)
    except FetchLimitError:
        return b"", ""
    if r.status_code != 200:
        return b"", ""
    data = r.content or b""
    if len(data) > MAX_BYTES:
        return b"", ""
    return data, r.headers.get("content-type", "") or ""


def logo_asset(url: Optional[str], account_id: str, *, force: bool = False) -> Optional[str]:
    """Gallery asset id of the brand logo for this account (cached), or None.

    A kit upload is already an asset (``/gallery/<id>``): it is used as it is when the
    account may see it, with no fetch. A website logo (http URL) is fetched once; a
    failed fetch is remembered for a day unless ``force`` (the user pressed import)."""
    from .. import gallery

    ref = gallery.ref_id(url)
    if ref:
        return ref if gallery.can_access(ref, account_id) else None
    if not url or not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return None
    from ..store import get_store

    key = hashlib.sha256(url.encode()).hexdigest()[:40]
    store = get_store()
    try:
        cached = store.get_record(CACHE, key, account_id)
    except Exception:
        cached = None
    if cached:
        aid = cached.get("asset_id")
        if aid is None and not force and cached.get("v") == VERSION \
                and time.time() - float(cached.get("updatedAt") or 0) < 86400:
            return None                              # remembered failure (retried after a day)
        if aid and gallery.can_access(aid, account_id):
            return aid
    asset = None
    try:
        data, ctype = fetch(url)
        png = normalize(data, ctype) if data else None
        if png:
            saved = gallery.save(png, account_id=account_id)
            asset = saved[0] if saved else None
    except Exception as e:
        _log.info("logo fetch failed: %s", type(e).__name__)
    try:
        store.put_record(CACHE, key, {"asset_id": asset, "url": url[:2048], "v": VERSION}, account_id)
    except Exception:
        pass
    return asset


def find_site_logo(site_url: Optional[str], *, timeout: int = 12, render: bool = True) -> Optional[str]:
    """The logo URL the website shows, through the extractor's cascade (an ``<img>``
    hint, the rendered DOM when the page is a JS shell, the web manifest, the usual
    paths, the icons): SVG, PNG, JPEG, WebP, ICO or GIF, whatever the site has. None
    when the site shows nothing usable. Never raises."""
    if not site_url or not str(site_url).startswith(("http://", "https://")):
        return None
    try:
        from bs4 import BeautifulSoup

        from ..brand import extractor as _ex

        resp = _ex._get(str(site_url), timeout=timeout)
        if resp.status_code >= 400:
            return None
        html = resp.text
        final_url = str(resp.url)
        soup = BeautifulSoup(html[: _ex.PAGE_BYTES], "html.parser")
        dom: dict = {}

        def _render() -> Optional[str]:
            if "dom" not in dom:
                dom["dom"] = _ex._render_dom(final_url, html)
            return dom["dom"]

        url, _src = _ex._pick_logo(soup, final_url, render=_render if render else None)
        return url
    except Exception as e:
        _log.info("site logo lookup failed: %s", type(e).__name__)
        return None


def ensure_brand_logo(brand, account_id: str, *, save: bool = True) -> Optional[str]:
    """The gallery asset id of the brand's logo, found whatever it takes, so every
    creative and video carries it: the kit upload or imported asset as it is; the
    website logo the extractor noted (``logo_url``) fetched and decoded in any format;
    and when there is none, or it cannot be read, the website is looked at again for
    its logo (once an hour per brand when nothing is found). A logo that is found
    becomes the brand's kit asset (``/gallery/<id>``), saved on the brand when ``save``,
    so the next creative needs no fetch. None only when the website really shows no
    usable logo (the layout then uses the brand-name wordmark)."""
    from .. import gallery

    url = getattr(brand, "logo_url", None)
    ref = gallery.ref_id(url)
    if ref:
        if gallery.can_access(ref, account_id):
            return ref
        url = None                                   # another account's asset: not this brand's
    asset = None
    if url and isinstance(url, str) and url.startswith(("http://", "https://")):
        asset = logo_asset(url, account_id)
    site = getattr(brand, "url", None)
    if not asset and site and str(site).startswith(("http://", "https://")):
        asset = _site_logo_asset(str(site), account_id)
    if asset:
        try:
            brand.logo_url = f"/gallery/{asset}"
            if save:
                from ..store import get_store

                get_store().save_brand(brand, account_id)
        except Exception as e:
            _log.info("brand logo could not be saved: %s", type(e).__name__)
    return asset


def _site_logo_asset(site: str, account_id: str) -> Optional[str]:
    """``find_site_logo`` + ``logo_asset`` remembered per site (a found logo for good,
    nothing found for an hour), so a site without a logo is not fetched per creative."""
    from .. import gallery
    from ..store import get_store

    key = "site-" + hashlib.sha256(site.encode()).hexdigest()[:40]
    store = get_store()
    try:
        cached = store.get_record(CACHE, key, account_id)
    except Exception:
        cached = None
    if cached:
        aid = cached.get("asset_id")
        if aid and gallery.can_access(aid, account_id):
            return aid
        if aid is None and cached.get("v") == VERSION \
                and time.time() - float(cached.get("updatedAt") or 0) < _SITE_RETRY_S:
            return None
    found = find_site_logo(site)
    asset = logo_asset(found, account_id, force=True) if found else None
    try:
        store.put_record(CACHE, key, {"asset_id": asset, "url": (found or "")[:2048], "site": site[:2048],
                                      "v": VERSION}, account_id)
    except Exception:
        pass
    return asset
