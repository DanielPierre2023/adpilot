"""Assemble a finished spot from a VideoDoc with ffmpeg (the bundled imageio-ffmpeg binary).

Per output aspect (9:16, 1:1, 4:5, 16:9):

1. every scene becomes a normalised segment (W x H, 30 fps, yuv420p, exact length):
   an AI shot is trimmed (``trim_start`` + ``duration``), cover-cropped to the
   aspect and frame-held if short; a still (product image) or a brand-colour card
   gets a slow push-in. The scene's on-screen text and the logo/wordmark are drawn
   by Pillow onto a transparent layer (brand font, any script the fonts cover) and
   faded in on top.
2. a composited end card (brand colours, logo, headline, CTA pill, destination).
3. segments are concatenated; timed captions (styled, per-language) are burned in.
4. audio: a music bed (looped, faded, ducked under the voice) plus voice-over lines
   placed at their scenes' start; always an AAC track (silence if nothing else),
   because some placements reject video without audio.
5. H.264 High / AAC, ``+faststart`` for progressive playback, and a poster frame.

No text is ever passed to ffmpeg's filter parser (only file paths we create and
numbers), so user text cannot inject filter options.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FPS = 30
BASE_DIMS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}
SCALE = {"motion": 2 / 3, "draft": 2 / 3, "standard": 1.0, "premium": 1.0, "4k": 2.0}
MAX_CAPTIONS = 60
FFMPEG_TIMEOUT = 900


class AssembleError(RuntimeError):
    pass


def dims(aspect: str, quality: str) -> tuple[int, int]:
    w, h = BASE_DIMS.get(aspect, BASE_DIMS["9:16"])
    s = SCALE.get(quality, 1.0)
    return int(round(w * s / 2)) * 2, int(round(h * s / 2)) * 2


def ffmpeg_exe() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _run(args: list[str], timeout: int = FFMPEG_TIMEOUT) -> None:
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise AssembleError("ffmpeg timed out") from None
    if p.returncode != 0:
        tail = (p.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-3:]
        raise AssembleError("ffmpeg failed: " + " | ".join(tail)[:400])


def probe_duration(path: str) -> float:
    """Container duration in seconds (0.0 if unreadable)."""
    import re

    p = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, timeout=60)
    m = re.search(rb"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr or b"")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def probe_dims(path: str) -> tuple[int, int]:
    """The first video stream's width x height ((0, 0) if unreadable)."""
    import re

    p = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, timeout=60)
    m = re.search(rb"Video:.*?\b(\d{2,5})x(\d{2,5})\b", p.stderr or b"")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def has_audio(path: str) -> bool:
    p = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, timeout=60)
    return b"Audio:" in (p.stderr or b"")


# --------------------------------------------------------------------------- #
# Pillow layers
# --------------------------------------------------------------------------- #
def _rgba(h: Optional[str], default=(15, 23, 42, 255)) -> tuple:
    h = (h or "").lstrip("#")
    try:
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
        if len(h) == 8:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4, 6))
    except ValueError:
        pass
    return default


class Face:
    """One family / weight / size for the clip's text, drawn by the stills' font engine
    (``adpilot.render``): the brand's own font where it covers the text, the bundled Noto
    for every other script (Arabic, Hebrew, Devanagari, Thai, CJK), right-to-left
    paragraphs shaped, never an OS font, so a clip renders the same on every machine
    and looks like the brand's stills. ``width`` measures and ``draw`` paints one line
    whose box top is ``y`` and whose height is ``lh`` (default 1.22 em)."""

    def __init__(self, family: str, size: int, *, bold: bool = True, language: str = ""):
        from ..render import fonts as _f
        from ..render.text import Shaper

        fam = (family or "").strip() or "Inter"
        if not _f.family_file(fam, bold):
            try:                                     # a brand web font already cached
                _f._web_family(fam)
            except Exception:
                pass
            if not _f.family_file(fam, bold):
                fam = "Inter"
        self.family = fam
        self.sh = Shaper(fam, bold, max(8, int(size)), language or "")
        self.size = self.sh.size

    def width(self, text: str) -> float:
        return self.sh.measure(text or "")

    def draw(self, d, x: float, y: float, text: str, fill, *, lh: Optional[float] = None,
             stroke: int = 0, stroke_fill=None) -> None:
        from ..render import fonts as _f

        if not text:
            return
        lh = float(lh or self.size * 1.22)
        self.sh.draw_line(d, x, y, text, fill, lh / self.size, _f.text_direction(text) == "rtl",
                          stroke, stroke_fill)


