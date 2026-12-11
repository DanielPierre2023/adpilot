"""Deterministic layout metrics on a CreativeDoc.

* WCAG 2.x contrast (relative luminance) of every text and CTA layer against the
  pixels actually behind it: the document is rendered WITHOUT its text, the box under
  each text layer is sampled, and the contrast that 90% of the box reaches is used
  (a photo behind text is judged by its worst realistic part, not its average).
* Legibility: font size as seen on a phone (the canvas shown 390 CSS px wide).
  WCAG "large text" is >= 24 px, or >= 18.66 px bold; large text needs 3:1, other
  text 4.5:1. Below 11 px text is flagged as too small to read.
* Text density: share of the canvas covered by text (estimated from characters and
  font size, capped by the layer box). Feed ads read best under ~20%.
* Safe zones: the inset where the network's UI covers the creative (profile bar,
  caption, buttons). Text, logo and CTA inside it are violations.
"""
from __future__ import annotations

import io
from typing import Optional

import numpy as np

from .. import creative_doc as cd

DISPLAY_WIDTH = 390              # CSS px a feed / story creative is shown at on a phone
LARGE_PX, LARGE_BOLD_PX, MIN_PX = 24.0, 18.66, 11.0
AA_NORMAL, AA_LARGE = 4.5, 3.0
RENDER_MAX_W = 540

# top, right, bottom, left (fractions) — the networks' published guidance (2025-2026)
SAFE_ZONES: dict[str, tuple] = {
    "story": (0.14, 0.0, 0.20, 0.0),
    "reel": (0.12, 0.13, 0.30, 0.0),
    "tiktok": (0.08, 0.12, 0.25, 0.0),
}
_PLACEMENT_ALIASES = {
    "stories": "story", "meta_story": "story", "instagram_story": "story", "facebook_story": "story",
    "reels": "reel", "meta_reel": "reel", "instagram_reel": "reel", "facebook_reel": "reel",
    "tiktok_feed": "tiktok", "shorts": "reel", "youtube_shorts": "reel",
}


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = (h or "#000").lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, round(v)))) for v in rgb[:3])


