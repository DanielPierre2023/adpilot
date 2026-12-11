"""Download provider media safely (SSRF guard, size bound, no key leakage).

Every URL a provider hands back is untrusted: it goes through
``netguard.assert_safe_url`` on every redirect hop, the body is streamed with a hard
size cap, and an API key header is only ever sent to the hosts the caller names in
``key_hosts`` (a redirect to a CDN never receives it).
"""
from __future__ import annotations

from typing import Iterable, Optional
from urllib.parse import urljoin, urlparse

MAX_BYTES = 300 * 1024 * 1024        # a 15 s 4K clip is well under this


class FetchError(RuntimeError):
    pass


def fetch_media(url: str, *, key_headers: Optional[dict] = None, key_hosts: Iterable[str] = (),
                timeout: int = 120, max_bytes: int = MAX_BYTES, max_redirects: int = 5) -> bytes:
    """GET ``url`` and return the body. ``key_headers`` are added only while the
    current hop's host is in ``key_hosts``. Raises FetchError / UnsafeURLError."""
    import requests

    from ..netguard import assert_safe_url

    hosts = {h.lower() for h in key_hosts}
    current = url
    for _ in range(max_redirects + 1):
        assert_safe_url(current)
        if urlparse(current).scheme != "https":
            raise FetchError("media URLs must be https")
        host = (urlparse(current).hostname or "").lower()
        headers = dict(key_headers or {}) if host in hosts else {}
        with requests.get(current, headers=headers, timeout=timeout, allow_redirects=False,
                          stream=True) as r:
            if r.status_code in (301, 302, 303, 307, 308):
                loc = r.headers.get("location")
                if not loc:
                    raise FetchError("redirect without a location")
                current = urljoin(current, loc)
                continue
            if r.status_code >= 400:
                raise FetchError(f"media download failed: HTTP {r.status_code} from {host}")
            declared = r.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise FetchError("media is too large")
            buf = bytearray()
            for chunk in r.iter_content(256 * 1024):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise FetchError("media is too large")
            return bytes(buf)
    raise FetchError("too many redirects")
