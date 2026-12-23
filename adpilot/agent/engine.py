"""One Agent exchange: meter it, pick the skill, build the cached council prefix and the
bounded dynamic context, ask for cards, validate them, store the turn.

Order (the metering is first so a model that never answers can be refunded exactly):
take_exchange → route the intent on the fast model unless a skill was named →
system = council(skill roles, brand language, skill instruction) + CARD_RULES (stable
per brand and skill, so the provider's prompt cache hits) → user = context + history
window + the message, within the tier's ``dynamic`` cap → ask for ``Answer`` with the
JSON schema → a reply that does not validate, or a provider failure, refunds the
exchange and returns an error card.
"""
from __future__ import annotations

import inspect
import json
import logging
from typing import Any, Optional, Type, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .. import entitlements as ent
from .. import specialists
from ..llm_tasks import DATA_RULE, clean
from . import actions, cards, history, skills, wire
from .cards import Answer, Card, ErrorCard
from .context import Context, build as build_context
from .costs import caps, estimate_tokens

_log = logging.getLogger("adpilot.agent")
T = TypeVar("T", bound=BaseModel)

CARD_RULES = (
    "OUTPUT — reply with JSON only: {\"cards\": [...]} with one to six cards. Card types: "
    "{\"type\":\"text\",\"text\"} for an answer or an explanation (plain sentences, no markdown); "
    "{\"type\":\"list\",\"title\",\"items\":[...]} for angles, findings or steps (at most 12 short items); "
    "{\"type\":\"draft\",\"title\",\"body\",\"copy_key\"} for copy the person can paste into a creative, "
    "copy_key one of headline, primary, cta, script, caption; "
    "Write in the brand's language. Use only the facts in the context; say what is missing "
    "instead of inventing figures. The context's KNOWN line lists what AdPilot already holds "
    "(the site read with its products and prices, the profile, the markets, the radar, the memory): "
    "never ask the person for data that is there, and never ask them to scan or describe a site "
    "that was read; build on it. For a piece the UNKNOWN line names, say in one sentence which "
    "view gathers it, then answer with what is known. Always answer; never reply with an error. "
    "Never name AI vendors or models.")

ROUTING_SYSTEM = (
    "Pick the one skill that best answers the message. Reply with JSON {\"skill\": \"<id>\"} "
    "and nothing else. Skills: {skills}")
MESSAGE_CAP_CHARS = 4000


