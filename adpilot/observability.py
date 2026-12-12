"""Observability: structured logs, request IDs, secret redaction, metrics, Sentry.

One call wires it into the app (``install(app)`` at the end of ``api/app.py``):

* **Request IDs.** Every request gets an id: a well-formed incoming ``X-Request-ID``
  is kept, else Cloudflare's ``cf-ray``, else a fresh one. It is returned in the
  ``X-Request-ID`` response header, attached to every log line written while the
  request runs (:func:`request_id`), and quoted in error responses so a customer
  can report it.
* **Access log.** One line per request: method, path (never the query string —
  it can carry OAuth codes), status, duration, request id, account. The client IP
  is logged only as a short keyed hash (GDPR data minimisation).
* **Structured logs.** ``ADPILOT_LOG_FORMAT=json`` (the default in production) or
  ``text``; ``ADPILOT_LOG_LEVEL`` (default ``INFO``).
* **Redaction.** Every log record passes through :func:`redact` (installed as the
  log-record factory), which masks API keys, bearer tokens, JWTs, Stripe secrets,
  passwords and token-like query parameters before any handler sees the text.
* **Sanitised 500s.** An unhandled exception is logged with its traceback and the
  request id; the client gets ``{"detail": "internal error", "code":
  "internal_error", "request_id": ...}`` and nothing else.
* **Metrics.** :data:`metrics` counts events (generation latency per route,
  provider failures, credits moved, auth events). Counts are aggregated in-process
  and flushed every few seconds to store counters (collection ``ops_metrics``
  under the platform account, one record per UTC day), so the numbers are correct
  across container instances. The platform admin reads them at
  ``GET /admin/api/ops/metrics``.
* **Sentry** (optional). With ``SENTRY_DSN`` set and ``sentry-sdk`` installed,
  errors go to Sentry with ``send_default_pii=False`` and the same redaction
  applied to events. ``SENTRY_ENVIRONMENT``, ``SENTRY_TRACES_SAMPLE_RATE``.

Nothing here ever raises into a request because of an observability failure.
"""
from __future__ import annotations

import contextvars
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional

_log = logging.getLogger("adpilot.ops")

# --------------------------------------------------------------------------- #
# Request id
# --------------------------------------------------------------------------- #
_request_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("adpilot_request_id", default=None)
_RID_OK = re.compile(r"^[A-Za-z0-9._:-]{8,64}$")


def request_id() -> Optional[str]:
    """The id of the request being served, or None outside a request."""
    try:
        return _request_id.get()
    except Exception:
        return None


def new_request_id(incoming: Optional[str] = None, cf_ray: Optional[str] = None) -> str:
    for cand in (incoming, cf_ray):
        c = (cand or "").strip()
        if c and _RID_OK.match(c):
            return c
    return secrets.token_hex(8)


# --------------------------------------------------------------------------- #
# Redaction
# --------------------------------------------------------------------------- #
_REDACTIONS: list[tuple[re.Pattern, str]] = [
    # Authorization headers / bearer tokens
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"), r"\1 [REDACTED]"),
    # JWTs (our session cookie, OAuth id tokens)
    (re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}"), "[REDACTED_JWT]"),
    # provider / Stripe / GitHub style keys
    (re.compile(r"\b(sk|rk|pk)_(live|test)_[A-Za-z0-9]{8,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bwhsec_[A-Za-z0-9]{8,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bsk-(?:ant-|proj-|or-)?[A-Za-z0-9_-]{12,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"), "[REDACTED_KEY]"),
    (re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|xox[abpr]-[A-Za-z0-9-]{10,})"), "[REDACTED_KEY]"),
    (re.compile(r"\bEAA[A-Za-z0-9]{20,}"), "[REDACTED_TOKEN]"),          # Meta access tokens
    (re.compile(r"\bre_[A-Za-z0-9]{6,}_[A-Za-z0-9]{12,}"), "[REDACTED_KEY]"),   # Resend
    (re.compile(r"\br8_[A-Za-z0-9]{20,}"), "[REDACTED_KEY]"),                    # Replicate
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:[0-9a-f]{20,}"),
     "[REDACTED_KEY]"),                                                          # fal.ai key_id:secret
    (re.compile(r"\bya29\.[0-9A-Za-z_-]{10,}"), "[REDACTED_TOKEN]"),            # Google OAuth access
    (re.compile(r"(?<![0-9A-Za-z])1//[0-9A-Za-z_-]{20,}"), "[REDACTED_TOKEN]"),  # Google OAuth refresh
    (re.compile(r"\bv1:[A-Za-z0-9_-]{1,32}:[A-Za-z0-9_-]{16,}"), "[SEALED]"),  # crypto.seal output
    # key=value / "key": "value" pairs whose name says secret
    (re.compile(r"(?i)([\"']?(?:password|passwd|secret|api[_-]?key|token|auth[_-]?token|access[_-]?token|refresh[_-]?token|"
                r"client[_-]?secret|authorization|x-cron-secret|setup[_-]?token|code[_-]?verifier|"
                r"id[_-]?token|totp|otp)[\"']?\s*[:=]\s*[\"']?)([^\"'\s&,;}]{3,})"), r"\1[REDACTED]"),
    # token-ish query parameters in URLs
    (re.compile(r"(?i)([?&](?:access_token|token|code|sig|signature|key|state|client_secret)=)[^&\s\"']+"),
     r"\1[REDACTED]"),
]


