"""Video spots: create (async), edit, re-render and stream. See adpilot/video/pipeline.py.

* ``POST /video``                 — direct a spot (brief -> storyboard -> master prompt -> QA),
  turn the storyboard into an editable :class:`VideoDoc`, reserve its credits and queue
  the ``video.render`` job. **202** ``{..spec, video_doc_id, job_id, render_id,
  status_url, credits_reserved, quality}``; poll ``GET /jobs/{job_id}``.
  ``quality``: ``motion`` (labelled motion graphic: brand stills + text, no AI
  footage, 2 credits per 15 s) | ``draft`` | ``standard`` | ``premium`` | ``4k``.
* ``POST /videos/animate``        — "Animate a creative": one 5-10 s image-to-video shot
  from an own gallery picture (a generated creative, an upload), as a one-scene
  :class:`VideoDoc` without end card or sound; reserved and billed like any video
  (one 15 s block at the chosen quality, own fal key when the plan allows it). **202**
  ``{video_doc_id, job_id, render_id, status_url, credits_reserved, quality, byo}``.
* ``POST /videos/presenter``      — a presenter spot: a person's photo (own gallery) says a
  script, UGC-style, through a talking-avatar model on the house engines (never on a
  customer's own key) with a house voice. One-scene :class:`VideoDoc` (still + voice-over
  text), ``video.presenter`` job, billed as *standard* video per 15 s block of speech
  produced. **202** ``{video_doc_id, job_id, render_id, status_url, credits_reserved,
  seconds_estimated}``; **503** ``presenter_unavailable`` when the engine is off.
* ``GET  /videos``                — the account's video documents with their latest render.
* ``GET  /videos/{id}``           — document + latest render status.
* ``PUT  /videos/{id}``           — save an edit (scene order, trims, text, captions, music,
  voice, end card, outputs, quality). Server-owned clip fields are kept from the stored
  document; duration is recomputed. ``expected_version`` -> 409 on a concurrent edit.
* ``POST /videos/{id}/render``    — re-render: only scenes whose shot inputs changed (or
  marked ``regenerate``) are generated and billed; everything else is re-assembled free.
* ``GET  /video/catalog``         — qualities with credit prices, engines, music, voices.
* ``GET|HEAD /video/file/{id}``   — the MP4, owner account only, with HTTP Range (206/416),
  ETag / If-None-Match and streaming (iOS Safari needs byte ranges to play video).

Another account's document, render or file is always 404.
"""
from __future__ import annotations

import logging
import secrets as _rand
from typing import Literal, Optional

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from .. import creative_doc as cd
from ..video import presenter as _presenter          # registers the video.presenter job
from .deps import (check_brand_access, current_account_id, current_user, new_router, require_active_account, require_perm,
                   require_role)
from .schemas import VideoRequest

_log = logging.getLogger("adpilot.api.video")
router = new_router(tags=["video"])

QUALITIES = ("motion", "draft", "standard", "premium", "4k")
_ASPECTS = ("9:16", "1:1", "4:5", "16:9")


class AnimateCreate(BaseModel):
    """Animate a creative: a short motion clip from one of the account's own pictures."""
    brand: str = Field(min_length=1, max_length=80)
    image_id: str = Field(min_length=8, max_length=128)
    duration: int = Field(6, ge=5, le=10)
    aspect: Literal["9:16", "1:1", "4:5", "16:9"] = "9:16"
    quality: Literal["draft", "standard", "premium", "4k"] = "standard"
    engine: Optional[str] = Field(None, max_length=16)       # v1..v5 (opaque) or "" = account default
    headline: Optional[str] = Field(None, max_length=120)    # the clip's title and its on-screen text
    prompt: Optional[str] = Field(None, max_length=1000)     # extra motion direction
    # the creative's clean picture (its AI photo without the composed text): animated instead
    # of the finished creative, so the headline is drawn as live text, never baked and cropped
    background_id: Optional[str] = Field(None, max_length=128)
    text: Optional[str] = Field(None, max_length=300)        # on-screen text; default: the headline
    cta: Optional[str] = Field(None, max_length=80)          # end card button; default: the brand's
    url: Optional[str] = Field(None, max_length=2000)        # end card link; default: the brand's
    music: bool = True                                       # a bundled music bed under the clip