class IntentPick(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    skill: str = Field(min_length=1, max_length=40)


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card: Card
    cards: list[Card] = Field(min_length=1, max_length=6)
    skill: str
    chat_id: str
    usage: dict
    diag: str = ""          # why an answer failed; the route keeps it for the platform admin only


# the last failure of ask(), for the diagnostic line (one process, one request at a time per call)
_LAST: dict[str, str] = {"reason": ""}


def _fail(reason: str) -> None:
    _LAST["reason"] = clean(reason, 300)


def _kw_for(fn, **kw) -> dict:
    try:
        params = inspect.signature(fn).parameters
        if any(p.kind is p.VAR_KEYWORD for p in params.values()):
            return kw
        return {k: v for k, v in kw.items() if k in params}
    except (TypeError, ValueError):
        return kw


def ask(router, system: str, user: str, model: Type[T], *, max_tokens: int, fast: bool = False,
        schema: Optional[dict] = None) -> Optional[T]:
    """One JSON call validated as ``model`` (None on any failure); ``fast`` picks the
    router's cheap model where it has one. Raises nothing."""
    _LAST["reason"] = ""
    if router is None:
        _fail("no model router: the workspace has no language model key")
        return None
    sys_prompt = system.rstrip() + "\n\n" + DATA_RULE
    try:
        # the providers accept a subset of JSON Schema: send that, validate the original
        kw = _kw_for(router.chat_json, fast=fast, schema=wire.wire_schema(schema) if schema else None)
        data = router.chat_json(sys_prompt, user, max_tokens, **kw)
    except Exception as e:
        _log.info("agent call failed: %s", str(e)[:200])
        _fail(f"model call failed: {type(e).__name__}: {e}")
        return None
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            _fail("the reply was not JSON: " + data[:120])
            return None
    if schema:
        data = wire.unpair(data, schema)
    try:
        return model.model_validate(data)
    except ValidationError as e:
        _log.info("agent reply did not validate: %s", str(e)[:300])
        _fail("the reply did not fit the cards: " + "; ".join(
            f"{'/'.join(str(x) for x in err.get('loc', ()))}: {err.get('msg')}" for err in e.errors()[:3]))
        return None


def system_prompt(skill: skills.Skill, language: str) -> str:
    """The cacheable prefix: stable for one brand language and skill."""
    extra = actions.rules(skill)
    return (specialists.council(*skill.roles, language=language or None, task=skill.instruction) + "\n\n" + CARD_RULES
            + ("\n\n" + extra if extra else ""))


def _allowed(plan: str) -> list[skills.Skill]:
    try:
        return skills.for_plan(plan)
    except ValueError:
        return skills.for_plan("free")


def _fallback_skill(view: str, allowed: list[skills.Skill]) -> skills.Skill:
    ids = {s.id for s in allowed}
    for sid, _ in skills.SUGGESTIONS.get(view, []):
        if sid in ids:
            return skills.SKILLS[sid]
    return allowed[0] if allowed else skills.SKILLS["copy"]


def route(router, message: str, ctx: Context, allowed: list[skills.Skill]) -> skills.Skill:
    """The intent-routing call on the fast model; the view's first suggestion when the
    pick is unknown or the call fails."""
    listing = "; ".join(f"{s.id}: {s.instruction.split('.')[0]}" for s in allowed)
    user = f"view: {ctx.view}\nselection: {ctx.selection_kind or 'none'}\nMESSAGE: " + clean(message, 1500)
    got = ask(router, ROUTING_SYSTEM.replace("{skills}", listing), user, IntentPick, max_tokens=40, fast=True)
    ids = {s.id: s for s in allowed}
    if got and got.skill in ids:
        return ids[got.skill]
    return _fallback_skill(ctx.view, allowed)


def _error(code: str, chat_id: str, usage: dict, skill: str = "", fix_view: Optional[str] = None) -> Reply:
    card = ErrorCard(code=code, fix_view=fix_view)
    return Reply(card=card, cards=[card], skill=skill, chat_id=chat_id, usage={**usage, "charged": False})


def _public_usage(taken: dict, tier: str) -> dict:
    return {k: taken.get(k) for k in ("charged", "source", "in_block", "block_size", "house_remaining", "counted")} | {"tier": tier}


def answer(*, aid: str, user: dict, brand_obj, chat_id: Optional[str], message: str, ctx: Context,
           tier: str, skill_id: Optional[str], router=None, byo: bool = False) -> Reply:
    """One exchange. Raises ``entitlements.EntitlementError`` (NotEntitled, QuotaExceeded,
    StoreUnavailable) before any model call; every other failure is an error card."""
    if tier not in ent.AGENT_TIERS:
        raise ValueError(f"unknown agent tier {tier!r}")
    plan = ent.plan_of(aid)
    allowed = _allowed(plan)
    skill: Optional[skills.Skill] = None
    if skill_id is not None:
        skill = skills.SKILLS.get(skill_id)
        if skill is None:
            raise ValueError(f"unknown skill {skill_id!r}")
        if skill.id not in {s.id for s in allowed}:
            raise ent.NotEntitled(f"the skill {skill.id} is not in the {plan} plan", code="agent_skill_not_in_plan")
    if tier == "maxim" and not ent.feature(plan, "agent_maxim"):
        raise ent.NotEntitled("the Maxim tier is not in this plan", code="agent_tier_not_in_plan")
    message = clean(message, MESSAGE_CAP_CHARS).strip()
    chat = history.get(aid, chat_id) if chat_id else None
    if chat is None:
        chat = history.start(aid, ctx.brand, message)
    cid = chat["id"]
    if router is None:
        history.append(aid, cid, message, None)
        return _error("agent_no_answer", cid, {"tier": tier}, skill.id if skill else "", fix_view="settings")

    taken = ent.take_exchange(aid, tier, byo=byo)
    usage = _public_usage(taken, tier)
    try:
        if skill is None:
            skill = route(router, message, ctx, allowed)
        c = caps(tier)
        language = str((getattr(brand_obj, "languages", None) or ["en"])[0] or "en")
        system = system_prompt(skill, language)
        msg_line = "USER: " + message
        budget = c["dynamic"] - estimate_tokens(msg_line) - 8
        context = build_context(ctx, aid, brand_obj, cap_tokens=max(200, min(1200, budget // 2)))
        hist = history.window(chat, cap_tokens=max(0, budget - estimate_tokens(context) - 4))
        user_text = "\n\n".join(p for p in (context, hist, msg_line) if p)
        got = ask(router, system, user_text, Answer, max_tokens=c["out"], schema=cards.CARDS_SCHEMA)
    except Exception as e:                       # never leaves an exchange charged without an answer
        _log.warning("agent exchange failed: %s", type(e).__name__)
        _fail(f"exchange failed before the model answered: {type(e).__name__}: {e}")
        got = None
    kept: list = []
    if got is not None:
        try:
            kept = actions.prepare(list(got.cards), skill, ctx, aid)   # phase-3 proposals: allowed, sourced, estimated
        except Exception as e:
            _log.warning("agent action cards dropped: %s", type(e).__name__)
            kept = [c for c in got.cards if not isinstance(c, cards.ActionCard)]
    if not kept:
        ent.refund_exchange(aid, taken)
        history.append(aid, cid, message, None)
        rep = _error("agent_no_answer", cid, usage, skill.id if skill else "")
        dropped = [str(getattr(c, "type", "?")) for c in (got.cards if got is not None else [])]
        rep.diag = _LAST["reason"] or ("the model answered with nothing usable"
                                       + (f" (cards dropped: {', '.join(dropped)})" if dropped else ""))
        return rep
    first = kept[0]
    chat = history.append(aid, cid, message, first.model_dump(mode="json") if len(kept) == 1 else
                          {"type": "list", "title": _title(kept), "items": [_short(cd) for cd in kept][:12]})
    if history.needs_summary(chat):
        summary = history.summarise(router, chat)
        if summary:
            history.set_summary(aid, cid, summary)
    return Reply(card=first, cards=kept, skill=skill.id, chat_id=cid, usage=usage)


def _short(card: Any) -> str:
    return clean(history.card_text(card.model_dump(mode="json")), 600)


def _title(cs: list) -> str:
    for c in cs:
        t = getattr(c, "title", None)
        if t:
            return clean(t, 200)
    return "Answer"
