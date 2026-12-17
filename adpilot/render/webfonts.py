"""Brand web fonts from Google Fonts (ENG-20).

The site extractor records the font families a brand's site declares
(``BrandProfile.fonts``). When one of them is a Google Fonts family, the renderer
downloads its Regular (400) and Bold (700) TrueType files once and registers them
as an available family, so headlines and body copy use the brand's real typeface.
Every Google Fonts family is published under an open licence (SIL OFL 1.1, Apache
2.0 or the Ubuntu Font Licence) that permits embedding in rendered images.

Characters the brand font lacks (Greek in a Latin-only display face, Arabic, CJK...)
still fall back per character to the bundled Noto chain in ``fonts.py``.

Safety and cost:

* Only two fixed hosts are contacted: ``fonts.googleapis.com`` for the CSS and
  ``fonts.gstatic.com`` for the files, both through :mod:`adpilot.netguard`. The
  family name is validated (letters, digits, spaces; 60 chars) and URL-encoded.
* Files are size-capped, must start with a TrueType/OpenType signature and must load
  in FreeType before they are cached.
* Misses are remembered for six hours and attempts are capped per hour, so a font
  name typed into an editor cannot turn into a stream of outbound requests.

Files are cached in ``ADPILOT_FONT_CACHE`` (default ``<data dir>/fonts``) and
re-registered from disk after a restart. ``ADPILOT_WEBFONTS=0`` turns downloads off
(they are also off under pytest unless the variable is set to ``1``).
"""
from __future__ import annotations

import io
import logging
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import quote_plus, urlparse

_log = logging.getLogger("adpilot.render.webfonts")

CSS_URL = "https://fonts.googleapis.com/css2"
FONT_HOST = "fonts.gstatic.com"
MAX_CSS_BYTES = 64 * 1024
MAX_FONT_BYTES = 8 * 1024 * 1024
MISS_TTL = 6 * 3600
HOURLY_ATTEMPTS = 60
_UA = "AdPilotRenderer/1.0"          # a non-browser UA: Google serves plain TrueType

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ]{0,59}$")
_FACE = re.compile(r"@font-face\s*{([^}]*)}", re.S)
_WEIGHT = re.compile(r"font-weight:\s*(\d{3})")
_STYLE = re.compile(r"font-style:\s*(\w+)")
_SRC = re.compile(r"src:\s*url\((https://[^)\s'\"]+)\)")
_MAGIC = (b"\x00\x01\x00\x00", b"true", b"OTTO")

_lock = threading.Lock()
_missed: dict[str, float] = {}
_attempts: deque = deque()


def enabled() -> bool:
    v = os.environ.get("ADPILOT_WEBFONTS", "").strip().lower()
    if v in ("0", "false", "no", "off"):
        return False
    if v in ("1", "true", "yes", "on"):
        return True
    return "PYTEST_CURRENT_TEST" not in os.environ


def cache_dir() -> Path:
    d = os.environ.get("ADPILOT_FONT_CACHE", "").strip()
    if d:
        return Path(d)
    try:
        from ..config import get_settings

        return Path(get_settings().data_dir) / "fonts"
    except Exception:
        return Path("data") / "fonts"


def valid_name(name: str) -> bool:
    return bool(_NAME.match((name or "").strip()))


def _slug(name: str) -> str:
    return re.sub(r"\s+", "-", name.strip().lower())


def _paths(name: str) -> tuple[Path, Path]:
    d = cache_dir()
    s = _slug(name)
    return d / f"{s}-regular.ttf", d / f"{s}-bold.ttf"


def _register(name: str, reg: Path, bold: Path) -> tuple[str, str]:
    from . import fonts

    b = bold if bold.is_file() else reg
    fonts.register_family(name, str(reg), str(b))
    return str(reg), str(b)


def cached(name: str) -> Optional[tuple[str, str]]:
    """Register and return a family already downloaded (e.g. before a restart)."""
    if not valid_name(name):
        return None
    reg, bold = _paths(name)
    if reg.is_file():
        return _register(name.strip(), reg, bold)
    return None


def _budget_ok() -> bool:
    now = time.time()
    with _lock:
        while _attempts and now - _attempts[0] > 3600:
            _attempts.popleft()
        if len(_attempts) >= HOURLY_ATTEMPTS:
            return False
        _attempts.append(now)
        return True


def _miss(key: str) -> None:
    with _lock:
        _missed[key] = time.time() + MISS_TTL