class PresenterCreate(BaseModel):
    """A presenter spot: one of the account's own photos — or a cast presenter — says the script."""
    brand: str = Field(min_length=1, max_length=80)
    image_id: Optional[str] = Field(None, min_length=8, max_length=128)      # an own gallery photo ...
    presenter_id: Optional[str] = Field(None, min_length=8, max_length=64)   # ... or a cast presenter
    tier: Literal["standard", "premium"] = "standard"
    script: str = Field(min_length=10, max_length=_presenter.MAX_SCRIPT)
    voice: str = Field("warm", min_length=1, max_length=32)
    aspect: Literal["9:16", "1:1", "4:5", "16:9"] = "9:16"
    headline: Optional[str] = Field(None, max_length=120)    # the spot's title
    prompt: Optional[str] = Field(None, max_length=600)      # delivery direction (tone, gestures)


class VideoCreate(VideoRequest):
    quality: Literal["motion", "draft", "standard", "premium", "4k"] = "standard"
    engine: Optional[str] = Field(None, max_length=16)       # v1..v4 (opaque) or "" = account default
    image_id: Optional[str] = Field(None, max_length=128)   # an own gallery image to animate (scene 1)
    outputs: Optional[list[Literal["9:16", "1:1", "4:5", "16:9"]]] = Field(None, max_length=4)
    voice: Optional[str] = Field(None, max_length=32)       # "" = no voice-over
    music: Optional[str] = Field(None, pattern=r"^[a-z0-9_-]{0,32}$")   # "" = none, None = auto
    render: bool = True            # False: save the directed storyboard for review, bill and render later


def _doc_or_404(doc_id: str, aid: str, user: Optional[dict]) -> dict:
    rec = cd.get_doc(doc_id, aid)
    if not rec or rec.get("kind") != "video":
        raise HTTPException(404, "unknown video")
    check_brand_access(user, rec.get("brand"), "video")
    return rec


def _public_doc(rec: dict) -> dict:
    out = {k: v for k, v in rec.items() if k != "accountId"}
    return out


def _public_failure(row: dict) -> dict:
    """``row`` (a render or a list row) with its failure as a person may see it: a raw
    Python exception, also one an older release stored, becomes the plain sentence of
    its message code (pipeline.public_error); ``errorCode`` is that code."""
    from ..video import pipeline as pl

    if not row.get("error"):
        return row
    raw = row.get("error")
    return {**row, "error": pl.public_error(raw), "errorCode": row.get("errorCode") or pl.error_code(raw)}


