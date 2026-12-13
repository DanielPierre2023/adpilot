"""Cartoon style pack routes (see :mod:`adpilot.video.cartoon`).

* ``POST /cartoon/stills``        — own picture + style (+ note, format, one of the brand's
  mascots) -> the picture redrawn in that style (``image/cartoon`` credits; 202 + job).
* ``GET  /cartoon/runs?brand=``    — the account's stills (agency members: their clients'
  brands), the catalog (in the plan, available, credits, styles, the Free trial) and the
  brand's ready mascots.
* ``DELETE /cartoon/runs/{id}``    — hide a still (it stays in the gallery).
* ``POST /mascots/cast``          — brand + name + brief (+ own drawing) -> a mascot sheet
  (``cast/mascot`` credits once; 202 + job). **402** ``not_in_plan`` when the plan keeps
  no mascots, ``cast_limit`` when the brand already keeps the plan's number.
* ``GET /mascots?brand=`` · ``PATCH /mascots/{id}`` (rename, choose the reference picture)
  · ``DELETE /mascots/{id}``.

Refusals carry a stable code: **402** ``not_in_plan`` / ``cartoon_trial`` / ``cast_limit``
/ ``quota_exceeded``, **422** ``compliance_blocked`` (the Compliance shield refused the
note or brief; the issues are in the detail), **503** ``cartoon_unavailable`` /
``mascots_unavailable``. Another account's picture or mascot is "unknown" (404).
Provider and model names never appear.
"""
from __future__ import annotations

import logging
import re
from typing import Literal, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from ..video import cartoon                       # registers the cartoon.run / mascot.cast jobs
from ._intel_common import brand_or_404, rate_limit
from .deps import current_account_id, new_router, require_active_account, require_perm, require_role

_log = logging.getLogger("adpilot.api.cartoon")
router = new_router(tags=["cartoon"])
_RID = re.compile(r"^k[0-9a-f]{20}$")
_MID = re.compile(r"^m[0-9a-f]{20}$")
_LANG = r"^[A-Za-z]{2}(-[A-Za-z]{2})?$"


class StillRequest(BaseModel):
    brand: str = Field(min_length=1, max_length=80)
    image_id: str = Field(min_length=8, max_length=128)
    style: str = Field(cartoon.DEFAULT_STYLE, min_length=2, max_length=24)
    prompt: str = Field("", max_length=cartoon.MAX_PROMPT)
    aspect: Literal["", "1:1", "4:5", "9:16", "16:9", "3:4", "4:3"] = ""
    mascot_id: Optional[str] = Field(None, min_length=8, max_length=64)
    language: str = Field("en", pattern=_LANG)

    @field_validator("style")
    @classmethod
    def _style(cls, v):
        if v not in cartoon.STYLES:
            raise ValueError("unknown cartoon style")
        return v

    @field_validator("prompt")
    @classmethod
    def _prompt(cls, v):
        return cartoon.clean_text(v)


class MascotRequest(BaseModel):
    brand: str = Field(min_length=1, max_length=80)
    name: Optional[str] = Field(None, max_length=cartoon.MAX_NAME)
    brief: str = Field(min_length=8, max_length=cartoon.MAX_BRIEF)
    image_id: Optional[str] = Field(None, min_length=8, max_length=128)     # the brand's own drawing
    style: Literal["Fiction", "Auto"] = "Fiction"
    language: str = Field("en", pattern=_LANG)

    @field_validator("brief")
    @classmethod
    def _brief(cls, v):
        v = cartoon.clean_text(v, cartoon.MAX_BRIEF)
        if len(v) < 8:
            raise ValueError("describe the mascot in a few words")
        return v


class MascotPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=cartoon.MAX_NAME)
    chosen_image_id: Optional[str] = Field(None, min_length=8, max_length=128)


def _own_picture(image_id: str, aid: str) -> str:
    from .. import gallery
    from ..video import pipeline as pl

    mid = gallery.clean_id(image_id)
    if not mid or not pl._owned(mid, aid):          # another account's picture is "unknown"
        raise HTTPException(404, "unknown picture")
    return mid


def _errors(fn, **kw) -> JSONResponse:
    from .. import entitlements as ent

    try:
        out = fn(**kw)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except cartoon.ComplianceBlocked as e:
        raise HTTPException(422, {"message": "The Compliance shield blocked this text — change the wording and "
                                             "try again.", "code": "compliance_blocked",
                                  "issues": e.result.get("issues") or [], "score": e.result.get("score")},
                            headers={"X-AdPilot-Code": "compliance_blocked"}) from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return JSONResponse({**out, "status_url": f"/jobs/{out['job_id']}"}, status_code=202)


