"""Presenter casting: a brief ("a woman in her thirties, warm smile, cafe owner") becomes
a small set of photoreal portraits of a person who does not exist, kept per brand as a
*cast presenter*. A presenter spot (``POST /videos/presenter`` with ``presenter_id``)
then uses the chosen portrait instead of an uploaded photo, so a brand can film the
same face again and again without a real person's likeness or consent paperwork.

``POST /presenters/cast`` calls :func:`start`: the plan must include presenters
(``entitlements.PLAN_FEATURES[plan]["presenters"]`` per brand; -1 = no fixed limit),
the one-time casting fee (``CREDIT_WEIGHTS["cast"]["presenter"]``) is reserved, and the
``presenter.cast`` job runs:

    PORTRAITS prompts -> portrait model on the house aggregator (submit, poll, fetch over
    https through netguard) -> AI marking (Art. 50(2), trainedAlgorithmicMedia) -> gallery
    -> the record is *ready* with its portraits; the fee is committed when at least one
    portrait exists and released when none could be made.

When the aggregator has no portrait model (or rejects the brief) the house image chain
(``providers.router`` task ``photoreal``) makes the portraits instead. House-only by
design: no customer key is ever used, the house spend ceilings are checked before the
fee is reserved and before every submit, and the spend is recorded at the submit.
Provider and model names never reach the tenant.

**The house cast.** Six default presenters (:data:`HOUSE_CAST`) belong to the platform
under the reserved owner :data:`HOUSE_OWNER` and are visible to every account, so a new
account can film a presenter spot before casting anyone. :func:`seed_house` makes them
once (idempotent; a failed one is retried after an hour), on the house ceilings only, with
no credits involved. Tenants can use a house presenter but never rename or forget one.
"""
from __future__ import annotations

import logging
import re
import secrets as _rand
import time
from typing import Optional

from .. import jobs
from ..store.records import HOUSE_CAST as HOUSE_OWNER
from . import pipeline as pl

_log = logging.getLogger("adpilot.video.casting")

JOB_KIND = "presenter.cast"
CAST = "presenters"             # tenant-scoped records: one per cast presenter
PORTRAITS = 4                   # portraits made per casting (the customer keeps one as the face)
MAX_BRIEF = 400
MAX_NAME = 60
ASPECT = "4:5"
SIZE = (1024, 1280)             # the house image chain's size for the same aspect
_ID_RE = re.compile(r"^c[0-9a-f]{20}$")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HOUSE_RETRY_S = 3600            # a failed house casting is tried again after this long

# The default presenters every account can film. The brief is the identity, the voice is
# the default voice of the spot. Edit here; a changed brief is a new presenter (old records
# keep their own brief). Names are first names only: no real person is depicted.
HOUSE_CAST = (
    {"name": "Mara", "voice": "warm",
     "brief": "a woman in her late thirties, warm smile, natural make-up, shoulder-length dark hair, "
              "linen shirt, bright home office with plants, soft daylight"},
    {"name": "Jonas", "voice": "deep",
     "brief": "a man in his early fifties, short grey beard, navy blazer over a plain t-shirt, "
              "calm trustworthy expression, clean light studio background, even light"},
    {"name": "Elena", "voice": "calm",
     "brief": "a woman in her mid forties, calm confident look, silver-streaked hair tied back, "
              "dark turtleneck, minimalist office with a window, natural light"},
    {"name": "Andrei", "voice": "bright",
     "brief": "a man in his mid twenties, athletic, friendly energetic smile, hoodie, "
              "modern kitchen, phone-camera look, morning light"},
    {"name": "Sofia", "voice": "bright",
     "brief": "a woman in her late twenties, lively open smile, curly hair, denim jacket, "
              "sunny cafe terrace, golden hour light"},
    {"name": "Nikos", "voice": "calm",
     "brief": "a man in his late thirties, relaxed, light stubble, olive shirt with rolled sleeves, "
              "workshop with wooden shelves, warm daylight"},
)

# four takes of the same person: the brief is the identity, these vary the framing
TAKES = (
    "head-and-shoulders portrait, looking straight into the camera, relaxed closed-mouth smile",
    "head-and-shoulders portrait, looking into the camera, open friendly smile, slight head tilt",
    "chest-up portrait, facing the camera, calm neutral expression, confident posture",
    "head-and-shoulders portrait, facing the camera, mid-sentence natural expression as if presenting",
)
_PROMPT = ("Photorealistic {take} of {brief}. One person only, centered, eyes clearly visible, no hands "
           "covering the face, no text, no logo, no watermark. Soft natural daylight, shallow depth of "
           "field, plain softly blurred background, natural skin texture, vertical {aspect} framing, "
           "ultra-detailed, shot on a full-frame camera with an 85 mm lens.")


