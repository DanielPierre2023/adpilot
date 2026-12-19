"""One private device slot of each kind per tenant. All transitions use ledger CAS."""

import hmac
import io
import secrets
import time
import wave
from typing import Literal
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException, Request
from pydantic import Field, StrictBool, field_validator
from .. import accounts, crypto, entitlements, gallery, twin, users
from ..intelligence.features import Strict
from ..store import get_store
from .policy import enabled
from .protocol import APPS, canonical, encode, decode, fingerprint, wrap

Kind = Literal["desktop", "voice"]
Purpose = Literal["internal-review", "campaign-narration"]


class Pair(Strict):
    kind: Kind
    name: str = Field(pattern=r"^[a-zA-Z0-9 _.-]{1,48}$")


class Enroll(Strict):
    account: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,96}$")
    kind: Kind
    code: str = Field(pattern="^[0-9a-f]{48}$")


class Consent(Strict):
    twin_id: str = Field(pattern="^tw[0-9a-f]{20}$")
    purpose: Purpose
    minutes: int = Field(ge=1, le=60)
    speaker_authorized: StrictBool

    @field_validator("speaker_authorized")
    @classmethod
    def required(cls, v):
        if not v:
            raise ValueError("speaker authorization required")
        return v


class Task(Strict):
    device: str = Field(pattern="^[a-f0-9]{32}$")
    request_id: str = Field(pattern="^[a-zA-Z0-9_-]{8,80}$")
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def plain(cls, v):
        if not v.strip() or not v.replace("\n", " ").isprintable():
            raise ValueError("plain text required")
        return v


class Speech(Task):
    grant: str = Field(pattern="^[a-f0-9]{32}$")
    purpose: Purpose
    text: str = Field(min_length=1, max_length=110)


class Ticket(Strict):
    job: str = Field(pattern="^[a-f0-9]{32}$")


class Result(Ticket):
    status: Literal["failed", "declined", "completed"]
    audio: str | None = Field(None, max_length=515000)


def read(aid, kind):
    return get_store().control_read(aid, "private." + kind)


def require(aid, kind):
    if not enabled(aid, kind):
        raise HTTPException(404, "private tool disabled")


def event(s, action, actor):
    s["audit"] = (
        s.get("audit", [])
        + [
            dict(
                action=action,
                actor=actor,
                at=time.time(),
                device=s.get("device"),
                job=s.get("job", {}).get("id"),
            )
        ]
    )[-80:]


def save(aid, kind, s, expires=None):
    value = {
        k: v for k, v in s.items() if k not in ("id", "accountId", "seq", "updatedAt")
    }
    if not get_store().control_commit(
        aid,
        [dict(rid="private." + kind, expected=s.get("seq", 0), value=value)],
        expires=expires,
    ):
        raise HTTPException(409, "device state changed or expired")
    s["seq"] = s.get("seq", 0) + 1


def wipe(s, reason, actor, device=False):
    event(s, reason, actor)
    for k in ("job", "grant", "audio"):
        s.pop(k, None)
    if device:
        for k in ("device", "token", "key", "expires", "pair", "name"):
            s.pop(k, None)


def invalidate_twin(aid, tid):
    if not aid:
        return
    for _ in range(4):
        s = read(aid, "voice")
        if s.get("grant", {}).get("twin_id") != tid:
            return
        wipe(s, "twin-invalidated", "twin")
        try:
            return save(aid, "voice", s)
        except HTTPException:
            continue
    raise HTTPException(409, "voice busy, retry deletion")


def identity(aid, tid):
    rec = twin.get(aid, tid)
    c = (rec or {}).get("consent") or {}
    if (
        not rec
        or rec["status"] != "ready"
        or not c.get("verifiedAt")
        or not (c.get("checks") or {}).get("code_heard")
        or not c.get("protected")
        or gallery.owner_of(c.get("audioId")) != aid
    ):
        raise HTTPException(409, "verified encrypted Twin reference required")
    if rec.get("language") != "en":
        raise HTTPException(422, "private Turbo requires an English Twin")
    return fingerprint([aid, tid, rec["name"], c["verifiedAt"], c["audioId"]]), c[
        "audioId"
    ]


def valid_grant(aid, s):
    g = s.get("grant")
    if not g or g["expires"] <= time.time():
        return False
    try:
        check_owner(aid, g["actor"])
        return (
            entitlements.feature(entitlements.plan_of(aid), "twins") != 0
            and g["speaker"] == identity(aid, g["twin_id"])[0]
            and g["device"] == s.get("device")
        )
    except HTTPException:
        return False


