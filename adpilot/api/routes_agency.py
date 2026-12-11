"""The agency track's routers, mounted through ONE entry in ``routers.ROUTERS``.

* routes_clients   — client workspaces, per-client access, usage export, white-label
* routes_approvals — approval requests and the public client review page
"""
from __future__ import annotations

from . import routes_approvals, routes_clients
from .deps import new_router

router = new_router()
router.include_router(routes_clients.router)
router.include_router(routes_approvals.router)
