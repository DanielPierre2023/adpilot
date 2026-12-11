"""Static assets and the studio extension bundle.

* ``GET /static/{path}`` — files under ``adpilot/api/static/``. Only known extensions
  are served (explicit MIME map; anything else is 404), dot-files and any path that
  leaves the directory (``..``, absolute, backslashes, NUL, symlinks out) are 404.
  ``Cache-Control: public, max-age=3600`` plus an ETag.
* ``GET /app/extensions.js`` — every ``static/ext/*.js`` file, in file-name order,
  each wrapped in its own function scope and try/catch (a broken extension logs to
  the console and cannot stop the others or the studio). Served with an ETag and
  ``Cache-Control: no-cache`` (revalidated on every load, 304 when unchanged).

Both are public paths: the studio page itself is public and gates content through
/auth/me; nothing here is account data.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import Depends, HTTPException, Request
from fastapi.responses import Response

from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["static"])
register_public_path("/static/")
register_public_path("/app/extensions.js")

STATIC_DIR = (Path(__file__).parent / "static").resolve()
EXT_DIR = STATIC_DIR / "ext"
MIME = {
    ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
    ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon",
    ".woff2": "font/woff2", ".woff": "font/woff", ".txt": "text/plain; charset=utf-8",
}
_SEG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_EXT_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\.js$")


def _etag(body: bytes) -> str:
    return '"' + hashlib.sha256(body).hexdigest()[:32] + '"'


def _respond(request: Request, body: bytes, media_type: str, cache: str) -> Response:
    tag = _etag(body)
    headers = {"Cache-Control": cache, "ETag": tag, "X-Content-Type-Options": "nosniff"}
    if (request.headers.get("if-none-match") or "").strip() == tag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type=media_type, headers=headers)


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


@router.get("/static/{rel:path}")
def static_file(rel: str, request: Request, _u=Depends(optional_user)):
    p = resolve_static(rel)
    if p is None:
        raise HTTPException(404, "not found")
    return _respond(request, p.read_bytes(), MIME[p.suffix.lower()], "public, max-age=3600")


def build_extensions_bundle() -> bytes:
    out = ["/* AdPilot studio extensions — generated from adpilot/api/static/ext/*.js */\n"]
    if EXT_DIR.is_dir():
        for f in sorted(EXT_DIR.iterdir(), key=lambda x: x.name):
            if not _EXT_NAME.match(f.name) or not f.is_file():
                continue
            try:
                f.resolve().relative_to(EXT_DIR.resolve())
            except ValueError:
                continue
            src = f.read_text(encoding="utf-8")
            name = f.name.replace("*/", "")
            out.append(f"\n/* --- ext/{name} --- */\n;(function(){{\ntry{{\n{src}\n}}catch(e){{"
                       f"console.error('[AdPilot ext] {name} failed', e);}}\n}})();\n")
    return "".join(out).encode("utf-8")


@router.get("/app/extensions.js")
def extensions_js(request: Request, _u=Depends(optional_user)):
    return _respond(request, build_extensions_bundle(), "text/javascript; charset=utf-8", "no-cache")