def sweep(aid, kind):
    s = read(aid, kind)
    now = time.time()
    if s.get("device") and (s["expires"] <= now or not enabled(aid, kind)):
        wipe(s, "device-expired", "system", True)
    elif s.get("grant") and not valid_grant(aid, s):
        wipe(s, "consent-expired", "system")
    elif s.get("job") and s["job"]["expires"] <= now:
        event(s, "job-expired", "system")
        s.pop("job", None)
        s.pop("audio", None)
    elif s.get("pair") and (s["pair"]["expires"] <= now or not enabled(aid, kind)):
        s.pop("pair")
    else:
        return s
    save(aid, kind, s)
    return s


def view(aid, kind):
    s = sweep(aid, kind)
    data = {k: s[k] for k in ("device", "name", "expires", "audit") if k in s}
    if "grant" in s:
        data["grant"] = {k: v for k, v in s["grant"].items() if k != "speaker"}
    if "job" in s:
        data["job"] = {k: s["job"][k] for k in ("id", "status", "expires")}
    return dict(**data, enabled=enabled(aid, kind), app=APPS[kind])


def pair(aid, actor, req):
    require(aid, req.kind)
    s = sweep(aid, req.kind)
    if s.get("device"):
        raise HTTPException(409, "revoke the current device first")
    code = secrets.token_hex(24)
    s["pair"] = dict(
        hash=fingerprint(code), expires=time.time() + 180, name=req.name, owner=actor
    )
    event(s, "pair-issued", actor)
    save(aid, req.kind, s)
    return dict(account=aid, kind=req.kind, code=code, expires=s["pair"]["expires"])


def check_owner(aid, uid):
    user = users.get_user_by_id(uid)
    if (
        not user
        or user.get("role") != "owner"
        or accounts.current_account_id(user) != aid
    ):
        raise HTTPException(403, "owner no longer authorized")
    try:
        accounts.assert_active(accounts.get_or_create(aid))
    except accounts.AccountInactive:
        raise HTTPException(403, "inactive account") from None


def enroll(req):
    aid = req.account
    require(aid, req.kind)
    s = read(aid, req.kind)
    p = s.pop("pair", None)
    if (
        not p
        or p["expires"] <= time.time()
        or not hmac.compare_digest(p["hash"], fingerprint(req.code))
    ):
        raise HTTPException(403, "invalid pairing code")
    check_owner(aid, p["owner"])
    device = secrets.token_hex(16)
    token = secrets.token_urlsafe(32)
    key = Ed25519PrivateKey.generate()
    s.update(
        device=device,
        name=p["name"],
        owner=p["owner"],
        expires=time.time() + 3600,
        token=fingerprint(token),
        key=crypto.seal(encode(key.private_bytes_raw()), aid + ":" + device),
    )
    event(s, "paired", p["owner"])
    save(aid, req.kind, s, p["expires"])
    return dict(
        account=aid,
        kind=req.kind,
        device=device,
        expires=s["expires"],
        token=token,
        public=encode(key.public_key().public_bytes_raw()),
    )


def authenticated(request: Request):
    aid = request.headers.get("X-Device-Account", "")
    kind = request.headers.get("X-Device-Kind", "")
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if (
        kind not in APPS
        or not enabled(aid, kind)
        or not token
        or not request.headers.get("Authorization", "").startswith("Bearer ")
    ):
        raise HTTPException(403, "device credentials required")
    s = read(aid, kind)
    if not s.get("device") or not hmac.compare_digest(s["token"], fingerprint(token)):
        raise HTTPException(403, "device credentials required")
    s = sweep(aid, kind)
    if not s.get("device") or not hmac.compare_digest(s["token"], fingerprint(token)):
        raise HTTPException(403, "device revoked")
    check_owner(aid, s["owner"])
    return aid, kind, s, token


def revoke(aid, kind, actor, device, grant=None):
    s = read(aid, kind)
    if s.get("device") != device or (grant and s.get("grant", {}).get("id") != grant):
        raise HTTPException(404, "unknown device or grant")
    wipe(s, "consent-revoked" if grant else "revoked", actor, not grant)
    save(aid, kind, s)
    return {"revoked": True}


def grant(aid, actor, device, req):
    require(aid, "voice")
    s = sweep(aid, "voice")
    if s.get("device") != device:
        raise HTTPException(404, "unknown device")
    if s.get("grant"):
        raise HTTPException(409, "revoke existing consent first")
    if not entitlements.feature(entitlements.plan_of(aid), "twins"):
        raise HTTPException(403, "Twin Studio plan required")
    s["grant"] = dict(
        id=secrets.token_hex(16),
        speaker=identity(aid, req.twin_id)[0],
        twin_id=req.twin_id,
        device=device,
        purpose=req.purpose,
        actor=actor,
        expires=min(s["expires"], time.time() + 60 * req.minutes),
    )
    event(s, "consent-granted", actor)
    save(aid, "voice", s, s["grant"]["expires"])
    return view(aid, "voice")


