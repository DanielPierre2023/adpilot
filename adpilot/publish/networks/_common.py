"""Shared plumbing for the OAuth 2.0 social-network connectors in this package.

* :class:`NetworkError` — a classified failure (``kind`` is one of :data:`ERROR_KINDS`)
  with a message that is safe to show the user (never a token, never raw HTML).
* :class:`Http` — the only way a connector talks to its network. Every request must
  go to one of the connector's fixed API hosts over https (or, for byte uploads, to a
  host under one of its declared upload domains). Tokens travel in headers or POST
  bodies, never in URLs we build for a browser. Transport errors become ``transient``.
  Tests swap the transport with :func:`set_transport` (``httpx.MockTransport``).
* :class:`OAuth2Connector` — a :class:`~adpilot.publish.base.NetworkConnector` with the
  standard authorization-code flow (+PKCE), refresh, multi-target ``connect`` that
  stores ``expires_at``, a ``publish`` wrapper that turns errors into
  ``PublishResult(ok=False, error=..., raw={"error_kind": ...})``, and UI metadata
  (``glyph``, ``brand_color``, ``target_label``) in ``describe()``.

Platform app credentials (client id / secret) come from the environment only; they
belong to the platform (ADD Individual Solutions Ltd), never to a customer.
"""
from __future__ import annotations

import base64
import logging
import os
import threading
import time
from collections import deque
from typing import Any, Callable, Optional
from urllib.parse import urlencode, urlparse

from ..base import ConnectorError, NetworkConnector, PostPayload, PublishResult, Target, TokenSet

_log = logging.getLogger("adpilot.publish.networks")
# httpx logs every request line at INFO; some token endpoints (Threads refresh) carry the
# token in the query string, so keep request lines out of the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)

ERROR_KINDS = ("auth", "permission", "rate", "transient", "permanent", "pending")
MB = 1024 * 1024


class NetworkError(Exception):
    """A classified, user-safe failure from a network call."""

    def __init__(self, kind: str, message: str, *, status: Optional[int] = None,
                 code: Optional[str] = None, retry_after: Optional[int] = None):
        if kind not in ERROR_KINDS:
            kind = "permanent"
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.status = status
        self.code = code
        self.retry_after = retry_after


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
_transport = None            # an httpx transport for tests (MockTransport); None = real network
_sleep: Callable[[float], None] = time.sleep


def set_transport(transport) -> None:
    """Route every connector request through ``transport`` (tests). ``None`` resets."""
    global _transport
    _transport = transport


def sleep(seconds: float) -> None:
    _sleep(max(0.0, float(seconds)))


def _clip(s: Any, n: int = 240) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def retry_after_of(resp) -> Optional[int]:
    v = resp.headers.get("retry-after")
    if v and str(v).strip().isdigit():
        return int(str(v).strip())
    reset = resp.headers.get("x-rate-limit-reset")       # X: epoch seconds
    if reset and str(reset).strip().isdigit():
        return max(1, int(reset) - int(time.time()))
    return None


class Http:
    """A host-pinned HTTP client for one network."""

    def __init__(self, display: str, hosts: tuple, upload_domains: tuple = (),
                 default_headers: Optional[Callable[[], dict]] = None):
        self.display = display
        self.hosts = tuple(h.lower() for h in hosts)
        self.upload_domains = tuple(d.lower().lstrip(".") for d in upload_domains)
        # headers every request to the network's own API hosts carries (e.g. Reddit's
        # required User-Agent); never sent to upload hosts
        self.default_headers = default_headers

    def check_url(self, url: str, *, upload: bool = False) -> None:
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme != "https" or not host or p.username or p.password:
            raise NetworkError("permanent", f"{self.display} returned an unusable address")
        if host in self.hosts:
            return
        if upload and any(host == d or host.endswith("." + d) for d in self.upload_domains):
            return
        raise NetworkError("permanent", f"refused to contact {host}: not a {self.display} API host")

    def request(self, method: str, url: str, *, upload: bool = False, timeout: float = 30.0,
                **kw):
        """Send one request and return the ``httpx.Response`` (any status). Raises
        :class:`NetworkError` only for a disallowed host or a transport failure."""
        import httpx

        self.check_url(url, upload=upload)
        if self.default_headers and (urlparse(url).hostname or "").lower() in self.hosts:
            kw["headers"] = {**(self.default_headers() or {}), **(kw.get("headers") or {})}
        try:
            with httpx.Client(transport=_transport, timeout=timeout, follow_redirects=False) as c:
                return c.request(method, url, **kw)
        except httpx.TimeoutException:
            raise NetworkError("transient", f"{self.display} did not answer in time; it will be retried") from None
        except httpx.HTTPError as e:
            raise NetworkError("transient", f"could not reach {self.display} ({type(e).__name__}); "
                                            "it will be retried") from None


