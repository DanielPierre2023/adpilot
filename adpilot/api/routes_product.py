"""Product photo studio: one product photo -> packshots and lifestyle scenes.

* ``POST /product-studio/shots``   — from an own gallery picture (uploaded through
  ``POST /media/upload`` first) make 1-4 scenes: preset ids (``packshot``, ``lifestyle``,
  ``outdoor``, ``flatlay``, ``luxury``, ``seasonal``) or free text. Each scene is a
  Product Lock image (``generate/product_lock.lock``): the real product pixels on a
  generated scene (``composite``) or an image-edit model rendering the scene around the
  product (``edit``, checked for drift). Metered as images: the units the run may need
  are reserved before anything is queued (1 per scene, 2 per ``edit`` scene because a
  rejected edit falls back to a generated scene), committed for the AI images actually
  made, released otherwise. On a plan with own keys and an OpenAI / Gemini key stored,
  the run uses ONLY the account's keys (no house provider, no paid cut-out) and draws
  from the own-key allowance. Runs as the ``product.shots`` job. **202**
  ``{run_id, job_id, status_url, credits_reserved, byo, scenes}`` — editor+, active.
* ``GET  /product-studio/runs``    — this account's recent runs with their pictures, the
  scene presets and ``credits_per_image`` per quality (the studio's cost note) — viewer+.
  Agency members limited to some clients see only those clients' runs, and must name
  one of those brands to start a run.
  A run whose single-attempt job failed without finishing (its runner died) is
  reconciled on read: the reservation is released and the run reads failed. An atomic
  settle claim lets exactly one of commit / release happen per run.

EU AI Act Art. 50(2): a picture whose scene an AI engine made is stored with the IPTC
``compositeSynthetic`` digital source type in its XMP (as ``/intel/product-lock`` does),
and every picture in a run carries a ``provenance`` record; the brand-colour studio
fallback (nothing generated) is neither marked nor claimed as AI.

Pictures land in the gallery (owner = the account). Another account's picture or run
is always 404. Tenants never see provider names: engines appear as ``i1..i5``.
"""
from __future__ import annotations

import logging
import re
import secrets as _rand
import time
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .. import jobs
from .deps import current_account_id, new_router, require_active_account, require_role

_log = logging.getLogger("adpilot.api.product")
router = new_router(tags=["product-studio"])

JOB_KIND = "product.shots"
RUNS = "product_runs"
MAX_SCENES = 4

SCENES: dict[str, str] = {
    "packshot": "A clean studio packshot on a seamless light backdrop, soft diffused lighting, a gentle "
                "floor reflection, catalogue quality.",
    "lifestyle": "In everyday use at home, natural daylight through a window, warm and authentic lifestyle "
                 "photograph with shallow depth of field.",
    "outdoor": "Outdoors in a natural setting at golden hour, airy and fresh, soft sunlight.",
    "flatlay": "A styled flat lay photographed from above on a textured surface with a few tasteful props.",
    "luxury": "A dark, moody premium setting with dramatic rim light, rich textures and deep shadows.",
    "seasonal": "A festive seasonal setting with warm string lights and soft bokeh in the background.",
}
SIZES = {"4:5": (1024, 1280), "1:1": (1024, 1024), "9:16": (1024, 1792), "16:9": (1792, 1024)}
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ShotsRequest(BaseModel):
    brand: Optional[str] = Field(None, max_length=64)
    image_id: str = Field(min_length=8, max_length=128)
    scenes: list[str] = Field(min_length=1, max_length=MAX_SCENES)
    mode: Literal["composite", "edit"] = "composite"
    quality: Literal["low", "medium", "high"] = "medium"
    aspect: Literal["4:5", "1:1", "9:16", "16:9"] = "4:5"

    @field_validator("scenes")
    @classmethod
    def _scenes_ok(cls, v):
        out = []
        for s in v:
            s = _CTRL.sub("", re.sub(r"\s+", " ", str(s or ""))).strip()
            if s in SCENES:
                out.append(s)
            elif 3 <= len(s) <= 300:
                out.append(s)
            else:
                raise ValueError("each scene is a preset id or 3-300 characters of text")
        return out


def _store():
    from ..store import get_store

    return get_store()


def _scene_prompt(scene: str) -> str:
    return SCENES.get(scene, scene)


