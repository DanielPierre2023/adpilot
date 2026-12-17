"""The video render pipeline: reserve -> ``video.render`` job (shots, assembly) -> commit.

Records (tenant-scoped, adpilot/store/records.py):

* ``creative_docs/<docId>`` (kind ``video``) — the editable :class:`VideoDoc`.
* ``video_renders/<renderId>`` — one render: the doc snapshot it renders, the shot
  plan (per scene: hash, provider, remote ref, status, clip id), the reservation,
  the key source (``house`` | ``byo``) and the result.
* ``video_meta/<docId>`` — the doc's latest render pointer + outputs (for lists).

Flow::

    out = start_render(doc_dict, account_id, initial=True)   # reserves credits, enqueues
    # job "video.render" ticks: submit shots -> poll (jobs.Reschedule while waiting)
    #   -> download (netguard) -> store clips -> assemble every output aspect -> store
    #   -> commit the reservation for the seconds actually generated

Billing (entitlements): generated shots are reserved per started 15 s block of the
seconds that need generating, at the document's quality. A shot no provider could
make falls back to a still/brand-colour scene and is NOT billed; a render that
fails outright releases everything. Re-rendering after an edit only generates the
scenes whose shot inputs changed (prompt, start image, source, quality, aspect,
engine) or that the editor marked ``regenerate``; text, captions, music, voice,
order, trims and the end card are re-assembled for free. A ``motion`` render
(labelled motion graphic: stills + text, no AI footage) costs the ``motion`` weight
on first creation only.

BYO (R5): when the plan allows BYO and the account holds its own key for a provider
of the chosen quality, the render runs ONLY on the account's keys and draws from
the BYO cap; otherwise it runs ONLY on the house keys and draws credits. House-key
spend is recorded against the per-account and platform ceilings, and a shot that
would exceed either falls back instead of spending.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import secrets as _rand
import shutil
import tempfile
import time
from typing import Optional

from .. import jobs

_log = logging.getLogger("adpilot.video.pipeline")

RENDERS = "video_renders"
META = "video_meta"
JOB_KIND = "video.render"
POLL_S = 10.0
MAX_PROVIDER_TRIES = 3
MAX_POLL_ERRORS = 30                 # consecutive failed polls before a provider is given up
BLOCK = 15

# What a failed render tells the person: a stable code the studio can translate and a
# plain sentence. The Python exception behind an unexpected failure stays in the server
# log; it never reaches the render record, the video list or the API.
ERR_RENDER_FAILED = "render_failed"
ERR_RENDER_TIMEOUT = "render_timeout"
ERROR_MESSAGES = {
    ERR_RENDER_FAILED: "The video could not be rendered. The reserved credits were returned; please try again.",
    ERR_RENDER_TIMEOUT: ("The video engine took too long to answer. The reserved credits were returned; "
                         "please try again."),
}
# "TypeError: ...", "adpilot.x.FooError: ..." — the shape of a raw exception string
_RAW_EXC = re.compile(r"^\s*(?:[A-Za-z_]\w*\.)*([A-Za-z_]\w*(?:Error|Exception|Exit|Interrupt|Warning))\s*:")


def _store():
    from ..store import get_store

    return get_store()


def _aid(account_id: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(account_id)


def blocks(seconds: float) -> int:
    return int(math.ceil(max(0.0, float(seconds)) / BLOCK - 1e-9)) if seconds > 0 else 0


def scene_hash(scene: dict, doc: dict) -> str:
    """What a generated shot depends on. Text/captions/audio/trim/duration are not in
    it: those are applied in assembly, so editing them never re-generates footage."""
    key = {"prompt": scene.get("prompt") or "", "asset": scene.get("asset_id") or "",
           "source": scene.get("source") or "generated", "quality": doc.get("quality") or "standard",
           "aspect": doc.get("aspect") or "9:16", "engine": doc.get("engine") or ""}
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:32]


def _owned(media_id: Optional[str], aid: str) -> bool:
    from .. import gallery

    return bool(media_id) and gallery.owner_of(media_id) == aid


def shots_needed(doc: dict, aid: str) -> list[dict]:
    """Scenes whose footage must be (re)generated: [{sid, index, hash, seconds}]."""
    if (doc.get("quality") or "standard") == "motion":
        return []
    out = []
    for i, sc in enumerate(doc.get("scenes") or []):
        if (sc.get("source") or "generated") != "generated":
            continue
        h = scene_hash(sc, doc)
        reuse = (not sc.get("regenerate") and sc.get("clip_hash") == h and _owned(sc.get("clip_id"), aid))
        if not reuse:
            need = float(sc.get("trim_start") or 0) + float(sc.get("duration") or 0)
            out.append({"sid": sc.get("sid") or f"i{i}", "index": i, "hash": h, "seconds": round(need, 2)})
    return out


# --------------------------------------------------------------------------- #
# Start
# --------------------------------------------------------------------------- #
def start_render(doc: dict, account_id: Optional[str], *, initial: bool = False,
                 idempotency_key: Optional[str] = None) -> dict:
    """Reserve credits for ``doc``'s render and queue the job. Raises EntitlementError
    (402/403/503) before anything is queued when the account may not render."""
    from .. import accounts
    from .. import entitlements as ent
    from ..providers import video_router as vr

    aid = _aid(account_id)
    acct = accounts.get_or_create(aid)
    quality = doc.get("quality") or "standard"
    shots = shots_needed(doc, aid)
    plan = ent.plan(ent.plan_of(aid))
    source = "house"
    if quality != "motion" and plan["byo"] and vr.byo_available(quality, acct):
        source = "byo"
    if quality == "motion":
        units = blocks(float(doc.get("duration") or 0)) if initial else 0
        res = ent.reserve(aid, "video", units, quality="motion", duration_s=BLOCK,
                          meta={"route": "video", "doc": doc["id"]}, idempotency_key=idempotency_key)
    else:
        units = blocks(sum(s["seconds"] for s in shots))
        res = ent.reserve(aid, "video", units, quality=quality, duration_s=BLOCK, byo=(source == "byo"),
                          meta={"route": "video", "doc": doc["id"]}, idempotency_key=idempotency_key)
    rid = "r" + _rand.token_hex(11)
    rec = {"docId": doc["id"], "docVersion": doc.get("version"), "doc": doc, "status": "queued",
           "stage": "shots", "quality": quality, "source": source, "engine": doc.get("engine") or "",
           "reservationId": res.id, "unitsReserved": res.units, "creditsReserved": res.credits,
           "shots": [{**s, "status": "pending", "tries": [], "sub": None, "clipId": None,
                      "clipSeconds": None, "provider": "", "error": ""} for s in shots],
           "createdAt": time.time(), "result": None, "error": None}
    try:
        _store().put_record(RENDERS, rid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"render_id": rid}, aid, max_attempts=3,
                           idempotency_key=f"render:{rid}")
    except Exception:
        ent.release(res, note="video render could not be queued")
        raise
    _put_meta(aid, doc, status="rendering", jobId=job["id"], renderId=rid, error=None, errorCode=None)
    return {"job_id": job["id"], "render_id": rid, "credits_reserved": res.credits,
            "byo": source == "byo", "shots_to_generate": len(shots), "quality": quality}


def save_storyboard(doc: dict, account_id: Optional[str]) -> None:
    """List ``doc`` under Videos as a storyboard awaiting its first render: no reservation,
    no job. POST /videos/{id}/render turns it into a (billed) render later."""
    _put_meta(_aid(account_id), doc, status="storyboard")


def _put_meta(aid: str, doc: dict, **fields) -> None:
    s = _store()
    try:
        cur = s.get_record(META, doc["id"], aid) or {}
        cur.pop("id", None), cur.pop("accountId", None), cur.pop("updatedAt", None)
        cur.update({"docId": doc["id"], "title": doc.get("title") or "", "brand": doc.get("brand") or "",
                    "quality": doc.get("quality"), "aspect": doc.get("aspect")}, **fields)
        s.put_record(META, doc["id"], cur, aid)
    except Exception as e:
        _log.warning("video meta write failed for %s: %s", doc.get("id"), e)


def get_meta(doc_id: str, account_id: Optional[str]) -> Optional[dict]:
    from ..store.records import RecordError

    try:
        return _store().get_record(META, doc_id, _aid(account_id))
    except RecordError:
        return None


def get_render(render_id: str, account_id: Optional[str]) -> Optional[dict]:
    from ..store.records import RecordError

    try:
        return _store().get_record(RENDERS, render_id, _aid(account_id))
    except RecordError:
        return None


def reconcile(render_id: str, account_id: Optional[str]) -> Optional[dict]:
    """If the render's job ended as failed without the handler finishing (its runner
    died on the last attempt), release the reservation and mark it failed."""
    aid = _aid(account_id)
    rec = get_render(render_id, aid)
    if not rec or rec.get("status") in ("succeeded", "failed"):
        return rec
    meta = get_meta(rec["docId"], aid) or {}
    job = jobs.get(meta.get("jobId") or "", aid) if meta.get("renderId") == render_id else None
    if job and job.get("status") == "failed":
        return _fail(rec, aid, job.get("error") or ERROR_MESSAGES[ERR_RENDER_FAILED])
    return rec


# --------------------------------------------------------------------------- #
# The job
# --------------------------------------------------------------------------- #
def _save(rec: dict, aid: str) -> dict:
    data = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(RENDERS, rec["id"], data, aid)


def _claim_settlement(rec: dict, aid: str) -> Optional[bool]:
    """Exactly one of {commit, release} may settle a render's reservation, even when a
    status read (reconcile) and the job, or two status reads, race. An atomic counter
    decides: True = this caller settles; False = already settled; None = the store is
    unreachable (settle nothing now; the next read or retry tries again)."""
    try:
        return int(_store().add_counter(RENDERS, rec["id"], "settled", 1, aid)) == 1
    except Exception as e:
        _log.error("settlement claim for render %s failed: %s", rec.get("id"), e)
        return None


def error_code(raw) -> Optional[str]:
    """The message code of a stored failure text (None: an authored sentence)."""
    s = str(raw or "").strip()
    if not s:
        return None
    m = _RAW_EXC.match(s)
    if m and m.group(1) == "PermanentError":       # the job runner's wrapper of an authored message
        return error_code(s[m.end():])
    if m:
        return ERR_RENDER_FAILED
    if s in ERROR_MESSAGES.values():
        return next(k for k, v in ERROR_MESSAGES.items() if v == s)
    if s in (jobs.FAILED_MESSAGE, jobs.RETRY_MESSAGE):   # the job runner's plain failure text
        return ERR_RENDER_FAILED
    if "waited too long" in s:
        return ERR_RENDER_TIMEOUT
    return None


def public_error(raw) -> Optional[str]:
    """The failure text an API client may see. A raw Python exception (``TypeError:
    list indices ...``), also one stored by an older release, becomes the plain
    sentence of its code; an authored message (``the house spend ceiling is reached``)
    is kept, without the job runner's ``PermanentError:`` prefix."""
    s = str(raw or "").strip()
    if not s:
        return None
    m = _RAW_EXC.match(s)
    if m and m.group(1) == "PermanentError":
        return public_error(s[m.end():]) or ERROR_MESSAGES[ERR_RENDER_FAILED]
    code = error_code(s)
    if code:
        return ERROR_MESSAGES[code]
    return s[:300]