def _lin(c):
    c = np.asarray(c, dtype=float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminance(rgb) -> np.ndarray:
    """WCAG relative luminance of an (..., 3) RGB array (0..255)."""
    a = _lin(rgb)
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def contrast_ratio(l1, l2):
    hi, lo = np.maximum(l1, l2), np.minimum(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def contrast_hex(a: str, b: str) -> float:
    return float(contrast_ratio(luminance(np.array(hex_rgb(a))), luminance(np.array(hex_rgb(b)))))


def display_px(font_size: float, doc_width: int) -> float:
    return float(font_size) * DISPLAY_WIDTH / max(1, int(doc_width))


def is_large(font_size: float, weight: int, doc_width: int) -> bool:
    px = display_px(font_size, doc_width)
    return px >= LARGE_PX or (weight >= 700 and px >= LARGE_BOLD_PX)


def safe_zone(doc: cd.CreativeDoc) -> tuple[float, float, float, float]:
    z = doc.safe_zone
    if any((z.top, z.right, z.bottom, z.left)):
        return (z.top, z.right, z.bottom, z.left)
    key = (doc.placement or "").strip().lower()
    key = _PLACEMENT_ALIASES.get(key, key)
    if key in SAFE_ZONES:
        return SAFE_ZONES[key]
    if doc.height / max(1, doc.width) >= 1.7:          # an unnamed 9:16 canvas: assume Stories
        return SAFE_ZONES["story"]
    return (0.0, 0.0, 0.0, 0.0)


def box(layer) -> tuple[float, float, float, float]:
    return (layer.x, layer.y, layer.w, layer.h)


def overlap(a, b) -> float:
    """Area of the intersection of two normalised boxes."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)


def unsafe_overlap(layer, zone) -> float:
    """Fraction of the layer's box that lies in the UI-covered margin."""
    t, r, b, left = zone
    x, y, w, h = box(layer)
    area = max(1e-9, w * h)
    safe = (left, t, max(0.0, 1 - left - r), max(0.0, 1 - t - b))
    return max(0.0, 1.0 - overlap((x, y, w, h), safe) / area)


def text_layers(doc: cd.CreativeDoc) -> list:
    return [la for la in doc.layers if isinstance(la, (cd.TextLayer, cd.CtaLayer)) and (la.text or "").strip()]


def text_area(doc: cd.CreativeDoc) -> float:
    """Estimated share of the canvas covered by glyphs (0..1)."""
    W, H = doc.width, doc.height
    total = 0.0
    for la in text_layers(doc):
        box_area = la.w * la.h
        if isinstance(la, cd.CtaLayer):
            total += box_area                         # a button reads as a text block
            continue
        glyphs = len(la.text) * (0.52 * la.font_size) * (1.2 * la.font_size) / (W * H)
        total += min(box_area, glyphs)
    return min(1.0, total)


def scaled(doc: cd.CreativeDoc, max_w: int = RENDER_MAX_W) -> cd.CreativeDoc:
    """A copy of ``doc`` at most ``max_w`` wide (fonts scaled; coordinates are normalised)."""
    s = min(1.0, max_w / doc.width)
    if s >= 1.0:
        return doc
    data = doc.model_dump(mode="json")
    data["width"], data["height"] = max(16, int(doc.width * s)), max(16, int(doc.height * s))
    for la in data["layers"]:
        if "font_size" in la:
            la["font_size"] = max(4.0, la["font_size"] * s)
    return cd.parse_doc(data)


def render(doc: cd.CreativeDoc, account_id: Optional[str], *, without_text: bool = False):
    """Render ``doc`` (scaled down) to a Pillow RGB image; ``without_text`` drops text
    layers and empties CTA labels so the pixels BEHIND the text can be sampled."""
    from PIL import Image

    d = scaled(doc)
    if without_text:
        data = d.model_dump(mode="json")
        data["layers"] = [dict(la, text="") if la.get("type") == "cta" else la
                          for la in data["layers"] if la.get("type") != "text"]
        d = cd.parse_doc(data)
    try:
        png = cd.render_png(d, account_id, watermark=False)
    except TypeError:                                   # renderer without the watermark option
        png = cd.render_png(d, account_id)
    return Image.open(io.BytesIO(png)).convert("RGB")


def region(img, b) -> np.ndarray:
    W, H = img.size
    x, y, w, h = b
    x0, y0 = int(max(0, x) * W), int(max(0, y) * H)
    x1, y1 = int(min(1, x + w) * W), int(min(1, y + h) * H)
    if x1 <= x0 or y1 <= y0:
        x1, y1 = min(W, x0 + 1), min(H, y0 + 1)
    return np.asarray(img.crop((x0, y0, x1, y1)), dtype=float).reshape(-1, 3)


def effective_contrast(text_hex: str, pixels: np.ndarray, pct: float = 10.0) -> float:
    """The contrast 90% of ``pixels`` reach against ``text_hex`` (the 10th percentile)."""
    if pixels.size == 0:
        return 21.0
    lt = luminance(np.array(hex_rgb(text_hex)))
    ratios = contrast_ratio(lt, luminance(pixels))
    return float(np.percentile(ratios, pct))


def layer_contrast(layer, base_img) -> dict:
    """Contrast of one text/CTA layer: ratio, the threshold it must reach, pass/fail."""
    if isinstance(layer, cd.CtaLayer):
        r, g, b = hex_rgb(layer.background)
        a = (int(layer.background.lstrip("#")[6:8], 16) / 255.0 if len(layer.background) == 9 else 1.0) * layer.opacity
        px = region(base_img, box(layer))
        mix = px * (1 - a) + np.array([r, g, b], dtype=float) * a
        ratio = effective_contrast(layer.color, mix)
    else:
        ratio = effective_contrast(layer.color, region(base_img, box(layer)))
    return {"ratio": round(ratio, 2)}


def best_text_color(pixels: np.ndarray) -> tuple[str, float]:
    best = max((("#ffffff", effective_contrast("#ffffff", pixels)), ("#111111", effective_contrast("#111111", pixels))),
               key=lambda t: t[1])
    return best[0], round(best[1], 2)