def _read(resp, limit: int) -> Optional[bytes]:
    """The whole body of a netguard response (``safe_get`` returns it bounded, there
    is no stream), or None when it is larger than ``limit``."""
    try:
        data = resp.content
    except Exception:
        return None
    if not isinstance(data, (bytes, bytearray)):
        return None
    return bytes(data) if len(data) <= limit else None


def _css(family: str, weights: str) -> Optional[str]:
    from ..netguard import safe_get

    q = quote_plus(family) + (f":wght@{weights}" if weights else "")
    r = safe_get(f"{CSS_URL}?family={q}", headers={"User-Agent": _UA, "Accept": "text/css"},
                 timeout=8, max_bytes=MAX_CSS_BYTES + 1)
    try:
        if r.status_code != 200:
            return None
        data = _read(r, MAX_CSS_BYTES)
        return data.decode("utf-8", "replace") if data else None
    finally:
        _close(r)


def parse_css(css: str) -> dict[int, str]:
    """weight -> TrueType URL for the normal-style faces in a Google Fonts CSS file."""
    out: dict[int, str] = {}
    for block in _FACE.findall(css or ""):
        style = _STYLE.search(block)
        if style and style.group(1).lower() != "normal":
            continue
        w, src = _WEIGHT.search(block), _SRC.search(block)
        if not (w and src):
            continue
        u = urlparse(src.group(1))
        if u.scheme != "https" or u.hostname != FONT_HOST:
            continue
        out.setdefault(int(w.group(1)), src.group(1))
    return out


def _download(url: str) -> Optional[bytes]:
    from ..netguard import safe_get

    u = urlparse(url)
    if u.scheme != "https" or u.hostname != FONT_HOST:
        return None
    r = safe_get(url, headers={"User-Agent": _UA}, timeout=10, max_redirects=0, max_bytes=MAX_FONT_BYTES + 1)
    try:
        if r.status_code != 200:
            return None
        data = _read(r, MAX_FONT_BYTES)
    finally:
        _close(r)
    if not data or not data.startswith(_MAGIC):
        return None
    try:
        from PIL import ImageFont

        ImageFont.truetype(io.BytesIO(data), 24)
    except Exception:
        return None
    return data


def _close(r) -> None:
    try:
        r.close()
    except Exception:
        pass


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def ensure_family(name: str) -> Optional[tuple[str, str]]:
    """(regular, bold) file paths for a Google Fonts family, downloading it once.

    Returns None for an invalid or unknown name, when downloads are off, or when the
    family cannot be fetched (the caller falls back to the bundled families)."""
    name = (name or "").strip()
    if not valid_name(name):
        return None
    hit = cached(name)
    if hit:
        return hit
    key = name.lower()
    with _lock:
        if _missed.get(key, 0) > time.time():
            return None
    if not enabled() or not _budget_ok():
        return None
    try:
        faces: dict[int, str] = {}
        tried = []
        for fam in dict.fromkeys([name, name.title()]):
            for weights in ("400;700", ""):
                tried.append((fam, weights))
                css = _css(fam, weights)
                faces = parse_css(css) if css else {}
                if faces:
                    break
            if faces:
                break
        if not faces:
            _miss(key)
            return None
        reg_w = min(faces, key=lambda w: abs(w - 400))
        bold_w = min(faces, key=lambda w: (abs(w - 700), -w))
        reg = _download(faces[reg_w])
        if not reg:
            _miss(key)
            return None
        rp, bp = _paths(name)
        _write(rp, reg)
        if bold_w != reg_w and bold_w >= 600:
            bold = _download(faces[bold_w])
            if bold:
                _write(bp, bold)
        _log.info("brand font %r cached (weights %s)", name, sorted(faces))
        return _register(name, rp, bp)
    except Exception as e:                       # network, disk: fall back quietly
        _log.warning("brand font %r unavailable: %s", name, type(e).__name__)
        _miss(key)
        return None


def ensure_families(names: Optional[Iterable[str]], limit: int = 3) -> list[str]:
    """Download the first ``limit`` declared families that are not already available.
    Returns the names that are available afterwards (bundled or downloaded)."""
    from . import fonts

    out: list[str] = []
    seen = 0
    for raw in names or []:
        n = str(raw or "").strip().strip("'\"")
        if not valid_name(n) or fonts.is_generic(n):
            continue
        if fonts.family_file(n, False):
            out.append(n)
            continue
        if seen >= limit:
            break
        seen += 1
        if ensure_family(n):
            out.append(n)
    return out


def reset() -> None:
    """Forget misses and the hourly budget (tests)."""
    with _lock:
        _missed.clear()
        _attempts.clear()