def font(family: str, size: int, *, bold: bool = True, text: str = "", language: str = "") -> Face:
    """The face for ``family`` at ``size`` (``text`` is accepted for the old call shape;
    the face resolves fonts per character, so it needs no sample)."""
    return Face(family, size, bold=bold, language=language)


def _wrap(draw, text: str, fnt: Face, maxw: int, max_lines: int = 4) -> list[str]:
    words, lines, cur = (text or "").split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if not cur or fnt.width(t) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;: ") + "…"
    return lines


def _text_block(img, text: str, *, family: str, size: int, center_y: float, color, box,
                maxw_frac: float = 0.84, pad: float = 0.35) -> None:
    from PIL import ImageDraw

    W, H = img.size
    d = ImageDraw.Draw(img)
    fnt = font(family, size, text=text)
    lines = _wrap(d, text, fnt, int(W * maxw_frac))
    if not lines:
        return
    lh = int(size * 1.22)
    widths = [fnt.width(ln) for ln in lines]
    bw = int(max(widths) + size * pad * 2)
    bh = int(lh * len(lines) + size * pad * 1.6)
    x0 = (W - bw) // 2
    y0 = int(center_y - bh / 2)
    y0 = max(int(H * 0.04), min(y0, H - bh - int(H * 0.04)))
    if box and box[3] > 0:
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(size * 0.35), fill=box)
    y = y0 + size * pad * 0.8
    for ln, w in zip(lines, widths):
        fnt.draw(d, (W - w) / 2, y, ln, color, lh=lh)
        y += lh


def _logo_or_wordmark(img, *, logo, name: str, family: str, corner: str = "tl") -> None:
    """Small logo (or the brand name as a wordmark) in a corner."""
    from PIL import ImageDraw

    W, H = img.size
    m = int(min(W, H) * 0.045)
    if logo is not None:
        lg = logo.copy()
        target_h = int(min(W, H) * 0.07)
        ratio = target_h / max(1, lg.height)
        lg = lg.resize((max(1, int(lg.width * ratio)), target_h))
        if lg.width > W * 0.35:
            r2 = (W * 0.35) / lg.width
            lg = lg.resize((max(1, int(lg.width * r2)), max(1, int(lg.height * r2))))
        x = m if corner == "tl" else W - m - lg.width
        img.alpha_composite(lg.convert("RGBA"), (x, m))
        return
    if not name:
        return
    d = ImageDraw.Draw(img)
    size = int(min(W, H) * 0.034)
    fnt = font(family, size, text=name)
    fnt.draw(d, m + 2, m + 2, name[:32], (0, 0, 0, 110))
    fnt.draw(d, m, m, name[:32], (255, 255, 255, 235))


@dataclass
class BrandKit:
    name: str = ""
    primary: str = "#0f172a"
    accent: str = "#14b8a6"
    font_family: str = "Inter"
    logo_png: Optional[bytes] = None       # an account-owned asset (never fetched here)
    watermark: bool = False

    def logo_image(self):
        if not self.logo_png:
            return None
        import io

        from PIL import Image

        try:
            im = Image.open(io.BytesIO(self.logo_png))
            im.load()
            return im.convert("RGBA")
        except Exception:
            return None


# Where the scene title may sit, as fractions of the frame height, preferred first:
# the upper third (the classic title position), the top band under the logo, and
# the lower-middle band above the captions. ``title_center`` picks the first band
# that does not cover a face in the footage (see ``skin_fraction``).
TITLE_BANDS = {True: (0.30, 0.17, 0.62), False: (0.34, 0.16, 0.66)}     # portrait / landscape
TITLE_BAND_H = 0.18                                                     # a band's height, of H
SKIN_MAX = 0.035                                                        # a band "has a face" above this


def skin_fraction(img, box: tuple[float, float, float, float]) -> float:
    """Share of skin-toned pixels inside ``box`` (fractions of the frame: x0, y0, x1, y1)
    of a PIL image. YCbCr skin thresholds (Cb 77-127, Cr 133-173), the standard
    cheap face/skin test: it needs no model and runs on a thumbnail in a millisecond."""
    import numpy as np

    W, H = img.size
    x0, y0 = int(W * max(0.0, box[0])), int(H * max(0.0, box[1]))
    x1, y1 = int(W * min(1.0, box[2])), int(H * min(1.0, box[3]))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return 0.0
    arr = np.asarray(img.convert("YCbCr").crop((x0, y0, x1, y1)), dtype=np.int16)
    y, cb, cr = arr[..., 0], arr[..., 1], arr[..., 2]
    skin = (cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173) & (y > 40) & (y < 250)
    return float(skin.mean())


