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


_logo_cache: dict = {}


def _load_logo(url: Optional[str], max_px: int):
    if not url:
        return None
    key = (url, max_px)
    if key in _logo_cache:
        return _logo_cache[key]
    out = None
    try:
        r = requests.get(url, headers={"User-Agent": _UA}, timeout=8)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGBA")
        w, h = img.size
        scale = min(max_px / max(w, 1), (max_px * 0.5) / max(h, 1))
        if scale < 1:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
        out = img
    except Exception:
        out = None
    _logo_cache[key] = out
    return out


def compose_ad(brand: BrandProfile, copy: AdCopy, size=(1080, 1080)) -> Image.Image:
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

    # --- kicker ----------------------------------------------------------- #
    kick = " · ".join([p.upper() for p in (brand.products or brand.keywords or [])[:3]]) or (brand.tagline or "").upper()
    if kick:
        d.text((M, int(H * 0.33)), kick[:60], font=f_kick, fill=accent)

    # --- headline --------------------------------------------------------- #
    y = int(H * 0.37)
    for ln in _wrap(d, copy.headline, f_head, W - 2 * M)[:3]:
        d.text((M, y), ln, font=f_head, fill=fg)
        y += int(92 * scale)

    # --- subhead ---------------------------------------------------------- #
    y += int(16 * scale)
    sub = copy.primary_text or copy.description or ""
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

    return img


def to_data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def compose_data_uri(brand: BrandProfile, copy: AdCopy, size=(1080, 1080)) -> str:
    return to_data_uri(compose_ad(brand, copy, size))
