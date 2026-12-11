"""Agency portal routes: client workspaces, per-client member access, usage export,
white-label branding and custom review domains.

| Route | Guard |
| --- | --- |
| GET /agency/clients | viewer (a restricted member sees only its clients) |
| POST/PUT/DELETE /agency/clients[/{cid}] | perm clients.manage |
| POST /agency/clients/{cid}/brands, DELETE .../brands/{slug} | perm clients.manage |
| GET /agency/access, PUT /agency/access/{uid} | perm members.manage |
| GET /agency/usage, GET /agency/usage.csv | perm campaigns.view |
| GET /agency/audit | owner |
| GET /agency/whitelabel | viewer; PUT owner |
| GET/POST /agency/domains, POST .../refresh, DELETE | owner |
"""
from __future__ import annotations

from typing import Optional

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import Response

from .. import clients as cl
from .. import whitelabel as wl
from .deps import current_account_id, current_user, new_router, require_perm, require_platform_admin, require_role

router = new_router(tags=["agency"])


def _http(e: Exception) -> HTTPException:
    return HTTPException(getattr(e, "status_code", 400), getattr(e, "detail", str(e)))


def _visible(user: dict, rows: list) -> list:
    allowed = cl.allowed_brands(user)
    if allowed is None:
        return rows
    acc = cl.get_access(current_account_id(user), str(user.get("id") or ""))
    return [r for r in rows if r.get("id") in acc["clients"]]


def _scope_client(user: dict, aid: str, cid: str) -> None:
    """A member limited to some clients only manages those clients (404 otherwise,
    the same answer as an unknown client)."""
    if cl.allowed_brands(user) is None:
        return
    if cid not in cl.get_access(aid, str(user.get("id") or ""))["clients"]:
        raise HTTPException(404, "unknown client")


def _unrestricted(user: dict) -> None:
    if cl.allowed_brands(user) is not None:
        raise HTTPException(403, "a member limited to some clients can't create clients")


@router.get("/agency/clients")
def clients_list(include_archived: bool = False, user=Depends(require_role("viewer")),
                 aid=Depends(current_account_id)):
    from .. import entitlements as ent

    rows = _visible(user, cl.list_clients(aid, include_archived=include_archived))
    lim = ent.brand_limit(aid)
    return {"enabled": cl.agency_enabled(aid), "limit": lim, "clients": [cl.public(r) for r in rows]}


@router.post("/agency/clients")
def clients_create(body: dict = Body(...), user=Depends(require_perm("clients.manage")),
                   aid=Depends(current_account_id)):
    _unrestricted(user)
    try:
        return cl.public(cl.create_client(aid, body or {}, user))
    except cl.ClientError as e:
        raise _http(e) from None


@router.put("/agency/clients/{cid}")
def clients_update(cid: str, body: dict = Body(...), _u=Depends(require_perm("clients.manage")),
                   aid=Depends(current_account_id)):
    _scope_client(_u, aid, cid)
    try:
        cl.check_cid(cid)
        return cl.public(cl.update_client(aid, cid, body or {}))
    except cl.ClientError as e:
        raise _http(e) from None


@router.delete("/agency/clients/{cid}")
def clients_delete(cid: str, _u=Depends(require_perm("clients.manage")), aid=Depends(current_account_id)):
    _scope_client(_u, aid, cid)
    if not cl.delete_client(aid, cid):
        raise HTTPException(404, "unknown client")
    return {"deleted": cid}


@router.post("/agency/clients/{cid}/brands")
def clients_add_brand(cid: str, body: dict = Body(...), _u=Depends(require_perm("clients.manage")),
                      aid=Depends(current_account_id)):
    _scope_client(_u, aid, cid)
    slug = str((body or {}).get("brand") or "")
    if not cl.brand_allowed(_u, slug):     # never pull another client's brand into reach
        raise HTTPException(404, f"unknown brand '{slug[:60]}'")
    try:
        return cl.public(cl.assign_brand(aid, cl.check_cid(cid), str((body or {}).get("brand") or "")))
    except cl.ClientError as e:
        raise _http(e) from None


@router.delete("/agency/clients/{cid}/brands/{slug}")
def clients_remove_brand(cid: str, slug: str, _u=Depends(require_perm("clients.manage")),
                         aid=Depends(current_account_id)):
    _scope_client(_u, aid, cid)
    try:
        return cl.public(cl.unassign_brand(aid, cl.check_cid(cid), slug))
    except cl.ClientError as e:
        raise _http(e) from None


# --------------------------------------------------------------------------- #
# Per-client member access
# --------------------------------------------------------------------------- #
@router.get("/agency/access")
def access_list(_u=Depends(require_perm("members.manage")), aid=Depends(current_account_id)):
    from ..users import list_users

    out = []
    for u in list_users(account_id=aid):
        if u.get("role") == "owner":
            continue
        out.append({"id": u.get("id"), "email": u.get("email"), "name": u.get("name"),
                    **cl.get_access(aid, str(u.get("id") or ""))})
    return {"members": out}


