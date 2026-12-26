"""Presenter spots: a person's photo says a script (UGC-style talking-avatar video).

``POST /videos/presenter`` (routes_video) calls :func:`start`: the photo and the script
become a one-scene :class:`VideoDoc` (still + voice-over text), so the spot lists, opens
and can be re-cut like any video, and the ``video.presenter`` job runs:

    speech (house TTS) -> talking-avatar model on the house aggregator -> poll ->
    fetch (https only, netguard) -> AI marking (Art. 50(2)) -> gallery -> billed as
    *standard* video per 15 s block of speech that was actually produced.

House-only by design: the avatar model exists only on the house aggregator, whose key is
sent to its own host and nowhere else; a customer's own keys are never used here. The
house spend ceilings (per account and platform-wide) are checked before the spot is
reserved and again before the avatar submit, and the spend is recorded at the submit
(the vendor bills from then on, even when the clip later fails or never downloads). Output URLs are untrusted. Record shapes are
the pipeline's (``video_renders`` / ``video_meta``), so lists, status, reconcile and the
settlement rule (exactly one of commit / release) are shared with normal renders.
"""
from __future__ import annotations

import logging
import os
import re
import secrets as _rand
import tempfile
import time
from typing import Optional

from .. import jobs
from . import pipeline as pl

_log = logging.getLogger("adpilot.video.presenter")

JOB_KIND = "video.presenter"
QUALITY = "standard"            # the credit tier a standard presenter spot is billed at
TIER_QUALITY = {"standard": "standard", "premium": "premium"}   # presenter tier -> credit tier
WORDS_PER_S = 2.5               # a calm commercial read (≈150 words per minute)
MIN_S, MAX_S = 4, 120
MAX_SCRIPT = 1200
_IMG_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


def _provider():
    from ..providers import video_router as vr

    return vr.get_provider("wavespeed")


def quality_for(tier: str) -> str:
    return TIER_QUALITY.get(tier or "standard", QUALITY)


def available(tier: str = "standard") -> bool:
    """A house aggregator key, a talking-avatar model for the tier and a house voice engine."""
    from ..providers import video_router as vr
    from . import tts

    try:
        p = _provider()
        return bool(vr.house_key(p) and p.avatar_chain(tier) and tts.available("house"))
    except Exception:
        return False


def estimate_seconds(script: str) -> int:
    words = len(re.findall(r"\S+", script or ""))
    return int(min(MAX_S, max(MIN_S, round(words / WORDS_PER_S))))


