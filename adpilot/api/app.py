"""FastAPI service exposing AdPilot.

Mount this in front of the cyprus-lifestyle backend (as a Vercel Python function,
a container, or any ASGI host). Copy generation is cheap and serverless-friendly;
image/video rendering needs Chromium + ffmpeg, so run rendering on a worker/host
that has them (see README > Deployment). The endpoints degrade gracefully: if
rendering isn't available, ``/generate`` still returns copy.

All money-moving endpoints are dry-run by default. Going live requires
``dry_run=false`` AND ``confirm_token`` == ``ADPILOT_LIVE_CONFIRM``.
"""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .. import __version__
from .. import auth
from .. import brand_memory as _brand_memory
from .. import gallery, request_ctx
from ..shield import provenance as _provenance
from ..config import get_settings, load_brands
from ..generate import generate_adset
from ..generate.copy import generate_copy
from ..models import AdRequest, AdSet, BrandColor, BrandProfile, Objective, slugify
from ..platforms.specs import PLATFORM_SPECS
from ..providers.llm import get_llm
from ..store import get_store
from .schemas import (
    BrandUpsert,
    ConnectRequest,
    ExtractRequest,
    GenerateRequest,
    LaunchRequest,
    LinkAnalyzeRequest,
    MapBuildRequest,
    MapSaveRequest,
    OptimizeRequest,
    VideoRequest,
)

app = FastAPI(title="AdPilot", version=__version__,
              description="Your in-house AI marketing team: brand -> ads -> autopilot.",
              docs_url=None, redoc_url=None, openapi_url=None)  # product, not a public API playground; frees /docs for the docs page


# --------------------------------------------------------------------------- #
# Multi-user auth (Phase 3): one middleware enforces roles by route. The app is
# "bootstrap-open" while no users exist, so the very first visit can create the
# owner account (and so existing API tests keep working with no users set up).
# --------------------------------------------------------------------------- #
import logging as _logging

_log = _logging.getLogger("adpilot")

try:  # warn at startup when the pinned Meta API version is near (or past) retirement
    from ..meta_graph import log_version_warning as _meta_version_warning

    _meta_version_warning()
except Exception:  # pragma: no cover - a warning must never stop the app
    pass

_PUBLIC_PATHS = {"/", "/app", "/admin", "/docs", "/help", "/health", "/readyz", "/favicon.ico"}
# ONLY these auth endpoints are public. /auth/users* are admin (owner-only) and must
# NOT be exempted — otherwise anyone could list users, change roles or delete them.
_AUTH_PUBLIC = {"/auth/config", "/auth/me", "/auth/signup", "/auth/login", "/auth/logout"}


from .deps import register_public_path as _register_public_path  # noqa: E402

# The scheduler runner (a cron) has no session cookie; it authenticates with a shared
# secret checked inside the endpoint.
_register_public_path("/publish/run-due")

_PLATFORM_ADMIN_PATHS = {"/providers", "/settings", "/costs", "/connections/facebook/config"}
_PLATFORM_ADMIN_PREFIXES = ("/diag", "/admin/api", "/auth/users", "/usage")


def _required_role(method: str, path: str) -> str:
    """What a request needs: a role in the account ladder (viewer < member < owner),
    ``platform_admin`` for the operator console, or ``perm:<capability>`` for an action
    an account owner can delegate to a member. The owner always satisfies a ``perm:``
    gate; a member satisfies it only if granted that permission."""
    # The platform operator's console + diagnostics are platform-admin only — an
    # account owner must never reach another tenant's data or platform-wide controls.
    # That includes the HOUSE configuration: platform API keys (/settings), the
    # platform-wide spend meter and cap (/usage*), cost/margin data (/costs), the
    # provider chain, the platform Meta app, and the global user list (/auth/users*).
    if path in _PLATFORM_ADMIN_PATHS or path.startswith(_PLATFORM_ADMIN_PREFIXES):
        return "platform_admin"
    # --- account-owner actions that can be delegated to a member (capability gates) --- #
    if path.startswith("/account/members") or path.startswith("/account/invites"):
        return "viewer" if method == "GET" else "perm:members.manage"   # view team / manage it
    if (path.startswith("/account/keys") or path.startswith("/account/providers")
            or path.startswith("/account/api-keys")) and method in ("POST", "DELETE"):
        return "perm:keys.manage"                    # BYO API keys / engines (owner unless granted)
    if path == "/account/topup" and method == "POST":
        return "perm:tokens.add"                      # buy / top up credits
    if path == "/account/plan" and method == "POST":
        return "perm:billing.plan"                    # upgrade / downgrade
    # connecting/disconnecting a social account is an account-owner action — the OAuth
    # start and callback GETs included (they replace the publishing connection)
    if path.startswith("/connections") and method in ("POST", "DELETE"):
        return "owner"
    if path in ("/connections/facebook/oauth/start", "/connections/facebook/callback"):
        return "owner"
    # any other account config change stays owner-level
    if path.startswith("/account/") and method in ("POST", "DELETE"):
        return "owner"
    # creating / editing campaigns, brands, autopilot, publishing → campaigns.manage
    if method == "POST" and path in ("/generate", "/video"):
        return "perm:campaigns.manage"
    if path.startswith("/autopilot/"):
        return "perm:campaigns.manage"
    if path == "/publish" and method == "POST":
        return "perm:campaigns.manage"
    if path == "/media/upload" and method == "POST":
        return "perm:campaigns.manage"
    if path.startswith("/publish") and method == "DELETE":
        return "perm:campaigns.manage"
    if path.startswith("/brands") and method in ("POST", "PUT", "DELETE"):
        return "perm:campaigns.manage"
    if path in ("/history", "/history/variant") and method == "DELETE":
        return "perm:campaigns.manage"                # erase a generated campaign
    return "viewer"


import re as _re

# Paid / mutating work that an inactive subscription (canceled, past-due beyond the
# grace period, or on admin hold) may not start. Checked for every non-platform-admin.
_PAID_EXACT = {"/generate", "/video", "/publish", "/brands/extract", "/brands/extract-business",
               "/media/upload"}
_PAID_BRAND_SUB = _re.compile(r"^/brands/[^/]+/(map|business|analyze-link|languages)$")


def _is_paid_route(method: str, path: str) -> bool:
    if method != "POST":
        return False
    return path in _PAID_EXACT or path.startswith("/autopilot/") or bool(_PAID_BRAND_SUB.match(path))


async def _check_account_active(user: dict):
    """None when the user's account may proceed, else the JSON refusal."""
    from starlette.concurrency import run_in_threadpool
    from .. import accounts as _accounts

    try:
        acct = await run_in_threadpool(_accounts.get_or_create, _accounts.current_account_id(user))
        _accounts.assert_active(acct)
    except _accounts.AccountInactive as e:
        return JSONResponse({"detail": e.detail, "code": "account_inactive"}, status_code=e.status_code)
    except _accounts.AccountStoreError as e:
        _log.error("account check failed: %s", e)
        return JSONResponse({"detail": "the service is temporarily unavailable — please try again shortly",
                             "code": "store_unavailable"}, status_code=503)
    return None


# Paths whose first segment after the prefix is a brand slug (agency client access).
_BRAND_PATH = _re.compile(r"^/(?:brands|memory|radar|expand)/([^/]+)")
_NOT_BRAND_SEGMENTS = frozenset({"extract", "extract-business", "markets", "holidays"})
_BRAND_BODY_MAX = 1_000_000          # JSON bodies larger than this are not inspected here


async def _brand_refs(request: Request, path: str, method: str) -> list[str]:
    """The brand slugs a request names: a ``/brands|memory|radar|expand/{slug}`` path,
    a ``?brand=`` query parameter, and a top-level ``brand`` in a JSON body (bodies up
    to 1 MB; the route still checks its own brand as the second layer)."""
    import json as _json

    out: list[str] = []
    m = _BRAND_PATH.match(path)
    if m and m.group(1) not in _NOT_BRAND_SEGMENTS:
        out.append(m.group(1))
    q = request.query_params.get("brand")
    if q:
        out.append(q)
    if method in ("POST", "PUT", "PATCH") and \
            (request.headers.get("content-type") or "").split(";")[0].strip() == "application/json":
        try:
            size = int(request.headers.get("content-length") or "0")
        except ValueError:
            size = 0
        if 0 < size <= _BRAND_BODY_MAX:
            try:
                body = _json.loads(await request.body() or b"null")
            except (ValueError, UnicodeDecodeError):
                body = None
            if isinstance(body, dict) and isinstance(body.get("brand"), str) and body["brand"]:
                out.append(body["brand"])
    return out


@app.middleware("http")
async def _auth_guard(request: Request, call_next):
    path, method = request.url.path, request.method
    from .. import request_ctx
    request_ctx.set_account(None)   # default workspace until a signed-in user is resolved
    # CSRF: a state-changing request from a browser always carries an Origin header;
    # if it's present it must match this host. Cross-site forgeries are blocked;
    # non-browser callers (Stripe webhook, the cron, server-to-server) send no Origin
    # and are unaffected. Covers every mutating route, auth included.
    if method in ("POST", "PUT", "DELETE", "PATCH"):
        origin = request.headers.get("origin")
        if origin:
            from urllib.parse import urlparse as _urlparse
            import os as _os
            o = _urlparse(origin).netloc.lower()
            # Same-origin is normally Origin == Host. Behind a reverse proxy / Cloudflare
            # Worker -> Container the Host the app sees can be an internal address, so also
            # accept the forwarded host and any operator-allowlisted origins
            # (ADPILOT_ALLOWED_ORIGINS="host1,host2"). SameSite=Lax cookies stay the primary
            # CSRF defence; this origin check is defence-in-depth and must not false-positive
            # on a legitimate same-site POST behind the proxy (that was blocking signup/login).
            allowed = set()
            for h in (request.headers.get("host", ""), request.headers.get("x-forwarded-host", "")):
                h = (h or "").split(",")[0].strip().lower()
                if h:
                    allowed.add(h)
            for a in (_os.environ.get("ADPILOT_ALLOWED_ORIGINS", "") or "").split(","):
                a = a.strip().lower()
                if a:
                    allowed.add(_urlparse(a if "//" in a else "//" + a).netloc.lower() or a)
            if o and o not in allowed:
                return JSONResponse({"detail": "cross-origin request blocked"}, status_code=403)
            if not o:   # "Origin: null" (sandboxed frame, opaque redirect) is never same-origin
                return JSONResponse({"detail": "cross-origin request blocked"}, status_code=403)
        # Fetch metadata: a browser marks a cross-site request; refuse it even when no
        # Origin header was sent. Non-browser callers send no Sec-Fetch-Site.
        if (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":
            return JSONResponse({"detail": "cross-origin request blocked"}, status_code=403)
    if method == "OPTIONS" or path in _PUBLIC_PATHS or path in _AUTH_PUBLIC:
        return await call_next(request)
    # Paths registered public by a router (deps.register_public_path): cron runners,
    # webhooks, OAuth callbacks, static assets. No session is required, but a valid
    # one is attached (optional auth) so the endpoint can bind work to the caller.
    from .deps import is_public_path as _is_public_path

    if _is_public_path(path):
        from ..auth import COOKIE_NAME as _CK, authenticate_token as _auth_tok

        tok = request.cookies.get(_CK)
        if tok:
            try:
                u = await run_in_threadpool(_auth_tok, tok)
            except Exception:
                u = None
            if u:
                from .. import accounts as _acc

                request.state.user = u
                request_ctx.set_account(_acc.current_account_id(u))
        return await call_next(request)
    from ..users import bootstrap_state

    try:
        # store calls are blocking: run them off the event loop. After the first user
        # exists the state is cached in-process, so this is no longer a store read.
        _state = await run_in_threadpool(bootstrap_state)
    except Exception as e:  # the data store is down — fail CLEARLY, not with an opaque 500
        _log.error("auth guard: data store unreachable: %s", e, exc_info=True)
        return JSONResponse({"detail": "the service is temporarily unavailable (data store unreachable)",
                             "code": "store_unavailable"}, status_code=503)
    need = _required_role(method, path)
    if _state == "open" and need != "platform_admin":
        # bootstrap-open until the first owner signs up — but never for the platform
        # configuration (house keys, Meta app, diagnostics): those need a real admin.
        return await call_next(request)
    from ..auth import COOKIE_NAME, authenticate_token, role_at_least, is_platform_admin, has_permission

    try:
        user = await run_in_threadpool(authenticate_token, request.cookies.get(COOKIE_NAME))
    except Exception as e:
        _log.error("auth guard: user lookup failed: %s", e, exc_info=True)
        return JSONResponse({"detail": "the service is temporarily unavailable (data store unreachable)",
                             "code": "store_unavailable"}, status_code=503)
    if not user:
        return JSONResponse({"detail": "sign in required"}, status_code=401)
    if need == "platform_admin":
        if not is_platform_admin(user):
            return JSONResponse({"detail": "platform admin only"}, status_code=403)
        from ..mfa import enforced_for_admins as _mfa_enforced

        if not user.get("mfa") and _mfa_enforced():
            return JSONResponse({"detail": "sign in with two-factor authentication to use the admin console "
                                           "(set it up under Settings > Security)", "code": "mfa_required"},
                                status_code=403, headers={"X-AdPilot-Code": "mfa_required"})
    elif need.startswith("perm:"):
        cap = need[5:]
        # owner has every capability; a member needs it granted; platform admin oversees all
        if not (is_platform_admin(user) or has_permission(user, cap)):
            return JSONResponse({"detail": f"your role isn't allowed to {cap}"}, status_code=403)
    elif not (is_platform_admin(user) or role_at_least(user.get("role"), need)):
        # A platform admin oversees everything; otherwise the account role must suffice.
        return JSONResponse({"detail": f"this action needs the {need} role"}, status_code=403)
    request.state.user = user
    from .. import accounts as _accounts
    request_ctx.set_account(_accounts.current_account_id(user))   # scope content to this tenant
    if user.get("role") != "owner" and not is_platform_admin(user):
        # agency: a member limited to some clients only reaches those clients' brands —
        # whether the brand is in the path, the query string or a JSON body
        slugs = await _brand_refs(request, path, method)
        if slugs:
            from .. import clients as _clients

            for _slug in slugs:
                if not await run_in_threadpool(_clients.brand_allowed, user, _slug):
                    return JSONResponse({"detail": f"unknown brand '{_slug[:60]}'"}, status_code=404)
    if _is_paid_route(method, path) and not is_platform_admin(user):
        refusal = await _check_account_active(user)
        if refusal is not None:
            return refusal
    return await call_next(request)


# --------------------------------------------------------------------------- #
# Security headers — applied to every response (defense-in-depth).
# No response allows inline script: rendered pages (studio, admin, landing, docs,
# help) carry a per-response nonce policy set by adpilot/csp.py, and everything else
# gets csp.DEFAULT (same-origin external scripts only, script-src-attr 'none').
# style-src keeps 'unsafe-inline' (inline style attributes; cannot run script).
# Framing, plugins, base-uri and form targets are locked down. See SECURITY_AUDIT.md.
# --------------------------------------------------------------------------- #
from ..csp import DEFAULT as _CSP  # noqa: E402


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h.setdefault("Content-Security-Policy", _CSP)
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), browsing-topics=()")
    h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if _request_is_https(request):
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


