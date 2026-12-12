"""SSRF guard for server-side fetches of user-supplied / page-discovered URLs.

AdPilot reads brand websites the user points it at (extract, analyze-link, map,
product catalogues) and follows links it finds on those pages. Every such fetch
goes through :func:`safe_get`, which:

* allows only ``http``/``https`` URLs with a host;
* resolves the host ONCE and requires every address to be globally routable
  (``ip.is_global`` and not multicast) — loopback, RFC 1918, link-local, cloud
  metadata (169.254.169.254), CGNAT 100.64.0.0/10, site-local fec0::/10,
  IPv4-mapped, IPv4-compatible and NAT64 (64:ff9b::/96) IPv6 forms of any of
  those, and other special ranges are refused;
* connects to the vetted IP itself (TLS SNI and the certificate check still use
  the hostname), so a short-TTL DNS name cannot pass the check and then resolve
  to an internal address at connect time (DNS rebinding);
* follows redirects by hand, repeating all of the above for every hop;
* ignores proxy / netrc settings from the environment;
* streams the body under a byte budget (decompressed bytes are counted, so a
  gzip bomb stops at the cap) and a wall-clock deadline for the whole fetch.

``open_image_bytes`` decodes untrusted image bytes with a pixel budget, so a
small file that declares a huge canvas (decompression bomb) is refused before
it is decoded.
"""
from __future__ import annotations

import io
import ipaddress
import json as _json
import socket
import time
from typing import Optional
from urllib.parse import urljoin, urlparse, urlunparse


class UnsafeURLError(ValueError):
    """The URL is not allowed (bad scheme, or resolves to a non-public address)."""


class FetchLimitError(ValueError):
    """The response exceeded the byte budget or the fetch exceeded its deadline."""


# Byte budgets by content type (decompressed bytes). A caller may pass max_bytes.
_CAPS = (
    ("text/html", 3_000_000),
    ("application/xhtml", 3_000_000),
    ("text/css", 600_000),
    ("application/json", 3_000_000),
    ("application/ld+json", 3_000_000),
    ("text/xml", 6_000_000),
    ("application/xml", 6_000_000),
    ("text/", 3_000_000),
    ("image/", 12_000_000),
    ("video/", 250_000_000),
)
_DEFAULT_CAP = 8_000_000
_CHUNK = 64 * 1024
MAX_IMAGE_PIXELS = 40_000_000          # ~40 MP: far above any ad asset, far below a bomb


def _cap_for(content_type: str) -> int:
    ct = (content_type or "").lower()
    for prefix, cap in _CAPS:
        if ct.startswith(prefix):
            return cap
    return _DEFAULT_CAP


# --------------------------------------------------------------------------- #
# Address checks
# --------------------------------------------------------------------------- #
def _ip_is_public(ip: str) -> bool:
    """True only for globally routable unicast addresses."""
    try:
        addr = ipaddress.ip_address(str(ip).split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        mapped = addr.ipv4_mapped or addr.sixtofour
        if mapped is not None and not _ip_is_public(str(mapped)):
            return False
        if addr in ipaddress.ip_network("fec0::/10"):        # deprecated site-local
            return False
        # NAT64 (64:ff9b::/96) and the deprecated IPv4-compatible form (::/96)
        # carry an IPv4 address in the low 32 bits: judge that address instead.
        if addr in ipaddress.ip_network("::/96"):
            return False                                       # never a real destination
        if addr in ipaddress.ip_network("64:ff9b::/96"):
            return _ip_is_public(str(ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)))
    if not addr.is_global or addr.is_multicast:
        return False
    # is_global already excludes 100.64.0.0/10 (shared address space), but be
    # explicit about the ranges this guard exists for.
    for net in ("100.64.0.0/10", "169.254.0.0/16", "192.88.99.0/24"):
        if addr.version == 4 and addr in ipaddress.ip_network(net):
            return False
    return True


def _resolve(host: str, port: int) -> list[str]:
    """Every address ``host`` resolves to (IP literals pass through)."""
    try:
        ipaddress.ip_address(host)
        return [host]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except Exception:
        return []
    out: list[str] = []
    for info in infos:
        ip = info[4][0]
        if ip not in out:
            out.append(ip)
    return out