def _byo_adapters(acct: dict) -> Optional[dict]:
    """Adapters built from the account's OWN picture keys only (OpenAI, Gemini), or
    None when the plan has no own-key support or no such key is stored."""
    from .. import accounts
    from .. import entitlements as ent
    from ..providers import router as R

    if not ent.plan((acct or {}).get("plan"))["byo"]:
        return None
    out = {}
    for provider, name in (("openai", "openai"), ("gemini", "google")):
        key = accounts.key_for(acct, name)
        if key:
            out[provider] = (lambda k=key, p=provider: R.ADAPTERS[p](k))
    return out or None


def _image_provenance(r: dict, created=None) -> dict:
    """The Art. 50(2) record of one product-studio picture: a composite with a generated
    scene (``compositeSynthetic``, also embedded in the PNG) when an AI engine made the
    scene, else not AI-generated (the brand-colour studio fallback). Runs stored before
    the marking existed have no ``ai`` flag: their record is derived from the engine and
    does not claim an embedded marking."""
    from ..shield import provenance

    when = datetime.fromtimestamp(float(created), timezone.utc) if isinstance(created, (int, float)) else None
    if "ai" in r:
        if r["ai"]:
            return provenance.media_record("image", source="compositeSynthetic", created=when)
        return provenance.record("image", ai_generated=False, created=when)
    return provenance.record("image", ai_generated=bool(r.get("provider")), source="compositeSynthetic",
                             created=when)


def _public_result(rec: dict) -> dict:
    from ..providers import router as R

    imgs = []
    for r in rec.get("results") or []:
        img = {"scene": r.get("scene"), "image_id": r.get("imageId"), "url": r.get("url"),
               "mode": r.get("mode"), "engine": R.alias_of(r.get("provider")) if r.get("provider") else "",
               "fidelity": (r.get("fidelity") or {}).get("verdict", ""), "flags": r.get("flags") or [],
               "error": r.get("error") or ""}
        if r.get("imageId"):
            img["provenance"] = _image_provenance(r, rec.get("createdAt"))
        imgs.append(img)
    return {"run_id": rec.get("id"), "status": rec.get("status"), "scenes": rec.get("scenes") or [],
            "mode": rec.get("mode"), "quality": rec.get("quality"), "aspect": rec.get("aspect"),
            "byo": bool(rec.get("byo")), "credits_reserved": rec.get("creditsReserved"),
            "credits_used": rec.get("creditsUsed"), "images": imgs, "error": rec.get("error"),
            "job_id": rec.get("jobId"), "source_image_id": rec.get("imageId"),
            "createdAt": rec.get("createdAt"), "updatedAt": rec.get("updatedAt")}


@router.post("/product-studio/shots", status_code=202)
def product_shots(req: ShotsRequest, request: Request, _r=Depends(require_role("editor")),
                  acct=Depends(require_active_account)):
    from .. import entitlements as ent
    from .. import gallery
    from ..providers import router as R
    from ..usage import NOMINAL_IMAGE_COST, budget_images
    from .routes_intel import _brand, _limit

    from .. import clients as _clients

    aid = acct["id"]
    _limit("generate", aid, "ADPILOT_RATE_GENERATE_PER_MIN", 10)
    if req.brand:
        _brand(req.brand, aid, _r)                    # 404 for a brand this user may not use
    elif _clients.allowed_brands(_r) is not None:     # agency: a member limited to some clients
        raise HTTPException(422, "choose one of your clients' brands for this run")
    mid = gallery.clean_id(req.image_id)
    if not mid or not gallery.can_access(mid, aid) or not gallery.load_image(mid):
        raise HTTPException(404, "unknown image")
    byo_adapters = _byo_adapters(acct)
    byo = byo_adapters is not None
    task = "edit" if req.mode == "edit" else "photoreal"
    per_scene = 2 if req.mode == "edit" else 1
    units = per_scene * len(req.scenes)
    if not byo:
        if not R.available(task, need_reference=(task == "edit")) and not R.available("photoreal"):
            raise HTTPException(503, "no image engine is configured — try again later")
        per_image = max(R.estimate(task, req.quality)["usd"], R.estimate("photoreal", req.quality)["usd"]) \
            or NOMINAL_IMAGE_COST
        try:
            fit = min(budget_images(units, per_image), ent.house_budget_units(aid, units, per_image))
        except Exception:
            raise HTTPException(503, "the billing store is unavailable — try again shortly")
        if fit < units:
            raise ent.http_error(ent.QuotaExceeded(
                "The monthly image spend cap is reached — try again next period."))
    try:
        res = ent.reserve(aid, "image", units, byo=byo, quality=R.CREDIT_TIER[req.quality],
                          meta={"route": "product-studio", "brand": req.brand or "", "scenes": len(req.scenes)})
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    w, h = SIZES[req.aspect]
    rid = "p" + _rand.token_hex(10)
    rec = {"imageId": mid, "brand": req.brand or "", "scenes": list(req.scenes), "mode": req.mode,
           "quality": req.quality, "aspect": req.aspect, "width": w, "height": h, "byo": byo,
           "reservationId": res.id, "unitsReserved": res.units, "creditsReserved": res.credits,
           "status": "queued", "results": [], "error": None, "createdAt": time.time()}
    try:
        _store().put_record(RUNS, rid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"run_id": rid}, aid, max_attempts=1, idempotency_key=f"product:{rid}")
    except Exception:
        ent.release(res, note="product shots could not be queued")
        raise
    rec["jobId"] = job["id"]
    _store().put_record(RUNS, rid, rec, aid)
    return JSONResponse({"run_id": rid, "job_id": job["id"], "status_url": f"/jobs/{job['id']}",
                         "credits_reserved": res.credits, "byo": byo, "scenes": list(req.scenes),
                         "status": "queued"}, status_code=202)


