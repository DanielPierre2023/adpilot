"""Pre-flight Creative Score routes (see adpilot/score/).

* ``POST /score/creatives/{id}``      — score a CreativeDoc (editor+). Body (optional):
  ``{market, language, copy: {headline, primary_text, cta}}``. Returns the score,
  breakdown, issues and one-click fixes; the result is cached per document.
* ``GET  /score/creatives/{id}``      — the cached score (viewer+), 404 when never scored.
* ``POST /score/creatives/{id}/fix``  — apply cached fixes (editor+). Body
  ``{fix_ids: [...], expected_version}``; saves a new document version through the
  creative store and returns ``{doc, applied}``. 409 when the document changed since
  it was scored (score again) or since the editor loaded it.
* ``POST /score/variant``             — score a generated ad card (editor+). Body
  ``{brand, variant, market, language}``; uses the card's CreativeDoc when it has one,
  else its copy and gallery image (owner-checked).

LLM work (the hook/offer judge) is metered through entitlements (copy units) and
rate-limited per account. Another account's documents and images are always 404.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import creative_doc as cd
from ..score import engine, fixes
from ._intel_common import brand_or_404, metered, rate_limit
from .deps import check_brand_access, current_account_id, new_router, require_role

router = new_router(tags=["score"])

_MARKET = r"^([A-Za-z]{2})?$"
_LANG = r"^[A-Za-z]{2}(-[A-Za-z]{2})?$"


class CopyIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    headline: str = Field("", max_length=300)
    primary_text: str = Field("", max_length=3000)
    description: str = Field("", max_length=500)
    cta: str = Field("", max_length=80)


class ScoreIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    market: str = Field("", pattern=_MARKET)
    language: str = Field("en", pattern=_LANG)
    copy_: Optional[CopyIn] = Field(None, alias="copy")


class FixIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fix_ids: list[str] = Field(min_length=1, max_length=30)
    expected_version: Optional[int] = Field(None, ge=0)


class VariantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brand: str = Field(max_length=100)
    variant: dict[str, Any]
    market: str = Field("", pattern=_MARKET)
    language: str = Field("", max_length=8)


def _doc(doc_id: str, aid: str, user: dict) -> tuple[dict, cd.CreativeDoc]:
    rec = cd.get_doc(doc_id, aid)
    if not rec:
        raise HTTPException(404, "unknown creative")
    check_brand_access(user, rec.get("brand"))
    doc = cd.parse_doc(rec)
    if not isinstance(doc, cd.CreativeDoc):
        raise HTTPException(400, "only image creatives can be scored")
    return rec, doc


def _memory(brand: str, aid: str):
    from .. import brand_memory

    if not brand:
        return None
    try:
        return brand_memory.model_of(brand, aid)
    except Exception:
        return None


@router.post("/score/creatives/{doc_id}")
def score_creative(doc_id: str, body: Optional[ScoreIn] = Body(None), _r=Depends(require_role("editor")),
                   aid=Depends(current_account_id)):
    body = body or ScoreIn()
    rec, doc = _doc(doc_id, aid, _r)
    rate_limit("score", aid)
    mem = _memory(doc.brand, aid)
    copy = body.copy_.model_dump() if body.copy_ else None
    with metered(aid, "score") as llm:
        res = engine.score_doc(doc, aid, copy=copy, memory=mem, market=body.market, language=body.language,
                               router=llm, brand_name=doc.brand)
    res["version"] = rec.get("version")
    engine.save_score(doc_id, aid, res)
    return res


@router.get("/score/creatives/{doc_id}")
def score_cached(doc_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _doc(doc_id, aid, _r)
    res = engine.cached_score(doc_id, aid)
    if not res:
        raise HTTPException(404, "not scored yet")
    return res


@router.post("/score/creatives/{doc_id}/fix")
def score_fix(doc_id: str, body: FixIn, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    rec, doc = _doc(doc_id, aid, _r)
    cached = engine.cached_score(doc_id, aid)
    if not cached:
        raise HTTPException(409, "score the creative first")
    cur = int(rec.get("version") or 0)
    if int(cached.get("version") or 0) != cur:
        raise HTTPException(409, {"detail": "the creative changed since it was scored — score it again",
                                  "current_version": cur})
    if body.expected_version is not None and body.expected_version != cur:
        raise HTTPException(409, {"detail": "the creative changed since you opened it", "current_version": cur})
    by_id = {f.get("id"): f for f in cached.get("fixes") or [] if isinstance(f, dict)}
    unknown = [i for i in body.fix_ids if i not in by_id]
    if unknown:
        raise HTTPException(400, f"unknown fix {unknown[0][:80]!r}")
    data = doc.model_dump(mode="json")
    try:
        for fid in body.fix_ids:
            data = fixes.apply_patch(data, by_id[fid].get("ops") or [])
        new = cd.parse_doc({**data, "id": doc_id, "parent_id": doc.parent_id})
    except Exception as e:
        raise HTTPException(422, f"the fix could not be applied: {str(e)[:200]}")
    try:
        saved = cd.save_doc(new, aid, expected_version=cur)
    except cd.VersionConflict as e:
        raise HTTPException(409, {"detail": "the creative changed since you opened it",
                                  "current_version": e.current})
    return {"doc": saved, "applied": list(body.fix_ids)}


@router.post("/score/variant")
def score_variant(body: VariantIn, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from .. import gallery

    brand_or_404(body.brand, aid, _r)
    v = body.variant
    copy = v.get("ad_copy") if isinstance(v.get("ad_copy"), dict) else v
    extra = copy.get("extra") if isinstance(copy.get("extra"), dict) else {}
    lang = body.language or str(copy.get("language") or "en")[:8]
    rate_limit("score", aid)
    mem = _memory(body.brand, aid)
    text = {k: str(copy.get(k) or "")[:3000] for k in ("headline", "primary_text", "description", "cta")}
    doc_id = str(extra.get("creative_doc_id") or "")
    with metered(aid, "score") as llm:
        if doc_id and cd.get_doc(doc_id, aid):
            rec, doc = _doc(doc_id, aid, _r)
            res = engine.score_doc(doc, aid, copy=text, memory=mem, market=body.market, language=lang, router=llm,
                                   brand_name=body.brand)
            res["version"] = rec.get("version")
            engine.save_score(doc_id, aid, res)
            return {**res, "mode": "document"}
        image = None
        image_id = gallery.clean_id(extra.get("image_id"))
        if image_id and gallery.can_access(image_id, aid):
            image = gallery.load_image(image_id)
        res = engine.score_copy(text, image=image, memory=mem, market=body.market, language=lang, router=llm,
                                brand_name=body.brand)
    return {**res, "mode": "copy"}
