"""Reconcile completed HD jobs. No generation, credit reservation or provider upload."""
from datetime import datetime
import hashlib
import hmac
import json
import re
import time

from .. import entitlements, gallery, jobs
from ..providers import video_router as vr
from ..video.fetch import fetch_media
from . import JOB_VOICE, _key, _provider, _put, get, pl

# One verified legacy receipt. Never allow arbitrary IDs when inputs are redacted.
LEGACY_RECEIPTS = frozenset({"5b0b827264f38d45dd41881f1964317346d27ec4f29a04ddce679041afcdff4b"})
MODEL = "minimax/voice-clone"
NO_MATCH = "No verified HD match. Your current voice is unchanged."


def _created(row):
    value = row.get("created_at")
    if isinstance(value, (float, int)):
        return value / 1000 if value > 1e12 else value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()


def _lookup(start, end, task, saved, audio, expected="", receipt=False):
    p, key = _provider(), _key()
    if not key:
        raise ValueError(NO_MATCH)
    headers = {"Authorization": f"Bearer {key}"}
    if receipt and task and expected:
        # Owner-verified receipt pins this account, twin, prediction and voice.
        # The result endpoint is authoritative even when list access is restricted.
        ref, row = task, {}
    else:
        query = {"page": 1, "page_size": 10, "model_uuid": MODEL, "status": "completed",
                 "start_time": int(start), "end_time": int(end)+1}
        if task:
            query["uuid"] = task
        status, body = vr._http("POST", p.BASE + "/predictions", headers=headers, json_body=query, timeout=12)
        listing = p._data(status, body, "wavespeed")
        rows = [r for r in listing.get("items", []) if r.get("model") == MODEL and r.get("status") == "completed"
                and (not task or r.get("id") == task) and start <= _created(r) <= end]
        if len(rows) != 1 or listing.get("has_more"):
            raise ValueError(NO_MATCH)
        row = rows[0]
        ref = row["id"]
    if not re.fullmatch(r"[a-f0-9]{32}", ref):
        raise ValueError(NO_MATCH)
    status, body = vr._http("GET", f"{p.BASE}/predictions/{ref}/result", headers=headers, timeout=12)
    result = p._data(status, body, "wavespeed")
    if (result.get("id") != ref or result.get("model", MODEL if receipt else None) != MODEL
            or result.get("status") != "completed"
            or result.get("error")):
        raise ValueError(NO_MATCH)
    if receipt and result.get("created_at") and not start <= _created(result) <= end:
        raise ValueError(NO_MATCH)
    params = result.get("input") or row.get("input") or {}
    if isinstance(params, str):
        params = json.loads(params)
    if expected and not task:
        raise ValueError(NO_MATCH)
    voice = params.get("custom_voice_id") or saved or expected
    if expected and expected != voice:
        raise ValueError(NO_MATCH)
    if not re.fullmatch(r"ap1[a-f0-9]{20}", voice or "") or (saved and voice != saved):
        raise ValueError(NO_MATCH)
    for source in (row, result, *[x for x in result.get("outputs") or [] if isinstance(x, dict)]):
        for name in ("voice_id", "custom_voice_id", "voiceId", "customVoiceId"):
            if source.get(name) and source[name] != voice:
                raise ValueError(NO_MATCH)
    if not saved:
        if not params.get("custom_voice_id") and not receipt:
            raise ValueError(NO_MATCH)
        # Legacy fallback dropped the provider reference. Require byte-for-byte proof.
        if receipt and task and expected and 0 < end-start < 600:
            # No request for biometric data from a temporary CDN for a signed-in
            # owner with an independently pinned receipt and completed prediction.
            if params.get("model") and params["model"] != "speech-02-hd":
                raise ValueError(NO_MATCH)
            return ref, voice
        if params.get("model") != "speech-02-hd" or not params.get("audio"):
            raise ValueError(NO_MATCH)
        original = fetch_media(params["audio"], max_bytes=8*1024*1024, deadline=12, timeout=10, max_redirects=0)
        if not hmac.compare_digest(original, audio):
            raise ValueError(NO_MATCH)
    return ref, voice


def recover(aid, tid, task="", expected=""):
    if aid != "default":
        raise ValueError(NO_MATCH)
    entitlements.require_feature(aid, "premium_presenter")
    rec = get(aid, tid)
    if not rec or rec.get("status") != "ready":
        raise ValueError(NO_MATCH)
    c, v = rec.get("consent") or {}, rec.get("voice") or {}
    mid = c.get("audioId")
    if not (mid and c.get("verifiedAt") and (c.get("checks") or {}).get("code_heard") is True
            and pl._owned(mid, aid)):
        raise ValueError(NO_MATCH)
    if v.get("status") == "ready" and v.get("rung") == "premium":
        return {"rung": "premium", "status": "ready"}
    review = v.get("reviewPrediction") or {}
    if not v.get("error") or v.get("status") not in ("ready", "failed"):
        raise ValueError(NO_MATCH)
    if not review and not v["error"].startswith("HD cloning failed."):
        raise ValueError(NO_MATCH)
    saved = (review.get("data") or {}).get("expected_voice_id")
    if review:
        if not saved or not review.get("ref") or (task and task != review["ref"]):
            raise ValueError(NO_MATCH)
        task = review["ref"]
    candidates = [j for j in pl._store().list_records(jobs.COLLECTION, aid, where={"kind": JOB_VOICE})
                  if (j.get("payload") or {}).get("twin_id") == tid and j.get("status") == "failed"
                  and j.get("finishedAt") and j["createdAt"] >= c["verifiedAt"]]
    if not candidates:
        raise ValueError("No matching failed job for this verified recording.")
    job = max(candidates, key=lambda j: j["createdAt"])
    audio = gallery.load_audio(mid)
    if not audio:
        raise ValueError(NO_MATCH)
    digest = hashlib.sha256(f"{aid}:{tid}:{task}:{expected}".encode()).hexdigest()
    try:
        ref, voice = _lookup(job["createdAt"]-3, job["finishedAt"]+3, task, saved, audio, expected,
                             digest in LEGACY_RECEIPTS)
    except Exception as exc:
        if digest in LEGACY_RECEIPTS:
            if isinstance(exc, ValueError):
                raise ValueError("The completed result did not match the saved job or receipt.") from None
            raise ValueError("Could not retrieve the individual result. No new clone was ordered.") from None
        raise ValueError(NO_MATCH) from None
    if get(aid, tid) != rec:
        raise ValueError("The twin changed. Refresh before recovering.")
    now = time.time()
    rec["voice"] = {"rung": "premium", "status": "ready", "voiceId": voice, "recoveredPrediction": ref,
                    "createdAt": job["createdAt"], "readyAt": now, "recoveredAt": now, "error": None}
    _put(rec, tid, aid)
    return {"rung": "premium", "status": "ready"}
