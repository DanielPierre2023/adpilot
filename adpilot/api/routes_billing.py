"""Billing routes — Stripe Checkout, Customer Portal, webhook, summary, email verification.

| Route | Who | What |
| --- | --- | --- |
| ``POST /billing/checkout`` | ``billing.plan`` (plans, extra brand/seat) or ``tokens.add`` (packs) | ``{url, id, mode}`` — a Checkout Session, or a portal "confirm update" session for an existing subscriber |
| ``POST /billing/portal`` | ``billing.plan`` | ``{url}`` — Stripe Customer Portal (``{"flow": "cancel"}``: straight to cancelling) |
| ``POST /billing/webhook`` | public, ``Stripe-Signature`` | Stripe events (see adpilot/payments/stripe_billing.py) |
| ``GET /billing/summary`` | viewer | plan, status, period, meters, overage; invoices for ``billing.plan`` holders |
| ``GET /billing/overage`` | viewer | this account's overage setting, prices, this period's overage usage and cost |
| ``PUT /billing/overage`` | ``billing.plan`` | ``{enabled, cap_eur}`` — turn metered overage on (cap required) or off |
| ``POST /account/email/verify/start`` | signed-in | email a 6-digit code |
| ``POST /account/email/verify/confirm`` | signed-in | ``{code}`` |
| ``GET /admin/api/billing`` | platform admin | MRR from Stripe subscription data |

``GET /plans`` (in app.py) is made public here: it is the public pricing catalogue.
"""
from __future__ import annotations

import os
from typing import Optional

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .. import billing_overage as _billing_overage  # noqa: F401  (registers the overage report jobs)
from ..payments import stripe_billing as sb
from .deps import (current_account_id, current_user, new_router, optional_user, register_public_path,
                   require_platform_admin, require_role)

router = new_router(tags=["billing"])
register_public_path("/billing/webhook")
register_public_path("/plans")

PACKS = {"100": "credits_100", "500": "credits_500", "2000": "credits_2000"}


def _err(e: sb.BillingError) -> HTTPException:
    return HTTPException(e.status_code, e.detail, headers={"X-AdPilot-Code": e.code})


def _origin(request: Request) -> str:
    """Success / cancel / return URLs are built from ADPILOT_PUBLIC_ORIGIN; in
    development the request's own base URL is used when it isn't set."""
    po = (os.environ.get("ADPILOT_PUBLIC_ORIGIN") or "").strip().rstrip("/")
    if po:
        return po if "://" in po else "https://" + po
    from ..auth import is_production

    if is_production():
        raise HTTPException(503, "ADPILOT_PUBLIC_ORIGIN is not set", headers={"X-AdPilot-Code": "payments_not_configured"})
    return str(request.base_url).rstrip("/")


def _can(user: dict, perm: str) -> bool:
    from ..auth import has_permission, is_platform_admin

    return bool(is_platform_admin(user) or has_permission(user, perm))


@router.post("/billing/checkout")
def billing_checkout(request: Request, body: Optional[dict] = Body(None),
                     _r=Depends(require_role("viewer")), user: dict = Depends(current_user),
                     aid: str = Depends(current_account_id)):
    """Body: ``{"plan": "business", "interval": "month"|"year"}``, ``{"addon":
    "credits_500"|"publishes_100"|"extra_brand"|"extra_seat", "quantity": n}`` or
    ``{"pack": 100|500|2000}``. Plan and recurring add-ons need ``billing.plan``;
    packs need ``tokens.add``."""
    from .. import ratelimit

    b = body or {}
    plan = (str(b.get("plan") or "").strip().lower() or None)
    addon = (str(b.get("addon") or "").strip().lower() or None)
    if b.get("pack") is not None:
        addon = PACKS.get(str(b.get("pack")).strip())
        if not addon:
            raise HTTPException(400, "pack must be 100, 500 or 2000", headers={"X-AdPilot-Code": "bad_pack"})
    if bool(plan) == bool(addon):
        raise HTTPException(400, "choose either a plan or an add-on", headers={"X-AdPilot-Code": "bad_checkout"})
    perm = "tokens.add" if addon and addon not in sb.RECURRING_ADDONS else "billing.plan"
    if not _can(user, perm):
        raise HTTPException(403, f"your role isn't allowed to {perm}", headers={"X-AdPilot-Code": "no_permission"})
    if not ratelimit.allow(f"checkout:{aid}", 20, 600):
        raise HTTPException(429, "too many checkout attempts — try again in a few minutes",
                            headers={"X-AdPilot-Code": "rate_limited"})
    interval = str(b.get("interval") or "month").strip().lower()
    interval = {"monthly": "month", "annual": "year", "yearly": "year"}.get(interval, interval)
    try:
        return sb.create_checkout(aid, user, _origin(request), plan=plan, interval=interval, addon=addon,
                                  quantity=b.get("quantity", 1), locale=b.get("locale"))
    except sb.BillingError as e:
        raise _err(e) from None


