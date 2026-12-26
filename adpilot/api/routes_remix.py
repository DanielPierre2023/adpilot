"""Ad remix routes — a new ad from one the account already has (see :mod:`adpilot.video.remix`).

* ``POST /remix/static``   — own picture + prompt -> a new still (``image/remix`` credits).
* ``POST /remix/clone``    — uploaded reference video (rights confirmed) + prompt / script
  (+ own product pictures) -> a new ad in the same format (``video/clone[_hd]`` per 15 s).
* ``POST /remix/restyle``  — own clip + prompt -> the same clip restyled (``video/restyle[_hd]``).
* ``GET  /remix/runs?brand=``   — the account's remixes (agency members: their clients' brands)
  plus the catalog (what the plan includes, availability, credits, limits).
* ``DELETE /remix/runs/{id}``   — hide a run (its result stays in the gallery).
* ``POST /media/upload-video``  — store an MP4 (raw body, <= 32 MB) for the account: the
  reference for a clone or the own clip for a restyle. Returns ``{id, url, seconds, bytes}``.

Every start is a 202 + job. Refusals carry a stable code: **402** ``not_in_plan`` /
``quota_exceeded``, **422** ``rights_required`` (a reference or own video without the
rights confirmation) and ``compliance_blocked`` (the Compliance shield refused the text;
the issues are in the detail), **503** ``remix_unavailable``. Another account's picture
or video is "unknown" (404). Provider and model names never appear.
"""
from __future__ import annotations

import logging
import re
from typing import Literal, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from ..video import remix                          # registers the remix.run job
from ._intel_common import brand_or_404, rate_limit
from .deps import current_account_id, new_router, require_active_account, require_perm, require_role

_log = logging.getLogger("adpilot.api.remix")
router = new_router(tags=["remix"])
_RID = re.compile(r"^x[0-9a-f]{20}$")
_MEDIA = Field(min_length=8, max_length=128)


