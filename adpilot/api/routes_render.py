"""Linked creatives: one concept, every placement (adpilot/render/).

* ``GET  /render/placements``              — placement catalogue (sizes, safe zones),
  font families and renderer capabilities (viewer+).
* ``GET  /creatives/concepts/{concept_id}`` — the concept: post copy, QA verdict and its
  linked documents (viewer+).
* ``POST /creatives/{concept_id}/apply``    — apply ONE edit to ALL linked placements
  (editor+). Body::

      {"layers": {"headline": {"text": "New hook", "color": "#ffffff"},
                  "cta": {"text": "Book now", "background": "#0f766e"}},
       "copy": {"primary_text": "...", "hashtags": ["#x"]},
       "expected_versions": {"<doc id>": 3},          # optional, 409 on a stale doc
       "render": true}

  Every linked document is laid out again (auto-fit, safe zones) — layers the user
  placed by hand (``auto_layout=false``) and user-added layers keep their geometry —
  saved as a new version, and re-rendered. The compliance gate runs again on the
  edited copy; a blocked edit is saved but flagged (``qa.verdict == "block"``).

Another account's concept or document is always 404.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .. import creative_doc as cd
from .deps import check_brand_access, current_account_id, new_router, require_role

router = new_router(tags=["creatives"])

_COLOR = r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"
EDITABLE_ROLES = {"kicker", "headline", "subhead", "cta", "domain", "wordmark", "logo", "scrim", "wash",
                  "bg_gradient", "glow", "badge", "highlight"}


class LayerEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Optional[str] = Field(None, max_length=1000)
    color: Optional[str] = Field(None, pattern=_COLOR)
    background: Optional[str] = Field(None, pattern=_COLOR)
    fill: Optional[str] = Field(None, pattern=_COLOR)
    fill_end: Optional[str] = Field(None, pattern=_COLOR)
    opacity: Optional[float] = Field(None, ge=0.0, le=1.0)
    font_family: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9 _-]{1,64}$")
    font_weight: Optional[int] = Field(None, ge=100, le=900)
    letter_case: Optional[Literal["none", "upper"]] = None
    plate: Optional[Literal["auto", "none", "light", "dark"]] = None


class CopyEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: Optional[str] = Field(None, max_length=300)
    primary_text: Optional[str] = Field(None, max_length=3000)
    description: Optional[str] = Field(None, max_length=500)
    cta: Optional[str] = Field(None, max_length=80)
    hashtags: Optional[list[str]] = Field(None, max_length=30)

    @field_validator("hashtags")
    @classmethod
    def _tags(cls, v):
        if v is None:
            return v
        if any(len(str(t)) > 80 for t in v):
            raise ValueError("hashtag too long")
        return [str(t).strip() for t in v if str(t).strip()]


class ApplyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    layers: dict[str, LayerEdit] = Field(default_factory=dict)
    copy_: Optional[CopyEdit] = Field(None, alias="copy")
    expected_versions: dict[str, int] = Field(default_factory=dict)
    render: bool = True

    @field_validator("layers")
    @classmethod
    def _roles(cls, v):
        bad = [k for k in v if k not in EDITABLE_ROLES]
        if bad:
            raise ValueError("unknown role(s): " + ", ".join(sorted(bad)[:5]))
        return v


def _concept(concept_id: str, aid: str) -> dict:
    import re

    from ..render.pipeline import CONCEPTS
    from ..store import get_store

    if not re.match(r"^[A-Za-z0-9_-]{1,64}$", concept_id or ""):
        raise HTTPException(404, "unknown concept")
    rec = get_store().get_record(CONCEPTS, concept_id, aid)
    if not rec:
        raise HTTPException(404, "unknown concept")
    return rec


def _rate_limit(aid: str) -> None:
    """Each apply re-renders every linked placement: bound it per account."""
    import os

    from .. import ratelimit

    try:
        limit = max(1, int(os.environ.get("ADPILOT_RATE_APPLY_PER_MIN", "") or 20))
    except ValueError:
        limit = 20
    if not ratelimit.allow(f"apply:{aid}", limit):
        raise HTTPException(429, "too many edits for this account — try again in a minute")


@router.get("/render/placements")
def render_placements(_r=Depends(require_role("viewer"))):
    from ..render import engine, placements

    return {"placements": [p.as_dict() for p in placements.PLACEMENTS.values()],
            "capabilities": engine.capabilities()}


@router.get("/creatives/concepts/{concept_id}")
def concept_get(concept_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rec = _concept(concept_id, aid)
    check_brand_access(_r, rec.get("brand"), "concept")
    docs = []
    for d in rec.get("docs") or []:
        doc = cd.get_doc(d.get("id", ""), aid)
        if doc:
            docs.append({"id": doc["id"], "placement": doc.get("placement"), "width": doc.get("width"),
                         "height": doc.get("height"), "version": doc.get("version")})
    return {**rec, "docs": docs}


def _gate(rec: dict, overlay: dict, copy: dict, aid: str) -> Optional[dict]:
    """Re-run the compliance gate on the edited copy (None if the brand is gone)."""
    try:
        from ..config import load_brands
        from ..generate.compliance import gate
        from ..models import AdCopy, Platform

        brand = load_brands(account_id=aid).get(rec.get("brand") or "")
        if not brand:
            return None
        ad = AdCopy(platform=Platform(rec.get("platform") or "meta"), headline=copy.get("headline") or "",
                    primary_text=copy.get("primary_text") or "", description=copy.get("description") or None,
                    cta=copy.get("cta") or "Learn more", language=rec.get("language") or "en",
                    extra={"overlay_lines": overlay})
        return gate(brand, ad, objective=rec.get("objective") or None, link=rec.get("link") or None,
                    language=rec.get("language") or None)
    except Exception:
        return None


@router.post("/creatives/{concept_id}/apply")
def concept_apply(concept_id: str, body: dict = Body(...), _r=Depends(require_role("editor")),
                  aid=Depends(current_account_id)):
    from .. import gallery
    from ..render.layout import relayout
    from ..render.pipeline import CONCEPTS
    from ..store import get_store

    _rate_limit(aid)
    try:
        req = ApplyBody.model_validate(body or {})
    except ValidationError as e:
        raise HTTPException(422, [{"loc": err["loc"], "msg": err["msg"]} for err in e.errors()[:20]])
    rec = _concept(concept_id, aid)
    check_brand_access(_r, rec.get("brand"), "concept")
    recs = [cd.get_doc(d.get("id", ""), aid) for d in rec.get("docs") or []]
    recs = [r for r in recs if r]
    for r in recs:
        check_brand_access(_r, r.get("brand"), "concept")
    if not recs:
        raise HTTPException(404, "the concept has no documents")
    stale = {r["id"]: r.get("version") for r in recs
             if r["id"] in req.expected_versions and int(req.expected_versions[r["id"]]) != int(r.get("version") or 0)}
    if stale:
        raise HTTPException(409, {"detail": "a placement changed since you opened it", "current_versions": stale})
    edits = {role: e.model_dump(exclude_none=True) for role, e in req.layers.items()}

    # lay out every placement first (nothing saved if any edit is invalid)
    planned = []
    for r in recs:
        try:
            new = relayout(cd.parse_doc(r), edits)
            planned.append((r, cd.parse_doc(new.model_dump(mode="json"))))
        except ValidationError as e:
            raise HTTPException(422, [{"loc": err["loc"], "msg": err["msg"]} for err in e.errors()[:20]])
    out = []
    for r, doc in planned:
        try:
            saved = cd.save_doc(doc, aid, expected_version=int(r.get("version") or 0))
        except cd.VersionConflict as e:
            raise HTTPException(409, {"detail": "a placement changed while saving", "doc": r["id"],
                                      "current_version": e.current, "saved": [o["id"] for o in out]})
        item = {"id": saved["id"], "placement": saved.get("placement"), "width": saved.get("width"),
                "height": saved.get("height"), "version": saved.get("version")}
        if req.render:
            res = cd.render(cd.parse_doc(saved), aid)
            stored = gallery.save(res.png, account_id=aid)
            item.update(image_id=stored[0] if stored else None, url=stored[1] if stored else None,
                        warnings=res.warnings)
        out.append(item)

    # post copy + overlay -> gate -> concept record
    first = cd.parse_doc(planned[0][1].model_dump(mode="json"))
    overlay = {la.role: la.text for la in first.layers if la.role in ("kicker", "headline", "subhead")}
    copy = dict(rec.get("copy") or {})
    if req.copy_:
        copy.update(req.copy_.model_dump(exclude_none=True))
    cta_layer = next((la for la in first.layers if la.role == "cta"), None)
    if "cta" in edits and edits["cta"].get("text") and not (req.copy_ and req.copy_.cta):
        copy["cta"] = cta_layer.text if cta_layer else copy.get("cta")
    qa = _gate(rec, overlay, copy, aid)
    upd = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    latest = {o["id"]: o for o in out}
    docs = []
    for d in rec.get("docs") or []:
        d = dict(d)
        o = latest.get(d.get("id"))
        if o:
            d["version"] = o["version"]
            if o.get("url"):                       # the newest render of this placement
                d["image_id"], d["image_url"] = o.get("image_id"), o["url"]
        docs.append(d)
    upd["docs"] = docs
    upd.update(copy=copy, overlay=overlay,
               qa={"verdict": qa["verdict"], "blocks": qa["blocks"], "issues": qa["issues"]} if qa else None)
    get_store().put_record(CONCEPTS, concept_id, upd, aid)
    return {"concept_id": concept_id, "docs": out, "copy": copy, "overlay": overlay, "qa": upd["qa"]}