def _host_is_public(host: str) -> bool:
    if not host:
        return False
    ips = _resolve(host, 443)
    return bool(ips) and all(_ip_is_public(ip) for ip in ips)


def _parse(url: str):
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        raise UnsafeURLError(f"scheme '{p.scheme or '(none)'}' not allowed")
    if not p.hostname:
        raise UnsafeURLError("no host in URL")
    if p.username or p.password:
        raise UnsafeURLError("credentials in URL are not allowed")
    try:
        port = p.port or (443 if p.scheme == "https" else 80)
    except ValueError:
        raise UnsafeURLError("bad port") from None
    host = p.hostname
    try:
        host = host.encode("idna").decode("ascii")
    except Exception:
        pass
    return p, host, port


def resolve_public(url: str) -> tuple[str, int, str]:
    """Validate ``url`` and return ``(host, port, ip)`` — the ONE vetted address
    to connect to. Raises UnsafeURLError."""
    _p, host, port = _parse(url)
    ips = _resolve(host, port)
    if not ips:
        raise UnsafeURLError("host does not resolve")
    if not all(_ip_is_public(ip) for ip in ips):
        raise UnsafeURLError("host resolves to a non-public address")
    return host, port, ips[0]


def assert_safe_url(url: str) -> None:
    """Raise UnsafeURLError unless `url` is http(s) and its host is public."""
    resolve_public(url)


# --------------------------------------------------------------------------- #
# Response
# --------------------------------------------------------------------------- #
class SafeResponse:
    """The parts of ``requests.Response`` the callers use."""

    def __init__(self, status_code: int, headers: dict, content: bytes, url: str):
        from requests.structures import CaseInsensitiveDict

        self.status_code = int(status_code)
        self.headers = CaseInsensitiveDict(headers or {})
        self.content = content or b""
        self.url = url
        self._text: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.status_code < 400

    @property
    def is_redirect(self) -> bool:
        return self.status_code in (301, 302, 303, 307, 308) and "location" in self.headers

    @property
    def encoding(self) -> str:
        ct = self.headers.get("content-type", "") or ""
        for part in ct.split(";")[1:]:
            k, _, v = part.strip().partition("=")
            if k.lower() == "charset" and v:
                return v.strip().strip("'\"")
        return "utf-8"

    @property
    def text(self) -> str:
        if self._text is None:
            try:
                self._text = self.content.decode(self.encoding, errors="replace")
            except LookupError:
                self._text = self.content.decode("utf-8", errors="replace")
        return self._text

    def json(self):
        return _json.loads(self.text)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code} for {self.url}", response=self)


# --------------------------------------------------------------------------- #
# Transport: connect to the vetted IP, keep Host + SNI + certificate hostname
# --------------------------------------------------------------------------- #
def _transport(method: str, scheme: str, ip: str, port: int, host: str, path: str,
               headers: dict, timeout: float):
    """Open one request to ``ip`` and return an unread urllib3 response. Tests
    replace this function; it never touches proxies or DNS."""
    import urllib3

    t = urllib3.Timeout(connect=min(timeout, 10.0), read=timeout)
    if scheme == "https":
        import certifi

        pool = urllib3.HTTPSConnectionPool(
            ip, port, timeout=t, retries=False, maxsize=1,
            server_hostname=host, assert_hostname=host,
            cert_reqs="CERT_REQUIRED", ca_certs=certifi.where())
    else:
        pool = urllib3.HTTPConnectionPool(ip, port, timeout=t, retries=False, maxsize=1)
    return pool.urlopen(method, path, headers=headers, redirect=False, retries=False,
                        preload_content=False, decode_content=True, assert_same_host=False)


def _read_body(raw, cap: int, deadline_at: float) -> bytes:
    buf = io.BytesIO()
    total = 0
    reader = getattr(raw, "read1", None)
    while True:
        if time.monotonic() > deadline_at:
            raise FetchLimitError("fetch exceeded its time budget")
        chunk = reader(_CHUNK) if callable(reader) else raw.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > cap:
            raise FetchLimitError(f"response larger than {cap} bytes")
        buf.write(chunk)
    return buf.getvalue()