def _mime(image: bytes) -> str:
    if image[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


def _seconds_of(data: bytes, suffix: str) -> float:
    """Container duration of in-memory media (0.0 when unreadable)."""
    from .assemble import probe_duration

    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return float(probe_duration(path) or 0.0)
    except Exception:
        return 0.0
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def provenance_record() -> dict:
    """The machine-readable record of a presenter spot (EU AI Act Art. 50(2)). The video
    and the voice are made by generative models and show a realistic person saying
    words they never said, so the record flags it as a deep fake: under Art. 50(4) the
    publisher must disclose that visibly (the brand's opt-in caption label,
    shield/ai_label.py). The script is the customer's own text and is not claimed."""
    from ..shield import provenance

    out = provenance.media_record("video", source="trainedAlgorithmicMedia")
    out["ai_elements"] = ["footage", "voice"]
    out["deep_fake"] = True
    return out


# --------------------------------------------------------------------------- #
# Start
# --------------------------------------------------------------------------- #
def _direction(prompt: Optional[str]) -> str:
    """The avatar model's delivery direction: the user's note (first) plus the presenter
    coach's standards, within the provider's limit."""
    from ..specialists import presenter_direction

    return presenter_direction((prompt or "")[:600])[:1000]


def start(doc: dict, account_id: Optional[str], *, image_id: str, script: str, voice: str,
          prompt: str = "", tier: str = "standard", cast_id: Optional[str] = None) -> dict:
    """Reserve the spot's credits (the tier's video quality, per 15 s block of the
    estimated speech) and queue the job. Raises EntitlementError before anything is queued."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    tier = tier if tier in TIER_QUALITY else "standard"
    quality = quality_for(tier)
    p = _provider()
    chain = p.avatar_chain(tier)
    est = estimate_seconds(script)
    units = pl.blocks(est)
    worst = max([p.avatar_cost_usd(est, m) for m in chain] or [p.avatar_cost_usd(est)])
    if not pl._house_budget_ok(aid, worst):
        raise ent.QuotaExceeded("The monthly video spend cap is reached — try again next period.")
    res = ent.reserve(aid, "video", units, quality=quality, duration_s=pl.BLOCK, byo=False,
                      meta={"route": "presenter", "doc": doc["id"], "tier": tier})
    rid = "r" + _rand.token_hex(11)
    rec = {"docId": doc["id"], "docVersion": doc.get("version"), "doc": doc, "status": "queued",
           "stage": "voice", "mode": "presenter", "quality": quality, "source": "house", "engine": "",
           "presenter": {"imageId": image_id, "script": script[:MAX_SCRIPT], "voice": voice,
                         "prompt": _direction(prompt), "estimatedSeconds": est, "tier": tier,
                         "autoFrame": not cast_id and not (prompt or "").strip(),
                         "castId": cast_id, "models": chain, "modelIndex": 0},
           "reservationId": res.id, "unitsReserved": res.units, "creditsReserved": res.credits,
           "shots": [], "sub": None, "speechSeconds": None,
           "createdAt": time.time(), "result": None, "error": None}
    try:
        pl._store().put_record(pl.RENDERS, rid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"render_id": rid}, aid, max_attempts=3,
                           idempotency_key=f"presenter:{rid}")
    except Exception:
        ent.release(res, note="presenter spot could not be queued")
        raise
    pl._put_meta(aid, doc, status="rendering", jobId=job["id"], renderId=rid, mode="presenter",
                 error=None, errorCode=None)
    return {"job_id": job["id"], "render_id": rid, "credits_reserved": res.credits, "byo": False,
            "quality": quality, "tier": tier, "seconds_estimated": est}


# --------------------------------------------------------------------------- #
# The job
# --------------------------------------------------------------------------- #
@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    aid = pl._aid(ctx.account_id)
    rid = str((ctx.payload or {}).get("render_id") or "")
    rec = pl.get_render(rid, aid)
    if not rec or rec.get("mode") != "presenter":
        raise jobs.PermanentError("unknown presenter spot")
    if rec.get("status") == "succeeded":
        return rec.get("result") or {}
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "the presenter spot failed")
    try:
        return _tick(ctx, rec, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        pl._fail(rec, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:                 # the detail goes to the server log, never to the person
            pl.fail_unexpected(pl.get_render(rid, aid) or rec, aid, e, what="presenter spot")
            raise jobs.PermanentError(pl.ERROR_MESSAGES[pl.ERR_RENDER_FAILED]) from None
        raise


def _tick(ctx: jobs.JobContext, rec: dict, aid: str) -> dict:
    from .. import gallery
    from ..providers import video_router as vr
    from . import tts

    p = _provider()
    key = vr.house_key(p)
    if not key:
        raise jobs.PermanentError("the presenter engine is not configured")
    pr = rec.get("presenter") or {}
    rec["status"] = "running"

    if rec.get("stage") == "voice":
        from . import casting as _casting

        image_id = str(pr.get("imageId") or "")
        house = _casting.get_house(str(pr.get("castId") or "")) if pr.get("castId") else None
        if not _IMG_RE.match(image_id) or not (pl._owned(image_id, aid)
                                               or (house and _casting.face_ok(house, image_id, aid))):
            raise jobs.PermanentError("the presenter photo is gone")
        image = gallery.load_image(image_id)
        if not image:
            raise jobs.PermanentError("the presenter photo could not be read")
        # Analyze only owned direct uploads with no user direction. Save the
        # resolved cue with the first receipt so a fallback keeps it too.
        if not pr.get("castId") and pr.pop("autoFrame", False):
            try:
                from ..twin.framing import analyze, presenter_hint

                hint = presenter_hint(analyze(image))
                if hint:
                    pr["prompt"] = _direction(hint)
            except Exception as exc:
                _log.warning("Presenter framing unavailable: %s", type(exc).__name__)
        ctx.progress(8, "recording the voice")
        doc = rec.get("doc") or {}
        audio = tts.synth(pr.get("script") or "", pr.get("voice") or "", doc.get("language") or "en",
                          source="house", account={"id": aid})
        if not audio:
            raise jobs.PermanentError("no voice engine is configured for the presenter")
        rec["speechSeconds"] = round(_seconds_of(audio, ".mp3") or float(pr.get("estimatedSeconds") or 0), 2)
        ctx.progress(20, "filming the presenter")
        # the tier's model chain: a model that refuses the request hands over to the next
        # one; a model whose render later fails does too (see the poll stage)
        chain = list(pr.get("models") or p.avatar_chain(pr.get("tier") or "standard"))
        start_at = int(pr.get("modelIndex") or 0)
        if not chain:
            raise jobs.PermanentError("no presenter engine is configured")
        sub, last_err = None, ""
        for i in range(start_at, len(chain)):
            model = chain[i]
            usd = p.avatar_cost_usd(float(rec["speechSeconds"] or 0), model)
            if not pl._house_budget_ok(aid, usd):          # the house ceilings, as for every house shot
                raise jobs.PermanentError("the house spend ceiling is reached")
            try:
                sub = p.submit_avatar(image, _mime(image), audio, pr.get("prompt") or "", key, model=model)
            except (vr.ProviderRejected, vr.ProviderError) as e:
                last_err = str(e)
                _log.info("presenter engine %d of %d refused %s: %s", i + 1, len(chain), rec["id"], type(e).__name__)
                continue
            # the vendor bills from the submit on, whether or not the clip is ever fetched
            pl._record_spend(aid, usd)
            rec["spendUsd"] = round(float(rec.get("spendUsd") or 0) + usd, 4)
            pr["modelIndex"] = i
            pr["models"] = chain
            rec["presenter"] = pr
            break
        if sub is None:
            raise jobs.PermanentError(last_err or "no presenter engine accepted the spot")
        rec["sub"], rec["stage"] = sub.to_dict(), "poll"
        pl._save(rec, aid)
        raise jobs.Reschedule(pl.POLL_S, "waiting for the presenter engine")

    if rec.get("stage") == "poll" and rec.get("sub"):
        sub = vr.Submitted.from_dict(rec["sub"])
        try:
            res = p.poll(sub, key)
        except vr.ProviderRejected as e:
            raise jobs.PermanentError(str(e)) from None
        except Exception as e:                       # transient: poll again next tick
            _log.warning("presenter poll failed for %s: %s", rec["id"], type(e).__name__)
            res = vr.PollResult("pending")
        if res.state == "pending":
            ctx.progress(min(85, 30 + int(5 * (ctx.attempt + 1))), "filming the presenter")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the presenter engine")
        if res.state != "done" or not res.url:
            chain = list(pr.get("models") or [])
            nxt = int(pr.get("modelIndex") or 0) + 1
            if nxt < len(chain):                     # failover: the next engine re-films the same speech
                _log.info("presenter engine %d failed for %s; trying %d of %d", nxt, rec["id"], nxt + 1, len(chain))
                pr["modelIndex"] = nxt
                rec["presenter"], rec["sub"], rec["stage"] = pr, None, "voice"
                pl._save(rec, aid)
                raise jobs.Reschedule(1.0, "switching presenter engine")
            raise jobs.PermanentError(res.error or "the presenter engine returned no video")
        rec["stage"] = "store"
        rec["clipUrl"] = res.url
        pl._save(rec, aid)

    if rec.get("stage") != "store":
        raise jobs.PermanentError("the presenter spot lost its state")
    return _store_and_bill(ctx, rec, aid, p)


def _store_and_bill(ctx: jobs.JobContext, rec: dict, aid: str, p) -> dict:
    from .. import entitlements as ent
    from .. import gallery
    from .fetch import fetch_media

    ctx.progress(88, "saving the video")
    url = str(rec.get("clipUrl") or "")
    if not url.startswith("https://"):
        raise jobs.PermanentError("the presenter engine returned no video")
    data = fetch_media(url)                          # untrusted url: https + netguard, no key
    if not data:
        raise RuntimeError("the presenter video could not be downloaded")   # retried by the job
    # EU AI Act Art. 50(2): the talking-avatar clip is raw model output (a synthetic
    # person speaking a synthetic voice), so the file is marked trainedAlgorithmicMedia
    saved = gallery.save_video(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid)
    if not saved:
        raise RuntimeError("could not store the presenter video")
    pr = rec.get("presenter") or {}
    doc = rec.get("doc") or {}
    aspect = doc.get("aspect") or "9:16"
    seconds = _seconds_of(data, ".mp4") or float(rec.get("speechSeconds") or pr.get("estimatedSeconds") or 0)
    image_id = str(pr.get("imageId") or "")
    out = {"video_id": saved[0], "url": saved[1], "poster_id": image_id or None,
           "poster_url": f"/gallery/{image_id}.png" if image_id else None,
           "duration": round(seconds, 2), "width": None, "height": None}
    results = {aspect: out}

    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    used = min(res.units if res else 0, pl.blocks(seconds)) if seconds else (res.units if res else 0)
    claim = pl._claim_settlement(rec, aid)
    if claim is None:
        raise RuntimeError("the billing store is unavailable")           # retried by the job
    if res and claim:
        ent.commit(res, used_units=used, ref=f"presenter:{rec['docId']}:{rec['id']}")
        if not rec.get("spendUsd"):                  # submitted before spend was counted at submit
            pl._record_spend(aid, p.avatar_cost_usd(float(rec.get("speechSeconds") or seconds)))
    credits = int(round(res.per_unit * used)) if (res and res.status == "committed") else 0
    result = {"doc_id": rec["docId"], "render_id": rec["id"], "outputs": results,
              "video_id": out["video_id"], "video_url": out["url"], "poster_url": out["poster_url"],
              "credits_used": credits, "byo": False, "degraded_scenes": [], "voiceover": "on",
              "mode": "presenter", "tier": pr.get("tier") or "standard", "presenter_id": pr.get("castId"),
              "seconds": round(seconds, 2), "provenance": provenance_record()}
    rec.update(status="succeeded", stage="done", result=result)
    rec.pop("clipUrl", None)
    pl._save(rec, aid)
    pl._put_meta(aid, doc, status="ready", outputs=results, videoId=out["video_id"],
                 posterUrl=out["poster_url"], error=None, errorCode=None, renderedAt=time.time(),
                 mode="presenter")
    return result
