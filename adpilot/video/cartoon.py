"""Cartoon style pack: cartoon stills of the account's own pictures, and brand mascots.

* **still**   — one of the account's own pictures + a style (and an optional note, and
  optionally one of the brand's mascots) -> the same picture redrawn in that style by the
  house image-edit model, with a second edit model as the failover when the first refuses
  or fails. ``image/cartoon`` credits. The Free plan gets a fixed number of stills to try
  (``PLAN_FEATURES[plan]["cartoon_trial"]``), watermarked like its other pictures.
* **mascot**  — a brief (and optionally the brand's own drawing) -> a *sheet*: the base
  picture of an original character plus ``POSES`` more pictures of the same character
  in other poses, made by the house character model from the base. One-time
  ``cast/mascot`` fee; the plan sets how many mascots a brand keeps. A ready mascot can
  be placed into any cartoon still.

``start`` and ``cast`` gate the same way as the other studios: plan feature, per-brand
limit / trial count, the Compliance shield on the customer's note, the house spend
ceilings, then the credits are reserved and a job does the work (submit -> poll -> fetch
over https through netguard -> AI marking (Art. 50(2)) -> gallery -> ready; credits
committed, or released when the job failed). House-only (no customer key), no provider
or model name reaches the tenant, every record is tenant-scoped with an opaque id.
"""
from __future__ import annotations

import io
import logging
import re
import secrets as _rand
import time
from types import SimpleNamespace
from typing import Optional

from .. import jobs
from . import pipeline as pl
from .remix import ComplianceBlocked, compliance  # noqa: F401  (the same gate, re-exported)

_log = logging.getLogger("adpilot.video.cartoon")

