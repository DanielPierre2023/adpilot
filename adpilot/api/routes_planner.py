"""Campaign planner routes: a dated plan of creative slots per brand (``adpilot/planner.py``).

POST /plans                         direct a plan (one metered LLM task, offline fallback)
GET  /plans?brand=                  the account's plans          GET /plans/{id}  one plan
DELETE /plans/{id}
GET  /plans/slots?start&end&brand   slots in a date range (the Calendar)
PATCH /plans/{id}/slots/{sid}       move / edit / mark a slot
POST /plans/{id}/slots/{sid}/brief  save the slot as a brief and say how to call /generate with it
"""
from __future__ import annotations

import datetime as _dt
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from .. import brand_memory as bm
from .. import planner
from ..models import MAX_PLATFORMS, Objective, Platform
from ._intel_common import brand_or_404, metered, rate_limit
from .deps import check_brand_access, current_account_id, current_user, new_router, require_perm, require_role

_log = logging.getLogger("adpilot.api.planner")
router = new_router(tags=["planner"])


class PlanIn(BaseModel):
    brand: str = Field(max_length=120)
    objective: Objective = Objective.traffic
    budget: float = Field(0, ge=0, le=10_000_000)
    start: date
    end: date
    markets: list[str] = Field(default_factory=list, max_length=planner.MAX_MARKETS)
    platforms: list[Platform] = Field(default_factory=lambda: [Platform.meta], max_length=MAX_PLATFORMS)
    cadence: int = Field(3, ge=1, le=7)
    focus: Optional[str] = Field(None, max_length=300)
    notes: Optional[str] = Field(None, max_length=1000)
    language: Optional[str] = Field(None, max_length=20, pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z]{2,4})?$")

    @field_validator("markets")
    @classmethod
    def _markets(cls, v):
        from ..expand import locales

        out = []
        for m in v:
            lc = locales.get(str(m))
            if lc is None:
                raise ValueError(f"unknown market {str(m)[:8]!r}")
            if lc.market not in out:
                out.append(lc.market)
        return out


class SlotPatch(BaseModel):
    date: Optional[_dt.date] = None          # the type is spelt via the module: the field shadows the name
    platform: Optional[Platform] = None
    market: Optional[str] = Field(None, max_length=8)
    format: Optional[str] = Field(None, pattern=r"^(image|video|carousel|story)$")
    theme: Optional[str] = Field(None, max_length=300)
    hook: Optional[str] = Field(None, max_length=300)
    angle: Optional[str] = Field(None, max_length=60)
    status: Optional[str] = Field(None, pattern="^(" + "|".join(planner.SLOT_STATUSES) + ")$")
    budget: Optional[float] = Field(None, ge=0, le=10_000_000)
    creative_ids: Optional[list[str]] = Field(None, max_length=20)


def _plan_or_404(pid: str, aid: str, user: Optional[dict]) -> dict:
    p = planner.get(pid, aid)
    if not p:
        raise HTTPException(404, "unknown plan")
    check_brand_access(user, p.get("brand"), "plan")
    return p


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _date(v: Optional[str], default: date) -> date:
    if not v:
        return default
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        raise HTTPException(422, "dates are YYYY-MM-DD")


@router.post("/campaign-plans")
def plan_create(body: PlanIn, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
                aid=Depends(current_account_id)):
    from ..brand.intelligence import find_target
    from ..shield import provenance

    b = brand_or_404(body.brand, aid, user)
    span = (body.end - body.start).days + 1
    if span < planner.MIN_DAYS:
        raise HTTPException(422, f"a plan covers at least {planner.MIN_DAYS} days")
    if span > planner.MAX_DAYS:
        raise HTTPException(422, f"a plan covers at most {planner.MAX_DAYS} days")
    if body.end < _today():
        raise HTTPException(422, "the period has already ended")
    target = find_target(b, body.focus) if body.focus else None
    if body.focus and target is None:
        raise HTTPException(422, "unknown section — pick one from the brand map")
    rate_limit("plan", aid)
    with metered(aid, "plan") as llm:
        plan = planner.build_plan(
            b, objective=body.objective.value, budget=body.budget, start=body.start, end=body.end,
            markets=body.markets, platforms=[p.value for p in body.platforms], cadence=body.cadence,
            target=target, notes=body.notes or "", language=body.language or "",
            router=bm.wrap_router(llm, b.slug, aid) if llm else None)
    plan["provenance"] = provenance.record("text", ai_generated=plan.get("source") == "llm")
    saved = planner.save(aid, plan)
    return planner.public(saved)


