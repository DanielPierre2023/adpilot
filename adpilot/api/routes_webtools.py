"""Authenticated site QA, reviewed rebuilds and transient Places research."""

from fastapi import Depends, HTTPException, Response, Request
from ..webtools import browser, common, places, rebuild, cloud_browser
from .deps import (
    current_account_id,
    new_router,
    require_active_account,
    require_role,
    register_public_path,
    _mark,
)
from .routes_intel import _brand, _limit


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = new_router(tags=["web-tools"], dependencies=[Depends(private)])
editor = Depends(require_role("editor"))
owner = Depends(require_role("owner"))
account = Depends(current_account_id)
active = Depends(require_active_account)


@router.get("/web-tools")
def config(brand: str | None = None, user=editor, aid=account, _a=active):
    result = {
        "owner": user.get("role") == "owner",
        "places": places.available(aid) if common.enabled(aid, "places") else 0,
    }
    if result["owner"]:
        settings = places.settings(aid)
        if settings:
            result["places_key"] = settings
            result["places_sample"] = aid == "default" and settings["eligible"]
    if brand:
        b = _brand(brand, aid, user)
        for name in ("browser", "rebuild"):
            if common.enabled(aid, name):
                result[name] = (
                    bool(browser.worker_key(aid) or cloud_browser.config(aid, user))
                    if name == "browser"
                    else True
                )
                try:
                    result["origin"] = common.approved(aid, b)
                except HTTPException:
                    result["origin"] = None
    return result


@router.post("/browser-runs", status_code=202)
def enqueue(req: browser.Run, user=editor, aid=account, _a=active):
    common.require(aid, "browser")
    brand = _brand(req.brand, aid, user)
    _limit("browser", aid, "ADPILOT_BROWSER_PER_MIN", 8)
    pilot = bool(cloud_browser.config(aid, user))
    return browser.start(
        aid, brand, user["id"], req, pilot_user=user if pilot else None
    )


def run(aid, rid, user):
    common.require(aid, "browser")
    item = browser.find(browser.load(aid)[1], rid)
    _brand(item["brand"], aid, user)
    return item


@router.get("/browser-runs/{rid}")
def status(rid: str, user=editor, aid=account):
    return browser.public(run(aid, rid, user))


@router.post("/browser-runs/{rid}/cancel")
def cancel(rid: str, user=editor, aid=account):
    run(aid, rid, user)
    return browser.cancel(aid, rid, user)


@router.post("/browser-runs/{rid}/internal-claim")
def layout_claim(rid: str, request: Request, user=owner, aid=account, _a=active):
    from .routes_ops import _cron_ok

    _cron_ok(request)
    return cloud_browser.claim(aid, user, rid)


@router.post("/browser-runs/{rid}/internal-finish")
def layout_finish(
    rid: str, req: browser.Finish, request: Request, user=owner, aid=account, _a=active
):
    from .routes_ops import _cron_ok

    _cron_ok(request)
    if req.id != rid:
        raise HTTPException(409, "wrong run")
    cloud_browser.authorize(aid, user, run(aid, rid, user))
    return browser.finish(aid, req)


_mark(browser.authenticate)
for op in ("claim", "check", "finish"):
    register_public_path("/web-worker/" + op)


@router.post("/web-worker/claim")
def claim(aid=Depends(browser.authenticate)):
    return browser.claim(aid)


@router.post("/web-worker/check")
def check(req: browser.Lease, aid=Depends(browser.authenticate)):
    browser.check_lease(aid, req)
    return {"active": True}


@router.post("/web-worker/finish")
def finish(req: browser.Finish, aid=Depends(browser.authenticate)):
    return browser.finish(aid, req)


@router.post("/site-rebuilds", status_code=201)
def create(req: common.Source, user=editor, aid=account, _a=active):
    common.require(aid, "rebuild")
    b = _brand(req.brand, aid, user)
    common.verify(aid, b, req)
    _limit("rebuild", aid, "ADPILOT_REBUILD_PER_MIN", 6)
    common.reserve(aid, "rebuild", 40)
    return rebuild.create(aid, b, user["id"], req)


def site(aid, rid, user):
    common.require(aid, "rebuild")
    rec = rebuild.load(aid, rid)
    common.verify(aid, _brand(rec["brand"], aid, user), common.Source(**rec["source"]))
    return rec


@router.get("/site-rebuilds/{rid}")
def preview(rid: str, user=editor, aid=account, _a=active):
    return rebuild.preview(site(aid, rid, user), aid)


@router.put("/site-rebuilds/{rid}")
def edit(rid: str, req: rebuild.Edit, user=editor, aid=account, _a=active):
    return rebuild.update(aid, site(aid, rid, user), user["id"], req)


@router.post("/site-rebuilds/{rid}/reset")
def reset(rid: str, req: rebuild.Revision, user=editor, aid=account, _a=active):
    return rebuild.update(aid, site(aid, rid, user), user["id"], req)


@router.post("/site-rebuilds/{rid}/approve")
def approve(rid: str, req: rebuild.Approval, user=owner, aid=account, _a=active):
    return rebuild.update(aid, site(aid, rid, user), user["id"], req)


@router.get("/site-rebuilds/{rid}/export")
def export(rid: str, user=editor, aid=account, _a=active):
    data = rebuild.preview(site(aid, rid, user), aid)
    if not data["approved"]:
        raise HTTPException(409, "review the current revision")
    return Response(
        data["html"],
        media_type="application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": 'attachment; filename="index.html"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/places/search")
def search(req: places.Search, user=editor, aid=account, _a=active):
    _limit("places", aid, "ADPILOT_PLACES_PER_MIN", 20)
    return places.request(aid, req)


@router.post("/places/lookup")
def lookup(req: places.Lookup, user=editor, aid=account, _a=active):
    _limit("places", aid, "ADPILOT_PLACES_PER_MIN", 20)
    return places.request(aid, req)


@router.post("/places/key")
async def set_places_key(request: Request, user=owner, aid=account, _a=active):
    # Avoid validation errors returning any part of the credential.
    _limit("places-key", aid, "ADPILOT_PLACES_PER_MIN", 20)
    if (
        request.headers.get("content-type", "").split(";")[0].strip()
        != "application/json"
    ):
        raise HTTPException(415, "JSON required")
    if len(await request.body()) > 1024:
        raise HTTPException(413, "Settings too large")
    try:
        data = await request.json()
    except (ValueError, RecursionError):
        raise HTTPException(400, "Invalid Places settings") from None
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(places.configure, aid, data)


@router.post("/places/sample")
def sample(req: places.Search | places.Lookup, user=owner, aid=account, _a=active):
    return places.sample(aid, req)
