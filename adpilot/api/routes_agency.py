"""The agency track's routers, mounted through ONE entry in ``routers.ROUTERS``.

* routes_clients   — client workspaces, per-client access, usage export, white-label
* routes_approvals — approval requests and the public client review page
* routes_ads       — per-tenant ad accounts, spend caps, launches, closed loop, analytics
* routes_api       — API keys, the public REST API (/api/v1) and the MCP server (/mcp)
"""
from __future__ import annotations

from . import routes_ads, routes_api, routes_approvals, routes_clients, routes_control
from .deps import new_router

router = new_router()
router.include_router(routes_clients.router)
router.include_router(routes_approvals.router)
router.include_router(routes_ads.router)
router.include_router(routes_api.router)
router.include_router(routes_control.router)