def _request_is_https(request: Request) -> bool:
    """Whether the browser reached us over https: the request scheme itself, the edge's
    X-Forwarded-Proto (the Cloudflare Worker sets it from the public URL), or an https
    ADPILOT_PUBLIC_ORIGIN. Used for the Secure cookie flag and HSTS."""
    import os as _os

    if request.url.scheme == "https":
        return True
    xfp = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if xfp == "https":
        return True
    return (_os.environ.get("ADPILOT_PUBLIC_ORIGIN", "") or "").strip().lower().startswith("https://")


from ..accounts import AccountStoreError as _AccountStoreError  # noqa: E402
from ..observability import action_error as _action_error, fetch_error as _fetch_error  # noqa: E402


@app.exception_handler(_AccountStoreError)
async def _account_store_error(request: Request, exc: Exception):
    """A subscription read/write failed: answer 503 — never fall back to a blank record."""
    _log.error("account store error on %s: %s", request.url.path, exc)
    return JSONResponse({"detail": "the service is temporarily unavailable — please try again shortly",
                         "code": "store_unavailable"}, status_code=503)


from ..entitlements import EntitlementError as _EntitlementError  # noqa: E402


@app.exception_handler(_EntitlementError)
async def _entitlement_error(request: Request, exc: Exception):
    """Plan / quota / store failures from entitlements.py: 402 (not in plan, quota
    exhausted), 402/403 (inactive account) or 503 (billing store unavailable). The
    machine-readable reason is in ``code``."""
    if getattr(exc, "status_code", 500) >= 500:
        _log.error("entitlements store error on %s: %s", request.url.path, exc)
    return JSONResponse({"detail": getattr(exc, "detail", "not allowed"), "code": getattr(exc, "code", "")},
                        status_code=getattr(exc, "status_code", 402),
                        headers={"X-AdPilot-Code": getattr(exc, "code", "")})


from starlette.exceptions import HTTPException as _StarletteHTTPException  # noqa: E402

# Codes for user-facing errors raised without one (the studio translates a code via
# its i18n table, ``err.code.<code>``, and falls back to the English ``detail``).
_STATUS_CODES = {429: "rate_limited"}


@app.exception_handler(_StarletteHTTPException)
async def _http_error_with_code(request: Request, exc: Exception):
    """Every error keeps its English ``detail``; when the error has a stable machine
    code (``detail.code``, the ``X-AdPilot-Code`` header, or a default for the
    status) it is also returned as a top-level ``code`` and in the header."""
    from fastapi.exception_handlers import http_exception_handler

    headers = dict(getattr(exc, "headers", None) or {})
    detail = getattr(exc, "detail", None)
    code = str(detail.get("code") or "") if isinstance(detail, dict) else ""
    code = code or headers.get("X-AdPilot-Code", "") or _STATUS_CODES.get(getattr(exc, "status_code", 0), "")
    if not code:
        return await http_exception_handler(request, exc)
    headers["X-AdPilot-Code"] = code
    return JSONResponse({"detail": detail, "code": code}, status_code=exc.status_code, headers=headers)


# --------------------------------------------------------------------------- #
# Per-request LLM configs and per-account generation rate limits
# --------------------------------------------------------------------------- #
def _request_router(llm_list, *, none_if_absent: bool = False):
    """The LLM router for a request. A caller-supplied chain is validated first
    (house keys only run the allow-listed default models; BYO keys bring their own)."""
    from ..providers.llm import LLMConfigRejected, check_request_configs

    if not llm_list:
        return None if none_if_absent else get_llm()
    try:
        cfgs = check_request_configs(llm_list)
    except LLMConfigRejected as e:
        raise HTTPException(400, str(e))
    return get_llm(configs=cfgs)


_GEN_RATE = {"generate": ("ADPILOT_RATE_GENERATE_PER_MIN", 10),
             "video": ("ADPILOT_RATE_VIDEO_PER_MIN", 4),
             "launch": ("ADPILOT_RATE_LAUNCH_PER_MIN", 4),
             # site reads (extract, map, analyse a link, languages, business details)
             "scrape": ("ADPILOT_RATE_SCRAPE_PER_MIN", 8)}


def _account_rate_limit(request: Request, kind: str) -> None:
    """Per-account (tenant) sliding-window limit on the expensive endpoints."""
    import os as _os

    from .. import accounts, ratelimit

    env, default = _GEN_RATE[kind]
    try:
        limit = max(1, int(_os.environ.get(env, "") or default))
    except ValueError:
        limit = default
    aid = accounts.current_account_id(getattr(request.state, "user", None))
    if not ratelimit.allow(f"{kind}:{aid}", limit):
        raise HTTPException(429, "too many requests for this account — try again in a minute")


@app.get("/health")
def health():
    """Liveness (PUBLIC, no secrets). ``svg_logo`` says whether this container can
    rasterise SVG logos (``resvg``), so a website whose logo is an SVG gets it on every
    creative; it is what the live check after a deploy looks at."""
    from ..render import logo as _logo

    return {"status": "ok", "version": __version__, "svg_logo": _logo.svg_available()}


@app.get("/readyz")
def readyz():
    """Readiness probe (PUBLIC, no secrets): is the data store actually reachable and
    usable? ``status`` ∈ ok | unreachable | unauthorized | misconfigured |
    function_missing | error. Returns 200 when ready, 503 otherwise. The public view is
    deliberately minimal (no raw error text); the full detail is on the platform-admin
    ``/diag`` endpoint and in the logs."""
    from ..store import get_store

    try:
        h = get_store().health()
    except Exception as e:  # e.g. CONVEX_URL unset
        h = {"backend": "unknown", "ready": False, "status": "error", "detail": type(e).__name__}
    if not h.get("ready"):
        _log.warning("readyz: store not ready: %s", {k: v for k, v in h.items() if k != "ready"})
    public = {"ready": bool(h.get("ready")), "status": h.get("status") or ("ok" if h.get("ready") else "error"),
              "backend": h.get("backend")}
    return JSONResponse(public, status_code=200 if public["ready"] else 503)


# --------------------------------------------------------------------------- #
# Auth endpoints (login / signup / session / team management)
# --------------------------------------------------------------------------- #
def _client_ip(request: Request) -> str:
    """Caller IP: CF-Connecting-IP, X-Forwarded-For only with ADPILOT_TRUST_XFF=1, else
    the socket peer (``request_ctx.client_ip``)."""
    from ..request_ctx import client_ip

    return client_ip(request.headers, request.client.host if request.client else None)


def _set_session(request: Request, response: Response, user: dict, *, mfa: bool = False) -> None:
    from ..auth import COOKIE_NAME, _TOKEN_TTL, make_token

    response.set_cookie(
        COOKIE_NAME, make_token(user, mfa=mfa), max_age=_TOKEN_TTL, httponly=True,
        samesite="lax", secure=_request_is_https(request), path="/",
    )


def _require_sessions_available() -> None:
    """Refuse sign-up / sign-in up front (before any account is created) when the server
    can't sign sessions — production without ADPILOT_AUTH_SECRET."""
    from ..auth import sessions_available

    if not sessions_available():
        _log.error("sessions disabled: ADPILOT_AUTH_SECRET is not configured for production")
        raise HTTPException(503, "sign-in is temporarily unavailable (server not fully configured)")


@app.get("/auth/config")
def auth_config():
    """Public: whether the app needs first-run owner setup, and if signup is open."""
    from ..auth import signup_open
    from ..users import bootstrap_state

    try:
        state = bootstrap_state()
    except Exception as e:  # store down — report it instead of guessing "no setup needed"
        _log.error("auth/config: data store unreachable: %s", e, exc_info=True)
        return JSONResponse({"store_unavailable": True, "needs_setup": False, "open_signup": signup_open()},
                            status_code=503)
    return {"needs_setup": state == "open", "open_signup": signup_open()}


@app.get("/auth/me")
def auth_me(request: Request):
    from ..auth import COOKIE_NAME, authenticate_token

    u = authenticate_token(request.cookies.get(COOKIE_NAME))
    if not u:
        raise HTTPException(401, "not signed in")
    return u


@app.post("/auth/signup")
def auth_signup(payload: dict, request: Request, response: Response):
    from .. import ratelimit
    from ..auth import AuthError, signup
    from ..users import public

    if not ratelimit.allow(f"signup:{_client_ip(request)}", 5):
        raise HTTPException(429, "too many sign-up attempts — try again in a minute")
    _require_sessions_available()
    from .. import consent as _consent
    from ..users import bootstrap_state as _bs

    given = _consent.from_signup(payload, request.cookies.get(_consent.COOKIE))
    try:
        first_run = _bs() == "open"
    except Exception:
        first_run = False
    if not given and _consent.required() and not first_run:
        raise HTTPException(400, "accept the terms of service and privacy policy to create an account",
                            headers={"X-AdPilot-Code": "consent_required"})
    try:
        rec = signup(payload.get("email", ""), payload.get("password", ""), payload.get("name"),
                     setup_token=payload.get("setup_token", ""), consent=given)
    except AuthError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # store down — clear 503; the real cause goes to the logs + /readyz
        _log.error("signup failed (data store error): %s", e, exc_info=True)
        raise HTTPException(503, "the service is temporarily unavailable — please try again shortly")
    _set_session(request, response, rec)
    response.delete_cookie(_consent.COOKIE, path="/auth/")
    return public(rec)


@app.post("/auth/login")
def auth_login(payload: dict, request: Request, response: Response):
    from .. import ratelimit
    from ..auth import AuthError, login
    from ..users import public

    ip, email = _client_ip(request), (payload.get("email", "") or "").strip().lower()
    # Brute-force guard (adpilot/ratelimit.py): a request cap per IP, and progressive
    # delays per (email, IP) pair and per IP after failures. Never a hard per-email
    # lock, so nobody can keep a known user locked out from elsewhere.
    if not ratelimit.allow(f"login-ip:{ip}", 10):
        raise HTTPException(429, "too many attempts — try again in a minute")
    wait = ratelimit.login_wait(email, ip)
    if wait:
        raise HTTPException(429, f"too many failed attempts — try again in {wait} seconds",
                            headers={"Retry-After": str(wait)})
    _require_sessions_available()
    try:
        rec = login(email, payload.get("password", ""))
    except AuthError as e:
        ratelimit.login_failed(email, ip)
        raise HTTPException(401, str(e))
    except Exception as e:  # store down — clear 503; the real cause goes to the logs + /readyz
        _log.error("login failed (data store error): %s", e, exc_info=True)
        raise HTTPException(503, "the service is temporarily unavailable — please try again shortly")
    from .. import mfa as _mfa

    try:
        has_mfa = _mfa.is_enabled(rec["id"])
    except Exception as e:
        _log.error("login failed (MFA store error): %s", e)
        raise HTTPException(503, "the service is temporarily unavailable — please try again shortly")
    if has_mfa:
        code = str(payload.get("totp") or payload.get("code") or "").strip()
        if not code:
            raise HTTPException(401, MFA_PROMPT, headers={"X-AdPilot-Code": "mfa_required"})
        if not _mfa.verify(rec["id"], code):
            ratelimit.login_failed(email, ip)
            raise HTTPException(401, "that authenticator code isn't right", headers={"X-AdPilot-Code": "mfa_invalid"})
    ratelimit.login_succeeded(email, ip)
    _set_session(request, response, rec, mfa=has_mfa)
    return public(rec)


MFA_PROMPT = "Enter the 6-digit code from your authenticator app."


@app.post("/auth/logout")
def auth_logout(response: Response):
    from ..auth import COOKIE_NAME

    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


def _owners_in_account(account_id) -> int:
    from ..users import list_users

    return len([u for u in list_users()
                if u.get("role") == "owner" and u.get("accountId") == account_id])


def _guard_user_change(request: Request, rec: dict) -> None:
    """Only a platform admin may change or remove a platform-admin user (the route is
    already platform-admin only; this keeps the rule if the gate ever changes)."""
    from ..auth import is_platform_admin

    me = getattr(request.state, "user", None)
    if rec.get("platformAdmin") and not (me and is_platform_admin(me)):
        raise HTTPException(403, "only a platform admin can change a platform admin")


@app.get("/auth/users")
def auth_users():
    """Platform-admin only (enforced by the middleware): list every user."""
    from ..users import list_users, public

    return {"users": [public(u) for u in list_users()]}


@app.post("/auth/users/{uid}/role")
def auth_set_role(uid: str, payload: dict, request: Request):
    from ..auth import ROLES
    from ..users import get_user_by_id, public, set_role

    role = (payload or {}).get("role")
    if role not in ROLES:
        raise HTTPException(400, f"role must be one of {list(ROLES)}")
    rec = get_user_by_id(uid)
    if not rec:
        raise HTTPException(404, "user not found")
    _guard_user_change(request, rec)
    if rec.get("role") == "owner" and role != "owner" and _owners_in_account(rec.get("accountId")) <= 1:
        raise HTTPException(400, "can't change the last owner's role in this account")
    return public(set_role(rec["email"], role))


@app.delete("/auth/users/{uid}")
def auth_delete_user(uid: str, request: Request):
    from ..users import delete_user, get_user_by_id

    rec = get_user_by_id(uid)
    if not rec:
        raise HTTPException(404, "user not found")
    me = getattr(request.state, "user", None)
    if me and me.get("id") == uid:
        raise HTTPException(400, "you can't remove your own account")
    _guard_user_change(request, rec)
    if rec.get("role") == "owner" and _owners_in_account(rec.get("accountId")) <= 1:
        raise HTTPException(400, "can't remove the last owner of this account")
    delete_user(rec["email"])
    return {"deleted": uid}


@app.get("/providers")
def providers():
    """What's configured — LLM failover chain, store, image/video providers. No secrets."""
    from ..providers.llm import describe_chain

    s = get_settings()
    chain = describe_chain(s)
    return {
        "llm_chain": chain,
        "llm_active": [c for c in chain if c["has_key"]],  # providers with a usable key
        "offline_fallback": True,
        "store": s.store_backend,
        "image_provider": s.image_provider,
        "video_provider": s.video_provider,
        "live_confirm_configured": bool(s.live_confirmation_token),
    }


