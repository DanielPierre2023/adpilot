"""Operations routes: account lifecycle, GDPR, metrics and maintenance.

Public (no session; each authenticates itself):

* ``POST /auth/consent``           ``{"accept": true}`` → sets the signed consent cookie
                                   that the next signup records (terms/privacy versions).
* ``POST /auth/password/forgot``   ``{"email"}`` → always 200 (no enumeration); emails a
                                   single-use reset link when the account exists.
* ``POST /auth/password/reset``    ``{"token", "password"}`` → new password, every
                                   session revoked.
* ``POST /auth/invite/preview``    ``{"token"}`` → ``{email, workspace, role}``.
* ``POST /auth/invite/accept``     ``{"token", "password", "name"}`` → creates the login
                                   and signs it in.
* ``POST /ops/maintenance/run``    ``X-Cron-Secret`` → retention + metrics flush.
* ``GET  /ops/readyz``             ``X-Cron-Secret`` → detailed readiness for the
                                   post-deploy check (which secrets are configured, and
                                   ``legacy_media``: how many legacy media references remain).
* ``POST /ops/legacy-media/migrate`` ``X-Cron-Secret`` → one resumable batch of the legacy
                                   media migration (``adpilot/media_migrate.py``).

Signed in:

* ``GET  /auth/security``          MFA status, consent, whether MFA is required.
* ``POST /auth/password/change``   ``{"current_password", "new_password"}``.
* ``POST /auth/logout-all``        revoke every session of the caller.
* ``POST /auth/mfa/setup``         ``{"password"}`` → ``{secret, otpauth_uri}`` (pending).
* ``POST /auth/mfa/activate``      ``{"code"}`` → enables TOTP, returns recovery codes.
* ``POST /auth/mfa/disable``       ``{"password", "code"}`` (refused for platform admins
                                   while MFA is enforced).
* ``GET|POST /account/invites``, ``DELETE /account/invites/{id}`` — team invites
  (owner / ``members.manage``).
* ``POST /account/export``         owner: prepare a ZIP of the workspace's data and media
                                   in the background (202 + job); 3 an hour.
* ``GET  /account/export/{id}``    owner: download the prepared ZIP (24 h).
* ``DELETE /account``              owner: ``{"password", "confirm": "DELETE", "code"?}``
                                   erases the workspace (GDPR art. 17).
* ``GET  /admin/api/ops/metrics``  platform admin: counters per day + this instance.
"""
from __future__ import annotations

import hmac
import os
import time
from typing import Optional

from fastapi import Body, Depends, HTTPException, Request, Response

from .. import auth_lifecycle as lc
from .. import media_migrate as _media_migrate
from ..observability import metrics
from .deps import (current_account_id, new_router, optional_user, register_public_path, require_perm,
                   require_platform_admin, require_role)

router = new_router(tags=["ops"])

for _p in ("/auth/consent", "/auth/password/forgot", "/auth/password/reset", "/auth/invite/preview",
           "/auth/invite/accept", "/ops/maintenance/run", "/ops/readyz", "/ops/legacy-media/migrate"):
    register_public_path(_p)


def _err(e: lc.LifecycleError) -> HTTPException:
    return HTTPException(e.status_code, e.detail, headers={"X-AdPilot-Code": e.code} if e.code else None)


def _ip(request: Request) -> str:
    from ..request_ctx import client_ip

    return client_ip(request.headers, request.client.host if request.client else None)


def _dev_base(request: Request) -> str:
    return str(request.base_url)


def _issue_session(request: Request, response: Response, user: dict, *, mfa: bool = False) -> None:
    from .app import _set_session

    _set_session(request, response, user, mfa=mfa)


def _cron_ok(request: Request) -> None:
    want = os.environ.get("ADPILOT_CRON_SECRET", "").strip()
    got = (request.headers.get("x-cron-secret") or "").strip()
    if not want:
        raise HTTPException(503, "disabled: ADPILOT_CRON_SECRET not set")
    if not got or not hmac.compare_digest(got.encode(), want.encode()):
        raise HTTPException(401, "bad cron secret")


def _real_user(user: Optional[dict]) -> dict:
    if not user or user.get("bootstrap") or not user.get("id"):
        raise HTTPException(401, "sign in required")
    return user


# --------------------------------------------------------------------------- #
# consent
# --------------------------------------------------------------------------- #
@router.post("/auth/consent")
def auth_consent(request: Request, response: Response, body: Optional[dict] = Body(None),
                 _u=Depends(optional_user)):
    from .. import consent
    from .app import _request_is_https

    if (body or {}).get("accept") is not True:
        response.delete_cookie(consent.COOKIE, path="/auth/")
        return {"accepted": False, **consent.versions()}
    response.set_cookie(consent.COOKIE, consent.make_cookie(), max_age=consent.COOKIE_TTL_S, httponly=True,
                        samesite="strict", secure=_request_is_https(request), path="/auth/")
    return {"accepted": True, **consent.versions(), "required": consent.required()}


