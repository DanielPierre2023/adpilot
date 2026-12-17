"""Branded ad-image composition with Pillow — no headless browser, no AI image API.

Takes a brand (colours + logo) and a piece of copy and renders a finished, on-brand
ad creative (background from the brand palette, the logo or wordmark, headline,
subhead and CTA) at the platform's pixel size. Returns a PNG as a data URI so it can
be shown inline in the admin and stored later.

Design adapts to the brand's own colours: a dark palette gets a deep gradient with an
accent glow; a light palette gets a clean light layout. Text colour is chosen for
contrast so copy is always legible.
"""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path
from typing import Optional

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from ..models import AdCopy, BrandProfile

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_UA = "Mozilla/5.0 (compatible; AdPilotBrandBot/1.0)"


def _font(name: str, size: int):
    for cand in (
        _FONTS / name,
        Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if "Bold" in name else "DejaVuSans.ttf"),
    ):
        try:
            return ImageFont.truetype(str(cand), size)
        except Exception:
            continue
    return ImageFont.load_default()


def _rgb(hex_: str, fb=(15, 38, 54)):
    try:
        h = hex_.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        return fb


def _lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _palette(brand: BrandProfile):
    roles = {c.role: c.hex for c in (brand.colors or [])}
    colourful = [c.hex for c in (brand.colors or []) if c.role in ("primary", "secondary", "accent")]
    accent = _rgb(roles.get("accent") or roles.get("primary") or (colourful[0] if colourful else "#d9a441"))
    bg = _rgb(roles.get("bg") or roles.get("primary") or "#0f2a38")
    # if the chosen bg is very light, keep it; otherwise darken a touch for depth
    if _lum(bg) > 180:
        fg = (20, 24, 28)
        mute = (90, 100, 110)
        deep = _mix(bg, (255, 255, 255), 0.0)
        bg2 = _mix(bg, (0, 0, 0), 0.06)
    else:
        fg = _rgb(roles.get("fg") or "#f5f1ea")
        if _lum(fg) < 140:
            fg = (245, 241, 234)
        mute = _mix(fg, bg, 0.45)
        bg2 = _mix(bg, (0, 0, 0), 0.35)
    return accent, bg, bg2, fg, mute


def _wrap(draw, text, font, maxw):
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


from collections import OrderedDict  # noqa: E402

_logo_cache: "OrderedDict" = OrderedDict()   # bounded LRU of decoded logos
_LOGO_CACHE_MAX = 128


def _load_logo(url: Optional[str], max_px: int, account_id: Optional[str] = None):
    """The brand logo as an RGBA image fitted into ``max_px``: a kit upload
    (``/gallery/<id>``, read from the gallery when the account may see it) or a website
    logo (fetched through netguard). None when there is nothing usable."""
    if not url:
        return None
    from .. import gallery

    ref = gallery.ref_id(url)
    if ref:
        if account_id is None:
            from ..request_ctx import get_account

            account_id = get_account()
        if not gallery.can_access(ref, account_id):
            return None
    key = (url, max_px)
    if key in _logo_cache:
        _logo_cache.move_to_end(key)
        return _logo_cache[key]
    out = None
    try:
        from ..netguard import open_image_bytes, safe_get
        ctype = ""
        if ref:
            raw = gallery.load_image(ref)
            if not raw:
                raise ValueError("missing asset")
        else:
            r = safe_get(url, headers={"User-Agent": _UA}, timeout=8, max_bytes=5_000_000)
            r.raise_for_status()
            raw = r.content
            ctype = r.headers.get("content-type", "") or ""
        from ..render import logo as _logo
        if _logo.is_svg(raw, ctype):             # a vector logo (many sites only have the SVG badge)
            raw = _logo.rasterize_svg(raw, max(256, int(max_px) * 2)) or b""
            if not raw:
                raise ValueError("svg could not be rasterised")
        img = open_image_bytes(raw, mode="RGBA")
        w, h = img.size
        scale = min(max_px / max(w, 1), (max_px * 0.5) / max(h, 1))
        if scale < 1:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
        out = img
    except Exception:
        out = None
    _logo_cache[key] = out
    while len(_logo_cache) > _LOGO_CACHE_MAX:
        _logo_cache.popitem(last=False)
    return out


def _domain(url: Optional[str]) -> str:
    if not url:
        return ""
    try:
        from urllib.parse import urlparse

        n = urlparse(url if "//" in url else "//" + url).netloc or url
        return n.replace("www.", "")
    except Exception:
        return url


