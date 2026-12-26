"""The Agent (track: agent): the studio's side panel talks to these routes.

* ``POST /agent/messages`` — one exchange: the brand, the message, the tier (Standard |
  Maxim), an optional skill and chat, and the panel's context (view, selection,
  mentions: ids only). Metered through ``entitlements.take_exchange`` (house Agent
  credits first, then the plan's credits; BYO keys count but cost nothing); a reply
  that is not a card, or a provider failure, is refunded and answered with an error
  card (``agent_no_answer``).
* ``GET /agent/chats?brand=`` / ``GET|DELETE /agent/chats/{cid}`` — the brand's
  conversations, tenant-scoped.
* ``GET /agent/suggestions?brand=&view=`` — deterministic, free, filtered by plan.
* ``GET /agent/usage`` — the agent meter, the tiers and the skills of the plan.
* ``POST /agent/actions`` — run a card's proposal (remix_static, score_variant, team_intent,
  plan_preview) through the existing route functions: same role, plan, brand and media
  checks, same credits; ``plan_preview`` only describes the governed plan, nothing is
  published from here.
* ``GET /agent/daily?brand=`` (viewer) — the Dashboard's card for today, built on the first
  read from cached data; ``POST /agent/daily {brand, op: refresh|done|undo|dismiss, step?}``
  (editor). The council's note needs ``agent_daily`` (Business and up); the refresh limit
  answers 429 ``agent_daily_limit``.

Operator switch: the service is on while ``agent`` is in ADPILOT_INTELLIGENCE_TOOLS
(the default list has it); removing it answers 404 ``agent_disabled`` everywhere.
Brand ownership goes through ``brand_or_404`` (client-restricted members included).
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from fastapi import Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import entitlements as ent
from ..agent import actions, daily, engine, history, skills
from ..agent.context import Context
from ..intelligence import features
from ._intel_common import brand_or_404, rate_limit
from .deps import current_account_id, new_router, require_active_account, require_role

router = new_router(tags=["agent"])
# the codes these routes answer with (the engine and the meter raise the last three)
ERROR_CODES = ({"code": "agent_disabled"}, {"code": "agent_no_answer"}, {"code": "agent_tier_not_in_plan"},
               {"code": "agent_skill_not_in_plan"}, {"code": "agent_needs_selection"}, {"code": "agent_daily_limit"})
_VIEW = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
_CHAT = history.CHAT_ID


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    brand: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=4000)
    tier: Literal["standard", "maxim"] = "standard"
    skill: Optional[str] = Field(default=None, pattern=r"^[a-z]{2,24}$")
    chat_id: Optional[str] = Field(default=None, pattern=r"^chat[a-f0-9]{24}$")
    context: Context


class ActionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    brand: str = Field(min_length=1, max_length=80)
    action: Literal["remix_static", "score_variant", "team_intent", "plan_preview", "localization_studio"]
    args: dict = Field(default_factory=dict)
    chat_id: Optional[str] = Field(default=None, pattern=r"^chat[a-f0-9]{24}$")


def _bad(status: int, detail: str, code: str) -> HTTPException:
    return HTTPException(status, {"detail": detail, "code": code}, headers={"X-AdPilot-Code": code})


def _on() -> None:
    if not features.tool_on("agent"):
        raise _bad(404, "the Agent is paused on this service", "agent_disabled")


def _chat_or_404(aid: str, cid: str, user: dict) -> dict:
    try:
        chat = history.get(aid, cid)
    except ValueError:
        raise HTTPException(422, "invalid chat id")
    if not chat:
        raise HTTPException(404, "unknown chat")
    brand_or_404(str(chat.get("brand") or ""), aid, user)
    return chat


def _byo(acct: dict) -> bool:
    """True when the plan includes BYO and the account holds a key for a text model;
    those exchanges are counted but not charged."""
    try:
        from .. import accounts
        if not ent.plan(acct.get("plan"))["byo"]:
            return False
        return any(p in ("openai", "google") for p in accounts.env_key_overrides(acct))
    except Exception:
        return False


@router.post("/agent/messages")
def agent_message(body: MessageIn, user=Depends(require_role("editor")), aid=Depends(current_account_id),
                  acct=Depends(require_active_account)):
    _on()
    b = brand_or_404(body.brand, aid, user)
    if body.context.brand != b.slug:
        raise HTTPException(422, "the context names another brand")
    if body.chat_id:
        chat = _chat_or_404(aid, body.chat_id, user)
        if chat.get("brand") != b.slug:
            raise HTTPException(404, "unknown chat")
    rate_limit("agent", aid)
    from ..llm_tasks import account_router

    with account_router(acct) as llm:
        try:
            rep = engine.answer(aid=aid, user=user, brand_obj=b, chat_id=body.chat_id, message=body.message,
                                ctx=body.context, tier=body.tier, skill_id=body.skill, router=llm, byo=_byo(acct))
        except ent.EntitlementError as e:
            raise ent.http_error(e) from None
        except ValueError as e:
            raise HTTPException(422, str(e)[:200]) from None
    out = rep.model_dump(mode="json")
    out["usage"]["agent"] = ent.snapshot(aid)["agent"]
    from ..auth import is_platform_admin

    if not is_platform_admin(user):             # the failure reason names providers and schema paths
        out.pop("diag", None)
    return out


@router.get("/agent/chats")
def agent_chats(brand: str = Query(..., min_length=1, max_length=80), limit: int = Query(50, ge=1, le=200),
                user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _on()
    b = brand_or_404(brand, aid, user)
    return {"chats": history.list_for(aid, b.slug, limit=limit)}


@router.get("/agent/chats/{cid}")
def agent_chat(cid: str, user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _on()
    chat = _chat_or_404(aid, cid, user)
    return {k: v for k, v in chat.items() if k != "accountId"}


@router.delete("/agent/chats/{cid}")
def agent_chat_delete(cid: str, user=Depends(require_role("editor")), aid=Depends(current_account_id)):
    _on()
    _chat_or_404(aid, cid, user)
    return {"ok": history.delete(aid, cid)}


@router.get("/agent/suggestions")
def agent_suggestions(brand: str = Query(..., min_length=1, max_length=80), view: str = Query(..., max_length=40),
                      user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _on()
    if not _VIEW.match(view):
        raise HTTPException(422, "invalid view")
    b = brand_or_404(brand, aid, user)
    allowed = {s.id for s in skills.for_plan(ent.plan_of(aid))}
    return {"brand": b.slug, "view": view,
            "suggestions": [{"skill": sid, "key": key} for sid, key in skills.SUGGESTIONS.get(view, []) if sid in allowed]}


@router.get("/agent/usage")
def agent_usage(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _on()
    plan = ent.plan_of(aid)
    tiers = ["standard"] + (["maxim"] if ent.feature(plan, "agent_maxim") else [])
    return {"plan": plan, "agent": ent.snapshot(aid)["agent"], "tiers": tiers,
            "skills": [s.id for s in skills.for_plan(plan)],
            "exchanges_per_credit": dict(ent.EXCHANGES_PER_CREDIT)}


@router.post("/agent/actions")
def agent_action(body: ActionIn, request: Request, user=Depends(require_role("editor")),
                 aid=Depends(current_account_id)):
    """Run a proposal. Editors only (the underlying route may ask for more); the brand is
    checked here first, then again by the route the action reuses."""
    _on()
    b = brand_or_404(body.brand, aid, user)
    if body.chat_id:
        chat = _chat_or_404(aid, body.chat_id, user)
        if chat.get("brand") != b.slug:
            raise HTTPException(404, "unknown chat")
    try:
        parsed = actions.parse_args(body.action, body.args)
    except ValueError as e:
        raise HTTPException(422, str(e)[:300]) from None
    rate_limit("agent", aid)
    out = actions.run(body.action, parsed, brand=b.slug, user=user, aid=aid, request=request)
    return JSONResponse(out, status_code=202 if out.get("status") == "started" else 200)


class DailyIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    brand: str = Field(min_length=1, max_length=80)
    op: Literal["refresh", "done", "undo", "dismiss"]
    step: Optional[str] = Field(default=None, max_length=40)


@router.get("/agent/daily")
def agent_daily(brand: str = Query(..., min_length=1, max_length=80), user=Depends(require_role("viewer")),
                aid=Depends(current_account_id), acct=Depends(require_active_account)):
    """Today's card for the brand: steps from cached data, and on plans with the daily
    note (Business and up) the council's two sentences, written once a day."""
    _on()
    b = brand_or_404(brand, aid, user)
    plan = ent.plan_of(aid)
    if daily.get(aid, b.slug) is None:
        rate_limit("agent", aid)
    from ..llm_tasks import account_router

    # a read re-reads the free signals; the router is only used when the card is first
    # built or its step set changed and the plan has the note
    with account_router(acct) as llm:
        rec = daily.today(aid, b, plan=plan, router=llm)
    return daily.public(rec, plan)


@router.post("/agent/daily")
def agent_daily_op(body: DailyIn, user=Depends(require_role("editor")), aid=Depends(current_account_id),
                   acct=Depends(require_active_account)):
    _on()
    b = brand_or_404(body.brand, aid, user)
    plan = ent.plan_of(aid)
    if body.op == "refresh":
        rate_limit("agent", aid)
        from ..llm_tasks import account_router

        try:
            with account_router(acct) as llm:
                rec = daily.today(aid, b, plan=plan, router=llm, refresh=True)
        except daily.DailyLimit as e:
            raise HTTPException(429, str(e), headers={"X-AdPilot-Code": daily.LIMIT_CODE}) from None
        return daily.public(rec, plan)
    rec = daily.get(aid, b.slug)
    if rec is None:
        rec = daily.today(aid, b, plan=plan, router=None)
    if body.op == "dismiss":
        rec = daily.dismiss(aid, b.slug)
    else:
        if not body.step:
            raise HTTPException(422, "step is required")
        try:
            rec = daily.mark(aid, b.slug, body.step, body.op == "done")
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
    return daily.public(rec or daily.get(aid, b.slug) or {}, plan)
