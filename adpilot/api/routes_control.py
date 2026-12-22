"""API keys propose actions. Authenticated tenant owners review them."""

from fastapi import Depends, HTTPException, Path, Query, Response

from ..store import get_store
from . import tool_control as ctl
from .deps import current_account_id, new_router, register_public_path, require_role
from .routes_api import api_key, _call

router = new_router(tags=["tool control"])
# Skip session middleware on this exact path only. api_key validates every call.
register_public_path("/actions/preview")
owner = require_role("owner")


def controlled(aid=Depends(current_account_id)):
    if not ctl.guarded(aid):
        raise HTTPException(404, "tool control disabled")
    return aid


@router.get("/api/v1/tool-catalog")
def catalog(
    response: Response, version: int = Query(1, ge=1, le=1), p=Depends(api_key)
):
    response.headers["Cache-Control"] = "private, no-store"
    return _call(ctl.catalog, p)


@router.get("/actions/policy")
def policy(response: Response, user=Depends(owner), aid=Depends(controlled)):
    response.headers["Cache-Control"] = "private, no-store"
    store = get_store()
    head = store.control_read(aid, "policy")
    return {
        "version": head.get("seq", 0),
        "policy": head.get("policy"),
        "used_units": store.control_read(aid, ctl.daily()).get("units", 0),
        "frozen": ctl.enabled("TOOL_FREEZE", aid),
        "reviewer_id": user["id"],
    }


@router.put("/actions/policy")
def update(req: ctl.Update, user=Depends(owner), aid=Depends(controlled)):
    return ctl.change_policy(aid, user, req.expected_version, req.policy)


@router.post("/actions/policy/restore")
def restore(req: ctl.Restore, user=Depends(owner), aid=Depends(controlled)):
    prev = get_store().control_read(aid, f"version{req.from_version}")
    if not prev:
        raise HTTPException(404, "unknown policy version")
    return ctl.change_policy(
        aid,
        user,
        req.expected_version,
        ctl.Policy.model_validate(prev["policy"]),
        req.from_version,
    )


@router.post("/actions/preview")
def preview(req: ctl.Preview, response: Response, p=Depends(api_key)):
    response.headers["Cache-Control"] = "no-store"
    controlled(p["account"])
    return _call(ctl.preview, p, req)


@router.post("/actions/inspect")
def inspect_action(
    req: ctl.Confirm, response: Response, user=Depends(owner), aid=Depends(controlled)
):
    response.headers["Cache-Control"] = "no-store"
    return _call(ctl.confirm, aid, user, req, inspect_only=True)


@router.post("/actions/confirm")
def confirm(
    req: ctl.Confirm, response: Response, user=Depends(owner), aid=Depends(controlled)
):
    response.headers["Cache-Control"] = "no-store"
    return _call(ctl.confirm, aid, user, req)


@router.get("/actions/ledger/{action_id}")
def ledger(
    response: Response,
    action_id: str = Path(pattern=r"^a[0-9a-f]{64}$"),
    user=Depends(owner),
    aid=Depends(controlled),
):
    response.headers["Cache-Control"] = "no-store"
    entry = get_store().control_read(aid, action_id)
    if not entry or not ctl.clients.brand_allowed(user, entry["brand"]):
        raise HTTPException(404, "unknown action")
    return entry


@router.post("/actions/ledger/{action_id}/reconcile")
def resolve(
    req: ctl.Resolve,
    action_id: str = Path(pattern=r"^a[0-9a-f]{64}$"),
    user=Depends(owner),
    aid=Depends(controlled),
):
    return ctl.reconcile(aid, user, action_id, req)