def _provider():
    from ..providers import video_router as vr

    return vr.get_provider("wavespeed")


def clean_brief(text: str) -> str:
    return _CTRL.sub("", re.sub(r"\s+", " ", str(text or ""))).strip()[:MAX_BRIEF]


def prompt_for(brief: str, take: int) -> str:
    return _PROMPT.format(take=TAKES[take % len(TAKES)], brief=clean_brief(brief), aspect=ASPECT)


def available() -> bool:
    """A house portrait engine: the aggregator's portrait model or the house image chain."""
    from ..providers import router as R
    from ..providers import video_router as vr

    try:
        p = _provider()
        if vr.house_key(p) and p.portrait_model():
            return True
        return bool(R.available("photoreal"))
    except Exception:
        return False


def fee() -> int:
    from .. import entitlements as ent

    return ent.credits_for("cast", 1, quality="presenter")


def house_enabled() -> bool:
    """The default cast is on unless the operator sets ``ADPILOT_HOUSE_CAST=0``."""
    import os

    return (os.environ.get("ADPILOT_HOUSE_CAST") or "1").strip().lower() not in ("0", "false", "no", "off")


def is_house(rec: Optional[dict]) -> bool:
    return bool(rec and rec.get("house"))


def _budget_ok(aid: str, usd: float, house: bool) -> bool:
    """House-cast portraits count against the platform's monthly cap only; a tenant's
    casting also against the account's own house-spend ceiling."""
    if not house:
        return pl._house_budget_ok(aid, usd)
    from .. import usage

    try:
        return usage.remaining() >= usd
    except Exception:
        return False


def _spend(aid: str, usd: float, house: bool) -> None:
    if not house:
        pl._record_spend(aid, usd)
        return
    from .. import usage

    try:
        usage.add_usage(usd, 0)
    except Exception:
        pass


def _records(aid: str, brand: Optional[str] = None, *, limit: int = 200) -> list[dict]:
    rows = pl._store().list_records(CAST, aid, limit=limit)
    out = [r for r in rows if r.get("status") != "deleted" and (not brand or r.get("brand") == brand)]
    out.sort(key=lambda r: float(r.get("createdAt") or 0), reverse=True)
    return out


def count(aid: str, brand: str) -> int:
    """Cast presenters a brand keeps (queued and running ones count: the fee is held)."""
    return sum(1 for r in _records(aid, brand) if r.get("status") != "failed")


def get(aid: str, pid: str) -> Optional[dict]:
    if not _ID_RE.match(pid or ""):
        return None
    rec = pl._store().get_record(CAST, pid, aid)
    if not rec or rec.get("status") == "deleted":
        return None
    return rec


def get_house(pid: str) -> Optional[dict]:
    """A house presenter by id (None for a tenant's own or an unknown one)."""
    rec = get(HOUSE_OWNER, pid)
    return rec if is_house(rec) else None


def get_any(aid: str, pid: str) -> Optional[dict]:
    """The account's own presenter, else a house one."""
    return get(aid, pid) or get_house(pid)


def face_owner(rec: dict, aid: str) -> str:
    """The gallery owner a presenter's portraits must have: the account, or the house cast."""
    return HOUSE_OWNER if is_house(rec) else aid


def face_ok(rec: dict, image_id: Optional[str], aid: str) -> bool:
    from .. import gallery

    return bool(image_id) and gallery.owner_of(image_id) == face_owner(rec, aid)


def public(rec: dict) -> dict:
    """What a tenant sees (no provider or model names; portraits as own-gallery urls)."""
    pics = [{"image_id": p.get("imageId"), "url": p.get("url")} for p in rec.get("portraits") or [] if p.get("imageId")]
    chosen = rec.get("chosenImageId") or (pics[0]["image_id"] if pics else None)
    return {"id": rec.get("id"), "brand": rec.get("brand"), "name": rec.get("name"), "brief": rec.get("brief"),
            "voice": rec.get("voice"), "status": rec.get("status"), "portraits": pics,
            "chosen_image_id": chosen, "credits": rec.get("creditsReserved") if rec.get("status") in ("queued", "running")
            else int(rec.get("creditsUsed") or 0), "error": rec.get("error"), "job_id": rec.get("jobId"),
            "ai_generated": True, "house": is_house(rec), "createdAt": rec.get("createdAt")}


