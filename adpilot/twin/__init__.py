"""Twin Studio — a person's own face and voice, with consent, on the model ladder.

A *twin* belongs to an account (``PLAN_FEATURES[plan]["twins"]`` of them; -1 = no fixed
limit) and is made in two steps:

1. ``POST /twins``: a name + a portrait the account owns. The twin is *consent_pending* and
   carries a consent sentence with a random four-digit code, shown to the person.
2. ``POST /twins/{id}/consent``: a short clip (10-120 s) of the person reading that sentence
   and then speaking freely. The ``twin.verify`` job extracts the audio, transcribes it on
   the house speech-to-text (``stt.py``) and checks that the code is heard; the twin is
   *ready* with the consent clip, the check results and the time stored (the face match is
   recorded as *not checked* — it is not done yet). The extracted audio is the reference
   for the voice.

Then:

* **Looks** (``twin.look``): up to LOOKS_MAX outfit / setting variants of the portrait,
  identity kept, on the ladder's premium image-edit rung; one ``image/look`` credit fee each.
* **Voice**: economy = the reference recording is cloned instantly at every speech request
  (the ladder's economy speech rung; ``clone/economy`` once); premium = a one-time clone on
  the premium clone rung (``twin.voice`` job, ``clone/premium``), then HD speech. The voice
  id never leaves the server and is never used for another account's content.
* **Scripts** (``scripts.py``): the script studio and the ``twin.render`` job.

Deleting a twin deletes its looks, its voice and its reference recording (delete on
request); renders already in the gallery stay. House-only by design: no customer key is
ever used; the house spend ceilings are checked before every reservation and every submit.
No provider or model name reaches the tenant. Every output is marked as AI-generated
(EU AI Act Art. 50(2)); a twin clip shows a real person saying words a model voiced, so the
publisher must disclose it (Art. 50(4)) — the brand's AI label does that on publish.
"""
from __future__ import annotations

import logging
import os
import re
import secrets as _rand
import subprocess
import tempfile
import time
import unicodedata
from typing import Optional

from .. import jobs
from . import framing
from ..video import pipeline as pl

_log = logging.getLogger("adpilot.twin")

TWINS = "twins"
JOB_VERIFY = "twin.verify"
JOB_LOOK = "twin.look"
JOB_VOICE = "twin.voice"
LOOKS_MAX = 12
MAX_NAME = 60
MAX_LOOK_PROMPT = 400
CONSENT_MIN_S, CONSENT_MAX_S = 10, 120
CONSENT_CODE_DIGITS = 4
VOICE_RUNGS = ("economy", "premium")
AVATAR_RUNGS = ("economy", "standard", "premium")
STATUSES = ("consent_pending", "checking", "consent_failed", "ready")
LANGS = ("en", "ro", "el", "fr", "de")
_ID_RE = re.compile(r"^tw[0-9a-f]{20}$")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# The consent sentence the person reads on camera (the code is spoken digit by digit).
CONSENT_SENTENCE = {
    "en": "I am {name}. I allow this AdPilot account to make videos with my face and my voice. My code is {code}.",
    "ro": "Eu sunt {name}. Permit acestui cont AdPilot să facă videoclipuri cu fața și vocea mea. Codul meu este {code}.",
    "el": "Είμαι {name}. Επιτρέπω σε αυτόν τον λογαριασμό AdPilot να δημιουργεί βίντεο με το πρόσωπό μου και τη φωνή μου. Ο κωδικός μου είναι {code}.",
    "fr": "Je suis {name}. J’autorise ce compte AdPilot à créer des vidéos avec mon visage et ma voix. Mon code est {code}.",
    "de": "Ich bin {name}. Ich erlaube diesem AdPilot-Konto, Videos mit meinem Gesicht und meiner Stimme zu erstellen. Mein Code ist {code}.",
}
# number words a transcript may use instead of digits (accents stripped before matching)
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "unu": 1, "doi": 2, "trei": 3, "patru": 4, "cinci": 5, "sase": 6, "sapte": 7, "opt": 8, "noua": 9,
    "μηδεν": 0, "ενα": 1, "δυο": 2, "τρια": 3, "τεσσερα": 4, "πεντε": 5, "εξι": 6, "επτα": 7, "εφτα": 7,
    "οκτω": 8, "οχτω": 8, "εννεα": 9, "εννια": 9,
    "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "sept": 7, "huit": 8, "neuf": 9,
    "null": 0, "eins": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4, "funf": 5, "fuenf": 5, "sechs": 6,
    "sieben": 7, "acht": 8, "neun": 9,
}


def _provider():
    from ..providers import video_router as vr

    return vr.get_provider("wavespeed")


