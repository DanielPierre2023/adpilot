"""Ad remix: three ways to make a new ad from one the account already has.

* **static**  — one of the account's own pictures (+ up to four more as references) and a
  prompt -> a new still, made by the house image-edit model. ``image/remix`` credits.
* **clone**   — a reference video the customer uploaded (and confirms the rights to: their
  own ad, or one they hold a licence for) + a prompt / script (+ own product pictures) ->
  a new ad in the same format, format and pacing kept, product and message swapped.
  ``video/clone`` (720p) or ``video/clone_hd`` (1080p) credits per started 15 s block.
* **restyle** — the customer's own clip (<= 15 s) + a prompt -> the same clip in a new look
  (``video/restyle`` / ``video/restyle_hd`` credits per started 15 s block).

``start`` gates every remix the same way: the plan must include the mode
(``entitlements.PLAN_FEATURES[plan]["remix" | "clone" | "restyle"]``), the source media
must belong to the account (checked by the route), the customer must have confirmed the
rights to a reference or own video, the prompt and script pass the Compliance shield
(the brand's banned words, the platforms' policy traps and the EU regulated-claims
rules: a *blocked* text is refused before any credit moves), the house spend ceilings
are checked, the credits are reserved, and the ``remix.run`` job does the work:

    load the source from the gallery -> upload + submit on the house aggregator -> poll ->
    fetch over https through netguard -> AI marking (Art. 50(2)) -> gallery -> the record
    is *ready* with its result; the credits are committed, or released when it failed.

House-only by design (no customer key is ever used), no provider or model name reaches
the tenant, and every record is tenant-scoped with an opaque id.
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

_log = logging.getLogger("adpilot.video.remix")

JOB_KIND = "remix.run"
RUNS = "remix_runs"
MODES = ("static", "clone", "restyle")
FEATURE = {"static": "remix", "clone": "clone", "restyle": "restyle"}
MAX_PROMPT = 1500
MAX_SCRIPT = 3000
MAX_REFS = {"static": 4, "clone": 6, "restyle": 4}
STATIC_ASPECTS = ("", "1:1", "4:5", "9:16", "16:9", "3:4", "4:3")
CLONE_ASPECTS = ("9:16", "16:9")
VIDEO_UPLOAD_MAX_BYTES = 32 * 1024 * 1024
_ID_RE = re.compile(r"^x[0-9a-f]{20}$")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_LANG_RE = re.compile(r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")


class ComplianceBlocked(Exception):
    """The prompt or script would make an ad the Compliance shield blocks."""

    def __init__(self, result: dict):
        super().__init__("blocked by the Compliance shield")
        self.result = result


class RightsRequired(Exception):
    """A reference or own video needs the customer's confirmation of the rights."""


def _provider():
    from ..providers import video_router as vr

    return vr.get_provider("wavespeed")


def clean_text(text: Optional[str], limit: int = MAX_PROMPT) -> str:
    return _CTRL.sub("", re.sub(r"[ \t]+", " ", str(text or ""))).strip()[:limit]


def _model_for(p, mode: str) -> str:
    return {"static": p.image_edit_model, "clone": p.clone_model, "restyle": p.restyle_model}[mode]()


def available(mode: str) -> bool:
    """Whether the house aggregator has a key and a model for ``mode``."""
    from ..providers import video_router as vr

    if mode not in MODES:
        return False
    try:
        p = _provider()
        return bool(vr.house_key(p) and _model_for(p, mode))
    except Exception:
        return False


def quality_of(mode: str, hd: bool = False) -> str:
    """The credit-weight key a remix is metered under."""
    if mode == "static":
        return "remix"
    base = "clone" if mode == "clone" else "restyle"
    return base + "_hd" if hd else base


def credits(mode: str, *, hd: bool = False, seconds: int = 15) -> int:
    from .. import entitlements as ent

    if mode == "static":
        return ent.credits_for("image", 1, quality="remix")
    return ent.credits_for("video", 1, quality=quality_of(mode, hd), duration_s=max(1, int(seconds or 15)))