def json_of(resp) -> dict:
    try:
        d = resp.json()
    except Exception:
        return {}
    return d if isinstance(d, dict) else {"_list": d}


def default_kind(status: int) -> str:
    if status == 401:
        return "auth"
    if status == 403:
        return "permission"
    if status == 429:
        return "rate"
    if status >= 500 or status in (408, 409):
        return "transient"
    return "permanent"


# --------------------------------------------------------------------------- #
# Rate limiting (client side, in-process): a sliding window per key
# --------------------------------------------------------------------------- #
_WINDOWS: list = []


class Window:
    def __init__(self, limit: int, per_s: float):
        self.limit, self.per_s = int(limit), float(per_s)
        self._hits: dict = {}
        self._lock = threading.Lock()
        _WINDOWS.append(self)

    def take(self, key: str, now: Optional[float] = None) -> Optional[int]:
        """Record a hit; return None when allowed, else seconds to wait (no hit recorded)."""
        now = time.time() if now is None else now
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= self.per_s:
                q.popleft()
            if len(q) >= self.limit:
                return max(1, int(self.per_s - (now - q[0])) + 1)
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def reset_windows() -> None:
    """Forget every client-side rate window (tests)."""
    for w in _WINDOWS:
        w.reset()


def token_key(token: str) -> str:
    import hashlib

    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()[:24]


# --------------------------------------------------------------------------- #
# The OAuth 2.0 connector base
# --------------------------------------------------------------------------- #
def env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def video_cap() -> int:
    """The largest video AdPilot will hold in memory to upload (``ADPILOT_PUBLISH_MAX_VIDEO_MB``,
    default 300 MB)."""
    try:
        return max(1, int(float(os.environ.get("ADPILOT_PUBLISH_MAX_VIDEO_MB") or 300) * MB))
    except ValueError:
        return 300 * MB


def _truthy(v: Any) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on")


