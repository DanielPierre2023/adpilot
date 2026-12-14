"""Approval routes for the team, and the public client review page.

Team (session):

| Route | Guard |
| --- | --- |
| GET /approvals, GET /approvals/{id} | viewer (restricted members: their clients' brands) |
| POST /approvals | perm campaigns.manage |
| POST /approvals/{id}/comments | viewer |
| POST /approvals/{id}/decision | perm clients.manage (an internal sign-off) |
| POST /approvals/{id}/resubmit, /cancel | perm campaigns.manage |
| GET/POST /approvals/{id}/links, DELETE /approvals/{id}/links/{lid} | perm campaigns.manage |
| POST /approvals/{id}/send | editor + active account + Agency plan: emails the client the link |

Public (no account; registered public paths; the review token travels in the
``X-Review-Token`` header, never in a URL the server sees):

* ``GET  /review`` — the review page (static HTML; it reads the token from the
  URL fragment).
* ``GET  /review/api/session`` — the approval, signed media URLs and the branding.
* ``POST /review/api/comments`` — ``{item, text, pin{x,y,layer_id,t}, name}``.
* ``POST /review/api/decision`` — ``{decision: approve|request_changes, name, note}``.

On an agency's custom hostname only that agency's links are accepted and its
branding is shown.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse

from .. import approvals as ap
from .. import clients as cl
from .deps import (current_account_id, new_router, optional_user, register_public_path, require_active_account,
                   require_perm, require_role)

router = new_router(tags=["approvals"])
register_public_path("/review")
register_public_path("/review/api/")

_REVIEW_HTML = Path(__file__).with_name("review.html")


def _http(e: Exception) -> HTTPException:
    return HTTPException(getattr(e, "status_code", 400), getattr(e, "detail", str(e)))


def _check_brand(user: dict, brand: str) -> None:
    if not cl.brand_allowed(user, brand):
        raise HTTPException(404, "unknown approval")


def _get(user: dict, aid: str, apid: str) -> dict:
    rec = ap.get(aid, apid)
    if not rec:
        raise HTTPException(404, "unknown approval")
    _check_brand(user, rec.get("brand") or "")
    return rec


@router.get("/approvals")
def approvals_list(status: Optional[str] = None, brand: Optional[str] = None,
                   user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    try:
        rows = ap.list_approvals(aid, status=status, brand=brand, brands=cl.allowed_brands(user))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return {"approvals": [{"id": r["id"], "title": r.get("title"), "brand": r.get("brand"),
                           "clientId": r.get("clientId"), "status": r.get("status"),
                           "version": r.get("version"), "items": len(r.get("items") or []),
                           "createdAt": r.get("createdAt"), "decidedAt": r.get("decidedAt"),
                           "source": r.get("source"), **ap.pipeline(aid, r)} for r in rows]}


@router.post("/approvals")
def approvals_create(body: dict = Body(...), user=Depends(require_perm("campaigns.manage")),
                     aid=Depends(current_account_id)):
    brand = str((body or {}).get("brand") or "")
    _check_brand(user, brand)
    try:
        rec = ap.create(aid, brand=brand, items=(body or {}).get("items") or [], actor=ap.actor_user(user),
                        title=str((body or {}).get("title") or ""), note=str((body or {}).get("note") or ""))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return ap.public_view(aid, rec, for_reviewer=False)


@router.get("/approvals/{apid}")
def approvals_get(apid: str, user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rec = _get(user, aid, apid)
    out = ap.public_view(aid, rec, for_reviewer=False)
    out["links"] = ap.list_links(aid, apid)
    out["postIds"] = rec.get("postIds") or []
    out.update(ap.pipeline(aid, rec))
    return out


@router.post("/approvals/{apid}/comments")
def approvals_comment(apid: str, body: dict = Body(...), user=Depends(require_role("viewer")),
                      aid=Depends(current_account_id)):
    _get(user, aid, apid)
    try:
        return ap.add_comment(aid, apid, ap.actor_user(user), text=str((body or {}).get("text") or ""),
                              item=(body or {}).get("item", 0), pin=(body or {}).get("pin"))
    except ap.ApprovalError as e:
        raise _http(e) from None


@router.post("/approvals/{apid}/decision")
def approvals_decide(apid: str, body: dict = Body(...), user=Depends(require_perm("clients.manage")),
                     aid=Depends(current_account_id)):
    _get(user, aid, apid)
    try:
        rec = ap.decide(aid, apid, str((body or {}).get("decision") or ""), ap.actor_user(user),
                        note=str((body or {}).get("note") or ""))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return ap.public_view(aid, rec, for_reviewer=False)


@router.post("/approvals/{apid}/resubmit")
def approvals_resubmit(apid: str, body: dict = Body(default={}), user=Depends(require_perm("campaigns.manage")),
                       aid=Depends(current_account_id)):
    _get(user, aid, apid)
    try:
        rec = ap.resubmit(aid, apid, ap.actor_user(user), items=(body or {}).get("items"),
                          note=str((body or {}).get("note") or ""))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return ap.public_view(aid, rec, for_reviewer=False)


@router.post("/approvals/{apid}/cancel")
def approvals_cancel(apid: str, user=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    _get(user, aid, apid)
    try:
        rec = ap.cancel(aid, apid, ap.actor_user(user))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return {"id": rec["id"], "status": rec["status"]}


@router.get("/approvals/{apid}/links")
def links_list(apid: str, user=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    _get(user, aid, apid)
    return {"links": ap.list_links(aid, apid)}


def _review_origin(request: Request, aid: str) -> str:
    """Where the client opens the link: the agency's active custom domain, else the
    public origin of the app."""
    import os

    from .. import whitelabel as wl

    for h in wl.list_hosts(aid):
        if h.get("status") == "active" and h.get("hostname"):
            return f"https://{h['hostname']}"
    origin = os.environ.get("ADPILOT_PUBLIC_ORIGIN", "").strip().rstrip("/")
    if origin:
        return origin
    return str(request.base_url).rstrip("/")


@router.post("/approvals/{apid}/links")
def links_create(apid: str, request: Request, body: dict = Body(default={}),
                 user=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    _get(user, aid, apid)
    try:
        link = ap.create_link(aid, apid, ap.actor_user(user), label=str((body or {}).get("label") or ""),
                              ttl_hours=(body or {}).get("ttl_hours", ap.DEFAULT_TTL_H))
    except ap.ApprovalError as e:
        raise _http(e) from None
    # the token goes in the URL FRAGMENT: browsers never send it to a server
    return {"id": link["id"], "label": link["label"], "expires_at": link["expires_at"],
            "url": f"{_review_origin(request, aid)}/review#{link['token']}"}


@router.post("/approvals/{apid}/send")
def approvals_send(apid: str, request: Request, user=Depends(require_role("editor")),
                   _acct=Depends(require_active_account), aid=Depends(current_account_id)):
    """Email the client's contact the review link (client workspaces: Agency plans). The
    token travels only in the email body; the response and the audit trail carry none."""
    _get(user, aid, apid)
    try:
        cl.require_agency(aid)
    except cl.ClientError as e:
        raise _http(e) from None
    try:
        return ap.send_for_review(aid, apid, ap.actor_user(user), origin=_review_origin(request, aid),
                                  sender=ap.sender_name(aid))
    except ap.ApprovalError as e:
        raise _http(e) from None


@router.delete("/approvals/{apid}/links/{lid}")
def links_revoke(apid: str, lid: str, user=Depends(require_perm("campaigns.manage")),
                 aid=Depends(current_account_id)):
    _get(user, aid, apid)
    if not ap.revoke_link(aid, apid, lid, ap.actor_user(user)):
        raise HTTPException(404, "unknown link")
    return {"revoked": lid}


# --------------------------------------------------------------------------- #
# Public review page (no account)
# --------------------------------------------------------------------------- #
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}


def _reviewer(request: Request) -> tuple:
    from .. import ratelimit
    from .. import whitelabel as wl

    token = request.headers.get("x-review-token") or ""
    host_tenant = wl.tenant_for_host(wl.request_host(request))
    client_ip = (request.client.host if request.client else "") or "-"
    if not ratelimit.allow(f"review-ip:{client_ip}", 120):
        raise HTTPException(429, "too many requests — try again in a minute")
    try:
        aid, link, rec = ap.verify_token(token, host_account=host_tenant)
    except ap.ApprovalError as e:
        raise _http(e) from None
    if not ratelimit.allow(f"review:{link['id']}", 60):
        raise HTTPException(429, "too many requests — try again in a minute")
    return aid, link, rec


@router.get("/review", response_class=HTMLResponse)
def review_page(_u=Depends(optional_user)):
    return HTMLResponse(_REVIEW_HTML.read_text(encoding="utf-8"), headers=_NO_STORE)


@router.get("/review/api/session")
def review_session(request: Request, _u=Depends(optional_user)):
    import time

    from .. import whitelabel as wl

    aid, link, rec = _reviewer(request)
    ap.touch_link(aid, link)
    ap.mark_viewed(aid, rec)
    ap.log_event(aid, rec["id"], "viewed", ap.actor_reviewer(link), version=rec.get("version", 1))
    ttl = int(max(60, min(3600, int(link.get("expiresAt") or 0) - time.time())))
    view = ap.public_view(aid, rec, ttl=ttl)
    view["reviewer"] = link.get("label") or ""
    view["branding"] = wl.public_branding(aid, ttl=ttl)
    view["expiresAt"] = link.get("expiresAt")
    return _json(view)


def _json(obj) -> dict:
    from fastapi.responses import JSONResponse

    return JSONResponse(obj, headers=_NO_STORE)


@router.post("/review/api/comments")
def review_comment(request: Request, body: dict = Body(...), _u=Depends(optional_user)):
    aid, link, rec = _reviewer(request)
    try:
        cm = ap.add_comment(aid, rec["id"], ap.actor_reviewer(link, str((body or {}).get("name") or "")),
                            text=str((body or {}).get("text") or ""), item=(body or {}).get("item", 0),
                            pin=(body or {}).get("pin"))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return _json({"id": cm["id"], "item": cm.get("item"), "text": cm.get("text"), "pin": cm.get("pin"),
                  "ts": cm.get("ts"), "author": {"kind": "reviewer", "name": cm["author"]["name"]}})


@router.post("/review/api/decision")
def review_decision(request: Request, body: dict = Body(...), _u=Depends(optional_user)):
    aid, link, rec = _reviewer(request)
    try:
        out = ap.decide(aid, rec["id"], str((body or {}).get("decision") or ""),
                        ap.actor_reviewer(link, str((body or {}).get("name") or "")),
                        note=str((body or {}).get("note") or ""))
    except ap.ApprovalError as e:
        raise _http(e) from None
    return _json({"status": out.get("status"), "version": out.get("version")})
