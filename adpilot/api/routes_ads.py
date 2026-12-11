"""Paid ads per tenant: ad-account connections, spend caps, explicit launches, the
closed loop and creative-level analytics.

| Route | Guard |
| --- | --- |
| GET /ads/accounts | viewer |
| PUT /ads/accounts/{network} (pick ad account / Page / pixel) | owner |
| DELETE /ads/accounts/{network} | owner |
| GET /ads/settings | viewer; PUT owner (mode auto needs the password) |
| POST /ads/launch/preview | perm ads.spend |
| POST /ads/launch/confirm (typed phrase + password) | perm ads.spend |
| GET /ads/campaigns, GET /ads/campaigns/{id} | perm campaigns.view |
| POST /ads/campaigns/{id}/activate (password) / pause | perm ads.spend |
| POST /ads/campaigns/{id}/sync | perm campaigns.view |
| GET /ads/report | perm campaigns.view |

Connecting Meta uses the generic owner-only ``/connect/meta_ads/start`` flow
(connector ``meta_ads`` in ``adpilot/ads/accounts.py``).
"""
from __future__ import annotations

from fastapi import Body, Depends, HTTPException

from .. import clients as cl
from ..ads import accounts, insights, launch, loop, safety  # noqa: F401  (loop registers its hook)
from .deps import current_account_id, new_router, require_perm, require_role

router = new_router(tags=["ads"])


def _http(e: Exception) -> HTTPException:
    return HTTPException(getattr(e, "status_code", 400), getattr(e, "detail", str(e)))


def _brand_ok(user: dict, brand: str) -> None:
    if not cl.brand_allowed(user, brand):
        raise HTTPException(404, "unknown brand")


def _campaign(aid: str, user: dict, cid: str) -> dict:
    rec = launch.get_campaign(aid, cid)
    if not rec or not cl.brand_allowed(user, rec.get("brand") or ""):
        raise HTTPException(404, "unknown campaign")
    return rec


# -- connections ------------------------------------------------------------ #
@router.get("/ads/accounts")
def ads_accounts(user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return {"networks": accounts.overview(aid)}


@router.put("/ads/accounts/{network}")
def ads_account_select(network: str, body: dict = Body(...), user=Depends(require_role("owner")),
                       aid=Depends(current_account_id)):
    try:
        return accounts.public(accounts.select(aid, network, body or {}))
    except accounts.AdAccountError as e:
        raise _http(e) from None


@router.delete("/ads/accounts/{network}")
def ads_account_disconnect(network: str, user=Depends(require_role("owner")), aid=Depends(current_account_id)):
    if network not in accounts.NETWORKS:
        raise HTTPException(404, "unknown ad network")
    return {"disconnected": accounts.disconnect(aid, network)}


# -- caps / loop settings --------------------------------------------------- #
@router.get("/ads/settings")
def ads_settings(user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return {**safety.get_settings(aid), "monthSpend": safety.month_spend(aid)}


@router.put("/ads/settings")
def ads_settings_set(body: dict = Body(...), user=Depends(require_role("owner")), aid=Depends(current_account_id)):
    body = dict(body or {})
    reauthed = False
    if body.get("mode") == "auto":
        try:
            launch.reauth(user, str(body.pop("password", "") or ""))
        except launch.LaunchError as e:
            raise _http(e) from None
        reauthed = True
    body.pop("password", None)
    try:
        return safety.set_settings(aid, body, actor=user, reauthed=reauthed)
    except safety.SafetyError as e:
        raise _http(e) from None


# -- launches --------------------------------------------------------------- #
@router.post("/ads/launch/preview")
def ads_launch_preview(body: dict = Body(...), user=Depends(require_perm("ads.spend")),
                       aid=Depends(current_account_id)):
    _brand_ok(user, str((body or {}).get("brand") or ""))
    try:
        return launch.preview(aid, user, body or {})
    except (launch.LaunchError, safety.SafetyError) as e:
        raise _http(e) from None


@router.post("/ads/launch/confirm")
def ads_launch_confirm(body: dict = Body(...), user=Depends(require_perm("ads.spend")),
                       aid=Depends(current_account_id)):
    b = body or {}
    try:
        return launch.confirm(aid, user, str(b.get("intent_id") or ""), str(b.get("phrase") or ""),
                              str(b.get("password") or ""))
    except (launch.LaunchError, safety.SafetyError) as e:
        raise _http(e) from None


# -- campaigns -------------------------------------------------------------- #
@router.get("/ads/campaigns")
def ads_campaigns(brand: str = "", user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    allowed = cl.allowed_brands(user)
    rows = launch.list_campaigns(aid, allowed)
    if brand:
        rows = [r for r in rows if r.get("brand") == brand]
    return {"campaigns": [launch.public(r) for r in rows]}


@router.get("/ads/campaigns/{cid}")
def ads_campaign(cid: str, user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    return launch.public(_campaign(aid, user, cid))


@router.post("/ads/campaigns/{cid}/activate")
def ads_campaign_activate(cid: str, body: dict = Body(default={}), user=Depends(require_perm("ads.spend")),
                          aid=Depends(current_account_id)):
    _campaign(aid, user, cid)
    try:
        return launch.public(launch.set_status(aid, user, cid, "active", str((body or {}).get("password") or "")))
    except (launch.LaunchError, safety.SafetyError) as e:
        raise _http(e) from None
    except RuntimeError as e:
        raise HTTPException(502, str(e)[:300]) from None


@router.post("/ads/campaigns/{cid}/pause")
def ads_campaign_pause(cid: str, user=Depends(require_perm("ads.spend")), aid=Depends(current_account_id)):
    _campaign(aid, user, cid)
    try:
        return launch.public(launch.set_status(aid, user, cid, "paused"))
    except (launch.LaunchError, safety.SafetyError) as e:
        raise _http(e) from None
    except RuntimeError as e:
        raise HTTPException(502, str(e)[:300]) from None


@router.post("/ads/campaigns/{cid}/sync")
def ads_campaign_sync(cid: str, user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    rec = _campaign(aid, user, cid)
    try:
        return launch.public(insights.sync_campaign(aid, rec, safety.get_settings(aid)))
    except launch.LaunchError as e:
        raise _http(e) from None
    except RuntimeError as e:
        raise HTTPException(502, str(e)[:300]) from None


@router.get("/ads/report")
def ads_report(brand: str = "", user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    if brand:
        _brand_ok(user, brand)
    return insights.report(aid, cl.allowed_brands(user), brand=brand)
