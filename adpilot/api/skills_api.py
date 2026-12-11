"""HTTP surface of the skill runtime: list skills, run one, follow the job, answer its
questions, download what it made; plus the media tool layer's status, catalogue and a
direct tool call for power users.

Tenant scoping: every job is read and written through the signed-in user's account id. POST
routes are gated by ``perm:campaigns.manage`` in the app's role map (``_required_role``);
GETs need the viewer role like the rest of the studio.
"""
from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .. import accounts, media
from ..providers.llm import LLMConfig
from ..skills import jobs
from ..skills.loader import PRODUCERS, SkillError, get_skill, load_skills
from ..skills.tools import TOOL_NAMES, Workspace, safe_filename

router = APIRouter()

MAX_ATTACHMENTS = 12
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
_MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                ".gif": "image/gif", ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg",
                ".wav": "audio/wav", ".m4a": "audio/mp4", ".md": "text/markdown; charset=utf-8",
                ".txt": "text/plain; charset=utf-8", ".json": "application/json", ".csv": "text/csv; charset=utf-8",
                ".srt": "text/plain; charset=utf-8", ".pdf": "application/pdf"}


class Attachment(BaseModel):
    name: str = Field(..., max_length=200)
    data: str = Field(..., description="base64 or a data: URL")


class RunRequest(BaseModel):
    skill: Optional[str] = Field(None, description="skill name, e.g. generating-image-ads")
    produce: Optional[str] = Field(None, description=f"shortcut instead of skill: one of {', '.join(PRODUCERS)}")
    brand: Optional[str] = Field(None, description="brand slug (its profile seeds company/brand.md)")
    brief: str = Field("", max_length=20_000, description="what you want, in your words")
    inputs: dict[str, str] = Field(default_factory=dict, description="named inputs: product_url, offer, platform…")
    attachments: list[Attachment] = Field(default_factory=list)
    gallery_images: list[str] = Field(default_factory=list, description="ids of gallery images to attach")
    language: Optional[str] = Field(None, max_length=16)
    dry_run: bool = Field(False, description="walk the whole playbook with free generation previews")
    auto_approve: bool = Field(False, description="don't pause at approval points")
    max_credits: int = Field(100, ge=0, le=5000)
    max_steps: int = Field(60, ge=4, le=200)
    llm: Optional[list[LLMConfig]] = None


class ReplyRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=20_000)


class ToolCall(BaseModel):
    args: dict[str, Any] = Field(default_factory=dict)
    brand: Optional[str] = None
    dry_run: bool = False


def _account(request: Request) -> str:
    return accounts.current_account_id(getattr(request.state, "user", None))


def _user_id(request: Request) -> Optional[str]:
    u = getattr(request.state, "user", None) or {}
    return u.get("id") or u.get("email")


# --------------------------------------------------------------------------- #
# Skills
# --------------------------------------------------------------------------- #
@router.get("/skills")
def list_skills():
    """Every playbook the studio can run, plus the produce-shortcut map."""
    return {"skills": [s.public() for s in load_skills().values()], "producers": dict(PRODUCERS)}


@router.post("/skills/run")
def run_skill(req: RunRequest, request: Request):
    """Start a skill job. Returns the job (status queued/running; poll GET /skills/jobs/{id})."""
    name = (req.skill or PRODUCERS.get(req.produce or "") or "").strip().lower()
    if not name:
        raise HTTPException(400, f"skill or produce is required (produce: {', '.join(PRODUCERS)})")
    try:
        skill = get_skill(name)
    except SkillError:
        raise HTTPException(404, f"unknown skill '{name}'")
    aid = _account(request)
    if req.brand:
        from ..config import load_brands

        if req.brand not in load_brands(account_id=aid):
            raise HTTPException(404, f"unknown brand '{req.brand}'")
    acct = accounts.get_or_create(aid)
    if accounts.hard_capped(acct):
        rem = accounts.remaining_credits(acct)
        if rem is not None and req.max_credits > rem and not req.dry_run:
            req.max_credits = rem            # a trial job can never exceed what's left
    if len(req.attachments) > MAX_ATTACHMENTS:
        raise HTTPException(400, f"at most {MAX_ATTACHMENTS} attachments")
    rec = jobs.create(account=aid, skill=skill.name, brief=req.brief, brand_slug=req.brand,
                      inputs=req.inputs, dry_run=req.dry_run, auto_approve=req.auto_approve,
                      max_credits=req.max_credits, max_steps=req.max_steps, language=req.language,
                      user_id=_user_id(request), llm_configs=req.llm)
    ws = Workspace(jobs.job_root(rec["id"]), jobs.brand_dir(aid, req.brand)).ensure()
    try:
        _attach(ws, req)
    except HTTPException:
        rec["status"], rec["error"] = "failed", "bad attachment"
        jobs.save(rec)
        raise
    jobs.submit(rec["id"])
    return jobs.public(jobs.load(rec["id"]))


