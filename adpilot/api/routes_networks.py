"""Status and disconnect for the social networks in ``adpilot/publish/networks``.

Connecting goes through the generic OAuth routes (``/connect/{network}/start`` and
``/callback`` in routes_connect.py); this router only reports and forgets.

* ``GET /networks`` (any signed-in role): each network's public description
  (``describe()``: name, display, supports, configured, glyph, brand_color,
  target_label, caption_max, formats ...) plus the caller's account connections for it
  through ``connections.public`` (never a token).
* ``DELETE /networks/{network}/connections`` (account owner): forget every connection
  of that network in the caller's account. Tokens are dropped from AdPilot; revoking
  the grant on the network itself is done in the network's own settings.
"""
from __future__ import annotations

from fastapi import Depends, HTTPException

from ..publish import base as _base, connections as _conn
from ..publish.networks import NETWORKS
from .deps import current_account_id, new_router, require_role

router = new_router(tags=["networks"])


def _network(name: str) -> _base.NetworkConnector:
    c = _base.get(name)
    if c is None or c.name not in NETWORKS:
        raise HTTPException(404, "unknown network")
    return c


@router.get("/networks")
def networks_status(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rows = _conn.list_connections(aid)
    out = []
    for name in NETWORKS:
        c = _base.get(name)
        if c is None:
            continue
        mine = [_conn.public(r) for r in rows if r and r.get("platform") == name]
        out.append({**c.describe(), "connections": mine})
    return {"networks": out}


@router.delete("/networks/{network}/connections")
def networks_disconnect(network: str, _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    c = _network(network)
    _conn.delete_connection(c.name, aid)
    return {"ok": True, "network": c.name}