# --------------------------------------------------------------------------- #
# Settings / API keys — pasted in the admin UI, stored in the DB, used at runtime
# --------------------------------------------------------------------------- #
# key -> human label shown in the admin. One key often powers copy + images + video.
SETTING_KEYS: dict[str, str] = {
    "OPENAI_API_KEY": "Primary engine — copy + images",
    "GEMINI_API_KEY": "Alternate engine — copy + images",
    "ANTHROPIC_API_KEY": "Copy engine",
    "OPENROUTER_API_KEY": "Aggregated copy engine (one key)",
}


def _mask(v: str) -> str:
    if not v:
        return ""
    v = str(v)
    return ("…" + v[-4:]) if len(v) > 4 else "set"


RETIRED_KEY_ENTRY = ("API keys are no longer stored from the admin console. Set them as Cloudflare Worker "
                     "secrets (Workers & Pages → adpilot → Settings → Variables and Secrets) and press Deploy; "
                     "see Help → Operator guide.")


@app.get("/settings")
def get_settings_status():
    """Which provider keys are set (true/false only — values are never sent). Keys are
    read from the environment (Cloudflare secrets); a value an older build stored in the
    settings store is listed under ``legacy_stored`` and ignored."""
    from ..secrets import get_secret

    keys = {}
    for k, lbl in SETTING_KEYS.items():
        present = bool(get_secret(k))
        keys[k] = {"label": lbl, "set": present, "source": "env" if present else None}
    try:
        raw = get_store().list_settings() or {}
    except Exception:
        raw = {}
    legacy = sorted(k for k in SETTING_KEYS if raw.get(k))
    return {"keys": keys, "has_ai_key": any(v["set"] for v in keys.values()), "legacy_stored": legacy,
            "where": RETIRED_KEY_ENTRY}


@app.post("/settings")
def save_settings(payload: dict):
    """Retired: keys live in Cloudflare / Convex only (docs/OPERATOR_KEYS.md)."""
    raise HTTPException(410, RETIRED_KEY_ENTRY)


@app.get("/diag")
def diag():
    """Live diagnostics for the store/Convex wiring — no secrets. Reports whether
    CONVEX_URL is present, whether the store initializes, and whether a live Convex
    query succeeds (with the error message if not)."""
    import os as _os

    s = get_settings()
    out: dict = {
        "store_backend": s.store_backend,
        "convex_url_present": bool(s.convex_url or _os.environ.get("CONVEX_URL")),
    }
    from ..meta_graph import graph_version, graph_version_warning, sunset

    _sun = sunset()
    out["meta_graph"] = {"version": graph_version(), "sunset": _sun.isoformat() if _sun else None,
                         "warning": graph_version_warning()}
    try:
        store = get_store()
        out["store_init"] = "ok"
        try:
            out["store_health"] = store.health()
        except Exception as e:
            out["store_health"] = {"ready": False, "status": "error", "detail": type(e).__name__}
        try:
            n = len(store.list_settings() or {})
            out["convex_query"] = "ok"
            out["settings_count"] = n
        except Exception as e:
            out["convex_query"] = f"{type(e).__name__}: {str(e)[:220]}"
    except Exception as e:
        out["store_init"] = f"{type(e).__name__}: {str(e)[:220]}"
    try:  # what the creative renderer can do in this image (no Chromium in the slim one)
        from ..render.engine import capabilities as _render_caps

        out["renderer"] = _render_caps()
    except Exception as e:
        out["renderer"] = {"error": type(e).__name__}
    return out


@app.get("/diag/llm")
def diag_llm():
    """Live key test. Tries one tiny copy call per configured provider and reports
    which one actually answers — with the REAL error for any that fail (so an
    OpenAI key that's rejected shows why instead of silently going offline). Also
    reports whether AI images are ready. No secrets are returned."""
    from ..providers.llm import _chain_from_env, build_client

    s = get_settings()
    out: dict = {"copy": {}, "image": {}}

    chain = _chain_from_env(s)  # only providers that have a key + model
    if not chain:
        out["copy"] = {"status": "no_key", "detail": "No AI key set — paste one above and save."}
    else:
        results, working = [], None
        for cfg in chain:
            row = {"provider": cfg.provider, "model": cfg.model}
            try:
                data = build_client(cfg).chat_json("Return JSON.", 'Reply with {"ok":true}.', max_tokens=40, fast=True)
                row["ok"] = isinstance(data, (dict, list))
                if row["ok"] and working is None:
                    working = cfg.provider
            except Exception as e:
                row["ok"] = False
                row["error"] = f"{type(e).__name__}: {str(e)[:220]}"
            results.append(row)
        out["copy"] = {"status": "ok" if working else "all_failed", "working": working, "providers": results}

    try:
        from ..providers.images import get_image_provider

        from ..providers.images import get_image_providers

        prov = get_image_provider()
        chain = [p.name for p in get_image_providers() if p.name != "none"]
        out["image"] = {
            "provider": prov.name,
            "chain": chain,
            "ready": prov.name != "none",
            "model": s.openai_image_model if prov.name == "openai" else None,
            "note": "AI photos OFF — set OPENAI_API_KEY, GEMINI_API_KEY or WAVESPEED_API_KEY to turn them on."
            if prov.name == "none" else f"AI photos ready ({' > '.join(chain)}).",
        }
    except Exception as e:
        out["image"] = {"provider": "error", "ready": False, "error": f"{type(e).__name__}: {str(e)[:220]}"}
    return out


@app.get("/platforms")
def platforms():
    return {
        p.value: {
            "label": s.label,
            "sizes": {f.value: list(sz) for f, sz in s.sizes.items()},
            "copy_limits": s.copy.__dict__,
            "ctas": s.ctas,
        }
        for p, s in PLATFORM_SPECS.items()
    }


@app.get("/brands")
def brands(request: Request):
    from .studio_page import brand_list

    # agency client access: a member limited to some clients sees only theirs. The same
    # list is embedded in the studio page's boot payload (adpilot/api/studio_page.py).
    return brand_list(getattr(request.state, "user", None))


@app.get("/brands/{slug}", response_model=BrandProfile)
def brand(slug: str):
    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    return b


@app.post("/brands/extract", response_model=BrandProfile)
def extract(req: ExtractRequest, request: Request):
    from ..brand.extractor import extract_brand

    _account_rate_limit(request, "scrape")
    try:
        return extract_brand(req.url, sample_image=req.sample_image)
    except Exception as e:
        raise _fetch_error("read the site", e)


@app.post("/brands/extract-business")
def extract_business_ep(req: ExtractRequest, request: Request):
    """Pull legal/business details from a site — company (legal) name, address,
    contact email/phone, VAT/registration, social profiles, and the privacy /
    terms / cookie / imprint URLs. This is what Meta, TikTok and LinkedIn ask for
    when you register and verify the brand's developer app. Read-only (no save)."""
    from ..brand.extractor import extract_business

    _account_rate_limit(request, "scrape")
    try:
        return extract_business(req.url)
    except Exception as e:
        raise _fetch_error("read the site", e)


@app.post("/brands/{slug}/business", response_model=BrandProfile)
def refresh_business(slug: str, request: Request):
    """Extract the brand's legal/business details from its own site and SAVE them
    onto the brand (brand.business), ready for platform app registration."""
    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    if not b.url:
        raise HTTPException(400, "this brand has no website to read")
    _account_rate_limit(request, "scrape")
    from ..brand.extractor import extract_business

    try:
        b.business = extract_business(b.url)
    except Exception as e:
        raise _fetch_error("read the site", e)
    get_store().save_brand(b)
    return b


@app.post("/brands/{slug}/languages", response_model=BrandProfile)
def redetect_languages(slug: str, request: Request):
    """Re-read the brand's site and detect EVERY language it publishes (hreflang
    in the page + sitemap.xml), then save them. Fixes brands whose language list
    never loaded or came back incomplete."""
    from bs4 import BeautifulSoup

    from ..brand.extractor import _detect_languages, _get

    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    if not b.url:
        raise HTTPException(400, "this brand has no website to read")
    _account_rate_limit(request, "scrape")
    try:
        resp = _get(b.url)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        primary = (soup.html.get("lang") if soup.html and soup.html.get("lang")
                   else (b.languages[0] if b.languages else "en")).split("-")[0]
        detected = _detect_languages(soup, resp.text, str(resp.url), primary)
        # MERGE, never lose: a JS-only switcher isn't visible to a server fetch,
        # so re-detect only ADDS what the site declares to the existing list.
        existing = [l for l in (b.languages or []) if l]
        b.languages = existing + [l for l in detected if l not in existing]
    except Exception as e:
        raise _fetch_error("read the site", e)
    get_store().save_brand(b)
    return b


# --------------------------------------------------------------------------- #
# Brand map (Phase 3): map the whole site into advertisable targets, review them
# once, add any link, then every target is one-click.
# --------------------------------------------------------------------------- #
@app.post("/brands/{slug}/map", response_model=BrandProfile)
def build_map(request: Request, slug: str, req: MapBuildRequest = MapBuildRequest()):
    """Deep-map the brand's site into targets (each wired with its own destination,
    objective, CTA, voice, proof and language) and SAVE them onto the brand."""
    from ..brand.intelligence import build_brand_map
    from datetime import datetime, timezone

    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    if not b.url:
        raise HTTPException(400, "this brand has no website to map")
    _account_rate_limit(request, "scrape")
    router = _request_router(req.llm)
    try:
        b.targets = build_brand_map(
            b, router=router, depth=req.depth, max_targets=req.max_targets,
            capture_screens=req.capture_screens,
        )
        b.mapped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    except Exception as e:
        raise _fetch_error("map the site", e)
    get_store().save_brand(b)
    return b


@app.get("/brands/{slug}/map")
def get_map(slug: str):
    """The brand's current map (targets + when it was last built)."""
    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    return {"slug": b.slug, "mapped_at": b.mapped_at, "targets": b.targets}


@app.put("/brands/{slug}/map", response_model=BrandProfile)
def save_map(slug: str, req: MapSaveRequest):
    """Save the reviewed/edited map (the one-time review screen). Marks edited
    targets so the UI can show what you changed."""
    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    cleaned = []
    for t in req.targets:
        if not isinstance(t, dict) or not t.get("label"):
            continue
        t.setdefault("status", "reviewed")
        cleaned.append(t)
    b.targets = cleaned
    get_store().save_brand(b)
    return b


@app.post("/brands/{slug}/analyze-link")
def analyze_link_ep(slug: str, req: LinkAnalyzeRequest, request: Request):
    """Analyse any pasted URL into a target (purpose, objective, CTA, voice,
    destination) and, by default, add it to the brand's map."""
    from ..brand.intelligence import analyze_link

    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    _account_rate_limit(request, "scrape")
    router = _request_router(req.llm)
    try:
        target = analyze_link(b, req.url, router=router)
    except Exception as e:
        raise _fetch_error("analyse the link", e)
    if req.save:
        keys = {t.get("key") for t in b.targets}
        if target["key"] in keys:
            target["key"] = f"{target['key']}-{len(b.targets)}"
        b.targets = list(b.targets) + [target]
        get_store().save_brand(b)
    return target


def _apply_upsert(base: BrandProfile, req: BrandUpsert) -> BrandProfile:
    data = base.model_dump()
    for f in ("tagline", "description", "audience", "tone", "value_props", "products",
              "keywords", "fonts", "logo_url", "hero_image_url", "languages",
              "default_cta", "default_landing_url", "currency", "notes", "business"):
        val = getattr(req, f)
        if val is not None:
            data[f] = val
    _ref = gallery.ref_id(req.logo_url)
    if _ref and not gallery.can_access(_ref, request_ctx.get_account()):
        raise HTTPException(400, "that logo is not in this workspace's gallery: upload it again")
    if req.url:
        data["url"] = req.url
    if req.colors is not None:
        data["colors"] = [BrandColor(**c) for c in req.colors]
    if req.ai_label is not None:
        data["ai_label"] = bool(req.ai_label)
    if req.ai_label_text is not None:
        from ..shield.ai_label import clean_text

        data["ai_label_text"] = clean_text(req.ai_label_text) or None
    if not data.get("languages"):           # a brand is never saved without a language
        data["languages"] = ["en"]
    return BrandProfile(**data)


def _check_brand_limit(request: Optional[Request], slug: Optional[str]) -> None:
    """402 when adding a NEW brand would exceed the plan's brand count (plus any
    extra-brand add-ons). Re-saving an existing slug is always allowed."""
    from .. import accounts, entitlements as _ent

    aid = accounts.current_account_id(getattr(getattr(request, "state", None), "user", None))
    try:
        own = {b.slug for b in get_store().list_brands(account_id=aid)}   # yaml seeds don't count
    except Exception as e:
        _log.error("brand count failed for %s: %s", aid, e)
        raise HTTPException(503, "the service is temporarily unavailable — please try again shortly")
    if slug and slug in own:
        return
    try:
        _ent.check_brand_limit(aid, len(own))
    except _ent.EntitlementError as e:
        raise _ent.http_error(e) from None


@app.post("/brands", response_model=BrandProfile)
def create_brand(req: BrandUpsert, request: Request = None):  # type: ignore[assignment]
    """Add a project — from a URL (set extract=true to auto-fill) or fully manual
    for projects without a website. Persists to the store. A new brand counts
    against the plan's brand limit (checked before the site is fetched)."""
    _check_brand_limit(request, slugify(req.slug) if req.slug else None)
    if req.slug and request is not None and slugify(req.slug) in load_brands():
        # re-adding merges onto the saved brand: only for members who may reach it
        # (checked again below once an extract has picked the slug)
        from .deps import check_brand_access

        check_brand_access(getattr(request.state, "user", None), slugify(req.slug), "brand")
    base = None
    if req.url and req.extract:
        from ..brand.extractor import extract_brand

        if request is not None:
            _account_rate_limit(request, "scrape")      # a site read, like /brands/extract

        try:
            base = extract_brand(req.url)
        except Exception as e:
            raise _fetch_error("read the site", e)
    name = req.name or (base.name if base else None)
    if not name:
        raise HTTPException(400, "provide a name, or a url with extract=true")
    # ALWAYS slugify: the slug ends up in file paths (JSON store, video out_dir), so
    # a raw req.slug like "../../x" would be path traversal / arbitrary file write.
    slug = slugify(req.slug or (base.slug if base else name))
    if base is None:
        base = BrandProfile(slug=slug, name=name, url=req.url or "")
    else:
        base.slug = slug
        base.name = name
    # Re-adding an existing slug must NOT wipe its brand map / business details:
    # a fresh extract has empty targets, so carry the mapped data over.
    existing = load_brands().get(slug)
    if existing and request is not None:
        # re-adding merges onto the saved brand: only for members who may reach it
        from .deps import check_brand_access

        check_brand_access(getattr(request.state, "user", None), slug, "brand")
    if not existing:
        _check_brand_limit(request, slug)
    if existing:
        if not base.targets:
            base.targets = existing.targets
        if not base.mapped_at:
            base.mapped_at = existing.mapped_at
        if not base.business:
            base.business = existing.business
        if not base.site_intel:
            base.site_intel = existing.site_intel
        base.homepage_is_action_page = base.homepage_is_action_page or existing.homepage_is_action_page
    brand = _apply_upsert(base, req)
    if not gallery.ref_id(brand.logo_url):
        _import_site_logo(brand)                 # one fetch now, never again per creative
    get_store().save_brand(brand)
    return brand


