"""Generic social connect routes for every registered NetworkConnector
(adpilot/publish/base.py).

* ``GET /connect/networks`` — the registered networks with what each supports and
  whether its platform app is configured (any signed-in role).
* ``GET /connect/{network}/start`` — account owner. Returns ``{"url": ...}`` for the
  browser to open; 400 while the network's app is not configured or (partner-gated
  networks) not yet approved by the network. The OAuth ``state`` is signed, bound to network + account + user,
  single-use, expires in 10 minutes, and carries a PKCE S256 challenge when the
  connector uses PKCE (publish/oauth_state.py).
* ``GET /connect/{network}/callback`` — account owner (the session that started the
  flow). Consumes the state, exchanges the code, stores the connection, and redirects
  to ``/app?connect=<network>&status=connected|denied|badstate|error``. Nothing about
  the tokens or the provider's error text reaches the URL.
"""
from __future__ import annotations

import logging

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from ..publish import base as _base, oauth_state
from .deps import current_account_id, current_user, new_router, require_role

_log = logging.getLogger("adpilot.connect")
router = new_router(tags=["connect"])


def _connector(network: str) -> _base.NetworkConnector:
    c = _base.get(network)
    if c is None:
        raise HTTPException(404, "unknown network")
    return c


def _redirect_uri(request: Request, network: str) -> str:
    from .app import _public_origin

    return f"{_public_origin(request)}/connect/{network}/callback"


def _done(network: str, status: str) -> RedirectResponse:
    return RedirectResponse(url=f"/app?connect={network}&status={status}", status_code=303)


@router.get("/connect/networks")
def connect_networks(_r=Depends(require_role("viewer"))):
    return {"networks": [c.describe() for c in _base.all_connectors()]}


@router.get("/connect/{network}/start")
def connect_start(network: str, request: Request, _r=Depends(require_role("owner")),
                  user=Depends(current_user), aid=Depends(current_account_id)):
    c = _connector(network)
    if not c.is_configured():
        raise HTTPException(400, f"{c.display or c.name} is not configured on this platform yet")
    if not c.is_approved():                     # partner-gated API (Snapchat, Reddit)
        raise HTTPException(400, c.approval_note or f"{c.display or c.name} has not approved AdPilot's app yet")
    redirect_uri = _redirect_uri(request, c.name)
    st = oauth_state.issue(c.name, aid, (user or {}).get("id") or "", redirect_uri, pkce=c.uses_pkce)
    try:
        url = c.auth_url(st["state"], redirect_uri, st.get("code_challenge"))
    except _base.ConnectorError as e:
        raise HTTPException(400, str(e))
    return {"url": url}


@router.get("/connect/{network}/callback")
def connect_callback(network: str, request: Request, code: str = "", state: str = "", error: str = "",
                     _r=Depends(require_role("owner")), user=Depends(current_user),
                     aid=Depends(current_account_id)):
    c = _connector(network)
    if error:
        oauth_state.consume(state, c.name, aid, (user or {}).get("id") or "")   # burn it
        return _done(c.name, "denied")
    rec = oauth_state.consume(state, c.name, aid, (user or {}).get("id") or "")
    if rec is None:
        return _done(c.name, "badstate")
    try:
        tokens = c.exchange_code(code, rec.get("redirectUri") or _redirect_uri(request, c.name),
                                 rec.get("codeVerifier"))
        c.connect(aid, tokens)
    except Exception as e:
        _log.error("%s connect failed: %s", c.name, type(e).__name__)
        return _done(c.name, "error")
    return _done(c.name, "connected")