def _key() -> str:
    from ..providers import video_router as vr

    return vr.house_key(_provider())


def available() -> bool:
    """Twins can be made: a house aggregator key, an avatar model on the economy rung and
    a speech-to-text engine for the consent check."""
    from ..providers import catalog
    from . import stt

    try:
        return bool(_key() and catalog.pick("avatar", "simple").id and stt.available())
    except Exception:
        return False


def premium_voice_available() -> bool:
    from ..providers import catalog

    try:
        return bool(_key() and catalog.pick("clone", "complex").id)
    except Exception:
        return False


def clean(text: str, cap: int) -> str:
    return _CTRL.sub("", re.sub(r"\s+", " ", str(text or ""))).strip()[:cap]


def new_code() -> str:
    return "".join(str(_rand.randbelow(10)) for _ in range(CONSENT_CODE_DIGITS))


def consent_sentence(language: str, name: str, code: str) -> str:
    lang = (language or "en")[:2].lower()
    spoken = " ".join(code)
    return CONSENT_SENTENCE.get(lang, CONSENT_SENTENCE["en"]).format(name=name, code=spoken)


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def code_heard(transcript: str, code: str) -> bool:
    """The code's digits, in order, in the transcript (digits or number words)."""
    stream = []
    for tok in re.findall(r"[^\W_]+", _fold(transcript or "")):
        if tok.isdigit():
            stream.extend(tok)
        elif tok in _NUMBER_WORDS:
            stream.append(str(_NUMBER_WORDS[tok]))
    return bool(code) and code in "".join(stream)


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #
def _records(aid: str, *, limit: int = 200) -> list[dict]:
    rows = pl._store().list_records(TWINS, aid, limit=limit)
    out = [r for r in rows if r.get("status") != "deleted"]
    out.sort(key=lambda r: float(r.get("createdAt") or 0), reverse=True)
    return out


def count(aid: str) -> int:
    return len(_records(aid))


def get(aid: str, tid: str) -> Optional[dict]:
    if not _ID_RE.match(tid or ""):
        return None
    rec = pl._store().get_record(TWINS, tid, aid)
    if not rec or rec.get("status") == "deleted":
        return None
    return rec


def _put(rec: dict, tid: str, aid: str) -> dict:
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    body["updatedAt"] = time.time()
    pl._store().put_record(TWINS, tid, body, aid)
    return {**body, "id": tid}


def public(rec: dict) -> dict:
    """What a tenant sees: no provider names, no voice ids, no transcript."""
    from ..private_tools.policy import enabled
    c = rec.get("consent") or {}
    v = rec.get("voice") or {}
    def automatic(source, mid):
        record = source.get("framing")
        if rec.get("status") == "ready" and framing.current(record, mid):
            return record["mode"]
        return None

    looks = [{"id": lk.get("id"), "image_id": lk.get("imageId"), "url": lk.get("url"), "prompt": lk.get("prompt"),
              "auto_direction": automatic(lk, lk.get("imageId")), "status": lk.get("status") or "ready"} for lk in rec.get("looks") or []]
    return {"id": rec.get("id"), "name": rec.get("name"), "language": rec.get("language"),
            "status": rec.get("status"),
            "default_look_id": rec.get("defaultLookId"),
            "portrait": {"image_id": rec.get("portraitId"), "url": rec.get("portraitUrl"),
                         "auto_direction": automatic(rec, rec.get("portraitId"))},
            "consent": {"sentence": c.get("sentence"), "code": c.get("code"), "clip_video_id": c.get("clipVideoId"),
                        "clip_seconds": c.get("clipSeconds"), "verified_at": c.get("verifiedAt"), "encrypted": bool(c.get("protected")),
                        "private_renewal": bool(not c.get("protected") and rec.get("language") == "en"
                                                and enabled(rec.get("accountId"), "voice")),
                        "checks": c.get("checks"), "error": c.get("error")},
            "voice": {"status": v.get("status") or "none", "rung": v.get("rung"), "error": v.get("error")},
            "looks": looks, "looks_max": LOOKS_MAX, "error": rec.get("error"), "job_id": rec.get("jobId"),
            "ai_generated": True, "likeness": "consented" if rec.get("status") == "ready" else "pending",
            "createdAt": rec.get("createdAt")}


def provenance_record(rec: Optional[dict] = None) -> dict:
    """The machine-readable record of a twin clip (EU AI Act Art. 50(2)): synthetic footage
    and voice of a real person who consented on camera; a deep fake under Art. 50(4), to be
    disclosed by the publisher (the brand's AI label does it on publish)."""
    from ..shield import provenance

    out = provenance.media_record("video", source="trainedAlgorithmicMedia")
    out["ai_elements"] = ["footage", "voice"]
    out["deep_fake"] = True
    out["likeness"] = {"consent": "recorded on camera", "consent_clip": (rec or {}).get("consent", {}).get("clipVideoId"),
                       "verified_at": (rec or {}).get("consent", {}).get("verifiedAt")}
    return out