def _import_site_logo(brand: BrandProfile) -> bool:
    """Turn the logo the extractor found on the website into a kit asset
    (``/gallery/<id>``), so every creative, video end card and the editor use the same
    file without fetching the site again. False when the site's logo is unusable (the
    kit then says so and asks for an upload)."""
    url = getattr(brand, "logo_url", None)
    if not url or not str(url).startswith(("http://", "https://")):
        return False
    aid = _rp_logo_asset(url, request_ctx.get_account() or "default", force=True)
    if not aid:
        return False
    brand.logo_url = f"/gallery/{aid}"
    return True


@app.post("/brands/{slug}/logo/import", response_model=BrandProfile)
def import_brand_logo(slug: str):
    """Make the website logo a kit asset for a brand added before uploads were
    resolved on creatives. 422 when the site's logo cannot be fetched or read (upload
    a PNG in the kit instead)."""
    current = load_brands().get(slug)
    if not current:
        raise HTTPException(404, f"unknown brand '{slug}'")
    if gallery.ref_id(current.logo_url):
        return current
    if not _import_site_logo(current):
        raise HTTPException(422, "the website's logo could not be read: upload a PNG with a transparent background")
    current.slug = slugify(slug)
    get_store().save_brand(current)
    return current


@app.put("/brands/{slug}", response_model=BrandProfile)
def update_brand(slug: str, req: BrandUpsert):
    """Edit an existing project (merges provided fields onto the current profile)."""
    current = load_brands().get(slug)
    if not current:
        raise HTTPException(404, f"unknown brand '{slug}'")
    if req.name:
        current.name = req.name
    brand = _apply_upsert(current, req)
    brand.slug = slugify(slug)
    if req.logo_url and not gallery.ref_id(brand.logo_url):
        _import_site_logo(brand)                 # a pasted logo link becomes a kit asset
    get_store().save_brand(brand)
    return brand


@app.delete("/brands/{slug}")
def delete_brand(slug: str):
    """Remove a project added via the store. (Seed brands in brands.yaml stay.)"""
    get_store().delete_brand(slug)
    still_seeded = slug in load_brands(include_store=False)
    return {"deleted": slug, "note": "seed brand remains in brands.yaml" if still_seeded else "removed"}


def _rp_logo_asset(url, account_id, force=False):
    from ..render.logo import logo_asset

    try:
        return logo_asset(url, account_id, force=force)
    except Exception:
        return None


def _rp_ensure_logo(brand, account_id):
    """The brand's logo asset for a creative: the kit asset, else the website logo
    (``render.logo.ensure_brand_logo``: fetched in any format, SVG included, and looked
    up on the site again when the brand has none). Never raises."""
    from ..render.logo import ensure_brand_logo

    try:
        return ensure_brand_logo(brand, account_id)
    except Exception:
        return None


def _image_prompt(brand: BrandProfile, copy, focus: Optional[str] = None) -> str:
    """A photorealistic ad-image brief built from the brand + this variant's angle.
    Deliberately asks for NO text/logos in the image — the headline, CTA and logo
    are added by the branded layer, and models render baked-in text badly."""
    bits = []
    if focus:
        bits.append("Focus of this ad: " + focus)
    if brand.description:
        bits.append(brand.description)
    if brand.products:
        bits.append("Offerings: " + ", ".join(brand.products[:4]))
    if brand.audience:
        bits.append("For: " + brand.audience)
    tone = ", ".join(brand.tone[:4]) if brand.tone else "premium, trustworthy, modern"
    scene = (copy.headline or brand.tagline or brand.name).strip()
    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""
    return (
        f"Professional, photorealistic advertising photograph for {brand.name}. "
        f"{' '.join(bits)}. "
        f"Creative concept inspired by the line: \"{scene}\". "
        f"High-end commercial photography, natural lighting, clean composition with "
        f"generous negative space, shallow depth of field. "
        f"Brand colours {primary} and {accent} present as subtle environmental accents. "
        f"Mood: {tone}. Absolutely no text, words, letters, logos or watermarks in the image."
    )


@app.post("/generate", response_model=AdSet)
def generate(req: GenerateRequest, request: Request):
    """Generate a campaign via the AI creative director (Phase 2): N distinct
    angles, each with its own copy AND a bespoke photo scene/prompt, grounded in
    the chosen category's own page when one is picked. Each variant is reviewed
    for banned claims + brand voice, and gets a real AI photo (failover chain)
    with the branded composer as the always-available fallback."""
    _account_rate_limit(request, "generate")
    return generate_core(req, user=getattr(request.state, "user", None))


def generate_core(req: GenerateRequest, *, user: Optional[dict]):
    """The /generate run for ``user``'s account, callable outside a request (the
    production team's job builds a plan's stills with it). Raises HTTPException the
    same way the route does; the caller rate-limits."""
    import base64 as _b64
    import os as _os

    from .. import accounts, billing, gallery, secrets as _secrets
    from ..generate.compliance import gate, summarize
    from ..generate.director import direct_campaign
    from ..models import AdCopy, AdVariant

    from ..providers.images import estimate_image_cost, get_image_providers

    b = load_brands().get(req.brand)
    from .. import clients as _clients

    if not b or not _clients.brand_allowed(user, req.brand):
        raise HTTPException(404, f"unknown brand '{req.brand}'", headers={"X-AdPilot-Code": "unknown_brand"})

    # Per-account: which image engine, whose keys (BYO), and the credit meter.
    from .. import entitlements as _ent

    acct = accounts.get_or_create(accounts.current_account_id(user))
    img_engine = accounts.provider_for(acct, "image")           # house default: openai (GPT Image 2)
    # BYO keys only count on plans that include BYO; otherwise the house keys run and
    # the account pays credits (a saved key is ignored, not silently free).
    byo = _ent.uses_byo(acct, img_engine)
    plan_spec = _ent.plan(acct.get("plan"))
    router = _request_router(req.llm)  # per-request keys (validated), else account/stored/env chain
    # Brand Memory (+ optional campaign brief) leads every system prompt of this run
    router = _brand_memory.wrap_router(router, b.slug, acct.get("id"), brief_id=req.brief_id, market=req.market or "")
    _ov_token = _secrets.set_key_overrides(accounts.env_key_overrides(acct) if plan_spec["byo"] else {})

    # Prefer the BRAND MAP: a reviewed target already carries its own destination
    # URL, objective, voice, proof and language — so the ad links exactly where it
    # should and speaks the right language. This is the fix for "Newsletter button
    # pointed at the homepage" and "English on a Romanian paper".
    from ..brand.intelligence import find_target

    target = find_target(b, req.focus)
    cat = (req.focus or "").strip() or None
    cat_brief = None
    link = b.default_landing_url or b.url or None
    objective = req.objective
    if target:
        link = target.get("destination_url") or link
        if target.get("objective"):
            try:
                objective = Objective(target["objective"])
            except Exception:
                pass
    elif cat and cat.lower() != "brand":
        # no map yet — fall back to reading the section page by nav label
        try:
            from ..brand.category import category_brief, category_url

            cat_brief = category_brief(b.url, cat)
            cu = category_url(b.url, cat)
            if cu:
                link = cu                         # link the ad to that section
        except Exception:
            cat_brief = None

    # Language: target language -> explicit request -> brand primary.
    lang = (req.language or "").strip()
    if not lang and target and target.get("languages"):
        lang = target["languages"][0]
    if not lang:
        lang = b.languages[0] if b.languages else "en"

    # Finished creatives: ONE AI background per concept (no text in it), laid out as an
    # editable CreativeDoc for every requested placement (feed, story/reel, landscape,
    # Pinterest...) and rendered — see adpilot/render/. The legacy flat composer stays as
    # a last-resort fallback if the layout engine fails.
    from ..generate.compose import render_creative
    from ..providers.images import QUALITY_FOR_TIER, candidate_sizes, generate_with
    from ..render import pipeline as _rp
    from ..render import placements as _pl

    CREATIVE_SIZE = (1080, 1350)
    img_quality = QUALITY_FOR_TIER["standard"]          # what the reserved credit buys
    max_pl = _pl.max_per_concept()
    _explicit_formats = req.formats if "formats" in req.model_fields_set else None
    _logo = {}                                           # brand logo asset, fetched once

    # Real AI photos — multi-provider failover (the account's engine, then the other
    # keyed house engines, the aggregator's ladder last),
    # one bespoke scene per variant. Images-first: a real photo per variant up to a
    # per-run ceiling (cost + ~15s each); extra variants get the branded graphic.
    from ..usage import add_usage, budget_images

    from ..usage import NOMINAL_IMAGE_COST

    providers = []
    ai_budget = 0
    cap_limited = False          # a spend ceiling (platform or account) stopped AI images
    quota_limited = False        # the account ran out of credits / BYO allowance
    res = None                   # the credit reservation for this run
    if req.want_images:
        try:
            providers = [p for p in get_image_providers(engine=img_engine, failover=not byo) if p.name != "none"]
        except Exception:
            providers = []
        if providers:
            want = max(1, req.n_variants) * max(1, len(req.platforms))
            run_cap = max(0, int(_os.environ.get("ADPILOT_MAX_AI_IMAGES", "6")))
            ai_budget = min(want, run_cap)
            try:
                if not byo:
                    # house-key money: the platform ceiling AND this account's spend cap
                    ceiling = min(budget_images(ai_budget),
                                  _ent.house_budget_units(acct["id"], ai_budget, NOMINAL_IMAGE_COST))
                    if ceiling < ai_budget:
                        cap_limited, ai_budget = True, ceiling
                # Reserve BEFORE any provider is called (hard cap, fails closed). If the
                # balance can't cover the whole run, take what is left; at zero the run
                # still returns copy + free branded graphics.
                if ai_budget > 0:
                    try:
                        res = _ent.reserve(acct["id"], "image", ai_budget, byo=byo,
                                           meta={"route": "generate", "brand": b.slug})
                    except _ent.QuotaExceeded:
                        quota_limited = True
                        # the leftover run is sized in pictures the balance still covers, not in credits
                        left = _ent.affordable(acct["id"], "image", byo=byo) or 0
                        ai_budget = min(ai_budget, left)
                        res = None
                        if ai_budget > 0:
                            try:
                                res = _ent.reserve(acct["id"], "image", ai_budget, byo=byo,
                                                   meta={"route": "generate", "brand": b.slug})
                            except _ent.QuotaExceeded:
                                ai_budget = 0
            except _ent.EntitlementError as e:
                _secrets.reset_key_overrides(_ov_token)
                raise _ent.http_error(e) from None

    try:
        adset = AdSet(brand=b.slug, objective=objective)
        tgt_label = target.get("label") if target else None
        tgt_obj = target.get("objective") if target else objective.value
        ai_made, ai_cost = 0, 0.0
        for platform in req.platforms:
            plist = _pl.for_request(platform, placements=req.placements, formats=_explicit_formats,
                                    limit=max_pl)
            concepts = direct_campaign(
                b, platform, objective, req.n_variants, lang,
                category=cat, category_brief=cat_brief, target=target, router=router,
            )
            for concept in concepts:
                extra = {
                    "source": concept["source"],
                    "angle": concept["angle"],
                    "funnel_role": concept["funnel_role"],
                    "format": concept.get("format"),
                    "overlay_lines": concept.get("overlay_lines"),
                    "scene": concept["scene"],
                    "language": lang,
                }
                if tgt_label:
                    extra["target"] = tgt_label
                if cat:
                    extra["category"] = cat
                if link:
                    extra["link"] = link
                if concept.get("hashtags"):
                    extra["hashtags"] = concept["hashtags"]
                if concept.get("llm_provider"):
                    extra["llm_provider"] = concept["llm_provider"]
                c = AdCopy(
                    platform=platform, headline=concept["headline"],
                    primary_text=concept["primary_text"], description=concept["description"],
                    cta=concept["cta"], angle=concept["angle"], variant=concept["variant"],
                    language=lang, extra=extra,
                )
                # The gate: a wrong destination or wrong language is an automatic block.
                verdict = gate(b, c, objective=tgt_obj, link=link, language=lang)
                c.extra["qa"] = verdict["verdict"]
                blocked = bool(verdict["blocks"])
                if blocked:
                    c.extra["blocked"] = True
                    c.extra["blocks"] = verdict["blocks"]
                    c.extra["compliance_summary"] = "BLOCKED — " + "; ".join(verdict["blocks"])
                    # the offline writer only speaks English — tell the user why a
                    # non-English campaign got blocked and how to fix it.
                    if concept["source"] == "offline" and any("English" in x for x in verdict["blocks"]):
                        c.extra["block_hint"] = (
                            f"offline fallback writes English; add an LLM key to generate native '{lang}' copy")
                elif verdict["issues"]:
                    c.extra["compliance"] = verdict["issues"]
                    c.extra["compliance_summary"] = summarize(verdict["issues"])
                v = AdVariant(id=f"{b.slug}-{platform.value}-{concept['variant']}",
                              platform=platform, objective=objective, ad_copy=c)
                made_ai = False
                raw, prompt, img_meta = None, "", {}
                cplist = _pl.for_concept(plist, platform, concept.get("format"), limit=max_pl,
                                         explicit=bool(req.placements) or bool(_explicit_formats))
                # don't spend an AI image on a blocked creative — show it, flagged.
                if providers and ai_budget > 0 and not blocked:
                    # the director's bespoke scene; text is never baked into the photo
                    prompt = _rp.no_text_prompt(concept["image_prompt"])
                    errs = []
                    for prov in providers:                # try each engine; first success wins
                        try:
                            mw, mh = _pl.best_master_aspect([p.aspect for p in cplist], candidate_sizes(prov))
                            raw = generate_with(prov, prompt, mw, mh, quality=img_quality)
                            if raw:
                                # EU AI Act Art. 50: the rendered placements carry a machine-readable
                                # AI marking (creative_doc.render marks docs with an AI background)
                                c.extra["ai_generated"] = True
                                c.extra["image_source"] = prov.name
                                c.extra["image_cost_usd"] = round(estimate_image_cost(prov.name, img_quality), 3)
                                img_meta = {"provider": prov.name, "quality": img_quality,
                                            **{k: v for k, v in (getattr(prov, "last", None) or {}).items()
                                               if k in ("model", "size", "aspect", "quality")}}
                                made_ai = True
                                ai_made += 1
                                ai_cost += c.extra["image_cost_usd"]
                                ai_budget -= 1
                                break
                        except Exception as e:
                            errs.append(f"{prov.name}: {type(e).__name__}: {str(e)[:110]}")
                    if not made_ai and errs:
                        c.extra["image_error"] = " | ".join(errs)
                if not made_ai:
                    c.extra.setdefault("image_source", "branded")
                    c.extra.setdefault("image_cost_usd", 0.0)
                    if quota_limited and providers:
                        c.extra["image_note"] = "out of credits — branded graphic used"
                    elif cap_limited and providers:
                        c.extra["image_note"] = "spend cap reached — branded graphic used"
                try:
                    if "id" not in _logo:            # the website's logo, in any format, found whatever it takes
                        _logo["id"] = _rp_ensure_logo(b, acct["id"])
                    cid = _rp.new_concept_id()
                    bg_id = _rp.store_background(raw, acct["id"]) if raw else None
                    concept_obj = _rp.build_concept(
                        b, c, concept_id=cid, language=lang, link=link, background_id=bg_id,
                        logo_id=_logo["id"], prompt=prompt if bg_id else "",
                        provider=img_meta.get("provider", "") if bg_id else "")
                    from ..intelligence.design import apply_active
                    apply_active(concept_obj, acct["id"])
                    rendered = _rp.render_placements(concept_obj, cplist, acct["id"])
                    primary = rendered[0]
                    c.extra["image"] = _rp.data_uri(primary["png"])
                    c.extra["image_id"], c.extra["image_url"] = primary["image_id"], primary["image_url"]
                    c.extra.update(concept_id=cid, creative_doc_id=primary["creative_doc_id"],
                                   placement=primary["placement"])
                    if bg_id:
                        c.extra["background_id"] = bg_id
                    c.extra["creatives"] = [{k: r[k] for k in r if k != "png"} for r in rendered]
                    _rp.save_concept(acct["id"], concept_obj, creatives=rendered, copy=c,
                                     platform=platform.value, variant_id=v.id,
                                     objective=str(getattr(tgt_obj, "value", tgt_obj) or ""),
                                     link=link, image_meta=img_meta)
                except Exception as e:
                    _log.warning("layout render failed, using the flat composer: %s", e, exc_info=True)
                    c.extra["render_error"] = f"{type(e).__name__}"[:80]
                    try:
                        c.extra["image"] = render_creative(b, c, photo_bytes=raw, size=CREATIVE_SIZE, link=link)
                        if raw:      # EU AI Act Art. 50: machine-readable AI marking (IPTC XMP, C2PA if set up)
                            c.extra["image"] = _provenance.mark_media(c.extra["image"], source="compositeSynthetic")
                    except Exception as e2:
                        c.extra["image_error"] = str(e2)[:150]
                # persist the composed image so the campaign keeps its picture in history
                if c.extra.get("image") and not c.extra.get("image_id"):
                    _saved = gallery.save(c.extra["image"])
                    if _saved:
                        c.extra["image_id"], c.extra["image_url"] = _saved
                # EU AI Act Art. 50(2): generated copy has no file to embed a marking in,
                # so the variant carries a machine-readable provenance record (the API,
                # MCP and the studio's ZIP export pass it on; captions stay unchanged)
                c.extra["provenance"] = _provenance.variant_record(
                    text_ai=concept["source"] == "llm", image_ai=made_ai, created=adset.created_at)
                adset.variants.append(v)
    except BaseException:
        _ent.release(res, note="generation failed")
        _secrets.reset_key_overrides(_ov_token)
        raise

    # Bill what was produced: commit the reservation for the AI photos actually made
    # (the unused part is refunded; copy and branded graphics are free). House-key
    # spend counts against the platform ceiling and the account's spend cap; BYO
    # spend is the customer's own and counts against neither.
    adset_credits = 0
    if res is not None:
        try:
            _ent.commit(res, used_units=ai_made, ref=f"generate:{b.slug}")
            adset_credits = 0 if res.byo else int(round(res.per_unit * ai_made))
        except Exception as e:
            _log.error("credit commit failed for %s: %s", acct["id"], e)
    if ai_made and not byo:
        try:
            add_usage(ai_cost, ai_made)
        except Exception:
            pass
        _ent.record_house_spend(acct["id"], ai_cost)
    try:
        acct_usage = accounts.usage(acct["id"])
    except Exception:
        acct_usage = None
    try:
        light = adset.model_copy(deep=True)
        for _v in light.variants:
            _v.ad_copy.extra.pop("image", None)
        get_store().save_adset(light)
    except Exception as e:
        _log.warning("save_adset failed (campaign history): %s", e, exc_info=True)
    # Persist the campaign itself to the adCampaigns table, so every generated campaign is
    # a first-class saved record — not only an ad-set history row. (Previously nothing
    # wrote adCampaigns, so the table always looked empty.)
    if adset.variants:
        try:
            import secrets as _rand

            from ..models import Campaign

            _camp = Campaign(
                id=f"{b.slug}-{(objective.value if hasattr(objective, 'value') else str(objective))}-{_rand.token_hex(5)}",
                brand=b.slug,
                platform=(req.platforms[0] if req.platforms else adset.variants[0].platform),
                objective=objective,
                daily_budget=0.0,
                landing_url=link,
                variant_ids=[v.id for v in adset.variants],
                created_at=adset.created_at,          # the history row's key (see DELETE /history)
            )
            get_store().save_campaign(_camp)
        except Exception as e:
            _log.warning("save_campaign failed: %s", e, exc_info=True)
    _secrets.reset_key_overrides(_ov_token)
    # expose what this run cost in credits/EUR so the studio can show it immediately
    if acct_usage is not None:
        adset.meta = {**(getattr(adset, "meta", None) or {}),
                      "credits_used": adset_credits,
                      "byo": byo,
                      "credits_eur": billing.credits_to_eur(adset_credits, billed=True),
                      "account_usage": _alias_account(acct_usage)}
    # keep real engine names out of the response the browser receives, and send the
    # stored image's URL rather than a second base64 copy of it (lighter payload)
    for _v in adset.variants:
        _public_extra(_v.ad_copy.extra)
    return adset


