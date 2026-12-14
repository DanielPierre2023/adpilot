"""Server-side renderer for :class:`adpilot.creative_doc.CreativeDoc` (Pillow only).

``render(doc, account_id) -> RenderResult`` draws every layer type:

* background — colour, then the account's own gallery asset (cover-fit, optional crop);
* ``shape`` — rect / rounded rect / ellipse, solid or gradient (vertical, horizontal,
  radial) with easing, optional Gaussian blur (glows, scrims);
* ``text`` — multi-script with per-character font fallback, RTL/complex shaping via
  libraqm, auto-fit (shrink to fit, ellipsise only as a reported last resort);
* ``cta`` — pill button with auto-fitted single-line label;
* ``image`` / ``logo`` — gallery assets only; logos get contrast-aware treatment
  (recolour a one-colour logo, or a light/dark plate) when they would be illegible.

It never fetches a URL (no SSRF): only gallery assets the account may access are
drawn. ``RenderResult.warnings`` lists anything the user should know (text that had to
be shortened, characters no font can draw, missing assets), ``boxes`` the ink box of
every drawn layer in canvas pixels (used by the layout tests and the editor).
"""
from __future__ import annotations

import io
import logging
import time
from dataclasses import dataclass, field
from typing import Optional

from . import fonts
from . import text as T

_log = logging.getLogger("adpilot.render")


@dataclass
class RenderResult:
    png: bytes
    width: int
    height: int
    warnings: list[dict] = field(default_factory=list)
    boxes: dict[str, tuple[int, int, int, int]] = field(default_factory=dict)
    ms: int = 0

    def summary(self) -> dict:
        return {"width": self.width, "height": self.height, "warnings": self.warnings, "ms": self.ms}


# --------------------------------------------------------------------------- #
# colour helpers
# --------------------------------------------------------------------------- #
def rgba(hex_: Optional[str], opacity: float = 1.0) -> tuple[int, int, int, int]:
    h = (hex_ or "#000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = int(h[6:8], 16) if len(h) == 8 else 255
    return (r, g, b, int(round(a * max(0.0, min(1.0, opacity)))))


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_luminance(rgb) -> float:
    r, g, b = rgb[:3]
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(l1: float, l2: float) -> float:
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def image_stats(im) -> tuple[float, float, float]:
    """(relative luminance, mean saturation 0..1, opaque fraction) of an RGBA image,
    alpha-weighted, computed on a small thumbnail."""
    import numpy as np

    small = im.convert("RGBA")
    small.thumbnail((96, 96))
    a = np.asarray(small, dtype=np.float32)
    alpha = a[..., 3] / 255.0
    wsum = float(alpha.sum())
    if wsum < 1e-6:
        return 0.5, 0.0, 0.0
    rgb = a[..., :3] / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    return (float((lum * alpha).sum() / wsum), float((sat * alpha).sum() / wsum),
            float(wsum / alpha.size))


def readable_on(bg_rgb) -> tuple[int, int, int, int]:
    """Near-white or near-black text, whichever contrasts more with ``bg_rgb``."""
    lb = rel_luminance(bg_rgb)
    return (17, 17, 17, 255) if contrast_ratio(lb, 0.0056) > contrast_ratio(lb, 1.0) else (255, 255, 255, 255)


# --------------------------------------------------------------------------- #
# assets (gallery only — never a URL)
# --------------------------------------------------------------------------- #
def load_asset(asset_id: Optional[str], account_id: str):
    from PIL import Image

    from .. import gallery

    if not asset_id or not gallery.can_access(asset_id, account_id):
        return None
    data = gallery.load_image(asset_id)
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        if im.width * im.height > 40_000_000:
            return None
        return im.convert("RGBA")
    except Exception:
        return None


def fit_image(im, w: int, h: int, mode: str):
    from PIL import Image, ImageOps

    if mode == "contain":
        return ImageOps.contain(im, (max(1, w), max(1, h)), Image.LANCZOS)
    return ImageOps.fit(im, (max(1, w), max(1, h)), Image.LANCZOS)


# --------------------------------------------------------------------------- #
# layer painters (each returns a tile + optional offset/ink box)
# --------------------------------------------------------------------------- #
def _gradient_mask(kind: str, w: int, h: int, ease: float):
    from PIL import Image

    if kind == "radial":
        g = Image.radial_gradient("L").resize((w, h), Image.BILINEAR)
    else:
        g = Image.linear_gradient("L")
        if kind == "horizontal":
            g = g.rotate(90, expand=True).transpose(Image.FLIP_LEFT_RIGHT)
        g = g.resize((w, h), Image.BILINEAR)
    if abs(ease - 1.0) > 1e-3:
        lut = [int(round(255 * ((i / 255.0) ** ease))) for i in range(256)]
        g = g.point(lut)
    return g


def _paint_shape(layer, w: int, h: int):
    from PIL import Image, ImageDraw, ImageFilter

    pad = int(round(layer.blur * min(w, h) * 2)) if layer.blur else 0
    tw, th = w + 2 * pad, h + 2 * pad
    start = rgba(layer.fill, layer.opacity)
    if layer.gradient != "none" and layer.fill_end:
        end = rgba(layer.fill_end, layer.opacity)
        fill_img = Image.composite(Image.new("RGBA", (w, h), end), Image.new("RGBA", (w, h), start),
                                   _gradient_mask(layer.gradient, w, h, layer.ease))
    else:
        fill_img = Image.new("RGBA", (w, h), start)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    if layer.shape == "ellipse":
        md.ellipse((0, 0, w - 1, h - 1), fill=255)
    else:
        md.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(layer.radius * min(w, h) / 2), fill=255)
    shape = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shape.paste(fill_img, (0, 0), mask)
    if pad:
        tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        tile.paste(shape, (pad, pad))
        tile = tile.filter(ImageFilter.GaussianBlur(layer.blur * min(w, h)))
        return tile, pad
    return shape, 0


