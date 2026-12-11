"""Bundled fonts, per-script fallback chains and glyph coverage.

Every family a creative can name resolves to real font files in
``adpilot/assets/fonts/`` (all SIL OFL 1.1, see ``licenses/``). A string is split into
*runs*: each character is drawn with the first font in its chain whose ``cmap``
actually contains it, so Greek, Cyrillic, Arabic, Hebrew, Devanagari, Thai, Chinese
and Japanese never come out as ``.notdef`` boxes.

Chain for a character = requested family (if it covers the character) -> the Noto
font for the character's script -> Noto Sans -> Inter. Fallbacks are bundled fonts
only (never OS fonts), so a creative renders identically on every machine. A brand's
own Google Fonts family is downloaded once, when a concept is built, and registered
(``webfonts.py``); rendering only reads the font cache, never the network. The
coverage test reads the font's own ``cmap`` table (format 4 / 12), parsed here in pure
Python once per file and cached, so no extra dependency is needed.

Operators can add licensed brand fonts without a code change: drop
``<Family>-Regular.ttf`` / ``<Family>-Bold.ttf`` (or ``.otf``) into the directory named
by ``ADPILOT_FONTS_DIR``; the family becomes available under its file-name family.

Pillow objects are cached per thread (FreeType faces are not thread-safe).
"""
from __future__ import annotations

import logging
import os
import re
import struct
import threading
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

_log = logging.getLogger("adpilot.render.fonts")

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

# family key -> (regular file, bold file)
BUNDLED: dict[str, tuple[str, str]] = {
    "inter": ("Inter-Regular.otf", "Inter-SemiBold.otf"),
    "poppins": ("Poppins-Bold.ttf", "Poppins-Bold.ttf"),         # display face: bold only
    "noto sans": ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf"),
    "noto serif": ("NotoSerif-Regular.ttf", "NotoSerif-Bold.ttf"),
    "noto sans arabic": ("NotoSansArabic-Regular.ttf", "NotoSansArabic-Bold.ttf"),
    "noto sans hebrew": ("NotoSansHebrew-Regular.ttf", "NotoSansHebrew-Bold.ttf"),
    "noto sans devanagari": ("NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf"),
    "noto sans thai": ("NotoSansThai-Regular.ttf", "NotoSansThai-Bold.ttf"),
    "noto sans cjk": ("NotoSansCJKsc-Regular-subset.otf", "NotoSansCJKsc-Bold-subset.otf"),
    "noto sans kr": ("NotoSansKR-Regular-hangul.otf", "NotoSansKR-Bold-hangul.otf"),
}

# Display names offered to editors (GET /render/fonts).
FAMILIES = ["Inter", "Poppins", "Noto Sans", "Noto Serif"]

# script -> the family that covers it
SCRIPT_FAMILY = {
    "latin": "noto sans", "greek": "noto sans", "cyrillic": "noto sans",
    "arabic": "noto sans arabic", "hebrew": "noto sans hebrew",
    "devanagari": "noto sans devanagari", "thai": "noto sans thai", "cjk": "noto sans cjk",
    "hangul": "noto sans kr",
}

# A few letters per script: a font is only used for a script it covers fully, so one
# stray glyph (Poppins has Greek 'pi' as a maths symbol) never splits a Greek word.
_SAMPLES = {
    "latin": "AZaz\u00e9\u00df", "greek": "\u0391\u03a9\u03b1\u03c9\u03ad\u03cd",
    "cyrillic": "\u0410\u042f\u0430\u044f\u0451", "arabic": "\u0627\u0628\u0645\u064a",
    "hebrew": "\u05d0\u05d1\u05e9\u05ea", "devanagari": "\u0905\u0915\u0938\u093e",
    "thai": "\u0e01\u0e2a\u0e27", "cjk": "\u4e00\u4eba\u597d\u3042\u30a2",
    "hangul": "\uac00\ud55c\uae00",
}
RTL_SCRIPTS = {"arabic", "hebrew"}

