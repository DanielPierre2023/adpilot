"""Versioned contracts and tenant-scoped governance for agency API/MCP calls.

The budget is an additional throughput ceiling, never a substitute for provider
billing, credits, ad spend caps or downstream client approval.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .. import accounts, apikeys, clients, users
from ..config import load_brands
from ..store import get_store
from . import agency_api as svc

log = logging.getLogger("adpilot.control")


def enabled(flag, aid):
    targets = {
        v.strip() for v in os.getenv("ADPILOT_" + flag, "").split(",") if v.strip()
    }
    return "*" in targets or (aid or "default") in targets


def guarded(aid):
    return enabled("TOOL_CONTROL", aid) or enabled("TOOL_FREEZE", aid)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Job(Strict):
    job_id: str = Field(pattern=r"^j[a-f0-9]{24,31}$")


class Creatives(Strict):
    brand: str | None = Field(None, max_length=200)
    limit: int = Field(12, ge=1, le=50)


class Branded(Strict):
    brand: str = Field(min_length=1, max_length=200)


class Kit(Branded):
    objective: str = Field("traffic", max_length=48)
    n_variants: int = Field(2, ge=1, le=6)
    platforms: list[str] = Field(
        default_factory=lambda: ["meta"], min_length=1, max_length=8
    )
    language: str | None = Field(None, max_length=20)
    focus: str | None = Field(None, max_length=300)
    landing_url: str | None = Field(None, max_length=2048)


class Review(Branded):
    items: list[dict] = Field(min_length=1, max_length=50)
    title: str = Field("", max_length=200)
    note: str = Field("", max_length=2000)
    review_link: bool = True
    ttl_hours: int = Field(168, ge=1, le=720)


class Post(Branded):
    caption: str = Field(min_length=1, max_length=5000)
    platform: str = Field("meta", max_length=48)
    link: str | None = Field(None, max_length=2048)
    image: str | None = Field(None, max_length=2048)
    scheduled_for: str | None = Field(None, max_length=64)


@dataclass(frozen=True)
class Tool:
    name: str
    scope: str
    cost: str
    classification: str
    model: type[Strict]
    version: int = 1


def registry(specs):
    out = {}
    for spec in specs:
        if spec.name in out or spec.version != 1:
            raise ValueError("duplicate or unsupported tool contract")
        out[spec.name] = spec
    return out


TOOLS = registry(
    [
        Tool("list_brands", "read", "free", "brand", Strict),
        Tool("get_job", "read", "free", "job", Job),
        Tool("list_localizations", "read", "free", "creative", Branded),
        Tool("list_creatives", "read", "free", "creative", Creatives),
        Tool("create_campaign_kit", "generate", "metered", "brand", Kit),
        Tool("request_approval", "approvals", "workflow", "creative", Review),
        Tool("schedule_post", "publish", "publication", "public", Post),
    ]
)
Write = Literal["create_campaign_kit", "request_approval", "schedule_post"]


class Policy(Strict):
    roles: list[Literal["owner", "editor", "member"]] = Field(max_length=3)
    brands: list[str] = Field(max_length=250)
    tools: list[Write] = Field(max_length=3)
    data_classes: list[Literal["brand", "creative", "public"]] = Field(max_length=3)
    max_units: int = Field(ge=0, le=10000)
    daily_units: int = Field(ge=0, le=1000000)
    separate_reviewer: bool = True
    ttl_seconds: int = Field(300, ge=30, le=900)


class Update(Strict):
    expected_version: int = Field(ge=0)
    policy: Policy


class Restore(Strict):
    expected_version: int = Field(ge=1)
    from_version: int = Field(ge=1)


class Preview(Strict):
    tool: Write
    version: Literal[1]
    reviewer: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(pattern=r"^[a-zA-Z0-9_.:-]{8,100}$")
    arguments: dict


class Confirm(Strict):
    action_id: str = Field(pattern=r"^a[0-9a-f]{64}$")
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    arguments: dict


class Resolve(Strict):
    outcome: Literal["executed", "not_executed"]
    evidence_ref: str = Field(pattern=r"^[A-Za-z0-9._:-]{3,100}$")


def digest(value):
    try:
        raw = json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "invalid action JSON") from None
    if len(raw) > 64000:
        raise HTTPException(413, "action too large")
    return hashlib.sha256(raw).hexdigest()


def row(key, prior, data=None):
    item = {"rid": key, "expected": prior.get("seq", 0)}
    if data is not None:
        item["value"] = data
    return item


def daily():
    return "day" + str(int(time.time() // 86400))


def change_policy(aid, user, expected, policy, source=None):
    store = get_store()
    old = store.control_read(aid, "policy")
    if old.get("seq", 0) != expected:
        raise HTTPException(409, "policy changed")
    brands = load_brands(account_id=aid)
    for brand in policy.brands:
        if brand not in brands or not clients.brand_allowed(user, brand):
            raise HTTPException(404, "unknown brand")
    value = {
        "policy": policy.model_dump(),
        "actor": user["id"],
        "restored_from": source,
    }
    if not store.control_commit(
        aid, [row("policy", old, value), row(f"version{expected + 1}", {}, value)]
    ):
        raise HTTPException(409, "policy changed")
    return {"version": expected + 1, **value}


def allowed(p, policy, tool, brand, units):
    if enabled("TOOL_FREEZE", p["account"]):
        return "writes frozen"
    if not policy:
        return "missing policy"
    for ok, reason in (
        (p["user"].get("role") in policy["roles"], "role denied"),
        (brand in policy["brands"], "brand denied"),
        (tool.name in policy["tools"], "tool denied"),
        (tool.classification in policy["data_classes"], "data class denied"),
        (units <= policy["max_units"], "amount denied"),
    ):
        if not ok:
            return reason
    return None


def catalog(p):
    aid = p["account"]
    if not enabled("TOOL_CATALOG", aid):
        raise HTTPException(404, "catalog disabled")
    svc._active(p)
    brands = sorted(
        b for b in load_brands(account_id=aid) if clients.brand_allowed(p["user"], b)
    )
    current = get_store().control_read(aid, "policy") if guarded(aid) else {}
    entries = []
    for tool in TOOLS.values():
        if tool.scope not in p["scopes"]:
            continue
        control = tool.scope != "read" and guarded(aid)
        visible = [
            b
            for b in brands
            if not control or not allowed(p, current.get("policy"), tool, b, 1)
        ]
        if control and not visible:
            continue
        entries.append(
            dict(
                id=tool.name,
                version=tool.version,
                scope=tool.scope,
                cost_class=tool.cost,
                data_class=tool.classification,
                brands=visible,
                requires_preview=control,
                input_schema=tool.model.model_json_schema(),
            )
        )
    return dict(tools=entries, version=1, policy_version=current.get("seq", 0))


def validate(p, tool, args, head):
    from .schemas import GenerateRequest
    from .routes_publish import PublishIn

    svc.need(p, tool.scope)
    svc._active(p)
    digest(args)
    try:
        obj = tool.model.model_validate(args)
        values = obj.model_dump()
        if isinstance(obj, Kit):
            GenerateRequest.model_validate(obj.model_dump(exclude_none=True))
        if isinstance(obj, Post):
            PublishIn(**values, sync=False)
            if not obj.caption.strip():
                raise ValueError()
    except (ValidationError, ValueError, TypeError):
        raise HTTPException(422, "invalid tool arguments") from None
    svc._brand(p, obj.brand)
    units = (
        obj.n_variants * len(obj.platforms)
        if isinstance(obj, Kit)
        else len(obj.items)
        if isinstance(obj, Review)
        else 1
    )
    reason = allowed(p, head.get("policy"), tool, obj.brand, units)
    if reason:
        log.info(
            "tool denied tenant=%s tool=%s revision=%s reason=%s",
            p["account"],
            tool.name,
            head.get("seq", 0),
            reason,
        )
        raise HTTPException(403, reason)
    return values, units


def _approval_number(value):
    """Convex JSON may return integral metadata as floats. Never coerce arguments."""
    if type(value) is int or (type(value) is float and value.is_integer()):
        if 1 <= value <= 2**53 - 1:
            return int(value)
    raise HTTPException(409, "invalid approval metadata")


def preview(p, req, *, workspace=None):
    aid = p["account"]
    store = get_store()
    head = store.control_read(aid, "policy")
    tool = TOOLS[req.tool]
    args, units = validate(p, tool, req.arguments, head)
    reviewer = users.get_user_by_id(req.reviewer)
    if (
        not reviewer
        or accounts.current_account_id(reviewer) != aid
        or reviewer.get("role") != "owner"
        or not clients.brand_allowed(reviewer, args["brand"])
    ):
        raise HTTPException(403, "ineligible reviewer")
    if head["policy"]["separate_reviewer"] and reviewer["id"] == p["user"]["id"]:
        raise HTTPException(403, "independent reviewer required")
    rid = "a" + digest([aid, req.idempotency_key])
    binding = dict(
        tool=req.tool,
        version=req.version,
        reviewer=req.reviewer,
        actor=p["user"]["id"],
        key=p["key_id"],
        policy_version=_approval_number(head["seq"]),
        units=units,
        brand=args["brand"],
    )
    if workspace is not None:
        binding["workspace"] = workspace
    fingerprint = digest([aid, rid, binding, args])
    existing = store.control_read(aid, rid)
    now = time.time()
    if existing:
        if (
            existing["digest"] != fingerprint
            or existing["status"] != "pending"
            or existing["expires"] <= now
        ):
            raise HTTPException(409, "idempotency key already used")
        entry = existing
    else:
        entry = {
            **binding,
            "digest": fingerprint,
            "status": "pending",
            "reason": "policy allowed",
            "expires": now + head["policy"]["ttl_seconds"],
        }
        if not store.control_commit(aid, [row("policy", head), row(rid, {}, entry)]):
            raise HTTPException(409, "state changed, recheck preview")
    return {
        **binding,
        "expires": entry["expires"],
        "confirmation": {"action_id": rid, "digest": fingerprint, "arguments": args},
    }


def principal(aid, entry):
    user = users.get_user_by_id(entry["actor"])
    scope = TOOLS[entry["tool"]].scope
    if (
        not user
        or accounts.current_account_id(user) != aid
        or apikeys.inactive_reason(aid, entry["key"], user, scope)
    ):
        raise HTTPException(403, "requester access changed")
    return dict(
        account=aid,
        user={k: v for k, v in user.items() if k != "password"},
        scopes=[scope],
        key_id=entry["key"],
    )


def confirm(aid, user, req, *, inspect_only=False):
    store = get_store()
    rid = req.action_id
    entry = store.control_read(aid, rid)
    if (
        not entry
        or entry["reviewer"] != user.get("id")
        or not clients.brand_allowed(user, entry["brand"])
    ):
        raise HTTPException(404, "unknown action")
    if entry["status"] != "pending" or entry["expires"] <= time.time():
        raise HTTPException(409, "action expired or consumed")
    head = store.control_read(aid, "policy")
    if head.get("seq") != entry["policy_version"]:
        raise HTTPException(409, "stale policy")
    tool = TOOLS[entry["tool"]]
    binding = {
        k: entry[k]
        for k in (
            "tool",
            "version",
            "reviewer",
            "actor",
            "key",
            "policy_version",
            "units",
            "brand",
        )
    }
    for field in ("version", "units", "policy_version"):
        binding[field] = _approval_number(binding[field])
    if "workspace" in entry:
        from .. import brand_memory
        from ..intelligence import features

        context = binding["workspace"] = entry["workspace"]
        features.require(aid, "assistant")
        if not guarded(aid):
            raise HTTPException(403, "governed actions disabled")
        if context.get("draft_id"):
            features.require(aid, "skills")
            draft = store.control_read(aid, context["draft_id"])
            if (
                not draft
                or draft["reviewer"] != entry["reviewer"]
                or draft["brand"] != entry["brand"]
                or draft["output"] != req.arguments.get("caption")
                or draft["evidence"]["memory_version"]
                != brand_memory.get(entry["brand"], aid)["version"]
            ):
                raise HTTPException(409, "draft or brand rules changed")
    if (
        entry["version"] != tool.version
        or req.digest != entry["digest"]
        or digest([aid, rid, binding, req.arguments]) != req.digest
    ):
        raise HTTPException(409, "preview mismatch")
    p = principal(aid, entry)
    args, units = validate(p, tool, req.arguments, head)
    if units != entry["units"]:
        raise HTTPException(409, "cost changed")
    day = daily()
    budget = store.control_read(aid, day)
    total = budget.get("units", 0) + units
    if total > head["policy"]["daily_units"]:
        raise HTTPException(403, "daily budget exceeded")
    # A caller cannot turn a timed-out dispatch into a fresh attempt merely
    # by picking another idempotency key.
    slot_id = "intent" + digest([tool.name, tool.version, args])
    slot = store.control_read(aid, slot_id)
    if slot.get("in_flight"):
        raise HTTPException(409, "reconcile the existing action first")
    if inspect_only:
        return {
            **binding,
            "arguments": args,
            "expires": entry["expires"],
            "total_units_after": total,
        }
    reserved = {
        **entry,
        "slot": slot_id,
        "status": "reserved",
        "day": day,
        "reserved_at": time.time(),
        "reason": "reviewer confirmed",
    }
    if not store.control_commit(
        aid,
        [
            row("policy", head),
            row(day, budget, {"units": total}),
            row(rid, entry, reserved),
            row(slot_id, slot, {"in_flight": rid}),
        ],
        min(entry["expires"], (int(day[3:]) + 1) * 86400),
    ):
        raise HTTPException(409, "concurrent change or expired action")
    # No automatic retry past this point, even when dispatch or finalization times out.
    p["_approved_tool"] = tool.name
    p["_revision"] = head["seq"]
    try:
        result = getattr(svc, tool.name)(p, **args)
    except Exception:
        finish(store, aid, rid, reserved, "uncertain", "dispatch outcome unknown")
        raise HTTPException(502, "outcome unknown, reconcile before retry") from None
    finish(store, aid, rid, reserved, "submitted", "service accepted")
    return {"action_id": rid, "status": "submitted", "result": result}


def release_slot(store, aid, rid, entry):
    key = entry["slot"]
    slot = store.control_read(aid, key)
    if slot.get("in_flight") != rid:
        raise HTTPException(409, "check action reservation")
    return row(key, slot, {"in_flight": None})


def finish(store, aid, rid, reserved, status, reason):
    previous = {"seq": reserved["seq"] + 1}
    changes = [row(rid, previous, {**reserved, "status": status, "reason": reason})]
    if status == "submitted":
        changes.append(release_slot(store, aid, rid, reserved))
    if not store.control_commit(aid, changes):
        raise HTTPException(409, "verify the ledger before taking further action")


def reconcile(aid, user, rid, req):
    store = get_store()
    entry = store.control_read(aid, rid)
    if not entry or not clients.brand_allowed(user, entry["brand"]):
        raise HTTPException(404, "unknown action")
    if entry["status"] != "uncertain" and not (
        entry["status"] == "reserved" and time.time() - entry["reserved_at"] >= 3600
    ):
        raise HTTPException(409, "action is not awaiting reconciliation")
    rows = [
        row(
            rid,
            entry,
            {
                **entry,
                "status": req.outcome,
                "evidence": req.evidence_ref,
                "resolved_by": user["id"],
                "reason": "operator reconciliation",
            },
        )
    ]
    rows.append(release_slot(store, aid, rid, entry))
    if req.outcome == "not_executed":
        budget = store.control_read(aid, entry["day"])
        if budget["units"] < entry["units"]:
            raise HTTPException(409, "ledger inconsistent")
        rows.append(
            row(entry["day"], budget, {"units": budget["units"] - entry["units"]})
        )
    if not store.control_commit(aid, rows):
        raise HTTPException(409, "concurrent reconciliation")
    return {"status": req.outcome}


def require_approval(p, name):
    if guarded(p["account"]) and (
        p.get("_approved_tool") != name or enabled("TOOL_FREEZE", p["account"])
    ):
        raise svc.ApiError("use /actions/preview and owner confirmation", 403)