JOB_KIND = "cartoon.run"
MASCOT_JOB_KIND = "mascot.cast"
RUNS = "cartoon_runs"
MASCOTS = "mascots"
MAX_PROMPT = 600
MAX_BRIEF = 400
MAX_NAME = 60
STILL_ASPECTS = ("", "1:1", "4:5", "9:16", "16:9", "3:4", "4:3")
MASCOT_STYLES = ("Fiction", "Auto")
POSES = (
    "standing full body, facing the viewer, waving with a big friendly smile",
    "full body, proudly holding up the product with both hands, delighted",
    "full body, giving a thumbs-up, cheering, excited expression",
    "full body, sitting and thinking with a curious expression, one hand on the chin",
)
_ID_RE = re.compile(r"^k[0-9a-f]{20}$")
_MID_RE = re.compile(r"^m[0-9a-f]{20}$")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_LANG_RE = re.compile(r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")

# style id -> how the engine is told to redraw (the studio shows localized labels)
STYLES: dict[str, str] = {
    "flat": "a clean flat vector illustration with bold simple shapes, a limited palette and crisp edges",
    "comic": "a comic-book panel with bold ink outlines, halftone shading and punchy colours",
    "anime": "an anime cel-shaded illustration with soft gradients and expressive lighting",
    "clay": "a claymation stop-motion scene: hand-moulded clay figures with visible fingerprints, studio lighting",
    "watercolour": "a hand-painted watercolour illustration with soft washes and fine ink linework",
    "pixel": "crisp pixel art with a limited palette, the look of a 16-bit game",
    "toon3d": "a 3D animated-film still: stylised proportions, glossy materials, cinematic soft lighting",
    "sticker": "a die-cut sticker illustration with a thick white outline, bold colours and a slight drop shadow",
    "storybook": "a children's storybook illustration in soft pencil and gouache, warm and friendly",
}
DEFAULT_STYLE = "flat"
_STILL = ("Redraw this picture as {style}. Keep the composition, the subject, the product and every readable "
          "word exactly as they are, and keep the brand colours. {extra}{mascot}{story}No watermark, no added text.")
_STORY = ("Give the scene life, as an animation studio would: expressive faces and eyes, a playful visual gag "
          "that fits the brand, dynamic poses with a clear line of action, rich saturated colour with the brand "
          "colours on the hero elements, and a composition that reads in a glance — the small story of someone "
          "delighted by what the product does. Funny for the audience, never at their expense. ")
_MASCOT_HINT = ("Add the brand mascot shown in the second picture to the scene as a friendly companion, keeping "
                "its design, colours and proportions exactly. ")
_BASE = ("A single original brand mascot character: {brief}. Full body, facing the viewer, centered on a plain "
         "white background, {style}. Designed with appeal, as a character designer would: an instantly readable "
         "silhouette, two or three main colours, big expressive eyes, one trait that makes people smile, a clean "
         "consistent design that is easy to draw again in any pose. No text, no logo, no watermark.")
_POSE = ("The exact same character as in the reference picture — same design, colours and proportions — {pose}. "
         "Plain white background, no text, no logo, no watermark.")


def _provider():
    from ..providers import video_router as vr

    return vr.get_provider("wavespeed")


def clean_text(text: Optional[str], limit: int = MAX_PROMPT) -> str:
    return _CTRL.sub("", re.sub(r"\s+", " ", str(text or ""))).strip()[:limit]


def still_prompt(style: str, extra: str = "", with_mascot: bool = False) -> str:
    note = clean_text(extra)
    return _STILL.format(style=STYLES.get(style, STYLES[DEFAULT_STYLE]), extra=(note + " ") if note else "",
                         mascot=_MASCOT_HINT if with_mascot else "", story=_STORY)


def base_prompt(brief: str, style: str = "flat") -> str:
    return _BASE.format(brief=clean_text(brief, MAX_BRIEF), style=STYLES.get(style, STYLES[DEFAULT_STYLE]))


def pose_prompt(i: int) -> str:
    return _POSE.format(pose=POSES[i % len(POSES)])


def _engines(p) -> list:
    """The edit models in failover order (the configured ones only)."""
    out = []
    for name, model in (("primary", p.image_edit_model()), ("fallback", p.image_edit_fallback_model())):
        if model and model not in [m for _n, m in out]:
            out.append((name, model))
    return out


def available() -> bool:
    """A house edit model (first or failover) with the house key."""
    from ..providers import video_router as vr

    try:
        p = _provider()
        return bool(vr.house_key(p) and _engines(p))
    except Exception:
        return False


def mascots_available() -> bool:
    """The character model with the house key (the base picture has its own fallbacks)."""
    from ..providers import video_router as vr

    try:
        p = _provider()
        return bool(vr.house_key(p) and p.mascot_model())
    except Exception:
        return False


def credits() -> int:
    from .. import entitlements as ent

    return ent.credits_for("image", 1, quality="cartoon")


def mascot_fee() -> int:
    from .. import entitlements as ent

    return ent.credits_for("cast", 1, quality="mascot")


def trial_used(aid: str) -> int:
    """Cartoon stills the account has made (hidden ones included; failed ones were refunded)."""
    rows = pl._store().list_records(RUNS, aid, limit=500)
    return sum(1 for r in rows if r.get("status") != "failed")


def catalog(plan_name: Optional[str], aid: Optional[str] = None) -> dict:
    """What a tenant may know: in the plan, available, credits, styles, the trial, mascots."""
    from .. import entitlements as ent

    p = ent.plan(plan_name)
    f = p["features"]
    trial = int(f.get("cartoon_trial") or 0)
    out = {"in_plan": bool(f.get("cartoon")), "available": available(), "credits": credits(),
           "styles": list(STYLES), "aspects": [a for a in STILL_ASPECTS if a],
           "watermark": bool(p.get("watermark")),
           "trial": ({"total": trial, "used": min(trial, trial_used(aid)) if aid else 0} if trial > 0 else None),
           "mascots": {"in_plan": int(f.get("mascots") or 0) != 0, "limit_per_brand": int(f.get("mascots") or 0),
                       "credits": mascot_fee(), "available": mascots_available(), "poses": len(POSES),
                       "styles": list(MASCOT_STYLES)}}
    return out


# --------------------------------------------------------------------------- #
# Records (stills)
# --------------------------------------------------------------------------- #
def _records(aid: str, brand: Optional[str] = None, *, limit: int = 100) -> list[dict]:
    rows = pl._store().list_records(RUNS, aid, limit=max(limit, 100))
    out = [r for r in rows if r.get("status") != "deleted" and (not brand or r.get("brand") == brand)]
    out.sort(key=lambda r: float(r.get("createdAt") or 0), reverse=True)
    return out[:limit]


def get(aid: str, rid: str) -> Optional[dict]:
    if not _ID_RE.match(rid or ""):
        return None
    rec = pl._store().get_record(RUNS, rid, aid)
    if not rec or rec.get("status") == "deleted":
        return None
    return rec


def _put(rec: dict, rid: str, aid: str, coll: str = RUNS) -> dict:
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    pl._store().put_record(coll, rid, body, aid)
    return {**body, "id": rid}


def public(rec: dict) -> dict:
    """What a tenant sees (no provider or model names; the result as an own-gallery url)."""
    result = rec.get("result") or {}
    return {"id": rec.get("id"), "brand": rec.get("brand"), "status": rec.get("status"), "style": rec.get("style"),
            "prompt": rec.get("prompt") or "", "aspect": rec.get("aspect") or "", "source_id": rec.get("sourceId"),
            "source_url": rec.get("sourceUrl") or "", "mascot_id": rec.get("mascotId") or None,
            "result": ({"id": result.get("id"), "url": result.get("url"), "kind": "image"} if result.get("id") else None),
            "watermark": bool(rec.get("watermark")),
            "credits": rec.get("creditsReserved") if rec.get("status") in ("queued", "running")
            else int(rec.get("creditsUsed") or 0),
            "compliance": rec.get("compliance") or None, "ai_generated": True, "error": rec.get("error"),
            "job_id": rec.get("jobId"), "createdAt": rec.get("createdAt")}


# --------------------------------------------------------------------------- #
# Start / delete (stills)
# --------------------------------------------------------------------------- #
def start(account_id: Optional[str], *, brand: str, source_id: str, source_url: str = "", style: str = DEFAULT_STYLE,
          prompt: str = "", aspect: str = "", mascot_id: Optional[str] = None, language: str = "en") -> dict:
    """Gate (plan feature, the Free trial, the Compliance shield on the note, house
    ceilings), reserve the credits and queue the job. Raises EntitlementError /
    ComplianceBlocked / ValueError before anything is queued; the route has already
    checked that the picture belongs to the account."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    if style not in STYLES:
        raise ValueError("unknown cartoon style")
    p = ent.require_feature(aid, "cartoon")
    trial = int(p["features"].get("cartoon_trial") or 0)
    if trial > 0 and trial_used(aid) >= trial:
        raise ent.QuotaExceeded(f"The {p['name']} plan includes {trial} cartoon stills to try — upgrade to keep "
                                "going.", code="cartoon_trial")
    prompt = clean_text(prompt)
    comp = compliance(aid, brand, prompt, language) if prompt else {"score": 100, "blocked": False, "issues": []}
    if comp["blocked"]:
        raise ComplianceBlocked(comp)
    mascot_image = None
    if mascot_id:
        m = get_mascot(aid, mascot_id)
        if not m or m.get("brand") != brand:
            raise ValueError("unknown mascot")
        mascot_image = mascot_face(m)
        if not mascot_image:
            raise ValueError("that mascot is not ready yet")
    pv = _provider()
    usd = max(pv.image_edit_cost_usd("2k", 2 if mascot_image else 1),
              pv.image_edit_fallback_cost_usd("2k", 2 if mascot_image else 1))
    if not pl._house_budget_ok(aid, usd):
        raise ent.QuotaExceeded("The monthly image spend cap is reached — try again next period.")
    res = ent.reserve(aid, "image", 1, quality="cartoon", byo=False, meta={"route": "cartoon/stills", "brand": brand})
    rid = "k" + _rand.token_hex(10)
    rec = {"brand": brand, "style": style, "prompt": prompt, "aspect": aspect if aspect in STILL_ASPECTS else "",
           "sourceId": source_id, "sourceUrl": source_url, "mascotId": mascot_id or None,
           "mascotImageId": mascot_image, "watermark": bool(p.get("watermark")), "compliance": comp,
           "language": language if _LANG_RE.match(language or "") else "en",
           "status": "queued", "stage": "submit", "engine": "primary", "sub": None, "result": None,
           "reservationId": res.id, "creditsReserved": res.credits, "creditsUsed": None, "spendUsd": 0.0,
           "pollErrors": 0, "createdAt": time.time(), "error": None}
    try:
        pl._store().put_record(RUNS, rid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"run_id": rid}, aid, max_attempts=3, idempotency_key=f"cartoon:{rid}")
    except Exception:
        ent.release(res, note="the cartoon still could not be queued")
        raise
    rec["jobId"] = job["id"]
    pl._store().put_record(RUNS, rid, rec, aid)
    return {**public({**rec, "id": rid}), "job_id": job["id"]}


def delete(aid: str, rid: str) -> bool:
    """Hide a still from the list (it stays in the gallery and still counts for the trial)."""
    rec = get(aid, rid)
    if not rec:
        return False
    rec["status"] = "deleted"
    _put(rec, rid, aid)
    return True


# --------------------------------------------------------------------------- #
# The still job: submit on the first engine, poll, fail over, store
# --------------------------------------------------------------------------- #
@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    aid = pl._aid(ctx.account_id)
    rid = str((ctx.payload or {}).get("run_id") or "")
    rec = get(aid, rid) if _ID_RE.match(rid) else None
    if not rec:
        raise jobs.PermanentError("unknown cartoon still")
    if rec.get("status") == "ready":
        return public(rec)
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "the cartoon still failed")
    try:
        return _tick(ctx, rec, rid, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        _fail(rec, rid, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:                 # the detail goes to the server log, never to the person
            _log.error("cartoon still %s failed: %s: %s", rid, type(e).__name__, str(e)[:500], exc_info=True)
            msg = "the cartoon still could not be made; the reserved credits were returned"
            _fail(get(aid, rid) or rec, rid, aid, msg)
            raise jobs.PermanentError(msg) from None
        raise


def _load_image(image_id: str) -> Optional[tuple]:
    from .. import gallery

    data = gallery.load_image(image_id) if image_id else None
    return (data, "image/png") if data else None


def _next_engine(rec: dict, p) -> Optional[str]:
    """The model to use now: the engine the record is on, or the next one after a failure."""
    names = [n for n, _m in _engines(p)]
    cur = rec.get("engine") or "primary"
    if cur in names:
        return dict(_engines(p))[cur]
    return None


def _fail_over(rec: dict, rid: str, aid: str, p, why: str) -> None:
    """Move the record to the next engine and start again; PermanentError when none is left."""
    names = [n for n, _m in _engines(p)]
    cur = rec.get("engine") or "primary"
    later = names[names.index(cur) + 1:] if cur in names else names
    if not later:
        raise jobs.PermanentError(why)
    _log.info("cartoon %s: %s engine failed, trying the next", rid, cur)
    rec.update(engine=later[0], stage="submit", sub=None, pollErrors=0)
    _put(rec, rid, aid)
    raise jobs.Reschedule(1.0, "trying another engine")


def _tick(ctx: jobs.JobContext, rec: dict, rid: str, aid: str) -> dict:
    from ..providers import video_router as vr

    p = _provider()
    key = vr.house_key(p)
    rec["status"] = "running"
    if rec.get("stage") == "submit":
        if not key or not _engines(p):
            raise jobs.PermanentError("the cartoon engine is not available right now")
        model = _next_engine(rec, p)
        if not model:                                 # the engine it was on is no longer configured
            rec["engine"] = _engines(p)[0][0]
            model = _engines(p)[0][1]
        ctx.progress(5, "preparing the picture")
        src = _load_image(rec.get("sourceId") or "")
        if not src:
            raise jobs.PermanentError("the source picture is gone")
        images = [src]
        mascot = _load_image(rec.get("mascotImageId") or "") if rec.get("mascotImageId") else None
        if mascot:
            images.append(mascot)
        cost = p.image_edit_cost_usd if rec.get("engine") == "primary" else p.image_edit_fallback_cost_usd
        usd = cost("2k", len(images))
        if not pl._house_budget_ok(aid, usd):
            raise jobs.PermanentError("the monthly spend cap is reached")
        prompt = still_prompt(rec.get("style") or DEFAULT_STYLE, rec.get("prompt") or "", bool(mascot))
        try:
            sub = p.submit_image_edit(images, prompt, key, aspect=rec.get("aspect") or "", resolution="2k",
                                      model=model)
        except vr.ProviderRejected as e:
            _log.info("cartoon engine refused %s: %s", rid, type(e).__name__)
            _fail_over(rec, rid, aid, p, "the engine refused this picture — try another style or picture")
        pl._record_spend(aid, usd)                     # the vendor bills from the submit on
        rec.update(spendUsd=round(float(rec.get("spendUsd") or 0) + usd, 4), sub=sub.to_dict(), stage="poll")
        _put(rec, rid, aid)
        raise jobs.Reschedule(pl.POLL_S, "drawing")

    if rec.get("stage") == "poll":
        try:
            res_ = p.poll(vr.Submitted.from_dict(rec["sub"]), key)
        except vr.ProviderRejected as e:
            _log.info("cartoon engine rejected the poll of %s: %s", rid, type(e).__name__)
            _fail_over(rec, rid, aid, p, "the engine refused this picture")
        except Exception as e:                        # transient: poll again next tick, within bounds
            rec["pollErrors"] = int(rec.get("pollErrors") or 0) + 1
            _log.warning("cartoon poll failed for %s: %s", rid, type(e).__name__)
            _put(rec, rid, aid)
            if rec["pollErrors"] >= pl.MAX_POLL_ERRORS:
                _fail_over(rec, rid, aid, p, "the cartoon engine did not answer")
            raise jobs.Reschedule(pl.POLL_S, "drawing")
        if res_.state == "pending":
            _put(rec, rid, aid)
            ctx.progress(min(85, 20 + 5 * (ctx.attempt + 1)), "drawing")
            raise jobs.Reschedule(pl.POLL_S, "drawing")
        if res_.state != "done" or not res_.url:
            _log.info("cartoon %s failed upstream: %s", rid, (res_.error or "")[:120])
            _fail_over(rec, rid, aid, p, "the engine could not draw this picture — try another style or picture")
        ctx.progress(90, "saving the picture")
        rec["resultUrl"], rec["stage"] = res_.url, "store"

    if rec.get("stage") != "store":
        raise jobs.PermanentError("the cartoon still lost its state")
    data = _fetch(rec.get("resultUrl") or "")
    saved = _store_still(data, aid, wm=bool(rec.get("watermark")))
    if not saved:
        raise jobs.PermanentError("the picture could not be saved")
    rec["result"] = saved
    return _finish(rec, rid, aid)


def _fetch(url: str) -> bytes:
    from .fetch import fetch_media

    if not str(url or "").startswith("https://"):
        return b""
    try:
        return fetch_media(url) or b""               # untrusted url: https + netguard, no key
    except Exception as e:
        _log.warning("cartoon download failed: %s", type(e).__name__)
        return b""


def watermark(data: bytes) -> bytes:
    """The studio's "Made with AdPilot" pill (the Free plan's pictures carry it) burned into a
    PNG / JPEG; the bytes come back unchanged when they are not a picture."""
    from PIL import Image

    try:
        im = Image.open(io.BytesIO(data))
        im.load()
        canvas = im.convert("RGBA")
    except Exception:
        return data
    try:
        from ..render import engine as RE

        RE._draw_watermark(canvas, SimpleNamespace(safe_zone=SimpleNamespace(right=0.0, top=0.0)))
    except Exception as e:                            # fonts missing: a plain pill, never no mark
        _log.info("styled watermark unavailable (%s): plain fallback", type(e).__name__)
        from PIL import ImageDraw

        W, H = canvas.size
        d = ImageDraw.Draw(canvas)
        text = "Made with AdPilot"
        tw = int(d.textlength(text)) + 16
        x, y = max(0, W - tw - int(0.025 * W)), int(0.025 * H)
        d.rounded_rectangle((x, y, x + tw, y + 22), radius=11, fill=(15, 23, 42, 150))
        d.text((x + 8, y + 5), text, fill=(255, 255, 255, 225))
    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _store_still(data: bytes, aid: str, *, wm: bool = False) -> Optional[dict]:
    """Watermarked on the Free plan (``wm``), AI-marked as an edit of the account's own
    picture (``compositeSynthetic``) and saved to the account's gallery."""
    from .. import gallery

    if not data:
        return None
    if wm:
        data = watermark(data)
    saved = gallery.save(pl._mark(data, "compositeSynthetic"), account_id=aid)
    return {"id": saved[0], "url": saved[1]} if saved else None