@router.get("/campaign-plans")
def plan_list(brand: Optional[str] = None, limit: int = 50, _r=Depends(require_role("viewer")),
              user=Depends(current_user), aid=Depends(current_account_id)):
    from .. import clients as _clients

    if brand:
        check_brand_access(user, brand, "plan")
    allowed = _clients.allowed_brands(user)
    rows = [p for p in planner.list_for(aid, brand, limit) if allowed is None or p.get("brand") in allowed]
    keep = ("id", "brand", "objective", "budget", "currency", "start", "end", "markets", "platforms", "summary",
            "source", "updatedAt")
    return {"plans": [{**{k: p.get(k) for k in keep}, "slots": len(p.get("slots") or []),
                       "generated": sum(1 for s in p.get("slots") or [] if s.get("status") != "planned")}
                      for p in rows]}


@router.get("/campaign-plans/slots")
def plan_slots(start: Optional[str] = None, end: Optional[str] = None, brand: Optional[str] = None,
               _r=Depends(require_role("viewer")), user=Depends(current_user), aid=Depends(current_account_id)):
    from .. import clients as _clients

    s = _date(start, _today() - timedelta(days=31))
    e = _date(end, s + timedelta(days=62))
    if e < s or (e - s).days > 400:
        raise HTTPException(422, "the range is empty or longer than 400 days")
    if brand:
        check_brand_access(user, brand, "plan")
    allowed = _clients.allowed_brands(user)
    rows = planner.slots_between(aid, s, e, brand)
    return {"slots": [r for r in rows if allowed is None or r.get("brand") in allowed]}


@router.get("/campaign-plans/{pid}")
def plan_get(pid: str, _r=Depends(require_role("viewer")), user=Depends(current_user),
             aid=Depends(current_account_id)):
    return planner.public(_plan_or_404(pid, aid, user))


@router.delete("/campaign-plans/{pid}")
def plan_delete(pid: str, _r=Depends(require_role("editor")), user=Depends(current_user),
                aid=Depends(current_account_id)):
    _plan_or_404(pid, aid, user)
    planner.delete(pid, aid)
    return {"deleted": True}


@router.patch("/campaign-plans/{pid}/slots/{sid}")
def slot_patch(pid: str, sid: str, body: SlotPatch, _r=Depends(require_role("editor")), user=Depends(current_user),
               aid=Depends(current_account_id)):
    p = _plan_or_404(pid, aid, user)
    slot = planner.find_slot(p, sid)
    if slot is None:
        raise HTTPException(404, "unknown slot")
    data = body.model_dump(exclude_none=True)
    if "date" in data:
        d = data.pop("date")
        if not p["start"] <= d.isoformat() <= p["end"]:
            raise HTTPException(422, "the day is outside the plan's period")
        slot["date"] = d.isoformat()
        slot["phase"] = next((ph["name"] for ph in p.get("phases") or [] if ph["start"] <= slot["date"] <= ph["end"]),
                             slot.get("phase"))
    if "platform" in data:
        slot["platform"] = data.pop("platform").value
    if "market" in data:
        from ..expand import locales

        m = data.pop("market")
        lc = locales.get(m) if m else None
        if m and lc is None:
            raise HTTPException(422, "unknown market")
        slot["market"] = lc.market if lc else ""
    if "creative_ids" in data:
        data["creative_ids"] = [str(x)[:64] for x in data["creative_ids"]]
        data.setdefault("status", "generated" if data["creative_ids"] else slot.get("status"))
    for k in ("theme", "hook", "angle"):
        if k in data:
            data[k] = planner._s(data[k], 300)
    if "budget" in data:
        data["budget"] = round(float(data["budget"]), 2)
    slot.update(data)
    p["slots"].sort(key=lambda s: (s["date"], s["sid"]))
    saved = planner.save(aid, p)
    return {"slot": planner.find_slot(saved, sid), "plan_id": saved["id"], "version_at": saved.get("updatedAt")}


@router.post("/campaign-plans/{pid}/slots/{sid}/brief")
def slot_brief(pid: str, sid: str, _r=Depends(require_role("editor")), user=Depends(current_user),
               aid=Depends(current_account_id)):
    """The slot as a saved brief, plus the /generate body that follows it."""
    p = _plan_or_404(pid, aid, user)
    slot = planner.find_slot(p, sid)
    if slot is None:
        raise HTTPException(404, "unknown slot")
    brief = bm.get_brief(slot.get("brief_id"), aid) if slot.get("brief_id") else None
    if not brief:
        brief = bm.save_brief(aid, p["brand"], "plan", planner.brief_text(p, slot),
                              meta={"plan": p["id"], "slot": sid, "date": slot["date"]})
        slot["brief_id"] = brief["id"]
        planner.save(aid, p)
    fmt = {"image": ["square"], "carousel": ["square", "portrait"], "story": ["story"], "video": ["story"]}
    gen = {"brand": p["brand"], "brief_id": brief["id"], "platforms": [slot["platform"]],
           "objective": p.get("objective"), "language": p.get("language") or None,
           "market": slot.get("market") or None, "focus": p.get("focus") or None,
           "formats": fmt.get(slot.get("format"), ["square"]), "want_images": slot.get("format") != "video",
           "n_variants": 2}
    return {"brief_id": brief["id"], "generate": {k: v for k, v in gen.items() if v is not None}}