@router.post("/cartoon/stills", status_code=202)
def cartoon_still(req: StillRequest, request: Request, _p=Depends(require_perm("campaigns.manage")),
                  acct=Depends(require_active_account)):
    aid = acct["id"]
    rate_limit("cartoon", aid)
    brand_or_404(req.brand, aid, _p)
    if not cartoon.available():
        raise HTTPException(503, {"message": "The cartoon style is not available right now.",
                                  "code": "cartoon_unavailable"})
    image_id = _own_picture(req.image_id, aid)
    mascot_id = None
    if req.mascot_id:
        if not _MID.match(req.mascot_id) or not cartoon.get_mascot(aid, req.mascot_id):
            raise HTTPException(404, "unknown mascot")
        mascot_id = req.mascot_id
    return _errors(cartoon.start, account_id=aid, brand=req.brand, source_id=image_id,
                   source_url=f"/gallery/{image_id}", style=req.style, prompt=req.prompt, aspect=req.aspect,
                   mascot_id=mascot_id, language=req.language)


@router.get("/cartoon/runs")
def cartoon_runs(brand: Optional[str] = None, limit: int = 40, _r=Depends(require_role("viewer")),
                 aid=Depends(current_account_id)):
    from .. import clients as _clients
    from .. import entitlements as ent

    if brand:
        brand_or_404(brand, aid, _r)
    allowed = _clients.allowed_brands(_r)
    rows = cartoon._records(aid, brand, limit=max(1, min(100, int(limit))))
    mascots = [m for m in cartoon._mascot_records(aid, brand) if m.get("status") == "ready"]
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
        mascots = [m for m in mascots if m.get("brand") in allowed]
    return {"runs": [cartoon.public(r) for r in rows], "catalog": cartoon.catalog(ent.plan_of(aid), aid),
            "mascots": [cartoon.mascot_public(m) for m in mascots]}


@router.delete("/cartoon/runs/{rid}")
def cartoon_delete(rid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    if not _RID.match(rid or ""):
        raise HTTPException(404, "unknown cartoon still")
    rec = cartoon.get(aid, rid)
    if not rec:
        raise HTTPException(404, "unknown cartoon still")
    brand_or_404(rec.get("brand") or "", aid, _r)
    cartoon.delete(aid, rid)
    return {"deleted": True, "id": rid}


# --------------------------------------------------------------------------- #
# Mascots
# --------------------------------------------------------------------------- #
def _own_mascot(aid: str, mid: str, user) -> dict:
    if not _MID.match(mid or ""):
        raise HTTPException(404, "unknown mascot")
    rec = cartoon.get_mascot(aid, mid)
    if not rec:
        raise HTTPException(404, "unknown mascot")
    brand_or_404(rec.get("brand") or "", aid, user)        # agency member limited to some clients
    return rec


@router.post("/mascots/cast", status_code=202)
def mascots_cast(req: MascotRequest, request: Request, _p=Depends(require_perm("campaigns.manage")),
                 acct=Depends(require_active_account)):
    aid = acct["id"]
    rate_limit("cast", aid)
    brand_or_404(req.brand, aid, _p)
    if not cartoon.mascots_available():
        raise HTTPException(503, {"message": "Mascots are not available right now.", "code": "mascots_unavailable"})
    image_id = _own_picture(req.image_id, aid) if req.image_id else None
    return _errors(cartoon.cast, account_id=aid, brand=req.brand, name=req.name or "", brief=req.brief,
                   image_id=image_id, style=req.style, language=req.language)


@router.get("/mascots")
def mascots_list(brand: Optional[str] = None, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import clients as _clients
    from .. import entitlements as ent

    if brand:
        brand_or_404(brand, aid, _r)
    rows = cartoon._mascot_records(aid, brand)
    allowed = _clients.allowed_brands(_r)
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
    p = ent.plan(ent.plan_of(aid))
    return {"mascots": [cartoon.mascot_public(r) for r in rows], "limit_per_brand": int(p["features"]["mascots"]),
            "credits": cartoon.mascot_fee(), "available": cartoon.mascots_available(), "poses": len(cartoon.POSES)}


@router.patch("/mascots/{mid}")
def mascots_patch(mid: str, req: MascotPatch, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from .. import gallery

    _own_mascot(aid, mid, _r)
    chosen = None
    if req.chosen_image_id is not None:
        chosen = gallery.clean_id(req.chosen_image_id)
        if not chosen:
            raise HTTPException(404, "unknown image")
    try:
        return cartoon.update_mascot(aid, mid, name=req.name, chosen_image_id=chosen)
    except ValueError as e:
        raise HTTPException(404, str(e))
    except KeyError:
        raise HTTPException(404, "unknown mascot")


@router.delete("/mascots/{mid}")
def mascots_delete(mid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    _own_mascot(aid, mid, _r)
    cartoon.delete_mascot(aid, mid)
    return {"deleted": True, "id": mid}