def _finish(rec: dict, rid: str, aid: str) -> dict:
    from .. import entitlements as ent

    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    credits_ = 0
    if res is not None and res.status == "reserved":
        ent.commit(res, used_units=1, ref=f"cartoon/stills:{rid}")
        credits_ = res.credits
    rec.update(status="ready", stage="done", creditsUsed=credits_, error=None, sub=None, resultUrl=None)
    return public(_put(rec, rid, aid))


def _fail(rec: dict, rid: str, aid: str, error: str) -> None:
    from .. import entitlements as ent

    try:
        res = ent.get_reservation(aid, rec.get("reservationId") or "")
        if res is not None and res.status == "reserved":
            ent.release(res, note="the cartoon still failed")
    except Exception as e:
        _log.error("releasing the credits of cartoon %s failed: %s", rid, e)
    rec.update(status="failed", stage="done", error=str(error)[:300], creditsUsed=0, sub=None)
    try:
        _put(rec, rid, aid)
    except Exception as e:
        _log.error("cartoon %s could not be marked failed: %s", rid, e)


# =========================================================================== #
# Mascots
# =========================================================================== #
def _mascot_records(aid: str, brand: Optional[str] = None, *, limit: int = 200) -> list[dict]:
    rows = pl._store().list_records(MASCOTS, aid, limit=limit)
    out = [r for r in rows if r.get("status") != "deleted" and (not brand or r.get("brand") == brand)]
    out.sort(key=lambda r: float(r.get("createdAt") or 0), reverse=True)
    return out


