"""Phase 3 of the Agent: the actions a card may propose and how they run.

A phase-3 skill (variator, recreate, brief) may answer with ``ActionCard``s. Before one
reaches the screen ``prepare`` (a) drops actions the skill may not propose, (b) fills the
source picture from the selected creative when the model left it out, (c) recomputes the
credit estimate from ``entitlements.credits_for`` (the model's figure is never trusted)
and (d) turns a proposal whose source cannot be found into an error card.

``run`` executes a proposal by calling the existing route functions with the same
dependencies the studio views use, so the plan feature, the brand ownership, the media
ownership, the Compliance shield and the credit reservation are exactly the ones a person
gets from the view. Publishing never runs here: ``plan_preview`` only describes the plan
through the governed planner (``issue=False``); the Calendar and the reviewer execute.
"""
from __future__ import annotations

import json
import secrets
from typing import Any, Literal, Optional

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .. import entitlements as ent
from ..models import MAX_PLATFORMS, Objective, Platform
from . import cards, skills
from .context import Context

ACTIONS = ("remix_static", "score_variant", "team_intent", "plan_preview", "localization_studio")
# which skill may propose which action (phase-2 skills: none)
FOR_SKILL = {"localize": ("localization_studio",), "variator": ("remix_static", "score_variant"), "recreate": ("remix_static", "score_variant"),
             "brief": ("team_intent", "plan_preview")}
# the view that shows the result
OPEN_VIEW = {"localization_studio": "localization", "remix_static": "remix", "score_variant": "studio", "team_intent": "team", "plan_preview": "workspace"}
NEEDS_SELECTION_CODE = "agent_needs_selection"

_RULES = {
    "localization_studio": "localization_studio {} — open subtitle and voice review without generating media",
    "remix_static": "remix_static {\"prompt\": <what changes, 3-400 chars>, \"aspect\": <\"\"|\"1:1\"|\"4:5\"|\"9:16\"|\"16:9\">} "
                    "— a new still from the selected creative's picture, logo and kit kept (the picture id is "
                    "filled in by the studio)",
    "score_variant": "score_variant {\"headline\", \"primary_text\", \"description\", \"cta\"} — score copy against "
                     "the brand memory before it is made",
    "team_intent": "team_intent {\"objective\": <awareness|traffic|leads|sales|app_installs|engagement|subscriptions>, "
                   "\"platforms\": [<meta|google|tiktok|linkedin|x|reddit|amazon>...], \"language\": <code>} — ask "
                   "the planning team for a 30-day plan",
    "plan_preview": "plan_preview {\"steps\": [{\"intent\": <find|creatives|campaign|review|publish>, \"arguments\": {}}]} "
                    "— preview up to three governed steps; nothing is executed, the reviewer runs it",
}


def rules(skill: skills.Skill) -> str:
    """The extra prompt lines for a phase-3 skill (none for phase 2, so those prefixes stay cacheable)."""
    allowed = FOR_SKILL.get(skill.id) or ()
    if not allowed:
        return ""
    return ("ACTIONS — you may add {\"type\":\"action\",\"title\",\"action\",\"args\"} cards the person can run "
            "(at most three, each after the text that explains it; never the only card). Actions: "
            + "; ".join(_RULES[a] for a in allowed) + ". Do not invent ids or credit figures.")


# --------------------------------------------------------------------------- arguments
class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RemixStaticArgs(_Strict):
    image_id: str = Field(min_length=8, max_length=128)
    prompt: str = Field(min_length=3, max_length=400)
    aspect: Literal["", "1:1", "4:5", "9:16", "16:9", "3:4", "4:3"] = ""
    language: str = Field("en", pattern=r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")


class ScoreVariantArgs(_Strict):
    headline: str = Field("", max_length=3000)
    primary_text: str = Field("", max_length=3000)
    description: str = Field("", max_length=3000)
    cta: str = Field("", max_length=3000)
    creative_doc_id: str = Field("", max_length=64, pattern=r"^[A-Za-z0-9_.:-]{0,64}$")
    image_id: str = Field("", max_length=128)
    language: str = Field("", max_length=8)
    market: str = Field("", max_length=8, pattern=r"^[A-Za-z-]{0,8}$")


class TeamIntentArgs(_Strict):
    objective: Objective = Objective.awareness
    platforms: list[Platform] = Field(default_factory=list, max_length=MAX_PLATFORMS)
    language: Optional[str] = Field(None, max_length=20, pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z]{2,4})?$")


class PlanStep(_Strict):
    intent: Literal["find", "job", "creatives", "campaign", "review", "publish"]
    arguments: dict = Field(default_factory=dict)


class PlanPreviewArgs(_Strict):
    steps: list[PlanStep] = Field(min_length=1, max_length=3)
    reviewer: Optional[str] = Field(None, min_length=1, max_length=128)
    request_id: Optional[str] = Field(None, pattern=r"^[a-zA-Z0-9_-]{8,96}$")


ARGS = {"localization_studio": _Strict, "remix_static": RemixStaticArgs, "score_variant": ScoreVariantArgs, "team_intent": TeamIntentArgs,
        "plan_preview": PlanPreviewArgs}


def parse_args(action: str, args: dict) -> BaseModel:
    """The validated arguments of ``action``; ValueError when they do not fit."""
    model = ARGS.get(action)
    if model is None:
        raise ValueError("unknown action")
    try:
        return model.model_validate(args or {})
    except ValidationError as e:
        raise ValueError("invalid arguments: " + "; ".join(str(x.get("msg")) for x in e.errors()[:3])) from None