# --------------------------------------------------------------------------- #
# password reset / change, sessions
# --------------------------------------------------------------------------- #
@router.post("/auth/password/forgot")
def password_forgot(request: Request, body: dict = Body(...), _u=Depends(optional_user)):
    try:
        out = lc.request_reset(str(body.get("email") or ""), _ip(request), _dev_base(request))
    except lc.LifecycleError as e:
        raise _err(e)
    metrics.incr("auth_reset_requested")
    return out


@router.post("/auth/password/reset")
def password_reset(request: Request, body: dict = Body(...), _u=Depends(optional_user)):
    from .. import ratelimit

    if not ratelimit.allow(f"pwreset-confirm:{_ip(request)}", 10, 600):
        raise HTTPException(429, "too many attempts — try again later")
    try:
        lc.reset_password(str(body.get("token") or ""), str(body.get("password") or ""))
    except lc.LifecycleError as e:
        raise _err(e)
    metrics.incr("auth_reset_done")
    return {"ok": True, "detail": "Your password was changed. Sign in with the new one."}


@router.post("/auth/password/change")
def password_change(request: Request, response: Response, body: dict = Body(...),
                    user=Depends(require_role("viewer"))):
    from .. import ratelimit

    u = _real_user(user)
    if not ratelimit.allow(f"pwchange:{u['id']}", 5, 600):
        raise HTTPException(429, "too many attempts — try again later")
    try:
        rec = lc.change_password(u, str(body.get("current_password") or ""), str(body.get("new_password") or ""))
    except lc.LifecycleError as e:
        raise _err(e)
    _issue_session(request, response, rec, mfa=bool(u.get("mfa")))   # this device stays signed in
    metrics.incr("auth_password_changed")
    return {"ok": True, "detail": "Password changed. Other devices were signed out."}