def mascot_count(aid: str, brand: str) -> int:
    """Mascots a brand keeps (queued and running ones count: the fee is held)."""
    return sum(1 for r in _mascot_records(aid, brand) if r.get("status") != "failed")


def get_mascot(aid: str, mid: str) -> Optional[dict]:
    if not _MID_RE.match(mid or ""):
        return None
    rec = pl._store().get_record(MASCOTS, mid, aid)
    if not rec or rec.get("status") == "deleted":
        return None
    return {**rec, "id": mid}


def mascot_public(rec: dict) -> dict:
    """What a tenant sees: the sheet (base first) as own-gallery urls, no engine names."""
    sheet = [{"image_id": s.get("imageId"), "url": s.get("url"), "pose": s.get("pose")}
             for s in rec.get("sheet") or [] if s.get("imageId")]
    chosen = rec.get("chosenImageId") or (sheet[0]["image_id"] if sheet else None)
    return {"id": rec.get("id"), "brand": rec.get("brand"), "name": rec.get("name"), "brief": rec.get("brief"),
            "style": rec.get("style"), "status": rec.get("status"), "sheet": sheet, "chosen_image_id": chosen,
            "own_base": bool(rec.get("ownBase")),
            "credits": rec.get("creditsReserved") if rec.get("status") in ("queued", "running")
            else int(rec.get("creditsUsed") or 0), "error": rec.get("error"), "job_id": rec.get("jobId"),
            "ai_generated": True, "createdAt": rec.get("createdAt")}


