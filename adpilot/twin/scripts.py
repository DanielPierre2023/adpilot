"""The script studio: scenes a twin says, rendered as one clip per aspect.

A *script* belongs to a twin: up to MAX_SCENES scenes, each a text the twin says (≤
MAX_SCENE_CHARS characters), the look it wears (portrait by default) and an optional
B-roll line (a 5 s cutaway generated on the video ladder's economy rung). The ``estimate``
is shown before every render and the credits are reserved by kind:

* ``avatar`` — 15 s blocks of talking footage on the chosen rung;
* ``speech`` — started thousands of characters on the twin's voice rung;
* ``video/broll`` — one fee per cutaway.

Only edited scenes are re-rendered: a scene whose text, look, B-roll, rung and voice are
unchanged since its last render keeps its stored speech and footage (cost 0). The
``twin.render`` job runs scene by scene (speech → footage → B-roll), then assembles the
scenes per aspect with the house assembler (captions in the chosen style, the plan's
watermark), marks the file as AI-generated and stores it in the gallery. Dubbing is
``translate``: the same scenes transcreated into another language as a new script that
renders with the same cloned voice.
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
import threading
import time
from functools import partial
from typing import Optional

from pydantic import BaseModel, Field

from .. import jobs
from . import direction, framing, romanian
from .direction import DIRECTIONS
from ..video import pipeline as pl

_log = logging.getLogger("adpilot.twin.scripts")

SCRIPTS = "twin_scripts"
JOB_RENDER = "twin.render"
MAX_SCENES = 8
MAX_SCENE_CHARS = 600
MAX_TITLE = 80
MAX_BROLL = 200
BROLL_S = 5
MIN_SCENE_S = 3
WORDS_PER_S = 2.5
ASPECTS = ("9:16", "1:1", "16:9", "4:5")
RUNGS = ("economy", "standard", "premium")
RUNG_COMPLEXITY = {"economy": "simple", "standard": "standard", "premium": "complex"}
STATUSES = ("draft", "rendering", "ready", "failed")
_ID_RE = re.compile(r"^ts[0-9a-f]{20}$")

TALK_PROMPT = ("A real person speaking to camera in a natural, friendly way, subtle head movement and "
               "hand gestures, steady eye contact, soft natural lighting, the background unchanged.")


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #
def _records(aid: str, *, twin_id: Optional[str] = None, limit: int = 100) -> list[dict]:
    rows = pl._store().list_records(SCRIPTS, aid, where={"twinId": twin_id} if twin_id else None, limit=limit)
    out = [r for r in rows if r.get("status") != "deleted" and (not twin_id or r.get("twinId") == twin_id)]
    out.sort(key=lambda r: float(r.get("updatedAt") or r.get("createdAt") or 0), reverse=True)
    return out


def get(aid: str, sid: str) -> Optional[dict]:
    if not _ID_RE.match(sid or ""):
        return None
    rec = pl._store().get_record(SCRIPTS, sid, aid)
    if not rec or rec.get("status") == "deleted":
        return None
    return rec


def _put(rec: dict, sid: str, aid: str) -> dict:
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    body["updatedAt"] = time.time()
    pl._store().put_record(SCRIPTS, sid, body, aid)
    return {**body, "id": sid}


def _interrupted(rec: dict, aid: str) -> bool:
    if rec.get("status") != "rendering" or not rec.get("jobId"):
        return False
    job = jobs.get(rec["jobId"], aid)
    return bool(job and job.get("kind") == JOB_RENDER and job.get("status") == "failed"
                and (job.get("payload") or {}).get("script_id") == rec["id"])


def _unlock_failed(rec: dict, aid: str) -> None:
    # Never unlock a running worker on elapsed time alone.
    if _interrupted(rec, aid):
        _settle(rec, aid, ok=False)
        rec.update(status="failed", error="Rendering stopped. Check the saved scenes before retrying.")
        rec["render"]["stage"] = "failed"
        _put(rec, rec["id"], aid)


def public(rec: dict, twin: Optional[dict] = None, *, aid: Optional[str] = None) -> dict:
    scenes = []
    for sc in rec.get("scenes") or []:
        r = sc.get("render") or {}
        scenes.append({"id": sc.get("id"), "text": sc.get("text"), "look_id": sc.get("lookId"),
                       "direction": sc.get("direction", "default"),
                       "broll": sc.get("broll") or "", "rendered": bool(r.get("videoId")),
                       "current": _matches(rec, sc, twin),
                       "seconds": r.get("seconds")})
    out = {"id": rec.get("id"), "twin_id": rec.get("twinId"), "title": rec.get("title"),
           "language": rec.get("language"), "caption_style": rec.get("captionStyle"),
           "aspects": list(rec.get("aspects") or []), "rung": rec.get("rung"), "scenes": scenes,
           "status": rec.get("status"), "stage": (rec.get("render") or {}).get("stage"),
           "progress": (rec.get("render") or {}).get("progress"),
           "outputs": rec.get("outputs") or {}, "error": rec.get("error"), "job_id": rec.get("jobId"),
           "credits_used": rec.get("creditsUsed"), "source_script_id": rec.get("sourceScriptId"),
           "ai_generated": True, "createdAt": rec.get("createdAt"), "updatedAt": rec.get("updatedAt")}
    if aid and _interrupted(rec, aid):
        out.update(status="failed", stage="failed", error="Rendering stopped. Check the saved scenes before retrying.")
    eligible = out["status"] == "failed" or (out["status"] == "ready" and _refresh_captions(rec))
    out["can_assemble"] = bool(eligible and scenes and all(x["current"] for x in scenes))
    if twin is not None:
        # Keep listing and progress polls free of per-asset store queries.
        # Ownership is enforced before reservation and when consuming media.
        out["estimate"] = estimate(rec, twin)
    return out


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def _clean_scenes(raw, keep: Optional[list] = None) -> list[dict]:
    """Scenes from a request body; a scene with the same id as one in ``keep`` keeps its
    stored render (the hash decides whether it is still current)."""
    from . import clean

    old = {sc.get("id"): sc for sc in keep or []}
    out = []
    for item in list(raw or [])[:MAX_SCENES]:
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = clean(item.get("text"), MAX_SCENE_CHARS)
        if not text:
            continue
        sid = str(item.get("id") or "")
        if not re.match(r"^sc[0-9a-f]{8}$", sid):
            sid = "sc" + _rand.token_hex(4)
        look = str(item.get("look_id") or item.get("lookId") or "") or None
        sc = {"id": sid, "text": text, "lookId": look, "broll": clean(item.get("broll"), MAX_BROLL),
              "render": (old.get(sid) or {}).get("render")}
        direction = item.get("direction", (old.get(sid) or {}).get("direction", "default"))
        if not isinstance(direction, str) or (direction != "default" and direction not in DIRECTIONS):
            raise ValueError("Unknown presenter direction")
        if direction != "default":
            sc["direction"] = direction
        out.append(sc)
    return out


def _clean_aspects(raw) -> list[str]:
    out = []
    for a in list(raw or []):
        if a in ASPECTS and a not in out:
            out.append(a)
    return out or ["9:16"]


def _caption_style(raw) -> str:
    from ..video import captions

    s = str(raw or "")
    if s == "off":
        return "off"
    return s if s in captions.STYLES else captions.DEFAULT_STYLE


# --------------------------------------------------------------------------- #
# Estimate
# --------------------------------------------------------------------------- #
def scene_seconds(text: str) -> float:
    words = len(re.findall(r"\S+", text or ""))
    return float(max(MIN_SCENE_S, round(words / WORDS_PER_S)))


def spoken_text(rec: dict, sc: dict) -> str:
    """Speech-only pronunciation. Preserve the script, captions and unrelated words."""
    text = sc.get("text") or ""
    if (rec.get("language") or "").lower()[:2] == "ro":
        text = romanian.normalize_speech(text)
        # Avoid the synthesizer spelling out "mi" in the district name.
        # Keep decimals, ordinals and identifiers out of the number expansion.
        return re.sub(
            r"(?<![\w@./])micro(?!\w|[.][a-z])(?:([ \t\u00a0]+(?:3|trei))(?![\w/–-]|[.,:]\d))?",
            lambda m: "micro trei" if m[1] else "mi-cro", text, flags=re.I)
    return text


def scene_hash(rec: dict, sc: dict, twin: Optional[dict], *, legacy: bool = False,
               avatar_model: Optional[str] = None) -> str:
    from . import speech_rung

    voice = speech_rung(twin) if twin else "economy"
    key = "|".join([sc.get("text") or "", sc.get("lookId") or "", sc.get("broll") or "", rec.get("rung") or "",
                    voice, rec.get("language") or "", (rec.get("aspects") or ["9:16"])[0]])
    if not legacy:
        language = rec.get("language") or ""
        if avatar_model is None and language.lower()[:2] == "ro":
            from ..providers import catalog
            complexity = RUNG_COMPLEXITY.get(rec.get("rung"), "simple")
            avatar_model = catalog.pick("avatar", complexity).id
        recorded = direction.pinned(sc, twin)
        if recorded is not None and sc.get("direction", "default") == "default":
            key += "|automatic:" + recorded
        prompt = direction.cache_key(sc, language, twin, model=avatar_model or "", rung=rec.get("rung") or "")
        if prompt:
            key += "|performance:" + prompt + "|" + _voice_revision(twin or {})
    if twin and twin.get("portraitAttestedAt") and not sc.get("lookId"):
        key += "|portrait:" + str(twin.get("portraitId"))
    spoken = spoken_text(rec, sc)
    if legacy and (rec.get("language") or "").lower()[:2] == "ro":
        spoken = re.sub(r"(?<![\w@./])micro(?!\w|[.][a-z])", "mi-cro",
                        romanian.normalize_speech(sc.get("text") or ""), flags=re.I)
    if spoken != sc.get("text"):
        key += "|spoken:" + spoken
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def _recorded_at(rec, render):
    """Keep the age of footage separate from the start of a new assembly."""
    return render.get("recordedAt", (rec.get("render") or {}).get("startedAt") or rec.get("createdAt") or 0) or 0


def _matches(rec, sc, twin):
    """Preserve already paid default footage, including interrupted assemblies."""
    r = sc.get("render") or {}
    if not r.get("videoId"):
        return False
    if r.get("hash") == scene_hash(rec, sc, twin):
        return True
    # Old jobs stored the voice tier but no voice ID. Do not mark the
    # footage current after a new consent recording or voice replacement.
    recorded = _recorded_at(rec, r)
    replaced = max(((twin or {}).get("consent") or {}).get("verifiedAt") or 0,
                   ((twin or {}).get("voice") or {}).get("createdAt") or 0)
    if (rec.get("rung") == "economy" and not r.get("avatarModel") and replaced <= recorded
            and (rec.get("language") or "").lower()[:2] == "ro"):
        # Previously a Fast take used the generic prompt, including the voice
        # revision, explicit movement and pinned framing. Accept that exact key
        # only while the same tier still selects Fast. Never reshoot to migrate.
        from ..providers import catalog
        model = catalog.pick("avatar", RUNG_COMPLEXITY["economy"]).id
        if (direction.basic_romanian(rec.get("language") or "", "economy", model)
                and r.get("hash") == scene_hash(rec, sc, twin, avatar_model="")):
            return True
    return (replaced <= recorded and sc.get("direction", "default") == "default"
            and (rec.get("language") or "").lower()[:2] == "ro"
            and r.get("hash") == scene_hash(rec, sc, twin, legacy=True))


def _owned_scene(sc, aid):
    r = sc.get("render") or {}
    return (pl._owned(r.get("videoId"), aid) and pl._owned(r.get("audioId"), aid)
            and (not r.get("brollId") or pl._owned(r["brollId"], aid)))


def _current(rec: dict, sc: dict, twin: dict, aid: str) -> bool:
    return _matches(rec, sc, twin) and _owned_scene(sc, aid)


def _basic_export(rec, sc, aspect):
    """Only trust the provider recorded by the worker for this particular take."""
    return aspect == "9:16" and direction.basic_romanian(
        rec.get("language"), rec.get("rung"), (sc.get("render") or {}).get("avatarModel"))


def _basic_lip_pass(rec, sc):
    """Local assembly experiment. Never infer the engine from the price alone."""
    return os.environ.get("ADPILOT_BASIC_LIP_CORRECTION") == "1" and direction.basic_romanian(
        rec.get("language"), rec.get("rung"), (sc.get("render") or {}).get("avatarModel"))


def _composition(rec):
    """Output settings are independent of the billable presenter cache."""
    shots = []
    for sc in rec.get("scenes") or []:
        r = sc.get("render") or {}
        shots.append((sc.get("text"), r.get("videoId"), r.get("audioId"), r.get("brollId")))
    revision = "ro-caption-v3" if (rec.get("language") or "").lower()[:2] == "ro" else "ro-caption-v2"
    key = [revision, shots, rec.get("captionStyle"), rec.get("aspects"), rec.get("language")]
    if "9:16" in (rec.get("aspects") or ["9:16"]):
        basic = [i for i, sc in enumerate(rec.get("scenes") or []) if _basic_export(rec, sc, "9:16")]
        if basic:
            key.append(["ro-basic-fit-v1", basic])
    lips = [i for i, sc in enumerate(rec.get("scenes") or []) if _basic_lip_pass(rec, sc)]
    if lips:
        key.append(["ro-basic-contact-v1", lips])
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()


def _refresh_captions(rec):
    return ((rec.get("language") or "").lower()[:2] == "ro"
            and rec.get("compositionHash") != _composition(rec))


def _voice_revision(twin):
    """Only reuse a take while the model, voice and consent recording are unchanged."""
    from . import speech_model
    v = twin.get("voice") or {}
    fields = (speech_model(twin).id, v.get("status"), v.get("voiceId"),
              (twin.get("consent") or {}).get("audioId"))
    return hashlib.sha256(repr(fields).encode()).hexdigest()


def _shared_take(rec, index, aid):
    """Resolve a paid take from an earlier scene of this render only."""
    rd = rec["render"]
    source = rd["speechSources"][index]
    # The store may return integral numbers as floats. A missing source
    # means this scene was supposed to be cached, never start new speech.
    if type(source) not in (int, float) or not math.isfinite(source) or source != int(source):
        raise ValueError("Invalid speech source")
    source = int(source)
    if source == index:
        return None
    scenes = rec["scenes"]
    if not 0 <= source < index or spoken_text(rec, scenes[source]) != spoken_text(rec, scenes[index]):
        raise ValueError("Invalid speech source")
    take = scenes[source].get("render") or {}
    if (not rec.get("renderSeq") or take.get("takeSeq") != rec["renderSeq"]
            or not pl._owned(take.get("audioId"), aid)
            or not 0 < float(take.get("speechSeconds") or 0) <= 601):
        raise ValueError("Missing or stale take")
    return {"hash": None, "audioId": take["audioId"], "seconds": take["speechSeconds"]}


def estimate(rec: dict, twin: dict, *, aid: Optional[str] = None) -> dict:
    """Seconds and credits of a render, scene by scene; a current scene costs 0."""
    from .. import entitlements as ent
    from . import speech_rung

    rung = rec.get("rung") if rec.get("rung") in RUNGS else "economy"
    voice = speech_rung(twin)
    total_s = 0.0
    credits = 0
    scenes = []
    takes = {}
    share = (rec.get("language") or "").lower()[:2] == "ro"
    for index, sc in enumerate(rec.get("scenes") or []):
        r = sc.get("render") or {}
        secs = float(r.get("seconds") or 0) or scene_seconds(sc.get("text") or "")
        reuse = _current(rec, sc, twin, aid) if aid else _matches(rec, sc, twin)
        c = 0
        source = None
        if not reuse:
            source = takes.setdefault(spoken_text(rec, sc), index) if share else index
            if share:
                secs = scene_seconds(sc["text"]) if source == index else scenes[source]["seconds"]
            c += ent.credits_for("avatar", 1, quality=rung, duration_s=secs)
            if source == index:
                c += ent.credits_for("speech", max(1, -(-len(sc.get("text") or "") // 1000)), quality=voice)
            if sc.get("broll") and secs >= BROLL_S + 2:
                c += ent.credits_for("video", 1, quality="broll", duration_s=BROLL_S)
        total_s += secs
        credits += c
        scenes.append({"id": sc.get("id"), "seconds": secs, "credits": c, "reused": reuse, "speech_source": source})
    return {"seconds": round(total_s, 1), "credits": credits, "scenes": scenes, "rung": rung, "voice": voice,
            "per_block": ent.credits_for("avatar", 1, quality=rung, duration_s=pl.BLOCK),
            "speech_per_1k": ent.credits_for("speech", 1, quality=voice),
            "broll_each": ent.credits_for("video", 1, quality="broll", duration_s=BROLL_S)}


# --------------------------------------------------------------------------- #
# Create / update / delete
# --------------------------------------------------------------------------- #
def create(aid: str, twin: dict, body: dict) -> dict:
    from . import clean

    items = body.get("scenes") or []
    scenes = _clean_scenes(items)
    for sc in scenes:
        if not sc.get("lookId"):
            sc["portraitRef"] = twin.get("portraitId")
    if not scenes:
        raise ValueError("write at least one scene")
    rung = body.get("rung") if body.get("rung") in RUNGS else "economy"
    lang = str(body.get("language") or twin.get("language") or "en")[:2].lower()
    sid = "ts" + _rand.token_hex(10)
    rec = {"twinId": twin["id"], "title": clean(body.get("title"), MAX_TITLE) or scenes[0]["text"][:40],
           "language": lang, "captionStyle": _caption_style(body.get("caption_style")),
           "aspects": _clean_aspects(body.get("aspects")), "rung": rung, "scenes": scenes, "status": "draft",
           "outputs": {}, "render": None, "reservations": {}, "error": None, "jobId": None,
           "sourceScriptId": body.get("source_script_id") or None, "createdAt": time.time()}
    return _put(rec, sid, aid)


def update(aid: str, sid: str, body: dict) -> dict:
    from . import clean

    rec = get(aid, sid)
    if not rec:
        raise KeyError(sid)
    _unlock_failed(rec, aid)
    if rec.get("status") == "rendering":
        raise ValueError("the script is rendering — wait for it to finish")
    if "scenes" in body:
        scenes = _clean_scenes(body.get("scenes"), keep=rec.get("scenes"))
        if not scenes:
            raise ValueError("write at least one scene")
        from . import get as get_twin
        current = get_twin(aid, rec["twinId"]) or {}
        for sc in scenes:
            if not sc.get("lookId"):
                sc["portraitRef"] = current.get("portraitId")
        rec["scenes"] = scenes
    if "title" in body:
        rec["title"] = clean(body.get("title"), MAX_TITLE) or rec.get("title")
    if "rung" in body and body["rung"] in RUNGS:
        rec["rung"] = body["rung"]
    if "aspects" in body:
        rec["aspects"] = _clean_aspects(body.get("aspects"))
    if "caption_style" in body:
        rec["captionStyle"] = _caption_style(body.get("caption_style"))
    if "language" in body and str(body["language"] or "")[:2]:
        rec["language"] = str(body["language"])[:2].lower()
    return _put(rec, sid, aid)


def delete(aid: str, sid: str) -> bool:
    rec = get(aid, sid)
    if not rec:
        return False
    _unlock_failed(rec, aid)
    if rec.get("status") == "rendering":
        raise ValueError("the script is rendering — wait for it to finish")
    rec["status"] = "deleted"
    _put(rec, sid, aid)
    return True


# --------------------------------------------------------------------------- #
# Render: reserve + enqueue
# --------------------------------------------------------------------------- #
# Keep the persistent queue and its atomic per-tick claim authoritative. Bound
# local work so bursts and process restarts fall back to the existing cron.
_fast_slots = threading.BoundedSemaphore(2)


def _follow_render(jid, aid):
    while True:
        job = jobs.get(jid, aid)
        if (not job or job.get("kind") != JOB_RENDER or job.get("accountId") != aid
                or job.get("status") != "queued" or job.get("attempts")):
            return
        delay = float(job["runAfter"]) - time.time()
        if delay > 30:
            return
        if delay > 0:
            time.sleep(delay)
            continue
        result = jobs.run_one(job)
        if not result or result.get("status") != "queued" or result.get("attempts"):
            return


def _wake_render(job):
    if (not os.getenv("ADPILOT_CRON_SECRET", "").strip()
            or os.getenv("ADPILOT_JOBS_INPROCESS") == "1"
            or job.get("status") != "queued" or not _fast_slots.acquire(blocking=False)):
        return

    def follow():
        try:
            _follow_render(job["id"], job["accountId"])
        except Exception as exc:
            _log.warning("Twin worker returned to cron: %s", type(exc).__name__)
        finally:
            _fast_slots.release()

    try:
        threading.Thread(target=follow, name="twin-render", daemon=True).start()
    except Exception:
        _fast_slots.release()
        _log.warning("Twin worker unavailable, using cron")


def start_render(aid: str, rec: dict, twin: dict, *, assembly_only: bool = False) -> dict:
    """Reserve the credits the estimate names and queue the render. Raises ValueError /
    EntitlementError (nothing reserved on failure)."""
    from .. import entitlements as ent
    from ..providers import catalog
    from . import _key, speech_cost_usd, speech_rung

    if twin.get("status") != "ready":
        raise ValueError("the twin is not ready")
    if (twin.get("voice") or {}).get("status") != "ready":
        raise ValueError("choose the twin's voice first")
    _unlock_failed(rec, aid)
    if rec.get("status") == "rendering":
        raise ValueError("the script is already rendering")
    if not rec.get("scenes"):
        raise ValueError("write at least one scene")
    if not _key():
        raise ValueError("the twin engine is not configured")
    rung = rec.get("rung") if rec.get("rung") in RUNGS else "economy"
    if rung != "economy":
        ent.require_feature(aid, "premium_presenter")
    from . import face_image_id
    for sc in rec["scenes"]:
        if not sc.get("lookId") and (sc.get("portraitRef") or twin.get("portraitAttestedAt")) and sc.get("portraitRef") != twin.get("portraitId"):
            raise ValueError("The reference photo changed. Review and save the scene first.")
        if not pl._owned(face_image_id(twin, sc.get("lookId")), aid):
            raise ValueError("This look is unavailable. Select a saved look before rendering.")
        # Never turn missing cached media into an implicit paid reshoot.
        if _matches(rec, sc, twin) and not _owned_scene(sc, aid):
            raise ValueError("The saved scene media is unavailable.")
    est = estimate(rec, twin)
    cached = all(e["reused"] for e in est["scenes"])
    refresh = rec.get("status") == "ready" and _refresh_captions(rec)
    if assembly_only and (not cached or (rec.get("status") != "failed" and not refresh)):
        raise ValueError("Only current saved footage needing assembly can be used.")
    if cached and not assembly_only:
        if not refresh and rec.get("outputs") and all(a in rec["outputs"] for a in rec.get("aspects") or []):
            raise ValueError("nothing changed since the last render")
        # A queued caption update must never fall back to paid generation.
        assembly_only = True
    # the house spend this render may cost, worst case
    usd = 0.0
    blocks = 0
    chars_units = 0
    broll_scenes = []
    for index, (sc, e) in enumerate(zip(rec["scenes"], est["scenes"])):
        if e["reused"]:
            continue
        secs = e["seconds"]
        blocks += pl.blocks(secs)
        usd += catalog.usd("avatar", RUNG_COMPLEXITY[rung], secs)
        if e["speech_source"] == index:
            chars_units += max(1, -(-len(sc["text"]) // 1000))
            usd += speech_cost_usd(twin, len(sc["text"]))
        if sc.get("broll") and secs >= BROLL_S + 2:
            broll_scenes.append(index)
            usd += _provider().cost_usd(BROLL_S, "draft")
    if usd and not pl._house_budget_ok(aid, usd):
        raise ent.QuotaExceeded("The monthly video spend cap is reached — try again next period.", code="house_budget")
    reservations = {}
    try:
        if blocks:
            r = ent.reserve(aid, "avatar", blocks, quality=rung, duration_s=pl.BLOCK, byo=False,
                            meta={"route": "twins/render", "script": rec["id"]})
            reservations["avatar"] = r.id
        if chars_units:
            r = ent.reserve(aid, "speech", chars_units, quality=speech_rung(twin), byo=False,
                            meta={"route": "twins/render", "script": rec["id"]})
            reservations["speech"] = r.id
        if broll_scenes:
            r = ent.reserve(aid, "video", len(broll_scenes), quality="broll", duration_s=BROLL_S, byo=False,
                            meta={"route": "twins/render", "script": rec["id"]})
            reservations["broll"] = r.id
    except Exception:
        _release_all(aid, reservations, "twin render could not be reserved")
        raise
    previous = dict(rec)
    # Pin the best known recording date before replacing startedAt. Otherwise
    # a legacy scene rejected during estimation can look fresh to the worker.
    # Leave the old record intact for rollback if enqueue fails.
    scenes = []
    for sc in rec["scenes"]:
        old = sc.get("render") or {}
        if old.get("videoId") and "recordedAt" not in old:
            sc = dict(sc, render=dict(old, recordedAt=_recorded_at(rec, old)))
        scenes.append(sc)
    rec.update(status="rendering", error=None, reservations=reservations, creditsUsed=None,
               scenes=scenes,
               render={"faces": [face_image_id(twin, sc.get("lookId")) for sc in rec["scenes"]], "stage": "scene", "scene": 0, "step": "speech", "progress": 0, "sub": None, "used": {},
                       "brollScenes": broll_scenes, "settled": False, "startedAt": time.time(), "usd": 0.0},
               renderSeq=int(rec.get("renderSeq") or 0) + 1)
    try:
        if (rec.get("language") or "").lower()[:2] == "ro":
            rec["render"]["voiceRevision"] = _voice_revision(twin)
            if not assembly_only:
                rec["render"]["speechSources"] = [e["speech_source"] for e in est["scenes"]]
        if assembly_only:
            rec["render"].update(stage="assemble", progress=80)
        key = f"twin-render:{rec['id']}:{rec['renderSeq']}"
        rec["jobId"] = jobs.idempotent_job_id(JOB_RENDER, aid, key)
        _put(rec, rec["id"], aid)
        job = jobs.enqueue(JOB_RENDER, {"script_id": rec["id"], "sequence": rec["renderSeq"],
                                       "assembly_only": assembly_only}, aid, max_attempts=4,
                           idempotency_key=key)
    except Exception:
        _release_all(aid, reservations, "twin render could not be queued")
        _put(previous, rec["id"], aid)
        raise
    _wake_render(job)
    return {"job_id": job["id"], "credits_reserved": est["credits"], "estimate": est}


def _release_all(aid: str, reservations: dict, note: str) -> None:
    from .. import entitlements as ent

    for rid in (reservations or {}).values():
        try:
            res = ent.get_reservation(aid, rid)
            if res:
                ent.release(res, note=note)
        except Exception:
            _log.warning("twin reservation %s could not be released", rid)


def _provider():
    from . import _provider as prov

    return prov()


def _claim(rec: dict, aid: str) -> Optional[bool]:
    """Exactly one caller settles a render's reservations (mirrors the pipeline's rule)."""
    try:
        return int(pl._store().add_counter(SCRIPTS, rec["id"], f"settled{int(rec.get('renderSeq') or 0)}", 1, aid)) == 1
    except Exception as e:
        _log.error("settlement claim for script %s failed: %s", rec.get("id"), e)
        return None


def _settle(rec: dict, aid: str, *, ok: bool) -> int:
    """Commit the used units (ok) or release everything; returns the credits charged."""
    from .. import entitlements as ent

    claim = _claim(rec, aid)
    if claim is None:
        raise RuntimeError("the billing store is unavailable")
    if not claim:
        return int(rec.get("creditsUsed") or 0)
    used = (rec.get("render") or {}).get("used") or {}
    credits = 0
    for kind, rid in (rec.get("reservations") or {}).items():
        res = ent.get_reservation(aid, rid)
        if not res:
            continue
        if ok:
            n = min(res.units, int(used.get(kind) or 0))
            ent.commit(res, used_units=n, ref=f"twin-render:{rec['id']}")
            credits += int(round(res.per_unit * n))
        else:
            ent.release(res, note="twin render failed")
    return credits


# --------------------------------------------------------------------------- #
# The render job
# --------------------------------------------------------------------------- #
def _avatar_aspect(rec: dict) -> str:
    a = (rec.get("aspects") or ["9:16"])[0]
    return a if a in ASPECTS else "9:16"


def _talk_prompt(sc: dict, language: str = "", twin: Optional[dict] = None, *,
                 model: str = "", rung: str = "") -> str:
    return direction.prompt(sc, language, twin, model=model, rung=rung) or TALK_PROMPT


def _finish_scene(rec: dict, sc: dict, twin: dict) -> None:
    # A model override or deployment between submission and receipt must not
    # relabel the old footage. Jobs queued before this change used generic cues.
    rendered = sc["render"]
    rendered["hash"] = rendered.pop("pendingHash", None) or scene_hash(rec, sc, twin, avatar_model="")


def _scene_duration(length):
    from ..video.assemble import FPS

    # Round up to a frame so the last consonant is never cut off.
    # Decoding at 8 kHz may round a frame boundary up by one sample.
    return max(.5, math.ceil((length - 1 / 8000) * FPS) / FPS)


def _broll_eligible(rec, index, aid):
    """A padded avatar must not buy an unreserved or unusable cutaway."""
    from .. import gallery
    from .timing import narration

    rd = rec["render"]
    planned = rd.get("brollScenes") or []
    sc = rec["scenes"][index]
    if (not sc.get("broll") or index not in planned or not (rec.get("reservations") or {}).get("broll")
            or (rd.get("used") or {}).get("broll", 0) >= len(planned)):
        return False
    # Measure the actual take just as assembly does, including shared takes.
    audio_id = sc["render"].get("audioId")
    audio = gallery.load_audio(audio_id) if pl._owned(audio_id, aid) else None
    if not audio:
        return False
    with tempfile.TemporaryDirectory(prefix="twin-cutaway-") as directory:
        path = os.path.join(directory, "speech.mp3")
        with open(path, "wb") as stream:
            stream.write(audio)
        length, _ = narration(path, "")
    return _scene_duration(length) >= BROLL_S + 2


@jobs.register(JOB_RENDER)
def run_render(ctx: jobs.JobContext) -> dict:
    from .. import gallery
    from ..providers import catalog
    from ..providers import video_router as vr
    from ..video.fetch import fetch_media
    from ..video.presenter import _mime, _seconds_of
    from . import face_image_id, get as get_twin, speech_cost_usd, submit_speech

    aid = pl._aid(ctx.account_id)
    sid = str((ctx.payload or {}).get("script_id") or "")
    rec = get(aid, sid)
    if not rec:
        raise jobs.PermanentError("unknown script")
    if ((rec.get("jobId") and rec["jobId"] != ctx.id)
            or ctx.payload.get("sequence", rec.get("renderSeq")) != rec.get("renderSeq")):
        raise jobs.PermanentError("superseded render")
    if rec.get("status") == "ready":
        return {"status": "ready", "outputs": rec.get("outputs")}
    if rec.get("status") != "rendering":
        raise jobs.PermanentError("the script is not rendering")
    twin = get_twin(aid, rec.get("twinId") or "")
    rd = rec.get("render") or {}
    scenes = rec.get("scenes") or []
    p = _provider()
    key = vr.house_key(p)

    def save(progress: Optional[int] = None, msg: str = "") -> None:
        if progress is not None:
            rd["progress"] = progress
            ctx.progress(progress, msg)
        rec["render"] = rd
        _put(rec, sid, aid)

    def fail(msg: str, raw: str = ""):
        if raw:
            _log.info("twin render %s failed upstream: %s", sid, str(raw)[:160])
        rd.update(stage="failed", sub=None)
        rec.update(status="failed", error=msg[:240])
        try:
            _settle(rec, aid, ok=False)
        finally:
            save()
        raise jobs.PermanentError(msg)

    def unconfirmed():
        fail("The engine may have accepted this request. Check its status before trying again.")

    if rd.get("step") in ("speech_submitting", "avatar_submitting", "broll_submitting"):
        # A previous worker stopped between saving intent and saving the receipt.
        unconfirmed()
    if not twin or twin.get("status") != "ready":
        fail("The twin is gone or not ready.")
    if rd.get("faces") is not None and rd["faces"] != [face_image_id(twin, sc.get("lookId")) for sc in scenes]:
        fail("The selected appearance changed. Review the scenes again.")
    if rd.get("voiceRevision") and rd["voiceRevision"] != _voice_revision(twin):
        fail("The voice changed. Review the scenes again.")
    if not key:
        fail("The twin engine is not configured.")

    def used_add(kind: str, n: int) -> None:
        u = rd.get("used") or {}
        u[kind] = int(u.get(kind) or 0) + n
        rd["used"] = u

    def submit(kind, request, usd, units, progress, msg):
        # The provider has no idempotency key. A lost response must never turn
        # a worker retry into a second paid request for the same scene.
        rd.update(step=f"{kind}_submitting", sub=None)
        try:
            save()
        except Exception:
            rd["step"] = kind  # no request sent, safe to retry the write
            raise
        try:
            receipt = request().to_dict()
        except vr.ProviderRejected:
            raise
        except Exception:
            unconfirmed()
        rd.update(step=f"{kind}_poll", sub=receipt, progress=progress)
        rd["usd"] = float(rd.get("usd") or 0) + usd
        used_add(kind, units)
        # Save the receipt before any progress call. Account for an accepted
        # request even if this write fails and the outer handler retries it.
        try:
            save()
        finally:
            pl._record_spend(aid, usd)
        ctx.progress(progress, msg)

    def poll(sub_dict: dict):
        sub = vr.Submitted.from_dict(sub_dict)
        try:
            return p.poll(sub, key)
        except vr.ProviderRejected as e:
            fail("The engine refused this request — edit the scene and render again.", str(e))
        except Exception as e:
            _log.warning("twin render poll failed for %s: %s", sid, type(e).__name__)
            return vr.PollResult("pending")

    try:
        if ctx.payload.get("assembly_only") and rd.get("stage") != "assemble":
            fail("Assembly requires saved footage.")
        while rd.get("stage") == "scene":
            i = int(rd.get("scene") or 0)
            if i >= len(scenes):
                rd.update(stage="assemble", sub=None)
                save(80, "twin.load")
                break
            sc = scenes[i]
            n = len(scenes)
            # Divide the pre-assembly range between scenes, including long scripts.
            def milestone(step_number):
                return 5 + int(74 * (i + step_number / 15) / n)
            step = rd.get("step") or "speech"
            if step == "speech":
                if _matches(rec, sc, twin):
                    if not _owned_scene(sc, aid):
                        fail("The saved scene media is unavailable.")
                    rd.update(scene=i + 1, step="speech", sub=None)
                    save()
                    continue
                if "speechSources" in rd:
                    try:
                        shared = _shared_take(rec, i, aid)
                    except (IndexError, ValueError, TypeError):
                        fail("The saved narration is unavailable. Review the scenes again.")
                    if shared:
                        sc["render"] = shared
                        rd.update(step="avatar", sub=None)
                        save(milestone(8), f"filming scene {i + 1} of {n}")
                        continue
                sc["render"] = {"hash": None}
                request = partial(submit_speech, twin, spoken_text(rec, sc), rec.get("language") or "en", key)
                usd = speech_cost_usd(twin, len(sc["text"]))
                submit("speech", request, usd, max(1, -(-len(sc["text"]) // 1000)),
                       milestone(3), f"voicing scene {i + 1} of {n}")
                raise jobs.Reschedule(min(4, pl.POLL_S), "waiting for the voice")
            if step == "speech_poll":
                out = poll(rd["sub"])
                if out.state == "pending":
                    ctx.progress(milestone(5), f"voicing scene {i + 1} of {n}")
                    raise jobs.Reschedule(pl.POLL_S, "waiting for the voice")
                if out.state != "done" or not str(out.url or "").startswith("https://"):
                    fail("The voice engine could not say this scene — edit the text and render again.", out.error)
                audio = fetch_media(out.url)
                if not audio:
                    raise RuntimeError("the speech could not be downloaded")
                secs = None
                if (rd["sub"].get("model") == "heygen/voice/turbo"
                        and re.match(r"ro(?:[-_]|$)", rec.get("language") or "", re.I)
                        and (audio.startswith(b"RIFF") or audio[8:12] == b"WAVE")):
                    audio, secs = romanian.prepare_turbo_wav(audio)
                saved = gallery.save_audio(audio, aid, durable=True)
                if not saved:
                    raise RuntimeError("could not store the speech")
                secs = secs or _seconds_of(audio, ".mp3") or scene_seconds(sc["text"])
                sc["render"].update(audioId=saved[0], seconds=secs,
                                    speechSeconds=secs, takeSeq=rec.get("renderSeq"))
                rd.update(step="avatar", sub=None)
                save(milestone(8), f"filming scene {i + 1} of {n}")
                continue
            if step == "avatar":
                r = sc.get("render") or {}
                fid = face_image_id(twin, sc.get("lookId"))
                if not pl._owned(r.get("audioId"), aid) or not pl._owned(fid, aid):
                    fail("The selected media is unavailable.")
                audio = gallery.load_audio(r["audioId"])
                image = gallery.load_image(fid or "") if fid else None
                if not audio or not image:
                    fail("The scene's voice or picture is gone — render again.")
                secs = float(r.get("seconds") or scene_seconds(sc["text"]))
                rung = rec.get("rung") if rec.get("rung") in RUNGS else "economy"
                model = catalog.pick("avatar", RUNG_COMPLEXITY[rung])
                if model.max_s and secs > model.max_s:
                    fail(f"Scene {i + 1} is longer than this tier allows ({int(model.max_s)} s) — split it.")
                usd = catalog.usd("avatar", RUNG_COMPLEXITY[rung], secs)
                if not pl._house_budget_ok(aid, usd):
                    fail("The house spend ceiling is reached.")
                language = rec.get("language") or ""
                framing.pin(sc, twin, fid, image)
                if direction.basic_romanian(language, rec.get("rung"), model.id):
                    r["avatarModel"] = model.id
                elif direction.basic_fast(rec.get("rung"), r.get("avatarModel")):
                    # A failed pre-submit save may retry under a changed ladder.
                    r.pop("avatarModel", None)
                if language.lower()[:2] == "ro" or r.get("framing"):
                    r["pendingHash"] = scene_hash(rec, sc, twin, avatar_model=model.id)
                options = {"restrained": True} if direction.restrained(sc, language, twin, model=model.id) else {}
                prompt = _talk_prompt(sc, language, twin, model=model.id, rung=rec.get("rung") or "")
                request = partial(p.submit_twin_avatar, model.id, image, _mime(image), audio,
                                  prompt, _avatar_aspect(rec), key, **options)
                submit("avatar", request, usd, pl.blocks(secs), milestone(10), f"filming scene {i + 1} of {n}")
                raise jobs.Reschedule(pl.POLL_S, "waiting for the footage")
            if step == "avatar_poll":
                out = poll(rd["sub"])
                if out.state == "pending":
                    ctx.progress(milestone(12), f"filming scene {i + 1} of {n}")
                    raise jobs.Reschedule(pl.POLL_S, "waiting for the footage")
                if out.state != "done" or not str(out.url or "").startswith("https://"):
                    fail("The footage engine could not film this scene — try another look or tier.", out.error)
                data = fetch_media(out.url)
                if not data:
                    raise RuntimeError("the footage could not be downloaded")
                saved = gallery.save_video(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid, durable=True)
                if not saved:
                    raise RuntimeError("could not store the footage")
                secs = _seconds_of(data, ".mp4") or float(sc["render"].get("seconds") or 0)
                sc["render"].update(videoId=saved[0], url=saved[1], seconds=round(secs, 2), brollId=None)
                if i in (rd.get("brollScenes") or []) and secs >= BROLL_S + 2:
                    rd.update(step="broll", sub=None)
                    save(milestone(14), f"finding B-roll for scene {i + 1}")
                    continue
                _finish_scene(rec, sc, twin)
                rd.update(scene=i + 1, step="speech", sub=None)
                save(milestone(15), f"scene {i + 1} of {n} done")
                continue
            if step == "broll":
                usd = p.cost_usd(BROLL_S, "draft")
                if not _broll_eligible(rec, i, aid) or not pl._house_budget_ok(aid, usd):
                    _finish_scene(rec, sc, twin)        # ship without the cutaway
                    rd.update(scene=i + 1, step="speech", sub=None)
                    save()
                    continue
                spec = vr.ShotSpec(prompt=sc["broll"], duration_s=BROLL_S, aspect=_avatar_aspect(rec), quality="draft")
                try:
                    submit("broll", partial(p.submit, spec, key), usd, 1,
                           milestone(14), f"finding B-roll for scene {i + 1}")
                except vr.ProviderRejected:
                    _finish_scene(rec, sc, twin)
                    rd.update(scene=i + 1, step="speech", sub=None)
                    save()
                    continue
                raise jobs.Reschedule(pl.POLL_S, "waiting for the B-roll")
            if step == "broll_poll":
                out = poll(rd["sub"])
                if out.state == "pending":
                    raise jobs.Reschedule(pl.POLL_S, "waiting for the B-roll")
                if out.state == "done" and str(out.url or "").startswith("https://"):
                    data = fetch_media(out.url)
                    saved = gallery.save_video(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid, durable=True) if data else None
                    if saved:
                        sc["render"]["brollId"] = saved[0]
                # a failed cutaway never fails the scene
                _finish_scene(rec, sc, twin)
                rd.update(scene=i + 1, step="speech", sub=None)
                save(milestone(15), f"scene {i + 1} of {n} done")
                continue
            fail("The render lost its place — render again.")

        if rd.get("stage") == "assemble":
            if not all(_owned_scene(sc, aid) for sc in scenes):
                fail("The saved scene media is unavailable.")
            rd.pop("lipPassDeferred", None)
            outputs = _assemble_all(rec, twin, aid, ctx)
            # A transient local failure may be retried by free assembly.
            rec["compositionHash"] = None if rd.pop("lipPassDeferred", False) else _composition(rec)
            rec["outputs"] = outputs
            credits = _settle(rec, aid, ok=True)
            rd.update(stage="done", sub=None, finishedAt=time.time())
            rec.update(status="ready", error=None, creditsUsed=credits)
            save(100, "ready")
            return {"status": "ready", "outputs": outputs, "credits_used": credits}
        if rd.get("stage") == "done":
            return {"status": "ready", "outputs": rec.get("outputs")}
        fail("The render lost its place — render again.")
    except jobs.Reschedule:
        raise
    except jobs.PermanentError:
        if rec.get("status") == "failed":
            raise
        fail("Could not assemble the saved footage. Check the scene media and try again.")
    except romanian.Rejected as e:
        fail(str(e))
    except vr.ProviderRejected as e:
        fail("The engine refused this request — edit the scene and render again.", str(e))
    except Exception as e:
        if ctx.attempt >= 4:
            _log.error("twin render %s failed: %s", sid, type(e).__name__)
            fail(pl.ERROR_MESSAGES.get(pl.ERR_RENDER_FAILED, "The render failed — try again."))
        save()
        raise


# --------------------------------------------------------------------------- #
# Assembly
# --------------------------------------------------------------------------- #
def _assemble_all(rec: dict, twin: dict, aid: str, ctx: jobs.JobContext) -> dict:
    from .. import entitlements as ent
    from .. import gallery
    from ..video.assemble import FPS, BrandKit, SceneInput, SpotInput, assemble
    from .timing import narration
    from . import provenance_record

    scenes = rec.get("scenes") or []
    aspects = [a for a in (rec.get("aspects") or ["9:16"]) if a in ASPECTS] or ["9:16"]
    style = rec.get("captionStyle") or "box"
    kit = BrandKit(name="", watermark=bool(ent.plan(ent.plan_of(aid)).get("watermark")))
    outputs = dict(rec.get("outputs") or {})
    workdir = tempfile.mkdtemp(prefix="twin-")
    try:
        files = {}
        checks = []
        is_ro = (rec.get("language") or "").lower()[:2] == "ro"
        for i, sc in enumerate(scenes):
            ctx.progress(80 + int(4 * i / len(scenes)), f"twin.load {i+1}/{len(scenes)}")
            r = sc.get("render") or {}
            clip = gallery.load_video(r.get("videoId") or "")
            audio = gallery.load_audio(r.get("audioId") or "")
            if not clip or not audio:
                raise RuntimeError("saved scene media temporarily unavailable")
            cp = os.path.join(workdir, f"s{i}.mp4")
            ap = os.path.join(workdir, f"s{i}.mp3")
            with open(cp, "wb") as f:
                f.write(clip)
            with open(ap, "wb") as f:
                f.write(audio)
            bp = None
            if r.get("brollId"):
                broll = gallery.load_video(r["brollId"])
                if broll:
                    bp = os.path.join(workdir, f"b{i}.mp4")
                    with open(bp, "wb") as f:
                        f.write(broll)
            length, words = narration(ap, sc["text"], language="ro" if is_ro else "")
            seconds = _scene_duration(length)
            trim = 0.
            if is_ro:
                speech = romanian.levels(ap)
                trim = romanian.scene_trim(cp, speech, length)
                checks.append((speech, seconds))
                if _basic_lip_pass(rec, sc):
                    from . import basic_lips
                    cp = basic_lips.correct(cp, ap, words, trim, speech, rec["language"],
                                            deferred=lambda: rec.setdefault("render", {}).update(lipPassDeferred=True))
            files[i] = (cp, ap, bp, seconds, words, trim)
        for ai, aspect in enumerate(aspects):
            def report(stage, fraction, detail=""):
                pct = 84 + int(16 * (ai + fraction) / len(aspects))
                ctx.progress(min(99, pct), f"twin.{stage} {aspect}{detail}")
            # _clip_segment already fits the source and pads mismatched aspects.
            inputs, caps = [], []
            t = 0.0
            for i, sc in enumerate(scenes):
                cp, ap, bp, secs, words, trim = files[i]
                fitted, bfit = cp, bp
                movement = direction.mode(sc, twin) if is_ro else ""
                basic = _basic_export(rec, sc, aspect)
                if bfit and secs >= BROLL_S + 2:
                    a1 = round((secs - BROLL_S) * FPS / 2) / FPS
                    inputs.append(SceneInput(duration=a1, kind="clip", path=fitted, presenter=True, movement=movement,
                                             basic_fast=basic, trim_start=trim, voiceover_path=ap, voice_delay=0, words=words))
                    inputs.append(SceneInput(duration=float(BROLL_S), kind="clip", path=bfit))
                    inputs.append(SceneInput(duration=secs - a1 - BROLL_S, kind="clip", path=fitted, presenter=True, movement=movement,
                                             basic_fast=basic, trim_start=trim + a1 + BROLL_S))
                else:
                    inputs.append(SceneInput(duration=secs, kind="clip", path=fitted, presenter=True, movement=movement,
                                             basic_fast=basic, trim_start=trim, voiceover_path=ap, voice_delay=0, words=words))
                if style != "off":
                    caps.append({"start": t, "end": t + secs, "text": sc["text"]})
                t += secs
            spot = SpotInput(scenes=inputs, kit=kit, language=rec.get("language") or "en", aspect=aspect, quality="standard", captions=caps,
                             caption_style={"style": style, "enabled": style != "off"})
            out_path = os.path.join(workdir, f"out-{aspect.replace(':', 'x')}.mp4")
            # assemble calls on_step once per segment, then for concat and final encoding.
            passes = iter(range(len(inputs) + 2))

            def on_step():
                index = next(passes)
                if index < len(inputs):
                    report("cut", .45 * index / len(inputs), f" · {index+1}/{len(inputs)}")
                elif index == len(inputs):
                    report("join", .45)
                else:
                    report("encode", .50)

            info = assemble(spot, workdir, out_path, on_step=on_step)
            if checks:
                report("verify", .85)
                romanian.verify_export(out_path, checks)
            report("store", .95)
            with open(out_path, "rb") as f:
                data = f.read()
            saved = gallery.save_video(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid, durable=True)
            if not saved:
                raise RuntimeError("could not store the clip")
            poster_url = None
            poster = info.get("poster")
            if poster and os.path.exists(poster):
                with open(poster, "rb") as f:
                    ps = gallery.save(f.read(), account_id=aid)
                poster_url = ps[1] if ps else None
            outputs[aspect] = {"video_id": saved[0], "url": saved[1], "duration": round(float(info.get("duration") or t), 2),
                               "width": info.get("width"), "height": info.get("height"), "poster_url": poster_url,
                               "provenance": provenance_record(twin)}
        return outputs
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# --------------------------------------------------------------------------- #
# Dubbing: transcreate the scenes into another language
# --------------------------------------------------------------------------- #
class _Transcreated(BaseModel):
    title: str = Field("", max_length=MAX_TITLE)
    scenes: list[str] = Field(default_factory=list, max_length=MAX_SCENES)


LANG_NAMES = {"en": "English", "ro": "Romanian", "el": "Greek", "fr": "French", "de": "German",
              "es": "Spanish", "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish"}


def translate(aid: str, rec: dict, twin: dict, language: str, account: Optional[dict]) -> dict:
    """A new script in ``language`` with the scenes transcreated (same meaning, natural
    spoken phrasing, similar length so the timing holds). Raises LookupError when no AI
    writer is configured, ValueError on a bad language."""
    from ..llm_tasks import account_router, ask_json
    from ..specialists import council

    lang = str(language or "")[:2].lower()
    if not re.match(r"^[a-z]{2}$", lang):
        raise ValueError("unknown language")
    if lang == (rec.get("language") or "en"):
        raise ValueError("the script is already in that language")
    scenes = rec.get("scenes") or []
    name = LANG_NAMES.get(lang, lang)
    system = council("copy", "critic", language=lang, story="copy",
                     task=f"Transcreate a spoken video script into {name} for the same person to say on camera.")
    user = ("Rewrite each scene in " + name + " as natural SPOKEN language (not a literal translation): same meaning, "
            "same energy, idioms a native speaker would use, about the same number of syllables so the timing "
            "holds. Keep names, numbers and product names. Return JSON {\"title\": string, \"scenes\": [string, ...]} "
            "with exactly " + str(len(scenes)) + " scenes in the same order.\n\nTitle: " + str(rec.get("title") or "") +
            "\n" + "\n".join(f"Scene {i + 1}: {sc['text']}" for i, sc in enumerate(scenes)))
    with account_router(account) as router:
        if router is None:
            raise LookupError("no AI writer is configured")
        out = ask_json(router, system, user, _Transcreated, max_tokens=2500)
    if out is None or len(out.scenes) != len(scenes):
        raise RuntimeError("the writer returned no usable translation")
    body = {"title": out.title or rec.get("title"), "language": lang, "rung": rec.get("rung"),
            "aspects": rec.get("aspects"), "caption_style": rec.get("captionStyle"), "source_script_id": rec["id"],
            "scenes": [{"text": txt, "look_id": sc.get("lookId"), "broll": sc.get("broll"),
                        "direction": sc.get("direction", "default")}
                       for sc, txt in zip(scenes, out.scenes)]}
    return create(aid, twin, body)