def redact(text: Any) -> str:
    """``text`` with secrets masked. Safe on any input; never raises."""
    try:
        s = text if isinstance(text, str) else str(text)
    except Exception:
        return "[unprintable]"
    try:
        for rx, rep in _REDACTIONS:
            s = rx.sub(rep, s)
    except Exception:
        return "[redaction failed]"
    return s


_orig_factory = logging.getLogRecordFactory()
_plain_fmt = logging.Formatter()
_factory_installed = False


def _record_factory(*args, **kwargs):
    rec = _orig_factory(*args, **kwargs)
    try:
        msg = rec.getMessage()
        red = redact(msg)
        if red != msg or rec.args:
            rec.msg, rec.args = red, ()
        if rec.exc_info and not rec.exc_text:
            rec.exc_text = redact(_plain_fmt.formatException(rec.exc_info))
        rec.request_id = request_id()
    except Exception:
        pass
    return rec


def install_redaction() -> None:
    """Mask secrets in EVERY log record, whichever handler later writes it."""
    global _factory_installed
    if _factory_installed:
        return
    logging.setLogRecordFactory(_record_factory)
    _factory_installed = True


class JsonFormatter(logging.Formatter):
    """One JSON object per line (Cloudflare Workers Logs / any log drain parses it)."""

    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": redact(record.getMessage()),
        }
        rid = getattr(record, "request_id", None) or request_id()
        if rid:
            out["request_id"] = rid
        for k in ("http", "event"):
            v = getattr(record, k, None)
            if isinstance(v, dict):
                out[k] = v
        if record.exc_info:
            out["exc"] = redact(self.formatException(record.exc_info))[-4000:]
        return json.dumps(out, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    def __init__(self):
        super().__init__("%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "request_id"):
            record.request_id = request_id() or "-"
        record.request_id = record.request_id or "-"
        return redact(super().format(record))


_HANDLER_MARK = "_adpilot_handler"


def _production() -> bool:
    try:
        from .auth import is_production

        return is_production()
    except Exception:
        return False


def configure_logging(force: bool = False) -> None:
    """Attach ONE stream handler to the root logger (idempotent). Leaves any handler
    a test runner installed untouched. ``ADPILOT_LOG_CONFIG=0`` disables it."""
    install_redaction()
    if (os.environ.get("ADPILOT_LOG_CONFIG", "1").strip() in ("0", "false", "no")) and not force:
        return
    root = logging.getLogger()
    if any(getattr(h, _HANDLER_MARK, False) for h in root.handlers):
        return
    fmt = (os.environ.get("ADPILOT_LOG_FORMAT") or ("json" if _production() else "text")).strip().lower()
    h = logging.StreamHandler()
    setattr(h, _HANDLER_MARK, True)
    h.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    root.addHandler(h)
    # uvicorn's own loggers: route them through this handler (redacted, structured)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = []
        lg.propagate = True
    level = (os.environ.get("ADPILOT_LOG_LEVEL") or "INFO").strip().upper()
    logging.getLogger("adpilot").setLevel(getattr(logging, level, logging.INFO))
    if root.level > logging.INFO or root.level == logging.NOTSET:
        root.setLevel(getattr(logging, level, logging.INFO))


def ip_hash(ip: str) -> str:
    """A short keyed hash of a client IP: lets logs correlate one client without
    storing the address."""
    key = (os.environ.get("ADPILOT_AUTH_SECRET") or "adpilot-ip").encode()
    return hmac.new(key, (ip or "").encode(), hashlib.sha256).hexdigest()[:12]


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
METRICS_COLLECTION = "ops_metrics"
_FIELD_BAD = re.compile(r"[^A-Za-z0-9_]")


def _field(name: str) -> str:
    f = _FIELD_BAD.sub("_", str(name or "x"))[:60]
    return f if f[:1].isalpha() else "m_" + f[:58]


class Metrics:
    """Counters aggregated in-process and flushed to store counters in the
    background. ``incr``/``observe`` are cheap and never raise."""

    FLUSH_EVERY_S = 10.0

    def __init__(self):
        self._lock = threading.Lock()
        self._pending: dict[tuple[str, str], float] = {}    # (day, field) -> delta
        self._local: dict[str, float] = {}                  # since process start
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    @staticmethod
    def _day(ts: Optional[float] = None) -> str:
        return datetime.fromtimestamp(ts or time.time(), tz=timezone.utc).strftime("%Y-%m-%d")

    def incr(self, name: str, value: float = 1.0) -> None:
        try:
            f = _field(name)
            v = float(value)
            day = self._day()
            with self._lock:
                self._pending[(day, f)] = self._pending.get((day, f), 0.0) + v
                self._local[f] = self._local.get(f, 0.0) + v
            self._ensure_thread()
        except Exception:
            pass

    def observe_ms(self, name: str, ms: float) -> None:
        """A latency sample: keeps count, sum and a coarse histogram."""
        try:
            ms = max(0.0, float(ms))
            self.incr(name + "_count", 1)
            self.incr(name + "_ms_sum", round(ms, 1))
            for b in (250, 1000, 5000, 15000, 60000):
                if ms <= b:
                    self.incr(f"{name}_le_{b}", 1)
                    break
            else:
                self.incr(name + "_le_inf", 1)
        except Exception:
            pass

    def local_snapshot(self) -> dict:
        with self._lock:
            return dict(sorted(self._local.items()))

    def reset(self) -> None:
        with self._lock:
            self._pending.clear()
            self._local.clear()

    def flush(self) -> int:
        """Write pending deltas to the store. Returns how many fields were written.
        On a store failure the deltas are kept for the next flush."""
        with self._lock:
            batch, self._pending = self._pending, {}
        if not batch:
            return 0
        written = 0
        try:
            from .store import get_store
            from .store.records import PLATFORM

            store = get_store()
            for (day, f), delta in batch.items():
                store.add_counter(METRICS_COLLECTION, day, f, delta, PLATFORM)
                written += 1
        except Exception as e:
            with self._lock:   # keep what was not written
                for i, (k, d) in enumerate(batch.items()):
                    if i >= written:
                        self._pending[k] = self._pending.get(k, 0.0) + d
            _log.warning("metrics flush failed (%s); will retry", type(e).__name__)
        return written

    def _ensure_thread(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        if os.environ.get("ADPILOT_METRICS_FLUSH", "1").strip() in ("0", "false", "no"):
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._run, name="adpilot-metrics", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self.FLUSH_EVERY_S):
            self.flush()

    def read(self, days: int = 7) -> dict:
        """Platform-wide totals per UTC day from the store (newest first)."""
        from .store import get_store
        from .store.records import PLATFORM

        store = get_store()
        out = {}
        now = time.time()
        for i in range(max(1, min(int(days), 90))):
            day = self._day(now - i * 86400)
            try:
                out[day] = store.get_counters(METRICS_COLLECTION, day, PLATFORM) or {}
            except Exception as e:
                out[day] = {"_error": type(e).__name__}
        return out


metrics = Metrics()

# Routes whose latency is a "generation" metric (prefix match on the path).
_TIMED_ROUTES = (("/generate", "gen_copy_image"), ("/video", "gen_video"), ("/autopilot/launch", "gen_launch"),
                 ("/creatives/", "gen_render"), ("/brands/extract", "scrape_extract"))


def _route_metric(path: str) -> Optional[str]:
    for prefix, name in _TIMED_ROUTES:
        if path == prefix or path.startswith(prefix.rstrip("/") + "/") or (prefix.endswith("/") and path.startswith(prefix)):
            if name == "gen_render" and not path.endswith("/render"):
                return None
            return name
    if re.match(r"^/brands/[^/]+/map$", path):
        return "scrape_map"
    return None


# --------------------------------------------------------------------------- #
# Sentry (optional)
# --------------------------------------------------------------------------- #
_sentry_on = False


def _scrub_event(event, _hint=None):
    try:
        req = event.get("request") or {}
        for k in ("cookies", "data", "query_string"):
            req.pop(k, None)
        hdrs = req.get("headers") or {}
        for k in list(hdrs):
            if k.lower() in ("cookie", "authorization", "x-cron-secret", "stripe-signature", "x-api-key"):
                hdrs[k] = "[REDACTED]"
        return json.loads(redact(json.dumps(event, default=str)))
    except Exception:
        return event


def init_sentry() -> bool:
    global _sentry_on
    dsn = (os.environ.get("SENTRY_DSN") or "").strip()
    if not dsn or _sentry_on:
        return _sentry_on
    try:
        import sentry_sdk  # optional dependency
    except Exception:
        _log.warning("SENTRY_DSN is set but sentry-sdk is not installed; error reporting is off")
        return False
    try:
        rate = float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0") or 0)
    except ValueError:
        rate = 0.0
    try:
        from . import __version__

        sentry_sdk.init(dsn=dsn, send_default_pii=False, traces_sample_rate=rate,
                        environment=os.environ.get("SENTRY_ENVIRONMENT") or os.environ.get("ADPILOT_ENV") or "production",
                        release=f"adpilot@{__version__}", before_send=_scrub_event,
                        max_request_body_size="never", include_local_variables=False)
        _sentry_on = True
    except Exception as e:
        _log.warning("sentry init failed: %s", type(e).__name__)
    return _sentry_on


def capture_exception(exc: BaseException) -> None:
    if not _sentry_on:
        return
    try:
        import sentry_sdk

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("request_id", request_id() or "")
            scope.capture_exception(exc)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Public error helper (stable codes, detail logged server-side)
# --------------------------------------------------------------------------- #
def public_error(status: int, code: str, message: str, exc: Optional[BaseException] = None):
    """An HTTPException that tells the client a stable ``code`` and a fixed message
    (plus the request id), while the real cause goes to the log. Use instead of
    echoing ``str(e)`` to the browser."""
    from fastapi import HTTPException

    rid = request_id()
    if exc is not None:
        _log.warning("%s (%s): %s: %s", code, rid, type(exc).__name__, exc)
    return HTTPException(status, message + (f" (ref {rid})" if rid else ""),
                         headers={"X-AdPilot-Code": code})


def action_error(action: str, exc: BaseException, code: str = "action_failed"):
    """For a broad ``except Exception`` around a generation step: a ValueError /
    LookupError raised by our own code is a message meant for the user and is kept;
    anything else (provider bodies, network errors, bugs) becomes a stable ``code``
    plus the request id, and the real cause goes to the log."""
    from fastapi import HTTPException

    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, (ValueError, LookupError)) and type(exc).__module__.startswith(("adpilot", "builtins")):
        return HTTPException(400, f"{action} failed: {exc}"[:500], headers={"X-AdPilot-Code": code})
    if type(exc).__name__ in ("LLMAllFailed", "LLMError"):
        return public_error(503, "ai_unavailable", f"{action} failed: the AI service is unavailable right now", exc)
    return public_error(400, code, f"{action} failed", exc)


def fetch_error(action: str, exc: BaseException):
    """``public_error`` for a failed read of a user-supplied website: a stable code
    and a short reason, never the raw exception (which can carry internal hosts,
    resolver answers or provider bodies)."""
    name = type(exc).__name__
    try:
        from .netguard import UnsafeURLError
    except Exception:  # pragma: no cover
        UnsafeURLError = ()  # type: ignore
    try:
        import requests as _rq

        timeout_t, conn_t, http_t = _rq.Timeout, _rq.ConnectionError, _rq.HTTPError
    except Exception:  # pragma: no cover
        timeout_t = conn_t = http_t = ()  # type: ignore
    if UnsafeURLError and isinstance(exc, UnsafeURLError):
        return public_error(400, "blocked_address", f"could not {action}: only public websites can be read", exc)
    if timeout_t and isinstance(exc, timeout_t):
        return public_error(400, "site_timeout", f"could not {action}: the site took too long to answer", exc)
    if conn_t and isinstance(exc, conn_t):
        return public_error(400, "site_unreachable", f"could not {action}: the site could not be reached", exc)
    if http_t and isinstance(exc, http_t):
        status = getattr(getattr(exc, "response", None), "status_code", None)
        return public_error(400, "site_error", f"could not {action}: the site answered with an error"
                            + (f" (HTTP {int(status)})" if isinstance(status, int) else ""), exc)
    if name in ("LLMAllFailed", "LLMError"):
        return public_error(503, "ai_unavailable", f"could not {action}: the AI service is unavailable right now", exc)
    return public_error(400, "read_failed", f"could not {action}", exc)


# --------------------------------------------------------------------------- #
# The middleware
# --------------------------------------------------------------------------- #
_access = logging.getLogger("adpilot.access")


def _client_ip(request) -> str:
    from .request_ctx import client_ip

    return client_ip(request.headers, request.client.host if request.client else None)


def install(app) -> None:
    """Wire logging, request ids, the access log, metrics and the 500 handler into
    ``app``. Call once, AFTER the app's other middleware is declared, so this one is
    the outermost layer and sees every response (and every crash)."""
    if getattr(app.state, "_adpilot_obs", False):
        return
    app.state._adpilot_obs = True
    configure_logging()
    init_sentry()

    from fastapi.responses import JSONResponse

    @app.exception_handler(Exception)
    async def _internal_error(request, exc):
        """Starlette's ServerErrorMiddleware calls this for any unhandled exception:
        the client sees a fixed message and the request id, never the exception."""
        rid = getattr(request.state, "request_id", None) or request_id() or new_request_id()
        return JSONResponse({"detail": "internal error", "code": "internal_error", "request_id": rid},
                            status_code=500, headers={"X-Request-ID": rid, "Cache-Control": "no-store",
                                                      "X-Content-Type-Options": "nosniff"})

    @app.middleware("http")
    async def _observe(request, call_next):
        rid = new_request_id(request.headers.get("x-request-id"), request.headers.get("cf-ray"))
        token = _request_id.set(rid)
        request.state.request_id = rid
        t0 = time.perf_counter()
        status = 500
        try:
            try:
                response = await call_next(request)
            except Exception as exc:  # unhandled: log it here; _internal_error answers the client
                _log.error("unhandled error on %s %s", request.method, request.url.path, exc_info=True)
                capture_exception(exc)
                metrics.incr("http_500_unhandled")
                raise
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            ms = (time.perf_counter() - t0) * 1000
            path = request.url.path
            try:
                name = _route_metric(path) if request.method == "POST" else None
                if name:
                    metrics.observe_ms(name, ms)
                    if status >= 500:
                        metrics.incr(name + "_5xx")
                if status >= 500:
                    metrics.incr("http_5xx")
                elif status == 429:
                    metrics.incr("http_429")
                if not path.startswith(("/static/", "/health")):
                    user = getattr(request.state, "user", None) or {}
                    _access.info("%s %s %s %.0fms", request.method, path, status, ms,
                                 extra={"http": {"method": request.method, "path": path, "status": status,
                                                 "ms": round(ms, 1), "account": user.get("accountId"),
                                                 "ip": ip_hash(_client_ip(request))}})
            except Exception:
                pass
            _request_id.reset(token)