def _render_view(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    rec = _public_failure(rec)
    shots = rec.get("shots") or []
    return {"render_id": rec.get("id"), "status": rec.get("status"), "stage": rec.get("stage"),
            "quality": rec.get("quality"), "byo": rec.get("source") == "byo",
            "credits_reserved": rec.get("creditsReserved"), "error": rec.get("error"),
            "error_code": rec.get("errorCode"),
            "shots": [{"sid": s.get("sid"), "status": s.get("status"), "seconds": s.get("seconds")}
                      for s in shots],
            "result": rec.get("result")}


def _estimate(doc: dict, aid: str) -> dict:
    from .. import entitlements as ent
    from ..video import pipeline as pl

    q = doc.get("quality") or "standard"
    if q == "motion":
        # re-assembling a motion graphic is free; its first render bills the duration
        if (pl.get_meta(doc["id"], aid) or {}).get("renderId"):
            return {"generate_seconds": 0, "credits": 0}
        units = pl.blocks(float(doc.get("duration") or 0))
        return {"generate_seconds": 0, "credits": ent.credits_for("video", units, quality="motion") if units else 0}
    secs = sum(s["seconds"] for s in pl.shots_needed(doc, aid))
    units = pl.blocks(secs)
    return {"generate_seconds": round(secs, 2),
            "credits": ent.credits_for("video", units, quality=q) if units else 0}


def _precheck_balance(aid: str, acct: dict, quality: str, byo_plan: bool) -> None:
    """Refuse (402) before any LLM direction when the account cannot pay for even one
    15 s block of the meter this render would draw from. The reservation made after
    direction stays the authority; this only avoids directing spots nobody can render.
    Skipped when no house provider is configured (shots would fall back, unbilled) and
    when the billing store cannot be read (the reservation then answers 503)."""
    from .. import entitlements as ent
    from ..providers import video_router as vr

    try:
        if quality == "motion":
            byo = False
        else:
            byo = byo_plan and vr.byo_available(quality, acct)
            if not byo and not vr.provider_chain(quality, account=acct):
                return
        left = ent.available(aid, byo=byo)
    except Exception:
        return
    need = ent.credits_for("video", 1, quality=quality)
    if left is not None and left < need:
        what = "BYO generation allowance" if byo else "credits"
        raise ent.http_error(ent.QuotaExceeded(
            f"Not enough {what}: a {quality} video needs at least {need}, {left} left. "
            "Top up or upgrade your plan to continue."))


# --------------------------------------------------------------------------- #
# Create
# --------------------------------------------------------------------------- #
@router.post("/video", status_code=202)
def video_create(req: VideoCreate, request: Request, _p=Depends(require_perm("campaigns.manage")),
                 acct=Depends(require_active_account)):
    from .. import accounts, gallery
    from .. import entitlements as ent
    from .. import secrets as _secrets
    from ..brand.intelligence import find_target
    from ..config import load_brands
    from ..generate.video_director import direct_video
    from ..providers import video_router as vr
    from ..video import pipeline as pl
    from ..video.build import doc_from_spec
    from .app import _account_rate_limit, _request_router

    _account_rate_limit(request, "video")
    aid = acct["id"]
    from .. import clients as _clients

    b = load_brands().get(req.brand)
    if not b or not _clients.brand_allowed(getattr(request.state, "user", None), req.brand):
        raise HTTPException(404, f"unknown brand '{req.brand}'")
    plan_spec = ent.plan(ent.plan_of(aid))
    if not plan_spec["video"]:          # before any LLM work: nothing is spent on a 402
        raise ent.http_error(ent.NotEntitled(
            f"Video isn't available on the {plan_spec['name']} plan — upgrade to a paid plan "
            "to generate video spots."))
    if req.image_id and pl._owned(gallery.clean_id(req.image_id), aid) is False:
        raise HTTPException(404, "unknown image")
    engine = ""
    if req.engine:
        engine = vr.alias_of(req.engine)
        if not engine:
            raise HTTPException(400, "unknown video engine")
    _precheck_balance(aid, acct, req.quality, bool(plan_spec["byo"]))   # 402 before the LLM runs
    from .. import brand_memory as _brand_memory

    # Brand Memory leads every system prompt of the spot's direction (as in /generate)
    llm_router = _brand_memory.wrap_router(_request_router(req.llm), b.slug, aid)
    tok = _secrets.set_key_overrides(accounts.env_key_overrides(acct) if plan_spec["byo"] else {})
    try:
        spec = direct_video(b, target=find_target(b, req.focus), platform=req.platform,
                            objective=req.objective, language=req.language, user_brief=req.user_brief,
                            duration=req.duration, aspect=req.aspect, router=llm_router)
    except Exception as e:
        from ..observability import action_error

        raise action_error("video direction", e, "video_direction_failed") from None
    finally:
        _secrets.reset_key_overrides(tok)

    doc_id = "v" + _rand.token_hex(10)
    try:
        doc = doc_from_spec(spec, b, doc_id=doc_id, quality=req.quality, engine=engine,
                            outputs=req.outputs, image_id=gallery.clean_id(req.image_id) if req.image_id else None,
                            voice=(req.voice or "") if req.voice is not None else "warm", music=req.music)
    except ValidationError as e:
        _log.warning("storyboard -> video document failed: %s", e)
        raise HTTPException(400, "the storyboard could not be turned into a video")
    saved = cd.save_doc(doc, aid)
    spec["engine"] = engine or vr.alias_of(accounts.provider_for(acct, "video")) or ""
    from ..shield import provenance

    if not req.render:
        # the editable storyboard step: the document is saved for review, nothing is reserved
        # or queued until POST /videos/{id}/render; the estimate says what that will cost
        pl.save_storyboard(saved, aid)
        spec.update(video_doc_id=doc_id, doc_version=saved.get("version"), status="storyboard",
                    estimate=_estimate(saved, aid), doc=_public_doc(saved),
                    mode="motion graphic" if req.quality == "motion" else "ai video")
        spec["provenance"] = provenance.record("text", ai_generated=spec.get("source") == "llm")
        return JSONResponse(spec, status_code=200)
    try:
        out = pl.start_render(saved, aid, initial=True)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    spec.update(video_doc_id=doc_id, doc_version=saved.get("version"), job_id=out["job_id"],
                render_id=out["render_id"], status_url=f"/jobs/{out['job_id']}", status="queued",
                credits_reserved=out["credits_reserved"], quality=out["quality"], byo=out["byo"],
                shots_to_generate=out["shots_to_generate"],
                mode="motion graphic" if req.quality == "motion" else "ai video")
    # EU AI Act Art. 50(2): the script/storyboard text carries a machine-readable record;
    # the rendered MP4 is marked in the file itself (video/pipeline.py)
    spec["provenance"] = provenance.record("text", ai_generated=spec.get("source") == "llm")
    return JSONResponse(spec, status_code=202)


END_CARD_S = 2.0        # the animated creative's end card (brand, button, link)
_ANIMATE_PROMPT = ("Bring this finished advertising still to life with subtle, premium cinematic motion: "
                   "a slow push-in or gentle parallax, soft light and shadow drift, a hint of natural movement "
                   "in the scene. Keep the product, people, colours and composition exactly as in the picture. "
                   "Do not add text, words, logos or new objects.")


@router.post("/videos/animate", status_code=202)
def video_animate(req: AnimateCreate, request: Request, _p=Depends(require_perm("campaigns.manage")),
                  acct=Depends(require_active_account)):
    """Animate a creative: one image-to-video scene from the creative's clean picture (or the
    finished creative), its headline as live on-screen text, a brand end card with the
    button and the link, and a music bed — billed as one video block at the quality."""
    from .. import clients as _clients
    from .. import entitlements as ent
    from .. import gallery
    from ..config import load_brands
    from ..providers import video_router as vr
    from ..video import pipeline as pl
    from .app import _account_rate_limit

    _account_rate_limit(request, "video")
    aid = acct["id"]
    b = load_brands().get(req.brand)
    if not b or not _clients.brand_allowed(getattr(request.state, "user", None), req.brand):
        raise HTTPException(404, f"unknown brand '{req.brand}'")
    plan_spec = ent.plan(ent.plan_of(aid))
    if not plan_spec["video"]:
        raise ent.http_error(ent.NotEntitled(
            f"Video isn't available on the {plan_spec['name']} plan — upgrade to a paid plan to animate creatives."))
    image_id = gallery.clean_id(req.image_id)
    if not image_id or not pl._owned(image_id, aid):          # another account's picture is "unknown"
        raise HTTPException(404, "unknown image")
    # the clean background (no composed text) is what moves; the finished creative only
    # when there is none — then its text is in the picture already and none is drawn
    clean = gallery.clean_id(req.background_id) if req.background_id else ""
    if clean and pl._owned(clean, aid) and gallery.load_image(clean):
        image_id, drawn = clean, True
    else:
        drawn = False
    engine = ""
    if req.engine:
        engine = vr.alias_of(req.engine)
        if not engine:
            raise HTTPException(400, "unknown video engine")
    _precheck_balance(aid, acct, req.quality, bool(plan_spec["byo"]))
    prompt = _ANIMATE_PROMPT + (f" Direction: {req.prompt.strip()}" if (req.prompt or "").strip() else "")
    try:
        primary = b.primary_color
    except Exception:
        primary = "#0f172a"
    headline = (req.headline or "").strip()
    title = headline or f"{b.name} · animated creative"
    text = (req.text if req.text is not None else headline).strip() if drawn else ""
    cta = (req.cta or "").strip() or (getattr(b, "default_cta", "") or "")
    url = (req.url or "").strip()
    if not url.startswith("https://"):
        url = getattr(b, "default_landing_url", None) or getattr(b, "url", "") or ""
    end_card = {"headline": (getattr(b, "tagline", "") or b.name or "")[:200], "cta": cta[:80],
                "duration": END_CARD_S}
    if url.startswith("https://"):
        end_card["url"] = url[:2000]
    doc_id = "v" + _rand.token_hex(10)
    try:
        doc = cd.VideoDoc.model_validate({
            "kind": "video", "id": doc_id, "brand": b.slug, "title": title[:120], "aspect": req.aspect,
            "duration": float(req.duration) + END_CARD_S, "quality": req.quality, "engine": engine,
            "outputs": [req.aspect],
            "scenes": [{"sid": "s1", "duration": float(req.duration), "prompt": prompt[:4000], "text": text[:300],
                        "voiceover": "", "transition": "cut", "source": "generated", "asset_id": image_id,
                        "color": primary}],
            "captions": [],
            "audio": {"voiceover_text": "", "voice": "", "music_track": "uplift" if req.music else "",
                      "music_volume": 0.2},
            "end_card": end_card,
            "language": getattr(b, "language", None) or "en"})
    except ValidationError as e:
        _log.warning("animate -> video document failed: %s", e)
        raise HTTPException(400, "the picture could not be turned into a video")
    saved = cd.save_doc(doc, aid)
    try:
        out = pl.start_render(saved, aid, initial=True)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    return JSONResponse({"video_doc_id": doc_id, "doc_version": saved.get("version"), "job_id": out["job_id"],
                         "render_id": out["render_id"], "status_url": f"/jobs/{out['job_id']}", "status": "queued",
                         "credits_reserved": out["credits_reserved"], "quality": out["quality"], "byo": out["byo"],
                         "shots_to_generate": out["shots_to_generate"], "mode": "animated creative"},
                        status_code=202)


# --------------------------------------------------------------------------- #
# Documents
# --------------------------------------------------------------------------- #
@router.post("/videos/presenter", status_code=202)
def video_presenter(req: PresenterCreate, request: Request, _p=Depends(require_perm("campaigns.manage")),
                    acct=Depends(require_active_account)):
    """A presenter (UGC-style) spot on the house engines; see :mod:`adpilot.video.presenter`."""
    from .. import gallery
    from .. import entitlements as ent
    from ..config import load_brands
    from ..video import pipeline as pl
    from ..video import tts
    from .app import _account_rate_limit

    _account_rate_limit(request, "video")
    aid = acct["id"]
    from .. import clients as _clients

    b = load_brands().get(req.brand)
    if not b or not _clients.brand_allowed(getattr(request.state, "user", None), req.brand):
        raise HTTPException(404, f"unknown brand '{req.brand}'")
    plan_spec = ent.plan(ent.plan_of(aid))
    if not plan_spec["video"]:
        raise ent.http_error(ent.NotEntitled(
            f"Video isn't available on the {plan_spec['name']} plan — upgrade to a paid plan "
            "to generate video spots."))
    from ..video import casting as _casting

    voice = req.voice
    cast_id = None
    if req.presenter_id:
        cast = _casting.get_any(aid, req.presenter_id)         # the account's own, or a house presenter
        if not cast or (not _casting.is_house(cast) and cast.get("brand") != req.brand):
            raise HTTPException(404, "unknown presenter")
        image_id = _casting.face_of(cast)
        if not image_id or not _casting.face_ok(cast, image_id, aid):
            raise HTTPException(409, {"message": "This presenter is not ready yet.", "code": "presenter_not_ready"})
        cast_id = cast["id"]
        if "voice" not in req.model_fields_set and cast.get("voice"):
            voice = str(cast["voice"])
    else:
        image_id = gallery.clean_id(req.image_id or "")
        if not image_id or not pl._owned(image_id, aid):
            raise HTTPException(404, "unknown image")
    if voice not in {v["id"] for v in tts.VOICES if v["id"]}:
        raise HTTPException(422, "unknown voice")
    if req.tier == "premium" and not plan_spec["features"]["premium_presenter"]:
        raise ent.http_error(ent.NotEntitled(
            f"The premium presenter tier isn't included in the {plan_spec['name']} plan — upgrade to use it."))
    if not _presenter.available(req.tier):
        raise HTTPException(503, {"message": "Presenter videos are not available right now.",
                                  "code": "presenter_unavailable"})
    script = " ".join(req.script.split())
    if len(script) < 10:
        raise HTTPException(422, "the script is too short")
    try:
        left = ent.available(aid)
    except Exception:
        left = None
    quality = _presenter.quality_for(req.tier)
    need = ent.credits_for("video", 1, quality=quality)
    if left is not None and left < need:
        raise ent.http_error(ent.QuotaExceeded(
            f"Not enough credits: a presenter spot needs at least {need}, {left} left. "
            "Top up or upgrade your plan to continue."))
    seconds = _presenter.estimate_seconds(script)
    title = (req.headline or "").strip() or f"{getattr(b, 'name', None) or req.brand} — presenter"
    doc_id = "v" + _rand.token_hex(10)
    try:
        doc = cd.VideoDoc(
            id=doc_id, brand=req.brand, title=title[:120], aspect=req.aspect, duration=float(seconds),
            quality=quality, engine="", language=(getattr(b, "language", None) or "en"),
            outputs=[req.aspect], end_card=None,
            scenes=[cd.Scene(sid="s1", duration=float(seconds), prompt=(req.prompt or "")[:600],
                             source="image", asset_id=image_id, transition="cut")],
            audio=cd.Audio(voiceover_text=script, voice=voice, music_track=""))
    except ValidationError as e:
        _log.warning("presenter -> video document failed: %s", e)
        raise HTTPException(400, "the presenter spot could not be set up")
    saved = cd.save_doc(doc, aid)
    try:
        out = _presenter.start(saved, aid, image_id=image_id, script=script, voice=voice,
                               prompt=req.prompt or "", tier=req.tier, cast_id=cast_id)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    return JSONResponse({"video_doc_id": doc_id, "doc_version": saved.get("version"), "job_id": out["job_id"],
                         "render_id": out["render_id"], "status_url": f"/jobs/{out['job_id']}",
                         "status": "queued", "credits_reserved": out["credits_reserved"],
                         "quality": out["quality"], "tier": req.tier, "presenter_id": cast_id, "byo": False,
                         "seconds_estimated": out["seconds_estimated"], "mode": "presenter"}, status_code=202)


@router.get("/videos")
def videos_list(limit: int = 50, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..store import get_store
    from ..video import pipeline as pl

    from .. import clients as _clients

    rows = get_store().list_records(pl.META, aid, limit=max(1, min(200, int(limit))))
    allowed = _clients.allowed_brands(_r)          # agency: a member limited to some clients
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
    for r in rows:
        # a render whose job died (runner lost on its last attempt, wait budget spent)
        # is settled here too: reservation released, row shown as failed, not "rendering"
        if r.get("status") == "rendering" and r.get("renderId"):
            rr = pl.reconcile(r["renderId"], aid)
            if rr and rr.get("status") == "failed":
                r.update(status="failed", error=rr.get("error"), errorCode=rr.get("errorCode"))
    rows = [_public_failure(r) for r in rows]
    rows.sort(key=lambda r: float(r.get("updatedAt") or 0), reverse=True)
    keep = ("docId", "title", "brand", "quality", "aspect", "status", "posterUrl", "videoId",
            "outputs", "error", "errorCode", "jobId", "renderId", "renderedAt", "updatedAt")
    return {"videos": [{k: r.get(k) for k in keep} for r in rows]}


@router.delete("/videos/{doc_id}")
def video_delete(doc_id: str, _p=Depends(require_perm("campaigns.manage")), _r=Depends(current_user),
                 aid=Depends(current_account_id)):
    """Erase a video: the document and its versions, the list row and the rendered file
    and poster (every aspect's). A video that is still rendering cannot go: its job would
    write the row again. 404 for another tenant's video, exactly like GET."""
    from .. import gallery
    from ..store import get_store
    from ..video import pipeline as pl

    rec = _doc_or_404(doc_id, aid, _r)
    meta = pl.get_meta(doc_id, aid) or {}
    if meta.get("status") == "rendering" and meta.get("renderId"):
        rr = pl.reconcile(meta["renderId"], aid)        # a dead job is settled, not "rendering"
        if not rr or rr.get("status") not in ("failed", "ready"):
            raise HTTPException(409, "this video is still rendering; delete it when it has finished")
    media = [meta.get("videoId")]
    for out in (meta.get("outputs") or {}).values():
        if isinstance(out, dict):
            media += [out.get("video_id"), out.get("poster_id")]
    poster = str(meta.get("posterUrl") or "")
    if poster.startswith("/gallery/"):
        media.append(poster.rsplit("/", 1)[-1].split(".")[0])
    blobs = gallery.erase_media([m for m in media if m], aid)
    s = get_store()
    versions = 0
    for v in s.list_records(cd.VERSIONS, aid, where={"docId": doc_id}, limit=500):
        try:
            if s.delete_record(cd.VERSIONS, v.get("id") or f"{doc_id}.v{v.get('version')}", aid):
                versions += 1
        except Exception:
            pass
    for coll in (cd.SEQ, pl.META):
        try:
            s.delete_record(coll, doc_id, aid)
        except Exception:
            pass
    s.delete_record(cd.DOCS, doc_id, aid)
    _log.info("video %s deleted by account %s (%d versions, %d blobs)", doc_id, aid, versions, blobs)
    return {"deleted": True, "id": doc_id, "versions": versions, "media": blobs, "brand": rec.get("brand")}


@router.get("/videos/{doc_id}")
def video_get(doc_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..video import pipeline as pl

    rec = _doc_or_404(doc_id, aid, _r)
    meta = pl.get_meta(doc_id, aid) or {}
    render = pl.reconcile(meta["renderId"], aid) if meta.get("renderId") else None
    meta = _public_failure({k: v for k, v in meta.items() if k != "accountId"})
    return {"doc": _public_doc(rec), "meta": meta, "render": _render_view(render), "estimate": _estimate(rec, aid)}


def _normalise(body: dict, stored: dict) -> dict:
    """Editor input -> a document the server will store: server-owned clip fields come
    from the stored document (by scene id), new scenes get ids, the duration is the
    scenes plus the end card, captions are clipped to it."""
    data = dict(body or {})
    for k in ("accountId", "version", "parent_id", "updatedAt"):
        data.pop(k, None)
    data["id"], data["kind"] = stored["id"], "video"
    data.setdefault("brand", stored.get("brand") or "")
    prev = {s.get("sid"): s for s in stored.get("scenes") or [] if s.get("sid")}
    scenes, seen = [], set()
    for sc in list(data.get("scenes") or [])[: cd.MAX_SCENES]:
        if not isinstance(sc, dict):
            raise HTTPException(422, "a scene must be an object")
        sc = dict(sc)
        sid = sc.get("sid")
        if not isinstance(sid, str) or sid in seen or not sid:
            sid = "s" + _rand.token_hex(4)
        seen.add(sid)
        sc["sid"] = sid
        old = prev.get(sid) or {}
        for f in ("clip_id", "clip_hash", "clip_duration"):
            sc[f] = old.get(f)
        sc["clip_engine"] = old.get("clip_engine") or ""
        scenes.append(sc)
    data["scenes"] = scenes
    try:
        total = sum(float(s.get("duration") or 3.0) for s in scenes)
        ec = data.get("end_card")
        if isinstance(ec, dict):
            total += float(ec.get("duration") if ec.get("duration") is not None else 2.0)
    except (TypeError, ValueError):
        raise HTTPException(422, "scene and end card durations must be numbers")
    data["duration"] = round(max(0.5, total), 2)
    caps = []
    for c in list(data.get("captions") or []):
        if not isinstance(c, dict):
            continue
        try:
            s, e = float(c.get("start") or 0), float(c.get("end") or 0)
        except (TypeError, ValueError):
            continue
        e = min(e, data["duration"])
        if e > s >= 0:
            caps.append({**c, "start": s, "end": e})
    data["captions"] = caps
    return data


@router.put("/videos/{doc_id}")
def video_put(doc_id: str, body: dict = Body(...), expected_version: Optional[int] = None,
              _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from ..providers import video_router as vr

    stored = _doc_or_404(doc_id, aid, _r)
    data = _normalise(body, stored)
    check_brand_access(_r, data.get("brand"), "video")
    if data.get("engine"):
        data["engine"] = vr.alias_of(data["engine"])
    try:
        doc = cd.parse_doc(data)
    except ValidationError as e:
        raise HTTPException(422, [{"loc": err["loc"], "msg": err["msg"]} for err in e.errors()[:20]])
    try:
        saved = cd.save_doc(doc, aid, expected_version=expected_version)
    except cd.VersionConflict as e:
        raise HTTPException(409, {"detail": "the video changed since you opened it",
                                  "current_version": e.current})
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"doc": _public_doc(saved), "estimate": _estimate(saved, aid)}


@router.post("/videos/{doc_id}/render", status_code=202)
def video_render(doc_id: str, request: Request, _p=Depends(require_perm("campaigns.manage")),
                 acct=Depends(require_active_account)):
    from .. import entitlements as ent
    from .. import jobs
    from ..video import pipeline as pl
    from .app import _account_rate_limit

    aid = acct["id"]
    rec = _doc_or_404(doc_id, aid, _p)
    _account_rate_limit(request, "video")        # free re-assemblies still cost CPU
    meta = pl.get_meta(doc_id, aid) or {}
    if meta.get("jobId"):
        job = jobs.get(meta["jobId"], aid)
        if job and job.get("status") in ("queued", "running"):
            raise HTTPException(409, {"detail": "this video is already rendering", "job_id": job["id"]})
    try:
        # a storyboard that was never rendered is billed as a first render (motion blocks included)
        out = pl.start_render(rec, aid, initial=not meta.get("renderId"))
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    return JSONResponse({**out, "video_doc_id": doc_id, "status_url": f"/jobs/{out['job_id']}",
                         "status": "queued"}, status_code=202)


@router.get("/videos/{doc_id}/render")
def video_render_status(doc_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..video import pipeline as pl

    _doc_or_404(doc_id, aid, _r)
    meta = pl.get_meta(doc_id, aid) or {}
    if not meta.get("renderId"):
        raise HTTPException(404, "this video has not been rendered")
    return {"job_id": meta.get("jobId"), "render": _render_view(pl.reconcile(meta["renderId"], aid))}


# --------------------------------------------------------------------------- #
# Catalog + file
# --------------------------------------------------------------------------- #
@router.get("/video/catalog")
def video_catalog(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import accounts
    from .. import entitlements as ent
    from ..providers import video_router as vr
    from ..video import music, tts

    from .. import billing

    acct = accounts.get_or_create(aid)
    p = ent.plan(ent.plan_of(aid))
    qualities = []
    for q in QUALITIES:
        engines = [] if q == "motion" else [vr.alias_of(x.name) for x in vr.provider_chain(q, account=acct)]
        byo_chain = [] if q == "motion" or not p["byo"] else vr.provider_chain(q, account=acct, source="byo")
        byo = [vr.alias_of(x.name) for x in byo_chain]
        credits = ent.credits_for("video", 1, quality=q)
        # Cost comparison: what 15 s costs in credits (and their EUR value) on AdPilot's
        # engines, and the vendor's list price for the same 15 s on the account's own
        # key. House USD costs stay server-side. ``runs_on`` mirrors start_render: an
        # account with its own video key renders there, never on the house keys.
        qualities.append({"id": q, "credits_per_15s": credits,
                          "eur_per_15s": round(billing.credits_to_eur(credits), 2),
                          "byo_usd_per_15s": round(byo_chain[0].cost_usd(15, q), 2) if byo_chain else None,
                          "runs_on": "byo" if byo_chain else "house",
                          "label": "motion graphic" if q == "motion" else q,
                          "engines": engines, "byo_engines": byo,
                          "available": q == "motion" or bool(engines or byo)})
    from ..video import casting as _casting

    pr_credits = ent.credits_for("video", 1, quality=_presenter.QUALITY)
    prem_credits = ent.credits_for("video", 1, quality=_presenter.quality_for("premium"))
    feats = p["features"]
    return {"video_in_plan": bool(p["video"]), "qualities": qualities, "music": music.catalog(),
            "voices": tts.VOICES,
            # presenter spots run on the house engines only (credits), never on an own key
            "presenter": {"available": _presenter.available(), "credits_per_15s": pr_credits,
                          "eur_per_15s": round(billing.credits_to_eur(pr_credits), 2),
                          "words_per_second": _presenter.WORDS_PER_S, "max_script_chars": _presenter.MAX_SCRIPT,
                          "min_seconds": _presenter.MIN_S, "max_seconds": _presenter.MAX_S,
                          # the premium tier (plan feature + a premium engine) and casting
                          "premium_in_plan": bool(feats["premium_presenter"]),
                          "premium_available": bool(feats["premium_presenter"]) and _presenter.available("premium"),
                          "premium_credits_per_15s": prem_credits,
                          "cast_available": _casting.available(), "cast_credits": _casting.fee(),
                          "cast_limit_per_brand": int(feats["presenters"])},
            "voiceover_available": tts.available("house") or (p["byo"] and tts.available("byo", acct)),
            "byo_video_key": any(q["byo_engines"] for q in qualities),
            "byo_remaining": ent.available(aid, byo=True) if p["byo"] else 0,
            "credits_remaining": ent.available(aid),
            "aspects": list(_ASPECTS)}


@router.get("/video/file/{video_id}")
@router.head("/video/file/{video_id}", include_in_schema=False)   # same operation; one schema entry
def video_file(video_id: str, request: Request, user=Depends(current_user),
               _r=Depends(require_role("viewer"))):
    """The MP4 to its owner account (or the platform admin) only; Range-capable."""
    from .. import gallery
    from ..auth import is_platform_admin
    from ..video import serve

    vid = gallery.clean_id(video_id)
    if not vid or not gallery.can_access(vid, current_account_id(user), platform_admin=is_platform_admin(user)):
        raise HTTPException(404, "video not found")
    return serve.response(request, vid)