# --------------------------------------------------------------------------- estimates
def estimate(action: str, args: Optional[dict] = None) -> int:
    """Credits the action will take, from the same weights the views use."""
    if action == "remix_static":
        return ent.credits_for("image", 1, quality="remix")
    if action in ("score_variant", "team_intent"):
        return ent.credits_for("copy", 1)              # metered LLM work: 0 credits on every plan
    if action in ("plan_preview", "localization_studio"):
        return 0
    raise ValueError("unknown action")


def _selected_picture(ctx: Context, aid: str) -> Optional[str]:
    """The first picture of the selected creative, when it belongs to the account."""
    if ctx.selection_kind != "creative" or not ctx.selection_id:
        return None
    from .. import creative_doc

    try:
        doc = creative_doc.get_doc(ctx.selection_id, aid)
    except Exception:
        return None
    doc = doc if isinstance(doc, dict) else (doc.model_dump(mode="json") if doc is not None else None)
    for layer in (doc or {}).get("layers") or []:
        if isinstance(layer, dict) and layer.get("type") == "image" and layer.get("asset_id"):
            return str(layer["asset_id"])
    return None


def prepare(found: list, skill: skills.Skill, ctx: Context, aid: str) -> list:
    """The cards to keep: actions the skill may not propose are dropped, the source
    picture and the estimate are filled in, an unusable proposal becomes an error card."""
    allowed = set(FOR_SKILL.get(skill.id) or ())
    out: list = []
    for c in found:
        if isinstance(c, cards.ErrorCard):      # the engine's own; a model-written one says nothing usable
            continue
        if not isinstance(c, cards.ActionCard):
            out.append(c)
            continue
        if c.action not in allowed:
            continue
        args = {k: v for k, v in (c.args or {}).items() if isinstance(k, str)}
        if c.action == "remix_static" and not args.get("image_id"):
            pic = _selected_picture(ctx, aid)
            if not pic:
                out.append(cards.ErrorCard(code=NEEDS_SELECTION_CODE, fix_view="studio"))
                continue
            args["image_id"] = pic
        try:
            parsed = parse_args(c.action, args)
        except ValueError:
            continue
        out.append(cards.ActionCard(title=c.title, action=c.action, args=parsed.model_dump(mode="json"),
                                    estimate_credits=estimate(c.action, args)))
    return out


# --------------------------------------------------------------------------- running
def _json(resp) -> dict:
    body = getattr(resp, "body", None)
    if body is None:
        return resp if isinstance(resp, dict) else {}
    return json.loads(bytes(body).decode() or "{}")


def run(action: str, parsed: BaseModel, *, brand: str, user: dict, aid: str, request) -> dict:
    """Execute through the existing route functions. Returns {action, status, open_view,
    estimate_credits, result}; HTTPExceptions of the underlying route pass through."""
    from ..api import deps
    from ..api.deps import require_active_account, require_perm

    out = {"action": action, "open_view": OPEN_VIEW[action], "estimate_credits": estimate(action)}
    if action == "localization_studio":
        require_perm("campaigns.manage")(user)
        require_active_account(user)
        return {**out, "status": "done", "result": {"brand": brand}}
    if action == "remix_static":
        from ..api import routes_remix as rr

        perm_user = require_perm("campaigns.manage")(user)
        acct = require_active_account(user)
        req = rr.StaticRemix(brand=brand, image_id=parsed.image_id, prompt=parsed.prompt, aspect=parsed.aspect,
                             language=parsed.language)
        started = _json(rr.remix_static(req, request, perm_user, acct))
        return {**out, "status": "started", "result": {k: started.get(k) for k in ("id", "job_id", "status", "status_url")}}
    if action == "score_variant":
        from ..api import routes_score as rs

        editor = deps.require_role("editor")(user)
        variant = {"headline": parsed.headline, "primary_text": parsed.primary_text, "description": parsed.description,
                   "cta": parsed.cta, "language": parsed.language or None,
                   "extra": {k: v for k, v in (("creative_doc_id", parsed.creative_doc_id), ("image_id", parsed.image_id)) if v}}
        body = rs.VariantIn(brand=brand, variant=variant, market=parsed.market, language=parsed.language)
        res = rs.score_variant(body, editor, aid)
        return {**out, "status": "done", "result": res}
    if action == "team_intent":
        from ..api import routes_team as rt

        perm_user = require_perm("campaigns.manage")(user)
        body = rt.RunIn(brand=brand, objective=parsed.objective, platforms=parsed.platforms, language=parsed.language)
        rec = rt.run_start(body, perm_user, user, aid)
        return {**out, "status": "started", "result": {k: rec.get(k) for k in ("id", "brand", "status", "objective")}}
    if action == "plan_preview":
        from .. import apikeys, auth
        from ..api import routes_api, routes_workspace as rw

        scopes = [s for s, permission in apikeys.SCOPES.items() if auth.has_permission(user, permission)]
        req = rw.Plan(brand=brand, request_id=parsed.request_id or ("agent-" + secrets.token_hex(12)),
                      reviewer=parsed.reviewer, steps=[rw.Step(intent=s.intent, arguments=dict(s.arguments))
                                                       for s in parsed.steps])
        res = routes_api._call(rw.plan, req, dict(account=aid, user=user, scopes=scopes), False)
        res = dict(res or {})
        res["executed_actions"] = 0
        return {**out, "status": "preview", "result": res}
    raise HTTPException(422, "unknown action")