@router.get("/product-studio/runs")
def product_runs(limit: int = 20, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import clients as _clients

    rows = _store().list_records(RUNS, aid, limit=max(1, min(100, int(limit))))
    allowed = _clients.allowed_brands(_r)          # agency: a member limited to some clients
    if allowed is not None:
        rows = [r for r in rows if r.get("brand") in allowed]
    rows.sort(key=lambda r: float(r.get("createdAt") or 0), reverse=True)
    rows = [reconcile(r, aid) for r in rows]
    return {"runs": [_public_result(r) for r in rows], "presets": list(SCENES),
            "credits_per_image": _credits_per_image()}


def _credits_per_image() -> dict:
    """Credits one picture of each quality reserves (``high`` is the premium tier)."""
    from .. import entitlements as ent
    from ..providers import router as R

    return {q: ent.credits_for("image", 1, quality=R.CREDIT_TIER[q]) for q in ("low", "medium", "high")}


# --------------------------------------------------------------------------- #
# settlement: exactly one of {commit, release} per run
# --------------------------------------------------------------------------- #
def _claim_settlement(rid: str, aid: str) -> Optional[bool]:
    """Exactly one caller may settle a run's reservation, even when the job and a status
    read (reconcile) race. An atomic counter decides: True = this caller settles; False =
    already settled; None = the store is unreachable (settle nothing now)."""
    try:
        return int(_store().add_counter(RUNS, rid, "settled", 1, aid)) == 1
    except Exception as e:
        _log.error("settlement claim for product run %s failed: %s", rid, e)
        return None


def _fail_run(rid: str, aid: str, error: str, rec: Optional[dict] = None, *,
              note: str = "product shots failed") -> Optional[dict]:
    """Release the run's reservation (once) and mark it failed. Pictures already stored
    stay listed; nothing is billed for a run that did not finish."""
    from .. import entitlements as ent

    try:
        rec = _store().get_record(RUNS, rid, aid) or rec
    except Exception:
        pass
    if not rec or rec.get("status") == "succeeded":
        return rec
    claim = _claim_settlement(rid, aid)
    if claim is None:
        return rec
    if claim:
        try:
            res = ent.get_reservation(aid, rec.get("reservationId") or "")
            if res:
                ent.release(res, note=note)
        except Exception as e:
            _log.error("releasing the reservation of product run %s failed: %s", rid, e)
    rec = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    rec.update(status="failed", error=str(error)[:300], creditsUsed=0 if claim else rec.get("creditsUsed"))
    try:
        _store().put_record(RUNS, rid, rec, aid)
    except Exception as e:
        _log.error("product run %s could not be marked failed: %s", rid, e)
    return {**rec, "id": rid}


def reconcile(rec: dict, aid: str) -> dict:
    """A run whose job ended as failed without the handler finishing (the runner died
    mid-run; the job has a single attempt) releases its reservation and reads failed."""
    if not rec or rec.get("status") in ("succeeded", "failed") or not rec.get("jobId"):
        return rec
    job = jobs.get(rec["jobId"], aid)
    if job and job.get("status") == "failed":
        return _fail_run(rec["id"], aid, "the run stopped before it finished", rec,
                         note="product shots stopped") or rec
    return rec


# --------------------------------------------------------------------------- #
# the job
# --------------------------------------------------------------------------- #
@jobs.register(JOB_KIND)
def run_shots(ctx: jobs.JobContext) -> dict:
    aid = ctx.account_id
    rid = str((ctx.payload or {}).get("run_id") or "")
    rec = _store().get_record(RUNS, rid, aid) if re.fullmatch(r"p[0-9a-f]{20}", rid) else None
    if not rec:
        raise jobs.PermanentError("unknown product run")
    if rec.get("status") in ("succeeded", "failed"):
        return _public_result(rec)
    try:
        return _run(ctx, rec, rid, aid)
    except jobs.PermanentError as e:
        _fail_run(rid, aid, str(e), rec)
        raise
    except Exception as e:                     # one attempt only: never leave the credits held
        _log.warning("product run %s failed: %s", rid, type(e).__name__)
        _fail_run(rid, aid, f"the run failed ({type(e).__name__})", rec)
        raise jobs.PermanentError(f"the run failed ({type(e).__name__})") from None


def _run(ctx: jobs.JobContext, rec: dict, rid: str, aid: str) -> dict:
    from .. import accounts, gallery
    from .. import entitlements as ent
    from ..generate.product_lock import lock
    from ..providers import router as R
    from .routes_intel import _add_platform_usage, _brand_colors

    acct = accounts.get_or_create(aid)
    byo = bool(rec.get("byo"))
    adapters = _byo_adapters(acct) if byo else None
    if byo and not adapters:                              # the key went away since the run was queued
        raise jobs.PermanentError("your own picture key was removed before the run started")
    product = gallery.load_image(rec["imageId"])
    if not product:
        raise jobs.PermanentError("the product picture is no longer available")
    colors = ("#e8eef2", "#ffffff")
    if rec.get("brand"):
        try:
            from ..config import load_brands

            b = load_brands(account_id=aid).get(rec["brand"])
            colors = _brand_colors(b) if b else colors
        except Exception:
            pass

    def run(task, prompt, width, height, **kw):
        if adapters is not None:
            kw["adapters"] = adapters
        return R.run(task, prompt, width, height, **kw)

    rec["status"] = "running"
    _store().put_record(RUNS, rid, rec, aid)
    scenes = rec.get("scenes") or []
    results, used, usd = [], 0, 0.0
    for i, scene in enumerate(scenes):
        ctx.progress(int(5 + 90 * i / max(1, len(scenes))), f"scene {i + 1} of {len(scenes)}")
        try:
            out = lock(product, _scene_prompt(scene), width=int(rec["width"]), height=int(rec["height"]),
                       mode=rec.get("mode") or "composite", quality=rec.get("quality") or "medium",
                       brand_colors=colors, run=run, use_ai_scene=True, provider_cutout=not byo)
            ok = sum(1 for a in out.attempts if a.get("ok"))
            png = out.png
            if out.ai_generated:
                # EU AI Act Art. 50(2): a generated scene around the real product is marked,
                # exactly like POST /intel/product-lock (the product pixels are the
                # customer's; the scene is synthetic). Nothing generated -> not claimed.
                from ..shield.provenance import mark_bytes

                png = mark_bytes(png, source="compositeSynthetic")
            saved = gallery.save(png, account_id=aid)
            if not saved:
                raise RuntimeError("could not store the picture")
            used += ok
            usd += float(out.usd or 0)
            results.append({"scene": scene, "imageId": saved[0], "url": saved[1], "mode": out.mode,
                            "provider": out.provider, "fidelity": out.fidelity, "flags": list(out.flags),
                            "ai": out.ai_generated})
        except Exception as e:
            _log.warning("product scene failed for %s: %s", aid, type(e).__name__)
            results.append({"scene": scene, "error": f"{type(e).__name__}"[:80]})
        rec["results"] = results
        _store().put_record(RUNS, rid, rec, aid)
    made = [r for r in results if r.get("imageId")]
    if not made:
        raise jobs.PermanentError("no picture could be made")
    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    claim = _claim_settlement(rid, aid)
    if claim is None:
        raise RuntimeError("the billing store is unavailable")
    credits = 0
    if res is not None and claim:
        used = min(used, res.units)
        if used:
            ent.commit(res, used_units=used, ref=f"product-studio:{rid}")
            credits = int(round(res.per_unit * used))
        else:
            ent.release(res, note="no AI image made")
    if used and usd and not byo:
        try:                                  # billed already: a counter hiccup must not fail the run
            _add_platform_usage(usd, used)
            ent.record_house_spend(aid, usd)
        except Exception as e:
            _log.error("house spend of product run %s not recorded: %s", rid, e)
    rec.update(status="succeeded", creditsUsed=credits, error=None)
    _store().put_record(RUNS, rid, rec, aid)
    ctx.progress(100, "done")
    return _public_result(rec)