def _overlay(copy: AdCopy):
    """The director's chosen on-image words (kicker/headline/subhead), native and
    glanceable — preferred over the raw copy fields when present."""
    ov = (getattr(copy, "extra", None) or {}).get("overlay_lines")
    if isinstance(ov, dict):
        return (str(ov.get("kicker") or "").strip(),
                str(ov.get("headline") or "").strip(),
                str(ov.get("subhead") or "").strip())
    return "", "", ""


def compose_ad(brand: BrandProfile, copy: AdCopy, size=(1080, 1080), link: Optional[str] = None) -> Image.Image:
    W, H = size
    accent, bg, bg2, fg, mute = _palette(brand)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=_mix(bg, bg2, y / H))
    # accent glow (bottom-right)
    glow = Image.new("RGB", (W, H), bg2)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - int(W * 0.5), H - int(H * 0.5), W + int(W * 0.15), H + int(H * 0.15)], fill=accent)
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(int(W * 0.17))), 0.20)
    d = ImageDraw.Draw(img)

    M = int(W * 0.083)
    scale = W / 1080.0
    f_logo = _font("Poppins-Bold.ttf", int(32 * scale))
    f_kick = _font("Inter-SemiBold.otf", int(25 * scale))
    f_head = _font("Poppins-Bold.ttf", int(80 * scale))
    f_body = _font("Inter-Regular.otf", int(33 * scale))
    f_cta = _font("Inter-SemiBold.otf", int(29 * scale))

    # --- logo / wordmark -------------------------------------------------- #
    logo = _load_logo(brand.logo_url, int(130 * scale))
    if logo is not None:
        img.paste(logo, (M, M), logo)
    else:
        name = (brand.name or "BRAND").upper()
        d.ellipse([M, M, M + int(50 * scale), M + int(50 * scale)], outline=accent, width=max(2, int(4 * scale)))
        d.text((M + int(15 * scale), M + int(10 * scale)), name[:1], font=f_logo, fill=accent)
        d.text((M + int(66 * scale), M + int(8 * scale)), name[:26], font=f_logo, fill=fg)

    ov_kick, ov_head, ov_sub = _overlay(copy)

    # --- kicker ----------------------------------------------------------- #
    kick = ov_kick.upper() if ov_kick else (
        " · ".join([p.upper() for p in (brand.products or brand.keywords or [])[:3]]) or (brand.tagline or "").upper())
    if kick:
        d.text((M, int(H * 0.33)), kick[:60], font=f_kick, fill=accent)

    # --- headline --------------------------------------------------------- #
    y = int(H * 0.37)
    for ln in _wrap(d, ov_head or copy.headline, f_head, W - 2 * M)[:3]:
        d.text((M, y), ln, font=f_head, fill=fg)
        y += int(92 * scale)

    # --- subhead ---------------------------------------------------------- #
    y += int(16 * scale)
    sub = ov_sub or copy.primary_text or copy.description or ""
    for ln in _wrap(d, sub, f_body, W - 2 * M)[:4]:
        d.text((M, y), ln, font=f_body, fill=mute)
        y += int(45 * scale)

    # --- CTA button ------------------------------------------------------- #
    cta = (copy.cta or brand.default_cta or "Learn more")
    bw = int(d.textlength(cta, font=f_cta)) + int(90 * scale)
    bh = int(78 * scale)
    bx, by = M, H - M - bh
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=int(14 * scale), fill=accent)
    cta_fg = (20, 24, 28) if _lum(accent) > 150 else (255, 255, 255)
    d.text((bx + int(34 * scale), by + int(22 * scale)), cta + "  →", font=f_cta, fill=cta_fg)
    dom = _domain(link or brand.default_landing_url or brand.url)
    if dom:
        d.text((bx + bw + int(22 * scale), by + int(26 * scale)), dom, font=f_cta, fill=mute)

    return img


# --------------------------------------------------------------------------- #
# Compose the branded layer OVER an AI photo — "AI scene + designed type". This
# is what turns a bare generated photo into a finished, on-brand ad: the headline,
# logo, CTA and the link are laid onto the image with a legibility scrim, at the
# platform's exact size. This is the creative you actually publish.
# --------------------------------------------------------------------------- #
def _cover(img: Image.Image, W: int, H: int) -> Image.Image:
    """Resize + center-crop a photo to fill WxH (like CSS background-size: cover)."""
    iw, ih = img.size
    scale = max(W / max(iw, 1), H / max(ih, 1))
    nw, nh = max(W, int(iw * scale + 0.5)), max(H, int(ih * scale + 0.5))
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - W) // 2, (nh - H) // 2
    return img.crop((left, top, left + W, top + H))


