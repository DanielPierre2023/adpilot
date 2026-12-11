"""SSRF guard for server-side fetches of user-supplied / page-discovered URLs.

AdPilot reads brand websites the user points it at (extract, analyze-link, map),
and follows links it finds on those pages. Without a guard, a user could aim it
at ``http://169.254.169.254/`` (cloud metadata), ``http://localhost/`` or an
internal IP and have the server fetch it — a classic SSRF. This module validates
that a URL's host resolves only to PUBLIC addresses before any request, and
follows redirects manually so a public URL can't bounce to an internal one.

Residual risk: DNS rebinding (host resolves public at check time, internal at
connect time) isn't fully closed here — that needs IP pinning. Everything else
(direct internal URLs, metadata, loopback, link-local, redirect-to-internal) is
blocked.
"""
from __future__ import annotations

import ipaddress
import socket
from typing import Optional
from urllib.parse import urlparse, urljoin


class UnsafeURLError(ValueError):
    """The URL is not allowed (bad scheme, or resolves to a non-public address)."""


def _ip_is_public(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (addr.is_private or addr.is_loopback or addr.is_link_local
                or addr.is_reserved or addr.is_multicast or addr.is_unspecified)


def _host_is_public(host: str) -> bool:
    if not host:
        return False
    # a bare IP literal
    try:
        ipaddress.ip_address(host)
        return _ip_is_public(host)
    except ValueError:
        pass
    # resolve the hostname — EVERY address it maps to must be public
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:
        return False
    ips = {i[4][0] for i in infos}
    return bool(ips) and all(_ip_is_public(ip) for ip in ips)


def assert_safe_url(url: str) -> None:
    """Raise UnsafeURLError unless `url` is http(s) and its host is public."""
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        raise UnsafeURLError(f"scheme '{p.scheme or '(none)'}' not allowed")
    if not p.hostname:
        raise UnsafeURLError("no host in URL")
    if not _host_is_public(p.hostname):
        raise UnsafeURLError("host resolves to a non-public address")


def safe_get(url: str, *, headers: Optional[dict] = None, timeout: int = 15,
             max_redirects: int = 5, **kwargs):
    """requests.get for an untrusted URL: validate the host, then follow redirects
    by hand, re-validating each hop. Returns the final requests.Response. Raises
    UnsafeURLError if the URL (or any redirect) points at a non-public address."""
    import requests

    kwargs.pop("allow_redirects", None)
    current = url
    for _ in range(max_redirects + 1):
        assert_safe_url(current)
        resp = requests.get(current, headers=headers, timeout=timeout,
                            allow_redirects=False, **kwargs)
        if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
            loc = resp.headers.get("location")
            if not loc:
                return resp
            current = urljoin(current, loc)
            continue
        return resp
    raise UnsafeURLError("too many redirects")


# --------------------------------------------------------------------------- #
# Headless browser (Playwright) egress guard
# --------------------------------------------------------------------------- #
_BROWSER_LOCAL_SCHEMES = ("data:", "blob:", "about:")


def browser_url_allowed(url: str) -> bool:
    """Whether a headless-browser request may go out: in-page schemes (data:, blob:,
    about:) stay inside the browser; http(s) must resolve to public addresses;
    everything else (file:, chrome:, ftp:, ws: to internal hosts…) is refused."""
    u = str(url or "")
    if u.startswith(_BROWSER_LOCAL_SCHEMES):
        return True
    try:
        assert_safe_url(u)
        return True
    except UnsafeURLError:
        return False


def _guarded_route(route, max_redirects: int = 5) -> None:
    """Route handler: validate the URL and every redirect hop before anything is
    fetched, then answer the browser with the final response. Playwright calls a
    route handler only for the first URL of a redirect chain, so redirects are
    followed here (``max_redirects=0`` per hop), never by Chromium itself."""
    req = route.request
    url = req.url
    if url.startswith(_BROWSER_LOCAL_SCHEMES):
        route.continue_()
        return
    if not browser_url_allowed(url):
        route.abort("blockedbyclient")
        return
    current = url
    try:
        for _ in range(max_redirects + 1):
            resp = route.fetch(url=current, max_redirects=0)
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    route.fulfill(response=resp)
                    return
                current = urljoin(current, loc)
                if not browser_url_allowed(current):
                    route.abort("blockedbyclient")
                    return
                continue
            route.fulfill(response=resp)
            return
    except Exception:
        try:
            route.abort("failed")
        except Exception:
            pass
        return
    route.abort("failed")                      # too many redirects


def guard_browser_context(context, *, max_redirects: int = 5) -> None:
    """Install the egress guard on a Playwright BrowserContext: every request
    (navigation, subresource, fetch/XHR, redirect hop) is checked with
    :func:`assert_safe_url`, and WebSockets are closed. Create the context with
    ``service_workers="block"`` (a service worker's requests bypass routing).

    Residual risk: DNS rebinding between our check and the browser's own lookup —
    run the browser where the network cannot reach internal addresses at all."""
    context.route("**/*", lambda route: _guarded_route(route, max_redirects))
    try:
        context.route_web_socket("**/*", lambda ws: ws.close(code=1008, reason="blocked"))
    except Exception:   # older Playwright without WebSocket routing
        pass


def chromium_args(*extra: str) -> list:
    """Chromium launch flags. The sandbox stays ON unless
    ``ADPILOT_CHROMIUM_NO_SANDBOX=1`` (needed only where the container cannot give
    Chromium the namespaces its sandbox uses)."""
    import os

    args = list(extra)
    if os.environ.get("ADPILOT_CHROMIUM_NO_SANDBOX", "").strip().lower() in ("1", "true", "yes"):
        args.insert(0, "--no-sandbox")
    return args
