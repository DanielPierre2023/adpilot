"""Opt-in Studio tools and governed plans."""

from typing import Literal
from fastapi import Depends, HTTPException, Query, Response
from pydantic import Field
from .. import apikeys, auth, brand_memory, jobs
from ..intelligence import code_map, design, features, references, skills
from ..store import get_store
from . import agency_api as svc, tool_control as ctl
from .deps import (
    new_router,
    current_account_id,
    require_role,
    require_platform_admin,
    require_active_account,
)
from .routes_intel import _brand, _limit
from .routes_api import api_key, _call

def no_store(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = new_router(tags=["workspace"], dependencies=[Depends(no_store)])


def guard(aid, name):
    features.require(aid, name)
    _limit(
        "workspace-" + name,
        aid,
        "ADPILOT_RATE_" + name.upper() + "_PER_MIN",
        {"docs": 12, "design": 20, "skills": 90, "assistant": 40}[name],
    )


@router.get("/intelligence/capabilities")
def capabilities(user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return dict(
        tools=[
            k
            for k in ("docs", "design", "skills", "assistant")
            if features.enabled(aid, k)
        ],
        engineering=auth.is_platform_admin(user) and code_map.authorized(user),
        providers=list(references.SOURCES),
        role=user.get("role"),
        actor=user["id"],
    )


class Search(features.Strict):
    provider: Literal["python", "openai", "google", "playwright", "anthropic"]
    query: str = Field(min_length=2, max_length=150)


@router.post("/docs/search")
def docs(
    req: Search,
    user=Depends(require_role("viewer")),
    aid=Depends(current_account_id),
    active=Depends(require_active_account),
):
    guard(aid, "docs")
    return references.search(req.provider, req.query)


@router.get("/internal/code-map")
def symbols(
    response: Response,
    q: str = Query(min_length=2, max_length=120),
    revision: str | None = Query(None, pattern="^[a-f0-9]{40}$"),
    user=Depends(require_platform_admin),
):
    response.headers["Cache-Control"] = "private, no-store"
    return code_map.lookup(user, q, revision)


DESIGN = "/brands/{slug}/design-tokens"


@router.get(DESIGN)
def tokens(
    slug: str, user=Depends(require_role("viewer")), aid=Depends(current_account_id)
):
    features.require(aid, "design")
    _brand(slug, aid, user)
    return design.active(aid, slug)


@router.post(DESIGN + "/preview")
def sample(
    slug: str,
    req: design.Sample,
    user=Depends(require_role("editor")),
    aid=Depends(current_account_id),
    active=Depends(require_active_account),
):
    guard(aid, "design")
    _brand(slug, aid, user)
    return design.preview(req)


@router.put(DESIGN)
def promote(
    slug: str,
    req: design.Promote,
    user=Depends(require_role("owner")),
    aid=Depends(current_account_id),
    active=Depends(require_active_account),
):
    guard(aid, "design")
    _brand(slug, aid, user)
    return design.promote(aid, slug, user, req)


@router.post(DESIGN + "/restore")
def restore(
    slug: str,
    req: design.Restore,
    user=Depends(require_role("owner")),
    aid=Depends(current_account_id),
    active=Depends(require_active_account),
):
    guard(aid, "design")
    _brand(slug, aid, user)
    return design.promote(aid, slug, user, req)


@router.get("/marketing-skills")
def catalog(
    brand: str, user=Depends(require_role("viewer")), aid=Depends(current_account_id)
):
    features.require(aid, "skills")
    b = _brand(brand, aid, user)
    mem = brand_memory.get(brand, aid)
    return dict(
        skills=skills.catalog(),
        products=skills.products(b, mem),
        markets=mem["markets"],
        locales=[
            x.split("-")[0].lower()
            for x in b.languages or ["en"]
            if x.split("-")[0].lower() in skills.LOCALES
        ],
    )


@router.post("/marketing-skills/{task}/draft")
def draft(
    task: str,
    req: skills.Run,
    user=Depends(require_role("editor")),
    aid=Depends(current_account_id),
    active=Depends(require_active_account),
):
    guard(aid, "skills")
    return skills.run(task, req, _brand(req.brand, aid, user), user, aid)


def read_draft(aid, user, rid):
    features.require(aid, "skills")
    rec = get_store().control_read(aid, rid)
    if not rec or user["id"] not in (rec["author"], rec["reviewer"]):
        raise HTTPException(404, "unknown draft")
    _brand(rec["brand"], aid, user)
    return {"id": rid, **rec}


@router.get("/marketing-skills/drafts/{rid}")
def saved(
    rid: str, user=Depends(require_role("editor")), aid=Depends(current_account_id)
):
    import re

    if not re.fullmatch("draft[a-f0-9]{64}", rid):
        raise HTTPException(404, "unknown draft")
    return read_draft(aid, user, rid)


INTENTS = {
    "find": "list_brands",
    "job": "get_job",
    "creatives": "list_creatives",
    "campaign": "create_campaign_kit",
    "review": "request_approval",
    "publish": "schedule_post",
}


class Step(features.Strict):
    intent: Literal["find", "job", "creatives", "campaign", "review", "publish"]
    arguments: dict = Field(default_factory=dict)
    draft_id: str | None = Field(None, pattern="^draft[a-f0-9]{64}$")


class Plan(features.Strict):
    brand: str = Field(min_length=1, max_length=160)
    request_id: str = Field(pattern="^[a-zA-Z0-9_-]{8,96}$")
    reviewer: str | None = Field(None, min_length=1, max_length=128)
    steps: list[Step] = Field(min_length=1, max_length=3)


def plan(req, p, issue):
    aid = p["account"]
    guard(aid, "assistant")
    svc._active(p)
    svc._brand(p, req.brand)
    result = []
    for i, step in enumerate(req.steps):
        tool = ctl.TOOLS[INTENTS[step.intent]]
        svc.need(p, tool.scope)
        if "brand" in step.arguments or (step.draft_id and step.intent != "publish"):
            raise HTTPException(422, "invalid arguments")
        item = dict(
            tool=tool.name,
            version=tool.version,
            scope=tool.scope,
            cost=tool.cost,
            units=0,
            data_class=tool.classification,
        )
        if tool.scope == "read":
            if step.intent == "job":
                if set(step.arguments) != {"job_id"}:
                    raise HTTPException(422, "job_id required")
                jid = step.arguments["job_id"]
                job = svc.get_job(p, jid)
                payload = (jobs.get(jid, aid) or {}).get("payload") or {}
                if (
                    payload.get("brand") or (payload.get("request") or {}).get("brand")
                ) != req.brand:
                    raise HTTPException(404, "unknown job")
                item["result"] = job
                result.append(item)
                continue
            if step.arguments:
                raise HTTPException(422, "no read parameters allowed")
            if step.intent == "find":
                item["result"] = [
                    b for b in svc.list_brands(p) if b["slug"] == req.brand
                ]
            else:
                item["result"] = svc.list_creatives(p, req.brand, 12)
        else:
            if i != len(req.steps) - 1:
                raise HTTPException(422, "action must be last")
            if not ctl.guarded(aid):
                raise HTTPException(403, "enable governed actions first")
            args = dict(brand=req.brand, **step.arguments)
            if step.draft_id:
                draft = read_draft(aid, p["user"], step.draft_id)
                if (
                    draft["brand"] != req.brand
                    or draft["skill"] != "social-post"
                    or draft["reviewer"] != req.reviewer
                    or "caption" in args
                    or draft["evidence"]["memory_version"]
                    != brand_memory.get(req.brand, aid)["version"]
                ):
                    raise HTTPException(409, "draft or reviewer changed")
                args["caption"] = draft["output"]
            values, units = ctl.validate(
                p, tool, args, get_store().control_read(aid, "policy")
            )
            item.update(arguments=values, units=units, requires_confirmation=True)
            if issue:
                if not req.reviewer:
                    raise HTTPException(422, "reviewer required")
                item["review"] = ctl.preview(
                    p,
                    ctl.Preview(
                        tool=tool.name,
                        version=tool.version,
                        reviewer=req.reviewer,
                        idempotency_key="plan-"
                        + ctl.digest([aid, p["key_id"], req.request_id]),
                        arguments=args,
                    ),
                    workspace={
                        "draft_id": step.draft_id,
                        "plan_digest": ctl.digest(req.model_dump()),
                    },
                )
        result.append(item)
    return dict(
        steps=result,
        request_id=req.request_id,
        units=sum(x["units"] for x in result),
        executed_actions=0,
    )


@router.post("/assistant/preview")
def studio_plan(
    req: Plan, user=Depends(require_role("viewer")), aid=Depends(current_account_id)
):
    scopes = [
        s
        for s, permission in apikeys.SCOPES.items()
        if auth.has_permission(user, permission)
    ]
    return _call(plan, req, dict(account=aid, user=user, scopes=scopes), False)


@router.post("/api/v1/assistant/preview")
def key_plan(req: Plan, p=Depends(api_key)):
    return _call(plan, req, p, True)
