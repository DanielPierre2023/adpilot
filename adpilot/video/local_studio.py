"""Immutable language versions and background media work. Never publish or generate avatars."""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from typing import Literal

from pydantic import Field

from .. import gallery, jobs
from ..store import get_store
from . import local_render, localize as loc

VERSIONS = "local_versions"
UPLOADS = "local_uploads"
JOB = "local.compose"
SPEECH_JOB = "local.speech"
STOCK_RATE = "premium"  # match the billed HD stock speech model, independent of avatar tiers
Voice = Literal["warm", "bright", "calm", "deep"]
LAYOUT = Literal["9:16", "1:1", "4:5", "16:9"]
ID = r"^lv[a-f0-9]{24}$"


class Version(loc.Track):
    title: str = Field(min_length=1, max_length=100)
    video: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,128}$")
    document: str = Field(default="", pattern=r"^[a-zA-Z0-9_.:-]{0,128}$")
    rights: Literal[True]
    approved: bool = Field(False, strict=True)
    voice: Voice = "warm"


class Output(loc.Strict):
    aspect: LAYOUT = "9:16"
    dub: bool = False
    clip: int | None = Field(None, strict=True, ge=0, le=2)
    reviewed: Literal[True]


def require_video(aid, brand, track):
    store = get_store()
    source = (store.get_record("video_meta", track.document, aid) if track.document else
              store.get_record(UPLOADS, track.video, aid))
    if (not source or source.get("brand") != brand or source.get("videoId") != track.video
            or gallery.owner_of(track.video) != aid):
        raise LookupError("Unknown source video")


def validate(aid, brand, track):
    from .remix import compliance
    for i, line in enumerate(track.cues, 1):
        problems = loc.audit(line)
        if problems:
            raise ValueError(f"Line {i} needs review · " + ", ".join(problems))
    for content in {tuple(c.text for c in track.cues), tuple(c.spoken or c.text for c in track.cues)}:
        if compliance(aid, brand, "\n".join(content), track.target)["blocked"]:
            raise ValueError("Brand or advertising rules blocked this version")


def save(aid, actor, brand, track):
    require_video(aid, brand, track)
    if track.approved:
        validate(aid, brand, track)
    key = "lv" + secrets.token_hex(12)
    get_store().put_record(VERSIONS, key, dict(brand=brand, actor=actor, title=track.title,
        approved=track.approved, target=track.target, track=track.model_dump()), aid)
    return key


def read(aid, brand, key, approved=True):
    if not re.fullmatch(ID, key):
        raise LookupError("Unknown localization")
    row = get_store().get_record(VERSIONS, key, aid)
    if not row or row.get("brand") != brand:
        raise LookupError("Unknown localization")
    # Convex represents whole numbers as doubles.
    obj = row["track"]
    for c in obj["cues"]:
        for field in ("start", "end"):
            if isinstance(c[field], float) and c[field].is_integer():
                c[field] = int(c[field])
    track = Version.model_validate(obj)
    require_video(aid, brand, track)
    if approved:
        if not track.approved:
            raise ValueError("Approve this translation first")
        validate(aid, brand, track)
    return track


def versions(aid, brand, approved=False):
    where = {"brand": brand}
    if approved:
        where["approved"] = True
    rows = get_store().list_records(VERSIONS, aid, where=where, limit=30)
    return [{k: r[k] for k in ("id", "title", "target", "updatedAt", "approved")} for r in rows]


def take_key(brand, track, line):
    # Changing a caption alone must never change a recording whose pronunciation is pinned.
    parts = ["stock-v1", brand, track.target, track.voice, line.spoken or line.text]
    return "loc." + hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def take(aid, brand, track, line):
    state = get_store().control_read(aid, take_key(brand, track, line))
    if state.get("status") != "ready":
        return None
    if gallery.owner_of(state["audio"]) != aid:
        raise ValueError("Saved recording unavailable. No replacement was ordered.")
    return state