_RANGES: list[tuple[int, int, str]] = sorted([
    (0x0041, 0x005A, "latin"), (0x0061, 0x007A, "latin"), (0x00C0, 0x024F, "latin"),
    (0x1E00, 0x1EFF, "latin"),
    (0x0370, 0x03FF, "greek"), (0x1F00, 0x1FFF, "greek"),
    (0x0400, 0x052F, "cyrillic"), (0x1C80, 0x1C8F, "cyrillic"), (0x2DE0, 0x2DFF, "cyrillic"),
    (0xA640, 0xA69F, "cyrillic"),
    (0x0590, 0x05FF, "hebrew"), (0xFB1D, 0xFB4F, "hebrew"),
    (0x0600, 0x06FF, "arabic"), (0x0750, 0x077F, "arabic"), (0x0870, 0x08FF, "arabic"),
    (0xFB50, 0xFDFF, "arabic"), (0xFE70, 0xFEFF, "arabic"),
    (0x0900, 0x097F, "devanagari"), (0xA8E0, 0xA8FF, "devanagari"),
    (0x0E00, 0x0E7F, "thai"),
    (0x1100, 0x11FF, "hangul"), (0x3130, 0x318F, "hangul"), (0xAC00, 0xD7AF, "hangul"),
    (0x2E80, 0x2FDF, "cjk"), (0x3000, 0x303F, "cjk"), (0x3040, 0x30FF, "cjk"),
    (0x3100, 0x312F, "cjk"), (0x31F0, 0x31FF, "cjk"), (0x3200, 0x33FF, "cjk"),
    (0x3400, 0x4DBF, "cjk"), (0x4E00, 0x9FFF, "cjk"), (0xF900, 0xFAFF, "cjk"),
    (0xFE30, 0xFE4F, "cjk"), (0xFF00, 0xFFEF, "cjk"), (0x20000, 0x2FA1F, "cjk"),
])
_STARTS = [r[0] for r in _RANGES]


def script_of(ch: str) -> str:
    """'latin' | 'greek' | ... | 'common' (digits, punctuation, spaces, symbols)."""
    import bisect

    cp = ord(ch)
    i = bisect.bisect_right(_STARTS, cp) - 1
    if i >= 0 and _RANGES[i][0] <= cp <= _RANGES[i][1]:
        return _RANGES[i][2]
    return "common"


def is_ignorable(ch: str) -> bool:
    """Default-ignorable / joiner / direction marks: never need a glyph of their own."""
    cp = ord(ch)
    return (cp in (0x00AD, 0x034F, 0x061C, 0x180E) or 0x200B <= cp <= 0x200F
            or 0x202A <= cp <= 0x202E or 0x2060 <= cp <= 0x206F or 0xFE00 <= cp <= 0xFE0F
            or 0xE0100 <= cp <= 0xE01EF or cp == 0xFEFF)


def is_emoji(ch: str) -> bool:
    cp = ord(ch)
    return (0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or 0x1F900 <= cp <= 0x1F9FF
            or cp in (0x2B50, 0x2B55, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D, 0x3297, 0x3299)
            and unicodedata.category(ch) == "So")


def text_direction(text: str) -> str:
    """'rtl' when the first strong character is Arabic/Hebrew, else 'ltr'."""
    for ch in text or "":
        s = script_of(ch)
        if s in RTL_SCRIPTS:
            return "rtl"
        if s != "common":
            return "ltr"
    return "ltr"


# --------------------------------------------------------------------------- #
# cmap coverage (pure python: sfnt 'cmap' formats 4 and 12)
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=64)
def coverage(path: str) -> frozenset:
    """Code points the font maps to a real glyph (not glyph 0 = .notdef)."""
    try:
        data = Path(path).read_bytes()
        return frozenset(_parse_cmap(data))
    except Exception as e:                          # unreadable font: covers nothing
        _log.warning("could not read cmap of %s: %s", Path(path).name, e)
        return frozenset()