def house_records() -> list[dict]:
    """The house cast in :data:`HOUSE_CAST` order (every status but deleted)."""
    order = {e["name"]: i for i, e in enumerate(HOUSE_CAST)}
    try:
        rows = [r for r in _records(HOUSE_OWNER) if is_house(r)]
    except Exception:
        return []
    rows.sort(key=lambda r: order.get(r.get("name"), len(order)))
    return rows


def seed_house(*, force: bool = False) -> list[dict]:
    """Queue the castings the house cast still lacks. Idempotent: an entry with a queued,
    running or ready record is left alone; a failed one is retried after
    :data:`HOUSE_RETRY_S` (at once with ``force``). Returns the records queued now.
    Never raises (the default cast must not break a tenant's request)."""
    if not house_enabled():
        return []
    try:
        if not available():
            return []
        have = house_records()
        now = time.time()
        out = []
        for entry in HOUSE_CAST:
            same = [r for r in have if r.get("name") == entry["name"]]
            if any(r.get("status") in ("queued", "running", "ready") for r in same):
                continue
            failed = [r for r in same if r.get("status") == "failed"]
            if failed and not force and now - float(max(float(r.get("createdAt") or 0) for r in failed)) < HOUSE_RETRY_S:
                continue
            for r in failed:                       # one live record per name
                r["status"] = "deleted"
                _put(r, r["id"], HOUSE_OWNER)
            out.append(_start_house(entry))
        return out
    except Exception as e:
        _log.warning("seeding the house cast failed: %s", type(e).__name__)
        return []


def _start_house(entry: dict) -> dict:
    pid = "c" + _rand.token_hex(10)
    rec = {"brand": "", "name": entry["name"], "brief": clean_brief(entry["brief"]), "voice": entry.get("voice") or "warm",
           "status": "queued", "stage": "submit", "portraits": [], "subs": [], "chosenImageId": None, "house": True,
           "reservationId": None, "creditsReserved": 0, "creditsUsed": 0, "spendUsd": 0.0,
           "createdAt": time.time(), "error": None}
    pl._store().put_record(CAST, pid, rec, HOUSE_OWNER)
    job = jobs.enqueue(JOB_KIND, {"cast_id": pid}, HOUSE_OWNER, max_attempts=3, idempotency_key=f"cast:{pid}")
    rec["jobId"] = job["id"]
    pl._store().put_record(CAST, pid, rec, HOUSE_OWNER)
    return {**public({**rec, "id": pid}), "job_id": job["id"]}


def face_of(rec: dict) -> Optional[str]:
    """The gallery id of the portrait a spot should use (the chosen one, else the first)."""
    if not rec or rec.get("status") != "ready":
        return None
    chosen = rec.get("chosenImageId")
    ids = [p.get("imageId") for p in rec.get("portraits") or [] if p.get("imageId")]
    if chosen in ids:
        return chosen
    return ids[0] if ids else None


# --------------------------------------------------------------------------- #
# Start / edit / delete
# --------------------------------------------------------------------------- #
def start(account_id: Optional[str], *, brand: str, brief: str, name: str = "", voice: str = "warm") -> dict:
    """Gate (plan feature, per-brand limit, house ceilings), reserve the casting fee and
    queue the job. Raises EntitlementError before anything is queued."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    p = ent.require_feature(aid, "presenters")
    limit = int(p["features"]["presenters"])
    if limit >= 0 and count(aid, brand) >= limit:
        raise ent.QuotaExceeded(
            f"The {p['name']} plan keeps up to {limit} cast presenter{'s' if limit != 1 else ''} per brand — "
            "delete one or upgrade to cast another.", code="cast_limit")
    usd = _provider().portrait_cost_usd() * PORTRAITS
    if not pl._house_budget_ok(aid, usd):
        raise ent.QuotaExceeded("The monthly image spend cap is reached — try again next period.")
    brief = clean_brief(brief)
    res = ent.reserve(aid, "cast", 1, quality="presenter", byo=False,
                      meta={"route": "presenters/cast", "brand": brand})
    pid = "c" + _rand.token_hex(10)
    rec = {"brand": brand, "name": (_CTRL.sub("", name or "").strip() or "Presenter")[:MAX_NAME], "brief": brief,
           "voice": voice, "status": "queued", "stage": "submit", "portraits": [], "subs": [], "chosenImageId": None,
           "reservationId": res.id, "creditsReserved": res.credits, "creditsUsed": None, "spendUsd": 0.0,
           "createdAt": time.time(), "error": None}
    try:
        pl._store().put_record(CAST, pid, rec, aid)
        job = jobs.enqueue(JOB_KIND, {"cast_id": pid}, aid, max_attempts=3, idempotency_key=f"cast:{pid}")
    except Exception:
        ent.release(res, note="presenter casting could not be queued")
        raise
    rec["jobId"] = job["id"]
    pl._store().put_record(CAST, pid, rec, aid)
    return {**public({**rec, "id": pid}), "job_id": job["id"]}


def update(aid: str, pid: str, *, name: Optional[str] = None, chosen_image_id: Optional[str] = None) -> dict:
    rec = get(aid, pid)
    if not rec:
        raise KeyError(pid)
    if name is not None:
        n = _CTRL.sub("", name).strip()
        if n:
            rec["name"] = n[:MAX_NAME]
    if chosen_image_id is not None:
        ids = [p.get("imageId") for p in rec.get("portraits") or []]
        if chosen_image_id not in ids:
            raise ValueError("that portrait does not belong to this presenter")
        rec["chosenImageId"] = chosen_image_id
    return public(_put(rec, pid, aid))


def delete(aid: str, pid: str) -> bool:
    """Soft-delete (the portraits stay in the gallery for spots already made). A casting
    still running keeps running; its fee follows the job's own settlement."""
    rec = get(aid, pid)
    if not rec:
        return False
    rec["status"] = "deleted"
    _put(rec, pid, aid)
    return True