def _text_box(layer, w: int, h: int, warns: list, language: str, *, single_line=False):
    """Prepare + fit a text/cta layer's label. Returns (Fitted, family, bold)."""
    bold = layer.font_weight >= 600
    family = layer.font_family
    label = T.apply_case(layer.text or "", layer.letter_case, language)
    prep = T.prepare(label, family, bold)
    if prep.removed:
        warns.append({"layer": layer.id, "code": "emoji_removed",
                      "detail": "removed characters no font can draw: " + "".join(prep.removed[:10])})
    if prep.missing:
        warns.append({"layer": layer.id, "code": "missing_glyphs",
                      "detail": "no font for: " + "".join(sorted(set(prep.missing))[:20])})
    if not fonts.raqm_available() and any(fonts.script_of(c) in ("arabic", "hebrew", "devanagari", "thai")
                                          for c in prep.text):
        warns.append({"layer": layer.id, "code": "complex_script_fallback",
                      "detail": "libraqm/fribidi not available: right-to-left and complex scripts "
                                "are drawn without shaping"})
    max_lines = 1 if single_line else layer.max_lines
    fitted = T.fit(prep.text, family=family, bold=bold, box_w=w, box_h=h, size=layer.font_size,
                   min_size=min(layer.min_font_size, layer.font_size), line_height=layer.line_height,
                   max_lines=max_lines, language=language, auto_fit=layer.auto_fit)
    if fitted.truncated:
        warns.append({"layer": layer.id, "code": "text_truncated",
                      "detail": "the text does not fit its box even at the minimum size; it was shortened"})
    elif fitted.overflow:
        warns.append({"layer": layer.id, "code": "text_overflow",
                      "detail": "the text is larger than its box (auto-fit is off)"})
    return fitted