def estimate_usd(mode: str, *, hd: bool = False, seconds: int = 15, input_seconds: float = 0,
                 refs: int = 0) -> float:
    """What the house pays at list price (the spend-cap check); the worst case when the
    input length is still unknown."""
    p = _provider()
    res = "1080p" if hd else "720p"
    if mode == "static":
        return p.image_edit_cost_usd("2k", 1 + int(refs))
    if mode == "clone":
        return p.clone_cost_usd(seconds, res)
    return p.restyle_cost_usd(input_seconds, seconds, res)


def catalog(plan_name: Optional[str]) -> dict:
    """What a tenant may know: per mode, in the plan, available, credits, limits."""
    from .. import entitlements as ent

    p = ent.plan(plan_name)
    out = {}
    for mode in MODES:
        row = {"in_plan": bool(p["features"].get(FEATURE[mode])), "available": available(mode),
               "max_refs": MAX_REFS[mode]}
        if mode == "static":
            row["credits"] = credits("static")
            row["aspects"] = [a for a in STATIC_ASPECTS if a]
        else:
            row["credits_per_15s"] = credits(mode, hd=False)
            row["credits_hd_per_15s"] = credits(mode, hd=True)
            if mode == "clone":
                row["min_seconds"], row["max_seconds"] = _provider().CLONE_MIN_S, _provider().CLONE_MAX_S
                row["aspects"] = list(CLONE_ASPECTS)
            else:
                row["min_seconds"], row["max_seconds"] = _provider().RESTYLE_MIN_S, _provider().RESTYLE_MAX_S
        out[mode] = row
    out["video_upload_max_bytes"] = VIDEO_UPLOAD_MAX_BYTES
    out["block_seconds"] = ent.VIDEO_BLOCK_SECONDS
    return out


# --------------------------------------------------------------------------- #
# The Compliance gate
# --------------------------------------------------------------------------- #
def compliance(aid: str, brand: str, text: str, language: str = "en") -> dict:
    """Run the prompt (and script) through the Compliance shield with the brand's own
    rules: ``{"score", "blocked", "issues": [{id, severity, message}]}``. Blocked when the
    EU rules block the text or an issue is high severity (banned words, personal
    attributes). Never raises: an unreadable Brand Memory means platform rules only."""
    from ..score import policy

    banned, cats = [], []
    try:
        from .. import brand_memory as bm

        mem = bm.model_of(brand, aid)
        banned, cats = list(mem.banned_words), list(mem.regulated_categories)
    except Exception as e:
        _log.info("brand memory unavailable for the compliance gate: %s", type(e).__name__)
    lang = language if _LANG_RE.match(language or "") else "en"
    res = policy.assess(text or "", banned_words=banned, categories=cats, language=lang[:2].lower())
    issues = [{"id": str(i.get("id") or "")[:60], "severity": str(i.get("severity") or "")[:10],
               "message": str(i.get("message") or "")[:300]} for i in res.get("issues") or []][:12]
    blocked = bool(res.get("blocked")) or any(i["severity"] == "high" for i in issues)
    return {"score": int(res.get("score") or 0), "blocked": blocked, "issues": issues}


# --------------------------------------------------------------------------- #
# Records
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


def _put(rec: dict, rid: str, aid: str) -> dict:
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    pl._store().put_record(RUNS, rid, body, aid)
    return {**body, "id": rid}


def public(rec: dict) -> dict:
    """What a tenant sees (no provider or model names; the result as an own-gallery url)."""
    result = rec.get("result") or {}
    out = {"id": rec.get("id"), "mode": rec.get("mode"), "brand": rec.get("brand"), "status": rec.get("status"),
           "prompt": rec.get("prompt"), "script": rec.get("script") or "", "hd": bool(rec.get("hd")),
           "seconds": rec.get("seconds"), "aspect": rec.get("aspect") or "", "source_id": rec.get("sourceId"),
           "source_url": rec.get("sourceUrl") or "", "reference_ids": list(rec.get("refIds") or []),
           "result": ({"id": result.get("id"), "url": result.get("url"), "kind": result.get("kind")}
                      if result.get("id") else None),
           "credits": rec.get("creditsReserved") if rec.get("status") in ("queued", "running")
           else int(rec.get("creditsUsed") or 0),
           "compliance": rec.get("compliance") or None, "rights_confirmed": bool(rec.get("rightsConfirmed")),
           "ai_generated": True, "error": rec.get("error"), "job_id": rec.get("jobId"),
           "createdAt": rec.get("createdAt")}
    return out