def _put(rec: dict, pid: str, aid: str) -> dict:
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    pl._store().put_record(CAST, pid, body, aid)
    return {**body, "id": pid}


# --------------------------------------------------------------------------- #
# The job: submit every take, poll, store; the house image chain as the fallback
# --------------------------------------------------------------------------- #
@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    aid = pl._aid(ctx.account_id)
    pid = str((ctx.payload or {}).get("cast_id") or "")
    rec = get(aid, pid) if _ID_RE.match(pid) else None
    if not rec:
        raise jobs.PermanentError("unknown casting")
    if rec.get("status") == "ready":
        return public(rec)
    if rec.get("status") == "failed":
        raise jobs.PermanentError(rec.get("error") or "the casting failed")
    try:
        return _tick(ctx, rec, pid, aid)
    except jobs.Reschedule:
        raise
    except jobs.PermanentError as e:
        _fail(rec, pid, aid, str(e))
        raise
    except Exception as e:
        if ctx.attempt >= 3:                 # the detail goes to the server log, never to the person
            _log.error("casting %s failed: %s: %s", pid, type(e).__name__, str(e)[:500], exc_info=True)
            msg = "the casting could not be finished; the reserved credits were returned"
            _fail(get(aid, pid) or rec, pid, aid, msg)
            raise jobs.PermanentError(msg) from None
        raise


def _tick(ctx: jobs.JobContext, rec: dict, pid: str, aid: str) -> dict:
    from ..providers import video_router as vr

    p = _provider()
    key = vr.house_key(p)
    house = is_house(rec)
    rec["status"] = "running"
    if rec.get("stage") == "submit":
        ctx.progress(5, "casting the presenter")
        if key and p.portrait_model():
            subs = []
            for i in range(PORTRAITS):
                usd = p.portrait_cost_usd()
                if not _budget_ok(aid, usd, house):
                    break
                try:
                    sub = p.submit_portrait(prompt_for(rec.get("brief") or "", i), ASPECT, key)
                except vr.ProviderRejected as e:
                    _log.info("portrait model refused casting %s: %s", pid, type(e).__name__)
                    break
                _spend(aid, usd, house)              # the vendor bills from the submit on
                rec["spendUsd"] = round(float(rec.get("spendUsd") or 0) + usd, 4)
                subs.append({"sub": sub.to_dict(), "take": i, "state": "pending"})
            if subs:
                rec["subs"], rec["stage"] = subs, "poll"
                _put(rec, pid, aid)
                raise jobs.Reschedule(pl.POLL_S, "waiting for the portraits")
        # no aggregator portrait model (or it refused): the house image chain, synchronously
        rec["stage"] = "fallback"
        _put(rec, pid, aid)

    if rec.get("stage") == "poll":
        pending = False
        for s in rec.get("subs") or []:
            if s.get("state") != "pending":
                continue
            try:
                res = p.poll(vr.Submitted.from_dict(s["sub"]), key)
            except vr.ProviderRejected as e:
                s["state"], s["error"] = "failed", str(e)[:200]
                continue
            except Exception as e:                   # transient: poll again next tick, within bounds
                s["pollErrors"] = int(s.get("pollErrors") or 0) + 1
                _log.warning("portrait poll failed for %s: %s", pid, type(e).__name__)
                if s["pollErrors"] >= pl.MAX_POLL_ERRORS:
                    s["state"], s["error"] = "failed", "the portrait engine did not answer"
                else:
                    pending = True
                continue
            if res.state == "pending":
                pending = True
            elif res.state == "done" and res.url:
                s["state"], s["url"] = "done", res.url
            else:
                s["state"], s["error"] = "failed", (res.error or "no picture")[:200]
        _put(rec, pid, aid)
        if pending:
            ctx.progress(min(80, 20 + 5 * (ctx.attempt + 1)), "waiting for the portraits")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the portraits")
        ctx.progress(85, "saving the portraits")
        for s in rec.get("subs") or []:
            if s.get("state") == "done" and s.get("url") and not s.get("imageId"):
                saved = _store_portrait(_fetch(s["url"]), aid)
                if saved:
                    s["imageId"] = saved[0]
                    rec["portraits"].append({"imageId": saved[0], "url": saved[1], "take": s.get("take")})
        if not rec["portraits"]:                      # every take failed upstream: the house image chain
            rec["stage"] = "fallback"
            _put(rec, pid, aid)
        else:
            rec["stage"] = "store"

    if rec.get("stage") == "fallback":
        _fallback_portraits(ctx, rec, aid)
        rec["stage"] = "store"

    if rec.get("stage") != "store":
        raise jobs.PermanentError("the casting lost its state")
    return _finish(rec, pid, aid)


