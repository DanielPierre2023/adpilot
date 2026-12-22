"""Twin Studio — a person's own face and voice, with consent, and the script studio.

Twins are per ACCOUNT (``PLAN_FEATURES["twins"]``), not per brand.

* ``GET    /twins``                        — the account's twins, availability, the credit
  table, the consent sentence template and the clip bounds.
* ``POST   /twins``                        — name + owned portrait -> a consent-pending twin
  with its consent sentence (**402** ``not_in_plan`` / ``twin_limit``).
* ``POST   /twins/{id}/consent``           — the uploaded consent clip (``POST
  /media/upload-video`` first) -> 202 + the ``twin.verify`` job.
* ``PATCH  /twins/{id}`` / ``DELETE``      — rename / delete on request (looks, voice and
  the reference recording go with it; finished clips stay in the gallery).
* ``POST   /twins/{id}/looks``             — a look (outfit / setting) -> 202 + job;
  ``DELETE /twins/{id}/looks/{image_id}``.
* ``POST   /twins/{id}/voice`` ``{rung}``   — economy (instant, ready at once) or premium
  (one-time clone -> 202 + job); ``DELETE`` forgets the voice.
* ``GET/POST /twins/scripts``, ``GET/PATCH/DELETE /twins/scripts/{sid}``,
  ``POST /twins/scripts/{sid}/render`` (202 + job), ``POST /twins/scripts/{sid}/translate``.

Guards: editor role (viewer for reads), an active account, the ``twin`` rate limit. No
provider or model name, voice id or transcript ever reaches the tenant.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .. import twin as tw                                   # registers twin.* jobs
from ..twin import scripts as ts
from ._intel_common import rate_limit
from .deps import current_account_id, new_router, require_active_account, require_role

_log = logging.getLogger("adpilot.api.twin")
router = new_router(tags=["twins"])
_TID = re.compile(r"^tw[0-9a-f]{20}$")
_SID = re.compile(r"^ts[0-9a-f]{20}$")


def _mutation_guard(_editor=Depends(require_role("editor")), aid=Depends(current_account_id)):
    """Serialize short interactive twin mutations across API replicas per account."""
    import time
    from ..store import get_store

    store = get_store()
    rid = "twin.mutation.v2"
    state = store.control_read(aid, rid)
    expected = int(state.get("seq", 0))
    now = time.time()
    if state.get("until", 0) > now or not store.control_commit(aid, [
        {"rid": rid, "expected": expected, "value": {"until": now + 240}}
    ]):
        raise HTTPException(409, "Another twin change is in progress. Please retry.")
    try:
        yield
    finally:
        try:
            store.control_commit(aid, [{"rid": rid, "expected": expected + 1, "value": {"until": 0}}])
        except Exception:
            _log.warning("Twin mutation lock will expire automatically.")


class TwinCreate(BaseModel):
    name: str = Field(min_length=1, max_length=tw.MAX_NAME)
    portrait_image_id: str = Field(min_length=8, max_length=128)
    language: str = Field("en", min_length=2, max_length=5)


class TwinPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=tw.MAX_NAME)


class ConsentBody(BaseModel):
    video_id: str = Field(min_length=8, max_length=128)


class LookBody(BaseModel):
    prompt: str = Field(min_length=4, max_length=tw.MAX_LOOK_PROMPT)


class VoiceBody(BaseModel):
    rung: str = Field("economy", min_length=1, max_length=16)


class SceneBody(BaseModel):
    id: Optional[str] = Field(None, max_length=16)
    text: str = Field(min_length=1, max_length=ts.MAX_SCENE_CHARS)
    look_id: Optional[str] = Field(None, max_length=128)
    broll: Optional[str] = Field(None, max_length=ts.MAX_BROLL)


class ScriptCreate(BaseModel):
    twin_id: str = Field(min_length=22, max_length=22)
    title: Optional[str] = Field(None, max_length=ts.MAX_TITLE)
    language: Optional[str] = Field(None, max_length=5)
    scenes: list[SceneBody] = Field(min_length=1, max_length=ts.MAX_SCENES)
    aspects: list[str] = Field(default_factory=lambda: ["9:16"], max_length=4)
    rung: str = Field("economy", max_length=16)
    caption_style: Optional[str] = Field(None, max_length=16)


class ScriptPatch(BaseModel):
    title: Optional[str] = Field(None, max_length=ts.MAX_TITLE)
    language: Optional[str] = Field(None, max_length=5)
    scenes: Optional[list[SceneBody]] = Field(None, min_length=1, max_length=ts.MAX_SCENES)
    aspects: Optional[list[str]] = Field(None, max_length=4)
    rung: Optional[str] = Field(None, max_length=16)
    caption_style: Optional[str] = Field(None, max_length=16)


class TranslateBody(BaseModel):
    language: str = Field(min_length=2, max_length=5)


def _twin(aid: str, tid: str) -> dict:
    if not _TID.match(tid or ""):
        raise HTTPException(404, "unknown twin")
    rec = tw.get(aid, tid)
    if not rec:
        raise HTTPException(404, "unknown twin")
    return rec


def _script(aid: str, sid: str) -> dict:
    if not _SID.match(sid or ""):
        raise HTTPException(404, "unknown script")
    rec = ts.get(aid, sid)
    if not rec:
        raise HTTPException(404, "unknown script")
    return rec


def _unavailable():
    return HTTPException(503, {"message": "Twin Studio is not available right now.", "code": "twin_unavailable"})


def _credits() -> dict:
    from .. import entitlements as ent

    return {"look": tw.look_fee(), "clone": {r: tw.clone_fee(r) for r in tw.VOICE_RUNGS},
            "avatar_per_block": {r: ent.credits_for("avatar", 1, quality=r, duration_s=ent.VIDEO_BLOCK_SECONDS)
                                 for r in tw.AVATAR_RUNGS},
            "speech_per_1k": {r: ent.credits_for("speech", 1, quality=r) for r in tw.VOICE_RUNGS},
            "broll_each": ent.credits_for("video", 1, quality="broll", duration_s=ts.BROLL_S),
            "block_seconds": ent.VIDEO_BLOCK_SECONDS}


# --------------------------------------------------------------------------- #
# Twins
# --------------------------------------------------------------------------- #
@router.get("/twins")
def twins_list(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import entitlements as ent

    p = ent.plan(ent.plan_of(aid))
    rows = tw._records(aid)
    preview = None
    if _preview_owner(aid, _r):
        from ..store import get_store
        preview = "replay" if get_store().control_read(aid, "twin.economy.preview.v1").get("used") else "WaveSpeed"
    import hashlib
    scope = hashlib.sha256(f"{aid}:{_r.get('id')}".encode()).hexdigest()[:24]
    from ..twin import motion
    return {"quality_access": _r.get("role") == "owner", "motion_available": motion.enabled(), "studio_scope": scope, "owner_preview": preview, "twins": [tw.public(r) for r in rows], "limit": int(p["features"]["twins"]),
            "available": tw.available(), "premium_voice": tw.premium_voice_available(),
            "premium_in_plan": bool(p["features"]["premium_presenter"]), "credits": _credits(),
            "consent": {"template": tw.CONSENT_SENTENCE, "min_seconds": tw.CONSENT_MIN_S,
                        "max_seconds": tw.CONSENT_MAX_S},
            "limits": {"looks": tw.LOOKS_MAX, "scenes": ts.MAX_SCENES, "scene_chars": ts.MAX_SCENE_CHARS,
                       "aspects": list(ts.ASPECTS), "rungs": list(ts.RUNGS)}}


@router.post("/twins", status_code=201)
def twins_create(req: TwinCreate, request: Request, _r=Depends(require_role("editor")),
                 acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    from .. import entitlements as ent

    aid = acct["id"]
    rate_limit("twin", aid)
    if not tw.available():
        raise _unavailable()
    try:
        rec = tw.create(aid, name=req.name, portrait_image_id=req.portrait_image_id, language=req.language)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except ValueError as e:
        raise HTTPException(404, str(e))
    return JSONResponse(tw.public(rec), status_code=201)


@router.post("/twins/{tid}/consent", status_code=202)
def twins_consent(tid: str, req: ConsentBody, _r=Depends(require_role("editor")),
                  acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    aid = acct["id"]
    rate_limit("twin", aid)
    _twin(aid, tid)
    if not tw.available():
        raise _unavailable()
    try:
        out = tw.submit_consent(aid, tid, video_id=req.video_id)
    except KeyError:
        raise HTTPException(404, "unknown twin")
    except ValueError as e:
        raise HTTPException(409 if "checked" in str(e) else 404, str(e))
    return JSONResponse({"twin": tw.public(out), "job_id": out["job_id"], "status_url": f"/jobs/{out['job_id']}"},
                        status_code=202)


# --------------------------------------------------------------------------- #
# Scripts
# --------------------------------------------------------------------------- #
@router.get("/twins/scripts")
def scripts_list(twin_id: Optional[str] = None, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    if twin_id and not _TID.match(twin_id):
        raise HTTPException(404, "unknown twin")
    rows = ts._records(aid, twin_id=twin_id)
    twins = {}
    out = []
    for r in rows:
        t = twins.get(r.get("twinId"))
        if t is None:
            t = tw.get(aid, r.get("twinId") or "") or {}
            twins[r.get("twinId")] = t
        out.append(ts.public(r, t or None, aid=aid))
    return {"scripts": out}


@router.post("/twins/scripts", status_code=201)
def scripts_create(req: ScriptCreate, _r=Depends(require_role("editor")), acct=Depends(require_active_account)):
    aid = acct["id"]
    rate_limit("twin", aid)
    twin = _twin(aid, req.twin_id)
    try:
        body = req.model_dump()
        for raw, scene in zip(req.scenes, body["scenes"]):
            if "look_id" not in raw.model_fields_set and twin.get("defaultLookId"):
                scene["look_id"] = twin["defaultLookId"]
        rec = ts.create(aid, twin, body)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return JSONResponse(ts.public(rec, twin), status_code=201)


@router.get("/twins/scripts/{sid}")
def scripts_get(sid: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rec = _script(aid, sid)
    return ts.public(rec, tw.get(aid, rec.get("twinId") or ""), aid=aid)


@router.patch("/twins/scripts/{sid}")
def scripts_patch(sid: str, req: ScriptPatch, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    rec = _script(aid, sid)
    try:
        rec = ts.update(aid, sid, req.model_dump(exclude_unset=True))
    except KeyError:
        raise HTTPException(404, "unknown script")
    except ValueError as e:
        raise HTTPException(409 if "rendering" in str(e) else 422, str(e))
    return ts.public(rec, tw.get(aid, rec.get("twinId") or ""), aid=aid)


@router.delete("/twins/scripts/{sid}")
def scripts_delete(sid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    _script(aid, sid)
    try:
        ts.delete(aid, sid)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"deleted": True, "id": sid}


@router.post("/twins/scripts/{sid}/render", status_code=202)
def scripts_render(sid: str, assembly_only: bool = False, review: Optional[str] = None, _r=Depends(require_role("editor")), acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    from .. import entitlements as ent

    aid = acct["id"]
    rate_limit("twin", aid)
    rec = _script(aid, sid)
    twin = _twin(aid, rec.get("twinId") or "")
    if not tw.available():
        raise _unavailable()
    if review is not None and review != ts.review(rec, twin):
        raise HTTPException(409, "The script or presenter changed. Review it again.")
    try:
        out = ts.start_render(aid, rec, twin, assembly_only=assembly_only)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except ValueError as e:
        raise HTTPException(409, str(e))
    return JSONResponse({**out, "status_url": f"/jobs/{out['job_id']}", "script_id": sid}, status_code=202)


@router.post("/twins/scripts/{sid}/translate", status_code=201)
def scripts_translate(sid: str, req: TranslateBody, _r=Depends(require_role("editor")),
                      acct=Depends(require_active_account)):
    aid = acct["id"]
    rate_limit("twin", aid)
    rec = _script(aid, sid)
    twin = _twin(aid, rec.get("twinId") or "")
    try:
        new = ts.translate(aid, rec, twin, req.language, acct)
    except LookupError:
        raise HTTPException(503, {"message": "No AI writer is configured for this account.", "code": "no_llm"})
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return JSONResponse(ts.public(new, twin), status_code=201)


# --------------------------------------------------------------------------- #
# Twin by id
# --------------------------------------------------------------------------- #
@router.get("/twins/{tid}")
def twins_get(tid: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return tw.public(_twin(aid, tid))


@router.patch("/twins/{tid}")
def twins_patch(tid: str, req: TwinPatch, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    _twin(aid, tid)
    try:
        return tw.update(aid, tid, name=req.name)
    except KeyError:
        raise HTTPException(404, "unknown twin")


@router.delete("/twins/{tid}")
def twins_delete(tid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    _twin(aid, tid)
    tw.delete(aid, tid)
    return {"deleted": True, "id": tid}


@router.post("/twins/{tid}/looks", status_code=202)
def twins_look(tid: str, req: LookBody, _r=Depends(require_role("editor")), acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    from .. import entitlements as ent

    aid = acct["id"]
    rate_limit("twin", aid)
    _twin(aid, tid)
    if not tw.available():
        raise _unavailable()
    try:
        out = tw.add_look(aid, tid, prompt=req.prompt)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except KeyError:
        raise HTTPException(404, "unknown twin")
    except ValueError as e:
        raise HTTPException(409, str(e))
    return JSONResponse({**out, "status_url": f"/jobs/{out['job_id']}"}, status_code=202)


@router.delete("/twins/{tid}/looks/{image_id}")
def twins_look_delete(tid: str, image_id: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    from .. import gallery

    from ..twin.assets import idle
    try:
        idle(aid, _twin(aid, tid))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    mid = gallery.clean_id(image_id) or (image_id if re.match(r"^lk[0-9a-f]{12}$", image_id or "") else None)
    if not mid or not tw.delete_look(aid, tid, mid):
        raise HTTPException(404, "unknown look")
    return {"deleted": True, "id": mid}


@router.post("/twins/{tid}/hd-check")
def hd_check(tid: str, _r=Depends(require_role("editor")), acct=Depends(require_active_account)):
    aid = acct["id"]
    rate_limit("twin", aid)
    try:
        return tw.check_hd(aid, _twin(aid, tid))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


class RecoveryBody(BaseModel):
    task: str = Field("", pattern=r"^(?:[a-f0-9]{32})?$")
    expected: str = Field("", pattern=r"^(?:ap1[a-f0-9]{20})?$")


@router.post("/twins/{tid}/recover-hd")
def recover_hd(tid: str, req: RecoveryBody, user=Depends(require_role("owner")), acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    from .. import entitlements as ent
    from ..twin.recovery import recover

    aid = acct["id"]
    if not _preview_owner(aid, user):
        raise HTTPException(403, "Platform owner required.")
    rate_limit("twin", aid)
    _twin(aid, tid)
    try:
        return recover(aid, tid, req.task, req.expected)
    except ent.EntitlementError as exc:
        raise ent.http_error(exc) from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/twins/{tid}/voice")
def twins_voice(tid: str, req: VoiceBody, _r=Depends(require_role("editor")), acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    from .. import entitlements as ent

    aid = acct["id"]
    rate_limit("twin", aid)
    _twin(aid, tid)
    if req.rung not in tw.VOICE_RUNGS:
        raise HTTPException(422, "unknown voice tier")
    if not tw.available():
        raise _unavailable()
    try:
        out = tw.set_voice(aid, tid, rung=req.rung)
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    except KeyError:
        raise HTTPException(404, "unknown twin")
    except ValueError as e:
        raise HTTPException(409, str(e))
    code = 202 if out.get("job_id") else 200
    if out.get("job_id"):
        out["status_url"] = f"/jobs/{out['job_id']}"
    return JSONResponse(out, status_code=code)


@router.delete("/twins/{tid}/voice")
def twins_voice_delete(tid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    _twin(aid, tid)
    tw.delete_voice(aid, tid)
    return {"deleted": True, "id": tid}




def _preview_owner(aid, user):
    from ..auth import is_platform_admin
    return aid == "default" and is_platform_admin(user) and user.get("role") == "owner"


@router.post("/twins/{tid}/economy-preview")
def economy_preview(tid: str, user=Depends(require_role("owner")), acct=Depends(require_active_account)):
    """One explicit, fixed-text audio test for the operator. Never schedule an avatar."""
    import base64
    import time
    from ..store import get_store
    from ..video import pipeline as pl
    from ..video.fetch import fetch_media
    from .tool_control import row

    aid = acct["id"]
    if not _preview_owner(aid, user):
        raise HTTPException(404, "unavailable")
    rate_limit("twin", aid)
    rec = _twin(aid, tid)
    consent = rec.get("consent") or {}
    voice = rec.get("voice") or {}
    if (rec.get("status") != "ready" or not consent.get("verifiedAt") or not consent.get("audioId")
            or (consent.get("checks") or {}).get("code_heard") is not True
            or voice.get("status") != "ready" or voice.get("rung") != "economy"):
        raise HTTPException(409, "Verify consent and activate Economy first.")
    lang = rec.get("language") or "en"
    text = {
        "en": "Welcome to AdPilot. This is a short AI-generated voice test.",
        "de": "Willkommen bei AdPilot. Dies ist ein kurzer KI-generierter Stimmtest.",
        "ro": "Bun venit la AdPilot. Acesta este un test vocal generat cu inteligență artificială.",
        "fr": "Bienvenue sur AdPilot. Ceci est un essai de voix générée par intelligence artificielle.",
        "el": "Καλώς ήρθατε στο AdPilot. Αυτή είναι μια δοκιμή φωνής με τεχνητή νοημοσύνη.",
    }.get(lang)
    key = tw._key()
    if not text or not key or tw.speech_model(rec).id != "heygen/voice/turbo":
        raise _unavailable()
    usd = tw.speech_cost_usd(rec, len(text))
    if not (0 < usd <= 0.005) or not pl._house_budget_ok(aid, usd):
        raise HTTPException(429, "Preview budget unavailable.")
    store = get_store()
    rid = "twin.economy.preview.v1"
    old = store.control_read(aid, rid)
    if old.get("seq", 0) or not store.control_commit(aid, [row(rid, old, {"used": 1})]):
        raise HTTPException(409, "The one-time preview was already requested.")
    try:
        submitted = tw.submit_speech(rec, text, lang, key)
        pl._record_spend(aid, usd)
        for _ in range(15):
            result = tw._provider().poll(submitted, key)
            if result.state == "done":
                audio = fetch_media(result.url, timeout=10, max_bytes=2_000_000, deadline=12)
                if not audio or not 0 < tw._seconds_of(audio, ".mp3") <= 30:
                    break
                current = _twin(aid, tid)
                if current.get("status") != "ready" or current.get("voice") != voice or current.get("consent") != consent:
                    break
                return JSONResponse({"mp3": base64.b64encode(audio).decode("ascii")},
                                    headers={"Cache-Control": "private, no-store"})
            if result.state != "pending":
                break
            time.sleep(1)
    except Exception:
        pass
    raise HTTPException(502, "Preview unavailable. No automatic retry.")


@router.get("/twins/{tid}/scene-audio")
def operator_scene_audio(tid: str, user=Depends(require_role("owner")), acct=Depends(require_active_account)):
    """Play an existing current scene for the verified operator, with no provider call."""
    from fastapi.responses import Response
    from .. import gallery
    from ..video import pipeline as pl
    aid = acct["id"]
    if not _preview_owner(aid, user):
        raise HTTPException(404, "unavailable")
    rate_limit("twin", aid)
    rec = _twin(aid, tid)
    consent = rec.get("consent") or {}
    voice = rec.get("voice") or {}
    if (rec.get("status") != "ready" or not consent.get("verifiedAt") or not consent.get("audioId")
            or (consent.get("checks") or {}).get("code_heard") is not True
            or voice.get("status") != "ready" or voice.get("rung") != "economy"):
        raise HTTPException(409, "Verify consent and activate Economy first.")
    for script in ts._records(aid, twin_id=tid, limit=20):
        if script.get("twinId") != tid or script.get("createdAt", 0) < consent["verifiedAt"]:
            continue
        for scene in script.get("scenes") or []:
            audio_id = (scene.get("render") or {}).get("audioId")
            if (not audio_id or audio_id == consent["audioId"] or not pl._owned(audio_id, aid)
                    or not ts._current(script, scene, rec, aid)):
                continue
            audio = gallery.load_audio(audio_id)
            if not audio:
                continue
            current = _twin(aid, tid)
            if current.get("status") != "ready" or current.get("voice") != voice or current.get("consent") != consent:
                raise HTTPException(409, "Consent changed")
            mime = "audio/wav" if audio.startswith(b"RIFF") else "audio/mpeg"
            return Response(audio, media_type=mime, headers={"Cache-Control": "private, no-store",
                                                            "X-Content-Type-Options": "nosniff"})
    raise HTTPException(404, "No current scene audio")


class AppearanceBody(BaseModel):
    action: str = Field(max_length=12)
    image: str = Field(default="", max_length=12_000_100)
    name: str = Field(default="", max_length=100)
    selected: Optional[str] = Field(default=None, max_length=128)
    video_id: Optional[str] = Field(default=None, max_length=128)
    authorized: bool = False


@router.post("/twins/{tid}/appearance")
def appearance(tid: str, req: AppearanceBody, _r=Depends(require_role("editor")), aid=Depends(current_account_id), _guard=Depends(_mutation_guard)):
    from ..twin.assets import change
    from .. import entitlements as ent

    if req.action == "motion" and not ent.plan(ent.plan_of(aid))["features"]["premium_presenter"]:
        raise HTTPException(403, "Motion imports require premium rendering.")

    rate_limit("twin", aid)
    rec = _twin(aid, tid)
    try:
        return tw.public(change(aid, rec, **req.model_dump()))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/twins/scripts/{sid}/quality-report")
def quality_report(sid: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    rec = _script(aid, sid)
    if not rec.get("outputs"):
        raise HTTPException(409, "No export to report.")
    seq = int(rec.get("outputSeq") or rec.get("renderSeq") or 0)
    ts.pl._store().put_record("twin_quality", f"{sid}-{seq}",
                              {"script": sid, "sequence": seq, "issue": "sync",
                               "outputs": [o.get("video_id") for o in rec["outputs"].values()]}, aid)
    return {"recorded": True}


@router.get("/twins/ops/quality")
def quality_summary(_r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    store = ts.pl._store()
    rows = store.list_records(ts.SCRIPTS, aid, limit=200)
    reports = store.list_records("twin_quality", aid, limit=200)
    modes = {}
    for row in rows:
        for scene in row.get("scenes", []):
            mode = (scene.get("render") or {}).get("syncCheck")
            if mode:
                modes[mode] = modes.get(mode, 0) + 1
    return {"scripts_sampled": len(rows), "scene_checks": modes,
            "failed": sum(r.get("status") == "failed" for r in rows),
            "reports": [{"script": r["script"], "sequence": r["sequence"]} for r in reports]}


@router.post("/twins/scripts/{sid}/preview", status_code=201)
def preview(sid: str, review: str, _r=Depends(require_role("editor")),
            acct=Depends(require_active_account), _guard=Depends(_mutation_guard)):
    aid = acct["id"]
    rate_limit("twin", aid)
    rec = _script(aid, sid)
    twin = _twin(aid, rec["twinId"])
    if not rec.get("scenes") or review != ts.review(rec, twin):
        raise HTTPException(409, "Review this script again.")
    first = rec["scenes"][0]
    if not tw.face_image_id(twin, first.get("lookId")):
        raise HTTPException(409, "Choose a saved appearance.")
    text = " ".join(first["text"].split()[:18])[:160]
    body = {"source_script_id": sid, "title": text[:40], "language": rec["language"],
            "rung": rec["rung"], "aspects": rec["aspects"][:1], "caption_style": rec["captionStyle"],
            "scenes": [{"text": text, "look_id": first.get("lookId")}]}
    return ts.public(ts.create(aid, twin, body), twin, aid=aid)
