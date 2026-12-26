"""The operations behind the public REST API (``/api/v1``) and the MCP server (``/mcp``).

Every function takes the API-key principal from ``apikeys.verify`` and runs as the
key's creator inside the key's account: the same brand access (agency client
restrictions), plan entitlements, account status checks, approval holds and publish
quotas as the studio. Nothing here trusts an account id from the caller.
"""
from __future__ import annotations

import re
from typing import Optional

from fastapi import HTTPException
from starlette.requests import Request

JOB_KIT = "api.campaign_kit"


class ApiError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def need(p: dict, scope: str) -> None:
    if scope not in (p or {}).get("scopes", []):
        raise ApiError(f"this API key lacks the '{scope}' scope", 403)


def _request(p: dict, path: str) -> Request:
    """A request carrying the key's user and tenant, for reusing the studio's routes."""
    from .. import request_ctx

    request_ctx.set_account(p["account"])
    req = Request({"type": "http", "method": "POST", "path": path, "headers": [], "query_string": b"",
                   "client": ("api-key", 0)})
    req.state.user = p["user"]
    return req


def _active(p: dict) -> None:
    from .. import accounts

    try:
        accounts.assert_active(accounts.get_or_create(p["account"]))
    except accounts.AccountInactive as e:
        raise ApiError(e.detail, e.status_code) from None


def _brand(p: dict, slug: str) -> None:
    from .. import clients
    from ..config import load_brands

    if not isinstance(slug, str) or slug not in load_brands(account_id=p["account"]) \
            or not clients.brand_allowed(p["user"], slug):
        raise ApiError("unknown brand", 404)


def _studio():
    """The studio's route module (``adpilot.api`` re-exports the FastAPI app as ``app``)."""
    import importlib

    return importlib.import_module("adpilot.api.app")


def _origin(aid: str) -> str:
    """Where a client opens a review link: the agency's active custom domain, else
    ADPILOT_PUBLIC_ORIGIN (empty -> a path relative to this API's host)."""
    import os

    from .. import whitelabel as wl

    for h in wl.list_hosts(aid):
        if h.get("status") == "active" and h.get("hostname"):
            return f"https://{h['hostname']}"
    return os.environ.get("ADPILOT_PUBLIC_ORIGIN", "").strip().rstrip("/")


def _wrap(fn, *a, **kw):
    """Call a studio route function, turning its HTTPException into ApiError."""
    from .. import entitlements as ent

    try:
        return fn(*a, **kw)
    except HTTPException as e:
        d = e.detail.get("detail") if isinstance(e.detail, dict) else e.detail
        raise ApiError(str(d), e.status_code) from None
    except ent.EntitlementError as e:
        raise ApiError(str(e.detail), e.status_code) from None


# --------------------------------------------------------------------------- #
# Operations
# --------------------------------------------------------------------------- #
def list_brands(p: dict) -> list:
    from .. import clients
    from ..config import load_brands

    need(p, "read")
    allowed = clients.allowed_brands(p["user"])
    out = []
    for slug, b in load_brands(account_id=p["account"]).items():
        if allowed is not None and slug not in allowed:
            continue
        c = clients.client_for_brand(p["account"], slug) or {}
        out.append({"slug": slug, "name": b.name, "url": b.url, "languages": list(b.languages or []),
                    "client": c.get("name") or None})
    return out


def create_campaign_kit(p: dict, brand: str, objective: str = "traffic", n_variants: int = 2,
                        platforms: Optional[list] = None, language: Optional[str] = None,
                        focus: Optional[str] = None, landing_url: Optional[str] = None) -> dict:
    """Queue a campaign kit (copy + images) generation; poll ``get_job``."""
    from .. import jobs
    from .schemas import GenerateRequest

    need(p, "generate")
    from .tool_control import require_approval
    require_approval(p, "create_campaign_kit")
    _brand(p, brand)
    _active(p)
    body = {"brand": brand, "objective": objective, "n_variants": n_variants,
            "platforms": platforms or ["meta"], "focus": focus, "landing_url": landing_url}
    if language:
        body["language"] = language
    try:
        req = GenerateRequest(**{k: v for k, v in body.items() if v is not None})
    except Exception as e:
        raise ApiError(f"invalid request: {str(e)[:300]}") from None
    job = jobs.enqueue(JOB_KIT, {"request": req.model_dump(mode="json"), "userId": p["user"]["id"],
                                 "keyId": p["key_id"], "policyVersion": p.get("_revision")}, p["account"])
    return public_job(job)


def public_job(job: Optional[dict]) -> Optional[dict]:
    from .. import jobs

    if not job:
        return None
    j = jobs.public(job) or {}
    return {k: j.get(k) for k in ("id", "kind", "status", "progress", "result", "error",
                                  "createdAt", "finishedAt")}


def get_job(p: dict, job_id: str) -> dict:
    from .. import jobs

    need(p, "read")
    if not isinstance(job_id, str) or not re.fullmatch(r"j[a-f0-9]{24,31}", job_id):
        raise ApiError("unknown job", 404)
    j = jobs.get(job_id, p["account"])
    if not j:
        raise ApiError("unknown job", 404)
    from .. import clients

    payload = j.get("payload") if isinstance(j.get("payload"), dict) else {}
    req = payload.get("request") if isinstance(payload.get("request"), dict) else {}
    brand = payload.get("brand") or req.get("brand")
    if brand and not clients.brand_allowed(p["user"], brand):
        raise ApiError("unknown job", 404)
    return public_job(j)


def list_localizations(p: dict, brand: str) -> list:
    """Only approved version metadata. No media or external links."""
    from ..video.local_studio import versions
    need(p, "read")
    _active(p)
    _brand(p, brand)
    return versions(p["account"], brand, approved=True)


