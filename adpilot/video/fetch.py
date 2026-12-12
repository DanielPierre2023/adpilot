"""Download provider media safely (SSRF guard, IP pinning, size and time bounds, no
key leakage).

Every URL a provider hands back is untrusted. Each hop goes through
``netguard.safe_get``: the host is resolved once, every address must be public, and
the connection is made to that vetted address (Host header, TLS SNI and the
certificate check keep the hostname), so a short-TTL name cannot pass the check and
then resolve to an internal address at connect time (DNS rebinding). Redirects are
followed here, hop by hop, so an API key header is only ever sent to the hosts the
caller names in ``key_hosts`` (a redirect to a CDN never receives it). The body is
streamed under a byte cap and the whole download under a wall-clock deadline.
"""
from __future__ import annotations

from typing import Iterable, Optional
from urllib.parse import urljoin, urlparse

MAX_BYTES = 300 * 1024 * 1024        # a 15 s 4K clip is well under this
DEADLINE_S = 600.0                   # the whole download, redirects included


class FetchError(RuntimeError):
    pass


def fetch_media(url: str, *, key_headers: Optional[dict] = None, key_hosts: Iterable[str] = (),
                timeout: int = 120, max_bytes: int = MAX_BYTES, max_redirects: int = 5,
                deadline: float = DEADLINE_S) -> bytes:
    """GET ``url`` and return the body. ``key_headers`` are added only while the
    current hop's host is in ``key_hosts``. Raises FetchError / UnsafeURLError."""
    import time

    from ..netguard import FetchLimitError, safe_get

    hosts = {h.lower() for h in key_hosts}
    deadline_at = time.monotonic() + float(deadline)
    current = url
    for _ in range(max_redirects + 1):
        if urlparse(current).scheme != "https":
            raise FetchError("media URLs must be https")
        host = (urlparse(current).hostname or "").lower()
        headers = dict(key_headers or {}) if host in hosts else {}
        remaining = deadline_at - time.monotonic()
        if remaining <= 0:
            raise FetchError("media download took too long")
        try:
            r = safe_get(current, headers=headers, timeout=timeout, max_redirects=0,
                         follow_redirects=False, max_bytes=max_bytes, deadline=remaining)
        except FetchLimitError as e:
            raise FetchError("media is too large" if "larger" in str(e) else "media download took too long") from None
        if r.status_code in (301, 302, 303, 307, 308):
            loc = r.headers.get("location")
            if not loc:
                raise FetchError("redirect without a location")
            current = urljoin(current, loc)
            continue
        if r.status_code >= 400:
            raise FetchError(f"media download failed: HTTP {r.status_code} from {host}")
        return r.content
    raise FetchError("too many redirects")
