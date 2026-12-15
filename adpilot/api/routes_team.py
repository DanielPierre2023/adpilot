"""Campaign OS routes: the marketing team that plans unasked (``adpilot/campaign_os``).

GET/PUT /team/profile               who the account plans for (company / creator / agency / other)
POST   /team/run                    start a team run for a brand (job ``team.campaign``)
GET    /team/plans?brand=           the account's team plans      GET /team/plans/{id}  one plan
PATCH  /team/plans/{id}             edit: drop / change slots, ideas, pillars, positioning text
DELETE /team/plans/{id}
POST   /team/plans/{id}/adopt       write the calendar into the campaign planner (the Calendar view)
GET    /team/benchmarks             the facts the team plans with, each with its source

The production team (``adpilot/campaign_os/production.py``), on an adopted plan:
GET    /team/plans/{id}/production                  the run (or none), the estimate and the options
POST   /team/plans/{id}/production                  build the visuals (job ``team.produce``; 202)
POST   /team/plans/{id}/production/items/{sid}      {action: approve | redo}
POST   /team/plans/{id}/production/approve          {week?} approve every finished item (of a week)
"""
from __future__ import annotations

import datetime as _dt
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .. import entitlements as ent
from .. import planner
from ..campaign_os import benchmarks as B
from ..campaign_os import production, team
from ..models import MAX_PLATFORMS, Objective, Platform
from ._intel_common import brand_or_404, rate_limit
from .deps import check_brand_access, current_account_id, current_user, new_router, require_perm, require_role

_log = logging.getLogger("adpilot.api.team")
router = new_router(tags=["team"])

_INTENT = "^(" + "|".join(team.INTENTS) + ")$"
_PLATFORM = "^(" + "|".join(B.CADENCE) + ")$"


class ProfileIn(BaseModel):
    intent: str = Field(pattern=_INTENT)
    goal: Optional[str] = Field(None, max_length=300)
    niche: Optional[str] = Field(None, max_length=120)
    primary_platform: Optional[str] = Field(None, pattern=_PLATFORM)
    followers: Optional[dict[str, int]] = None
    hours_per_week: Optional[int] = Field(None, ge=0, le=100)


class RunIn(BaseModel):
    brand: str = Field(max_length=120)
    objective: Objective = Objective.awareness
    platforms: list[Platform] = Field(default_factory=list, max_length=MAX_PLATFORMS)
    start: Optional[_dt.date] = None
    language: Optional[str] = Field(None, max_length=20, pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z]{2,4})?$")


class SlotChange(BaseModel):
    date: Optional[_dt.date] = None
    platform: Optional[str] = Field(None, pattern=_PLATFORM)
    format: Optional[str] = Field(None, pattern=r"^(image|video|carousel|story)$")
    theme: Optional[str] = Field(None, max_length=300)
    hook: Optional[str] = Field(None, max_length=300)
    status: Optional[str] = Field(None, pattern="^(planned|skipped)$")


class PositioningChange(BaseModel):
    promise: Optional[str] = Field(None, max_length=300)
    tension: Optional[str] = Field(None, max_length=300)
    job_to_be_done: Optional[str] = Field(None, max_length=300)
    show_format: Optional[str] = Field(None, max_length=300)
    tone: Optional[str] = Field(None, max_length=200)


class PlanPatch(BaseModel):
    drop_slots: list[str] = Field(default_factory=list, max_length=60)
    slots: dict[str, SlotChange] = Field(default_factory=dict)
    drop_ideas: list[str] = Field(default_factory=list, max_length=12)
    drop_pillars: list[str] = Field(default_factory=list, max_length=5)
    positioning: Optional[PositioningChange] = None


def _plan_or_404(pid: str, aid: str, user: Optional[dict]) -> dict:
    p = team.get(pid, aid)
    if not p:
        raise HTTPException(404, "unknown plan")
    check_brand_access(user, p.get("brand"), "plan")
    return p


