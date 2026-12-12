"""Status, target choice and disconnect for the social networks in
``adpilot/publish/networks``.

Connecting goes through the generic OAuth routes (``/connect/{network}/start`` and
``/callback`` in routes_connect.py); this router reports, lets the owner choose which
page / board / channel / location the connection posts to, and forgets.

* ``GET /networks`` (any signed-in role): each network's public description
  (``describe()``: name, display, supports, configured, glyph, brand_color,
  target_label, caption_max, formats ...) plus the caller's account connection for it
  (:func:`_public_conn`: never a token), and ``can_manage`` (whether the caller may
  use the owner routes below).
* ``GET /networks/{network}/targets`` (account owner): what the connected sign-in may
  post as, listed live from the network with the stored token (refreshed first when it
  is near expiry). Each row is ``{id, name, kind, selected}``.
* ``POST /networks/{network}/target`` ``{"id": ...}`` (account owner): post as that
  target from now on. The id must be one the network lists for this sign-in right now;
  anything else is refused (an id cannot be pointed at someone else's page).
* ``DELETE /networks/{network}/connections`` (account owner): forget the connection of
  that network in the caller's account. Tokens are dropped from AdPilot; revoking the
  grant on the network itself is done in the network's own settings.
* ``DELETE /networks/{network}/posts/{post_id}`` (editor, like publishing): take a post
  AdPilot published down from the network (LinkedIn, X, Pinterest, YouTube, Google
  Business Profile; TikTok and Threads offer no delete API). Only a post of the caller's
  account that is live (``status == "posted"`` with a ``remote_id``) can be removed; the
  post record is then marked ``removed``.

Errors from the network are returned as their user-safe message (``NetworkError`` /
``ConnectorError`` never carry a token); 409 means "reconnect first".
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from ..publish import base as _base, connections as _conn
from ..publish.networks import NETWORKS
from .deps import current_account_id, new_router, require_role

_log = logging.getLogger("adpilot.networks")
router = new_router(tags=["networks"])

_PUBLIC_FIELDS = ("platform", "status", "status_reason", "target", "name", "kind", "username",
                  "connected_at", "expires_at", "refresh_expires_at")


class TargetChoice(BaseModel):
    id: str = Field(min_length=1, max_length=200)


def _network(name: str) -> _base.NetworkConnector:
    c = _base.get(name)
    if c is None or c.name not in NETWORKS:
        raise HTTPException(404, "unknown network")
    return c


def _public_conn(rec: Optional[dict]) -> Optional[dict]:
    """A connection safe for the browser: the listed fields only, never a token."""
    if not rec:
        return None
    out = {k: rec.get(k) for k in _PUBLIC_FIELDS if rec.get(k) is not None}
    out["connected"] = bool(rec.get("token"))
    return out


def _token_of(c: _base.NetworkConnector, aid: str) -> tuple[dict, _base.TokenSet]:
    """The account's connection for ``c`` (refreshed if near expiry) and its TokenSet.
    A partner-gated network that has not approved the platform app gets no call at
    all (409), not even the token refresh."""
    from ..publish.networks.tokens import ensure_fresh

    if not c.is_approved():
        raise HTTPException(409, c.approval_note or f"{c.display or c.name} has not approved AdPilot's app yet")

    conn = _conn.get_connection(c.name, aid)
    if not conn or not conn.get("token"):
        raise HTTPException(409, f"connect {c.display or c.name} first")
    conn = ensure_fresh(conn, aid) or conn
    if conn.get("status") == "needs_reconnect":
        raise HTTPException(409, conn.get("status_reason") or f"reconnect {c.display or c.name}")
    # the sign-in's own id (TikTok open_id, Threads user id) is the stored target: hand it
    # back so listing does not fall back to a username
    ident = str(conn.get("target") or "")
    extra = {"open_id": ident, "user_id": ident} if ident else {}
    if conn.get("refresh_expires_at"):
        extra["refresh_expires_at"] = conn["refresh_expires_at"]
    tok = _base.TokenSet(access_token=conn["token"], refresh_token=conn.get("refresh_token"),
                         expires_at=conn.get("expires_at"), scopes=tuple(conn.get("scopes") or ()),
                         extra=extra)
    return conn, tok


def _targets(c: _base.NetworkConnector, tok: _base.TokenSet) -> list:
    from ..publish.networks._common import NetworkError

    try:
        return list(c.list_targets(tok))
    except NetworkError as e:
        if e.kind == "auth":
            raise HTTPException(409, e.message) from None
        raise HTTPException(502, e.message) from None
    except _base.ConnectorError as e:
        raise HTTPException(502, str(e)) from None


def _can_manage(user: Optional[dict]) -> bool:
    """Whether ``user`` passes the owner guard of the routes below (the panel hides
    Connect / Change / Disconnect otherwise)."""
    from ..auth import is_platform_admin, role_at_least

    return bool(user) and (is_platform_admin(user) or role_at_least(user.get("role"), "owner"))


@router.get("/networks")
def networks_status(user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rows = {r.get("platform"): r for r in _conn.list_connections(aid) if r}
    out = []
    for name in NETWORKS:
        c = _base.get(name)
        if c is None:
            continue
        out.append({**c.describe(), "connection": _public_conn(rows.get(name))})
    return {"networks": out, "can_manage": _can_manage(user)}


@router.get("/networks/{network}/targets")
def networks_targets(network: str, _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    c = _network(network)
    conn, tok = _token_of(c, aid)
    cur = str(conn.get("target") or "")
    rows = [{"id": t.id, "name": t.name, "kind": t.kind, "selected": t.id == cur}
            for t in _targets(c, tok)]
    return {"network": c.name, "target_label": getattr(c, "target_label", "Account"), "targets": rows}


@router.post("/networks/{network}/target")
def networks_choose_target(network: str, body: TargetChoice, _r=Depends(require_role("owner")),
                           aid=Depends(current_account_id)):
    c = _network(network)
    conn, tok = _token_of(c, aid)
    want = body.id.strip()
    match = next((t for t in _targets(c, tok) if t.id == want), None)
    if match is None:
        raise HTTPException(404, f"that {getattr(c, 'target_label', 'account').lower()} is not available "
                                 f"to this {c.display or c.name} sign-in")
    rec = c.connection_record(match, tok) if hasattr(c, "connection_record") else {
        "platform": c.name, "token": match.token or tok.access_token, "refresh_token": tok.refresh_token,
        "target": match.id, "name": match.name}
    for k in ("connected_at", "refresh_expires_at"):         # keep what the re-pick does not know
        if conn.get(k) is not None and k not in rec:
            rec[k] = conn[k]
    saved = _conn.save_connection(rec, aid)
    if saved.get("id"):       # the store holds one record per target: the choice becomes the primary one
        saved = _conn.set_primary(saved["id"], aid) or saved
    _log.info("%s target changed for account %s", c.name, aid)
    return {"ok": True, "network": c.name, "connection": _public_conn(saved)}


@router.delete("/networks/{network}/connections")
def networks_disconnect(network: str, _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    c = _network(network)
    _conn.delete_connection(c.name, aid)
    return {"ok": True, "network": c.name}


@router.delete("/networks/{network}/posts/{post_id}")
def networks_delete_post(network: str, post_id: str, _r=Depends(require_role("editor")),
                         aid=Depends(current_account_id)):
    from datetime import datetime, timezone

    from ..publish import scheduler
    from ..publish.networks._common import NetworkError

    c = _network(network)
    post = scheduler.get_post(post_id[:64], aid)                 # the caller's own account only
    if not post or (post.get("platform") or "").lower() != c.name:
        raise HTTPException(404, "post not found")
    remote = str((post.get("result") or {}).get("remote_id") or "")
    if post.get("status") != "posted" or not remote:
        raise HTTPException(409, f"this post is not live on {c.display or c.name}")
    conn, tok = _token_of(c, aid)
    try:
        ok = c.delete(_base.Target(id=str(conn.get("target") or ""), name=conn.get("name") or ""),
                      tok.access_token, remote)
    except _base.NotSupported:
        raise HTTPException(400, f"{c.display or c.name} does not let apps delete posts; "
                                 f"remove it on {c.display or c.name}") from None
    except NetworkError as e:
        raise HTTPException(409 if e.kind == "auth" else 502, e.message) from None
    except _base.ConnectorError as e:
        raise HTTPException(502, str(e)[:200]) from None
    if not ok:
        raise HTTPException(502, f"{c.display or c.name} did not remove the post; try again or remove it there")
    post = dict(post)
    post.update(status="removed", removed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    scheduler.save_post(post)
    _log.info("%s post %s removed for account %s", c.name, post.get("id"), aid)
    return {"ok": True, "network": c.name, "post": post.get("id")}