@router.post("/billing/portal")
def billing_portal(request: Request, body: Optional[dict] = Body(None), _r=Depends(require_role("viewer")),
                   user: dict = Depends(current_user), aid: str = Depends(current_account_id)):
    """Body (optional) ``{"flow": "cancel"}`` opens the portal straight on cancelling the
    plan subscription (at the end of the paid period, as the portal is configured)."""
    if not _can(user, "billing.plan"):
        raise HTTPException(403, "your role isn't allowed to billing.plan", headers={"X-AdPilot-Code": "no_permission"})
    if not sb.configured():
        raise _err(sb.NotConfigured("payments are not configured yet — please try again later"))
    flow = str((body or {}).get("flow") or "").strip().lower()
    try:
        if flow == "cancel":
            return sb.create_cancel_portal(aid, _origin(request))
        return sb.create_portal(aid, _origin(request))
    except sb.BillingError as e:
        raise _err(e) from None


@router.post("/billing/webhook")
async def billing_webhook(request: Request, _u=Depends(optional_user)):
    """Stripe → AdPilot. Authenticated by the Stripe-Signature HMAC over the raw body;
    never by a session. 503 until STRIPE_WEBHOOK_SECRET is set (fail closed)."""
    try:
        size = int(request.headers.get("content-length") or 0)
    except ValueError:
        size = 0
    if size > sb.MAX_WEBHOOK_BYTES:
        return JSONResponse({"detail": "payload too large"}, status_code=413)
    raw = await request.body()
    status, body = await run_in_threadpool(sb.handle_webhook, raw, request.headers.get("stripe-signature"))
    return JSONResponse(body, status_code=status)


@router.get("/billing/summary")
def billing_summary(invoices: bool = True, _r=Depends(require_role("viewer")), user: dict = Depends(current_user),
                    aid: str = Depends(current_account_id)):
    """``?invoices=false`` skips the invoice list (a Stripe call): the dashboard's plan
    card needs only the plan, period and meters."""
    try:
        return sb.summary(aid, include_invoices=invoices and _can(user, "billing.plan"))
    except sb.BillingError as e:
        raise _err(e) from None


def _overage_err(e) -> HTTPException:
    return HTTPException(e.status_code, e.detail, headers={"X-AdPilot-Code": e.code})


@router.get("/billing/overage")
def billing_overage_get(_r=Depends(require_role("viewer")), aid: str = Depends(current_account_id)):
    """The caller's own account only: there is no account parameter."""
    from .. import billing_overage, entitlements

    try:
        return billing_overage.view(aid)
    except entitlements.EntitlementError as e:
        raise entitlements.http_error(e) from None


@router.put("/billing/overage")
def billing_overage_put(body: Optional[dict] = Body(None), _r=Depends(require_role("viewer")),
                        user: dict = Depends(current_user), aid: str = Depends(current_account_id)):
    """Body ``{"enabled": true, "cap_eur": 50}`` (the cap is required to turn it on,
    10–1000 EUR) or ``{"enabled": false}``. Needs ``billing.plan`` (the owner, or a
    member the owner delegated billing to)."""
    from .. import billing_overage, entitlements, ratelimit

    if not _can(user, "billing.plan"):
        raise HTTPException(403, "your role isn't allowed to billing.plan", headers={"X-AdPilot-Code": "no_permission"})
    b = body or {}
    if not isinstance(b.get("enabled"), bool):
        raise HTTPException(400, "enabled must be true or false", headers={"X-AdPilot-Code": "overage_bad_request"})
    if not ratelimit.allow(f"overage:{aid}", 20, 600):
        raise HTTPException(429, "too many changes — try again in a few minutes",
                            headers={"X-AdPilot-Code": "rate_limited"})
    try:
        return billing_overage.update(aid, enabled=b["enabled"], cap_eur=b.get("cap_eur"),
                                      actor=str(user.get("email") or user.get("id") or ""))
    except billing_overage.OverageError as e:
        raise _overage_err(e) from None
    except entitlements.EntitlementError as e:
        raise entitlements.http_error(e) from None


@router.post("/account/email/verify/start")
def verify_email_start(_r=Depends(require_role("viewer")), user: dict = Depends(current_user),
                       aid: str = Depends(current_account_id)):
    from .. import email_verify

    try:
        return email_verify.start(aid, user)
    except email_verify.VerifyError as e:
        raise HTTPException(e.status_code, e.detail) from None


@router.post("/account/email/verify/confirm")
def verify_email_confirm(body: Optional[dict] = Body(None), _r=Depends(require_role("viewer")),
                         user: dict = Depends(current_user), aid: str = Depends(current_account_id)):
    from .. import email_verify

    try:
        return email_verify.confirm(aid, user, str((body or {}).get("code") or ""))
    except email_verify.VerifyError as e:
        raise HTTPException(e.status_code, e.detail) from None


@router.get("/admin/api/billing")
def admin_billing(_a=Depends(require_platform_admin)):
    """Platform revenue from Stripe subscription data (not plan labels)."""
    return {"mrr": sb.mrr_summary(), "payments_configured": sb.configured(),
            "webhook_configured": sb.webhook_configured(), "test_mode": sb.test_mode()}