def _scrim(base: Image.Image, brand_bg) -> Image.Image:
    """A brand-tinted gradient darkening the bottom (for the copy) and a soft top
    wash (for the logo), so text is always legible over any photo."""
    W, H = base.size
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    r, g, b = _mix(brand_bg, (0, 0, 0), 0.45)
    start = int(H * 0.40)
    for y in range(start, H):
        t = (y - start) / max(1, H - start)
        ld.line([(0, y), (W, y)], fill=(r, g, b, int(240 * (t ** 1.25))))
    top_h = int(H * 0.16)
    for y in range(top_h):
        t = 1 - y / max(1, top_h)
        ld.line([(0, y), (W, y)], fill=(0, 0, 0, int(95 * t)))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def compose_over_photo(brand: BrandProfile, copy: AdCopy, photo: Image.Image,
                       size=(1080, 1350), link: Optional[str] = None) -> Image.Image:
    W, H = size
    accent, bg, _bg2, _fg, _mute = _palette(brand)
    img = _scrim(_cover(photo.convert("RGB"), W, H), bg)
    d = ImageDraw.Draw(img)
    scale = W / 1080.0
    M = int(W * 0.066)
    white, sub_c = (255, 255, 255), (223, 227, 232)

    f_kick = _font("Inter-SemiBold.otf", int(24 * scale))
    f_head = _font("Poppins-Bold.ttf", int(70 * scale))
    f_sub = _font("Inter-Regular.otf", int(31 * scale))
    f_cta = _font("Inter-SemiBold.otf", int(28 * scale))

    ov_kick, ov_head, ov_sub = _overlay(copy)
    head_lines = _wrap(d, ov_head or copy.headline or brand.name, f_head, W - 2 * M)[:3]
    sub_lines = _wrap(d, ov_sub or copy.primary_text or copy.description or "", f_sub, W - 2 * M)[:3]
    lh_head, lh_sub, bh = int(82 * scale), int(44 * scale), int(74 * scale)
    block = len(head_lines) * lh_head + int(12 * scale) + len(sub_lines) * lh_sub + int(28 * scale) + bh
    y = H - M - block

    # kicker (the director's, else brand sections / tagline), above the headline
    kick = ov_kick.upper() if ov_kick else (
        " · ".join(p.upper() for p in (brand.products or brand.keywords or [])[:3]) or (brand.tagline or "").upper())
    if kick:
        d.text((M, y - int(42 * scale)), kick[:64], font=f_kick, fill=_mix(accent, white, 0.25))

    for ln in head_lines:
        d.text((M, y), ln, font=f_head, fill=white)
        y += lh_head
    y += int(12 * scale)
    for ln in sub_lines:
        d.text((M, y), ln, font=f_sub, fill=sub_c)
        y += lh_sub
    y += int(28 * scale)

    # CTA pill + destination link
    cta = copy.cta or brand.default_cta or "Learn more"
    bw = int(d.textlength(cta, font=f_cta)) + int(84 * scale)
    d.rounded_rectangle([M, y, M + bw, y + bh], radius=int(14 * scale), fill=accent)
    cta_fg = (20, 24, 28) if _lum(accent) > 150 else (255, 255, 255)
    d.text((M + int(32 * scale), y + int(21 * scale)), cta + "  →", font=f_cta, fill=cta_fg)
    dom = _domain(link or brand.default_landing_url or brand.url)
    if dom:
        d.text((M + bw + int(22 * scale), y + int(24 * scale)), dom, font=f_cta, fill=white)

    # logo / wordmark, top-left over the soft top scrim
    logo = _load_logo(brand.logo_url, int(120 * scale))
    if logo is not None:
        img.paste(logo, (M, M), logo)
    else:
        d.text((M, M), (brand.name or "BRAND")[:28], font=_font("Poppins-Bold.ttf", int(30 * scale)), fill=white)
    return img


def to_data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def compose_data_uri(brand: BrandProfile, copy: AdCopy, size=(1080, 1080), link: Optional[str] = None) -> str:
    return to_data_uri(compose_ad(brand, copy, size, link))


def render_creative(brand: BrandProfile, copy: AdCopy, photo_bytes: Optional[bytes] = None,
                    size=(1080, 1350), link: Optional[str] = None) -> str:
    """The finished creative as a data URI: the AI photo with the branded layer
    composed on top when a photo is given, else the branded graphic. Either way the
    headline, logo, CTA and link are baked into the image at the platform size."""
    if photo_bytes:
        try:
            photo = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
            return to_data_uri(compose_over_photo(brand, copy, photo, size, link))
        except Exception:
            pass
    return to_data_uri(compose_ad(brand, copy, size, link))