def _fetch(url: str) -> bytes:
    from .fetch import fetch_media

    if not str(url or "").startswith("https://"):
        return b""
    try:
        return fetch_media(url) or b""               # untrusted url: https + netguard, no key
    except Exception as e:
        _log.warning("portrait download failed: %s", type(e).__name__)
        return b""


def _store_portrait(data: bytes, aid: str):
    """AI-marked (Art. 50(2): a synthetic person, raw model output) and saved to the gallery."""
    from .. import gallery

    if not data:
        return None
    return gallery.save(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid)


def _fallback_portraits(ctx: jobs.JobContext, rec: dict, aid: str) -> None:
    from ..providers import router as R

    if not R.available("photoreal"):
        return
    per = R.estimate("photoreal", "medium")["usd"] or 0.04
    house = is_house(rec)
    for i in range(PORTRAITS):
        if not _budget_ok(aid, per, house):
            break
        ctx.progress(int(10 + 70 * i / PORTRAITS), "casting the presenter")
        try:
            out = R.run("photoreal", prompt_for(rec.get("brief") or "", i), SIZE[0], SIZE[1], quality="medium")
        except Exception as e:
            _log.warning("fallback portrait failed for %s: %s", aid, type(e).__name__)
            continue
        if not out or not out.image:
            continue
        if out.usd:
            _spend(aid, float(out.usd), house)
            rec["spendUsd"] = round(float(rec.get("spendUsd") or 0) + float(out.usd), 4)
        saved = _store_portrait(out.image, aid)
        if saved:
            rec["portraits"].append({"imageId": saved[0], "url": saved[1], "take": i})


def _finish(rec: dict, pid: str, aid: str) -> dict:
    from .. import entitlements as ent

    if not rec.get("portraits"):
        raise jobs.PermanentError("no portrait could be made")
    res = ent.get_reservation(aid, rec["reservationId"]) if rec.get("reservationId") else None
    credits = 0
    if res is not None and res.status == "reserved":
        ent.commit(res, used_units=1, ref=f"presenters/cast:{pid}")
        credits = res.credits
    rec.update(status="ready", stage="done", creditsUsed=credits, error=None, subs=[])
    if not rec.get("chosenImageId"):
        rec["chosenImageId"] = rec["portraits"][0]["imageId"]
    return public(_put(rec, pid, aid))


def _fail(rec: dict, pid: str, aid: str, error: str) -> None:
    from .. import entitlements as ent

    try:
        res = ent.get_reservation(aid, rec["reservationId"]) if rec.get("reservationId") else None
        if res is not None and res.status == "reserved":
            ent.release(res, note="presenter casting failed")
    except Exception as e:
        _log.error("releasing the casting fee of %s failed: %s", pid, e)
    rec.update(status="failed", stage="done", error=str(error)[:300], creditsUsed=0)
    try:
        _put(rec, pid, aid)
    except Exception as e:
        _log.error("casting %s could not be marked failed: %s", pid, e)