def issue(aid, actor, kind, req):
    require(aid, kind)
    s = sweep(aid, kind)
    if s.get("device") != req.device:
        raise HTTPException(404, "unknown device")
    check_owner(aid, s["owner"])
    deadline = min(s["expires"], time.time() + (90 if kind == "desktop" else 600))
    if kind == "voice":
        g = s.get("grant", {})
        if g.get("id") != req.grant or g.get("purpose") != req.purpose:
            raise HTTPException(403, "consent mismatch")
        deadline = min(deadline, g["expires"])
    rid = fingerprint([aid, actor, req.device, req.request_id])[:32]
    if rid in s.get("recent", []):
        old = s.get("job", {})
        if (
            old.get("id") == rid
            and crypto.open(old["request"], rid) == canonical(req.model_dump()).decode()
        ):
            return view(aid, kind)
        raise HTTPException(409, "request already used")
    if s.get("job", {}).get("status") in ("queued", "claimed", "approved"):
        raise HTTPException(409, "device busy")
    s.pop("audio", None)
    s["recent"] = (s.get("recent", []) + [rid])[-500:]
    s["job"] = dict(
        id=rid,
        actor=actor,
        expires=deadline,
        status="queued",
        request=crypto.seal(canonical(req.model_dump()).decode(), rid),
    )
    event(s, "queued", actor)
    save(aid, kind, s, deadline)
    return view(aid, kind)


def packet(aid, kind, s, phase, token):
    import json

    j = s["job"]
    req = json.loads(crypto.open(j["request"], j["id"]))
    task = dict(
        account=aid,
        device=s["device"],
        kind=kind,
        app=APPS[kind],
        phase=phase,
        job=j["id"],
        expires=j["expires"],
        text=req["text"],
    )
    if kind == "voice":
        g = s["grant"]
        task.update(purpose=g["purpose"], twin=g["twin_id"], grant=g["id"])
        if phase == "approved":
            ref = gallery.load_audio(
                identity(aid, g["twin_id"])[1], require_protected=True
            )
            if not ref or len(ref) > 4000000:
                raise HTTPException(409, "reference unavailable")
            task["reference"] = wrap(token, j["id"], ref)
    key = Ed25519PrivateKey.from_private_bytes(
        decode(crypto.open(s["key"], aid + ":" + s["device"]))
    )
    return {"task": task, "signature": encode(key.sign(canonical(task)))}


def still_current(session, job):
    # Read-only compare-and-swap fence after the final permission lookup.
    aid, kind, state, _ = session
    return get_store().control_commit(
        aid,
        [dict(rid="private." + kind, expected=state["seq"])],
        expires=job["expires"],
    )


def transition(session, req=None):
    aid, kind, s, token = session
    j = s.get("job", {})
    if req is None and j.get("status") != "queued":
        return {"task": None}
    if req and req.job != j.get("id"):
        raise HTTPException(409, "stale job")
    check_owner(aid, j["actor"])
    if kind == "voice" and not valid_grant(aid, s):
        raise HTTPException(403, "consent withdrawn")
    if isinstance(req, Result):
        if j["status"] not in ("claimed", "approved") or (
            req.status == "completed" and j["status"] != "approved"
        ):
            raise HTTPException(409, "invalid transition")
        if kind == "voice" and req.status == "completed":
            s["audio"] = crypto.seal(validate_audio(req.audio), aid + ":" + j["id"])
        elif req.audio is not None:
            raise HTTPException(422, "unexpected audio")
        j["status"] = req.status
        response = {"status": j["status"]}
    else:
        if req and j["status"] != "claimed":
            raise HTTPException(409, "task consumed")
        j["status"] = "approved" if req else "claimed"
        response = packet(aid, kind, s, j["status"], token)
    event(s, j["status"], s["device"])
    save(aid, kind, s, j["expires"])
    return response


def validate_audio(value):
    try:
        raw = decode(value)
        with wave.open(io.BytesIO(raw), "rb") as f:
            if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (
                1,
                2,
                16000,
            ) or not 3200 <= f.getnframes() <= 192000:
                raise ValueError()
            data = f.readframes(f.getnframes())
            if len(data) != f.getnframes() * 2:
                raise ValueError()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            out.writeframes(data)
        return encode(buf.getvalue())
    except (ValueError, TypeError, wave.Error, EOFError):
        raise HTTPException(422, "expected short mono PCM voice") from None


def audio(aid, rid, actor):
    require(aid, "voice")
    s = sweep(aid, "voice")
    if (
        s.get("job", {}).get("id") != rid
        or not s.get("audio")
        or not valid_grant(aid, s)
    ):
        raise HTTPException(404, "audio unavailable")
    check_owner(aid, s["owner"])
    check_owner(aid, s["job"]["actor"])
    data = decode(crypto.open(s["audio"], aid + ":" + rid))
    event(s, "delivered", actor)
    save(aid, "voice", s, s["job"]["expires"])
    return data
