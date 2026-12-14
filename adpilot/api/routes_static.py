"""Static assets, the studio extension bundle, and how each is cached.

* ``GET /static/{path}`` — files under ``adpilot/api/static/``. Only known extensions
  are served (explicit MIME map; anything else is 404), dot-files and any path that
  leaves the directory (``..``, absolute, backslashes, NUL, symlinks out) are 404.
* ``GET /app/extensions.js`` — every ``static/ext/*.js`` file, in file-name order,
  each wrapped in its own function scope and try/catch (a broken extension logs to
  the console and cannot stop the others or the studio).
* ``GET /app/studio.css`` and ``/app/studio.js`` — the studio page's big inline
  ``<style>`` and ``<script>`` blocks, split out of ``studio.html`` at serve time
  (``adpilot/api/studio_page.py``).

Asset versioning (``adpilot/assets.py``): every page references these files with a
content hash, ``?v=<first 16 hex of SHA-256 of the bytes>`` (computed once per process,
recomputed only when a file's size or mtime changes). The cache headers:

* the request carries the CURRENT ``?v=`` → ``public, max-age=31536000, immutable``
  (browsers and the Cloudflare edge cache keep it for a year and never revalidate;
  a deploy that changes the file changes its URL),
* no ``?v=`` or an old one → ``no-cache`` plus an ETag (revalidated, 304 when unchanged),
  so a stale page can never pin an old file for long,
* fonts (``.woff2``/``.woff``) → ``public, max-age=31536000`` and images →
  ``public, max-age=2592000`` (30 days): they get a new file name when they change.
  The Help pictures are replaced in place, so the studio loads them with their ``?v=``
  (``assets.asset_map`` → ``AdPilot.assetHref``) and gets the immutable header.

Every response carries an ETag (``If-None-Match`` → 304). These are public paths: the
studio page itself is public and gates content through /auth/me; nothing here is
account data, so nothing user-specific is ever cached as immutable.
"""
from __future__ import annotations

import re

from fastapi import Depends, HTTPException, Request
from fastapi.responses import Response

from .. import assets
from ..assets import MIME, STATIC_DIR, resolve_static  # noqa: F401  (re-exported)
from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["static"])
register_public_path("/static/")
register_public_path("/app/extensions.js")
register_public_path("/app/studio.js")
register_public_path("/app/studio.css")

EXT_DIR = STATIC_DIR / "ext"
_EXT_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\.js$")
IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"
FONT_CACHE = "public, max-age=31536000"
IMAGE_CACHE = "public, max-age=2592000"
_FONTS = {".woff2", ".woff"}
_IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico"}


def _etag(body: bytes) -> str:
    return assets.digest(body)[1]


def cache_control(request: Request, version: str, fallback: str = REVALIDATE) -> str:
    """Immutable for a request that names the current version, ``fallback`` otherwise."""
    return IMMUTABLE if request.query_params.get("v") == version else fallback


def respond(request: Request, body: bytes, media_type: str, cache: str, tag: str | None = None) -> Response:
    tag = tag or _etag(body)
    headers = {"Cache-Control": cache, "ETag": tag, "X-Content-Type-Options": "nosniff"}
    if (request.headers.get("if-none-match") or "").strip() == tag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type=media_type, headers=headers)


_respond = respond   # the old private name


@router.get("/static/{rel:path}")
def static_file(rel: str, request: Request, _u=Depends(optional_user)):
    p = resolve_static(rel)
    if p is None:
        raise HTTPException(404, "not found")
    body, ver, tag = assets.read(p)
    suf = p.suffix.lower()
    fallback = FONT_CACHE if suf in _FONTS else IMAGE_CACHE if suf in _IMAGES else REVALIDATE
    return respond(request, body, MIME[suf], cache_control(request, ver, fallback), tag)


_bundle: dict = {}


def _ext_files() -> list:
    if not EXT_DIR.is_dir():
        return []
    out = []
    for f in sorted(EXT_DIR.iterdir(), key=lambda x: x.name):
        if not _EXT_NAME.match(f.name) or not f.is_file():
            continue
        try:
            f.resolve().relative_to(EXT_DIR.resolve())
        except ValueError:
            continue
        out.append(f)
    return out


def extensions_bundle() -> tuple[bytes, str, str]:
    """(bundle, version, etag), rebuilt only when an ext file is added, removed or changed."""
    files = _ext_files()
    sig = (str(EXT_DIR), tuple((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in files))
    if _bundle.get("sig") != sig:
        body = build_extensions_bundle(files)
        ver, tag = assets.digest(body)
        _bundle.update(sig=sig, value=(body, ver, tag))
    return _bundle["value"]


def extensions_version() -> str:
    return extensions_bundle()[1]


def build_extensions_bundle(files: list | None = None) -> bytes:
    out = ["/* AdPilot studio extensions — generated from adpilot/api/static/ext/*.js */\n"]
    for f in (_ext_files() if files is None else files):
        src = f.read_text(encoding="utf-8")
        name = f.name.replace("*/", "")
        out.append(f"\n/* --- ext/{name} --- */\n;(function(){{\ntry{{\n{src}\n}}catch(e){{"
                   f"console.error('[AdPilot ext] {name} failed', e);}}\n}})();\n")
    return "".join(out).encode("utf-8")


@router.get("/app/extensions.js")
def extensions_js(request: Request, _u=Depends(optional_user)):
    body, ver, tag = extensions_bundle()
    return respond(request, body, "text/javascript; charset=utf-8", cache_control(request, ver), tag)


@router.get("/app/studio.css")
def studio_css(request: Request, _u=Depends(optional_user)):
    from . import studio_page

    b = studio_page.build()
    return respond(request, b["css"], "text/css; charset=utf-8", cache_control(request, b["css_v"]), b["css_tag"])


@router.get("/app/studio.js")
def studio_js(request: Request, _u=Depends(optional_user)):
    from . import studio_page

    b = studio_page.build()
    return respond(request, b["js"], "text/javascript; charset=utf-8", cache_control(request, b["js_v"]),
                   b["js_tag"])