# --------------------------------------------------------------------------- #
# Start / delete
# --------------------------------------------------------------------------- #
def start(account_id: Optional[str], *, mode: str, brand: str, prompt: str, source_id: str, source_url: str = "",
          script: str = "", ref_ids: Optional[list] = None, seconds: int = 15, hd: bool = False,
          aspect: str = "", keep_audio: bool = True, language: str = "en", rights_confirmed: bool = False,
          input_seconds: float = 0) -> dict:
    """Gate (plan feature, rights, Compliance shield, house ceilings), reserve the credits
    and queue the job. Raises EntitlementError / RightsRequired / ComplianceBlocked before
    anything is queued; the route has already checked the media belongs to the account."""
    from .. import entitlements as ent

    if mode not in MODES:
        raise ValueError("unknown remix mode")
    aid = pl._aid(account_id)
    ent.require_feature(aid, FEATURE[mode])
    if mode != "static" and not rights_confirmed:
        raise RightsRequired("confirm that you own this video or hold the rights to use it")
    prompt, script = clean_text(prompt), clean_text(script, MAX_SCRIPT)
    if not prompt and not (mode == "clone" and script):
        raise ValueError("describe the remix")
    comp = compliance(aid, brand, " ".join(x for x in (prompt, script) if x), language)
    if comp["blocked"]:
        raise ComplianceBlocked(comp)
    refs = [r for r in (ref_ids or []) if r][:MAX_REFS[mode]]
    p = _provider()
    if mode == "clone":
        seconds = p.clone_seconds(seconds)
    elif mode == "restyle":
        seconds = int(min(p.RESTYLE_MAX_S, max(p.RESTYLE_MIN_S, int(seconds)))) if seconds else 0
    usd = estimate_usd(mode, hd=hd, seconds=seconds or 15, input_seconds=input_seconds, refs=len(refs))
    if not pl._house_budget_ok(aid, usd):
        raise ent.QuotaExceeded("The monthly spend cap is reached — try again next period.")
    kind = "image" if mode == "static" else "video"
    res = ent.reserve(aid, kind, 1, quality=quality_of(mode, hd), byo=False,
                      duration_s=max(1, seconds or 15) if kind == "video" else ent.VIDEO_BLOCK_SECONDS,
                      meta={"route": f"remix/{mode}", "brand": brand})
    rid = "x" + _rand.token_hex(10)
    rec = {"mode": mode, "brand": brand, "prompt": prompt, "script": script if mode == "clone" else "",
           "sourceId": source_id, "sourceUrl": source_url, "refIds": refs, "seconds": seconds or None,
           "hd": bool(hd), "aspect": aspect if aspect in (STATIC_ASPECTS + CLONE_ASPECTS) else "",
           "keepAudio": bool(keep_audio), "language": language if _LANG_RE.match(language or "") else "en",
           "rightsConfirmed": bool(rights_confirmed) or mode == "static", "compliance": comp,
           "status": "queued", "stage": "submit", "sub": None, "result": None, "reservationId": res.id,
           "creditsReserved": res.credits, "creditsUsed": None, "spendUsd": 0.0, "pollErrors": 0,
           "createdAt": time.time(), "error": None}
    try:
        pl._store().put_record(RUNS, rid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"run_id": rid}, aid, max_attempts=3, idempotency_key=f"remix:{rid}")
    except Exception:
        ent.release(res, note="the remix could not be queued")
        raise
    rec["jobId"] = job["id"]
    pl._store().put_record(RUNS, rid, rec, aid)
    return {**public({**rec, "id": rid}), "job_id": job["id"]}


def delete(aid: str, rid: str) -> bool:
    """Hide a run from the list (its result stays in the gallery). A run still running keeps
    running; its credits follow the job's own settlement."""
    rec = get(aid, rid)
    if not rec:
        return False
    rec["status"] = "deleted"
    _put(rec, rid, aid)
    return True


# --------------------------------------------------------------------------- #
# Uploaded videos (the reference for a clone, the own clip for a restyle)
# --------------------------------------------------------------------------- #
def is_mp4(data: bytes) -> bool:
    """An ISO base-media file (MP4 / MOV family): the ``ftyp`` box at offset 4."""
    return len(data) > 64 and data[4:8] == b"ftyp"


