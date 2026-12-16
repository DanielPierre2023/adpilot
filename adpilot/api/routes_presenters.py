"""Cast presenters — synthetic people a brand keeps and films again and again.

* ``POST /presenters/cast``        — brand + brief (+ name, voice) -> 202 + job: the casting
  fee (``cast/presenter`` credits, one time) is reserved; the ``presenter.cast`` job makes
  the portraits (see :mod:`adpilot.video.casting`). **402** ``not_in_plan`` when the plan
  has no presenters, ``cast_limit`` when the brand already keeps the plan's number.
* ``GET  /presenters?brand=``       — the account's cast presenters (agency members: only
  their clients' brands), newest first, plus ``house``: the platform's default presenters
  every account may film (seeded on first use; see :func:`casting.seed_house`).
* ``PATCH /presenters/{id}``        — rename, or choose which portrait is the face.
* ``DELETE /presenters/{id}``       — forget a presenter (its portraits stay in the gallery
  for spots already made).

Every record is tenant-scoped; ids are opaque. Provider and model names never appear.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from ..video import casting                       # registers the presenter.cast job
from ._intel_common import brand_or_404, rate_limit
from .deps import current_account_id, new_router, require_active_account, require_role

_log = logging.getLogger("adpilot.api.presenters")
router = new_router(tags=["presenters"])
_PID = re.compile(r"^c[0-9a-f]{20}$")


class CastRequest(BaseModel):
    brand: str = Field(min_length=1, max_length=80)
    brief: str = Field(min_length=12, max_length=casting.MAX_BRIEF)
    name: Optional[str] = Field(None, max_length=casting.MAX_NAME)
    voice: str = Field("warm", min_length=1, max_length=32)

    @field_validator("brief")
    @classmethod
    def _brief(cls, v):
        v = casting.clean_brief(v)
        if len(v) < 12:
            raise ValueError("describe the presenter in at least 12 characters")
        return v


class PresenterPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=casting.MAX_NAME)
    chosen_image_id: Optional[str] = Field(None, min_length=8, max_length=128)


def _pid(pid: str) -> str:
    if not _PID.match(pid or ""):
        raise HTTPException(404, "unknown presenter")
    return pid


def _own(aid: str, pid: str, user) -> dict:
    rec = casting.get(aid, _pid(pid))
    if not rec:
        raise HTTPException(404, "unknown presenter")
    brand_or_404(rec.get("brand") or "", aid, user)        # agency member limited to some clients
    return rec


@router.post("/presenters/cast", status_code=202)
def presenters_cast(req: CastRequest, request: Request, _r=Depends(require_role("editor")),
                    acct=Depends(require_active_account)):
    from .. import entitlements as ent
    from ..video import tts

    aid = acct["id"]
    rate_limit("cast", aid)
    brand_or_404(req.brand, aid, _r)
    if req.voice not in {v["id"] for v in tts.VOICES if v["id"]}:
        raise HTTPException(422, "unknown voice")
    if not casting.available():
        raise HTTPException(503, {"message": "Presenter casting is not available right now.",
                                  "code": "casting_unavailable"})
    try:
        out = casting.start(aid, brand=req.brand, brief=req.brief, name=req.name or "", voice=req.voice)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    return JSONResponse({**out, "status_url": f"/jobs/{out['job_id']}"}, status_code=202)


@router.get("/presenters")
def presenters_list(brand: Optional[str] = None, _r=Depends(require_role("viewer")),
                    aid=Depends(current_account_id)):
    from .. import clients as _clients
    from .. import entitlements as ent

    if brand:
        brand_or_404(brand, aid, _r)
    rows = casting._records(aid, brand)
    allowed = _clients.allowed_brands(_r)
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
    p = ent.plan(ent.plan_of(aid))
    house: list = []
    if casting.house_enabled():
        casting.seed_house()                       # idempotent; never raises
        house = [casting.public(r) for r in casting.house_records()]
    return {"presenters": [casting.public(r) for r in rows], "limit_per_brand": int(p["features"]["presenters"]),
            "credits": casting.fee(), "available": casting.available(),
            "premium_in_plan": bool(p["features"]["premium_presenter"]), "house": house}


@router.patch("/presenters/{pid}")
def presenters_patch(pid: str, req: PresenterPatch, _r=Depends(require_role("editor")),
                     aid=Depends(current_account_id)):
    from .. import gallery

    _own(aid, pid, _r)
    chosen = None
    if req.chosen_image_id is not None:
        chosen = gallery.clean_id(req.chosen_image_id)
        if not chosen:
            raise HTTPException(404, "unknown image")
    try:
        return casting.update(aid, pid, name=req.name, chosen_image_id=chosen)
    except ValueError as e:
        raise HTTPException(404, str(e))
    except KeyError:
        raise HTTPException(404, "unknown presenter")


@router.delete("/presenters/{pid}")
def presenters_delete(pid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    _own(aid, pid, _r)
    casting.delete(aid, pid)
    return {"deleted": True, "id": pid}