# --------------------------------------------------------------------------- #
# Create / consent / edit / delete
# --------------------------------------------------------------------------- #
def create(account_id: Optional[str], *, name: str, portrait_image_id: str, language: str = "en") -> dict:
    """Gate (plan feature, account limit, portrait owned) and store a consent-pending twin.
    Raises EntitlementError / ValueError before anything is stored."""
    from .. import entitlements as ent
    from .. import gallery

    aid = pl._aid(account_id)
    p = ent.require_feature(aid, "twins")
    limit = int(p["features"]["twins"])
    if limit >= 0 and count(aid) >= limit:
        raise ent.QuotaExceeded(
            f"The {p['name']} plan keeps up to {limit} twin{'s' if limit != 1 else ''} — "
            "delete one or upgrade to make another.", code="twin_limit")
    pid = gallery.clean_id(portrait_image_id)
    if not pid or not pl._owned(pid, aid):
        raise ValueError("unknown portrait")
    name = clean(name, MAX_NAME) or "Me"
    lang = (language or "en")[:2].lower()
    lang = lang if lang in LANGS else "en"
    code = new_code()
    tid = "tw" + _rand.token_hex(10)
    rec = {"name": name, "language": lang, "status": "consent_pending", "portraitId": pid,
           "portraitUrl": f"/gallery/{pid}.png",
           "consent": {"code": code, "sentence": consent_sentence(lang, name, code), "issuedAt": time.time(),
                       "clipVideoId": None, "clipSeconds": None, "audioId": None, "verifiedAt": None,
                       "checks": None, "error": None},
           "voice": {"status": "none"}, "looks": [], "error": None, "jobId": None, "createdAt": time.time()}
    return _put(rec, tid, aid)


def submit_consent(account_id: Optional[str], tid: str, *, video_id: str) -> dict:
    """Attach the consent clip and queue the check. Raises KeyError (unknown twin),
    ValueError (clip not owned / twin already ready)."""
    from .. import gallery

    aid = pl._aid(account_id)
    rec = get(aid, tid)
    if not rec:
        raise KeyError(tid)
    if rec.get("status") == "checking":
        raise ValueError("the consent clip is being checked")
    vid = gallery.clean_id(video_id)
    if not vid or not pl._owned(vid, aid):
        raise ValueError("unknown clip")
    c = rec.get("consent") or {}
    from ..private_tools.service import invalidate_twin
    if rec.get("status") == "ready":
        if (rec.get("voice") or {}).get("status") == "cloning":
            raise ValueError("the voice is being checked")
        rec["previousConsent"] = dict(c)
    invalidate_twin(aid, tid)
    c.update(clipVideoId=vid, clipSeconds=None, verifiedAt=None, checks=None, error=None)
    rec["consent"] = c
    rec["status"] = "checking"
    rec["error"] = None
    key = f"twin-verify:{tid}:{vid}"
    rec["jobId"] = jobs.idempotent_job_id(JOB_VERIFY, aid, key)
    _put(rec, tid, aid)
    try:
        job = jobs.enqueue(JOB_VERIFY, {"twin_id": tid, "clip": vid}, aid, max_attempts=3,
                           idempotency_key=key)
    except Exception:
        if rec.get("previousConsent"):
            rec.update(status="ready", consent=rec.pop("previousConsent"))
        else:
            rec.update(status="consent_pending")
        _put(rec, tid, aid)
        raise
    return {**rec, "job_id": job["id"]}


def update(aid: str, tid: str, *, name: Optional[str] = None) -> dict:
    rec = get(aid, tid)
    if not rec:
        raise KeyError(tid)
    if name is not None:
        n = clean(name, MAX_NAME)
        if n:
            rec["name"] = n
            c = rec.get("consent") or {}
            if rec.get("status") == "consent_pending" and c.get("code"):
                c["sentence"] = consent_sentence(rec.get("language") or "en", n, c["code"])
                rec["consent"] = c
    return public(_put(rec, tid, aid))


def _forget_media(media_ids: list) -> None:
    """Best effort deletion of the twin's own files (local disk and the durable store)."""
    from .. import gallery
    from ..store import get_store

    for mid in [m for m in media_ids if m]:
        try:
            gallery.delete_local(mid)
        except Exception:
            pass
        try:
            deleter = getattr(get_store(), "delete_image", None)
            if deleter:
                deleter(mid)
        except Exception:
            pass