class _RemixBase(BaseModel):
    brand: str = Field(min_length=1, max_length=80)
    prompt: str = Field("", max_length=remix.MAX_PROMPT)
    ref_image_ids: list[str] = Field(default_factory=list, max_length=6)
    language: str = Field("en", pattern=r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")

    @field_validator("prompt")
    @classmethod
    def _prompt(cls, v):
        return remix.clean_text(v)

    @field_validator("ref_image_ids")
    @classmethod
    def _refs(cls, v):
        out = []
        for x in v:
            x = str(x or "").strip()
            if not (8 <= len(x) <= 128):
                raise ValueError("bad picture id")
            if x not in out:
                out.append(x)
        return out


class StaticRemix(_RemixBase):
    image_id: str = _MEDIA
    prompt: str = Field(min_length=3, max_length=remix.MAX_PROMPT)
    aspect: Literal["", "1:1", "4:5", "9:16", "16:9", "3:4", "4:3"] = ""


class CloneRemix(_RemixBase):
    video_id: str = _MEDIA
    script: str = Field("", max_length=remix.MAX_SCRIPT)
    seconds: int = Field(15, ge=8, le=60)
    hd: bool = False
    aspect: Literal["9:16", "16:9"] = "9:16"
    rights_confirmed: bool = False

    @field_validator("script")
    @classmethod
    def _script(cls, v):
        return remix.clean_text(v, remix.MAX_SCRIPT)


class RestyleRemix(_RemixBase):
    video_id: str = _MEDIA
    prompt: str = Field(min_length=3, max_length=remix.MAX_PROMPT)
    seconds: int = Field(0, ge=0, le=15)          # 0 = as long as the clip
    hd: bool = False
    keep_audio: bool = True
    rights_confirmed: bool = False

    @field_validator("seconds")
    @classmethod
    def _secs(cls, v):
        if v and v < 2:
            raise ValueError("a restyle is at least 2 seconds")
        return v


def _own_media(media_id: str, aid: str, what: str) -> str:
    from .. import gallery
    from ..video import pipeline as pl

    mid = gallery.clean_id(media_id)
    if not mid or not pl._owned(mid, aid):          # another account's media is "unknown"
        raise HTTPException(404, f"unknown {what}")
    return mid


def _own_refs(ids: list, aid: str, mode: str) -> list:
    if len(ids) > remix.MAX_REFS[mode]:
        raise HTTPException(422, f"at most {remix.MAX_REFS[mode]} reference pictures")
    return [_own_media(x, aid, "picture") for x in ids]


def _gate(req, mode: str, request: Request, user, acct) -> str:
    aid = acct["id"]
    rate_limit("remix", aid)
    brand_or_404(req.brand, aid, user)
    if not remix.available(mode):
        raise HTTPException(503, {"message": "This remix is not available right now.", "code": "remix_unavailable"})
    return aid


def _start(**kw) -> JSONResponse:
    from .. import entitlements as ent

    try:
        out = remix.start(**kw)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except remix.RightsRequired as e:
        raise HTTPException(422, {"message": str(e), "code": "rights_required"},
                            headers={"X-AdPilot-Code": "rights_required"}) from None
    except remix.ComplianceBlocked as e:
        raise HTTPException(422, {"message": "The Compliance shield blocked this text — change the wording and "
                                             "try again.", "code": "compliance_blocked",
                                  "issues": e.result.get("issues") or [], "score": e.result.get("score")},
                            headers={"X-AdPilot-Code": "compliance_blocked"}) from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return JSONResponse({**out, "status_url": f"/jobs/{out['job_id']}"}, status_code=202)


@router.post("/remix/static", status_code=202)
def remix_static(req: StaticRemix, request: Request, _p=Depends(require_perm("campaigns.manage")),
                 acct=Depends(require_active_account)):
    aid = _gate(req, "static", request, _p, acct)
    image_id = _own_media(req.image_id, aid, "picture")
    refs = _own_refs([x for x in req.ref_image_ids if x != req.image_id], aid, "static")
    return _start(account_id=aid, mode="static", brand=req.brand, prompt=req.prompt, source_id=image_id,
                  source_url=f"/gallery/{image_id}", ref_ids=refs, aspect=req.aspect, language=req.language)


@router.post("/remix/clone", status_code=202)
def remix_clone(req: CloneRemix, request: Request, _p=Depends(require_perm("campaigns.manage")),
                acct=Depends(require_active_account)):
    aid = _gate(req, "clone", request, _p, acct)
    if not req.prompt and not req.script:
        raise HTTPException(422, "describe the new ad, or give it a script")
    video_id = _own_media(req.video_id, aid, "video")
    refs = _own_refs(req.ref_image_ids, aid, "clone")
    return _start(account_id=aid, mode="clone", brand=req.brand, prompt=req.prompt, script=req.script,
                  source_id=video_id, source_url=f"/video/file/{video_id}", ref_ids=refs, seconds=req.seconds,
                  hd=req.hd, aspect=req.aspect, language=req.language, rights_confirmed=req.rights_confirmed)


@router.post("/remix/restyle", status_code=202)
def remix_restyle(req: RestyleRemix, request: Request, _p=Depends(require_perm("campaigns.manage")),
                  acct=Depends(require_active_account)):
    aid = _gate(req, "restyle", request, _p, acct)
    video_id = _own_media(req.video_id, aid, "video")
    refs = _own_refs(req.ref_image_ids, aid, "restyle")
    return _start(account_id=aid, mode="restyle", brand=req.brand, prompt=req.prompt, source_id=video_id,
                  source_url=f"/video/file/{video_id}", ref_ids=refs, seconds=req.seconds, hd=req.hd,
                  keep_audio=req.keep_audio, language=req.language, rights_confirmed=req.rights_confirmed)


@router.get("/remix/runs")
def remix_runs(brand: Optional[str] = None, limit: int = 40, _r=Depends(require_role("viewer")),
               aid=Depends(current_account_id)):
    from .. import clients as _clients
    from .. import entitlements as ent

    if brand:
        brand_or_404(brand, aid, _r)
    rows = remix._records(aid, brand, limit=max(1, min(100, int(limit))))
    allowed = _clients.allowed_brands(_r)
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
    return {"runs": [remix.public(r) for r in rows], "catalog": remix.catalog(ent.plan_of(aid))}


@router.delete("/remix/runs/{rid}")
def remix_delete(rid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    if not _RID.match(rid or ""):
        raise HTTPException(404, "unknown remix")
    rec = remix.get(aid, rid)
    if not rec:
        raise HTTPException(404, "unknown remix")
    brand_or_404(rec.get("brand") or "", aid, _r)
    remix.delete(aid, rid)
    return {"deleted": True, "id": rid}


@router.post("/media/upload-video")
async def upload_video(request: Request, _p=Depends(require_perm("campaigns.manage")),
                       acct=Depends(require_active_account)):
    """Store an MP4 for the account (raw body, ``video/mp4`` or ``video/quicktime``, <= 32 MB).
    The bytes must be an ISO media file (``ftyp``); the duration is probed when ffmpeg can
    read it (0 when it cannot). Served back at ``/video/file/{id}`` to the owner only."""
    return await store_upload(request, acct["id"], durable=False)


async def store_upload(request: Request, aid: str, *, durable: bool):
    """Localization jobs can run on a different worker and need a durable source."""
    from .. import gallery
    from starlette.concurrency import run_in_threadpool

    rate_limit("upload_video", aid)
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype not in ("video/mp4", "video/quicktime", "application/octet-stream"):
        raise HTTPException(415, "send the video as video/mp4")
    try:
        declared = int(request.headers.get("content-length") or "0")
    except ValueError:
        declared = 0
    if declared > remix.VIDEO_UPLOAD_MAX_BYTES:
        raise HTTPException(413, "the video is too large (max 32 MB)")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > remix.VIDEO_UPLOAD_MAX_BYTES:
            raise HTTPException(413, "the video is too large (max 32 MB)")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not remix.is_mp4(data):
        raise HTTPException(400, "the file is not an MP4 video")
    seconds = await run_in_threadpool(remix.probe_seconds, data)
    options = {"durable": True} if durable else {}
    saved = await run_in_threadpool(gallery.save_video, data, aid, **options)
    if not saved:
        raise HTTPException(503, "the video could not be stored")
    return {"id": saved[0], "url": saved[1], "seconds": round(seconds, 2), "bytes": len(data)}