@router.post("/auth/logout-all")
def logout_all(response: Response, user=Depends(require_role("viewer"))):
    from .. import auth

    u = _real_user(user)
    auth.revoke_sessions(u["id"])
    response.delete_cookie(auth.COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/auth/security")
def security_status(user=Depends(require_role("viewer"))):
    from .. import consent, mfa

    u = _real_user(user)
    try:
        c = consent.get(u["id"])
    except Exception:
        c = None
    return {"mfa": mfa.status(u["id"]), "session_mfa": bool(u.get("mfa")),
            "mfa_required": bool(u.get("platformAdmin")) and mfa.enforced_for_admins(),
            "consent": {k: (c or {}).get(k) for k in ("terms", "privacy", "at")} if c else None,
            "current_versions": consent.versions()}


# --------------------------------------------------------------------------- #
# MFA
# --------------------------------------------------------------------------- #
def _reauth(u: dict, password: str) -> dict:
    from .. import auth, ratelimit, users

    if not ratelimit.allow(f"reauth:{u['id']}", 8, 600):
        raise HTTPException(429, "too many attempts — try again later")
    rec = users.get_user_by_id(u["id"])
    if not rec or not auth.verify_password(password or "", rec.get("password", "")):
        raise HTTPException(400, "your password isn't right", headers={"X-AdPilot-Code": "bad_password"})
    return rec


@router.post("/auth/mfa/setup")
def mfa_setup(body: dict = Body(...), user=Depends(require_role("viewer"))):
    from .. import mfa

    u = _real_user(user)
    rec = _reauth(u, str(body.get("password") or ""))
    # Replacing an active factor needs that factor, exactly like turning it off:
    # a session plus the password alone must not be enough to swap in a new device.
    if mfa.is_enabled(u["id"]) and not mfa.verify(u["id"], str(body.get("code") or "")):
        raise HTTPException(400, "enter a current code from your authenticator app",
                            headers={"X-AdPilot-Code": "mfa_invalid"})
    return mfa.begin(u["id"], rec.get("email") or "")


@router.post("/auth/mfa/activate")
def mfa_activate(request: Request, response: Response, body: dict = Body(...),
                 user=Depends(require_role("viewer"))):
    from .. import mfa, ratelimit, users

    u = _real_user(user)
    if not ratelimit.allow(f"mfa-activate:{u['id']}", 8, 600):
        raise HTTPException(429, "too many attempts — try again later")
    try:
        out = mfa.activate(u["id"], str(body.get("code") or ""))
    except mfa.MfaError as e:
        raise HTTPException(400, str(e))
    _issue_session(request, response, users.get_user_by_id(u["id"]) or u, mfa=True)
    metrics.incr("auth_mfa_enabled")
    return out


@router.post("/auth/mfa/disable")
def mfa_disable(body: dict = Body(...), user=Depends(require_role("viewer"))):
    from .. import mfa

    u = _real_user(user)
    if u.get("platformAdmin") and mfa.enforced_for_admins():
        raise HTTPException(400, "two-factor sign-in is required for platform admins")
    _reauth(u, str(body.get("password") or ""))
    if mfa.is_enabled(u["id"]) and not mfa.verify(u["id"], str(body.get("code") or "")):
        raise HTTPException(400, "enter a current code from your authenticator app")
    mfa.disable(u["id"])
    return {"enabled": False}


# --------------------------------------------------------------------------- #
# invites
# --------------------------------------------------------------------------- #
@router.get("/account/invites")
def invites_list(_g=Depends(require_perm("members.manage")), aid: str = Depends(current_account_id)):
    return {"invites": lc.list_invites(aid)}


@router.post("/account/invites")
def invites_create(request: Request, body: dict = Body(...), user=Depends(require_perm("members.manage")),
                   aid: str = Depends(current_account_id)):
    from .. import entitlements

    u = _real_user(user)
    try:
        if entitlements.seat_limit(aid) == 1:
            raise HTTPException(402, "team members need a Business plan or higher, or an extra seat")
        return lc.invite(aid, u, str(body.get("email") or ""), list(body.get("permissions") or []),
                         str(body.get("role") or "member"), _dev_base(request))
    except lc.LifecycleError as e:
        raise _err(e)
    except entitlements.EntitlementError as e:
        raise entitlements.http_error(e) from None


@router.delete("/account/invites/{invite_id}")
def invites_revoke(invite_id: str, _g=Depends(require_perm("members.manage")),
                   aid: str = Depends(current_account_id)):
    import re

    if not re.fullmatch(r"[a-f0-9]{16}", invite_id or ""):
        raise HTTPException(404, "invite not found")
    if not lc.revoke_invite(aid, invite_id):
        raise HTTPException(404, "invite not found")
    return {"revoked": invite_id}


@router.post("/auth/invite/preview")
def invite_preview(request: Request, body: dict = Body(...), _u=Depends(optional_user)):
    from .. import ratelimit

    if not ratelimit.allow(f"invite-preview:{_ip(request)}", 20, 600):
        raise HTTPException(429, "too many attempts — try again later")
    try:
        return lc.preview_invite(str(body.get("token") or ""))
    except lc.LifecycleError as e:
        raise _err(e)


@router.post("/auth/invite/accept")
def invite_accept(request: Request, response: Response, body: dict = Body(...), _u=Depends(optional_user)):
    from .. import ratelimit
    from ..users import public

    if not ratelimit.allow(f"invite-accept:{_ip(request)}", 10, 600):
        raise HTTPException(429, "too many attempts — try again later")
    from .app import _require_sessions_available

    _require_sessions_available()
    try:
        rec = lc.accept_invite(str(body.get("token") or ""), str(body.get("password") or ""),
                               body.get("name"))
    except lc.LifecycleError as e:
        raise _err(e)
    except Exception as e:
        from .. import entitlements

        if isinstance(e, entitlements.EntitlementError):
            raise entitlements.http_error(e) from None
        raise
    _issue_session(request, response, rec)
    metrics.incr("auth_invite_accepted")
    return public(rec)


# --------------------------------------------------------------------------- #
# GDPR
# --------------------------------------------------------------------------- #
@router.post("/account/export", status_code=202)
def account_export_start(user=Depends(require_role("owner")), aid: str = Depends(current_account_id)):
    """Prepare a workspace export in the background. Returns the export id and the job
    to poll (``GET /jobs/{job_id}``); when the job succeeds its result carries the
    ``downloadUrl``. Owners only, 3 exports an hour."""
    from .. import gdpr, ratelimit

    _real_user(user)
    if not ratelimit.allow(f"export:{aid}", 3, 3600):
        raise HTTPException(429, "you can export 3 times an hour — try again later")
    try:
        rec = gdpr.start_export(aid)
    except gdpr.GdprError as e:
        raise HTTPException(e.status_code, e.detail)
    metrics.incr("gdpr_export")
    out = gdpr.public_export(rec)
    out["statusUrl"] = f"/jobs/{rec['jobId']}"
    return out


@router.get("/account/export/{export_id}")
@router.head("/account/export/{export_id}", include_in_schema=False)
def account_export_download(export_id: str, user=Depends(require_role("owner")),
                            aid: str = Depends(current_account_id)):
    """The prepared ZIP (owner of that workspace only). 404 unknown / another
    workspace's export, 409 still being prepared, 410 expired. HEAD lets the studio
    confirm the file is there before it starts a browser download, so an error is
    never saved to disk as a file."""
    from fastapi.responses import FileResponse

    from .. import gdpr

    _real_user(user)
    try:
        path, name = gdpr.export_file(aid, export_id)
    except gdpr.GdprError as e:
        raise HTTPException(e.status_code, e.detail)
    return FileResponse(str(path), media_type="application/zip", filename=name,
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/account")
def account_erase(response: Response, body: dict = Body(...), user=Depends(require_role("owner")),
                  aid: str = Depends(current_account_id)):
    from .. import auth, gdpr, mfa

    u = _real_user(user)
    if u.get("platformAdmin"):
        raise HTTPException(400, "the platform admin account can't be deleted here")
    if str(body.get("confirm") or "") != "DELETE":
        raise HTTPException(400, 'type DELETE to confirm')
    _reauth(u, str(body.get("password") or ""))
    if mfa.is_enabled(u["id"]) and not mfa.verify(u["id"], str(body.get("code") or "")):
        raise HTTPException(400, "enter a current code from your authenticator app")
    try:
        report = gdpr.erase_account(aid, actor=u["id"])
    except gdpr.GdprError as e:
        raise HTTPException(e.status_code, e.detail)
    response.delete_cookie(auth.COOKIE_NAME, path="/")
    metrics.incr("gdpr_erasure")
    return {"deleted": True, "report": report}


# --------------------------------------------------------------------------- #
# platform admin + cron
# --------------------------------------------------------------------------- #
@router.get("/admin/api/ops/metrics")
def ops_metrics(days: int = 7, _a=Depends(require_platform_admin)):
    metrics.flush()
    return {"days": metrics.read(days), "this_instance": metrics.local_snapshot(),
            "ratelimit_backend": __import__("adpilot.ratelimit", fromlist=["backend"]).backend()}


@router.post("/ops/maintenance/run")
def maintenance_run(request: Request, _u=Depends(optional_user)):
    from .. import gdpr

    _cron_ok(request)
    deadline = time.time() + 25
    out = gdpr.run_retention()
    out["metrics_flushed"] = metrics.flush()
    if os.environ.get("ADPILOT_STAGE") == "staging":  # no minute cron there
        from ..twin.backfill import run_idle
        run_idle(deadline)
    return out


@router.get("/ops/readyz")
def readyz_detail(request: Request, _u=Depends(optional_user)):
    """Readiness with configuration flags, for the post-deploy check (cron secret)."""
    from .. import __version__, auth, email as _email
    from ..staging_access import staging_config_proofs, staging_index_matches
    from ..store import get_store

    _cron_ok(request)
    extra = {}
    if request.query_params.get("framing") == "1":
        from ..twin import framing
        extra["framing_ready"] = framing.healthy()
    if request.query_params.get("coverage") == "1":
        from ..twin import backfill
        extra["framing_coverage"] = backfill.coverage()
    try:
        h = get_store().health()
    except Exception as e:
        h = {"ready": False, "status": "error", "detail": type(e).__name__}
    env = os.environ
    return {"ready": bool(h.get("ready")), "status": h.get("status"), "backend": h.get("backend"),
            **extra,
            "version": __version__,
            **({"staging_revision": env.get("ADPILOT_STAGING_REVISION"),
                "staging_index_matches": staging_index_matches(env.get("ADPILOT_STAGING_REVISION")),
                "staging_config": staging_config_proofs(env)} if env.get("ADPILOT_STAGE") == "staging" else {}),
            "backend_key_configured": bool((env.get("ADPILOT_BACKEND_KEY") or "").strip()),
            "auth_secret_configured": auth.sessions_available(),
            "encryption_key_configured": bool((env.get("ADPILOT_ENCRYPTION_KEY") or "").strip()),
            "public_origin_configured": bool(lc.public_origin()),
            "email_provider": _email.provider(),
            "sentry": bool((env.get("SENTRY_DSN") or "").strip()),
            "ratelimit_backend": __import__("adpilot.ratelimit", fromlist=["backend"]).backend(),
            "legacy_media": _media_migrate.report()}


@router.post("/ops/legacy-media/migrate")
def legacy_media_migrate(request: Request, body: Optional[dict] = Body(None), _u=Depends(optional_user)):
    """Run (or resume) one bounded batch of the legacy media migration (cron secret).
    Body: ``{"dry_run": bool, "max_tenants": int (1-500, default 100), "restart": bool,
    "accept_unverified": bool}`` (the last: an operator decision after reviewing the
    unverified ids, see :func:`media_migrate.run`). Call again until ``complete`` is
    true; see deploy/cloudflare/README.md."""
    _cron_ok(request)
    b = body or {}
    try:
        n = max(1, min(500, int(b.get("max_tenants") or 100)))
    except (TypeError, ValueError):
        raise HTTPException(400, "max_tenants must be a number")
    try:
        return _media_migrate.run(dry_run=bool(b.get("dry_run")), max_tenants=n, restart=bool(b.get("restart")),
                                  accept_unverified=b.get("accept_unverified") is True)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