# POST /video and GET /video/file/{id} live in routes_video.py (async render jobs,
# editable video documents, HTTP Range streaming).


# --------------------------------------------------------------------------- #
# Social publishing (Phase 4): connect a platform once via OAuth, then post &
# schedule. Tokens are stored server-side and never returned to the browser.
# --------------------------------------------------------------------------- #
@app.get("/connections")
def list_connections():
    """Connected social platforms (safe view — tokens never leave the server).
    Shows which of meta/instagram/linkedin/tiktok/x are connected so the studio
    can prompt the user to connect what's missing."""
    from ..publish import connections as _conn

    from ..publish import oauth as _oauth

    live = {p: _conn.public(_conn.get_connection(p)) for p in _conn.PLATFORMS}   # primary per platform
    try:
        fb_ready = bool(_oauth.public_config().get("configured"))
    except Exception:
        fb_ready = False
    return {"facebook_oauth": {"configured": fb_ready}, "platforms": [
        live.get(p) or {"platform": p, "status": "disconnected", "connected": False}
        for p in _conn.PLATFORMS
    ]}


@app.post("/connections/{platform}")
def connect_platform(platform: str, req: ConnectRequest):
    """Store a platform connection (token + target) resolved from OAuth. The token
    is write-only from the browser's perspective: it's never read back. In
    production the backend posts here from the OAuth callback; the body never
    carries a password."""
    from ..publish import connections as _conn

    if _conn._norm(platform) not in _conn.PLATFORMS:
        raise HTTPException(400, f"unknown platform '{platform}'")
    from ..publish.networks import NETWORKS as _OAUTH_NETWORKS

    if _conn._norm(platform) in _OAUTH_NETWORKS:
        # these sign in through their own OAuth (Settings -> Social networks); a pasted
        # token or target would skip the target check and token refresh
        raise HTTPException(400, f"connect {platform} with its Connect button in Settings → Social networks")
    # Preserve already-stored fields when the caller omits them — so a user can update
    # just the target (Page / IG id) from Settings without re-pasting the token, and the
    # token they typed once is never cleared by a later edit.
    existing = _conn.get_connection(platform) or {}
    token = (req.token or "").strip() or existing.get("token")
    target = (req.target or "").strip() or existing.get("target")
    name = (req.name or "").strip() or existing.get("name")
    rec = _conn.save_connection({
        "platform": platform, "token": token, "target": target,
        "name": name, **({"status": req.status} if req.status else {}),
    }, cid=existing.get("id"))
    return _conn.public(rec)


@app.delete("/connections/{platform}")
def disconnect_platform(platform: str):
    """Disconnect a platform (forget its token)."""
    from ..publish import connections as _conn

    _conn.delete_connection(platform)
    return {"ok": True, "platform": _conn._norm(platform), "connected": False}


# --- one-click Facebook / Instagram connect (Meta OAuth) ------------------- #
def _public_origin(request: Request) -> str:
    """The public https origin the browser uses — for building OAuth redirect URIs.
    Prefers ADPILOT_PUBLIC_ORIGIN, then the first ADPILOT_ALLOWED_ORIGINS entry, else the
    request base URL."""
    import os as _os

    po = (_os.environ.get("ADPILOT_PUBLIC_ORIGIN", "") or "").strip()
    if po:
        return (po if "://" in po else "https://" + po).rstrip("/")
    for a in (_os.environ.get("ADPILOT_ALLOWED_ORIGINS", "") or "").split(","):
        a = a.strip()
        if a:
            return (a if "://" in a else "https://" + a).rstrip("/")
    return str(request.base_url).rstrip("/")


def _fb_redirect_uri(request: Request) -> str:
    return _public_origin(request) + "/connections/facebook/callback"


@app.get("/connections/facebook/config")
def fb_config_get():
    """Platform admin: whether the platform Meta app is configured (and from where).
    The App Secret is never returned."""
    from ..publish import oauth

    return oauth.public_config()


@app.post("/connections/facebook/config")
def fb_config_set(payload: dict):
    """Retired: the Meta app is configured with the Cloudflare secrets META_APP_ID and
    META_APP_SECRET only (docs/OPERATOR_KEYS.md)."""
    raise HTTPException(410, "The Meta app is configured with the Cloudflare secrets META_APP_ID and META_APP_SECRET "
                             "(Workers & Pages → adpilot → Settings → Variables and Secrets), then Deploy.")


@app.get("/connections/facebook/oauth/start")
def fb_oauth_start(request: Request):
    """Build the Facebook login URL the browser opens to grant access."""
    from ..publish import oauth

    try:
        uid = (getattr(request.state, "user", None) or {}).get("id")
        return {"url": oauth.auth_url(_fb_redirect_uri(request), user_id=uid)}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/connections/facebook/callback")
def fb_oauth_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    """Facebook redirects here after the user authorises. Exchange the code for a Page
    access token, store the connection(s), and bounce back to the studio."""
    from fastapi.responses import RedirectResponse
    from ..publish import oauth

    if error:
        return RedirectResponse(url="/app?fb=denied", status_code=303)
    from ..publish.connections import scope as _conn_scope

    uid = (getattr(request.state, "user", None) or {}).get("id")
    acct = oauth.consume_state(state, user_id=uid)
    # the state is bound to the account that started the flow; a different signed-in
    # account can't complete it (and the connection is stored for the state's account)
    if acct is None or acct != _conn_scope():
        return RedirectResponse(url="/app?fb=badstate", status_code=303)
    try:
        oauth.exchange_and_connect(code, _fb_redirect_uri(request), account_id=acct)
    except Exception as e:
        _log.error("facebook oauth failed: %s", e, exc_info=True)
        return RedirectResponse(url="/app?fb=error", status_code=303)
    return RedirectResponse(url="/app?fb=connected", status_code=303)


# POST /publish, the calendar (/publish/posts*), /publish/run-due and the rest of
# publishing live in adpilot/api/routes_publish.py.


@app.get("/costs")
def costs():
    """What a picture and a video cost — in credits and EUR. The credit price is
    what drives billing (entitlements.CREDIT_WEIGHTS: a standard image = 1 credit,
    a standard 15s video = 55, a draft/template 15s video = 25, copy is free); raw
    provider list prices are shown for reference."""
    from .. import billing
    from ..providers.images import IMAGE_COSTS

    img_c = billing.op_credits("image", n=1)
    vid_c = billing.op_credits("video", n=1)
    return {
        "credit_pricing": {
            "image": {"credits": img_c,
                      "our_cost_eur": round(billing.credits_to_eur(img_c, billed=False), 3),
                      "customer_eur": round(billing.credits_to_eur(img_c, billed=True), 3)},
            "video_15s": {"credits": vid_c,
                          "our_cost_eur": round(billing.credits_to_eur(vid_c, billed=False), 2),
                          "customer_eur": round(billing.credits_to_eur(vid_c, billed=True), 2)},
            "credit_cost_eur": billing.COST_PER_CREDIT_EUR,
            "weights": billing.CREDIT_WEIGHTS,
        },
        "image_per_image_usd": {k: v for k, v in IMAGE_COSTS.items() if k != "none"},
        "video_per_15s_clip_usd": {"kling-3.0-1080p-audio": 2.52, "kling-3.0-720p-audio": 1.89, "seedance-2.5": 5.18},
        "note": "Credit pricing is what bills; provider USD prices are Dec-2026 list, for reference.",
    }


@app.get("/usage")
def usage():
    """This month's AI-image spend vs the monthly cap — for the dashboard and the
    pre-generate budget check. No secrets."""
    from ..usage import status

    return status()


@app.post("/usage/cap")
def set_usage_cap(payload: dict):
    """Set the monthly USD spend ceiling. Body: {"cap": 50}."""
    from ..usage import set_cap, status

    try:
        cap = float((payload or {}).get("cap"))
    except (TypeError, ValueError):
        raise HTTPException(400, "cap must be a number")
    set_cap(cap)
    return status()