def _parse_cmap(data: bytes) -> set[int]:
    u16 = lambda o: struct.unpack_from(">H", data, o)[0]      # noqa: E731
    u32 = lambda o: struct.unpack_from(">I", data, o)[0]      # noqa: E731
    i16 = lambda o: struct.unpack_from(">h", data, o)[0]      # noqa: E731
    num = u16(4)
    cmap = None
    for i in range(num):
        rec = 12 + 16 * i
        if data[rec:rec + 4] == b"cmap":
            cmap = u32(rec + 8)
            break
    if cmap is None:
        raise ValueError("no cmap table")
    subs = {}
    for i in range(u16(cmap + 2)):
        rec = cmap + 4 + 8 * i
        subs[(u16(rec), u16(rec + 2))] = cmap + u32(rec + 4)
    out: set[int] = set()
    for key in ((3, 10), (0, 6), (0, 4)):
        off = subs.get(key)
        if off is not None and u16(off) == 12:
            for g in range(u32(off + 12)):
                start, end, gid = u32(off + 16 + 12 * g), u32(off + 20 + 12 * g), u32(off + 24 + 12 * g)
                for cp in range(start, end + 1):
                    if gid + (cp - start):
                        out.add(cp)
            return out
    for key in ((3, 1), (0, 3), (0, 4), (0, 1), (0, 0)):
        off = subs.get(key)
        if off is not None and u16(off) == 4:
            seg2 = u16(off + 6)
            ends, starts = off + 14, off + 16 + seg2
            deltas, ranges = starts + seg2, starts + 2 * seg2
            for s in range(seg2 // 2):
                end, start = u16(ends + 2 * s), u16(starts + 2 * s)
                delta, ro = i16(deltas + 2 * s), u16(ranges + 2 * s)
                for cp in range(start, end + 1):
                    if cp == 0xFFFF:
                        continue
                    if ro == 0:
                        gid = (cp + delta) & 0xFFFF
                    else:
                        gpos = ranges + 2 * s + ro + 2 * (cp - start)
                        gid = u16(gpos)
                        if gid:
                            gid = (gid + delta) & 0xFFFF
                    if gid:
                        out.add(cp)
            return out
    raise ValueError("no usable cmap subtable")


# --------------------------------------------------------------------------- #
# Families and chains
# --------------------------------------------------------------------------- #
def _extra_families() -> dict[str, tuple[str, str]]:
    d = os.environ.get("ADPILOT_FONTS_DIR", "").strip()
    if not d or not Path(d).is_dir():
        return {}
    fams: dict[str, dict[str, str]] = {}
    for p in sorted(Path(d).iterdir()):
        m = re.match(r"^([A-Za-z0-9 ]{1,60}?)[-_ ]?(Regular|Bold|SemiBold|Medium|Black)?\.(ttf|otf)$", p.name)
        if not m:
            continue
        fam = m.group(1).strip().lower()
        fams.setdefault(fam, {})[(m.group(2) or "Regular").lower()] = str(p)
    out = {}
    for fam, files in fams.items():
        reg = files.get("regular") or files.get("medium") or next(iter(files.values()))
        bold = files.get("bold") or files.get("semibold") or files.get("black") or reg
        out[fam] = (reg, bold)
    return out


# families registered at runtime (brand web fonts, see webfonts.py)
_RUNTIME: dict[str, tuple[str, str]] = {}
_RUNTIME_NAMES: dict[str, str] = {}


@lru_cache(maxsize=1)
def _families() -> dict[str, tuple[str, str]]:
    fams = {k: (str(FONT_DIR / r), str(FONT_DIR / b)) for k, (r, b) in BUNDLED.items()}
    for k, v in _extra_families().items():
        fams.setdefault(k, v)
    for k, v in list(_RUNTIME.items()):
        fams.setdefault(k, v)
    return fams


def register_family(name: str, regular: str, bold: str) -> None:
    """Make a downloaded family available under ``name`` (bundled names win)."""
    key = (name or "").strip().lower()
    if not key or key in BUNDLED:
        return
    _RUNTIME_NAMES[key] = name.strip()
    if _RUNTIME.get(key) != (regular, bold):
        _RUNTIME[key] = (regular, bold)
        _families.cache_clear()
        _CHAINS.clear()


def _web_family(family: str) -> None:
    """Register a brand web font already downloaded to the font cache (e.g. before a
    restart). Never downloads: rendering makes no network request, so a font name
    typed into an editor cannot trigger outbound fetches or use up the shared download
    budget. Brand fonts are downloaded when a concept is built (pipeline.build_concept)."""
    if not family or family.strip().lower() in _families() or is_generic(family):
        return
    try:
        from . import webfonts

        webfonts.cached(family)
    except Exception:
        pass


def reset_cache() -> None:
    """Re-scan ADPILOT_FONTS_DIR (tests / after an operator adds fonts)."""
    _families.cache_clear()
    _CHAINS.clear()


def available_families() -> list[str]:
    extra = [_RUNTIME_NAMES.get(k) or k.title() for k in _families() if k not in BUNDLED]
    return FAMILIES + sorted(extra)


def family_file(family: str, bold: bool) -> Optional[str]:
    fam = _families().get((family or "").strip().lower())
    if not fam:
        return None
    path = fam[1 if bold else 0]
    return path if Path(path).is_file() else None


_CHAINS: dict[tuple[str, bool, str], tuple[str, ...]] = {}


def chain(family: str, bold: bool, script: str) -> list[str]:
    """Font files to try, in order, for a character of ``script``. Memoised: it is
    called for every character measured, and resolving it touches the file system.
    The memo is dropped whenever the family registry changes."""
    key = ((family or "").strip().lower(), bool(bold), script)
    hit = _CHAINS.get(key)
    if hit is None:
        if len(_CHAINS) > 4096:
            _CHAINS.clear()
        hit = _CHAINS[key] = tuple(_chain(family, bold, script))
    return list(hit)


def _chain(family: str, bold: bool, script: str) -> list[str]:
    out: list[str] = []
    _web_family(family)
    for fam in ((family or "").strip().lower(), SCRIPT_FAMILY.get(script, ""), "noto sans",
                "inter", "noto sans cjk", "noto sans arabic"):
        if not fam:
            continue
        p = family_file(fam, bold)
        if p and p not in out:
            out.append(p)
    # Only bundled fonts: rendering is identical on every machine (no OS fonts).
    return out


@lru_cache(maxsize=512)
def supports_script(path: str, script: str) -> bool:
    sample = _SAMPLES.get(script)
    if not sample:
        return True
    cov = coverage(path)
    return all(ord(c) in cov for c in sample)


def font_for_char(ch: str, family: str, bold: bool) -> Optional[str]:
    """The first font file in the chain that really has a glyph for ``ch`` (and, for a
    letter, supports that letter's whole script)."""
    cp = ord(ch)
    sc = script_of(ch)
    fallback = None
    for path in chain(family, bold, sc):
        if cp in coverage(path):
            if supports_script(path, sc):
                return path
            fallback = fallback or path
    return fallback


def covers(text: str, family: str = "Noto Sans", bold: bool = False) -> list[str]:
    """Characters of ``text`` that NO bundled font can draw (empty list = all good)."""
    return [ch for ch in text or "" if not (ch.isspace() or is_ignorable(ch)
                                              or font_for_char(ch, family, bold))]


# --------------------------------------------------------------------------- #
# Pillow font objects (per thread)
# --------------------------------------------------------------------------- #
_local = threading.local()


def raqm_available() -> bool:
    try:
        from PIL import features

        return bool(features.check("raqm"))
    except Exception:
        return False


def pil_font(path: Optional[str], size: int):
    """A cached Pillow font for ``path`` at ``size`` (RAQM layout when available)."""
    from PIL import ImageFont

    size = max(4, min(1000, int(size)))
    cache = getattr(_local, "fonts", None)
    if cache is None:
        cache = _local.fonts = {}
    key = (path, size)
    f = cache.get(key)
    if f is None:
        if len(cache) > 256:
            cache.clear()
        try:
            engine = ImageFont.Layout.RAQM if raqm_available() else ImageFont.Layout.BASIC
            f = ImageFont.truetype(path, size, layout_engine=engine) if path else ImageFont.load_default(size)
        except Exception:
            f = ImageFont.load_default(size)
        cache[key] = f
    return f


@dataclass(frozen=True)
class Run:
    text: str
    path: Optional[str]
    rtl: Optional[bool]          # None: only neutral characters (direction from context)


def runs(text: str, family: str, bold: bool) -> list[Run]:
    """Split ``text`` into runs that one font can draw. Neutral characters (spaces,
    digits, punctuation, combining marks, joiners) stay in the current run when its font
    covers them, so a run only switches font where the script really changes."""
    out: list[tuple[list[str], Optional[str], Optional[bool]]] = []
    for ch in text or "":
        sc = script_of(ch)
        strong = sc not in ("common",)
        if out:
            buf, path, rtl = out[-1]
            joinable = (is_ignorable(ch) or unicodedata.category(ch).startswith("M")
                        or (not strong and path and ord(ch) in coverage(path)))
            same_dir = rtl is None or rtl == (sc in RTL_SCRIPTS)
            if joinable or (strong and path and same_dir and font_for_char(ch, family, bold) == path):
                buf.append(ch)
                if rtl is None and strong:
                    out[-1] = (buf, path, sc in RTL_SCRIPTS)
                continue
        path = font_for_char(ch, family, bold)
        out.append(([ch], path, (sc in RTL_SCRIPTS) if strong else None))
    return [Run("".join(b), p, r) for b, p, r in out]


# --------------------------------------------------------------------------- #
# Brand fonts -> bundled families
# --------------------------------------------------------------------------- #
_GENERIC = {"sans-serif", "serif", "monospace", "cursive", "fantasy", "system-ui", "inherit", "initial",
            "-apple-system", "blinkmacsystemfont", "ui-sans-serif", "ui-serif", "arial", "helvetica",
            "helvetica neue", "segoe ui", "roboto", "sans", "var", "unset"}
_SERIF = re.compile(r"\bserif\b(?<!sans.serif)|playfair|merriweather|lora|georgia|times|garamond|baskerville|"
                    r"cormorant|crimson|bodoni|didot|prata|abril|libre caslon|caslon|cardo|"
                    r"spectral|fraunces|dm serif|source serif|pt serif|roboto slab|slab|"
                    r"zilla|domine|literata|newsreader|cinzel|marcellus", re.I)
_DISPLAY = re.compile(r"poppins|montserrat|futura|raleway|nunito|quicksand|josefin|gotham|avenir|"
                      r"manrope|outfit|sora|urbanist|lexend|jost|dm sans|jakarta|figtree|"
                      r"league spartan|space grotesk|syne|archivo|kanit|rubik|work sans|"
                      r"oswald|bebas|anton|barlow", re.I)


def is_generic(name: str) -> bool:
    n = (name or "").strip().strip("'\"").lower()
    return not n or n in _GENERIC or n.startswith("var(")


def brand_families(fonts: Optional[list[str]]) -> tuple[str, str]:
    """(headline family, body family) for a brand's declared web fonts.

    An exact match to an available family wins; otherwise the declared font is mapped
    to the closest bundled style (serif -> Noto Serif, geometric/display sans ->
    Poppins for headlines). Default: Poppins headlines, Inter body."""
    fams = _families()
    names = [str(f).strip().strip("'\"") for f in (fonts or []) if f and str(f).strip()]
    names = [n for n in names if n.lower() not in _GENERIC and not n.lower().startswith("var(")]
    exact = [n for n in names if n.lower() in fams and not n.lower().startswith("noto sans ")]
    if exact:
        head = exact[0].title() if exact[0].lower() in BUNDLED else exact[0]
        body = exact[1] if len(exact) > 1 else head
        if body.lower() == "poppins":
            body = "Inter"
        return head, body
    for n in names:
        if _SERIF.search(n):
            return "Noto Serif", "Noto Serif" if len(names) == 1 or _SERIF.search(names[-1]) else "Inter"
    for n in names:
        if _DISPLAY.search(n):
            return "Poppins", "Inter"
    return "Poppins", "Inter"