def highlight_companion(layer_id: str) -> Optional[str]:
    """A text layer ``X_hl`` with role ``highlight`` is the *highlight companion* of
    layer ``X``: its text is the exact phrase of X drawn in the companion's colour
    (the layout engine emits it for the accent phrase of a headline). Returns X."""
    return layer_id[:-3] if layer_id.endswith("_hl") and len(layer_id) > 3 else None


def _paint_text(layer, w: int, h: int, warns: list, language: str, highlight=None):
    from PIL import Image, ImageDraw

    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fitted = _text_box(layer, w, h, warns, language)
    hl = None
    if highlight is not None and (highlight.text or "").strip():
        phrase = T.prepare(T.apply_case(highlight.text, layer.letter_case, language), layer.font_family,
                           layer.font_weight >= 600).text
        hl = (phrase, rgba(highlight.color, layer.opacity))
    ink = T.draw_block(ImageDraw.Draw(tile), fitted, x=0, y=0, w=w, h=h,
                       fill=rgba(layer.color, layer.opacity), align=layer.align,
                       valign=layer.valign, direction=layer.direction, highlight=hl)
    return tile, ink, fitted


def _paint_cta(layer, w: int, h: int, warns: list, language: str):
    from PIL import Image, ImageDraw

    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(layer.radius * min(w, h)),
                        fill=rgba(layer.background, layer.opacity))
    pad_x, pad_y = max(4, int(h * 0.42)), max(2, int(h * 0.16))
    fitted = _text_box(layer, w - 2 * pad_x, h - 2 * pad_y, warns, language, single_line=True)
    T.draw_block(d, fitted, x=pad_x, y=pad_y, w=w - 2 * pad_x, h=h - 2 * pad_y,
                 fill=rgba(layer.color, layer.opacity), align="center", valign="middle",
                 direction=layer.direction)
    return tile, (0, 0, w, h), fitted