def probe_seconds(data: bytes) -> float:
    """Container duration of ``data`` (0.0 when ffmpeg cannot read it or is missing)."""
    from .assemble import probe_duration

    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return float(probe_duration(tmp) or 0.0)
    except Exception as e:
        _log.info("video probe failed: %s", type(e).__name__)
        return 0.0
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# The job
# --------------------------------------------------------------------------- #
@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    aid = pl._aid(ctx.account_id)
    rid = str((ctx.payload or {}).get("run_id") or "")
    rec = get(aid, rid) if _ID_RE.match(rid) else None
    if not rec:
        raise jobs.PermanentError("unknown remix")
    if rec.get("status") == "ready":
        return public(rec)
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "the remix failed")
    try:
        return _tick(ctx, rec, rid, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        _fail(rec, rid, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:                 # the detail goes to the server log, never to the person
            _log.error("remix %s failed: %s: %s", rid, type(e).__name__, str(e)[:500], exc_info=True)
            msg = "the remix could not be made; the reserved credits were returned"
            _fail(get(aid, rid) or rec, rid, aid, msg)
            raise jobs.PermanentError(msg) from None
        raise


def _load_image(image_id: str) -> Optional[tuple]:
    from .. import gallery

    data = gallery.load_image(image_id) if image_id else None
    return (data, "image/png") if data else None


def _tick(ctx: jobs.JobContext, rec: dict, rid: str, aid: str) -> dict:
    from ..providers import video_router as vr

    p = _provider()
    key = vr.house_key(p)
    mode = rec.get("mode")
    rec["status"] = "running"
    if rec.get("stage") == "submit":
        if not key or not _model_for(p, mode):
            raise jobs.PermanentError("the remix engine is not available right now")
        ctx.progress(5, "preparing the remix")
        try:
            sub, usd = _submit(p, key, rec, aid)
        except vr.ProviderRejected as e:
            _log.info("remix engine refused %s: %s", rid, type(e).__name__)
            raise jobs.PermanentError("the engine refused this remix — try another prompt or source")
        pl._record_spend(aid, usd)                 # the vendor bills from the submit on
        rec.update(spendUsd=round(float(rec.get("spendUsd") or 0) + usd, 4), sub=sub.to_dict(), stage="poll")
        _put(rec, rid, aid)
        raise jobs.Reschedule(pl.POLL_S, "waiting for the remix")

    if rec.get("stage") == "poll":
        try:
            res_ = p.poll(vr.Submitted.from_dict(rec["sub"]), key)
        except vr.ProviderRejected as e:
            _log.info("remix engine rejected the poll of %s: %s", rid, type(e).__name__)
            raise jobs.PermanentError("the engine refused this remix")
        except Exception as e:                      # transient: poll again next tick, within bounds
            rec["pollErrors"] = int(rec.get("pollErrors") or 0) + 1
            _log.warning("remix poll failed for %s: %s", rid, type(e).__name__)
            _put(rec, rid, aid)
            if rec["pollErrors"] >= pl.MAX_POLL_ERRORS:
                raise jobs.PermanentError("the remix engine did not answer")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the remix")
        if res_.state == "pending":
            _put(rec, rid, aid)
            ctx.progress(min(85, 20 + 5 * (ctx.attempt + 1)), "waiting for the remix")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the remix")
        if res_.state != "done" or not res_.url:
            _log.info("remix %s failed upstream: %s", rid, (res_.error or "")[:120])
            raise jobs.PermanentError("the engine could not make this remix — try another prompt or source")
        ctx.progress(90, "saving the remix")
        rec["resultUrl"], rec["stage"] = res_.url, "store"

    if rec.get("stage") != "store":
        raise jobs.PermanentError("the remix lost its state")
    data = _fetch(rec.get("resultUrl") or "")
    saved = _store_result(mode, data, aid)
    if not saved:
        raise jobs.PermanentError("the remix could not be saved")
    rec["result"] = saved
    return _finish(rec, rid, aid)


def _submit(p, key: str, rec: dict, aid: str):
    """Load the source (and reference pictures) from the gallery, check the house ceiling
    for this exact submit and start the engine. Returns ``(Submitted, usd)``."""
    from .. import gallery

    mode = rec.get("mode")
    refs = [img for img in (_load_image(r) for r in rec.get("refIds") or []) if img]
    res = "1080p" if rec.get("hd") else "720p"
    if mode == "static":
        src = _load_image(rec.get("sourceId") or "")
        if not src:
            raise jobs.PermanentError("the source picture is gone")
        usd = p.image_edit_cost_usd("2k", 1 + len(refs))
        if not pl._house_budget_ok(aid, usd):
            raise jobs.PermanentError("the monthly spend cap is reached")
        return p.submit_image_edit([src] + refs, rec.get("prompt") or "", key, aspect=rec.get("aspect") or "",
                                   resolution="2k"), usd
    video = gallery.load_video(rec.get("sourceId") or "")
    if not video:
        raise jobs.PermanentError("the source video is gone")
    if mode == "clone":
        secs = p.clone_seconds(int(rec.get("seconds") or 15))
        usd = p.clone_cost_usd(secs, res)
        if not pl._house_budget_ok(aid, usd):
            raise jobs.PermanentError("the monthly spend cap is reached")
        return p.submit_clone(video, rec.get("prompt") or "", key, script=rec.get("script") or "", seconds=secs,
                              resolution=res, aspect=rec.get("aspect") or "9:16",
                              language=_language_name(rec.get("language")), reference_images=refs), usd
    inp = probe_seconds(video)
    out_s = int(rec.get("seconds") or 0)
    usd = p.restyle_cost_usd(inp, out_s, res)
    if not pl._house_budget_ok(aid, usd):
        raise jobs.PermanentError("the monthly spend cap is reached")
    return p.submit_video_edit(video, rec.get("prompt") or "", key, seconds=out_s, resolution=res,
                               keep_audio=bool(rec.get("keepAudio", True)), reference_images=refs), usd


def _language_name(code: Optional[str]) -> str:
    return {"en": "English", "ro": "Romanian", "el": "Greek", "fr": "French", "de": "German", "es": "Spanish",
            "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish"}.get((code or "en")[:2].lower(), "")


def _fetch(url: str) -> bytes:
    from .fetch import fetch_media

    if not str(url or "").startswith("https://"):
        return b""
    try:
        return fetch_media(url) or b""               # untrusted url: https + netguard, no key
    except Exception as e:
        _log.warning("remix download failed: %s", type(e).__name__)
        return b""


def _store_result(mode: str, data: bytes, aid: str) -> Optional[dict]:
    """AI-marked (Art. 50(2)) and saved to the account's gallery. A clone is new synthetic
    footage (``trainedAlgorithmicMedia``); a static remix or a restyle edits the account's
    own media (``compositeSynthetic``)."""
    from .. import gallery

    if not data:
        return None
    source = "trainedAlgorithmicMedia" if mode == "clone" else "compositeSynthetic"
    if mode == "static":
        saved = gallery.save(pl._mark(data, source), account_id=aid)
        return {"id": saved[0], "url": saved[1], "kind": "image"} if saved else None
    if len(data) < 1000 or not is_mp4(data):
        return None
    saved = gallery.save_video(pl._mark(data, source), account_id=aid)
    return {"id": saved[0], "url": saved[1], "kind": "video"} if saved else None


def _finish(rec: dict, rid: str, aid: str) -> dict:
    from .. import entitlements as ent

    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    credits_ = 0
    if res is not None and res.status == "reserved":
        ent.commit(res, used_units=1, ref=f"remix/{rec.get('mode')}:{rid}")
        credits_ = res.credits
    rec.update(status="ready", stage="done", creditsUsed=credits_, error=None, sub=None, resultUrl=None)
    return public(_put(rec, rid, aid))


def _fail(rec: dict, rid: str, aid: str, error: str) -> None:
    from .. import entitlements as ent

    try:
        res = ent.get_reservation(aid, rec.get("reservationId") or "")
        if res is not None and res.status == "reserved":
            ent.release(res, note="the remix failed")
    except Exception as e:
        _log.error("releasing the credits of remix %s failed: %s", rid, e)
    rec.update(status="failed", stage="done", error=str(error)[:300], creditsUsed=0, sub=None)
    try:
        _put(rec, rid, aid)
    except Exception as e:
        _log.error("remix %s could not be marked failed: %s", rid, e)