class OAuth2Connector(NetworkConnector):
    """Authorization-code OAuth 2.0 with optional PKCE; subclasses set the endpoints
    and implement ``list_targets`` and ``_publish``."""

    # OAuth endpoints and app credentials
    authorize_endpoint: str = ""
    token_endpoint: str = ""
    client_id_env: str = ""
    client_secret_env: str = ""
    client_id_param: str = "client_id"
    token_auth: str = "body"              # body | basic
    scope_sep: str = " "
    extra_auth_params: dict = {}
    api_hosts: tuple = ()
    upload_domains: tuple = ()
    max_targets: int = 25
    refresh_margin_s: int = 600           # refresh when the token has less than this left

    # UI metadata (served by describe(); the publish sheet and connect list use it)
    target_label: str = "Account"
    docs_url: str = ""

    def __init__(self):
        self.http = Http(self.display or self.name, self.api_hosts, self.upload_domains,
                         default_headers=self.request_headers)

    def request_headers(self) -> dict:
        """Headers sent with every call to this network's API hosts (none by default)."""
        return {}

    # -- configuration --------------------------------------------------- #
    def client_id(self) -> str:
        return env(self.client_id_env)

    def client_secret(self) -> str:
        return env(self.client_secret_env)

    def is_configured(self) -> bool:
        return bool(self.client_id() and self.client_secret())

    def describe(self) -> dict:
        d = super().describe()
        req = self.media_requirements() or {}
        d.update({"target_label": self.target_label,
                  "docs_url": self.docs_url, "caption_max": req.get("caption_max"),
                  "formats": list(req.get("formats") or []),
                  "media_required": bool(req.get("media_required")),
                  "requires": list(req.get("requires") or [])})
        return d

    # -- OAuth ----------------------------------------------------------- #
    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        if not self.client_id():
            raise ConnectorError(f"{self.display} is not configured on this platform yet")
        q = {self.client_id_param: self.client_id(), "redirect_uri": redirect_uri, "response_type": "code",
             "scope": self.scope_sep.join(self.scopes), "state": state, **(self.extra_auth_params or {})}
        if self.uses_pkce and code_challenge:
            q["code_challenge"] = code_challenge
            q["code_challenge_method"] = "S256"
        return f"{self.authorize_endpoint}?{urlencode(q)}"

    def _token_request(self, form: dict) -> dict:
        headers = {"Accept": "application/json"}
        data = dict(form)
        if self.token_auth == "basic":
            raw = f"{self.client_id()}:{self.client_secret()}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(raw).decode("ascii")
        else:
            data[self.client_id_param] = self.client_id()
            data["client_secret"] = self.client_secret()
        resp = self.http.request("POST", self.token_endpoint, data=data, headers=headers)
        body = json_of(resp)
        if resp.status_code >= 400 or body.get("error") and not body.get("access_token"):
            err = body.get("error")
            if isinstance(err, dict):
                err = err.get("code") or err.get("message")
            desc = body.get("error_description") or body.get("message") or ""
            kind = "auth" if str(err) in ("invalid_grant", "invalid_token", "access_token_invalid") \
                else default_kind(resp.status_code) if resp.status_code >= 400 else "permanent"
            raise NetworkError(kind, f"{self.display} refused the sign-in: {_clip(err or resp.status_code, 60)}"
                                     + (f" ({_clip(desc, 120)})" if desc else ""), status=resp.status_code,
                               code=str(err or ""))
        return body.get("data") if isinstance(body.get("data"), dict) and "access_token" in body["data"] else body

    def token_from(self, d: dict, prev: Optional[TokenSet] = None) -> TokenSet:
        if not d.get("access_token"):
            raise NetworkError("permanent", f"{self.display} did not return an access token")
        now = time.time()
        exp = d.get("expires_in")
        rexp = d.get("refresh_token_expires_in") or d.get("refresh_expires_in")
        scope = d.get("scope") or ""
        scopes = tuple(s for s in str(scope).replace(",", " ").split() if s) or (prev.scopes if prev else ())
        extra = dict(prev.extra) if prev else {}
        if rexp:
            extra["refresh_expires_at"] = now + float(rexp)
        for k in ("open_id", "user_id"):
            if d.get(k) is not None:
                extra[k] = str(d[k])
        return TokenSet(access_token=d["access_token"],
                        refresh_token=d.get("refresh_token") or (prev.refresh_token if prev else None),
                        expires_at=(now + float(exp)) if exp else None, scopes=scopes, extra=extra)

    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        if not self.is_configured():
            raise ConnectorError(f"{self.display} is not configured on this platform yet")
        if not code:
            raise ConnectorError("missing authorization code")
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri}
        if self.uses_pkce and code_verifier:
            form["code_verifier"] = code_verifier
        try:
            return self.token_from(self._token_request(form))
        except NetworkError as e:
            raise ConnectorError(e.message) from None

    def refresh(self, token: TokenSet) -> TokenSet:
        from ..base import NotSupported

        if not token.refresh_token:
            raise NotSupported(f"{self.display} did not issue a refresh token; reconnect when it expires")
        d = self._token_request({"grant_type": "refresh_token", "refresh_token": token.refresh_token})
        return self.token_from(d, prev=token)

    # -- connections ------------------------------------------------------ #
    def connection_record(self, target: Target, token: TokenSet) -> dict:
        rec = {"platform": self.name, "token": target.token or token.access_token,
               "refresh_token": token.refresh_token, "target": target.id, "name": target.name,
               "kind": target.kind or None, "username": (target.extra or {}).get("username"),
               "expires_at": token.expires_at, "scopes": list(token.scopes or ()),
               "status": "connected"}
        if (token.extra or {}).get("refresh_expires_at"):
            rec["refresh_expires_at"] = token.extra["refresh_expires_at"]
        return {k: v for k, v in rec.items() if v is not None}

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        """Store one connection per target (every target when the connection store
        holds several per network, else the first). Tokens are sealed by
        ``connections.save_connection``."""
        from .. import connections

        targets = self.list_targets(token)
        if not targets:
            raise ConnectorError(f"no {self.display} {self.target_label.lower()} found to post as")
        multi = hasattr(connections, "connection_id")
        # a reconnect keeps the page / board / channel the owner chose, when this
        # sign-in can still post there; otherwise the first target
        try:
            prev = str((connections.get_connection(self.name, account_id) or {}).get("target") or "")
        except Exception:
            prev = ""
        keep = next((t for t in targets if prev and t.id == prev), targets[0])
        chosen = targets[: self.max_targets] if multi else [keep]
        if multi and keep not in chosen:
            chosen = [keep] + chosen[: max(0, self.max_targets - 1)]
        saved = [connections.save_connection(self.connection_record(t, token), account_id) for t in chosen]
        if multi and hasattr(connections, "set_primary"):
            primary = next((r for r in saved if str(r.get("target")) == keep.id), None)
            if primary and primary.get("id"):
                connections.set_primary(primary["id"], account_id)
        return {self.name: [{"target": t.id, "name": t.name} for t in chosen], "targets": len(targets)}

    # -- posting ----------------------------------------------------------- #
    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        if not token or not target or not target.id:
            return PublishResult(ok=False, error=f"{self.display} is not connected",
                                 raw={"error_kind": "auth", "needs_connect": True})
        if not self.is_approved():
            # partner-gated: no call is made until the network approved the platform app
            return PublishResult(ok=False, error=self.approval_note or f"{self.display} has not approved "
                                                                       "AdPilot's app yet",
                                 raw={"error_kind": "permanent", "code": "approval_required"})
        try:
            return self._publish(target, token, payload)
        except NetworkError as e:
            raw: dict = {"error_kind": e.kind}
            if e.retry_after:
                raw["retry_after"] = e.retry_after
            if e.code:
                raw["code"] = e.code
            if e.kind == "auth":
                raw["needs_connect"] = True
            return PublishResult(ok=False, error=e.message, raw=raw)
        except ConnectorError as e:
            return PublishResult(ok=False, error=_clip(e, 200), raw={"error_kind": "permanent"})
        except (ValueError, TypeError) as e:          # a malformed post option (e.g. a number that is not)
            _log.warning("%s post refused: bad option (%s)", self.name, type(e).__name__)
            return PublishResult(ok=False, error=f"{self.display}: a post option has an invalid value",
                                 raw={"error_kind": "permanent"})

    def accepted_without_id(self, what: str = "post") -> PublishResult:
        """The network answered 2xx to the create call but sent no id. The post is live
        (or queued) on the network, so this is a success: retrying would publish it
        twice."""
        return PublishResult(ok=True, remote_id=None,
                             raw={"state": "accepted",
                                  "note": f"{self.display} accepted the {what} but returned no id; "
                                          f"check {self.display} before posting it again"})

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:  # pragma: no cover
        raise NotImplementedError

    # -- helpers for subclasses ------------------------------------------ #
    def fail(self, resp, messages: Optional[dict] = None, *, code: Optional[str] = None,
             detail: Optional[str] = None) -> NetworkError:
        """A :class:`NetworkError` for a non-2xx response. ``messages`` maps a network
        error code to ``(kind, user message)``."""
        st = resp.status_code
        code = code or ""
        if messages and code in messages:
            kind, msg = messages[code]
        else:
            kind = default_kind(st)
            base_msg = {
                "auth": f"{self.display} connection expired or was revoked; reconnect {self.display}",
                "permission": f"{self.display} refused the post: the connected account lacks permission",
                "rate": f"{self.display} rate limit reached; the post will be retried later",
                "transient": f"{self.display} is temporarily unavailable; the post will be retried",
                "permanent": f"{self.display} rejected the post",
            }[kind]
            msg = base_msg + (f" ({_clip(detail, 200)})" if detail else "")
        return NetworkError(kind, msg, status=st, code=code or None, retry_after=retry_after_of(resp))

    def caption_with_link(self, payload: PostPayload, limit: Optional[int] = None) -> str:
        text = (payload.caption or "").strip()
        if payload.link and payload.link not in text:
            text = (text + "\n\n" + payload.link).strip()
        if limit and len(text) > limit:
            text = text[: limit - 1].rstrip() + "…"
        return text

    @staticmethod
    def ai_generated(payload: PostPayload) -> bool:
        """Whether to set the network's AI-generated-content label. AdPilot media is
        AI-generated, so the label is on unless the post says otherwise."""
        v = (payload.extra or {}).get("ai_generated")
        return True if v is None else _truthy(v)

    @staticmethod
    def poll_budget(payload: PostPayload, default: float = 45.0) -> float:
        try:
            return max(0.0, min(300.0, float((payload.extra or {}).get("poll_budget_s", default))))
        except (TypeError, ValueError):
            return default

    def media_list(self, payload: PostPayload) -> list:
        """``[{"type": "image"|"video", "url": ..., "alt": ...}]`` from the payload."""
        out = []
        if payload.media_urls:
            for m in payload.media_urls:
                if isinstance(m, dict) and m.get("url"):
                    out.append({"type": m.get("type") or "image", "url": m["url"], "alt": m.get("alt") or ""})
                elif isinstance(m, str):
                    out.append({"type": "video" if m.lower().split("?")[0].endswith((".mp4", ".mov"))
                                else "image", "url": m, "alt": ""})
        elif payload.video_url:
            out.append({"type": "video", "url": payload.video_url, "alt": ""})
        elif payload.image_url:
            out.append({"type": "image", "url": payload.image_url,
                        "alt": str((payload.extra or {}).get("alt") or "")})
        return out
