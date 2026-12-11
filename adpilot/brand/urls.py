"""URL helpers shared by the extractor, the brand map and the compliance gate.

* :func:`host_key` — the hostname without userinfo, port, a trailing dot or ONE
  leading ``www.`` (a prefix, never a character set: ``wexample.com`` stays
  ``wexample.com``).
* :func:`registrable_domain` — the "site" a host belongs to (``shop.acme.co.uk``
  -> ``acme.co.uk``), using a compact list of multi-label public suffixes. It is
  an approximation of the Public Suffix List that is exact for the suffixes the
  product sees; an unknown multi-label suffix makes two sibling sites look like
  one only when both sit under that suffix.
* :func:`same_site` — exact host match, or (by default) the same registrable
  domain, so ``shop.acme.com`` counts as the brand's own site and ``acme.com.evil``
  or ``wacme.com`` do not.
* :func:`is_homepage` — the site root, ``index.html``/``home``, or a bare locale
  root such as ``/en`` or ``/ro-ro/``.
* :func:`http_url` — normalise a user/LLM supplied URL: http(s) only, no
  credentials, bounded length; ``None`` otherwise.
"""
from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urljoin, urlparse

MAX_URL_LEN = 2048

# Multi-label public suffixes (second-level registries) seen in practice.
_MULTI_SUFFIX = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "ltd.uk", "plc.uk", "me.uk", "net.uk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au",
    "co.nz", "org.nz", "net.nz", "co.za", "org.za", "co.jp", "or.jp", "ne.jp", "ac.jp",
    "co.kr", "or.kr", "com.br", "net.br", "org.br", "com.ar", "com.mx", "com.co",
    "com.cy", "org.cy", "ac.cy", "com.gr", "org.gr", "com.tr", "org.tr", "gen.tr",
    "com.ro", "org.ro", "co.ro", "com.pl", "org.pl", "co.il", "org.il", "co.in",
    "net.in", "org.in", "com.sg", "com.my", "com.hk", "com.tw", "com.cn", "net.cn",
    "org.cn", "com.ua", "com.eg", "com.sa", "com.pk", "com.ph", "co.id", "or.id",
    "com.vn", "co.th", "in.th", "com.pe", "com.ve", "com.ec", "com.uy", "com.ng",
    "co.ke", "com.mt", "com.pt", "co.at", "or.at", "com.es", "nom.es", "org.es",
    "blogspot.com", "github.io", "herokuapp.com", "netlify.app", "vercel.app",
    "pages.dev", "workers.dev", "myshopify.com", "wixsite.com", "squarespace.com",
}

_LOCALE_ROOT = re.compile(r"^[a-z]{2}(?:[-_][a-z]{2,4})?$", re.I)


def host_key(url_or_host: str) -> str:
    """Lowercased hostname with one leading ``www.`` removed."""
    s = (url_or_host or "").strip()
    if "//" in s:
        try:
            s = urlparse(s).hostname or ""
        except ValueError:
            return ""
    else:
        s = s.split("/", 1)[0].rsplit("@", 1)[-1].split(":", 1)[0]
    s = s.lower().rstrip(".")
    return s[4:] if s.startswith("www.") else s


def registrable_domain(url_or_host: str) -> str:
    h = host_key(url_or_host)
    if not h or re.fullmatch(r"[\d.]+|\[?[0-9a-f:]+\]?", h):
        return h
    labels = h.split(".")
    if len(labels) <= 2:
        return h
    if ".".join(labels[-2:]) in _MULTI_SUFFIX:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def same_site(a: str, b: str, *, allow_subdomains: bool = True) -> bool:
    ha, hb = host_key(a), host_key(b)
    if not ha or not hb:
        return False
    if ha == hb:
        return True
    return allow_subdomains and registrable_domain(ha) == registrable_domain(hb)


def is_homepage(url: Optional[str]) -> bool:
    if not url:
        return True
    try:
        p = urlparse(url if "//" in url else "https://" + url)
    except ValueError:
        return True
    path = p.path.strip("/")
    if path.lower() in ("", "index.html", "index.htm", "index.php", "home"):
        return True
    return bool(_LOCALE_ROOT.fullmatch(path))


def http_url(value, base: Optional[str] = None) -> Optional[str]:
    """``value`` as an absolute http(s) URL, or None (bad scheme, credentials,
    no host, too long, control characters)."""
    if not isinstance(value, str):
        return None
    v = value.strip()
    if not v or len(v) > MAX_URL_LEN or any(ord(c) < 32 for c in v):
        return None
    if base:
        v = urljoin(base, v)
    try:
        p = urlparse(v)
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        return None
    return v


_SCHEME_RE = re.compile(r"^\s*([a-zA-Z][a-zA-Z0-9+.-]*):(?!\d)")


def web_url_field(value, *, allow_bare_domain: bool = True, normalize: bool = False) -> Optional[str]:
    """Validator for user-supplied website / image / landing URL fields.

    None and "" pass through (the field is unset or being cleared). A bare
    domain such as ``example.com`` is accepted and stored as typed when
    ``allow_bare_domain`` (the extractor adds https://); with ``normalize`` it
    is returned with https:// added. Anything else must be
    an absolute http(s) URL without credentials, at most MAX_URL_LEN long.
    Raises ValueError otherwise."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("must be a URL string")
    v = value.strip()
    if not v:
        return ""
    m = _SCHEME_RE.match(v)
    if m and m.group(1).lower() not in ("http", "https"):
        raise ValueError("only http(s) URLs are allowed")
    candidate = v
    if "://" not in v:
        if not allow_bare_domain or v.startswith(("/", "\\")):
            raise ValueError("must be an absolute http(s) URL")
        candidate = "https://" + v
    if not http_url(candidate):
        raise ValueError("must be an http(s) URL without credentials, at most "
                         f"{MAX_URL_LEN} characters")
    return candidate if normalize else v