TITLE_NEED = {True: 0.14, False: 0.19}        # the title block's height (two lines), of H
TOP_LIMIT = 0.06                              # under the frame's top margin
BOTTOM_LIMIT = {True: 0.70, False: 0.88}      # above the platform's bottom zone (captions.SAFE)


def title_center(frame, W: int, H: int, face: Optional[tuple[float, float]] = None) -> float:
    """The title's centre (fraction of H) for a scene whose footage looks like
    ``frame`` (a PIL image, any size). With a face in the frame (``face_band``) the
    title goes ABOVE it when there is room, else BELOW it, else into the band with the
    least skin; without a face, the preferred band (the upper third)."""
    portrait = H > W
    bands = TITLE_BANDS[portrait]
    if frame is None:
        return bands[0]
    fb = face if face is not None else face_band(frame)
    if fb is None:
        return bands[0]
    need = TITLE_NEED[portrait]
    y0, y1 = fb
    if y0 - TOP_LIMIT >= need:
        return round(max(TOP_LIMIT + need / 2, y0 - need / 2 - 0.01), 3)
    if BOTTOM_LIMIT[portrait] - y1 >= need:
        return round(y1 + need / 2 + 0.01, 3)
    try:
        thumb = frame.convert("RGB")
        thumb.thumbnail((160, 160))
        scores = [skin_fraction(thumb, (0.07, c - TITLE_BAND_H / 2, 0.93, c + TITLE_BAND_H / 2)) for c in bands]
    except Exception:
        return bands[0]
    # the least skin; when the bands tie (a face that fills the frame), the one farthest
    # from the face's centre, so the title sits over the neck or hair rather than the eyes
    mid = (y0 + y1) / 2
    return min(bands, key=lambda c: (round(scores[bands.index(c)], 2), -abs(c - mid)))


def face_band(frame, *, min_row: float = 0.12, pad: float = 0.0) -> Optional[tuple[float, float]]:
    """(y0, y1) of the face in ``frame`` as fractions of H: the tallest run of rows in
    which at least ``min_row`` of the middle 86 % of pixels are skin-toned, padded a
    little; None when the frame shows no face-sized skin area. Captions are kept
    out of it (``captions.plan`` takes it as an extra box to avoid)."""
    import numpy as np

    if frame is None:
        return None
    try:
        thumb = frame.convert("RGB")
        thumb.thumbnail((160, 160))
        W, H = thumb.size
        arr = np.asarray(thumb.convert("YCbCr").crop((int(W * 0.07), 0, int(W * 0.93), H)), dtype=np.int16)
        y, cb, cr = arr[..., 0], arr[..., 1], arr[..., 2]
        rows = ((cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173) & (y > 40) & (y < 250)).mean(axis=1)
    except Exception:
        return None
    best, cur = None, None
    for i, v in enumerate(list(rows) + [0.0]):
        if v >= min_row:
            cur = (cur[0], i) if cur else (i, i)
        elif cur:
            if best is None or cur[1] - cur[0] > best[1] - best[0]:
                best = cur
            cur = None
    if best is None or (best[1] - best[0] + 1) < H * 0.08:          # smaller than a face: hands, props
        return None
    return max(0.0, best[0] / H - pad), min(1.0, (best[1] + 1) / H + pad)


def _presenter_zones(W, H, frame, face, aspect, movement):
    """Project the sampled face into the fitted shot. Reserve space below
    the face for gestures according to the framing of a vertical presenter.
    No face estimate means the usual lower captions are safer than guessing.
    """
    from .fit import mismatch

    if not face or frame is None:
        return []
    sw, sh = frame.size
    fit = min if mismatch(sw, sh, W, H) else max
    height = sh * fit(W / sw, H / sh)
    origin = (H - height) / 2
    y0 = max(0, int(origin + height * (face[0] - .03)))
    y1 = min(H, int(origin + height * (face[1] + .03)))
    boxes = [(0, y0, W, y1)]
    if (aspect == "9:16" and movement != "close" and y1 <= .54 * H
            and height >= .85 * H):
        # A full-length presenter gestures across the torso. Reserve that
        # band only when both the direction and projected face support it.
        # The lower safe strip then falls across the thighs.
        if movement == "wide" and y1 <= .30 * H:
            boxes.append((0, y1, W, int(.59 * H)))
        else:
            boxes.append((0, int(.59 * H), W, H))
    return boxes