def speech(aid, brand, track, line, limit):
    """Single writer per account/brand/take. Never retry an uncertain provider call."""
    from .. import accounts, entitlements as ent
    from . import tts

    old = take(aid, brand, track, line)
    if old:
        return old
    if ent.credits_for("speech", quality=STOCK_RATE) != limit:
        raise ValueError("Refresh the voice estimate")
    if not tts._ws_ready():
        raise ValueError("Speech is unavailable")
    store = get_store()
    key = take_key(brand, track, line)
    current = store.control_read(aid, key)
    if current.get("status") not in (None, "failed"):
        raise ValueError("This take is already in progress. Refresh the saved version.")
    seq = current.get("seq", 0)

    def update(expected, status, **fields):
        row = dict(rid=key, expected=expected, value=dict(status=status, brand=brand, **fields))
        if not store.control_commit(aid, [row]):
            raise ValueError("Another session changed this take. Refresh before continuing.")

    update(seq, "starting")
    res = None
    try:
        res = ent.reserve(aid, "speech", quality=STOCK_RATE, meta={"brand": brand, "localization": True},
                          idempotency_key=f"{key}.{seq}")
        update(seq+1, "recording", reservation=res.id)
    except Exception:
        if res:
            ent.release(res)
        update(seq+1, "failed")
        raise
    try:
        # Pin the stock provider. Its guard checks house spend before submitting.
        # Falling back to a different engine could silently change the approved voice.
        audio = tts._ws_synth(line.spoken or line.text, track.voice, track.target, accounts.get_or_create(aid))
        if not audio:
            raise ValueError("Speech provider returned no audio")
        length = local_render.measure(audio)
        saved = gallery.save_audio(audio, aid, durable=True)
        if not saved:
            raise ValueError("Could not save this take")
    except Exception:
        ent.release(res)
        update(seq+2, "failed")
        raise
    # Keep a durable reference even if settlement needs operator reconciliation.
    data = dict(audio=saved[0], ms=length, reservation=res.id)
    update(seq+2, "settling", **data)
    ent.commit(res, ref=key)
    update(seq+3, "ready", **data)
    return data


def timing(track, index, info):
    cue = track.cues[index]
    gap = track.cues[index+1].start-cue.end if index+1 < len(track.cues) else 0
    try:
        speed = loc.fit(info["ms"], cue.end-cue.start, gap)
    except ValueError:
        speed = None
    return {"ms": info["ms"], "speed": speed}


def check_job_access(aid, p):
    from .. import accounts, auth, clients, entitlements as ent, users
    actor = users.get_user_by_id(p["actor"]) if p.get("actor") else None
    if (not actor or accounts.current_account_id(actor) != aid
            or not auth.has_permission(actor, "campaigns.manage")
            or not clients.brand_allowed(actor, p["brand"])):
        raise jobs.PermanentError("Access changed before processing")
    acct = ent.require_active(aid)
    if not ent.plan(acct.get("plan"))["video"]:
        raise jobs.PermanentError("A video plan is required")


@jobs.register(SPEECH_JOB)
def voice_job(ctx):
    from .. import entitlements as ent
    aid, p = ctx.account_id, ctx.payload
    try:
        check_job_access(aid, p)
        track = read(aid, p["brand"], p["version"])
        i = int(p["index"])
        ctx.progress(15, "Preparing narration")
        info = speech(aid, p["brand"], track, track.cues[i], int(p["credits"]))
        return timing(track, i, info)
    except (ValueError, LookupError, ent.EntitlementError) as exc:
        raise jobs.PermanentError(str(exc)[:160]) from None


def selection(track, clip):
    if clip is None:
        return track.cues, 0
    options = loc.candidates(track.cues)
    if clip >= len(options):
        raise ValueError("Clip unavailable")
    item = options[clip]
    return track.cues[item["first"]:item["last"]+1], item["start"]


def audio_for(aid, brand, track, cue):
    row = take(aid, brand, track, cue)
    data = gallery.load_audio(row["audio"]) if row else None
    if not data:
        raise ValueError("Generate and review the missing lines first")
    return data


def stored_options(data):
    # Convex serializes numbers as doubles. Keep HTTP requests strict.
    clip = data.get("clip")
    if type(clip) is float and clip.is_integer():
        data = dict(data, clip=int(clip))
    return Output.model_validate(data)


@jobs.register(JOB)
def compose_job(ctx):
    from .. import entitlements as ent
    from .remix import probe_seconds
    aid, p = ctx.account_id, ctx.payload
    brand = p["brand"]
    try:
        check_job_access(aid, p)
        track = read(aid, brand, p["version"])
        opts = stored_options(p["options"])
        cues, start = selection(track, opts.clip)
        ctx.progress(10, "Reading approved source")
        video = gallery.load_video(track.video)
        if not video:
            raise ValueError("Source unavailable")
        duration = round(probe_seconds(video)*1000)
        if duration < cues[-1].end:
            raise ValueError("Selected lines exceed the video duration")
        stop = cues[-1].end if opts.clip is not None else duration
        audio = [audio_for(aid, brand, track, c) for c in cues] if opts.dub else None
        ctx.progress(35, "Composing captions and audio")
        data = local_render.compose(video, cues, track.target, opts.aspect, start, stop, audio)
        ctx.progress(95, "Saving MP4")
        saved = gallery.save_video(data, aid, durable=True)
        if not saved:
            raise ValueError("Could not save the export")
        return {"video_id": saved[0], "version": p["version"], "aspect": opts.aspect,
                "language": track.target, "ai_narration": opts.dub, "duration_ms": stop-start}
    except (ValueError, LookupError, ent.EntitlementError) as e:
        raise jobs.PermanentError(str(e)[:190]) from None
