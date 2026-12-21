"""Owner-authorized pairing and outbound-only private device sessions."""

from fastapi import Depends, Response
from ..private_tools import service as svc
from .deps import (
    optional_user,
    current_account_id,
    new_router,
    require_active_account,
    require_role,
    _mark,
    register_public_path,
)
from .routes_intel import _limit
from .routes_webtools import private

router = new_router(tags=["private-tools"], dependencies=[Depends(private)])
owner = Depends(require_role("owner"))
account = Depends(current_account_id)
active = Depends(require_active_account)


@router.get("/devices")
def devices(user=owner, aid=account):
    return {k: svc.view(aid, k) for k in svc.APPS}


@router.post("/devices/pair")
def pair(req: svc.Pair, user=owner, aid=account, _a=active):
    _limit("private-pair", aid, "ADPILOT_PAIR_PER_MIN", 6)
    return svc.pair(aid, user["id"], req)


@router.delete("/devices/{kind}/{device}")
def revoke(kind: svc.Kind, device: str, user=owner, aid=account):
    return svc.revoke(aid, kind, user["id"], device)


@router.post("/desktop/jobs", status_code=202)
def desktop(req: svc.Task, user=owner, aid=account, _a=active):
    _limit("private-pad", aid, "ADPILOT_PAD_PER_MIN", 12)
    return svc.issue(aid, user["id"], "desktop", req)


@router.post("/local-voice/{device}/consent")
def consent(device: str, req: svc.Consent, user=owner, aid=account, _a=active):
    return svc.grant(aid, user["id"], device, req)


@router.delete("/local-voice/{device}/consent/{grant}")
def withdraw(device: str, grant: str, user=owner, aid=account):
    return svc.revoke(aid, "voice", user["id"], device, grant)


@router.post("/local-voice", status_code=202)
def voice(req: svc.Speech, user=owner, aid=account, _a=active):
    _limit("private-voice", aid, "ADPILOT_VOICE_PER_MIN", 5)
    return svc.issue(aid, user["id"], "voice", req)


@router.get("/local-voice/{rid}/audio")
def listen(rid: str, user=owner, aid=account, _a=active):
    return Response(
        svc.audio(aid, rid, user["id"]),
        media_type="audio/wav",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": 'inline; filename="synthetic-voice.wav"',
            "X-Synthetic-Media": "voice",
        },
    )


for op in ("enroll", "poll", "approve", "finish", "stop", "check"):
    register_public_path("/private-device/" + op)

_mark(svc.authenticated)
device_session = Depends(svc.authenticated)


@router.post("/private-device/enroll")
def enroll(req: svc.Enroll, _u=Depends(optional_user)):
    return svc.enroll(req)


@router.post("/private-device/poll")
def poll(session=device_session):
    return svc.transition(session)


@router.post("/private-device/approve")
def authorize(req: svc.Ticket, session=device_session):
    return svc.transition(session, req)


@router.post("/private-device/check")
def check(req: svc.Ticket, session=device_session):
    job = session[2].get("job", {})
    if job.get("id") != req.job or job["status"] not in ("claimed", "approved"):
        return {"active": False}
    svc.check_owner(session[0], job["actor"])
    return {"active": svc.still_current(session, job)}


@router.post("/private-device/finish")
def finish(req: svc.Result, session=device_session):
    return svc.transition(session, req)


@router.post("/private-device/stop")
def stop(session=device_session):
    aid, kind, s, _ = session
    return svc.revoke(aid, kind, s["device"], s["device"])