def _fail(rec: dict, aid: str, error: str, code: Optional[str] = None) -> dict:
    """Mark the render failed and release its reservation (once). ``error`` is stored
    as :func:`public_error` shows it, with its message ``code``."""
    from .. import entitlements as ent

    claim = _claim_settlement(rec, aid)
    if claim is None:
        return rec
    try:
        res = ent.get_reservation(aid, rec.get("reservationId") or "") if claim else None
        if res:
            ent.release(res, note="video render failed")
    except Exception as e:
        _log.error("releasing the reservation of render %s failed: %s", rec.get("id"), e)
    code = code or error_code(error)
    msg = public_error(error) or ERROR_MESSAGES[ERR_RENDER_FAILED]
    rec = _save({**rec, "status": "failed", "error": msg, "errorCode": code}, aid)
    _put_meta(aid, rec.get("doc") or {"id": rec["docId"]}, status="failed", error=msg, errorCode=code)
    return rec


def fail_unexpected(rec: dict, aid: str, exc: BaseException, what: str = "render") -> dict:
    """An exception nobody planned for ended the render on its last attempt: the
    detail (type, message, traceback) goes to the server log only; the record gets
    the ``render_failed`` code and its plain sentence, and the reservation is released."""
    _log.error("video %s %s failed: %s: %s", what, rec.get("id"), type(exc).__name__, str(exc)[:500],
               exc_info=(type(exc), exc, exc.__traceback__))
    return _fail(rec, aid, ERROR_MESSAGES[ERR_RENDER_FAILED], code=ERR_RENDER_FAILED)


