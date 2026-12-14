"""Content-hash versions of the static assets the pages load (cache busting).

Every CSS / JS file a page loads from ``adpilot/api/static/`` is referenced as
``/static/<path>?v=<hash>``, where ``<hash>`` is the first 16 hex digits of the SHA-256
of the file's bytes. ``adpilot/api/routes_static.py`` answers a request that carries the
CURRENT hash with ``Cache-Control: public, max-age=31536000, immutable`` (the browser and
the Cloudflare edge keep it for a year and never revalidate); any other request (no
``?v=``, or an old hash) gets ``no-cache`` plus an ETag. A deploy that changes a file
changes its URL, so a browser can never combine a new page with an old stylesheet.

* :func:`read` — bytes, version and ETag of a file, computed once per process and
  recomputed only when the file's size or mtime changes (cheap ``stat``),
* :func:`resolve_static` — the safe path check for ``/static/<rel>`` (no ``..``, no
  absolute paths, no dot-files, only known extensions),
* :func:`stamp` — adds ``?v=`` to every ``href="/static/….css|js"`` / ``src=…`` in a
  served page (``adpilot/csp.py`` runs it on every page it renders),
* :func:`asset_map` — ``{"/static/x.css": "<hash>", …}`` for the stylesheets the studio
  extensions inject at run time (embedded in ``/app`` as ``#apAssets``; read by
  ``AdPilot.cssHref``).

Nothing here is user-specific: only files shipped with the app are versioned.
"""
from __future__ import annotations

import hashlib
import re
import threading
from pathlib import Path

STATIC_DIR = (Path(__file__).parent / "api" / "static").resolve()
MIME = {
    ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
    ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon",
    ".woff2": "font/woff2", ".woff": "font/woff", ".txt": "text/plain; charset=utf-8",
}
VERSION_LEN = 16
_SEG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_VERSION = re.compile(r"^[0-9a-f]{%d}$" % VERSION_LEN)
_KEEP_BODY = 1 << 20          # keep files up to 1 MB in memory; larger ones are re-read
_cache: dict[Path, tuple[tuple[int, int], bytes | None, str, str]] = {}
_lock = threading.Lock()


def digest(body: bytes) -> tuple[str, str]:
    """(version, etag) of some bytes."""
    h = hashlib.sha256(body).hexdigest()
    return h[:VERSION_LEN], '"' + h[:32] + '"'


def is_version(v: str | None) -> bool:
    return bool(v) and bool(_VERSION.match(v or ""))


def resolve_static(rel: str) -> Path | None:
    """The file for ``rel`` inside STATIC_DIR, or None (unsafe / missing / unknown type)."""
    if not rel or "\x00" in rel or "\\" in rel or rel.startswith("/"):
        return None
    parts = rel.split("/")
    if any(not _SEG.match(p) or p in (".", "..") for p in parts):
        return None
    p = (STATIC_DIR / Path(*parts)).resolve()
    try:
        p.relative_to(STATIC_DIR)
    except ValueError:
        return None
    if p.suffix.lower() not in MIME or not p.is_file():
        return None
    return p


def read(p: Path) -> tuple[bytes, str, str]:
    """(body, version, etag) of a resolved static file."""
    st = p.stat()
    sig = (st.st_mtime_ns, st.st_size)
    hit = _cache.get(p)
    if hit and hit[0] == sig:
        body = hit[1] if hit[1] is not None else p.read_bytes()
        return body, hit[2], hit[3]
    body = p.read_bytes()
    ver, tag = digest(body)
    with _lock:
        _cache[p] = (sig, body if len(body) <= _KEEP_BODY else None, ver, tag)
    return body, ver, tag


def version(rel: str) -> str | None:
    """The current version of ``/static/<rel>``, or None when there is no such file."""
    p = resolve_static(rel)
    if p is None:
        return None
    return read(p)[1]


def url(rel: str) -> str:
    """``/static/<rel>?v=<version>`` (unversioned when the file is missing)."""
    v = version(rel)
    return f"/static/{rel}" + (f"?v={v}" if v else "")


_REF = re.compile(r"""(\s(?:href|src)=")/static/([A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:css|js))(")""")


def stamp(html: str) -> str:
    """Add the current ``?v=`` to every ``href|src="/static/….css|.js"`` in ``html``."""
    def sub(m: re.Match) -> str:
        v = version(m.group(2))
        return m.group(0) if not v else f'{m.group(1)}/static/{m.group(2)}?v={v}{m.group(3)}'
    return _REF.sub(sub, html)


HELP_PICTURES = (".png", ".svg", ".webp", ".jpg", ".jpeg", ".gif")


def asset_map() -> dict[str, str]:
    """Version of every file a studio extension loads by URL: the stylesheets it may
    inject (``static/*.css``, ``static/ext/*.css``, the font faces
    ``static/fonts/fonts.css``) and the Help pictures (``static/help/*`` and
    ``static/help/<lang>/*``), which are replaced in place when a screen changes, so
    they need a versioned URL instead of the 30-day cache of an unversioned picture."""
    out: dict[str, str] = {}
    for folder, prefix in ((STATIC_DIR, ""), (STATIC_DIR / "ext", "ext/"), (STATIC_DIR / "fonts", "fonts/")):
        if not folder.is_dir():
            continue
        for f in sorted(folder.glob("*.css")):
            v = version(prefix + f.name)
            if v:
                out["/static/" + prefix + f.name] = v
    help_dir = STATIC_DIR / "help"
    if help_dir.is_dir():
        for f in sorted(help_dir.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in HELP_PICTURES:
                continue
            rel = f.relative_to(STATIC_DIR).as_posix()
            if rel.count("/") > 2:                  # help/<name> or help/<lang>/<name> only
                continue
            v = version(rel)
            if v:
                out["/static/" + rel] = v
    return out