def delete(aid: str, tid: str) -> bool:
    """Delete on request: the record, the looks, the voice and the reference recording.
    Clips already rendered stay in the gallery (the account owns them)."""
    rec = get(aid, tid)
    if not rec:
        return False
    c = rec.get("consent") or {}
    from ..private_tools.service import invalidate_twin
    invalidate_twin(aid, tid)
    rec.pop("previousConsent", None)
    media = [c.get("audioId")] + [lk.get("imageId") for lk in rec.get("looks") or []]
    _forget_media(media)
    rec.pop("framing", None)
    rec.update(status="deleted", looks=[], voice={"status": "none"},
               consent={**c, "audioId": None, "clipVideoId": c.get("clipVideoId")})
    _put(rec, tid, aid)
    return True


def face_image_id(rec: dict, look_id: Optional[str] = None) -> Optional[str]:
    """The picture a clip should animate: the chosen look, else the portrait."""
    if look_id:
        for lk in rec.get("looks") or []:
            if lk.get("imageId") == look_id and (lk.get("status") or "ready") == "ready":
                return look_id
        return None
    return rec.get("portraitId")


# --------------------------------------------------------------------------- #
# The consent check
# --------------------------------------------------------------------------- #
def _extract_audio(clip: bytes) -> bytes:
    """The clip's sound as mono MP3 (b"" when ffmpeg cannot read it)."""
    from ..video.assemble import ffmpeg_exe

    fd, src = tempfile.mkstemp(suffix=".mp4")
    out = src[:-4] + ".mp3"
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(clip)
        p = subprocess.run([ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-vn",
                            "-ac", "1", "-ar", "44100", "-b:a", "96k", out], capture_output=True, timeout=300)
        if p.returncode != 0:
            return b""
        with open(out, "rb") as f:
            return f.read()
    except Exception:
        return b""
    finally:
        for path in (src, out):
            try:
                os.unlink(path)
            except OSError:
                pass


def _seconds_of(data: bytes, suffix: str) -> float:
    from ..video.presenter import _seconds_of as secs

    return secs(data, suffix)


@jobs.register(JOB_VERIFY)
def run_verify(ctx: jobs.JobContext) -> dict:
    from .. import gallery
    from . import stt

    aid = pl._aid(ctx.account_id)
    tid = str((ctx.payload or {}).get("twin_id") or "")
    rec = get(aid, tid)
    if not rec:
        raise jobs.PermanentError("unknown twin")
    if rec.get("status") == "ready":
        return {"status": "ready"}
    c = rec.get("consent") or {}
    vid = str(c.get("clipVideoId") or "")

    if ctx.payload.get("clip", vid) != vid:
        raise jobs.PermanentError("superseded verification")

    def fail(error: str, *, code: str = "consent_failed") -> dict:
        if rec.get("previousConsent"):
            rec.update(consent={**rec.pop("previousConsent"), "error": error}, status="ready", error=None)
            _put(rec, tid, aid)
            raise jobs.PermanentError(error)
        c["error"] = error
        rec.update(consent=c, status="consent_failed", error=error)
        _put(rec, tid, aid)
        raise jobs.PermanentError(error)

    if not vid or not pl._owned(vid, aid):
        fail("The consent clip is gone — record it again.")
    clip = gallery.load_video(vid)
    if not clip:
        fail("The consent clip could not be read — record it again.")
    ctx.progress(10, "listening to the clip")
    seconds = _seconds_of(clip, ".mp4")
    if seconds and (seconds < CONSENT_MIN_S or seconds > CONSENT_MAX_S):
        fail(f"The consent clip must be {CONSENT_MIN_S} to {CONSENT_MAX_S} seconds long.")
    audio = _extract_audio(clip)
    if not audio:
        fail("No sound was found in the clip — record it again with the microphone on.")
    if not stt.available():
        if rec.get("previousConsent"):
            fail("Verification is unavailable. The previous recording was kept.")
        rec.update(status="consent_pending", error=None)
        _put(rec, tid, aid)
        raise jobs.PermanentError("The consent check is not available right now — try again later.")
    ctx.progress(45, "checking the spoken code")
    try:
        transcript = stt.transcribe(audio, rec.get("language") or "en", account_id=aid)
    except Exception:
        if ctx.attempt >= 3:
            fail("Verification failed. Try again later.")
        raise
    if transcript is None:
        if ctx.attempt >= 3:
            fail("Verification failed. Try again later.")
        raise RuntimeError("transcription failed")           # retried by the job runner
    heard = code_heard(transcript, str(c.get("code") or ""))
    checks = {"clip_seconds": round(seconds, 1), "code_heard": heard, "face_match": "not_checked",
              "checked_at": time.time()}
    if not heard:
        c["checks"] = checks
        fail("The code was not heard clearly — read the whole sentence, with the code digit by digit.")
    from ..private_tools.policy import enabled
    protected = enabled(aid, "voice")
    saved = gallery.save_audio(audio, aid, protect=protected, durable=True)
    if not saved:
        if ctx.attempt >= 3:
            fail("The new recording could not be saved.")
        raise RuntimeError("could not store the reference recording")
    ctx.progress(90, "saving the consent")
    rec.pop("previousConsent", None)
    old_audio = c.get("audioId")
    c.update(audioId=saved[0], protected=protected, clipSeconds=round(seconds, 1), verifiedAt=time.time(), checks=checks, error=None)
    rec.update(consent=c, status="ready", error=None)
    _put(rec, tid, aid)
    if old_audio and old_audio != saved[0]:
        _forget_media([old_audio])
    framing.after_save(aid, tid, rec.get("portraitId"))
    return {"status": "ready", "checks": checks}


