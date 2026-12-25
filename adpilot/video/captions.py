"""Captions for video spots: styles, word timing, phrases, placement and the quality gate.

A caption in the video document is ``{start, end, text}``. This module turns the list
into **segments**, the overlays the assembler burns in, and draws each one:

* ``box``       — the classic block: a rounded dark box, up to two lines (default).
* ``highlight`` — short phrases; the word being spoken is lit in the accent colour.
* ``oneword``   — one word at a time, large.
* ``slam``      — one or two words, very large, centred, white with a heavy outline.
* ``topline``   — one line near the top with the key word in the accent colour.

**Word timing.** When the voice-over came from a provider that returns character
timestamps (ElevenLabs), the words carry the real times. Otherwise each word gets a share
of the caption's time by its length, with a short pause after punctuation.

**The gate.** Every segment is placed inside the platform safe zone of the output format
(the Reels/TikTok zone for 9:16: no captions under the buttons on the right or the
caption strip at the bottom), is never drawn smaller than 28 px at 1080 width, and keeps a
contrast of at least 3:1 between the letters and their own box or outline — a colour pair
that fails is replaced by white on black. A box that would sit on the logo, the scene's
headline or the watermark moves to the next clear spot; it never leaves the safe zone.
Nothing is drawn over the end card. The report says what was moved or fixed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

STYLES: dict[str, dict] = {
    "box": {"words": 7, "chars": 36, "per": "phrase", "scale": 1.0, "lines": 2},
    "highlight": {"words": 4, "chars": 24, "per": "word", "scale": 1.15, "lines": 2},
    "oneword": {"words": 1, "chars": 20, "per": "word", "scale": 1.7, "lines": 1},
    "slam": {"words": 2, "chars": 14, "per": "phrase", "scale": 2.1, "lines": 1},
    "topline": {"words": 6, "chars": 32, "per": "phrase", "scale": 0.92, "lines": 1},
}
DEFAULT_STYLE = "box"
MAX_SEGMENTS = 400           # above this a word style falls back to phrases
MIN_PX_AT_1080 = 28          # the smallest caption letter height, at 1080 px width
MIN_CONTRAST = 3.0
WORD_GAP = 0.04              # seconds between words in estimated timing
PAUSE_WEIGHT = 1.2           # extra "length" for a word that ends a clause

# platform safe zones per output aspect: (top, right, bottom, left) as fractions.
# 9:16 is the Reels/TikTok zone (adpilot.render.placements): buttons on the right,
# the caption strip and the progress bar at the bottom, the header at the top.
SAFE = {
    "9:16": (0.12, 0.13, 0.30, 0.0),
    "4:5": (0.06, 0.04, 0.10, 0.04),
    "1:1": (0.05, 0.04, 0.08, 0.04),
    "16:9": (0.06, 0.04, 0.10, 0.04),
}

_WS = re.compile(r"\s+")
_CLAUSE_END = re.compile(r"[.,;:!?…]$")


@dataclass
class Word:
    text: str
    start: float
    end: float


@dataclass
class Segment:
    start: float
    end: float
    words: list[str]
    hi: Optional[int] = None          # index of the lit word (highlight style)


@dataclass
class Report:
    style: str = DEFAULT_STYLE
    segments: int = 0
    moved: int = 0                    # boxes moved off the logo, headline or watermark
    enlarged: int = 0                 # letters raised to the minimum size
    contrast_fixed: bool = False      # the colour pair failed 3:1 and was replaced
    timed: int = 0                    # captions that used real word timestamps
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"style": self.style, "segments": self.segments, "moved": self.moved,
                "enlarged": self.enlarged, "contrast_fixed": self.contrast_fixed, "timed": self.timed}


# --------------------------------------------------------------------------- #
# timing
# --------------------------------------------------------------------------- #
def norm_text(s: str) -> str:
    return _WS.sub(" ", (s or "")).strip()


def words_from_alignment(chars: list, starts: list, ends: list, offset: float = 0.0) -> list[Word]:
    """Character-level timestamps (ElevenLabs ``alignment``) -> words, shifted by ``offset``."""
    out: list[Word] = []
    cur, s0, e0 = "", None, None
    for ch, s, e in zip(chars, starts, ends):
        ch = str(ch)
        if ch.isspace():
            if cur:
                out.append(Word(cur, round(float(s0) + offset, 3), round(float(e0) + offset, 3)))
            cur, s0, e0 = "", None, None
            continue
        if not cur:
            s0 = s
        cur += ch
        e0 = e
    if cur:
        out.append(Word(cur, round(float(s0) + offset, 3), round(float(e0) + offset, 3)))
    return out


def estimate_words(text: str, start: float, end: float) -> list[Word]:
    """Each word gets a share of ``[start, end]`` by its length; a clause end pauses."""
    toks = norm_text(text).split()
    if not toks:
        return []
    weights = [len(t) + 1.5 + (PAUSE_WEIGHT if _CLAUSE_END.search(t) else 0.0) for t in toks]
    span = max(0.2, float(end) - float(start))
    gap = WORD_GAP if len(toks) > 1 and span > WORD_GAP * len(toks) * 2 else 0.0
    usable = span - gap * (len(toks) - 1)
    tot = sum(weights)
    out, t = [], float(start)
    for tok, w in zip(toks, weights):
        d = usable * w / tot
        out.append(Word(tok, round(t, 3), round(t + d, 3)))
        t += d + gap
    out[-1].end = round(float(end), 3)
    return out


def time_caption(cap: dict, timed: Optional[list[Word]] = None) -> list[Word]:
    """The caption's words with times: the real timestamps when they are for this text
    (same words, in order), the estimate otherwise."""
    toks = norm_text(cap.get("text") or "").split()
    if timed and [w.text for w in timed] == toks:
        return [Word(w.text, w.start, w.end) for w in timed]
    if timed and len(timed) == len(toks) and all(_same(a.text, b) for a, b in zip(timed, toks)):
        return [Word(b, a.start, a.end) for a, b in zip(timed, toks)]
    return estimate_words(cap.get("text") or "", float(cap.get("start") or 0), float(cap.get("end") or 0))


def _same(a: str, b: str) -> bool:
    strip = lambda s: re.sub(r"[^\w]", "", s, flags=re.UNICODE).casefold()  # noqa: E731
    return strip(a) == strip(b)


# --------------------------------------------------------------------------- #
# phrases and segments
# --------------------------------------------------------------------------- #
def phrases(words: list[Word], max_words: int, max_chars: int) -> list[list[Word]]:
    out: list[list[Word]] = []
    cur: list[Word] = []
    n = 0
    for i, w in enumerate(words):
        # Reserve space for a numbered name (e.g. Micro 3) on the same
        # caption card. Keep the two original word times for highlighting.
        following = words[i + 1] if i + 1 < len(words) else None
        count, width = 1, len(w.text)
        if (following and max_words >= 2 and w.text.isalpha() and w.text[0].isupper()
                and following.start - w.end < 0.30
                and following.text.rstrip(".,;:!?…").isdecimal()
                and width + 1 + len(following.text) <= max_chars):
            count, width = 2, width + 1 + len(following.text)
        if cur and (w.start - cur[-1].end >= 0.30 or len(cur) + count > max_words or n + 1 + width > max_chars):
            out.append(cur)
            cur, n = [], 0
        cur.append(w)
        n += len(w.text) + (1 if n else 0)
        if _CLAUSE_END.search(w.text) and len(cur) >= 2 and max_words > 1:
            out.append(cur)
            cur, n = [], 0
    if cur:
        out.append(cur)
    return out


def segments(captions: list[dict], style_name: str, *, timed: Optional[dict] = None,
             body_end: Optional[float] = None) -> tuple[list[Segment], int]:
    """The overlays for ``captions`` in ``style_name``. ``timed`` maps a caption's
    normalised text to its real :class:`Word` list; ``body_end`` clips everything before
    the end card. Returns (segments, captions that used real timing)."""
    st = STYLES.get(style_name) or STYLES[DEFAULT_STYLE]
    out: list[Segment] = []
    used = 0
    for cap in captions:
        text = norm_text(cap.get("text") or "")
        if not text:
            continue
        try:
            s, e = float(cap.get("start") or 0), float(cap.get("end") or 0)
        except (TypeError, ValueError):
            continue
        if body_end is not None:
            e = min(e, float(body_end))
        if e <= s:
            continue
        real = (timed or {}).get((text, round(s, 2)))
        if not real:
            # Text alone is ambiguous for repeated lines. Never borrow another
            # scene's timing when this scene has no alignment of its own.
            candidate = (timed or {}).get(text)
            if candidate and candidate[0].start < e and candidate[-1].end > s:
                real = candidate
        words = time_caption({"text": text, "start": s, "end": e}, real)
        if real and words and words[0].start >= s - 0.5:
            used += 1
        words = [w for w in words if w.end > s]
        for w in words:                                  # the clip keeps the words in the body
            w.start, w.end = max(s, w.start), min(e, w.end)
        words = [w for w in words if w.end > w.start]
        for ph in phrases(words, st["words"], st["chars"]):
            if st["per"] == "word":
                for i, w in enumerate(ph):
                    nxt = ph[i + 1].start if i + 1 < len(ph) else ph[-1].end
                    seg_end = max(w.end, nxt) if i + 1 < len(ph) else ph[-1].end
                    out.append(Segment(w.start, seg_end, [x.text for x in ph], hi=i))
            else:
                out.append(Segment(ph[0].start, ph[-1].end, [x.text for x in ph]))
    if len(out) > MAX_SEGMENTS and st["per"] == "word":
        return segments(captions, "box", timed=timed, body_end=body_end)
    out.sort(key=lambda g: g.start)
    for a, b in zip(out, out[1:]):                       # overlays never overlap in time
        if a.end > b.start:
            a.end = b.start
    return [g for g in out if g.end - g.start >= 0.03], used


# --------------------------------------------------------------------------- #
# colours and sizes
# --------------------------------------------------------------------------- #
def _lum(rgb) -> float:
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(a, b) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def colours(style: dict) -> tuple[tuple, tuple, tuple, bool]:
    """(text, box, accent, fixed): the style's colours, or white on black when the pair
    fails the 3:1 contrast (or the box is too see-through to count)."""
    from .assemble import _rgba

    text = _rgba(style.get("color"), (255, 255, 255, 255))
    box = _rgba(style.get("background"), (0, 0, 0, 180))
    accent = _rgba(style.get("accent"), (255, 214, 10, 255))
    fixed = False
    if box[3] < 110 or contrast_ratio(text, box) < MIN_CONTRAST:
        text, box, fixed = (255, 255, 255, 255), (0, 0, 0, 190), True
    if contrast_ratio(accent, box) < MIN_CONTRAST:
        accent = (255, 214, 10, 255)
    return text, box, accent, fixed


def min_px(W: int, H: int) -> int:
    return max(10, int(round(MIN_PX_AT_1080 * min(W, H) / 1080.0)))


def safe_zone(aspect: str) -> tuple[float, float, float, float]:
    return SAFE.get(aspect, SAFE["9:16"])


def avoid_boxes(W: int, H: int, *, headline: bool, watermark: bool,
                bands: Optional[list[float]] = None) -> list[tuple[int, int, int, int]]:
    """Rectangles a caption must not cover: the logo corner, the scene headline band(s)
    (``bands``: the title centres ``assemble.title_center`` chose, as fractions of H;
    without them the default upper-third band), the watermark."""
    out = [(0, 0, int(W * 0.34), int(H * 0.09))]                     # logo / wordmark
    if headline:
        half = 0.07 if bands else 0.09          # a measured title block is two lines (~0.14 H)
        for c in (bands or [0.30 if H > W else 0.34]):
            cy = H * float(c)
            out.append((0, int(cy - H * half), W, int(cy + H * half)))
    if watermark:
        out.append((int(W * 0.66), int(H * 0.93), W, H))
    return out


def _overlaps(a, b) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def place(W: int, H: int, bw: int, bh: int, *, aspect: str, position: str,
          avoid: list) -> tuple[int, int, bool]:
    """Top-left corner for a box of ``bw`` x ``bh``. The box sits inside the safe zone at
    the asked position; if it would cover one of ``avoid`` it moves to the next clear spot
    in the zone (bottom, then the lower middle, then the top). Returns (x, y, moved)."""
    t, r, b, left = safe_zone(aspect)
    x0, x1 = int(W * left), int(W * (1 - r))
    y0, y1 = int(H * t), int(H * (1 - b))
    m = int(min(W, H) * 0.025)
    x = max(x0 + m, min((x0 + x1 - bw) // 2, x1 - m - bw))
    bottom = y1 - m - bh
    top = y0 + m
    middle = int((y0 + y1) / 2 + (y1 - y0) * 0.12 - bh / 2)
    order = {"top": [top, middle, bottom], "center": [middle, bottom, top]}.get(position, [bottom, middle, top])
    order = [max(top, min(bottom, y)) for y in order]
    for i, y in enumerate(order):
        if not any(_overlaps((x, y, x + bw, y + bh), a) for a in avoid):
            return x, y, i > 0
    return x, order[0], False


# --------------------------------------------------------------------------- #
# drawing
# --------------------------------------------------------------------------- #
def _lines(d, words: list[str], fnt, maxw: int, max_lines: int) -> list[list[int]]:
    """Word indexes per line, wrapped to ``maxw``."""
    lines: list[list[int]] = []
    cur: list[int] = []
    for i, w in enumerate(words):
        trial = " ".join(words[j] for j in cur + [i])
        if cur and fnt.width(trial) > maxw:
            lines.append(cur)
            cur = [i]
        else:
            cur.append(i)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:                       # too long for the style: merge the tail
        head, tail = lines[:max_lines - 1], [i for ln in lines[max_lines - 1:] for i in ln]
        lines = head + [tail]
    return lines


def render(W: int, H: int, seg: Segment, style: dict, *, aspect: str, avoid: list,
           report: Optional[Report] = None):
    """Draw one segment as a transparent RGBA frame of the output size."""
    from PIL import Image, ImageDraw

    from .assemble import font

    name = style.get("style") if style.get("style") in STYLES else DEFAULT_STYLE
    st = STYLES[name]
    text_c, box_c, accent_c, fixed = colours(style)
    if fixed and report is not None:
        report.contrast_fixed = True
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    words = list(seg.words)
    if name == "slam":
        words = [w.upper() for w in words]
    text = " ".join(words)
    base = int(min(W, H) * 0.046 * float(style.get("size") or 1.0) * st["scale"])
    floor = min_px(W, H)
    size = max(base, floor)
    if size > base and report is not None:
        report.enlarged += 1
    t, r, b, left = safe_zone(aspect)
    maxw = int(W * (1 - r - left) - min(W, H) * 0.08)
    family = style.get("font_family") or "Inter"
    lang = str(style.get("language") or "")
    fnt = font(family, size, language=lang)
    # shrink a single line down to the floor before wrapping it
    while st["lines"] == 1 and fnt.width(text) > maxw and size > floor:
        size = max(floor, int(size * 0.92))
        fnt = font(family, size, language=lang)
    lines = _lines(d, words, fnt, maxw, max(1, st["lines"]) if st["lines"] > 1 else 4)
    lh = int(size * 1.22)
    pad = int(size * (0.45 if name != "slam" else 0.15))
    widths = [fnt.width(" ".join(words[i] for i in ln)) for ln in lines]
    bw = int(max(widths) + pad * 2)
    bh = int(lh * len(lines) + pad * 1.6)
    position = "center" if name == "slam" else "top" if name == "topline" else (style.get("position") or "bottom")
    x, y, moved = place(W, H, bw, bh, aspect=aspect, position=position, avoid=avoid)
    if moved and report is not None:
        report.moved += 1
    stroke = max(2, int(size * 0.09)) if name == "slam" else 0
    if name != "slam":
        d.rounded_rectangle([x, y, x + bw, y + bh], radius=int(size * 0.35), fill=box_c)
    key = None
    if name == "topline" and len(words) > 1:
        key = max(range(len(words)), key=lambda i: len(re.sub(r"\W", "", words[i])))
    ty = y + int(pad * 0.8)
    gap = fnt.width(" ")
    for ln, lw in zip(lines, widths):
        tx = x + (bw - lw) / 2
        # a right-to-left line reads from the right: words go down in visual order
        order = list(reversed(ln)) if _rtl(" ".join(words[i] for i in ln)) else ln
        for i in order:
            w = words[i]
            wl = fnt.width(w)
            lit = (seg.hi is not None and i == seg.hi) or (key is not None and i == key)
            if lit and name == "highlight":
                px, py = int(size * 0.18), int(size * 0.08)
                d.rounded_rectangle([tx - px, ty - py, tx + wl + px, ty + lh - py], radius=int(size * 0.25),
                                    fill=accent_c)
                fnt.draw(d, tx, ty, w, _ink_on(accent_c), lh=lh)
            elif name == "slam":
                fnt.draw(d, tx, ty, w, text_c, lh=lh, stroke=stroke, stroke_fill=(10, 12, 24, 255))
            else:
                fnt.draw(d, tx, ty, w, accent_c if lit else text_c, lh=lh)
            tx += wl + gap
        ty += lh
    return img


def _rtl(text: str) -> bool:
    from ..render.fonts import text_direction

    return text_direction(text) == "rtl"


def _ink_on(rgba) -> tuple:
    return (12, 14, 28, 255) if _lum(rgba) > 0.4 else (255, 255, 255, 255)


# --------------------------------------------------------------------------- #
# the overlay stream for ffmpeg
# --------------------------------------------------------------------------- #
def write_overlay_list(segs: list[Segment], frames: list[str], blank: str, total: float, path: str, *,
                       fps: Optional[int] = None) -> None:
    """An ffconcat list that plays ``frames[i]`` for ``segs[i]`` and the transparent
    ``blank`` in between: one input, however many words. Paths are our own files; no
    user text reaches the list."""
    lines = ["ffconcat version 1.0"]
    if fps:
        # The PNG demuxer otherwise defaults to 25 fps. Quantize absolute
        # boundaries once, avoiding cumulative drift from tiny word spans.
        cursor = 0
        limit = round(total * fps)

        def until(image, timestamp):
            nonlocal cursor
            stop = min(limit, round(timestamp * fps))
            if stop > cursor:
                lines.extend([f"file '{image}'", f"option framerate {fps}",
                              f"duration {(stop-cursor)/fps:.6f}"])
                cursor = stop

        for seg, fn in zip(segs, frames):
            until(blank, seg.start)
            until(fn, seg.end)
        until(blank, total)
        lines.extend([f"file '{blank}'", f"option framerate {fps}"])
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return
    t = 0.0
    for seg, fn in zip(segs, frames):
        if seg.start > t + 0.001:
            lines += [f"file '{blank}'", f"duration {seg.start - t:.3f}"]
        lines += [f"file '{fn}'", f"duration {max(0.034, seg.end - seg.start):.3f}"]
        t = max(t, seg.end)
    if total > t + 0.001:
        lines += [f"file '{blank}'", f"duration {total - t:.3f}"]
    lines += [f"file '{blank}'"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def plan(captions: list[dict], style: dict, W: int, H: int, *, aspect: str, body_end: float,
         timed: Optional[dict] = None, headline: bool = True, watermark: bool = False,
         workdir: str = "", headline_bands: Optional[list[float]] = None,
         avoid_extra: Optional[list] = None) -> tuple[list[Segment], list[str], Report]:
    """Segments, their PNG frames (written to ``workdir``) and the report.
    ``avoid_extra``: more rectangles (pixels) a caption must not cover, e.g. the faces
    ``assemble.face_band`` found in the footage."""
    from pathlib import Path

    name = style.get("style") if style.get("style") in STYLES else DEFAULT_STYLE
    rep = Report(style=name)
    segs, rep.timed = segments(captions, name, timed=timed, body_end=body_end)
    rep.segments = len(segs)
    avoid = avoid_boxes(W, H, headline=headline, watermark=watermark, bands=headline_bands)
    avoid += [tuple(int(v) for v in b) for b in (avoid_extra or []) if len(b) == 4]
    frames: list[str] = []
    wd = Path(workdir) if workdir else None
    for i, seg in enumerate(segs):
        img = render(W, H, seg, style, aspect=aspect, avoid=avoid, report=rep)
        if wd is not None:
            p = wd / f"cap{i}.png"
            img.save(p)
            frames.append(str(p))
    return segs, frames, rep