def _paint_logo(layer, im, w: int, h: int, region, warns: list):
    """Fit the logo into its box (aligned) and make sure it reads on what is below."""
    from PIL import Image, ImageDraw

    plate_mode = layer.plate
    logo = fit_image(im, w, h, "contain")
    lw, lh = logo.size
    ox = 0 if layer.align == "left" else (w - lw if layer.align == "right" else (w - lw) // 2)
    oy = (h - lh) // 2
    treatment = "none"
    plate = None
    if plate_mode != "none":
        l_logo, sat, _cov = image_stats(logo)
        bg = region.crop((ox, oy, ox + lw, oy + lh)) if region is not None else None
        l_bg = image_stats(bg)[0] if bg is not None else 0.5
        if plate_mode in ("light", "dark"):
            plate = plate_mode
        elif contrast_ratio(l_logo, l_bg) < 2.2:
            if sat < 0.18:                               # one-colour logo: recolour it
                col = (255, 255, 255) if l_bg < 0.35 else (17, 17, 17)
                solid = Image.new("RGBA", logo.size, col + (255,))
                solid.putalpha(logo.getchannel("A"))
                logo, treatment = solid, "recoloured"
            else:
                plate = "light" if l_logo < 0.4 else "dark"
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if plate:
        pad = max(4, int(min(lw, lh) * 0.18))
        px0, py0 = max(0, ox - pad), max(0, oy - pad)
        px1, py1 = min(w, ox + lw + pad), min(h, oy + lh + pad)
        if px0 == 0 and ox - pad < 0:                    # no room for the plate: shrink the logo
            logo = fit_image(im, max(1, w - 2 * pad), max(1, h - 2 * pad), "contain")
            lw, lh = logo.size
            ox = pad if layer.align == "left" else (w - lw - pad if layer.align == "right" else (w - lw) // 2)
            oy = (h - lh) // 2
            px0, py0, px1, py1 = ox - pad, max(0, oy - pad), ox + lw + pad, min(h, oy + lh + pad)
        fill = (255, 255, 255, 235) if plate == "light" else (17, 17, 17, 215)
        ImageDraw.Draw(tile).rounded_rectangle((px0, py0, px1 - 1, py1 - 1), radius=int(pad * 0.9), fill=fill)
        treatment = "plate_" + plate
    if layer.opacity < 1:
        logo.putalpha(logo.getchannel("A").point(lambda a: int(a * layer.opacity)))
    tile.alpha_composite(logo, (max(0, ox), max(0, oy)))
    if treatment != "none" and plate_mode == "auto":
        warns.append({"layer": layer.id, "code": "logo_" + treatment, "level": "info",
                      "detail": "the logo had low contrast with the background"})
    return tile, (ox, oy, ox + lw, oy + lh)


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #
WATERMARK = "Made with AdPilot"


def _draw_watermark(canvas, doc) -> None:
    from PIL import Image, ImageDraw

    W, H = canvas.size
    u = (W * H) ** 0.5 / 1080.0
    sz = doc.safe_zone
    size = max(11, int(round(19 * u)))
    sh = T.Shaper("Inter", True, size)
    tw = sh.measure(WATERMARK)
    pad_x, pad_y = int(size * 0.7), int(size * 0.38)
    bw, bh = int(tw + 2 * pad_x), int(size * 1.2 + 2 * pad_y)
    x = int(W - max(W * sz.right, 0) - bw - 0.025 * W)
    y = int(max(H * sz.top, 0) + 0.025 * H)
    tile = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=bh // 2, fill=(15, 23, 42, 150))
    sh.draw_line(d, pad_x, pad_y, WATERMARK, (255, 255, 255, 225), 1.2, False)
    canvas.alpha_composite(tile, (max(0, x), max(0, y)))


def render_image(doc, account_id: Optional[str] = None, *, watermark: bool = False):
    """Render to a Pillow RGB image. Returns (image, warnings, boxes)."""
    from PIL import Image

    from ..creative_doc import CreativeDoc, CtaLayer, ImageLayer, LogoLayer, ShapeLayer, TextLayer
    from ..store.records import norm_account

    if not isinstance(doc, CreativeDoc):
        raise ValueError("render_png renders image documents")
    aid = norm_account(account_id or doc.accountId)
    W, H = doc.width, doc.height
    lang = doc.language or ""
    warns: list[dict] = []
    boxes: dict[str, tuple[int, int, int, int]] = {}
    canvas = Image.new("RGBA", (W, H), rgba(doc.background.color or "#f4f7f9"))
    # highlight companions (see highlight_companion): drawn as part of their text layer
    ids = {la.id for la in doc.layers}
    companions = {highlight_companion(la.id): la for la in doc.layers
                  if isinstance(la, TextLayer) and la.role == "highlight" and highlight_companion(la.id) in ids}
    covered = any(isinstance(la, ShapeLayer) and la.shape == "rect" and la.x == 0 and la.y == 0 and la.w == 1
                  and la.h == 1 and la.opacity >= 1 and not la.blur and rgba(la.fill)[3] == 255
                  and (la.gradient == "none" or (la.fill_end and rgba(la.fill_end)[3] == 255))
                  for la in doc.layers)
    if doc.background.asset_id and not covered:         # a full opaque plate hides the photo: skip it
        bg = load_asset(doc.background.asset_id, aid)
        if bg is None:
            warns.append({"layer": "background", "code": "asset_missing",
                          "detail": "the background image is not available to this account"})
        else:
            c = doc.background.crop
            if c:
                bx, by = int(c.x * bg.width), int(c.y * bg.height)
                bg = bg.crop((bx, by, max(bx + 1, bx + int(c.w * bg.width)),
                              max(by + 1, by + int(c.h * bg.height))))
            canvas.alpha_composite(fit_image(bg, W, H, "cover"))

    for layer in sorted(doc.layers, key=lambda la: la.z):
        x, y = int(round(layer.x * W)), int(round(layer.y * H))
        w, h = max(1, int(round(layer.w * W))), max(1, int(round(layer.h * H)))
        pad = 0
        ink = None
        if isinstance(layer, ShapeLayer):
            tile, pad = _paint_shape(layer, w, h)
            ink = (0, 0, w, h)
        elif isinstance(layer, LogoLayer):
            im = load_asset(layer.asset_id, aid)
            if im is None:
                if layer.asset_id:
                    warns.append({"layer": layer.id, "code": "asset_missing",
                                  "detail": "the logo is not available to this account"})
                continue
            region = canvas.crop((x, y, x + w, y + h)) if not layer.rotation else None
            tile, ink = _paint_logo(layer, im, w, h, region, warns)
        elif isinstance(layer, ImageLayer):
            im = load_asset(layer.asset_id, aid)
            if im is None:
                if layer.asset_id:
                    warns.append({"layer": layer.id, "code": "asset_missing",
                                  "detail": "the image is not available to this account"})
                continue
            im = fit_image(im, w, h, layer.fit)
            if layer.opacity < 1:
                im.putalpha(im.getchannel("A").point(lambda a: int(a * layer.opacity)))
            tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ox, oy = (w - im.width) // 2, (h - im.height) // 2
            tile.alpha_composite(im, (ox, oy))
            ink = (ox, oy, ox + im.width, oy + im.height)
        elif isinstance(layer, CtaLayer):
            tile, ink, _ = _paint_cta(layer, w, h, warns, lang)
        elif isinstance(layer, TextLayer):
            if not (layer.text or "").strip():
                continue
            if layer.role == "highlight" and companions.get(highlight_companion(layer.id)) is layer:
                continue                                 # painted inside its text layer
            tile, ink, _ = _paint_text(layer, w, h, warns, lang, highlight=companions.get(layer.id))
        else:                                            # pragma: no cover - union is closed
            continue
        x, y = x - pad, y - pad
        if layer.rotation:
            ow, oh = tile.size
            tile = tile.rotate(-layer.rotation, expand=True, resample=Image.BICUBIC)
            x -= (tile.width - ow) // 2
            y -= (tile.height - oh) // 2
            ink = (0, 0, tile.width, tile.height)
        if ink is not None:
            boxes[layer.id] = (int(x + pad + ink[0]) if not layer.rotation else x,
                               int(y + pad + ink[1]) if not layer.rotation else y,
                               int(x + pad + ink[2]) if not layer.rotation else x + tile.width,
                               int(y + pad + ink[3]) if not layer.rotation else y + tile.height)
        left, top = max(0, -x), max(0, -y)
        right, bottom = min(tile.width, W - x), min(tile.height, H - y)
        if right > left and bottom > top:
            canvas.alpha_composite(tile.crop((left, top, right, bottom)), (x + left, y + top))
    if watermark:
        _draw_watermark(canvas, doc)
    return canvas.convert("RGB"), warns, boxes


def render(doc, account_id: Optional[str] = None, *, watermark: bool = False) -> RenderResult:
    t0 = time.perf_counter()
    img, warns, boxes = render_image(doc, account_id, watermark=watermark)
    out = io.BytesIO()
    img.save(out, "PNG", compress_level=3)   # ~3x faster than 6, ~2% larger
    ms = int((time.perf_counter() - t0) * 1000)
    return RenderResult(out.getvalue(), img.width, img.height, warns, boxes, ms)


def capabilities() -> dict:
    """What this renderer can do on this machine (for /diag and the editor)."""
    try:
        import resvg_py  # noqa: F401

        svg = True
    except Exception:
        svg = False
    try:
        from PIL import features

        fribidi = bool(features.check("fribidi"))
    except Exception:
        fribidi = False
    try:
        import playwright  # noqa: F401

        chromium = True
    except Exception:
        chromium = False
    return {"engine": "pillow", "complex_text_layout": fonts.raqm_available(), "fribidi": fribidi,
            "svg_logos": svg, "html_templates": chromium, "families": fonts.available_families()}