@router.get("/team/profile")
def profile_get(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return team.get_profile(aid)


@router.put("/team/profile")
def profile_put(body: ProfileIn, _p=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    data = body.model_dump(exclude_none=True)
    if "followers" in data:
        data["followers"] = {k: max(0, min(1_000_000_000, int(v))) for k, v in data["followers"].items() if k in B.CADENCE}
    return team.save_profile(aid, data)


@router.post("/team/run")
def run_start(body: RunIn, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
              aid=Depends(current_account_id)):
    from .. import entitlements as ent

    b = brand_or_404(body.brand, aid, user)
    if body.start and body.start < datetime.now(timezone.utc).date():
        raise HTTPException(422, "the start day has passed")
    try:
        ent.require_active(aid)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    rate_limit("team", aid)
    rec = team.start(aid, b.slug, objective=body.objective.value, platforms=[p.value for p in body.platforms],
                     language=body.language or "", start_on=body.start)
    return team.public(rec)


@router.get("/team/plans")
def plans_list(brand: Optional[str] = None, limit: int = 20, _r=Depends(require_role("viewer")),
               user=Depends(current_user), aid=Depends(current_account_id)):
    from .. import clients as _clients

    if brand:
        check_brand_access(user, brand, "plan")
    allowed = _clients.allowed_brands(user)
    rows = [p for p in team.list_for(aid, brand, limit) if allowed is None or p.get("brand") in allowed]
    keep = ("id", "brand", "intent", "objective", "platforms", "status", "summary", "source", "job_id",
            "planner_id", "createdAt", "updatedAt")
    return {"plans": [{**{k: p.get(k) for k in keep},
                       "done": sum(1 for s in p.get("steps") or [] if s.get("status") == "done"),
                       "slots": len((p.get("calendar") or {}).get("slots") or [])} for p in rows]}


@router.get("/team/plans/{pid}")
def plan_get(pid: str, _r=Depends(require_role("viewer")), user=Depends(current_user), aid=Depends(current_account_id)):
    return team.public(_plan_or_404(pid, aid, user))


@router.patch("/team/plans/{pid}")
def plan_patch(pid: str, body: PlanPatch, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
               aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    if p.get("status") != "ready":
        raise HTTPException(409, "the team is still working on this plan")
    patch = body.model_dump(exclude_none=True)
    for sid, ch in list((patch.get("slots") or {}).items()):
        if ch.get("date"):
            ch["date"] = ch["date"].isoformat()
    team.edit(p, patch)
    return team.public(team.save(aid, p))


@router.delete("/team/plans/{pid}")
def plan_delete(pid: str, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
                aid=Depends(current_account_id)):
    _plan_or_404(pid, aid, user)
    team.delete(pid, aid)
    return {"ok": True}


@router.post("/team/plans/{pid}/adopt")
def plan_adopt(pid: str, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
               aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    if p.get("status") != "ready":
        raise HTTPException(409, "the team is still working on this plan")
    try:
        saved = team.adopt(aid, p)
    except ValueError as e:
        raise HTTPException(422, str(e))
    team.save(aid, p)
    return {"planner_id": saved["id"], "slots": len(saved.get("slots") or []), "start": saved.get("start"),
            "end": saved.get("end")}


@router.get("/team/benchmarks")
def benchmarks_get(_r=Depends(require_role("viewer"))):
    return {"cadence": {k: {"min": v["min"], "target": v["target"], "max": v["max"], "why": v["why"].public()}
                        for k, v in B.CADENCE.items()},
            "windows": {k: {"days": list(v["days"]), "hours": list(v["hours"]), "why": v["why"].public()}
                        for k, v in B.WINDOWS.items()},
            "creator_stages": [{"key": s["key"], "max_followers": s["max_followers"], "posts_per_week": s["posts_per_week"],
                                "seconds": list(s["seconds"]), "platforms": s["platforms"], "why": s["why"].public()}
                               for s in B.CREATOR_STAGES],
            "sources": B.all_sources(), "checked": B.CHECKED}


# --------------------------------------------------------------------------- #
# the production team
# --------------------------------------------------------------------------- #
class ProduceIn(BaseModel):
    tier: str = Field("draft", pattern="^(draft|standard)$")
    twin_id: Optional[str] = Field(None, max_length=40)
    weeks: Optional[list[int]] = Field(None, max_length=12)


class ItemAction(BaseModel):
    action: str = Field(pattern="^(approve|redo)$")


class ApproveIn(BaseModel):
    week: Optional[int] = Field(None, ge=1, le=60)


def _twins_ready(aid: str) -> list[dict]:
    from .. import twin as tw

    try:
        return [{"id": r["id"], "name": r.get("name"), "language": r.get("language")}
                for r in tw._records(aid) if production.twin_ready(r)]
    except Exception:
        return []


def _twin(aid: str, tid: Optional[str]) -> Optional[dict]:
    from .. import twin as tw

    if not tid:
        return None
    rec = tw.get(aid, tid)
    if not production.twin_ready(rec):
        raise HTTPException(422, "that twin is not ready to present (consent and voice must both be done)")
    return rec


def _adopted(p: dict, aid: str) -> dict:
    pplan = planner.get(p.get("planner_id") or "", aid) if p.get("planner_id") else None
    if not pplan:
        raise HTTPException(422, "adopt the plan first: the production team builds the Calendar")
    return pplan


@router.get("/team/plans/{pid}/production")
def production_get(pid: str, tier: str = "draft", twin_id: Optional[str] = None, _r=Depends(require_role("viewer")),
                   user=Depends(current_user), aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    rec = production.for_plan(p, aid)
    est = None
    pplan = planner.get(p.get("planner_id") or "", aid) if p.get("planner_id") else None
    if pplan:
        try:
            twin = _twin(aid, twin_id)
        except HTTPException:
            twin = None
        est = production.estimate(aid, pplan, tier=tier if tier in production.TIERS else "draft", twin=twin)
    return {"production": production.public(rec), "estimate": est, "adopted": bool(pplan),
            "options": {"tiers": list(production.TIERS), "twins": _twins_ready(aid),
                        "video": bool(ent.plan(ent.plan_of(aid))["video"])}}


@router.post("/team/plans/{pid}/production", status_code=202)
def production_start(pid: str, body: ProduceIn, _p=Depends(require_perm("campaigns.manage")),
                     user=Depends(current_user), aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    rate_limit("team", aid)
    if p.get("status") != "ready":
        raise HTTPException(409, "the team is still working on this plan")
    pplan = _adopted(p, aid)
    twin = _twin(aid, body.twin_id)
    try:
        rec = production.start(aid, p, pplan, tier=body.tier, twin=twin, weeks=body.weeks)
    except ent.EntitlementError as e:
        raise ent.http_error(e)
    except ValueError as e:
        code = 409 if "still working" in str(e) else 422
        raise HTTPException(code, str(e))
    p["production_id"] = rec["id"]
    team.save(aid, p)
    return production.public(rec)


def _production_or_404(p: dict, aid: str) -> dict:
    rec = production.for_plan(p, aid)
    if not rec:
        raise HTTPException(404, "nothing has been produced for this plan yet")
    return rec


@router.post("/team/plans/{pid}/production/items/{sid}")
def production_item(pid: str, sid: str, body: ItemAction, _p=Depends(require_perm("campaigns.manage")),
                    user=Depends(current_user), aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    rec = _production_or_404(p, aid)
    if body.action == "redo":
        rate_limit("team", aid)
    try:
        rec = production.review(aid, rec, sid[:16], body.action)
    except LookupError:
        raise HTTPException(404, "unknown item")
    except ValueError as e:
        raise HTTPException(409, str(e))
    return production.public(rec)


@router.post("/team/plans/{pid}/production/approve")
def production_approve(pid: str, body: ApproveIn, _p=Depends(require_perm("campaigns.manage")),
                       user=Depends(current_user), aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    rec = _production_or_404(p, aid)
    return production.public(production.approve_all(aid, rec, body.week))
