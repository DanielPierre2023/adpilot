"""Content-Security-Policy: no ``'unsafe-inline'`` for scripts anywhere (SEC2-20).

Every HTML page the app renders from ``adpilot/api/*.html`` gets a fresh nonce on
each response: every ``<script>`` tag is stamped with it and the enforced policy
allows only ``'self'`` and that nonce, with ``script-src-attr 'none'`` so inline
event handlers (``onclick=`` ...) and ``javascript:`` URLs are refused by the
browser. The pages wire their events with ``addEventListener`` / delegation on
``data-*`` attributes instead.

Every other response (JSON, static files, the review portal, the legal pages, the
data-deletion status page) gets :data:`DEFAULT`, which allows external scripts from
``'self'`` only — no inline script at all. A page that needs inline script must be
served through :func:`page_response`.

``style-src`` keeps ``'unsafe-inline'``: the studio and the generated markup set
hundreds of ``style=""`` attributes (layout of rendered creatives, progress bars,
colour swatches), and moving them all to classes is impractical. Inline style
cannot execute script, so this is a styling-injection residual, not a script one.

``tests/test_csp_pages.py`` loads every served page, parses its policy and checks
that each inline script is authorised by the nonce (or a hash) and that no inline
handler remains.
"""
from __future__ import annotations

import base64
import hashlib
import re
import secrets

_BASE = (
    "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
    "form-action 'self'; img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
    "font-src 'self'; "              # fonts are self-hosted (/static/fonts)
    "style-src 'self' 'unsafe-inline'; connect-src 'self'"
)
# every non-page response: external same-origin scripts only, no inline script or handler
DEFAULT = _BASE + "; script-src 'self'; script-src-attr 'none'"

_SCRIPT_TAG = re.compile(r"<script(?![^>]*\bnonce=)", re.IGNORECASE)
_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)


def new_nonce() -> str:
    return secrets.token_urlsafe(18)


def strict(nonce: str) -> str:
    return _BASE + f"; script-src 'self' 'nonce-{nonce}'; script-src-attr 'none'"


def stamp(html: str, nonce: str) -> str:
    """Add ``nonce="…"`` to every <script> tag that has none."""
    return _SCRIPT_TAG.sub(f'<script nonce="{nonce}"', html)


def script_hash(body: str) -> str:
    """The CSP source expression (``'sha256-…'``) that allows an inline script body."""
    digest = hashlib.sha256(body.encode("utf-8")).digest()
    return "'sha256-" + base64.b64encode(digest).decode("ascii") + "'"


def inline_script_hashes(html: str) -> list[str]:
    """The hash source of every inline ``<script>`` in ``html`` (for checks and audits)."""
    return [script_hash(m.group(1)) for m in _INLINE_SCRIPT.finditer(html)]


def headers_for(page_name: str, nonce: str) -> dict:
    """The policy headers for a rendered page (every page gets the strict policy)."""
    return {"Content-Security-Policy": strict(nonce)}


def page_response(html: str, page_name: str):
    """An HTMLResponse with nonce-stamped scripts, versioned ``/static`` asset URLs
    (``adpilot/assets.py``) and the page's policy headers."""
    from fastapi.responses import HTMLResponse

    from . import assets

    n = new_nonce()
    html = assets.stamp(html)     # /static/*.css|js -> ?v=<content hash> (cache busting)
    return HTMLResponse(stamp(html, n), headers={**headers_for(page_name, n), "Cache-Control": "no-cache"})
