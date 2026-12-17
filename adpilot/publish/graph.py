"""A small client for the Meta Graph API (graph.facebook.com) used by publishing.

Every call goes to ``meta_graph.graph_base()`` (the pinned API version on the fixed
Graph host). Paths are validated so a value read from a record (a Page id, a
container id) can never re-point the request to another host or inject a query.

Tokens travel only in the POST body (``access_token`` form field) or, for GET, in
the query string of the server-to-server request to Graph. They are never logged:
httpx's request logging is kept at WARNING (it prints URLs at INFO), and error
messages built here contain Graph's error text only.

Errors are raised as :class:`GraphError`, classified for the scheduler:

* ``auth``       the token is invalid, expired or revoked (OAuthException 190/102,
                 subcodes 458-467) -> the connection needs a reconnect.
* ``permission`` a permission is missing (codes 10, 200-299) -> reconnect and grant it.
* ``rate``       throttled (4, 17, 32, 613, 80001-80014, IG 9/2207042) -> retry later.
* ``transient``  5xx, network errors, codes 1/2, or ``is_transient`` -> retry.
* ``permanent``  anything else (bad parameters, policy) -> fail without retrying.

Tests replace :data:`_transport` with an ``httpx.MockTransport``.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

from ..meta_graph import graph_base
from .base import ConnectorError

logging.getLogger("httpx").setLevel(logging.WARNING)

_transport: Optional[httpx.BaseTransport] = None     # tests inject a MockTransport
_PATH_RE = re.compile(r"^[A-Za-z0-9_]+(/[A-Za-z0-9_]+)*$")

AUTH_CODES = {102, 190}
AUTH_SUBCODES = {458, 459, 460, 463, 464, 467}
RATE_CODES = {4, 17, 32, 613} | set(range(80001, 80015))
TRANSIENT_CODES = {1, 2}
IG_LIMIT_SUBCODE = 2207042                 # "publishing limit reached" (code 9)


class GraphError(ConnectorError):
    def __init__(self, message: str, *, status: int = 0, code: int = 0, subcode: int = 0,
                 transient_flag: bool = False):
        super().__init__(message)
        self.status = status
        self.code = code
        self.subcode = subcode
        self.transient_flag = transient_flag

    @property
    def kind(self) -> str:
        if self.code in AUTH_CODES or self.subcode in AUTH_SUBCODES:
            return "auth"
        if self.code == 10 or 200 <= self.code <= 299:
            return "permission"
        if self.code in RATE_CODES or (self.code == 9 and self.subcode == IG_LIMIT_SUBCODE):
            return "rate"
        if self.transient_flag or self.status >= 500 or self.status == 0 or self.code in TRANSIENT_CODES:
            return "transient"
        return "permanent"


def check_path(path: str) -> str:
    p = (path or "").strip().strip("/")
    if not _PATH_RE.match(p):
        raise GraphError(f"invalid Graph path {path!r}", status=400)
    return p


def _client(timeout: float) -> httpx.Client:
    return httpx.Client(transport=_transport, timeout=timeout) if _transport is not None \
        else httpx.Client(timeout=timeout)


def request(method: str, path: str, *, token: Optional[str] = None, data: Optional[dict] = None,
            params: Optional[dict] = None, timeout: float = 30.0, root: bool = False) -> dict:
    """Call Graph and return the JSON object. Raises :class:`GraphError`. ``root``
    addresses the versioned root itself (``/v27.0/?id=<url>``: the URL node)."""
    method = method.upper()
    url = f"{graph_base()}/" if root and not path else f"{graph_base()}/{check_path(path)}"
    params = dict(params or {})
    body = dict(data or {}) if data is not None else None
    if token:
        if method == "GET":
            params["access_token"] = token
        else:
            body = body if body is not None else {}
            body["access_token"] = token
    try:
        with _client(timeout) as c:
            r = c.request(method, url, params=params or None, data=body)
    except httpx.HTTPError as e:
        raise GraphError(f"network error talking to Meta ({type(e).__name__})", status=0) from None
    try:
        payload = r.json()
    except Exception:
        payload = {}
    if r.status_code >= 400 or (isinstance(payload, dict) and payload.get("error")):
        err = (payload.get("error") or {}) if isinstance(payload, dict) else {}
        msg = err.get("error_user_msg") or err.get("message") or f"HTTP {r.status_code}"
        raise GraphError(str(msg)[:300], status=r.status_code, code=int(err.get("code") or 0),
                         subcode=int(err.get("error_subcode") or 0),
                         transient_flag=bool(err.get("is_transient")))
    return payload if isinstance(payload, dict) else {"data": payload}


def get(path: str, token: Optional[str] = None, **params) -> dict:
    return request("GET", path, token=token, params=params)


def get_root(token: Optional[str] = None, **params) -> dict:
    """``GET /<version>/?...``: the URL node (``id=<url>``), which has no path."""
    return request("GET", "", token=token, params=params, timeout=15.0, root=True)


def post(path: str, token: Optional[str] = None, **data) -> dict:
    return request("POST", path, token=token, data={k: v for k, v in data.items() if v is not None})


def post_root(token: Optional[str] = None, **data) -> dict:
    """``POST /<version>/?id=<url>&scrape=true``: re-scrape a URL (the URL node)."""
    return request("POST", "", token=token, data={k: v for k, v in data.items() if v is not None},
                   timeout=20.0, root=True)


def delete(path: str, token: Optional[str] = None) -> dict:
    return request("DELETE", path, token=token, data={})