def mascot_face(rec: dict) -> Optional[str]:
    """The gallery id of the picture a still should copy the mascot from (chosen, else base)."""
    if not rec or rec.get("status") != "ready":
        return None
    ids = [s.get("imageId") for s in rec.get("sheet") or [] if s.get("imageId")]
    chosen = rec.get("chosenImageId")
    return chosen if chosen in ids else (ids[0] if ids else None)


def cast(account_id: Optional[str], *, brand: str, name: str, brief: str, image_id: Optional[str] = None,
         style: str = "Fiction", language: str = "en") -> dict:
    """Gate (plan feature, the per-brand limit, the Compliance shield on the brief, house
    ceilings), reserve the one-time fee and queue the job. The route has already checked
    that an own drawing (``image_id``) belongs to the account."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    p = ent.require_feature(aid, "mascots")
    limit = int(p["features"]["mascots"])
    if limit >= 0 and mascot_count(aid, brand) >= limit:
        raise ent.QuotaExceeded(f"The {p['name']} plan keeps up to {limit} mascot{'s' if limit != 1 else ''} per "
                                "brand — delete one or upgrade to add another.", code="cast_limit")
    brief = clean_text(brief, MAX_BRIEF)
    if len(brief) < 8:
        raise ValueError("describe the mascot in a few words")
    comp = compliance(aid, brand, brief, language)
    if comp["blocked"]:
        raise ComplianceBlocked(comp)
    pv = _provider()
    usd = (0.0 if image_id else pv.portrait_cost_usd()) + len(POSES) * pv.mascot_cost_usd()
    if not pl._house_budget_ok(aid, usd):
        raise ent.QuotaExceeded("The monthly image spend cap is reached — try again next period.")
    res = ent.reserve(aid, "cast", 1, quality="mascot", byo=False, meta={"route": "mascots/cast", "brand": brand})
    mid = "m" + _rand.token_hex(10)
    rec = {"brand": brand, "name": (_CTRL.sub("", name or "").strip() or "Mascot")[:MAX_NAME], "brief": brief,
           "style": style if style in MASCOT_STYLES else "Fiction", "status": "queued",
           "stage": "poses" if image_id else "base", "baseImageId": image_id or None, "ownBase": bool(image_id),
           "sheet": [], "subs": [], "baseSub": None, "chosenImageId": None, "compliance": comp,
           "reservationId": res.id, "creditsReserved": res.credits, "creditsUsed": None, "spendUsd": 0.0,
           "pollErrors": 0, "createdAt": time.time(), "error": None}
    try:
        pl._store().put_record(MASCOTS, mid, rec, aid)
        job = jobs.enqueue(MASCOT_JOB_KIND, {"mascot_id": mid}, aid, max_attempts=3, idempotency_key=f"mascot:{mid}")
    except Exception:
        ent.release(res, note="the mascot could not be queued")
        raise
    rec["jobId"] = job["id"]
    pl._store().put_record(MASCOTS, mid, rec, aid)
    return {**mascot_public({**rec, "id": mid}), "job_id": job["id"]}


def update_mascot(aid: str, mid: str, *, name: Optional[str] = None, chosen_image_id: Optional[str] = None) -> dict:
    rec = get_mascot(aid, mid)
    if not rec:
        raise KeyError(mid)
    if name is not None:
        n = _CTRL.sub("", name).strip()
        if n:
            rec["name"] = n[:MAX_NAME]
    if chosen_image_id is not None:
        ids = [s.get("imageId") for s in rec.get("sheet") or []]
        if chosen_image_id not in ids:
            raise ValueError("that picture does not belong to this mascot")
        rec["chosenImageId"] = chosen_image_id
    return mascot_public(_put(rec, mid, aid, MASCOTS))


def delete_mascot(aid: str, mid: str) -> bool:
    """Soft-delete (the sheet stays in the gallery for stills already made)."""
    rec = get_mascot(aid, mid)
    if not rec:
        return False
    rec["status"] = "deleted"
    _put(rec, mid, aid, MASCOTS)
    return True


# --------------------------------------------------------------------------- #
# The mascot job: the base picture (own drawing, portrait model or the house image
# chain), then the poses on the character model, then the sheet
# --------------------------------------------------------------------------- #
@jobs.register(MASCOT_JOB_KIND)
def run_mascot(ctx: jobs.JobContext) -> dict:
    aid = pl._aid(ctx.account_id)
    mid = str((ctx.payload or {}).get("mascot_id") or "")
    rec = get_mascot(aid, mid) if _MID_RE.match(mid) else None
    if not rec:
        raise jobs.PermanentError("unknown mascot")
    if rec.get("status") == "ready":
        return mascot_public(rec)
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "the mascot failed")
    try:
        return _mascot_tick(ctx, rec, mid, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        _fail_mascot(rec, mid, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:                 # the detail goes to the server log, never to the person
            _log.error("mascot %s failed: %s: %s", mid, type(e).__name__, str(e)[:500], exc_info=True)
            msg = "the mascot could not be made; the reserved credits were returned"
            _fail_mascot(get_mascot(aid, mid) or rec, mid, aid, msg)
            raise jobs.PermanentError(msg) from None
        raise


def _store_sheet_picture(data: bytes, aid: str):
    """AI-marked (a new synthetic character, raw model output) and saved to the gallery."""
    from .. import gallery

    if not data:
        return None
    return gallery.save(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid)


def _base_fallback(rec: dict, aid: str) -> None:
    """The house image chain draws the base (synchronously) when the aggregator cannot."""
    from ..providers import router as R

    if not R.available("vector"):
        return
    per = R.estimate("vector", "medium")["usd"] or 0.04
    if not pl._house_budget_ok(aid, per):
        return
    try:
        out = R.run("vector", base_prompt(rec.get("brief") or "", "flat"), 1024, 1024, quality="medium")
    except Exception as e:
        _log.warning("fallback mascot base failed for %s: %s", aid, type(e).__name__)
        return
    if not out or not out.image:
        return
    if out.usd:
        pl._record_spend(aid, float(out.usd))
        rec["spendUsd"] = round(float(rec.get("spendUsd") or 0) + float(out.usd), 4)
    saved = _store_sheet_picture(out.image, aid)
    if saved:
        rec["baseImageId"] = saved[0]


def _mascot_tick(ctx: jobs.JobContext, rec: dict, mid: str, aid: str) -> dict:
    from .. import gallery
    from ..providers import video_router as vr

    p = _provider()
    key = vr.house_key(p)
    rec["status"] = "running"
    if rec.get("stage") == "base":
        ctx.progress(5, "drawing the mascot")
        if key and p.portrait_model():
            usd = p.portrait_cost_usd()
            if pl._house_budget_ok(aid, usd):
                try:
                    sub = p.submit_portrait(base_prompt(rec.get("brief") or "", "flat"), "1:1", key)
                except vr.ProviderRejected as e:
                    _log.info("the base model refused mascot %s: %s", mid, type(e).__name__)
                    sub = None
                if sub is not None:
                    pl._record_spend(aid, usd)
                    rec.update(spendUsd=round(float(rec.get("spendUsd") or 0) + usd, 4), baseSub=sub.to_dict(),
                               stage="base_poll")
                    _put(rec, mid, aid, MASCOTS)
                    raise jobs.Reschedule(pl.POLL_S, "drawing the mascot")
        rec["stage"] = "base_fallback"

    if rec.get("stage") == "base_poll":
        try:
            res_ = p.poll(vr.Submitted.from_dict(rec["baseSub"]), key)
        except vr.ProviderRejected:
            res_ = None
        except Exception as e:
            rec["pollErrors"] = int(rec.get("pollErrors") or 0) + 1
            _log.warning("mascot base poll failed for %s: %s", mid, type(e).__name__)
            _put(rec, mid, aid, MASCOTS)
            if rec["pollErrors"] < pl.MAX_POLL_ERRORS:
                raise jobs.Reschedule(pl.POLL_S, "drawing the mascot")
            res_ = None
        if res_ is not None and res_.state == "pending":
            _put(rec, mid, aid, MASCOTS)
            ctx.progress(min(40, 10 + 5 * (ctx.attempt + 1)), "drawing the mascot")
            raise jobs.Reschedule(pl.POLL_S, "drawing the mascot")
        saved = _store_sheet_picture(_fetch(res_.url), aid) if res_ is not None and res_.state == "done" and res_.url else None
        if saved:
            rec["baseImageId"], rec["stage"] = saved[0], "poses"
        else:
            rec["stage"] = "base_fallback"
        rec["baseSub"] = None

    if rec.get("stage") == "base_fallback":
        _base_fallback(rec, aid)
        if not rec.get("baseImageId"):
            raise jobs.PermanentError("the mascot could not be drawn — try another description")
        rec["stage"] = "poses"

    if rec.get("stage") == "poses":
        base = gallery.load_image(rec.get("baseImageId") or "")
        if not base:
            raise jobs.PermanentError("the mascot's base picture is gone")
        if not rec.get("sheet"):
            rec["sheet"] = [{"imageId": rec["baseImageId"], "url": f"/gallery/{rec['baseImageId']}", "pose": "base"}]
        ctx.progress(45, "drawing the poses")
        subs = []
        if key and p.mascot_model():
            for i in range(len(POSES)):
                usd = p.mascot_cost_usd()
                if not pl._house_budget_ok(aid, usd):
                    break
                try:
                    sub = p.submit_mascot(base, pose_prompt(i), key, style=rec.get("style") or "Fiction")
                except vr.ProviderRejected as e:
                    _log.info("the character model refused mascot %s: %s", mid, type(e).__name__)
                    break
                pl._record_spend(aid, usd)
                rec["spendUsd"] = round(float(rec.get("spendUsd") or 0) + usd, 4)
                subs.append({"sub": sub.to_dict(), "pose": i, "state": "pending"})
        rec["subs"], rec["stage"] = subs, "poll" if subs else "store"
        _put(rec, mid, aid, MASCOTS)
        if subs:
            raise jobs.Reschedule(pl.POLL_S, "drawing the poses")

    if rec.get("stage") == "poll":
        pending = False
        for s in rec.get("subs") or []:
            if s.get("state") != "pending":
                continue
            try:
                res_ = p.poll(vr.Submitted.from_dict(s["sub"]), key)
            except vr.ProviderRejected as e:
                s["state"], s["error"] = "failed", type(e).__name__
                continue
            except Exception as e:
                s["pollErrors"] = int(s.get("pollErrors") or 0) + 1
                _log.warning("pose poll failed for %s: %s", mid, type(e).__name__)
                if s["pollErrors"] >= pl.MAX_POLL_ERRORS:
                    s["state"], s["error"] = "failed", "no answer"
                else:
                    pending = True
                continue
            if res_.state == "pending":
                pending = True
            elif res_.state == "done" and res_.url:
                s["state"], s["url"] = "done", res_.url
            else:
                s["state"], s["error"] = "failed", "no picture"
        _put(rec, mid, aid, MASCOTS)
        if pending:
            ctx.progress(min(85, 50 + 5 * (ctx.attempt + 1)), "drawing the poses")
            raise jobs.Reschedule(pl.POLL_S, "drawing the poses")
        ctx.progress(90, "saving the sheet")
        for s in rec.get("subs") or []:
            if s.get("state") == "done" and s.get("url") and not s.get("imageId"):
                saved = _store_sheet_picture(_fetch(s["url"]), aid)
                if saved:
                    s["imageId"] = saved[0]
                    rec["sheet"].append({"imageId": saved[0], "url": saved[1], "pose": int(s.get("pose") or 0)})
        rec["stage"] = "store"

    if rec.get("stage") != "store":
        raise jobs.PermanentError("the mascot lost its state")
    return _finish_mascot(rec, mid, aid)


def _finish_mascot(rec: dict, mid: str, aid: str) -> dict:
    from .. import entitlements as ent

    if not rec.get("sheet"):
        raise jobs.PermanentError("the mascot could not be drawn")
    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    credits_ = 0
    if res is not None and res.status == "reserved":
        ent.commit(res, used_units=1, ref=f"mascots/cast:{mid}")
        credits_ = res.credits
    rec.update(status="ready", stage="done", creditsUsed=credits_, error=None, subs=[], baseSub=None)
    if not rec.get("chosenImageId"):
        rec["chosenImageId"] = rec["sheet"][0]["imageId"]
    return mascot_public(_put(rec, mid, aid, MASCOTS))


def _fail_mascot(rec: dict, mid: str, aid: str, error: str) -> None:
    from .. import entitlements as ent

    try:
        res = ent.get_reservation(aid, rec.get("reservationId") or "")
        if res is not None and res.status == "reserved":
            ent.release(res, note="the mascot failed")
    except Exception as e:
        _log.error("releasing the fee of mascot %s failed: %s", mid, e)
    rec.update(status="failed", stage="done", error=str(error)[:300], creditsUsed=0, subs=[], baseSub=None)
    try:
        _put(rec, mid, aid, MASCOTS)
    except Exception as e:
        _log.error("mascot %s could not be marked failed: %s", mid, e)