def _attach(ws: Workspace, req: RunRequest) -> None:
    seen: set[str] = set()
    for i, att in enumerate(req.attachments):
        raw = att.data
        if raw.startswith("data:") and "," in raw:
            raw = raw.split(",", 1)[1]
        try:
            data = base64.b64decode(raw, validate=False)
        except Exception:
            raise HTTPException(400, f"attachment {att.name!r} is not valid base64")
        if not data or len(data) > MAX_ATTACHMENT_BYTES:
            raise HTTPException(400, f"attachment {att.name!r} is empty or over {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB")
        name = safe_filename(att.name, default=f"input_{i + 1}")
        if name in seen:
            name = f"{i + 1}_{name}"
        seen.add(name)
        (ws.root / "inputs" / name).write_bytes(data)
    if req.gallery_images:
        from .. import gallery

        for gid in req.gallery_images[:MAX_ATTACHMENTS]:
            p = gallery.path_for(gid)
            if p and Path(p).is_file():
                (ws.root / "inputs" / f"gallery_{safe_filename(gid)}.png").write_bytes(Path(p).read_bytes())


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #
@router.get("/skills/jobs")
def list_jobs(request: Request, brand: Optional[str] = None, limit: int = 50):
    return {"jobs": jobs.list_jobs(_account(request), brand=brand, limit=max(1, min(limit, 200)))}


def _job(job_id: str, request: Request) -> dict:
    try:
        return jobs.get(job_id, _account(request))
    except jobs.JobNotFound:
        raise HTTPException(404, "job not found")


@router.get("/skills/jobs/{job_id}")
def job_detail(job_id: str, request: Request):
    return jobs.public(_job(job_id, request))


@router.post("/skills/jobs/{job_id}/reply")
def job_reply(job_id: str, req: ReplyRequest, request: Request):
    """Answer the question the job is waiting on (approve a concept, pick an option…)."""
    _job(job_id, request)
    try:
        jobs.reply(job_id, _account(request), req.answer)
    except jobs.JobError as e:
        raise HTTPException(409, str(e))
    return jobs.public(jobs.load(job_id))


@router.post("/skills/jobs/{job_id}/cancel")
def job_cancel(job_id: str, request: Request):
    _job(job_id, request)
    return jobs.public(jobs.cancel(job_id, _account(request)))


@router.get("/skills/jobs/{job_id}/files/{path:path}")
def job_file(job_id: str, path: str, request: Request):
    """Download a file the job made (``media/…``, ``files/…``, ``company/…``). Resolved inside
    the job's own sandbox only."""
    rec = _job(job_id, request)
    ws = Workspace(jobs.job_root(rec["id"]), jobs.brand_dir(rec["account"], rec.get("brand")))
    try:
        p = ws.resolve(path)
    except Exception:
        raise HTTPException(404, "file not found")
    if not p.is_file():
        raise HTTPException(404, "file not found")
    mt = _MEDIA_TYPES.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    headers = {"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}
    if not mt.startswith(("image/", "video/", "audio/", "text/", "application/pdf", "application/json")):
        headers["Content-Disposition"] = f'attachment; filename="{safe_filename(p.name)}"'
    return FileResponse(str(p), media_type=mt, headers=headers)


@router.get("/skills/{name}")
def skill_detail(name: str):
    try:
        s = get_skill(name)
    except SkillError:
        raise HTTPException(404, "unknown skill")
    return {**s.public(), "body": s.body}


# --------------------------------------------------------------------------- #
# Media layer
# --------------------------------------------------------------------------- #
@router.get("/media/status")
def media_status(check: bool = False):
    """Which media capabilities are ready (key NAMES and booleans only)."""
    try:
        return media.setup_status(check=check)
    except Exception as e:
        raise HTTPException(503, f"media layer unavailable: {type(e).__name__}")


@router.get("/media/models")
def media_models():
    try:
        return media.models()
    except Exception as e:
        raise HTTPException(503, f"media layer unavailable: {type(e).__name__}")


@router.get("/media/tools")
def media_tools():
    try:
        return {"tools": media.tool_specs(), "file_tools": [t for t in TOOL_NAMES if t not in media.TOOL_NAMES]}
    except Exception as e:
        raise HTTPException(503, f"media layer unavailable: {type(e).__name__}")


@router.post("/media/tools/{name}")
def media_tool(name: str, req: ToolCall, request: Request):
    """Call one media tool directly (no skill). Files land in a scratch job workspace that is
    returned as ``job`` so they can be fetched at /skills/jobs/{job}/files/…. Paid calls are
    budget-checked against the account and metered."""
    if name not in media.TOOL_NAMES:
        raise HTTPException(404, f"unknown tool; see GET /media/tools")
    aid = _account(request)
    acct = accounts.get_or_create(aid)
    est = media.estimate(name, req.args) if not req.dry_run else 0
    if name == "video_generate" and not req.dry_run and not accounts.video_allowed(acct):
        raise HTTPException(402, "video isn't available on this plan")
    if est and accounts.hard_capped(acct):
        rem = accounts.remaining_credits(acct)
        if rem is not None and est > rem:
            raise HTTPException(402, f"this call needs {est} credits; {rem} left")
    rec = jobs.create(account=aid, skill="_tool", brief=f"direct {name}", brand_slug=req.brand,
                      max_credits=est, max_steps=4, user_id=_user_id(request))
    ws = Workspace(jobs.job_root(rec["id"]), jobs.brand_dir(aid, req.brand)).ensure()
    res = media.call(name, req.args, workspace=ws.root, extra_roots=ws.roots[1:], dry_run=req.dry_run)
    cost = media.charge_for(name, req.args, res)
    if cost:
        accounts.meter(aid, cost, note=f"media {name}")
    rec.update({"status": "done", "credits_used": cost, "result": {"summary": f"{name} call"},
                "finished_at": jobs._now()})
    jobs.save(rec)
    if isinstance(res, dict):
        res = {**res, "job": rec["id"], "credits": cost}
    return res