@router.put("/agency/access/{uid}")
def access_set(uid: str, body: dict = Body(...), user=Depends(require_perm("members.manage")),
               aid=Depends(current_account_id)):
    from .. import team
    from ..users import get_user_by_id

    rec = get_user_by_id(uid)
    if not rec or rec.get("accountId") != aid:
        raise HTTPException(404, "member not found in this account")
    if rec.get("role") == "owner":
        raise HTTPException(400, "the account owner always sees every client")
    if rec.get("id") == user.get("id") and not team.is_owner(user):
        raise HTTPException(403, "you can't change your own access")
    try:
        team.check_remove(user, rec)   # same rule: only manage members no more powerful than you
    except team.TeamError as e:
        raise HTTPException(e.status_code, e.detail) from None
    if not team.is_owner(user) and cl.allowed_brands(user) is not None:
        raise HTTPException(403, "a member limited to some clients can't change client access")
    try:
        out = cl.set_access(aid, uid, bool((body or {}).get("restricted")), (body or {}).get("clients") or [])
    except cl.ClientError as e:
        raise _http(e) from None
    team.audit(aid, user, "member.client_access", target=uid,
               after={"restricted": out.get("restricted"), "clients": out.get("clients")})
    return {"id": uid, "restricted": out.get("restricted"), "clients": out.get("clients")}


# --------------------------------------------------------------------------- #
# Usage / cost export per client
# --------------------------------------------------------------------------- #
def _usage(user: dict, aid: str, month: Optional[str], client: Optional[str]) -> list:
    rows = cl.usage_rows(aid, month, brands=cl.allowed_brands(user))
    if client:
        rows = [r for r in rows if r.get("client_id") == client]
    return rows


@router.get("/agency/usage")
def usage_json(month: Optional[str] = None, client: Optional[str] = None,
               user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    try:
        return {"rows": _usage(user, aid, month, client)}
    except cl.ClientError as e:
        raise _http(e) from None


@router.get("/agency/usage.csv")
def usage_csv(month: Optional[str] = None, client: Optional[str] = None,
              user=Depends(require_perm("campaigns.view")), aid=Depends(current_account_id)):
    try:
        rows = _usage(user, aid, month, client)
    except cl.ClientError as e:
        raise _http(e) from None
    label = (rows[0]["month"] if rows else (month or "current")).replace("/", "-")[:7]
    return Response(cl.usage_csv(rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="adpilot-usage-{label}.csv"',
                             "Cache-Control": "no-store"})


@router.get("/agency/audit")
def audit_list(limit: int = 200, _u=Depends(require_role("owner")), aid=Depends(current_account_id)):
    from .. import team

    return {"entries": team.list_audit(aid, limit)}


# --------------------------------------------------------------------------- #
# White-label
# --------------------------------------------------------------------------- #
@router.get("/agency/whitelabel")
def whitelabel_get(_u=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return {"enabled": cl.agency_enabled(aid), "branding": wl.get_branding(aid),
            "preview": wl.public_branding(aid)}


@router.put("/agency/whitelabel")
def whitelabel_put(body: dict = Body(...), _u=Depends(require_role("owner")), aid=Depends(current_account_id)):
    try:
        return {"branding": wl.set_branding(aid, body or {})}
    except wl.WhiteLabelError as e:
        raise _http(e) from None


def _host_view(r: dict) -> dict:
    keep = ("hostname", "status", "sslStatus", "verification", "errors", "createdAt")
    return {**{k: r.get(k) for k in keep}, "verified": wl.is_verified(r)}


@router.get("/agency/domains")
def domains_list(_u=Depends(require_role("owner")), aid=Depends(current_account_id)):
    return {"domains": [_host_view(r) for r in wl.list_hosts(aid)],
            "cloudflare": wl._cf_config() is not None}


@router.post("/agency/domains")
def domains_add(request: Request, body: dict = Body(...), _u=Depends(require_role("owner")),
                aid=Depends(current_account_id)):
    own = {wl.request_host(request), (request.headers.get("host") or "").split(":")[0].lower()}
    try:
        return _host_view(wl.add_host(aid, str((body or {}).get("hostname") or ""), reserved=own))
    except wl.WhiteLabelError as e:
        raise _http(e) from None


@router.post("/agency/domains/{hostname}/refresh")
def domains_refresh(hostname: str, _u=Depends(require_role("owner")), aid=Depends(current_account_id)):
    try:
        return _host_view(wl.refresh_host(aid, hostname))
    except wl.WhiteLabelError as e:
        raise _http(e) from None


@router.post("/admin/api/domains/{hostname}/verify")
def domains_mark_verified(hostname: str, admin=Depends(require_platform_admin)):
    """Operator: a manual custom hostname is set up in the Cloudflare dashboard and its
    ownership checked; from now on review links are served on it."""
    try:
        return _host_view(wl.mark_verified(hostname, admin))
    except wl.WhiteLabelError as e:
        raise _http(e) from None


@router.delete("/agency/domains/{hostname}")
def domains_remove(hostname: str, _u=Depends(require_role("owner")), aid=Depends(current_account_id)):
    try:
        if not wl.remove_host(aid, hostname):
            raise HTTPException(404, "unknown hostname")
    except wl.WhiteLabelError as e:
        raise _http(e) from None
    return {"removed": hostname}


@router.get("/agency/me")
def agency_me(request: Request, user=Depends(current_user), _r=Depends(require_role("viewer"))):
    """What the studio needs to draw the agency views for this user."""
    from .. import team

    aid = current_account_id(user)
    allowed = cl.allowed_brands(user)
    return {"agency": cl.agency_enabled(aid), "owner": team.is_owner(user),
            "permissions": sorted(team.effective_perms(user)),
            "restricted": allowed is not None, "brands": sorted(allowed) if allowed is not None else None}
