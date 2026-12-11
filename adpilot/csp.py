"""Content-Security-Policy with per-response script nonces (SEC2-20).

Pages served from ``adpilot/api/*.html`` get a fresh nonce on every response: each
``<script>`` tag is stamped with it and the policy allows only ``'self'`` and that
nonce — no ``'unsafe-inline'``, and ``script-src-attr 'none'`` so inline event
handlers and ``javascript:`` URLs are refused by the browser.

Pages that still use inline handlers (the studio and the admin console) keep the
compatible policy as the enforced header and carry the strict one as
``Content-Security-Policy-Report-Only``, so violations show up in the browser
console while the handlers are moved to ``addEventListener``. Flip a page to strict
by adding it to ``STRICT_PAGES`` (or set ``ADPILOT_CSP_STRICT_ALL=1``) once its
inline handlers are gone — ``tests/test_ops_csp.py`` fails if a strict page has any.
"""
from __future__ import annotations

import os
import re
import secrets

_BASE = (
    "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
    "form-action 'self'; img-src 'self' data: blob: https:; media-src 'self' blob: https:; "
    "font-src 'self' https://fonts.gstatic.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; connect-src 'self'"
)
# the policy every non-page response and the legacy pages get (unchanged behaviour)
COMPAT = _BASE + "; script-src 'self' 'unsafe-inline'"

STRICT_PAGES = {"landing.html", "docs.html", "help.html"}

_SCRIPT_TAG = re.compile(r"<script(?![^>]*\bnonce=)", re.IGNORECASE)


def new_nonce() -> str:
    return secrets.token_urlsafe(18)


def strict(nonce: str) -> str:
    return _BASE + f"; script-src 'self' 'nonce-{nonce}'; script-src-attr 'none'"


def stamp(html: str, nonce: str) -> str:
    """Add ``nonce="…"`` to every <script> tag that has none."""
    return _SCRIPT_TAG.sub(f'<script nonce="{nonce}"', html)


def is_strict(page_name: str) -> bool:
    if os.environ.get("ADPILOT_CSP_STRICT_ALL", "").strip().lower() in ("1", "true", "yes"):
        return True
    return page_name in STRICT_PAGES


def headers_for(page_name: str, nonce: str) -> dict:
    if is_strict(page_name):
        return {"Content-Security-Policy": strict(nonce)}
    return {"Content-Security-Policy": COMPAT, "Content-Security-Policy-Report-Only": strict(nonce)}


def page_response(html: str, page_name: str):
    """An HTMLResponse with nonce-stamped scripts and the page's policy headers."""
    from fastapi.responses import HTMLResponse

    n = new_nonce()
    return HTMLResponse(stamp(html, n), headers={**headers_for(page_name, n), "Cache-Control": "no-cache"})
