"""Real branded video spots, rendered with Pillow (no browser) and encoded to MP4 with
the bundled ffmpeg (imageio-ffmpeg) — so it runs in the lean container that has neither
Chromium nor system ffmpeg.

Each storyboard beat becomes a scene: a brand-coloured gradient, the caption set in the
brand font, the brand name, and a CTA button on the end card, with a slow Ken-Burns zoom
for motion. Driven by the director's spec when present; falls back to brand defaults so it
always produces a usable spot. Returns the output path, or None on failure (never raises).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_DIMS = {"9:16": (720, 1280), "1:1": (1080, 1080), "16:9": (1280, 720), "4:5": (864, 1080)}


def _font(size: int, bold: bool = True):
    from PIL import ImageFont

    for name in (("Poppins-Bold.ttf",) if bold else ("Inter-SemiBold.otf", "Inter-Regular.otf")):
        try:
            return ImageFont.truetype(str(_FONTS / name), size)
        except Exception:
            continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


def _hex(h: Optional[str]) -> tuple:
    h = (h or "#0f172a").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return (15, 23, 42)


def _darken(c: tuple, f: float = 0.45) -> tuple:
    return tuple(max(0, int(v * f)) for v in c)


def _gradient(w: int, h: int, c1: tuple, c2: tuple):
    import numpy as np
    from PIL import Image

    t = np.linspace(0.0, 1.0, h)[:, None]
    row = (np.array(c1) * (1 - t) + np.array(c2) * t).astype("uint8")  # (h, 3)
    arr = np.repeat(row[:, None, :], w, axis=1)                        # (h, w, 3)
    return Image.fromarray(arr, "RGB")


def _scenes(brand, spec: Optional[dict]) -> list:
    """Scenes from the director's spec: ``storyboard`` is ``{"beats": [...]}`` (or a bare
    list), each beat's ``on_screen_text`` in the spot's language; the last beat is the
    end card, whose CTA comes from ``brief.end_card.cta_label``."""
    spec = spec or {}
    out: list = []
    sb = spec.get("storyboard") or spec.get("beats") or []
    if isinstance(sb, dict):
        sb = sb.get("beats") or []
    beats = list(sb) if isinstance(sb, list) else []
    end_text = None
    if len(beats) > 1 and isinstance(spec.get("storyboard"), dict):
        last = beats.pop()                   # the director's contract: last beat = end card
        if isinstance(last, dict):
            end_text = last.get("on_screen_text")
    for b in beats:
        if isinstance(b, dict):
            cap = (b.get("on_screen_text") or b.get("caption") or b.get("text") or b.get("on_screen")
                   or b.get("line") or b.get("vo"))
            if cap:
                out.append({"text": str(cap)[:90], "cta": False})
        elif isinstance(b, str):
            out.append({"text": b[:90], "cta": False})
    if not out:
        vps = list(getattr(brand, "value_props", None) or [])[:2]
        out = [{"text": (brand.tagline or brand.name or "")[:90], "cta": False}]
        out += [{"text": str(v)[:90], "cta": False} for v in vps]
    ec = (spec.get("brief") or {}).get("end_card") or spec.get("end_card") or {}
    cta = ec.get("cta_label") or end_text or getattr(brand, "default_cta", None) or "Learn more"
    out = out[:4]
    out.append({"text": str(cta)[:40], "cta": True})
    return out


def _wrap(draw, text: str, font, maxw: int) -> list:
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if draw.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def render_brand_video(brand, spec: Optional[dict] = None, *, aspect: str = "9:16",
                       duration: int = 15, out_path: Optional[str] = None, fps: int = 24) -> Optional[str]:
    try:
        import imageio
        import numpy as np
        from PIL import Image, ImageDraw
    except Exception:
        return None
    try:
        W, H = _DIMS.get(aspect or "9:16", (720, 1280))
        prim = _hex(brand.primary_color() if callable(getattr(brand, "primary_color", None)) else getattr(brand, "primary_color", None))
        scenes = _scenes(brand, spec)
        per = max(1.6, min(4.0, duration / max(1, len(scenes))))
        fcount = max(6, int(per * fps))
        out_path = out_path or "/tmp/spot.mp4"

        title_f = _font(int(H * 0.058))
        body_f = _font(int(H * 0.046))
        small_f = _font(int(H * 0.028), bold=False)
        name_f = _font(int(H * 0.026), bold=False)

        writer = imageio.get_writer(out_path, fps=fps, codec="libx264", quality=7,
                                    macro_block_size=None, ffmpeg_log_level="error")
        try:
            for sc in scenes:
                is_cta = sc["cta"]
                bg = _gradient(W, H, prim, _darken(prim) if not is_cta else _hex("#0b1120"))
                for f in range(fcount):
                    frame = bg.copy()
                    d = ImageDraw.Draw(frame)
                    if name_f:
                        d.text((int(W * 0.06), int(H * 0.07)), (brand.name or "")[:30], font=name_f, fill=(255, 255, 255))
                    font = title_f if is_cta else body_f
                    lines = _wrap(d, sc["text"], font, int(W * 0.86)) if font else [sc["text"]]
                    lh = (font.size if font else 20) * 1.28
                    y = H / 2 - (lh * len(lines)) / 2
                    for ln in lines:
                        tw = d.textlength(ln, font=font) if font else 0
                        d.text((W / 2 - tw / 2, y), ln, font=font, fill=(255, 255, 255))
                        y += lh
                    if is_cta and small_f:
                        bw, bh = int(W * 0.56), int(H * 0.082)
                        bx, by = (W - bw) // 2, int(H * 0.72)
                        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(255, 255, 255))
                        ctw = d.textlength(sc["text"], font=small_f)
                        d.text((W / 2 - ctw / 2, by + bh / 2 - small_f.size / 2), sc["text"], font=small_f, fill=prim)
                    # slow zoom
                    z = 1.0 + 0.06 * (f / max(1, fcount - 1))
                    cw, ch = int(W / z), int(H / z)
                    x0, y0 = (W - cw) // 2, (H - ch) // 2
                    frame = frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
                    writer.append_data(np.asarray(frame))
        finally:
            writer.close()
        return out_path
    except Exception:
        return None
