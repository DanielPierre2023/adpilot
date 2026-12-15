"""Multi-script text: measure, wrap, auto-fit and draw with font fallback and bidi.

* Each string is split into font runs (``fonts.runs``); every run is measured and
  drawn with its own font, so mixed text ("Κύπρος — Cyprus 2026") uses the right glyphs.
* Right-to-left runs (Arabic, Hebrew) are shaped by libraqm (Pillow's RAQM layout) and
  placed in visual order: a simplified Unicode bidi pass at run level (neutral runs take
  the direction of their neighbours; runs against the paragraph direction are reversed
  as a group). Without libraqm, RTL runs fall back to reversed characters (readable
  Hebrew; Arabic letters unjoined) and the renderer reports ``complex_script_fallback``.
* Wrapping breaks at spaces, and between CJK characters (with simple kinsoku: no line
  starts with closing punctuation); a word longer than the line is broken by characters
  only as a last resort.
* ``fit`` finds the largest size, between the requested size and the minimum, at which
  the text fits its box in at most ``max_lines`` lines. If even the minimum size does
  not fit, the text is ellipsised AND reported (``truncated=True``) — never cut silently.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

from . import fonts

ELLIPSIS = "…"
_CLOSING = set("、。，．・：；？！ー）」』】〕〉》〙〗〟’”〞｠»›%,.!?:;)]}")
_OPENING = set("（「『【〔〈《〘〖〝‘“｟«‹([{")
_BREAK_EACH = {"cjk", "thai"}


def _upper(text: str, language: str) -> str:
    out = text.upper()
    if (language or "").lower().startswith("el") or any("Ͱ" <= c <= "Ͽ" for c in text):
        # Greek all-caps drop the tonos (typographic convention): ΚΎΠΡΟΣ -> ΚΥΠΡΟΣ
        decomposed = unicodedata.normalize("NFD", out)
        out = unicodedata.normalize("NFC", "".join(c for c in decomposed if c not in "́͂"))
    return out


def apply_case(text: str, case: str, language: str = "") -> str:
    return _upper(text, language) if case == "upper" else text


@dataclass
class Prepared:
    text: str
    removed: list[str] = field(default_factory=list)       # emoji with no glyph (dropped)
    missing: list[str] = field(default_factory=list)       # characters no font can draw


def prepare(text: str, family: str, bold: bool) -> Prepared:
    """Normalise text for drawing: NFC, collapse whitespace per line, drop emoji that
    no bundled font can draw (reported), collect any other uncovered character."""
    text = unicodedata.normalize("NFC", str(text or ""))
    lines = [" ".join(ln.split()) for ln in text.replace("\r", "").split("\n")]
    out, removed, missing = [], [], []
    for ch in "\n".join(lines):
        if ch == "\n" or ch == " " or fonts.is_ignorable(ch) or unicodedata.category(ch).startswith("M"):
            out.append(ch)
            continue
        if fonts.font_for_char(ch, family, bold):
            out.append(ch)
        elif fonts.is_emoji(ch) or unicodedata.category(ch) == "So":
            removed.append(ch)
        else:
            missing.append(ch)
            out.append(ch)
    cleaned = "\n".join(" ".join(ln.split()) for ln in "".join(out).split("\n")).strip()
    return Prepared(cleaned, removed, missing)


class Shaper:
    """Measure and draw text at one family / weight / size."""

    def __init__(self, family: str, bold: bool, size: int, language: str = ""):
        self.family, self.bold, self.size = family, bold, max(4, int(size))
        self.language = (language or "").strip()[:20]
        self.raqm = fonts.raqm_available()
        self._runs: dict[str, list[fonts.Run]] = {}
        self._widths: dict[str, float] = {}
        primary = fonts.family_file(family, bold) or fonts.family_file("noto sans", bold)
        asc, desc = fonts.pil_font(primary, self.size).getmetrics()
        self.ascent, self.descent = asc, desc

    # -- runs ------------------------------------------------------------- #
    def runs(self, text: str) -> list[fonts.Run]:
        r = self._runs.get(text)
        if r is None:
            r = self._runs[text] = fonts.runs(text, self.family, self.bold)
        return r

    def _kw(self, rtl: bool) -> dict:
        if not self.raqm:
            return {}
        kw = {"direction": "rtl" if rtl else "ltr"}
        if self.language and re.match(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$", self.language):
            kw["language"] = self.language
        return kw

    def _basic_visual(self, text: str) -> str:
        """No libraqm: reverse an RTL run, keeping digit/Latin sequences readable."""
        rev = text[::-1]
        return re.sub(r"[0-9A-Za-z.,:%/+\-]+", lambda m: m.group(0)[::-1], rev)

    def run_width(self, run: fonts.Run, rtl: bool) -> float:
        font = fonts.pil_font(run.path, self.size)
        txt = run.text if self.raqm or not rtl else self._basic_visual(run.text)
        try:
            return float(font.getlength(txt, **self._kw(rtl)))
        except Exception:
            return float(font.getlength(txt))

    def visual(self, text: str, para_rtl: bool) -> list[tuple[fonts.Run, bool]]:
        """Runs in left-to-right drawing order, each with its resolved direction."""
        rs = self.runs(text)
        base = para_rtl
        dirs: list[Optional[bool]] = [r.rtl for r in rs]
        for i, d in enumerate(dirs):
            if d is None:
                prev = next((dirs[j] for j in range(i - 1, -1, -1) if rs[j].rtl is not None), None)
                nxt = next((rs[j].rtl for j in range(i + 1, len(rs)) if rs[j].rtl is not None), None)
                dirs[i] = prev if (prev is not None and prev == nxt) else base
        items = list(zip(rs, [bool(d) for d in dirs]))
        # group maximal sequences running against the paragraph direction, reverse them
        out: list[tuple[fonts.Run, bool]] = []
        i = 0
        while i < len(items):
            j = i
            while j < len(items) and items[j][1] != base:
                j += 1
            if j > i:
                out.extend(reversed(items[i:j]))
                i = j
            else:
                out.append(items[i])
                i += 1
        return list(reversed(out)) if base else out

    def measure(self, text: str) -> float:
        w = self._widths.get(text)
        if w is None:
            para_rtl = fonts.text_direction(text) == "rtl"
            w = sum(self.run_width(r, d) for r, d in self.visual(text, para_rtl))
            self._widths[text] = w
        return w

    def line_px(self, line_height: float) -> float:
        return self.size * line_height

    # -- drawing ---------------------------------------------------------- #
    def draw_line(self, draw, x: float, top: float, text: str, fill, line_height: float,
                  para_rtl: bool, stroke: int = 0, stroke_fill=None) -> None:
        """``stroke_fill`` defaults to ``fill`` (a fattened letter); a contrasting colour
        gives an outlined letter (video "slam" captions)."""
        lh = self.line_px(line_height)
        baseline = top + (lh - (self.ascent + self.descent)) / 2 + self.ascent
        for run, rtl in self.visual(text, para_rtl):
            font = fonts.pil_font(run.path, self.size)
            txt = run.text if self.raqm or not rtl else self._basic_visual(run.text)
            kw = self._kw(rtl)
            try:
                draw.text((x, baseline), txt, font=font, fill=fill, anchor="ls",
                          stroke_width=stroke, stroke_fill=(stroke_fill or fill) if stroke else None, **kw)
            except Exception:
                draw.text((x, baseline), txt, font=font, fill=fill, anchor="ls")
            x += self.run_width(run, rtl)


def _breakable(ch: str) -> bool:
    return fonts.script_of(ch) in _BREAK_EACH


def tokens(text: str) -> list[str]:
    """Break opportunities: after spaces, and around CJK/Thai characters."""
    toks: list[str] = []
    cur = ""
    for ch in text:
        if ch == " ":
            toks.append(cur + ch)
            cur = ""
        elif _breakable(ch) and ch not in _CLOSING:
            if cur and cur[-1] not in _OPENING and cur[-1] != " ":
                toks.append(cur)
                cur = ""
            cur += ch
        elif cur and _breakable(cur[-1]) and not unicodedata.category(ch).startswith("M") \
                and ch not in _CLOSING and not fonts.is_ignorable(ch):
            toks.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        toks.append(cur)
    return [t for t in toks if t]


def wrap(shaper: Shaper, text: str, max_w: float) -> tuple[list[str], bool]:
    """Greedy wrap; returns (lines, forced) — forced when a word had to be split."""
    lines: list[str] = []
    forced = False
    for para in text.split("\n"):
        line = ""
        for tok in tokens(para):
            cand = line + tok
            if shaper.measure(cand.rstrip()) <= max_w:
                line = cand
                continue
            if line.strip():
                lines.append(line.rstrip())
                line = ""
            if shaper.measure(tok.rstrip()) <= max_w:
                line = tok
                continue
            forced = True                       # one word wider than the line
            for ch in tok:
                if line and shaper.measure((line + ch).rstrip()) > max_w and not \
                        unicodedata.category(ch).startswith("M"):
                    lines.append(line.rstrip())
                    line = ""
                line += ch
        if line.strip() or not lines:
            lines.append(line.rstrip())
    return [ln for ln in lines if ln or len(lines) == 1], forced


def ellipsize(shaper: Shaper, line: str, max_w: float) -> str:
    s = line.rstrip()
    while s and shaper.measure(s + ELLIPSIS) > max_w:
        s = s[:-1].rstrip()
    return (s + ELLIPSIS) if s else ELLIPSIS


@dataclass
class Fitted:
    size: int
    lines: list[str]
    line_height: float
    truncated: bool = False
    overflow: bool = False
    forced_break: bool = False
    shaper: Optional[Shaper] = None
    text: str = ""                                  # the (prepared) text the lines came from

    @property
    def height(self) -> float:
        return len(self.lines) * self.size * self.line_height

    def width(self) -> float:
        return max((self.shaper.measure(ln) for ln in self.lines), default=0.0) if self.shaper else 0.0


def fit(text: str, *, family: str, bold: bool, box_w: float, box_h: float, size: float,
        min_size: float = 10, line_height: float = 1.15, max_lines: int = 0,
        language: str = "", auto_fit: bool = True) -> Fitted:
    """Largest size in [min_size, size] at which ``text`` fits the box."""
    hi = max(4, int(round(size)))
    lo = max(4, min(hi, int(math.floor(min_size))))
    box_w, box_h = max(1.0, box_w), max(1.0, box_h)

    def attempt(sz: int) -> tuple[Fitted, bool]:
        sh = Shaper(family, bold, sz, language)
        lines, forced = wrap(sh, text, box_w)
        f = Fitted(sz, lines, line_height, forced_break=forced, shaper=sh, text=text)
        ok = (not forced and (not max_lines or len(lines) <= max_lines)
              and f.height <= box_h + 0.5)
        return f, ok

    if not text:
        return Fitted(hi, [], line_height, shaper=Shaper(family, bold, hi, language), text=text)
    if not auto_fit:
        f, ok = attempt(hi)
        f.overflow = not ok and not (f.forced_break and f.height <= box_h + 0.5
                                     and (not max_lines or len(f.lines) <= max_lines))
        return f
    best: Optional[Fitted] = None
    f, ok = attempt(hi)
    if ok:
        return f
    a, b = lo, hi - 1
    while a <= b:
        mid = (a + b) // 2
        f, ok = attempt(mid)
        if ok:
            best, a = f, mid + 1
        else:
            b = mid - 1
    if best is not None:
        return best
    # Nothing fits even at the minimum: accept a split word, then ellipsise — reported.
    f, _ = attempt(lo)
    room = max(1, int((box_h + 0.5) // (lo * line_height)))
    allowed = min(room, max_lines) if max_lines else room
    if len(f.lines) > allowed:
        kept = f.lines[:allowed]
        rest = " ".join(f.lines[allowed - 1:])
        kept[-1] = ellipsize(f.shaper, rest if f.shaper.measure(rest) <= box_w else kept[-1], box_w)
        f.lines, f.truncated = kept, True
    return f


def locate(lines: list[str], text: str, phrase: str) -> dict[int, tuple[int, int]]:
    """Where the first occurrence of ``phrase`` in ``text`` falls on the wrapped
    ``lines``: {line index: (start, end)} in line characters. A phrase may span a
    line break (two entries); an ellipsised line is skipped."""
    if not phrase or not text:
        return {}
    idx = text.find(phrase)
    if idx < 0:
        return {}
    end = idx + len(phrase)
    out: dict[int, tuple[int, int]] = {}
    pos = 0
    for i, ln in enumerate(lines):
        li = text.find(ln, pos) if ln else -1
        if li < 0:
            continue
        a, b = max(idx, li), min(end, li + len(ln))
        if a < b:
            out[i] = (a - li, b - li)
        pos = li + len(ln)
    return out


def _draw_pieces(sh: Shaper, draw, x: float, top: float, line: str, seg: tuple[int, int], fill, hl_fill,
                 line_height: float, para_rtl: bool, stroke: int) -> None:
    a, b = seg
    pieces = [(line[:a], fill), (line[a:b], hl_fill), (line[b:], fill)]
    if para_rtl:
        pieces.reverse()
    for txt, f in pieces:
        if not txt:
            continue
        sh.draw_line(draw, x, top, txt, f, line_height, para_rtl, stroke=stroke)
        x += sh.measure(txt)


def draw_block(draw, fitted: Fitted, *, x: float, y: float, w: float, h: float, fill,
               align: str = "left", valign: str = "top", direction: str = "auto",
               stroke: int = 0, highlight: Optional[tuple[str, object]] = None) -> tuple[float, float, float, float]:
    """Draw fitted lines inside the box; returns the ink box (x0, y0, x1, y1).
    ``highlight=(phrase, fill)`` draws that exact substring of the text in another
    colour — wrap-aware, so a phrase that breaks across two lines is still lit."""
    sh = fitted.shaper
    if sh is None or not fitted.lines:
        return (x, y, x, y)
    lh = sh.line_px(fitted.line_height)
    total = lh * len(fitted.lines)
    top = y if valign == "top" else (y + (h - total) / 2 if valign == "middle" else y + h - total)
    segs = locate(fitted.lines, fitted.text, highlight[0]) if highlight else {}
    x0, x1 = x + w, x
    for i, line in enumerate(fitted.lines):
        para_rtl = (direction == "rtl") or (direction == "auto" and fonts.text_direction(line) == "rtl")
        lw = sh.measure(line)
        lx = x + (w - lw) / 2 if align == "center" else (x + w - lw if align == "right" else x)
        if i in segs:
            _draw_pieces(sh, draw, lx, top + i * lh, line, segs[i], fill, highlight[1], fitted.line_height,
                         para_rtl, stroke)
        else:
            sh.draw_line(draw, lx, top + i * lh, line, fill, fitted.line_height, para_rtl, stroke=stroke)
        x0, x1 = min(x0, lx), max(x1, lx + lw)
    return (x0, top, x1, top + total)