def list_creatives(p: dict, brand: Optional[str] = None, limit: int = 12) -> list:
    from .. import clients
    studio = _studio()

    need(p, "read")
    if brand:
        _brand(p, brand)
    out = _wrap(studio.history, _request(p, "/history"), brand=brand, limit=max(1, min(50, int(limit or 12))))
    rows = out.get("campaigns", []) if isinstance(out, dict) else list(out or [])
    allowed = clients.allowed_brands(p["user"])
    return [r for r in rows if allowed is None or r.get("brand") in allowed]


def request_approval(p: dict, brand: str, items: list, title: str = "", note: str = "",
                     review_link: bool = True, ttl_hours: int = 168) -> dict:
    from .. import approvals as ap

    need(p, "approvals")
    from .tool_control import require_approval
    require_approval(p, "request_approval")
    _brand(p, brand)
    actor = {**ap.actor_user(p["user"]), "via": f"api:{p['key_id']}"}
    try:
        rec = ap.create(p["account"], brand=brand, items=items, actor=actor, title=title, note=note, source="api")
        out = {"approval": ap.public_view(p["account"], rec, for_reviewer=False)}
        if review_link:
            link = ap.create_link(p["account"], rec["id"], actor, label="API", ttl_hours=ttl_hours)
            out["review_url"] = f"{_origin(p['account'])}/review#{link['token']}"
            out["review_link_expires_at"] = link["expires_at"]
        return out
    except ap.ApprovalError as e:
        raise ApiError(e.detail, e.status_code) from None


def schedule_post(p: dict, brand: str, caption: str, platform: str = "meta", link: Optional[str] = None,
                  image: Optional[str] = None, scheduled_for: Optional[str] = None) -> dict:
    """Queue an organic post to the account's ``platform`` connection (the studio's
    ``/publish``). A client that requires approval holds it for sign-off."""
    from . import routes_publish as _pub

    need(p, "publish")
    from .tool_control import require_approval
    require_approval(p, "schedule_post")
    _brand(p, brand)
    _active(p)
    try:
        req = _pub.PublishIn(brand=brand, platform=platform, caption=str(caption or "")[:5000], link=link,
                             image=image, scheduled_for=scheduled_for, sync=False)
    except Exception as e:
        raise ApiError(f"invalid request: {str(e)[:300]}") from None
    if not req.caption.strip():
        raise ApiError("caption is required")
    _request(p, "/publish")                  # binds the key's tenant to this call
    out = _wrap(_pub.publish, req, _p=None, user=p["user"], aid=p["account"])
    post = dict((out.get("posts") or [{}])[0] or {})
    if out.get("held_for_approval"):
        post.update(held_for_approval=True, approval_id=out.get("approval_id"))
    return post


# --------------------------------------------------------------------------- #
# The campaign-kit job
# --------------------------------------------------------------------------- #
def _register_job() -> None:
    from .. import jobs

    @jobs.register(JOB_KIT)
    def _kit(ctx: jobs.JobContext) -> dict:
        from .. import apikeys
        from ..users import get_user_by_id
        studio = _studio()
        from .schemas import GenerateRequest

        user = get_user_by_id(str(ctx.payload.get("userId") or ""))
        from ..accounts import current_account_id

        if not user or current_account_id(user) != ctx.account_id:
            raise jobs.PermanentError("the key's creator is no longer in this account")
        # The key was verified when the job was queued, but it may have been revoked
        # (or lost its scope) since: check again before any credits are reserved.
        kid = str(ctx.payload.get("keyId") or "")
        reason = apikeys.inactive_reason(ctx.account_id, kid, user, "generate")
        if reason:
            raise jobs.PermanentError(reason)
        p = {"account": ctx.account_id, "user": {k: v for k, v in user.items() if k != "password"},
             "scopes": ["generate"], "key_id": kid}
        from . import tool_control as ctl
        from ..store import get_store

        revision = ctx.payload.get("policyVersion")
        if revision is not None or ctl.guarded(ctx.account_id):
            head = get_store().control_read(ctx.account_id, "policy")
            if not revision or revision != head.get("seq"):
                raise jobs.PermanentError("approval missing or policy changed")
            request = ctx.payload["request"]
            units = request["n_variants"] * len(request["platforms"])
            if ctl.allowed(p, head["policy"], ctl.TOOLS["create_campaign_kit"], request["brand"], units):
                raise jobs.PermanentError("policy no longer permits generation")
        try:
            _brand(p, ctx.payload["request"]["brand"])
        except ApiError as exc:
            raise jobs.PermanentError(exc.detail) from None
        ctx.progress(10, "generating")
        req = GenerateRequest(**ctx.payload["request"])
        try:
            adset = _wrap(studio.generate, req, _request(p, "/generate"))
        except ApiError as e:
            if e.status_code in (400, 402, 403, 404):
                raise jobs.PermanentError(e.detail) from None
            raise RuntimeError(e.detail) from None
        variants = []
        for v in adset.variants:
            x = v.ad_copy.extra or {}
            variants.append({"id": v.id, "headline": v.ad_copy.headline, "primary_text": v.ad_copy.primary_text,
                             "cta": v.ad_copy.cta, "angle": v.ad_copy.angle,
                             "image_id": x.get("image_id"), "image_url": x.get("image_url"),
                             # EU AI Act Art. 50(2): machine-readable marking of the copy
                             "provenance": x.get("provenance")})
        return {"brand": adset.brand, "created_at": adset.created_at.isoformat(), "variants": variants[:12]}


_register_job()