def _host_header(host: str, port: int, scheme: str) -> str:
    default = 443 if scheme == "https" else 80
    return host if port == default else f"{host}:{port}"


def safe_get(url: str, *, headers: Optional[dict] = None, timeout: float = 15,
             max_redirects: int = 5, max_bytes: Optional[int] = None,
             deadline: Optional[float] = None, follow_redirects: bool = True,
             **kwargs) -> SafeResponse:
    """GET an untrusted URL safely (see the module docstring). Returns a
    :class:`SafeResponse`. Raises UnsafeURLError for a refused address (at any
    redirect hop) and FetchLimitError when the byte budget or the deadline is
    exceeded. ``deadline`` is the wall-clock budget in seconds for the whole fetch
    including redirects (default: twice ``timeout``, at least 20 s).
    ``follow_redirects=False`` returns a 3xx response as is, for callers that decide
    per hop (e.g. which headers the next host may see)."""
    kwargs.pop("allow_redirects", None)
    kwargs.pop("stream", None)
    params = kwargs.pop("params", None)
    budget = float(deadline) if deadline else max(20.0, float(timeout) * 2)
    deadline_at = time.monotonic() + budget
    current = url
    if params:
        from urllib.parse import urlencode

        current = current + ("&" if "?" in current else "?") + urlencode(params)
    for _ in range(max_redirects + 1):
        p, _host, _port = _parse(current)
        host, port, ip = resolve_public(current)
        remaining = deadline_at - time.monotonic()
        if remaining <= 0:
            raise FetchLimitError("fetch exceeded its time budget")
        path = urlunparse(("", "", p.path or "/", p.params, p.query, "")) or "/"
        hdrs = {"Host": _host_header(host, port, p.scheme), "Accept-Encoding": "gzip, deflate",
                "Connection": "close"}
        for k, v in (headers or {}).items():
            if k.lower() != "host":
                hdrs[k] = v
        raw = _transport("GET", p.scheme, ip, port, host, path, hdrs,
                         max(0.5, min(float(timeout), remaining)))
        try:
            status = int(getattr(raw, "status", 0))
            rheaders = dict(getattr(raw, "headers", {}) or {})
            low = {k.lower(): v for k, v in rheaders.items()}
            if status in (301, 302, 303, 307, 308) and low.get("location") and follow_redirects:
                current = urljoin(current, low["location"])
                continue
            cap = int(max_bytes) if max_bytes else _cap_for(low.get("content-type", ""))
            try:
                declared = int(low.get("content-length", "0") or 0)
            except ValueError:
                declared = 0
            if declared and declared > cap:
                raise FetchLimitError(f"response larger than {cap} bytes")
            body = _read_body(raw, cap, deadline_at)
            return SafeResponse(status, rheaders, body, current)
        finally:
            try:
                raw.release_conn()
            except Exception:
                pass
    raise UnsafeURLError("too many redirects")


# --------------------------------------------------------------------------- #
# Images
# --------------------------------------------------------------------------- #
def open_image_bytes(data: bytes, *, max_pixels: int = MAX_IMAGE_PIXELS, mode: Optional[str] = None):
    """Decode untrusted image bytes with a pixel budget. Returns a loaded
    ``PIL.Image`` (converted to ``mode`` when given). Raises ValueError when the
    declared canvas is larger than ``max_pixels`` or the data is not an image."""
    from PIL import Image

    if not data:
        raise ValueError("empty image")
    img = Image.open(io.BytesIO(data))           # lazy: reads the header only
    w, h = img.size
    if w <= 0 or h <= 0 or w * h > max_pixels:
        raise ValueError(f"image too large ({w}x{h})")
    frames = getattr(img, "n_frames", 1) or 1
    if frames > 1 and w * h * min(frames, 100) > max_pixels * 2:
        raise ValueError("animated image too large")
    img.load()
    return img.convert(mode) if mode else img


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