# --------------------------------------------------------------------------- #
# Account: plan, credit balance, per-account image/video engine, BYO keys.
# Every metered plan is hard-capped (entitlements.py); plans and packs are bought
# through Stripe (routes_billing.py).
# --------------------------------------------------------------------------- #
@app.get("/plans")
def plans(request: Request):
    """The public pricing catalogue (no session needed — see routes_billing): plans
    with monthly and annual prices, credit weights and add-ons. Our cost per credit
    and the margins are internal: only the platform admin sees them.

    ``prices_exclude_vat: true`` means every amount here is the NET price, the
    ``unit_amount`` of the Stripe Price (``tax_behavior=exclusive``). Stripe Tax adds
    the buyer's VAT at checkout (reverse charge for a valid EU VAT ID). A page that
    shows these prices to consumers must display the GROSS amount for the visitor's
    country (``adpilot.vat_rates.gross(net_cents, country)``, the
    ``X-Visitor-Country`` header) and label it "incl. VAT"; net amounts may be shown
    only as the labelled business view ("excl. VAT"). Consumer Rights Directive
    Art. 6(1)(e), UCPD Art. 7(4)(c)."""
    from .. import billing, entitlements as _ent
    from ..auth import is_platform_admin
    from ..payments import stripe_billing as _sb

    out = {"plans": billing.plans(),
           "video_credits": billing.VIDEO_CREDITS,
           "credit_weights": _ent.CREDIT_WEIGHTS,
           "addons": [{"addon": k, **v} for k, v in _ent.ADDONS.items()],
           "currency": "EUR", "prices_exclude_vat": True,
           "trial_days": _sb._trial_days(), "trial_plans": list(_sb.TRIAL_PLANS),
           "payments_configured": _sb.configured()}
    from .. import billing_overage as _ov
    from .. import company as _company

    out["contact_email"] = _company.EMAIL          # Enterprise / sales contact (adpilot/company.py)

    out["overage"] = _ov.public_offer()
    # VAT-inclusive amounts for the visitor's country (X-Visitor-Country), computed here
    # with the landing page's rounding so the studio's Billing view shows the same gross
    # prices; Stripe Tax still computes the charge at checkout.
    from .. import vat_rates as _vat
    from ..payments import pricing_html as _ph

    country = _vat.visitor_country(request)
    out["vat"] = _ph.studio_vat(country)
    for p in out["plans"]:
        p["price_gross_eur"] = _ph.gross_eur(p.get("price_net_eur"), country)
        am = p.get("price_annual_month_eur")
        p["price_annual_month_gross_eur"] = _ph.gross_eur(am, country)
        p["price_annual_gross_eur"] = _ph.gross_eur(am * 12, country) if am is not None else None
    for a in out["addons"]:
        a["price_gross_eur"] = _ph.gross_eur(a.get("price_eur"), country)
    if is_platform_admin(getattr(request.state, "user", None)):
        out["credit_cost_eur"] = billing.COST_PER_CREDIT_EUR
        out["margins"] = {"plan_min": billing.MARGIN_PLAN, "credits": billing.MARGIN_CREDITS}
    else:
        for p in out["plans"]:
            p.pop("margin_at_full_use", None)
    return out


# --- engine aliasing: the browser only ever sees opaque ids (i1/i2/i3, v1..v4). The real
# provider names stay server-side so they never appear in page source or API responses. --- #
_ENGINE_A2R = {"i1": "openai", "i2": "google", "i3": "flux",
               "v1": "kling", "v2": "seedance", "v3": "veo", "v4": "runway", "v5": "wavespeed"}
_ENGINE_R2A = {r: a for a, r in _ENGINE_A2R.items()}
# A picture from the aggregator's still ladder is a picture (the studio's ``^i[0-9]$`` test
# shows the "AI photo" pill), so its image_source aliases to i4, not to the video id v5.
_IMAGE_R2A = {**_ENGINE_R2A, "wavespeed": "i4"}


def _engine_to_real(v):
    """Map an opaque engine id back to the real provider. Accepts a real name too, so the
    HTTP API and tests that pass real names keep working."""
    v = (v or "").strip().lower()
    return _ENGINE_A2R.get(v, v)


def _engine_to_alias(v):
    return _ENGINE_R2A.get((v or "").strip().lower(), v)


def _public_extra(extra):
    """Make a variant's ``ad_copy.extra`` safe to send to the browser, in place: engine
    names become their opaque aliases, and the inline base64 image is dropped when the
    stored copy (``image_url``) exists."""
    if not isinstance(extra, dict):
        return extra
    if extra.get("image_source"):
        src = str(extra["image_source"]).strip().lower()
        extra["image_source"] = _IMAGE_R2A.get(src, src)
    if extra.get("image_url") and isinstance(extra.get("image"), str) and extra["image"].startswith("data:"):
        extra.pop("image", None)
    return extra


def _alias_account(view):
    """Rewrite provider/engine names in an account view to opaque ids before it reaches the browser."""
    if isinstance(view, dict):
        p = view.get("providers")
        if isinstance(p, dict):
            view["providers"] = {k: _engine_to_alias(x) for k, x in p.items()}
        if isinstance(view.get("keys_set"), list):
            view["keys_set"] = [_engine_to_alias(x) for x in view["keys_set"]]
    return view


@app.get("/account")
def account_get(request: Request):
    """This account's plan, providers, token balance and EUR used (no key values)."""
    from .. import accounts

    acct = accounts.get_or_create(accounts.current_account_id(getattr(request.state, "user", None)))
    return _alias_account(accounts.public(acct))


@app.get("/account/usage")
def account_usage(request: Request):
    """Token + EUR usage for the dashboard meter."""
    from .. import accounts

    return _alias_account(accounts.usage(accounts.current_account_id(getattr(request.state, "user", None))))


@app.post("/account/providers")
def account_set_provider(payload: dict, request: Request):
    """Choose the engine for a medium. Body: {"media":"image"|"video","engine":"openai"|"flux"|"kling"|...}."""
    from .. import accounts

    media = (payload or {}).get("media")
    engine = _engine_to_real((payload or {}).get("engine"))
    if media not in ("image", "video"):
        raise HTTPException(400, "media must be 'image' or 'video'")
    aid = accounts.current_account_id(getattr(request.state, "user", None))
    return _alias_account(accounts.public(accounts.set_provider(aid, media, engine)))


# The only vendors a customer may bring a key for: OpenAI and Gemini for pictures,
# ElevenLabs for voice-over, fal.ai for video. Video on the house side runs on the
# platform's own aggregator too, which customers never see or key.
from ..accounts import BYO_PROVIDERS as BYO_KEY_PROVIDERS  # noqa: E402  (one list, read and write)


@app.post("/account/keys")
def account_set_key(payload: dict, request: Request):
    """Store the account's OWN key for a provider (BYO). Write-only: the value is
    never read back. Body: {"provider":"openai"|"google"|"elevenlabs"|"fal","key":"..."}
    (picture engines may be named by their opaque ids). Any other vendor is refused
    with ``byo_provider_not_allowed``."""
    from .. import accounts

    provider = (payload or {}).get("provider")
    key = (payload or {}).get("key")
    if not provider or not key:
        raise HTTPException(400, "provider and key are required")
    provider = _engine_to_real(provider)
    if provider not in BYO_KEY_PROVIDERS:
        raise HTTPException(400, {"message": "Own keys are accepted for OpenAI and Gemini (pictures), "
                                             "ElevenLabs (voice) and fal.ai (video) only.",
                                  "code": "byo_provider_not_allowed"})
    aid = accounts.current_account_id(getattr(request.state, "user", None))
    return _alias_account(accounts.public(accounts.set_key(aid, provider, key)))


@app.delete("/account/keys/{provider}")
def account_delete_key(provider: str, request: Request):
    """Forget the account's BYO key for a provider (falls back to the house key)."""
    from .. import accounts

    aid = accounts.current_account_id(getattr(request.state, "user", None))
    return _alias_account(accounts.public(accounts.delete_key(aid, _engine_to_real(provider))))


@app.post("/account/plan")
def account_set_plan(payload: dict, request: Request):
    """Customers change plan through Stripe only: this returns a checkout (or portal)
    URL — ``{"checkout": true, "url": ...}`` — and never grants a plan itself. Body:
    ``{"plan": "business", "interval": "month"|"year"}``. 503 until Stripe is
    configured. Admins use /admin/api/accounts/{id}/plan."""
    return _checkout_url(request, {"plan": (payload or {}).get("plan"),
                                   "interval": (payload or {}).get("interval") or "month"})


@app.post("/account/topup")
def account_topup(payload: dict, request: Request):
    """Customers buy credits through Stripe only: returns a checkout URL for the
    smallest credit pack (100 / 500 / 2000) that covers ``credits`` (or ``pack``).
    Never grants credits itself. Admins grant with /admin/api/accounts/{id}/tokens."""
    p = payload or {}
    pack = p.get("pack")
    if pack is None:
        try:
            want = int(p.get("credits") or 100)
        except (TypeError, ValueError):
            raise HTTPException(400, "credits must be a number")
        pack = next((n for n in (100, 500, 2000) if want <= n), 2000)
    return _checkout_url(request, {"pack": pack})


def _checkout_url(request: Request, body: dict) -> JSONResponse:
    from ..payments import stripe_billing as _sb
    from .routes_billing import billing_checkout

    user = getattr(request.state, "user", None) or {}
    from .. import accounts as _acc

    try:
        out = billing_checkout(request, body, None, user, _acc.current_account_id(user))
    except HTTPException as e:
        # 402 "payment required — use checkout" (the legacy contract of these routes);
        # the reason is in detail / code. Nothing is ever granted here.
        code = (getattr(e, "headers", None) or {}).get("X-AdPilot-Code", "checkout_unavailable")
        return JSONResponse({"detail": e.detail, "checkout": True, "code": code},
                            status_code=429 if e.status_code == 429 else 402)
    return JSONResponse({"checkout": True, **out})


# --------------------------------------------------------------------------- #
# Team members (Phase 3): an account owner invites teammates INTO their account and
# grants each a set of permissions. Everything here is scoped to the caller's account —
# you can never see or touch another tenant's users.
# --------------------------------------------------------------------------- #
@app.get("/account/members")
def account_members(request: Request):
    """This account's team (owner + members) with roles & permissions, plus the plan's
    seat budget. Viewable by any signed-in account user; only members.manage changes it."""
    from .. import accounts
    from ..users import list_users, public as _pub

    aid = accounts.current_account_id(getattr(request.state, "user", None))
    members = [_pub(u) for u in list_users(account_id=aid)]
    from .. import entitlements as _ent

    plan = _ent.canonical_plan((accounts.get_or_create(aid) or {}).get("plan"))
    seats = _ent.seat_limit(aid)
    return {"account": aid, "plan": plan, "seats": seats, "seats_used": len(members),
            "team_enabled": seats != 1, "permissions": list(auth.PERMISSIONS), "members": members}


