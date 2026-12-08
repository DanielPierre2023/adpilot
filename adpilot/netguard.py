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