# --------------------------------------------------------------------------- #
# Looks
# --------------------------------------------------------------------------- #
LOOK_PROMPT = ("Edit this portrait of a real person: {prompt}. Keep the same person, the same face, the same "
               "identity and expression; photorealistic, natural skin texture, eyes clearly visible, one person "
               "only, no text, no logo, no watermark, vertical framing with the head and shoulders centred.")


def look_fee() -> int:
    from .. import entitlements as ent

    return ent.credits_for("image", 1, quality="look")


def look_cost_usd() -> float:
    return _provider().image_edit_cost_usd("2k", 2)


def add_look(account_id: Optional[str], tid: str, *, prompt: str) -> dict:
    """Reserve the look's fee and queue the edit. Raises KeyError / ValueError / EntitlementError."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    rec = get(aid, tid)
    if not rec:
        raise KeyError(tid)
    if rec.get("status") != "ready":
        raise ValueError("the twin is not ready")
    if not rec.get("portraitId"):
        raise ValueError("Add a reference portrait first.")
    looks = rec.get("looks") or []
    if len([lk for lk in looks if lk.get("status") != "failed"]) >= LOOKS_MAX:
        raise ValueError(f"a twin keeps up to {LOOKS_MAX} looks")
    prompt = clean(prompt, MAX_LOOK_PROMPT)
    if len(prompt) < 4:
        raise ValueError("describe the look in at least 4 characters")
    if not pl._house_budget_ok(aid, look_cost_usd()):
        raise ent.QuotaExceeded("The monthly image spend cap is reached — try again next period.")
    res = ent.reserve(aid, "image", 1, quality="look", byo=False, meta={"route": "twins/looks", "twin": tid})
    lid = "lk" + _rand.token_hex(6)
    look = {"id": lid, "prompt": prompt, "status": "queued", "imageId": None, "url": None,
            "reservationId": res.id, "sub": None, "createdAt": time.time()}
    looks.append(look)
    rec["looks"] = looks
    try:
        _put(rec, tid, aid)
        job = jobs.enqueue(JOB_LOOK, {"twin_id": tid, "look_id": lid}, aid, max_attempts=3,
                           idempotency_key=f"twin-look:{lid}")
    except Exception:
        ent.release(res, note="twin look could not be queued")
        raise
    look["jobId"] = job["id"]
    _put(rec, tid, aid)
    return {"look_id": lid, "job_id": job["id"], "credits_reserved": res.credits}


def delete_look(aid: str, tid: str, image_id: str) -> bool:
    rec = get(aid, tid)
    if not rec:
        return False
    looks = rec.get("looks") or []
    keep = [lk for lk in looks if lk.get("imageId") != image_id and lk.get("id") != image_id]
    if len(keep) == len(looks):
        return False
    gone = [lk.get("imageId") for lk in looks if lk not in keep]
    if rec.get("defaultLookId") in gone:
        rec.pop("defaultLookId", None)
    rec["looks"] = keep
    _put(rec, tid, aid)
    _forget_media(gone)
    return True


def _look_of(rec: dict, lid: str) -> Optional[dict]:
    for lk in rec.get("looks") or []:
        if lk.get("id") == lid:
            return lk
    return None


@jobs.register(JOB_LOOK)
def run_look(ctx: jobs.JobContext) -> dict:
    from .. import entitlements as ent
    from .. import gallery
    from ..providers import catalog
    from ..providers import video_router as vr
    from ..video.fetch import fetch_media

    aid = pl._aid(ctx.account_id)
    tid = str((ctx.payload or {}).get("twin_id") or "")
    lid = str((ctx.payload or {}).get("look_id") or "")
    rec = get(aid, tid)
    look = _look_of(rec, lid) if rec else None
    if not rec or not look:
        raise jobs.PermanentError("unknown look")
    if look.get("status") == "ready":
        return {"image_id": look.get("imageId")}
    res = ent.get_reservation(aid, look.get("reservationId") or "")

    def fail(msg: str, raw: str = ""):
        if raw:
            _log.info("twin look %s failed upstream: %s", lid, str(raw)[:160])
        look.update(status="failed", error=msg[:200])
        _put(rec, tid, aid)
        ent.release(res, note="twin look failed")
        raise jobs.PermanentError(msg)

    p = _provider()
    key = vr.house_key(p)
    if not key:
        fail("The look engine is not configured.")
    try:
        if not look.get("sub"):
            portrait = gallery.load_image(rec.get("portraitId") or "")
            if not portrait:
                fail("The portrait could not be read.")
            usd = look_cost_usd()
            if not pl._house_budget_ok(aid, usd):
                fail("The house spend ceiling is reached.")
            ctx.progress(15, "dressing the twin")
            model = catalog.pick("image_edit", "complex").id
            sub = p.submit_image_edit([(portrait, "image/png")], LOOK_PROMPT.format(prompt=look["prompt"]), key,
                                      aspect="9:16", resolution="2k", model=model)
            pl._record_spend(aid, usd)
            look.update(sub=sub.to_dict(), status="running", spendUsd=usd)
            _put(rec, tid, aid)
            raise jobs.Reschedule(pl.POLL_S, "waiting for the look")
        sub = vr.Submitted.from_dict(look["sub"])
        try:
            out = p.poll(sub, key)
        except vr.ProviderRejected as e:
            fail("The look engine refused this description — try another.", str(e))
        except Exception as e:
            _log.warning("twin look poll failed for %s: %s", lid, type(e).__name__)
            out = vr.PollResult("pending")
        if out.state == "pending":
            ctx.progress(min(85, 30 + 5 * (ctx.attempt + 1)), "dressing the twin")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the look")
        if out.state != "done" or not str(out.url or "").startswith("https://"):
            fail("The look could not be made — try another description.", out.error)
        data = fetch_media(out.url)
        if not data:
            raise RuntimeError("the look could not be downloaded")
        saved = gallery.save(pl._mark(data, "trainedAlgorithmicMedia"), account_id=aid)
        if not saved:
            raise RuntimeError("could not store the look")
        look.update(status="ready", imageId=saved[0], url=saved[1], sub=None, error=None)
        _put(rec, tid, aid)
        if res:
            ent.commit(res, used_units=1, ref=f"twin-look:{tid}:{lid}")
        if rec.get("status") == "ready":
            framing.after_save(aid, tid, saved[0], look_id=lid)
        return {"image_id": saved[0], "url": saved[1]}
    except (jobs.Reschedule, jobs.PermanentError):
        raise
    except vr.ProviderRejected as e:
        fail("The look engine refused this description — try another.", str(e))
    except Exception as e:
        if ctx.attempt >= 3:
            _log.error("twin look %s failed: %s", lid, type(e).__name__)
            fail("The look could not be made — try another description.")
        raise


# --------------------------------------------------------------------------- #
# Voice
# --------------------------------------------------------------------------- #
def clone_fee(rung: str) -> int:
    from .. import entitlements as ent

    return ent.credits_for("clone", 1, quality=rung if rung in VOICE_RUNGS else "economy")


def clone_cost_usd(rung: str) -> float:
    from ..providers import catalog

    return catalog.usd("clone", "complex" if rung == "premium" else "simple", 1)


def speech_rung(rec: dict) -> str:
    v = rec.get("voice") or {}
    return "premium" if v.get("rung") == "premium" and v.get("status") == "ready" else "economy"


def speech_model(rec: dict):
    """The speech model the twin's voice runs on (economy: instant clone from the reference
    recording; premium: the cloned voice id on the HD model)."""
    from ..providers import catalog

    return catalog.pick("speech", "complex" if speech_rung(rec) == "premium" else "simple")


def _audible_seconds(audio: bytes) -> float:
    """Conservative local signal check. Silence is not training data, noise can still pass."""
    from ..video.assemble import ffmpeg_exe

    try:
        proc = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", "pipe:0", "-vn",
                               "-t", "120", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                              input=audio, capture_output=True, timeout=15)
        if proc.returncode:
            return 0
        samples = memoryview(proc.stdout).cast("h")
        return sum(max(abs(n) for n in samples[i:i+800]) >= 330
                   for i in range(0, len(samples)-799, 800)) / 10
    except (OSError, subprocess.TimeoutExpired, TypeError):
        return 0


def check_hd(aid: str, rec: dict) -> dict:
    """Check only the verified tenant recording. No provider, export, or reservation."""
    from .. import gallery
    c = rec.get("consent") or {}
    mid = c.get("audioId")
    if (rec.get("status") != "ready" or not c.get("verifiedAt")
            or (c.get("checks") or {}).get("code_heard") is not True
            or not mid or not pl._owned(mid, aid)):
        raise ValueError("Verify the recording first.")
    audio = gallery.load_audio(mid)
    if not audio:
        raise ValueError("The voice recording cannot be loaded right now. Try again later.")
    audible = _audible_seconds(audio)
    return {"audible_seconds": audible, "minimum_seconds": 10, "eligible": audible >= 10}


def set_voice(account_id: Optional[str], tid: str, *, rung: str) -> dict:
    """Economy: the voice is ready at once (the reference recording is cloned at every speech
    request). Premium: the one-time clone runs as a job. Raises KeyError / ValueError /
    EntitlementError."""
    from .. import entitlements as ent

    aid = pl._aid(account_id)
    rec = get(aid, tid)
    if not rec:
        raise KeyError(tid)
    if rec.get("status") != "ready" or not (rec.get("consent") or {}).get("audioId"):
        raise ValueError("the twin is not ready")
    if rung not in VOICE_RUNGS:
        raise ValueError("unknown voice tier")
    v = rec.get("voice") or {}
    if v.get("status") == "cloning":
        raise ValueError("the voice is being made")
    if v.get("status") == "ready" and v.get("rung") == rung:
        return {"status": "ready", "rung": rung, "credits_reserved": 0}
    if rung == "premium":
        if v.get("reviewPrediction"):
            raise ValueError("Your HD result needs review. No new clone was ordered.")
        ent.require_feature(aid, "premium_presenter")
        if not premium_voice_available():
            raise ValueError("the premium voice is not available right now")
        if not check_hd(aid, rec)["eligible"]:
            raise ValueError("HD needs at least 10 audible seconds. Record 20–30 seconds of clear speech including the consent sentence. No credits used.")
        if not pl._house_budget_ok(aid, clone_cost_usd("premium")):
            raise ent.QuotaExceeded("The monthly spend cap is reached — try again next period.")
    res = ent.reserve(aid, "clone", 1, quality=rung, byo=False, meta={"route": "twins/voice", "twin": tid})
    if rung == "economy":
        ent.commit(res, used_units=1, ref=f"twin-voice:{tid}")
        rec["voice"] = {"status": "ready", "rung": "economy", "createdAt": time.time(), "error": None}
        _put(rec, tid, aid)
        return {"status": "ready", "rung": "economy", "credits_reserved": res.credits}
    rec["voice"] = {"status": "cloning", "rung": "premium", "reservationId": res.id, "sub": None,
                    "voiceId": None, "createdAt": time.time(), "error": None}
    if v.get("status") == "ready" and v.get("rung") == "economy":
        rec["voice"]["fallback"] = v
    key = f"twin-voice:{tid}:{res.id}"
    rec["voice"]["jobId"] = jobs.idempotent_job_id(JOB_VOICE, aid, key)
    try:
        _put(rec, tid, aid)
        job = jobs.enqueue(JOB_VOICE, {"twin_id": tid, "reservation": res.id}, aid, max_attempts=3,
                           idempotency_key=key)
    except Exception:
        ent.release(res, note="twin voice could not be queued")
        rec["voice"] = v
        _put(rec, tid, aid)
        raise
    return {"status": "cloning", "rung": "premium", "credits_reserved": res.credits, "job_id": job["id"]}


def delete_voice(aid: str, tid: str) -> bool:
    rec = get(aid, tid)
    if not rec:
        return False
    from ..private_tools.service import invalidate_twin
    invalidate_twin(aid, tid)
    rec["voice"] = {"status": "none"}
    _put(rec, tid, aid)
    return True


@jobs.register(JOB_VOICE)
def run_voice(ctx: jobs.JobContext) -> dict:
    from .. import entitlements as ent
    from .. import gallery
    from ..providers import catalog
    from ..providers import video_router as vr

    aid = pl._aid(ctx.account_id)
    tid = str((ctx.payload or {}).get("twin_id") or "")
    rec = get(aid, tid)
    if not rec:
        raise jobs.PermanentError("unknown twin")
    v = rec.get("voice") or {}
    if v.get("status") == "ready":
        return {"status": "ready"}
    if v.get("status") != "cloning":
        raise jobs.PermanentError("the voice is not being made")
    if ctx.payload.get("reservation", v.get("reservationId")) != v.get("reservationId"):
        raise jobs.PermanentError("superseded voice request")
    res = ent.get_reservation(aid, v.get("reservationId") or "")

    def fail(msg: str, raw: str = ""):
        if raw:
            _log.info("twin voice %s failed upstream: %s", tid, str(raw)[:160])
        review = v.get("sub") if raw and not str(raw).startswith("wavespeed:") else None
        if review:
            msg = "The HD result needs review. Keep your recording and contact support before retrying."
        v.update(status="failed", error=msg[:200], sub=None)
        fallback = v.pop("fallback", None)
        rec["voice"] = {**fallback, "error": msg[:200]} if fallback else v
        if review:
            rec["voice"]["reviewPrediction"] = review
        _put(rec, tid, aid)
        ent.release(res, note="twin voice failed")
        raise jobs.PermanentError(msg)

    p = _provider()
    key = vr.house_key(p)
    if not key:
        fail("The voice engine is not configured.")
    try:
        if not v.get("sub"):
            audio = gallery.load_audio((rec.get("consent") or {}).get("audioId") or "")
            if not audio:
                fail("The reference recording is gone — record the consent clip again.")
            usd = clone_cost_usd("premium")
            if not pl._house_budget_ok(aid, usd):
                fail("The house spend ceiling is reached.")
            ctx.progress(15, "learning the voice")
            # Never repeat a billable clone after an ambiguous submit timeout.
            if v.get("submitting"):
                fail("HD submission could not be confirmed. Check its status before trying again.")
            voice_id = "ap1" + _rand.token_hex(10)
            v.update(submitting=True, voiceId=voice_id)
            _put(rec, tid, aid)
            sub = p.submit_voice_clone(catalog.pick("clone", "complex").id, audio, key, custom_voice_id=voice_id,
                                       language=rec.get("language") or "en")
            v.update(sub=sub.to_dict(), submitting=False, spendUsd=usd)
            rec["voice"] = v
            _put(rec, tid, aid)
            pl._record_spend(aid, usd)
            raise jobs.Reschedule(pl.POLL_S, "waiting for the voice")
        sub = vr.Submitted.from_dict(v["sub"])
        try:
            out = p.poll(sub, key)
        except vr.ProviderRejected as e:
            fail("The voice engine refused the recording — record the consent clip again.", str(e))
        except Exception as e:
            _log.warning("twin voice poll failed for %s: %s", tid, type(e).__name__)
            out = vr.PollResult("pending")
        if out.state == "pending":
            ctx.progress(min(85, 30 + 5 * (ctx.attempt + 1)), "learning the voice")
            raise jobs.Reschedule(pl.POLL_S, "waiting for the voice")
        if out.state != "done":
            fail("HD cloning failed. Check the recording before retrying. Your previous voice is unchanged.", out.error)
        v.pop("fallback", None)
        v.update(status="ready", sub=None, error=None, readyAt=time.time(), usedAt=time.time())
        rec["voice"] = v
        _put(rec, tid, aid)
        if res:
            ent.commit(res, used_units=1, ref=f"twin-voice:{tid}")
        return {"status": "ready"}
    except (jobs.Reschedule, jobs.PermanentError):
        raise
    except vr.ProviderRejected as e:
        fail("The voice engine refused the recording — record the consent clip again.", str(e))
    except Exception as e:
        if ctx.attempt >= 3:
            _log.error("twin voice %s failed: %s", tid, type(e).__name__)
            fail("The voice could not be made — try again later.")
        raise


def submit_speech(rec: dict, text: str, language: str, key: str):
    """Start the twin's voice saying ``text`` (the caller polls). Raises ValueError when the
    twin has no voice yet."""
    from .. import gallery

    v = rec.get("voice") or {}
    if v.get("status") != "ready":
        raise ValueError("the twin has no voice yet")
    p = _provider()
    model = speech_model(rec).id
    if speech_rung(rec) == "premium":
        return p.submit_speech(model, text, language, key, voice_id=str(v.get("voiceId") or ""))
    ref = gallery.load_audio((rec.get("consent") or {}).get("audioId") or "")
    if not ref:
        raise ValueError("the reference recording is gone")
    return p.submit_speech(model, text, language, key, reference_audio=ref)


def speech_cost_usd(rec: dict, chars: int) -> float:
    from ..providers import catalog

    units = max(1.0, -(-max(0, int(chars)) // 1000))
    return catalog.usd("speech", "complex" if speech_rung(rec) == "premium" else "simple", units)


from . import scripts  # noqa: E402,F401  (registers the twin.render job)
