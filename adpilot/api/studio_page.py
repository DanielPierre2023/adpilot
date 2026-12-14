"""The studio page (``GET /app``), served fast.

``studio.html`` stays the one source file (authored and tested as a whole). At serve
time, once per process (rebuilt only when the file changes), it is split:

* the big inline ``<style>`` becomes ``/app/studio.css?v=<hash>`` and the big inline
  ``<script>`` becomes ``/app/studio.js?v=<hash>``, a classic blocking script at the
  same place in the body, so the order and semantics of every script are unchanged
  (studio.js, then /app/extensions.js, both before DOMContentLoaded). Small inline
  pieces stay inline with the response's CSP nonce: the pre-paint theme script (no
  flash of the wrong theme) and the JSON data blocks below.
* ``<head>`` gets ``<link rel="preload">`` for studio.js, the extension bundle (both
  load at the end of the body) and the latin font files, after the stylesheets (a
  classic script waits for every stylesheet before it, so CSS goes first).
* ``#apAssets`` (``application/json``): the current version of every stylesheet an
  extension may inject; ``AdPilot.cssHref(path)`` appends it.

Per response (cheap string work): the CSP nonce, the asset versions, and, when the
request carries a valid session, the **boot payload** ``#apBoot``
(``{"me": <what /auth/me returns>, "brands": <what /brands returns>}``) so the studio
starts without those two round trips. That data belongs to the requesting user only
and holds nothing /auth/me does not already return to them; it is JSON-escaped so
``</script>`` or ``<!--`` in a brand name cannot end the block. A response with boot
data is ``Cache-Control: no-store, private``; every /app response has ``Vary: Cookie``.

``/app/studio.css`` and ``/app/studio.js`` are answered by ``routes_static`` with its
immutable / revalidate rules (see its docstring).
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse

from .. import assets
from . import routes_static

_log = logging.getLogger("adpilot.studio_page")

STUDIO_HTML = Path(__file__).parent / "studio.html"
SPLIT_MIN = 4096                       # inline blocks larger than this move to a file
PRELOAD_FONTS = ("archivo-latin-wght-normal.woff2", "hanken-grotesk-latin-wght-normal.woff2",
                 "space-mono-latin-400-normal.woff2", "space-mono-latin-700-normal.woff2")
_STYLE = re.compile(r"<style>(.*?)</style>\s*", re.DOTALL)
_SCRIPT = re.compile(r"<script>(.*?)</script>", re.DOTALL)   # inline, no attributes
_HEAD_END = "</head>"
_built: dict = {}


def _split(html: str) -> dict:
    """Move the large inline <style> / <script> blocks out (placeholders left behind)."""
    css_parts: list[str] = []

    def take_style(m: re.Match) -> str:
        if len(m.group(1)) < SPLIT_MIN:
            return m.group(0)
        css_parts.append(m.group(1))
        return "@@STUDIO_CSS@@" if len(css_parts) == 1 else ""

    html = _STYLE.sub(take_style, html)
    big = [m for m in _SCRIPT.finditer(html) if len(m.group(1)) >= SPLIT_MIN]
    js = ""
    if len(big) == 1:                  # one big script: becomes /app/studio.js in place
        m = big[0]
        js = m.group(1)
        html = html[:m.start()] + "@@STUDIO_JS@@" + html[m.end():]
    css = "\n".join(css_parts)
    cv, ct = assets.digest(css.encode("utf-8"))
    jv, jt = assets.digest(js.encode("utf-8"))
    return {"html": html, "css": css.encode("utf-8"), "css_v": cv, "css_tag": ct,
            "js": js.encode("utf-8"), "js_v": jv, "js_tag": jt}


def build() -> dict:
    """The split studio page, rebuilt only when studio.html changes."""
    try:
        st = STUDIO_HTML.stat()
        sig = (str(STUDIO_HTML), st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    if _built.get("sig") != sig or "value" not in _built:
        try:
            html = STUDIO_HTML.read_text(encoding="utf-8")
        except Exception:
            html = "<h1>AdPilot</h1><p>Page missing.</p>"
        _built.update(sig=sig, value=_split(html))
    return _built["value"]


def json_for_html(data) -> str:
    """JSON that is safe inside <script type="application/json">: no '<', '>' or '&'
    (so no "</script>" or "<!--"), and no U+2028/U+2029."""
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)
    return (s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
             .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def brand_list(user: dict | None) -> list[dict]:
    """What GET /brands returns for ``user`` (agency members: only their clients)."""
    from .. import clients as _clients
    from ..config import load_brands

    allowed = _clients.allowed_brands(user)
    return [{"slug": b.slug, "name": b.name, "url": b.url} for b in load_brands().values()
            if allowed is None or b.slug in allowed]


def boot_payload(request: Request) -> dict | None:
    """{"me", "brands"} for a request with a valid session, else None (the studio then
    asks /auth/me itself). Any failure means no payload, never an error page."""
    from .. import accounts as _accounts
    from .. import request_ctx
    from ..auth import COOKIE_NAME, authenticate_token, is_platform_admin, role_at_least

    tok = request.cookies.get(COOKIE_NAME)
    if not tok:
        return None
    try:
        user = authenticate_token(tok)
        if not user:
            return None
        from fastapi.encoders import jsonable_encoder

        out = {"me": jsonable_encoder(user)}
        if is_platform_admin(user) or role_at_least(user.get("role"), "viewer"):
            request.state.user = user
            request_ctx.set_account(_accounts.current_account_id(user))
            out["brands"] = brand_list(user)
        return out
    except Exception as e:  # the store is down: the studio falls back to its own calls
        _log.warning("studio boot payload skipped: %s", type(e).__name__)
        return None


def _head_extra(b: dict) -> str:
    """Preloads + #apAssets, placed after the page's stylesheets: a classic script waits
    for every stylesheet before it, so studio.css must never queue behind a preload."""
    _, ext_v, _ = routes_static.extensions_bundle()
    links = []
    if b["js"]:
        links.append(f'<link rel="preload" href="/app/studio.js?v={b["js_v"]}" as="script">')
    links.append(f'<link rel="preload" href="/app/extensions.js?v={ext_v}" as="script">')
    links += [f'<link rel="preload" href="/static/fonts/{f}" as="font" type="font/woff2" crossorigin>'
              for f in PRELOAD_FONTS if assets.version("fonts/" + f)]
    links.append(f'<script type="application/json" id="apAssets">{json_for_html(assets.asset_map())}</script>')
    return "\n".join(links) + "\n"


def render(request: Request) -> tuple[str, bool]:
    """(page html without nonces, whether it embeds boot data)."""
    b = build()
    html = b["html"]
    html = html.replace("@@STUDIO_CSS@@", f'<link rel="stylesheet" href="/app/studio.css?v={b["css_v"]}">\n', 1)
    if b["js"]:
        html = html.replace("@@STUDIO_JS@@", f'<script src="/app/studio.js?v={b["js_v"]}"></script>', 1)
    html = html.replace('<script src="/app/extensions.js"></script>',
                        f'<script src="/app/extensions.js?v={routes_static.extensions_version()}"></script>', 1)
    html = assets.stamp(html)
    extra = _head_extra(b)
    boot = boot_payload(request)
    if boot is not None:
        extra += f'<script type="application/json" id="apBoot">{json_for_html(boot)}</script>\n'
    at = html.find(_HEAD_END)
    html = (html[:at] + extra + html[at:]) if at >= 0 else extra + html
    return html, boot is not None


def respond(request: Request) -> HTMLResponse:
    from .. import csp

    html, has_boot = render(request)
    resp = csp.page_response(html, "studio.html")
    resp.headers["Cache-Control"] = "no-store, private" if has_boot else "no-cache"
    resp.headers["Vary"] = "Cookie"
    return resp