@app.post("/account/members")
def account_add_member(payload: dict, request: Request):
    """Add a teammate to THIS account with a set of permissions. Gated by members.manage
    (the owner has it) and by the plan's seat count — teams start on Growth."""
    import time
    import uuid

    from .. import accounts
    from ..users import get_user, list_users, public as _pub, save_user

    from .. import entitlements as _ent

    aid = accounts.current_account_id(getattr(request.state, "user", None))
    try:
        seats = _ent.seat_limit(aid)
        if seats == 1:
            raise HTTPException(402, "team members need a Business plan or higher, or an extra seat")
        _ent.check_seat_limit(aid, len(list_users(account_id=aid)))
    except _ent.EntitlementError as e:
        raise _ent.http_error(e) from None
    email = ((payload or {}).get("email") or "").strip().lower()
    if "@" not in email or len(email) < 5:
        raise HTTPException(400, "enter a valid email")
    password = (payload or {}).get("password") or ""
    if len(password) < 8:
        raise HTTPException(400, "set an initial password of at least 8 characters")
    if get_user(email):
        raise HTTPException(400, "a user with that email already exists")
    from .. import team as _team

    actor = getattr(request.state, "user", None) or {"bootstrap": True}   # bootstrap-open only
    try:   # a grantor only grants what it holds; members.manage is owner-only (SEC1-09)
        perms = _team.check_grant(actor, None, (payload or {}).get("permissions") or [])
    except _team.TeamError as e:
        raise HTTPException(e.status_code, e.detail) from None
    rec = {
        "id": uuid.uuid4().hex[:16], "email": email,
        "name": ((payload or {}).get("name") or email.split("@")[0]).strip(),
        "role": "member", "platformAdmin": False, "accountId": aid, "permissions": perms,
        "password": auth.hash_password(password),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    from .. import clients as _clients

    limited = _clients.allowed_brands(actor) if not _team.is_owner(actor) else None
    saved = _pub(save_user(rec))
    if limited is not None:   # agency: a member limited to some clients adds members limited the same way
        _clients.inherit_access(aid, actor, rec["id"])
    _team.audit(aid, actor, "member.add", target=rec["id"], after=perms, detail=email)
    return saved


@app.put("/account/members/{uid}/permissions")
def account_set_member_permissions(uid: str, payload: dict, request: Request):
    """Set a member's permissions. The member must be in THIS account."""
    from .. import accounts
    from ..users import get_user_by_id, public as _pub, save_user

    aid = accounts.current_account_id(getattr(request.state, "user", None))
    rec = get_user_by_id(uid)
    if not rec or rec.get("accountId") != aid:
        raise HTTPException(404, "member not found in this account")
    if rec.get("role") == "owner":
        raise HTTPException(400, "the account owner already has every permission")
    from .. import team as _team

    actor = getattr(request.state, "user", None) or {"bootstrap": True}   # bootstrap-open only
    try:   # no self-edits, no grants beyond the caller's own permissions (SEC1-09)
        perms = _team.check_grant(actor, rec, (payload or {}).get("permissions") or [])
    except _team.TeamError as e:
        raise HTTPException(e.status_code, e.detail) from None
    from .. import clients as _clients

    if not _clients.can_manage_member(actor, rec):
        raise HTTPException(403, "this member works on clients you don't have; ask the account owner")
    before = list(rec.get("permissions") or [])
    rec = dict(rec)
    rec["permissions"] = perms
    saved = _pub(save_user(rec))
    _team.audit(aid, actor, "member.permissions", target=uid, before=before, after=perms)
    return saved


@app.delete("/account/members/{uid}")
def account_remove_member(uid: str, request: Request):
    """Remove a teammate from THIS account. The owner can't be removed."""
    from .. import accounts
    from ..users import delete_user, get_user_by_id

    aid = accounts.current_account_id(getattr(request.state, "user", None))
    rec = get_user_by_id(uid)
    if not rec or rec.get("accountId") != aid:
        raise HTTPException(404, "member not found in this account")
    if rec.get("role") == "owner":
        raise HTTPException(400, "can't remove the account owner")
    from .. import team as _team

    actor = getattr(request.state, "user", None) or {"bootstrap": True}   # bootstrap-open only
    try:
        _team.check_remove(actor, rec)
    except _team.TeamError as e:
        raise HTTPException(e.status_code, e.detail) from None
    from .. import clients as _clients

    if not _clients.can_manage_member(actor, rec):
        raise HTTPException(403, "this member works on clients you don't have; ask the account owner")
    delete_user(rec.get("email"))
    _team.audit(aid, actor, "member.remove", target=uid, before=list(rec.get("permissions") or []))
    return {"removed": uid}


@app.get("/history")
def history(request: Request, brand: str | None = None, limit: int = 12):
    """Recent generated campaigns, newest first. Images are persisted (see
    gallery.py), so each row carries its picture URLs and the credits it used.
    Powers the dashboard's recent-campaigns list."""
    from .. import clients as _clients

    allowed = _clients.allowed_brands(getattr(request.state, "user", None))   # agency client access
    try:
        adsets = [a for a in get_store().list_adsets(brand) if allowed is None or a.brand in allowed]
    except Exception:
        adsets = []
    rows = []
    for a in adsets:
        angles: list[str] = []
        category = None
        cost = 0.0
        images: list[str] = []
        credits = 0
        for v in a.variants:
            x = v.ad_copy.extra or {}
            ang = x.get("angle")
            if ang and ang not in angles:
                angles.append(ang)
            category = category or x.get("category")
            cost += float(x.get("image_cost_usd") or 0)
            if x.get("image_url"):
                images.append(x["image_url"])
            if x.get("image_source") in ("openai", "google", "wavespeed"):
                credits += 1  # one credit per AI photo actually produced
        rows.append({
            "brand": a.brand,
            "objective": a.objective.value if hasattr(a.objective, "value") else str(a.objective),
            "category": category,
            "variants": len(a.variants),
            "angles": angles,
            "cost": round(cost, 3),
            "credits": credits,
            "images": images[:6],
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "headline": a.variants[0].ad_copy.headline if a.variants else "",
            "provenance": _campaign_provenance(a),
        })
    rows.sort(key=lambda r: r["created_at"] or "", reverse=True)
    return {"campaigns": rows[: max(1, limit)]}


def _campaign_provenance(adset) -> dict:
    """The Art. 50(2) provenance record of a saved campaign: generated when any of its
    variants has generated copy or a generated picture. Campaigns saved before the
    per-variant record existed are read from the copy source and image source."""
    text_ai = image_ai = False
    for v in adset.variants:
        x = v.ad_copy.extra or {}
        rec = x.get("provenance") if isinstance(x.get("provenance"), dict) else None
        if rec:
            text_ai = text_ai or bool((rec.get("text") or {}).get("ai_generated"))
            image_ai = image_ai or bool((rec.get("media") or {}).get("ai_generated"))
        else:
            text_ai = text_ai or x.get("source") == "llm"
            image_ai = image_ai or (x.get("image_source") not in (None, "", "branded", "none", "upload", "user"))
    return _provenance.variant_record(text_ai=text_ai, image_ai=image_ai, created=adset.created_at)


@app.delete("/history")
def history_delete(request: Request, brand: str, at: str):
    """Erase a generated campaign from the account's history: the ad-set row the dashboard
    lists (named by brand + its ``created_at``) and the campaign record saved with it.
    The pictures stay stored while a scheduled post or a saved creative may still use
    them; they go with the account's retention or erasure. 404 when the row is not the
    caller's (another tenant's, or a client this member may not see)."""
    from .deps import check_brand_access

    check_brand_access(getattr(request.state, "user", None), brand, "campaign")
    store = get_store()
    try:
        adsets = store.list_adsets(brand)
    except Exception:
        adsets = []
    chosen = next((a for a in adsets if _same_at(a, at)), None)
    if chosen is None:
        raise HTTPException(status_code=404, detail="unknown campaign")
    at = _adset_at(chosen)
    if not store.delete_adset(brand, at):
        raise HTTPException(status_code=404, detail="unknown campaign")
    vids = {v.id for v in chosen.variants}
    campaigns = 0
    try:
        recs = store.list_campaigns(brand)
    except Exception as e:
        recs, _ = [], _log.warning("history delete: campaign records: %s", type(e).__name__)

    def _same_run(c) -> bool:
        if not c.created_at or not chosen.created_at:
            return False
        gap = abs((c.created_at - chosen.created_at).total_seconds())
        return gap == 0 or (gap < 60 and bool(vids) and set(c.variant_ids or ()) <= vids)

    exact = [c for c in recs if _same_run(c) and c.created_at == chosen.created_at]
    for c in exact or [c for c in recs if _same_run(c)][:1]:
        try:
            if store.delete_campaign(c.id):
                campaigns += 1
        except Exception as e:
            _log.warning("history delete: campaign record %s: %s", c.id, type(e).__name__)
    _log.info("campaign history row deleted: brand=%s at=%s (%d campaign records)", brand, at, campaigns)
    return {"deleted": True, "brand": brand, "created_at": at, "campaigns": campaigns}


def _adset_at(a) -> str:
    return a.created_at.isoformat() if a.created_at else ""


def _same_at(a, at: str) -> bool:
    """The history row's key as the dashboard lists it (``isoformat``, ``+00:00``) or as
    the generate response serialises it (``Z``)."""
    mine = _adset_at(a)
    return bool(mine) and (mine == at or mine.replace("+00:00", "Z") == at.replace("+00:00", "Z"))


@app.delete("/history/variant")
def history_variant_delete(request: Request, brand: str, at: str, id: str):
    """Erase ONE ad from a generated campaign: the variant leaves the history row and the
    campaign record's variant list; when it was the run's last ad the whole row goes
    (as DELETE /history). Pictures stay stored while a scheduled post or a saved
    creative may still use them. 404 when the row or the ad is not the caller's."""
    from .deps import check_brand_access

    check_brand_access(getattr(request.state, "user", None), brand, "campaign")
    store = get_store()
    try:
        adsets = store.list_adsets(brand)
    except Exception:
        adsets = []
    chosen = next((a for a in adsets if _same_at(a, at)), None)
    if chosen is None:
        raise HTTPException(status_code=404, detail="unknown campaign")
    keep = [v for v in chosen.variants if v.id != id]
    if len(keep) == len(chosen.variants):
        raise HTTPException(status_code=404, detail="unknown ad")
    key = _adset_at(chosen)
    if not keep:
        out = history_delete(request, brand, key)
        out.update({"id": id, "remaining": 0})
        return out
    # the stores key an ad set by brand + created_at: replace the row in place
    chosen.variants = keep
    if not store.delete_adset(brand, key):
        raise HTTPException(status_code=404, detail="unknown campaign")
    store.save_adset(chosen)
    records = 0
    try:
        for c in store.list_campaigns(brand):
            if c.created_at == chosen.created_at and id in (c.variant_ids or []):
                c.variant_ids = [x for x in c.variant_ids if x != id]
                store.save_campaign(c)
                records += 1
    except Exception as e:
        _log.warning("ad delete: campaign record: %s", type(e).__name__)
    _log.info("ad deleted from history: brand=%s at=%s (%d left)", brand, key, len(keep))
    return {"deleted": True, "brand": brand, "created_at": key, "id": id, "remaining": len(keep),
            "campaigns": records}


@app.get("/history/creatives")
def history_creatives(brand: str, at: str | None = None):
    """Full variants (copy + image URLs) of a saved campaign, so the Studio can REOPEN
    and re-display it. Matches by brand plus ``created_at`` when given, else the latest
    run for that brand."""
    try:
        adsets = get_store().list_adsets(brand)
    except Exception:
        adsets = []
    if not adsets:
        return {"brand": brand, "variants": []}

    def _iso(a):
        return a.created_at.isoformat() if a.created_at else ""

    chosen = None
    if at:
        chosen = next((a for a in adsets if _iso(a) == at), None)
    if chosen is None:
        chosen = max(adsets, key=_iso)   # most recent
    from ..render.pipeline import refresh_variant   # edits applied to linked creatives
    from ..request_ctx import get_account as _ctx_account

    variants = [refresh_variant(v.model_dump(mode="json"), _ctx_account()) for v in chosen.variants]
    for v in variants:
        _public_extra((v.get("ad_copy") or {}).get("extra"))
    return {"brand": chosen.brand, "created_at": _iso(chosen), "variants": variants}


def _media_access(request: Optional[Request], media_id: str) -> bool:
    """Whether the caller may read this media id (owner account or platform admin)."""
    from .. import gallery
    from ..auth import is_platform_admin
    from ..request_ctx import get_account

    user = getattr(getattr(request, "state", None), "user", None) if request is not None else None
    return gallery.can_access(media_id, get_account(), platform_admin=is_platform_admin(user))


_PRIVATE_MEDIA_CACHE = "private, max-age=86400"


@app.get("/gallery/{image_id}")
def gallery_image(image_id: str, request: Request = None):  # type: ignore[assignment]
    """Serve a persisted generated image by id (see gallery.py) — to its owner account
    (or the platform admin) only, with a private cache header. Durable images live in
    Convex file storage; older ones may still be on local disk. The browser only ever
    sees this same-origin path, never the storage backend."""
    from fastapi.responses import FileResponse, Response

    from .. import gallery

    if not _media_access(request, image_id):
        raise HTTPException(404, "image not found")
    # Durable store first (Convex file storage).
    data = gallery.load_durable(image_id)
    if data is not None:
        return Response(content=data, media_type="image/png",
                        headers={"Cache-Control": _PRIVATE_MEDIA_CACHE})
    # Fallback: local disk (legacy / dev).
    p = gallery.path_for(image_id)
    if not p:
        raise HTTPException(404, "image not found")
    return FileResponse(str(p), media_type="image/png", headers={"Cache-Control": _PRIVATE_MEDIA_CACHE})


_UPLOAD_MAX_BYTES = 10 * 1024 * 1024
_UPLOAD_MAX_PIXELS = 40_000_000


def _validated_png(data_url: str) -> bytes:
    """Decode a data: URL, require a real PNG/JPEG/WebP within the size/pixel caps and
    re-encode it as PNG (drops anything that isn't pixels). Raises HTTPException(400/413)."""
    import base64 as _b64
    import io

    from PIL import Image, UnidentifiedImageError

    head, _, body = data_url.partition(",")
    if not head.startswith("data:image/") or ";base64" not in head:
        raise HTTPException(400, "expected an image as a base64 data: URL")
    if len(body) > (_UPLOAD_MAX_BYTES * 4) // 3 + 8:
        raise HTTPException(413, "image is too large (max 10 MB)")
    try:
        raw = _b64.b64decode(body, validate=False)
    except Exception:
        raise HTTPException(400, "invalid base64 image data")
    if len(raw) > _UPLOAD_MAX_BYTES:
        raise HTTPException(413, "image is too large (max 10 MB)")
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format not in ("PNG", "JPEG", "WEBP"):
                raise HTTPException(400, "only PNG, JPEG or WebP images are accepted")
            if probe.width * probe.height > _UPLOAD_MAX_PIXELS:
                raise HTTPException(413, "image dimensions are too large")
            probe.verify()
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            out = io.BytesIO()
            im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(out, format="PNG")
            return out.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "the file is not a valid image")


@app.post("/media/upload")
def media_upload(payload: dict):
    """Store an uploaded or edited image (a ``data:`` URL) durably for the caller's
    account, returning ``{id, url}``. The bytes must decode as a real PNG/JPEG/WebP
    (max 10 MB, 40 MP) and are re-encoded as PNG. Needs campaigns.manage."""
    from .. import gallery

    img = (payload or {}).get("image") or ""
    if not isinstance(img, str) or not img.startswith("data:"):
        raise HTTPException(400, "expected an image as a data: URL")
    png = _validated_png(img)
    saved = gallery.save(png)
    if not saved:
        raise HTTPException(400, "could not store the image")
    image_id, url = saved
    return {"id": image_id, "url": url}


@app.post("/autopilot/launch")
def launch(req: LaunchRequest, request: Request):
    """Plan + create campaigns per channel. Goes through the same account rules as
    /generate and /video: rate limit, the trial's no-video rule, BYO key overrides and
    credit metering (template images are free like the branded fallback; each
    rendered video costs a video's credits)."""
    from .. import accounts, secrets as _secrets
    from .. import clients as _clients
    from ..autopilot import Autopilot

    from .. import entitlements as _ent
    from ..models import Platform

    _account_rate_limit(request, "launch")
    if not req.dry_run:   # tenants go live only through the explicit per-launch flow (PUB-08)
        raise HTTPException(400, "live launches go through /ads/launch/preview and /ads/launch/confirm")
    acct = accounts.get_or_create(accounts.current_account_id(getattr(request.state, "user", None)))
    if not _clients.brand_allowed(getattr(request.state, "user", None), req.brand):
        raise HTTPException(404, "unknown brand")
    router = _request_router(req.llm, none_if_absent=True)
    # At most one template video per channel is rendered: reserve that many "motion"
    # (motion graphic: template slideshow, no AI footage) spots up front (402 without video in the plan / not enough credits, 503 if the
    # billing store is down), commit the number actually rendered, release on failure.
    res = None
    if req.want_video:
        n_channels = len(req.platforms) if req.platforms else len(list(Platform))
        try:
            res = _ent.reserve(acct["id"], "video", n_channels, quality="motion",
                               meta={"route": "autopilot/launch", "brand": req.brand})
        except _ent.EntitlementError as e:
            raise _ent.http_error(e) from None
    ap = Autopilot(dry_run=True, llm=router, account_id=acct["id"])
    plan_spec = _ent.plan(acct.get("plan"))
    _ov_token = _secrets.set_key_overrides(accounts.env_key_overrides(acct) if plan_spec["byo"] else {})
    # Brand Memory leads every copy prompt of the launch too (as in /generate and /video)
    ap.llm = _brand_memory.wrap_router(router if router is not None else get_llm(), req.brand, acct.get("id"))
    try:
        results = ap.launch(
            req.brand, req.objective, req.daily_budget, platforms=req.platforms,
            language=req.language, n_variants=req.n_variants, formats=req.formats,
            want_images=req.want_images, want_video=req.want_video,
        )
    except Exception as e:
        _ent.release(res, note="autopilot launch failed")
        raise _action_error("launch", e, "launch_failed")
    except BaseException:
        _ent.release(res, note="autopilot launch failed")
        raise
    finally:
        _secrets.reset_key_overrides(_ov_token)
    videos = sum(1 for r in results for v in r["adset"].variants
                 for cr in (v.creatives or []) if getattr(cr, "video_path", None))
    credits = 0
    if res is not None:
        _ent.commit(res, used_units=min(videos, res.units), ref=f"autopilot:{req.brand}")
        credits = int(round(res.per_unit * min(videos, res.units)))
    try:
        usage = accounts.usage(acct["id"]) if res is not None else None
    except Exception:
        usage = None
    return {
        "brand": req.brand,
        "dry_run": req.dry_run,
        "credits_used": credits,
        "account_usage": usage,
        "campaigns": [
            {
                "platform": r["plan"].platform.value,
                "daily_budget": r["plan"].daily_budget,
                "campaign_id": r["campaign"].id,
                "external_id": r["result"].external_id,
                "status": r["campaign"].status.value,
                "result": r["result"].message,
                "payload": r["result"].payload,
                # EU AI Act Art. 50(2): the campaign's generated copy / pictures, machine-readable
                "provenance": _campaign_provenance(r["adset"]),
            }
            for r in results
        ],
    }