def _quiet_caption_edge(clip, duration, W, H, bounds, left, right):
    """Choose one quiet edge for the entire shot, or keep the current layout.

    Use the change in brightness across frames. Require a clear
    improvement and no worse placement for any card. Bound sample count and
    read only the already fitted, locally encoded scene.
    """
    import numpy as np

    try:
        rate = min(6., 120 / duration)
        raw = subprocess.check_output(
            [ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror", "-threads", "2", "-i", str(clip),
             "-an", "-vf", f"fps={rate:.6f},scale=90:160:flags=area", "-frames:v", "120",
             "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"], timeout=30, stderr=subprocess.DEVNULL)
        frames = np.frombuffer(raw, np.uint8).reshape(-1, 160, 90)
    except (ValueError, OSError, subprocess.SubprocessError):
        return None
    if len(frames) < 4:
        return None
    motion = np.ptp(frames, axis=0)

    def score(edge):
        scores = []
        for x, y, r, b in bounds:
            if edge == "left":
                x, r = left, left + r - x
            elif edge == "right":
                x, r = right - (r - x), right
            area = motion[y*160//H:(b*160 + H-1)//H, x*90//W:(r*90 + W-1)//W]
            scores.append(area.mean())
        return np.array(scores)

    center = score(None)
    if center.max() < 24:
        return None
    options = [(score(side), side) for side in ("left", "right")]
    best, side = min(options, key=lambda item: item[0].max())
    if best.max() <= min(16, center.max() / 2) and (best <= center).all():
        return side
    return None


def _align_presenter_cards(clip, W, H, window, segments, frames):
    """Only slide cards horizontally between the face and gesture exclusions.
    Never split a card at a scene cut or select a different edge for each word.
    """
    from PIL import Image
    from .captions import safe_zone

    start, end, zones = window
    if len(zones) != 2:
        return
    top, right, bottom, left = safe_zone("9:16")
    margin = int(min(W, H) * .025)
    left, right = int(W * left) + margin, int(W * (1 - right)) - margin
    cards = {}
    for seg, image in zip(segments, frames):
        if seg.end <= start or seg.start >= end:
            continue
        if seg.start < start or seg.end > end:
            return
        with Image.open(image) as img:
            bounds = img.getbbox()
        if (not bounds or bounds[1] < max(zones[0][3], H * top)
                or bounds[3] > min(zones[1][1], H * (1 - bottom)) or bounds[2]-bounds[0] > right-left):
            return
        cards[image] = bounds
    if not cards:
        return
    side = _quiet_caption_edge(clip, end-start, W, H, set(cards.values()), left, right)
    if not side:
        return
    for image, box in cards.items():
        with Image.open(image) as img:
            card = img.crop(box)
        result = Image.new("RGBA", (W, H))
        result.paste(card, (left if side == "left" else right-card.width, box[1]))
        result.save(image)


def sample_frame(path: str, at: float, workdir: str, name: str):
    """A small PIL image of the clip at ``at`` seconds (None when ffmpeg cannot read it)."""
    from PIL import Image

    out = Path(workdir) / f"{name}.png"
    try:
        _run(["-ss", f"{max(0.0, at):.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=160:-2", str(out)],
             timeout=min(FFMPEG_TIMEOUT, 60))
        with Image.open(out) as im:
            im.load()
            return im.convert("RGB")
    except Exception:
        return None


def scene_overlay(W: int, H: int, text: str, kit: BrandKit, *, show_logo: bool = True,
                  title_y: Optional[float] = None):
    """Transparent layer: the scene's on-screen text + the logo/wordmark. ``title_y`` is
    the title's centre as a fraction of H (``title_center``); default: the upper third."""
    from PIL import Image

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if show_logo:
        _logo_or_wordmark(img, logo=kit.logo_image(), name=kit.name, family=kit.font_family)
    if text:
        # the title treatment: large, on a dark plate that reads over bright footage,
        # in a band that keeps clear of the subject's face (title_center)
        portrait = H > W
        size = int(min(W, H) * (0.072 if portrait else 0.06))
        cy = float(title_y) if title_y else TITLE_BANDS[portrait][0]
        _text_block(img, text, family=kit.font_family, size=size,
                    center_y=H * cy, color=(255, 255, 255, 255),
                    box=(0, 0, 0, 150), maxw_frac=0.86)
    if kit.watermark:
        from PIL import ImageDraw

        d = ImageDraw.Draw(img)
        f = font("inter", int(min(W, H) * 0.022), bold=False)
        f.draw(d, W - int(W * 0.30), H - int(H * 0.04), "Made with AdPilot", (255, 255, 255, 150), lh=f.size)
    return img


def caption_layer(W: int, H: int, text: str, style: dict):
    from PIL import Image

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    portrait = H > W
    size = int(min(W, H) * 0.046 * float(style.get("size") or 1.0))
    pos = style.get("position") or "bottom"
    cy = {"top": H * 0.16, "center": H * 0.5,
          "bottom": H * (0.74 if portrait else 0.85)}.get(pos, H * 0.8)
    _text_block(img, text, family=style.get("font_family") or "Inter", size=size, center_y=cy,
                color=_rgba(style.get("color"), (255, 255, 255, 255)),
                box=_rgba(style.get("background"), (0, 0, 0, 180)), maxw_frac=0.86, pad=0.4)
    return img


def end_card_frame(W: int, H: int, kit: BrandKit, *, headline: str, cta: str, url: str,
                   background: Optional[str] = None):
    import numpy as np
    from PIL import Image, ImageDraw

    c1 = _rgba(background or kit.primary)[:3]
    c2 = tuple(max(0, int(v * 0.45)) for v in c1)
    t = np.linspace(0.0, 1.0, H)[:, None]
    row = (np.array(c1) * (1 - t) + np.array(c2) * t).astype("uint8")
    img = Image.fromarray(np.repeat(row[:, None, :], W, axis=1), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    logo = kit.logo_image()
    y = H * 0.28
    if logo is not None:
        target_h = int(min(W, H) * 0.16)
        r = target_h / max(1, logo.height)
        lg = logo.resize((max(1, int(logo.width * r)), target_h))
        if lg.width > W * 0.6:
            r2 = W * 0.6 / lg.width
            lg = lg.resize((max(1, int(lg.width * r2)), max(1, int(lg.height * r2))))
        img.alpha_composite(lg, ((W - lg.width) // 2, int(y - lg.height / 2)))
    elif kit.name:
        f = font(kit.font_family, int(min(W, H) * 0.075), text=kit.name)
        tw = f.width(kit.name[:40])
        f.draw(d, (W - tw) / 2, y - f.size / 2, kit.name[:40], (255, 255, 255, 255), lh=f.size)
    if headline:
        _text_block(img, headline, family=kit.font_family, size=int(min(W, H) * 0.058),
                    center_y=H * 0.50, color=(255, 255, 255, 255), box=None)
    if cta:
        f = font(kit.font_family, int(min(W, H) * 0.048), text=cta)
        tw = f.width(cta[:40])
        bw, bh = int(tw + f.size * 2.2), int(f.size * 2.1)
        bx, by = (W - bw) // 2, int(H * 0.66)
        acc = _rgba(kit.accent, (255, 255, 255, 255))
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=acc)
        lum = 0.299 * acc[0] + 0.587 * acc[1] + 0.114 * acc[2]
        f.draw(d, (W - tw) / 2, by, cta[:40],
               (15, 23, 42, 255) if lum > 150 else (255, 255, 255, 255), lh=bh)
    if url:
        disp = url.replace("https://", "").replace("http://", "").rstrip("/")[:60]
        f = font("inter", int(min(W, H) * 0.03), bold=False, text=disp)
        tw = f.width(disp)
        f.draw(d, (W - tw) / 2, H * 0.80, disp, (255, 255, 255, 220), lh=f.size)
    return img


def color_card(W: int, H: int, color: str):
    import numpy as np
    from PIL import Image

    c1 = _rgba(color)[:3]
    c2 = tuple(max(0, int(v * 0.5)) for v in c1)
    yy, xx = np.mgrid[0:H, 0:W]
    t = ((yy / H) * 0.7 + (xx / W) * 0.3)[..., None]
    arr = (np.array(c1) * (1 - t) + np.array(c2) * t).astype("uint8")
    return Image.fromarray(arr, "RGB")


# --------------------------------------------------------------------------- #
# Segments
# --------------------------------------------------------------------------- #
@dataclass
class SceneInput:
    duration: float
    kind: str = "color"               # clip | image | color
    path: Optional[str] = None        # clip MP4 or still image
    trim_start: float = 0.0
    text: str = ""
    color: str = "#0f172a"
    transition: str = "cut"
    voiceover_path: Optional[str] = None
    voice_delay: float = 0.15
    words: Optional[list] = None      # captions.Word list: the voice-over's word times, from its start
    presenter: bool = False
    movement: str = ""                 # optional Twin Studio framing hint
    basic_fast: bool = False           # verified by Twin Studio for this take only


@dataclass
class SpotInput:
    scenes: list[SceneInput]
    kit: BrandKit
    aspect: str = "9:16"
    quality: str = "standard"
    end_card: Optional[dict] = None   # {headline, cta, url, duration, background}
    captions: list[dict] = field(default_factory=list)   # [{start, end, text}]
    caption_style: dict = field(default_factory=dict)
    music_path: Optional[str] = None
    music_volume: float = 0.22
    voiceover_path: Optional[str] = None                 # whole-spot VO (if no per-scene lines)
    language: str = ""                                   # the spot's language (shaping hint)


def _fitted_still(src: str, W: int, H: int) -> str:
    """The still fitted to the frame (blur fill when its aspect differs), written next to
    the source; the source path itself when it already fits or cannot be read."""
    from .fit import fit_image, mismatch

    try:
        from PIL import Image

        with Image.open(src) as im:
            sw, sh = im.size
        if not mismatch(sw, sh, W, H):
            return src
        with open(src, "rb") as f:
            data = fit_image(f.read(), W, H, fmt="PNG")
    except Exception:
        return src
    if not data:
        return src
    out = src + ".fit.png"
    with open(out, "wb") as f:
        f.write(data)
    return out


def _still_segment(src_png: str, overlay_png: str, d: float, W: int, H: int, out: str,
                   fade_in: bool, zoom: float = 0.08) -> None:
    frames = max(2, int(round(d * FPS)))
    src_png = _fitted_still(src_png, W, H)
    vf = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
          f"zoompan=z='1+{zoom}*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          f"d={frames}:s={W}x{H}:fps={FPS},setsar=1[b];"
          f"[1:v]format=rgba,fade=t=in:st=0.15:d=0.35:alpha=1[t];[b][t]overlay=0:0")
    if fade_in:
        vf += ",fade=t=in:st=0:d=0.3"
    vf += ",format=yuv420p[v]"
    _run(["-i", src_png, "-loop", "1", "-t", f"{d:.3f}", "-i", overlay_png,
          "-filter_complex", vf, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
          "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", out])


def _clip_segment(clip: str, overlay_png: str, trim: float, d: float, W: int, H: int, out: str,
                  fade_in: bool, *, presenter: bool = False, basic_plan=None) -> None:
    from .fit import ffmpeg_fit

    frames = max(2, int(round(d * FPS)))
    fit = (basic_plan.filter() if basic_plan is not None
           else ffmpeg_fit(W, H, *probe_dims(clip), "0:v", "fit", presenter=presenter))
    vf = (fit + ";"
          f"[fit]fps={FPS},tpad=stop_mode=clone:stop_duration={d:.3f},trim=duration={d:.3f},"
          f"setpts=PTS-STARTPTS[b];"
          f"[1:v]format=rgba,fade=t=in:st=0.15:d=0.35:alpha=1[t];[b][t]overlay=0:0")
    if fade_in:
        vf += ",fade=t=in:st=0:d=0.3"
    vf += ",format=yuv420p[v]"
    _run(["-ss", f"{max(0.0, trim):.3f}", "-i", clip, "-loop", "1", "-t", f"{d:.3f}", "-i", overlay_png,
          "-filter_complex", vf, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
          "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16" if presenter else "18", out])


def assemble(spot: SpotInput, workdir: str, out_path: str, *,
             on_step: Optional[Callable[[], None]] = None) -> dict:
    """Render ``spot`` to ``out_path`` (MP4). Returns {duration, width, height, poster}.
    ``on_step`` is called before every ffmpeg pass (the render job uses it to keep its
    lease alive: a long spot is many passes, each bounded by FFMPEG_TIMEOUT)."""
    def beat() -> None:
        if on_step is not None:
            try:
                on_step()
            except Exception:
                pass

    W, H = dims(spot.aspect, spot.quality)
    wd = Path(workdir)
    wd.mkdir(parents=True, exist_ok=True)
    segs: list[str] = []
    starts: list[float] = []
    t = 0.0
    title_bands: list[float] = []
    face_boxes: list[tuple[int, int, int, int]] = []
    avoid_windows = []
    ro = (spot.language or "").lower().replace("_", "-").split("-")[0] == "ro"
    ro_presenter = ro and any(sc.presenter for sc in spot.scenes)
    basic_plans = {}
    for i, sc in enumerate(spot.scenes):
        d = max(0.5, float(sc.duration))
        ov = wd / f"ov{i}.png"
        ty = None
        frame = None
        if sc.kind == "clip" and sc.path:
            frame = sample_frame(sc.path, float(sc.trim_start or 0) + d / 2, str(wd), f"probe{i}")
        elif sc.kind == "image" and sc.path:
            try:
                from PIL import Image

                with Image.open(sc.path) as im:
                    im.thumbnail((160, 160))
                    frame = im.convert("RGB")
            except Exception:
                frame = None
        fb = face_band(frame)
        basic_plan = None
        if ro and sc.presenter:
            if sc.basic_fast and spot.aspect == "9:16" and sc.kind == "clip" and sc.path:
                # The two sides of a cutaway show the same presenter. Fit them
                # identically, using the same geometry for caption exclusions.
                from ..twin import basic_fit
                if sc.path not in basic_plans:
                    basic_plans[sc.path] = basic_fit.plan(W, H, *probe_dims(sc.path), frame, fb, sc.movement)
                basic_plan = basic_plans[sc.path]
            zones = (basic_plan.zones if basic_plan is not None
                     else _presenter_zones(W, H, frame, fb, spot.aspect, sc.movement))
            avoid_windows.append((t, t + d, zones))
        elif fb:                                # captions keep a little clear of the chin and hairline
            face_boxes.append((int(W * 0.07), int(H * max(0.0, fb[0] - 0.03)), int(W * 0.93),
                               int(H * min(1.0, fb[1] + 0.03))))
        if (sc.text or "").strip():
            ty = title_center(frame, W, H, face=fb)
            if ty not in title_bands:
                title_bands.append(ty)
        scene_overlay(W, H, sc.text, spot.kit, title_y=ty).save(ov)
        seg = wd / f"seg{i}.mp4"
        beat()
        fade = sc.transition in ("fade", "zoom", "slide") and i > 0
        if sc.kind == "clip" and sc.path:
            _clip_segment(sc.path, str(ov), sc.trim_start, d, W, H, str(seg), fade,
                          presenter=sc.presenter, basic_plan=basic_plan)
        else:
            src = wd / f"src{i}.png"
            if sc.kind == "image" and sc.path:
                from PIL import Image

                try:
                    with Image.open(sc.path) as im:
                        im.convert("RGB").save(src)
                except Exception:
                    color_card(W, H, sc.color).save(src)
            else:
                color_card(W, H, sc.color).save(src)
            _still_segment(str(src), str(ov), d, W, H, str(seg), fade)
        segs.append(str(seg))
        starts.append(t)
        t += d
    if spot.end_card and float(spot.end_card.get("duration") or 0) > 0:
        ec = spot.end_card
        d = float(ec["duration"])
        src = wd / "endcard.png"
        end_card_frame(W, H, spot.kit, headline=ec.get("headline") or "", cta=ec.get("cta") or "",
                       url=ec.get("url") or "", background=ec.get("background")).convert("RGB").save(src)
        blank = wd / "blank.png"
        from PIL import Image

        Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)
        seg = wd / "segend.mp4"
        beat()
        _still_segment(str(src), str(blank), d, W, H, str(seg), True, zoom=0.03)
        segs.append(str(seg))
        t += d
    if not segs:
        raise AssembleError("nothing to render")
    total = round(t, 3)

    lst = wd / "concat.txt"
    lst.write_text("".join(f"file '{Path(s).name}'\n" for s in segs))
    body = wd / "body.mp4"
    beat()
    _run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(body)])

    # ---- final pass: captions + audio ---------------------------------------
    args: list[str] = ["-i", str(body)]
    n_in = 1
    vchain = ""
    vlast = "0:v"
    # captions in the brand's font unless the style names one, shaped for the language
    style = dict(spot.caption_style or {})
    if title_bands and max(title_bands) >= 0.5 and not style.get("position"):
        style["position"] = "top"         # the title had to sit under a face: captions take the top
    style.setdefault("font_family", spot.kit.font_family or "Inter")
    style.setdefault("language", spot.language or "")
    caps = [c for c in (spot.captions or []) if (c.get("text") or "").strip()][:MAX_CAPTIONS]
    cap_report: dict = {}
    if style.get("enabled", True) and caps:
        from . import captions as _caps

        # real word times from the voice-over, keyed by the line's text, shifted to where
        # that scene's voice-over is placed in the mix
        timed: dict = {}
        for i, sc in enumerate(spot.scenes):
            if sc.words:
                ws = [_caps.Word(w.text, w.start + starts[i] + sc.voice_delay, w.end + starts[i] + sc.voice_delay) for w in sc.words]
                line = _caps.norm_text(" ".join(w.text for w in ws))
                timed[line] = ws
                timed[(line, round(starts[i], 2))] = ws
        body_end = total - (float(spot.end_card.get("duration") or 0) if spot.end_card else 0.0)
        segs, frames, rep = _caps.plan(caps, style, W, H, aspect=spot.aspect, body_end=body_end, timed=timed,
                                       headline=bool(title_bands), watermark=spot.kit.watermark,
                                       headline_bands=title_bands, avoid_extra=face_boxes, workdir=str(wd),
                                       avoid_windows=avoid_windows)
        if (ro_presenter and spot.aspect == "9:16" and rep.style == "highlight"
                and not style.get("position") and not title_bands and not face_boxes):
            for window in avoid_windows:
                i = starts.index(window[0])
                if spot.scenes[i].kind == "clip":
                    _align_presenter_cards(wd / f"seg{i}.mp4", W, H, window, segs, frames)
        cap_report = rep.as_dict()
        if segs:
            from PIL import Image

            blank = wd / "capblank.png"
            Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)
            lst = wd / "captions.txt"
            _caps.write_overlay_list(segs, frames, str(blank), total, str(lst), fps=FPS if ro else None)
            args += ["-f", "concat", "-safe", "0", "-i", str(lst)]
            if ro_presenter and len(spot.scenes) > 1:
                # The segments are already CFR. Count them on the same integer
                # grid as the caption stream at fractional-second joins.
                vchain += f"[{vlast}]settb=expr=1/{FPS},setpts=N[grid];"
                vlast = "grid"
            vchain += (f"[{n_in}:v]format=rgba,fps={FPS}[capv];"
                       f"[{vlast}][capv]overlay=0:0:eof_action=pass[cv0];")
            vlast = "cv0"
            n_in += 1
    # audio inputs
    aparts: list[str] = []
    vo_labels: list[str] = []
    vo_inputs: list[tuple[int, float]] = []
    for i, sc in enumerate(spot.scenes):
        if sc.voiceover_path:
            args += ["-i", sc.voiceover_path]
            vo_inputs.append((n_in, starts[i] + sc.voice_delay))
            n_in += 1
    if not vo_inputs and spot.voiceover_path:
        args += ["-i", spot.voiceover_path]
        vo_inputs.append((n_in, 0.3))
        n_in += 1
    for j, (idx, at) in enumerate(vo_inputs):
        # A 30 fps frame is exactly 1600 audio samples, but a fractional millisecond.
        delay = f"{round(at * 48000)}S" if ro_presenter else str(int(at * 1000))
        aparts.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={delay}|{delay}[vo{j}];")
        vo_labels.append(f"[vo{j}]")
    music = None
    if spot.music_path:
        args += ["-stream_loop", "-1", "-i", spot.music_path]
        music = n_in
        n_in += 1
    vol = max(0.0, min(1.0, float(spot.music_volume)))
    fade_out_at = max(0.0, total - 1.2)
    if music is not None:
        aparts.append(f"[{music}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.3f},"
                      f"volume={vol:.3f},afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_at:.3f}:d=1.2[mus];")
    if vo_labels:
        aparts.append("".join(vo_labels) + f"amix=inputs={len(vo_labels)}:normalize=0[vomix];")
        if music is not None:
            aparts.append("[vomix]asplit=2[vok][vosc];"
                          "[mus][vosc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[duck];"
                          "[duck][vok]amix=inputs=2:normalize=0[amix];")
            alast = "amix"
        else:
            alast = "vomix"
    elif music is not None:
        alast = "mus"
    else:
        args += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        alast = f"{n_in}:a"
        n_in += 1
    aparts.append(f"[{alast}]apad,atrim=0:{total:.3f},aresample=48000[aout]")
    # Keep sparse caption frames and independently delayed narration in
    # separate filter graphs. With several voices the combined graph can
    # stall or shift later lines when the overlay waits for another image.
    if ro_presenter and vchain and len(vo_inputs) > 1:
        args += ["-filter_complex", vchain.rstrip(";")]
        vchain = ""
    fc = vchain + "".join(aparts)
    vmap = f"[{vlast}]" if vlast != "0:v" else "0:v"
    vcodec = (["-c:v", "libx264", "-preset", "medium" if spot.quality in ("premium", "4k") else "veryfast",
               "-crf", "19", "-profile:v", "high", "-pix_fmt", "yuv420p"]
              if vlast != "0:v" else ["-c:v", "copy"])
    beat()
    _run([*args, "-filter_complex", fc, "-map", vmap, "-map", "[aout]", *vcodec,
          "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{total:.3f}",
          "-movflags", "+faststart", out_path])
    poster = str(wd / "poster.png")
    _run(["-ss", f"{min(1.0, total / 3):.3f}", "-i", out_path, "-frames:v", "1", poster])
    return {"duration": total, "width": W, "height": H, "poster": poster, "captions": cap_report,
            "title_bands": title_bands, "faces": len(face_boxes)}