@jobs.register(JOB_KIND)
def run_render(ctx: jobs.JobContext) -> dict:
    aid = _aid(ctx.account_id)
    rid = str((ctx.payload or {}).get("render_id") or "")
    rec = get_render(rid, aid)
    if not rec:
        raise jobs.PermanentError("unknown render")
    if rec.get("status") == "succeeded":
        return rec.get("result") or {}
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "render failed")
    try:
        return _tick(ctx, rec, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        _fail(rec, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:
            fail_unexpected(get_render(rid, aid) or rec, aid, e)
            # the job's own error is the same plain sentence, not the exception text
            raise jobs.PermanentError(ERROR_MESSAGES[ERR_RENDER_FAILED]) from None
        _log.warning("video render %s attempt %s failed (retrying): %s: %s", rid, ctx.attempt,
                     type(e).__name__, str(e)[:300], exc_info=True)
        raise


def _tick(ctx: jobs.JobContext, rec: dict, aid: str) -> dict:
    from .. import accounts

    acct = accounts.get_or_create(aid)
    rec["status"] = "running"
    shots = rec.get("shots") or []
    if rec.get("stage") == "shots" and shots:
        waiting = _advance_shots(rec, acct, aid)
        rec = _save(rec, aid)
        done = sum(1 for s in shots if s["status"] in ("done", "degraded"))
        ctx.progress(5 + int(60 * done / max(1, len(shots))),
                     f"generating shots {done}/{len(shots)}")
        if waiting:
            raise jobs.Reschedule(POLL_S, "waiting for the video provider")
    rec["stage"] = "assemble"
    rec = _save(rec, aid)
    ctx.progress(70, "assembling")
    result = _assemble_and_store(rec, acct, aid, ctx)
    return result


def _advance_shots(rec: dict, acct: dict, aid: str) -> bool:
    """Submit / poll / download each pending shot once. True while any is in flight."""
    from ..providers import video_router as vr

    doc = rec["doc"]
    quality, source = rec["quality"], rec["source"]
    preferred = rec.get("engine") or accounts_pref(acct)
    chain = vr.provider_chain(quality, preferred=preferred, account=acct, source=source)
    waiting = False
    for shot in rec["shots"]:
        if shot["status"] in ("done", "degraded"):
            continue
        if shot["status"] == "submitted" and shot.get("sub"):
            sub = vr.Submitted.from_dict(shot["sub"])
            try:
                p = vr.get_provider(sub.provider)
                key = vr.key_for(p, acct, source)
                res = p.poll(sub, key)
            except vr.ProviderRejected as e:
                res = vr.PollResult("failed", error=str(e))
            except Exception as e:                      # transient: poll again next tick ...
                _log.warning("poll failed for render %s: %s", rec["id"], type(e).__name__)
                shot["pollErrors"] = int(shot.get("pollErrors") or 0) + 1
                if shot["pollErrors"] < MAX_POLL_ERRORS:
                    waiting = True
                    continue
                # ... but a provider that keeps erroring is abandoned for the next one
                res = vr.PollResult("failed", error=f"{sub.provider}: polling kept failing ({type(e).__name__})")
            if res.state == "pending":
                shot["pollErrors"] = 0
                waiting = True
                continue
            if res.state == "done":
                try:
                    data = p.download(sub, res, key)
                    _store_clip(shot, data, sub, aid)
                    continue
                except Exception as e:
                    res = vr.PollResult("failed", error=f"download: {type(e).__name__}: {str(e)[:150]}")
            shot["tries"].append(sub.provider)
            shot["error"] = res.error[:300]
            shot["status"], shot["sub"], shot["pollErrors"] = "pending", None, 0
        # pending: (re)submit to the next provider that has not failed this shot
        if len(shot["tries"]) >= MAX_PROVIDER_TRIES:
            shot["status"] = "degraded"
            continue
        cands = [p for p in chain if p.name not in shot["tries"]]
        if not cands:
            shot["status"] = "degraded"
            shot["error"] = shot.get("error") or "no video provider is configured for this quality"
            continue
        p = cands[0]
        sc = _scene_of(doc, shot)
        if sc is None:                                   # the snapshot lost the scene: never bill it
            shot["status"], shot["error"] = "degraded", "the scene is no longer in the render"
            continue
        seconds = p.clip_seconds(shot["seconds"], quality)
        if source == "house" and not _house_budget_ok(aid, p.cost_usd(seconds, quality)):
            shot["status"] = "degraded"
            shot["error"] = "the house spend ceiling is reached"
            continue
        image, mime = _start_image(sc, aid, doc.get("aspect") or "9:16")
        spec = vr.ShotSpec(prompt=sc.get("prompt") or "", duration_s=shot["seconds"],
                           aspect=doc.get("aspect") or "9:16", quality=quality, image=image, image_mime=mime)
        try:
            sub = p.submit(spec, vr.key_for(p, acct, source))
        except Exception as e:
            shot["tries"].append(p.name)
            shot["error"] = str(e)[:300] if isinstance(e, vr.ProviderError) else type(e).__name__
            waiting = True                               # try the next provider next tick
            continue
        if source == "house":
            _record_spend(aid, p.cost_usd(sub.seconds, quality))
        shot.update(status="submitted", sub=sub.to_dict(), provider=p.name, error="")
        waiting = True
    return waiting


def _as_int(v, default: int = -1) -> int:
    """A whole number read back from the store. Convex keeps every JSON number as a
    float64, so an index written as ``0`` comes back as ``0.0``; using that as a list
    index raised ``TypeError: list indices must be integers or slices, not float`` and
    failed every render on the live store. Non-numbers give ``default``."""
    if isinstance(v, bool):
        return default
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return int(f) if math.isfinite(f) else default


def _scene_of(doc: dict, shot: dict) -> Optional[dict]:
    """The scene of ``doc`` a planned shot generates: by its ``sid`` (stable), else by
    its position (an int, also when the store returned it as a float). None if gone."""
    scenes = list(doc.get("scenes") or [])
    sid = shot.get("sid")
    for i, sc in enumerate(scenes):
        if isinstance(sc, dict) and (sc.get("sid") or f"i{i}") == sid:
            return sc
    i = _as_int(shot.get("index"))
    sc = scenes[i] if 0 <= i < len(scenes) else None
    return sc if isinstance(sc, dict) else None


def accounts_pref(acct: dict) -> str:
    return ((acct or {}).get("providers") or {}).get("video") or ""


def _start_image(scene: dict, aid: str, aspect: str = "") -> tuple[Optional[bytes], str]:
    """The scene's start frame (image-to-video) — only an asset this account owns — fitted
    to the output ``aspect`` (blur fill when the picture's aspect differs), so the model
    generates the clip at the aspect the spot is cut to and nothing is cropped away."""
    from .. import gallery
    from .assemble import BASE_DIMS
    from .fit import fit_image

    aid_ = scene.get("asset_id")
    if not aid_ or not _owned(aid_, aid):
        return None, "image/png"
    data = gallery.load_image(aid_)
    if not data:
        return None, "image/png"
    W, H = BASE_DIMS.get(aspect or "", (0, 0))
    if W and H:
        fitted = fit_image(data, W, H)             # also caps the size (providers cap inline images)
        if fitted:
            return fitted, "image/jpeg"
    try:                                           # providers cap inline images (Runway: 5 MB)
        import io

        from PIL import Image

        with Image.open(io.BytesIO(data)) as im:
            im = im.convert("RGB")
            im.thumbnail((1920, 1920))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=90)
            return buf.getvalue(), "image/jpeg"
    except Exception:
        return None, "image/png"


def _house_budget_ok(aid: str, usd: float) -> bool:
    from .. import entitlements as ent
    from .. import usage

    try:
        if ent.house_budget_units(aid, 1, usd) < 1:
            return False
        return usage.remaining() >= usd
    except Exception:
        return False


def _record_spend(aid: str, usd: float) -> None:
    from .. import entitlements as ent
    from .. import usage

    ent.record_house_spend(aid, usd)
    try:
        usage.add_usage(usd, 0)
    except Exception:
        pass


def _store_clip(shot: dict, data: bytes, sub, aid: str) -> None:
    from .. import gallery
    from .assemble import probe_duration

    if not data or len(data) < 1000:
        raise ValueError("empty clip")
    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        secs = probe_duration(tmp)
    finally:
        os.unlink(tmp)
    if secs <= 0:
        raise ValueError("the provider returned an unreadable video")
    # EU AI Act Art. 50(2): a generated clip is stored (and reachable by URL) on its own,
    # so it carries the machine-readable marking too
    saved = gallery.save_video(_mark(data, "trainedAlgorithmicMedia"), account_id=aid)
    if not saved:
        raise RuntimeError("could not store the clip")
    shot.update(status="done", clipId=saved[0], clipSeconds=round(secs, 3), error="")


# --------------------------------------------------------------------------- #
# Assembly
# --------------------------------------------------------------------------- #
def brand_font(b) -> str:
    """The brand's headline family for a clip's text, as the stills pick it: the brand's
    declared web font when it is available (cached once, like a still's), else the
    closest bundled style. Default Inter."""
    declared = list(getattr(b, "fonts", None) or []) if b is not None else []
    if not declared:
        return "Inter"
    try:
        from ..render import fonts, webfonts

        try:
            webfonts.ensure_families(declared, limit=2)
        except Exception:
            pass
        head, _body = fonts.brand_families(declared)
        return head or "Inter"
    except Exception:
        return "Inter"


def _brand_kit(doc: dict, acct: dict, aid: str):
    from .. import entitlements as ent
    from .. import gallery
    from ..config import load_brands
    from .assemble import BrandKit

    b = None
    try:
        b = load_brands(account_id=aid).get(doc.get("brand") or "")
    except Exception:
        b = None
    kit = BrandKit(name=(getattr(b, "name", "") or doc.get("brand") or "")[:40],
                   watermark=bool(ent.plan(ent.plan_of(aid)).get("watermark")),
                   font_family=(doc.get("caption_style") or {}).get("font_family") or brand_font(b))
    if b is not None:
        try:
            kit.primary, kit.accent = b.primary_color, b.accent_color
        except Exception:
            pass
    logo_id = (doc.get("end_card") or {}).get("logo_asset_id")
    if logo_id and _owned(logo_id, aid):
        kit.logo_png = gallery.load_image(logo_id)
    if not kit.logo_png and b is not None:
        try:                                 # the website's logo in any format, found whatever it takes
            from ..render.logo import ensure_brand_logo

            lid = ensure_brand_logo(b, aid)
            if lid:
                kit.logo_png = gallery.load_image(lid)
        except Exception:
            pass
        if not kit.logo_png and getattr(b, "logo_url", None):
            kit.logo_png = _brand_logo_png(b.logo_url, aid)
    return kit


def _brand_logo_png(url: str, account_id: Optional[str] = None) -> Optional[bytes]:
    """The brand's own logo (its ``logo_url``) as PNG bytes, fetched through netguard
    by the image composer's loader (SSRF-guarded, cached, size-bounded); None on any
    failure, so the spot falls back to the brand-name wordmark."""
    import io

    try:
        from ..generate.compose import _load_logo

        im = _load_logo(url, 600, account_id)
        if im is None:
            return None
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def _tts_file(text: str, doc: dict, acct: dict, workdir: str, name: str, *, byo_ok: bool,
              house_ok: bool = True) -> Optional[str]:
    """Voice-over audio for ``text``. The account's own TTS key is used when the plan
    allows BYO; the house key only when ``house_ok`` — a render that runs on the
    account's own keys (BYO cap, no credits) never falls back to house TTS spend."""
    from . import tts

    p, _ = _tts_timed(text, doc, acct, workdir, name, byo_ok=byo_ok, house_ok=house_ok)
    return p


def _tts_timed(text: str, doc: dict, acct: dict, workdir: str, name: str, *, byo_ok: bool,
               house_ok: bool = True) -> tuple[Optional[str], Optional[list]]:
    """Like :func:`_tts_file`, plus the word times the provider returned (or None)."""
    from . import tts

    voice = (doc.get("audio") or {}).get("voice") or ""
    if not text or not voice:
        return None, None
    audio, words = None, None
    if byo_ok:
        audio, words = tts.synth_timed(text, voice, doc.get("language") or "en", source="byo", account=acct)
    if audio is None and house_ok:
        audio, words = tts.synth_timed(text, voice, doc.get("language") or "en", source="house", account=acct)
    if not audio:
        return None, None
    p = os.path.join(workdir, f"{name}.mp3")
    with open(p, "wb") as f:
        f.write(audio)
    return p, words


def _assemble_and_store(rec: dict, acct: dict, aid: str, ctx: jobs.JobContext) -> dict:
    from .. import entitlements as ent
    from .. import gallery
    from . import music as _music
    from .assemble import SceneInput, SpotInput, assemble

    doc = rec["doc"]
    by_sid = {s["sid"]: s for s in rec.get("shots") or []}
    byo_ok = bool(ent.plan(ent.plan_of(aid))["byo"])
    house_ok = rec.get("source") != "byo"          # a BYO render spends no house money
    work = tempfile.mkdtemp(prefix="adpilot-video-")
    try:
        scenes_in = []
        clip_updates = {}
        vo_any = False
        # what in this spot a generative model made (EU AI Act Art. 50(2) marking below)
        ai_parts = {"script"} if doc.get("script_ai", True) else set()
        for i, sc in enumerate(doc.get("scenes") or []):
            sid = sc.get("sid") or f"i{i}"
            si = SceneInput(duration=float(sc.get("duration") or 3), text=sc.get("text") or "",
                            color=sc.get("color") or "#0f172a", transition=sc.get("transition") or "cut",
                            trim_start=float(sc.get("trim_start") or 0))
            clip_id = None
            shot = by_sid.get(sid)
            if shot and shot["status"] == "done":
                clip_id = shot["clipId"]
                clip_updates[sid] = {"clip_id": shot["clipId"], "clip_hash": shot["hash"],
                                     "clip_duration": shot["clipSeconds"], "clip_engine": _alias(shot["provider"]),
                                     "regenerate": False}
            elif (sc.get("source") or "generated") == "generated" and not shot and _owned(sc.get("clip_id"), aid):
                clip_id = sc.get("clip_id")
            if clip_id:
                data = gallery.load_video(clip_id)
                if data:
                    p = os.path.join(work, f"clip{i}.mp4")
                    with open(p, "wb") as f:
                        f.write(data)
                    si.kind, si.path = "clip", p
                    ai_parts.add("footage")
            if si.kind != "clip" and sc.get("asset_id") and _owned(sc.get("asset_id"), aid):
                data = gallery.load_image(sc["asset_id"])
                if data:
                    p = os.path.join(work, f"still{i}.img")
                    with open(p, "wb") as f:
                        f.write(data)
                    si.kind, si.path = "image", p
                    if _is_ai_marked(data):            # a generated picture animated in the spot
                        ai_parts.add("image")
            if sc.get("voiceover"):
                si.voiceover_path, si.words = _tts_timed(sc["voiceover"], doc, acct, work, f"vo{i}",
                                                         byo_ok=byo_ok, house_ok=house_ok)
                vo_any = vo_any or bool(si.voiceover_path)
            scenes_in.append(si)
        whole_vo = None
        if not vo_any and (doc.get("audio") or {}).get("voiceover_text"):
            whole_vo = _tts_file(doc["audio"]["voiceover_text"], doc, acct, work, "vo", byo_ok=byo_ok,
                                 house_ok=house_ok)
        if vo_any or whole_vo:
            ai_parts.add("voice")                   # synthetic speech (text-to-speech)
        total = sum(s.duration for s in scenes_in) + float((doc.get("end_card") or {}).get("duration") or 0)
        audio = doc.get("audio") or {}
        music_path = _music.track_path(audio.get("music_track") or "", total, work)
        ec = doc.get("end_card")
        outputs = list(dict.fromkeys(doc.get("outputs") or [doc.get("aspect") or "9:16"]))[:4]
        results = {}
        for n, aspect in enumerate(outputs):
            pct = 72 + int(25 * n / max(1, len(outputs)))
            ctx.progress(pct, f"rendering {aspect}")

            def _beat(_pct=pct, _aspect=aspect):     # keeps the job lease alive between ffmpeg steps
                ctx.progress(_pct, f"rendering {_aspect}")
            spot = SpotInput(scenes=scenes_in, kit=_brand_kit(doc, acct, aid), aspect=aspect,
                             quality=doc.get("quality") or "standard",
                             end_card=dict(ec) if ec else None, captions=doc.get("captions") or [],
                             caption_style=doc.get("caption_style") or {}, music_path=music_path,
                             music_volume=float(audio.get("music_volume", 0.22)), voiceover_path=whole_vo,
                             language=str(doc.get("language") or ""))
            out = os.path.join(work, f"out-{n}.mp4")
            info = assemble(spot, os.path.join(work, f"a{n}"), out, on_step=_beat)
            # EU AI Act Art. 50(2): a finished spot with any generated element (the
            # script, AI footage, a generated still, the synthetic voice-over) is marked
            # in the file, and so is its poster frame
            with open(out, "rb") as f:
                data = f.read()
                saved = gallery.save_video(_mark(data) if ai_parts else data, account_id=aid)
            if not saved:
                raise RuntimeError("could not store the rendered video")
            with open(info["poster"], "rb") as f:
                data = f.read()
                poster = gallery.save(_mark(data) if ai_parts else data, account_id=aid)
            results[aspect] = {"video_id": saved[0], "url": saved[1],
                               "poster_id": poster[0] if poster else None,
                               "poster_url": poster[1] if poster else None,
                               "duration": info["duration"], "width": info["width"], "height": info["height"],
                               "captions": info.get("captions") or {}}
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # bill what was actually generated (degraded shots are free); motion is all-or-nothing
    res = ent.get_reservation(aid, rec.get("reservationId") or "")
    if rec["quality"] == "motion":
        used = res.units if res else 0
    else:
        gen_secs = sum(_billable_seconds(s) for s in rec.get("shots") or [] if s["status"] == "done")
        used = min(res.units if res else 0, blocks(gen_secs))
    claim = _claim_settlement(rec, aid)
    if claim is None:
        raise RuntimeError("the billing store is unavailable")      # retried by the job
    if res and claim:
        ent.commit(res, used_units=used, ref=f"video:{rec['docId']}:{rec['id']}")
    credits = int(round(res.per_unit * used)) if (res and res.status == "committed") else 0
    degraded = [s["sid"] for s in rec.get("shots") or [] if s["status"] == "degraded"]
    first = results[outputs[0]]
    result = {"doc_id": rec["docId"], "render_id": rec["id"], "outputs": results,
              "video_id": first["video_id"], "video_url": first["url"], "poster_url": first["poster_url"],
              "credits_used": credits, "byo": rec["source"] == "byo", "degraded_scenes": degraded,
              "voiceover": "on" if (vo_any or whole_vo) else
              ("skipped" if (doc.get("audio") or {}).get("voice") else "off"),
              "captions": first.get("captions") or {},
              "provenance": _provenance_record(ai_parts)}
    new_version = _write_clips_back(rec["docId"], clip_updates, aid)
    if new_version:
        result["doc_version"] = new_version
    rec.update(status="succeeded", stage="done", result=result)
    _save(rec, aid)
    _put_meta(aid, doc, status="ready", outputs=results, videoId=first["video_id"],
              posterUrl=first["poster_url"], error=None, errorCode=None, renderedAt=time.time())
    return result


def _mark(data: bytes, source: str = "compositeSynthetic") -> bytes:
    """``data`` (MP4, PNG or JPEG) with the IPTC XMP AI marking embedded
    (shield/provenance.py; C2PA too when a certificate is configured). An MP4 gets a
    top-level XMP ``uuid`` box appended, so ``mdat`` never moves. Unknown formats and
    marking errors return the bytes unchanged: marking never fails a render."""
    from ..shield import provenance

    try:
        return provenance.mark_bytes(data, source=source)
    except Exception as e:                 # mark_bytes already swallows format errors
        _log.warning("AI marking failed: %s", type(e).__name__)
        return data


def _is_ai_marked(data: bytes) -> bool:
    from ..shield import provenance

    return provenance.digital_source_type(data) is not None


def _provenance_record(ai_parts: set) -> dict:
    """The machine-readable record of a rendered spot (the API and the studio pass it
    on). ``ai_parts`` lists what a generative model made: script, footage, image, voice."""
    from ..shield import provenance

    if not ai_parts:
        return provenance.record("video", ai_generated=False)
    out = provenance.media_record("video")
    out["ai_elements"] = sorted(ai_parts)
    return out


def _billable_seconds(shot: dict) -> float:
    """Seconds of a finished shot that are billed: what the scene asked for, but never
    more than the footage the provider actually delivered (a provider caps a clip at
    8-15 s; the rest of a longer scene is a held frame, which is not generated footage)."""
    asked = float(shot.get("seconds") or 0)
    got = shot.get("clipSeconds")
    if got is None:
        return asked
    return min(asked, float(got) + 0.25)        # container durations run a frame or two short


def _alias(name: str) -> str:
    from ..providers import video_router as vr

    return vr.alias_of(name)


def _write_clips_back(doc_id: str, updates: dict, aid: str) -> Optional[int]:
    """Record new clips on the CURRENT document (an edit made during the render is
    kept); a scene whose shot inputs changed meanwhile keeps no stale clip."""
    from .. import creative_doc as cd

    if not updates:
        return None
    cur = cd.get_doc(doc_id, aid)
    if not cur:
        return None
    changed = False
    for sc in cur.get("scenes") or []:
        u = updates.get(sc.get("sid"))
        if u and scene_hash(sc, cur) == u["clip_hash"]:
            sc.update(u)
            changed = True
    if not changed:
        return None
    try:
        saved = cd.save_doc(cd.parse_doc(cur), aid)
        return saved.get("version")
    except Exception as e:
        _log.warning("writing clips back to %s failed: %s", doc_id, e)
        return None