@app.post("/autopilot/optimize")
def optimize(req: OptimizeRequest, request: Request):
    """Optimizer recommendations for this account's campaigns (dry run: budgets and
    statuses are only changed live, through /ads/campaigns/*)."""
    from .. import accounts
    from ..autopilot import Autopilot

    if not req.dry_run:
        raise HTTPException(400, "live changes go through /ads/campaigns/{id}/activate and /pause")
    from .. import clients as _clients
    from .deps import check_brand_access

    user = getattr(request.state, "user", None)
    if req.brand:
        check_brand_access(user, req.brand, "brand")
    elif _clients.allowed_brands(user) is not None:      # a client-restricted member: one brand at a time
        raise HTTPException(400, "choose a brand to optimize")
    aid = accounts.current_account_id(user)
    ap = Autopilot(dry_run=True, account_id=aid)
    actions = ap.optimize(req.brand, apply=req.apply)
    return {"actions": [a.__dict__ for a in actions]}


@app.get("/campaigns")
def campaigns(brand: str | None = None):
    store = get_store()
    return [c.model_dump() for c in store.list_campaigns(brand)]


# --------------------------------------------------------------------------- #
# No-code admin page (served at / and /admin)
# --------------------------------------------------------------------------- #
from pathlib import Path as _Path

# --------------------------------------------------------------------------- #
# Bug reports + platform admin console. /admin/api/* is owner-only (role gate);
# the /admin page itself is public HTML that checks the role client-side.
# --------------------------------------------------------------------------- #
@app.post("/bugs")
def report_bug(payload: dict, request: Request):
    """Any signed-in user can report a problem; it lands in the owner's admin console."""
    from .. import bugs as _bugs

    from .. import accounts as _acc, ratelimit as _rl

    user = getattr(request.state, "user", None) or {}
    if not _rl.allow(f"bugs:{user.get('id') or _client_ip(request)}", 10, 3600.0):
        raise HTTPException(429, "too many reports — please try again later")
    title = (payload or {}).get("title")
    if not title or not str(title).strip():
        raise HTTPException(400, "a short title is required")
    b = _bugs.report(
        account_id=_acc.current_account_id(user),
        title=str(title), detail=str((payload or {}).get("detail", "")),
        area=str((payload or {}).get("area", "")),
        severity=str((payload or {}).get("severity", "medium")),
        reporter_email=user.get("email", ""), reporter_name=user.get("name", ""),
    )
    return {"ok": True, "id": b["id"]}


@app.get("/admin/api/overview")
def admin_overview(request: Request):
    """Platform KPIs for the owner console: users, subscriptions, revenue, credits, bugs."""
    from .. import accounts as _acc, billing as _bill, bugs as _bugs
    from ..users import list_users

    users = list_users()
    roles = {"owner": 0, "editor": 0, "member": 0, "viewer": 0}
    platform_admins = 0
    for u in users:
        if u.get("platformAdmin"):
            platform_admins += 1            # the operator(s) — not an account role
            continue
        r = u.get("role", "viewer")
        roles[r] = roles.get(r, 0) + 1

    accts = _acc.list_accounts() or []
    plan_dist: dict = {}
    inc = used = purch = 0
    from ..payments import stripe_billing as _sb

    stripe_mrr = _sb.mrr_summary()          # from Stripe subscription data, not plan labels
    mrr = float(stripe_mrr.get("mrr_eur") or 0)
    for a in accts:
        plan = a.get("plan", "trial")
        plan_dist[plan] = plan_dist.get(plan, 0) + 1
        c = a.get("credits") or {}
        inc += max(0, int(c.get("included", 0)))
        used += int(c.get("used", 0))
        purch += int(c.get("purchased", 0))

    return {
        "users": {"total": len(users), "platform_admins": platform_admins,
                  "account_owners": roles.get("owner", 0), "by_role": roles},
        "accounts": {"total": len(accts), "by_plan": plan_dist},
        "revenue": {
            "mrr_eur": round(mrr, 2), "arr_eur": round(mrr * 12, 2), "mrr_source": "stripe",
            "mrr_by_plan_eur": stripe_mrr.get("by_plan_eur", {}), "addons_mrr_eur": stripe_mrr.get("addons_eur", 0),
            "subscriptions": stripe_mrr.get("subscriptions", {}),
            "topup_eur": _bill.topup_price_eur(purch),
            "consumed_value_eur": _bill.credits_to_eur(used, billed=True),
        },
        "credits": {"included": inc, "used": used, "purchased": purch},
        "bugs": _bugs.counts(),
        "plan_prices": {k: v["price_net_eur"] for k, v in _bill.PLANS.items()},
    }


@app.get("/admin/api/users")
def admin_users(request: Request):
    """Users with their role + workspace plan, for the admin users table."""
    from .. import accounts as _acc
    from ..users import list_users

    out = []
    for u in list_users():
        acct = _acc.get_account(_acc.current_account_id(u))
        out.append({
            "id": u.get("id"), "email": u.get("email"), "name": u.get("name"),
            "role": u.get("role"), "created_at": u.get("created_at"),
            "plan": (acct or {}).get("plan"),
        })
    return {"users": out}


@app.get("/admin/api/bugs")
def admin_bugs(request: Request, status: Optional[str] = None):
    from .. import bugs as _bugs

    return {"bugs": _bugs.list_bugs(status), "counts": _bugs.counts()}


@app.get("/admin/api/presenters/house")
def admin_house_cast(request: Request):
    """The platform's default presenter cast and whether its engine is configured."""
    from ..video import casting as _casting

    return {"enabled": _casting.house_enabled(), "available": _casting.available(),
            "wanted": [e["name"] for e in _casting.HOUSE_CAST],
            "presenters": [_casting.public(r) for r in _casting.house_records()]}


@app.post("/admin/api/presenters/house")
def admin_house_cast_seed(request: Request, payload: Optional[dict] = None):
    """(Re)cast the default presenters that are missing or failed. ``{"force": true}``
    retries failed ones at once instead of after the hour."""
    from ..video import casting as _casting

    if not _casting.house_enabled():
        raise HTTPException(409, "the default cast is switched off on this deployment")
    if not _casting.available():
        raise HTTPException(503, "no portrait engine is configured")
    queued = _casting.seed_house(force=bool((payload or {}).get("force")))
    return {"queued": queued, "presenters": [_casting.public(r) for r in _casting.house_records()]}


@app.post("/admin/api/bugs/{bug_id}")
def admin_bug_update(bug_id: str, payload: dict, request: Request):
    from .. import bugs as _bugs

    try:
        rec = _bugs.set_status(bug_id, (payload or {}).get("status"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not rec:
        raise HTTPException(404, "bug not found")
    return {"ok": True, "bug": rec}


# --- platform-admin account management (goodwill, discounts, block/renew, delete) --- #
@app.get("/admin/api/accounts")
def admin_accounts(request: Request):
    """Every tenant: owner, plan, subscription status, discount, credit usage, members."""
    from .. import accounts as _acc
    from ..payments import stripe_billing as _sb
    from ..users import get_user_by_id, list_users

    out = []
    for t in _acc.list_tenants():
        aid = t.get("id")
        sub = _acc.get_or_create(aid)
        u = _acc.usage(aid)
        owner = get_user_by_id(t.get("ownerUserId")) or {}
        out.append({
            "id": aid, "name": t.get("name"), "created_at": t.get("created_at"),
            "owner": {"id": owner.get("id"), "email": owner.get("email"), "name": owner.get("name")},
            "plan": sub.get("plan"),
            # the VAT number Stripe collected and its VIES check (read-only; None = none given)
            "vat": _sb.tax_id_of(aid),
            # the console shows an admin hold as "blocked"; billing_status is the real one
            "status": "blocked" if sub.get("adminHold") else sub.get("status"),
            "billing_status": sub.get("status"), "on_hold": bool(sub.get("adminHold")),
            "discount_pct": sub.get("discountPct") or 0,
            "members": len(list_users(account_id=aid)),
            "credits": {"included": u["included"], "purchased": u["purchased"], "used": u["used"],
                        "remaining": u["remaining"], "unlimited": u["unlimited"]},
        })
    out.sort(key=lambda a: a.get("created_at") or "")
    return {"accounts": out}


@app.post("/admin/api/accounts/{aid}/tokens")
def admin_grant_tokens(aid: str, payload: dict, request: Request):
    """Goodwill: credit tokens to an account for free."""
    from .. import accounts as _acc

    try:
        credits = int((payload or {}).get("credits", (payload or {}).get("tokens")))
    except (TypeError, ValueError):
        raise HTTPException(400, "credits must be an integer")
    if credits <= 0:
        raise HTTPException(400, "credits must be positive")
    if not _acc.get_tenant(aid):
        raise HTTPException(404, "account not found")
    return {"ok": True, "usage": _acc.topup(aid, credits)}


@app.post("/admin/api/accounts/{aid}/discount")
def admin_set_discount(aid: str, payload: dict, request: Request):
    from .. import accounts as _acc

    try:
        pct = int((payload or {}).get("pct", (payload or {}).get("discount")))
    except (TypeError, ValueError):
        raise HTTPException(400, "pct must be an integer 0–100")
    if not _acc.get_tenant(aid):
        raise HTTPException(404, "account not found")
    return {"ok": True, "account": _acc.public(_acc.set_discount(aid, pct))}


@app.post("/admin/api/accounts/{aid}/status")
def admin_set_status(aid: str, payload: dict, request: Request):
    """Block / unblock / cancel / renew a subscription (active|blocked|canceled|trial)."""
    from .. import accounts as _acc

    status = ((payload or {}).get("status") or "").strip().lower()
    if status not in ("active", "blocked", "canceled", "trial", "past_due"):
        raise HTTPException(400, "status must be active, blocked, canceled, trial or past_due")
    if not _acc.get_tenant(aid):
        raise HTTPException(404, "account not found")
    return {"ok": True, "account": _acc.public(_acc.set_status(aid, status))}


@app.post("/admin/api/accounts/{aid}/plan")
def admin_set_account_plan(aid: str, payload: dict, request: Request):
    """Admin override of an account's plan (renew / move tier)."""
    from .. import accounts as _acc, billing

    from .. import entitlements as _ent

    raw = str((payload or {}).get("plan") or "").strip().lower()
    plan = _ent.canonical_plan(raw) if (raw in billing.PLANS or raw in _ent.PLAN_ALIASES) else None
    if not plan:
        raise HTTPException(400, f"unknown plan '{raw[:40]}'")
    if not _acc.get_tenant(aid):
        raise HTTPException(404, "account not found")
    return {"ok": True, "account": _acc.public(_acc.set_plan(aid, plan))}


@app.delete("/admin/api/accounts/{aid}")
def admin_delete_account(aid: str, request: Request):
    """Delete an account and everything in it (adpilot/gdpr.py erase_account)."""
    from .. import accounts as _acc

    if not _acc.get_tenant(aid):
        raise HTTPException(404, "account not found")
    from .. import gdpr as _gdpr

    try:   # full erasure: Stripe hook, connections, media, every tenant table, users, workspace
        report = _gdpr.erase_account(aid, actor=(getattr(request.state, "user", None) or {}).get("id") or "admin")
    except _gdpr.GdprError as e:
        raise HTTPException(e.status_code, e.detail)
    return {"deleted": aid, "report": report}


from fastapi.responses import HTMLResponse as _HTMLResponse

_STUDIO_HTML = _Path(__file__).parent / "studio.html"
_LANDING_HTML = _Path(__file__).parent / "landing.html"
_ADMIN_HTML = _Path(__file__).parent / "admin.html"


def _csp_page(path: "_Path"):
    """Serve a page with per-response script nonces (adpilot/csp.py)."""
    from .. import csp as _csp

    return _csp.page_response(_page(path), path.name)


def _page(path: "_Path") -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return "<h1>AdPilot</h1><p>Page missing.</p>"


@app.get("/", response_class=_HTMLResponse)
def landing_page(request: Request):
    """Public marketing landing page in five languages (adpilot/landing.py): every
    number comes from the plan catalog / entitlements, prices are VAT-inclusive for
    the visitor's country, served through adpilot/public_site.py (canonical,
    hreflang, shared footer, per-response script nonces)."""
    from .. import landing as _landing

    return _landing.respond(request)


@app.get("/app", response_class=_HTMLResponse)
def studio_page(request: Request):
    """The product — the multi-brand studio (gates content client-side via /auth/me).
    Served split and versioned, with the signed-in user's boot data embedded
    (adpilot/api/studio_page.py)."""
    from . import studio_page as _sp

    return _sp.respond(request)


@app.get("/admin", response_class=_HTMLResponse)
def admin_page():
    """The platform admin console. Public HTML that checks the owner role client-side;
    every /admin/api/* endpoint is owner-gated server-side."""
    return _csp_page(_ADMIN_HTML)


@app.get("/docs", response_class=_HTMLResponse)
def docs_page(request: Request):
    """Technical documentation (adpilot/docs_page/, EN/RO/EL/FR/DE): plans, networks, roles,
    API routes and limits are rendered from the code; served through public_site."""
    from .. import docs_page as _docs

    return _docs.respond(request)


@app.get("/help", response_class=_HTMLResponse)
def help_page(request: Request):
    """Help center in EN/RO/EL/FR/DE (adpilot/help_center): facts from the code, button
    names from the studio string tables; served through public_site."""
    from .. import help_center as _help

    return _help.respond(request)


# --------------------------------------------------------------------------- #
# Feature routers. Each lives in adpilot/api/routes_<name>.py and is listed ONCE in
# adpilot/api/routers.py :: ROUTERS (see ARCHITECTURE.md > Extension contracts).
# --------------------------------------------------------------------------- #
from .routers import ROUTERS as _ROUTERS  # noqa: E402

for _r in _ROUTERS:
    app.include_router(_r)


# Observability (adpilot/observability.py): request ids, JSON logs with secret
# redaction, metrics and sanitised 500s. Installed last so it wraps everything.
from ..observability import install as _install_observability  # noqa: E402

_install_observability(app)
