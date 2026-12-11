"""Route authorization helpers — the contract every feature router uses.

New feature routes live in their own module ``adpilot/api/routes_<name>.py`` and
are mounted by appending ONE line to ``ROUTERS`` in ``adpilot/api/routers.py``.
Build the router with :func:`new_router` and guard each route with a dependency:

    from fastapi import Depends
    from .deps import new_router, require_role, require_perm, current_account_id

    router = new_router(prefix="/things", tags=["things"])

    @router.get("/{tid}", dependencies=[Depends(require_role("viewer"))])
    def get_thing(tid: str, account_id: str = Depends(current_account_id)): ...

    @router.post("/{tid}")                        # no auth dependency declared:
    def edit_thing(tid: str): ...                 # -> require_role("editor") added

Dependencies (all FastAPI ``Depends``-able):

``current_user``            the signed-in user dict (401 if none). While the app is
                            bootstrap-open (no user exists yet) it yields a synthetic
                            house owner ``{"bootstrap": True, ...}``.
``optional_user``           the user or None (never raises) — for public routes.
``current_account_id``      the caller's tenant id (``"default"`` = house workspace).
``require_role(r)``         r in viewer < editor(=member) < owner; platform admin passes.
``require_perm(name)``      a delegable capability (``campaigns.manage``, ``members.manage``,
                            ``tokens.add``, ``billing.plan``, ``channels.manage`` ...): the
                            owner and platform admin always pass, a member only if granted.
``require_platform_admin``  the operator only (never the bootstrap principal).
``require_active_account``  the account may use paid features (not canceled / on hold /
                            past due beyond grace); returns the account record. 402/403.

**Deny-by-default.** A route on a :func:`new_router` router that declares none of the
explicit guards (``require_role``, ``require_perm``, ``require_platform_admin``,
``require_active_account``, ``optional_user``) — directly, in ``dependencies=[...]``,
on the router, or as a parameter — gets ``require_role("editor")`` automatically.
``current_user`` / ``current_account_id`` alone do NOT count as a guard. To open a
route to viewers say ``require_role("viewer")``; to make it public, register the path
and depend on ``optional_user``.

**Public paths.** The auth middleware requires a session for every path except
those registered with :func:`register_public_path` (plus the built-in landing,
auth and health paths). Register Stripe webhooks, OAuth callbacks, review links,
cron endpoints and static assets at import time of your router module::

    register_public_path("/billing/webhook")       # exact path
    register_public_path("/static/")              # trailing "/" = whole prefix

On a public path the middleware still attaches the user if a valid session cookie
is present (``optional_user``), but never rejects. A public endpoint must
authenticate its caller itself (signature, secret header, signed token).
"""
from __future__ import annotations

import inspect
from typing import Callable, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.routing import APIRoute

# --------------------------------------------------------------------------- #
# Public-path registry (consulted by the auth middleware in app.py)
# --------------------------------------------------------------------------- #
_PUBLIC_EXACT: set[str] = set()
_PUBLIC_PREFIXES: set[str] = set()


def register_public_path(prefix: str) -> None:
    """Declare a path the auth middleware lets through without a session. A value
    ending in ``/`` covers everything under it; otherwise the exact path only."""
    p = (prefix or "").strip()
    if not p.startswith("/") or p == "/":
        raise ValueError("public paths must start with '/' and not be the root")
    if ".." in p:
        raise ValueError("public paths may not contain '..'")
    (_PUBLIC_PREFIXES if p.endswith("/") else _PUBLIC_EXACT).add(p)


def is_public_path(path: str) -> bool:
    if path in _PUBLIC_EXACT:
        return True
    return any(path.startswith(p) for p in _PUBLIC_PREFIXES)


def public_paths() -> list[str]:
    return sorted(_PUBLIC_EXACT | _PUBLIC_PREFIXES)


# --------------------------------------------------------------------------- #
# Principals
# --------------------------------------------------------------------------- #
_BOOTSTRAP_USER = {"id": "bootstrap", "email": "", "name": "bootstrap", "role": "owner",
                   "platformAdmin": False, "accountId": None, "permissions": [], "bootstrap": True}


def _mark(fn: Callable) -> Callable:
    fn.__adpilot_auth__ = True  # type: ignore[attr-defined]
    return fn


def _session_user(request: Request) -> Optional[dict]:
    u = getattr(request.state, "user", None)
    if u:
        return u
    from ..auth import COOKIE_NAME, authenticate_token

    tok = request.cookies.get(COOKIE_NAME)
    if not tok:
        return None
    try:
        u = authenticate_token(tok)
    except Exception:
        return None
    if u:
        request.state.user = u
    return u


def optional_user(request: Request) -> Optional[dict]:
    """The signed-in user, else None. Never raises (for public routes)."""
    return _session_user(request)


def _bootstrap_open() -> bool:
    try:
        from ..users import bootstrap_state

        return bootstrap_state() == "open"
    except Exception:
        return False


def current_user(request: Request) -> dict:
    u = _session_user(request)
    if u:
        return u
    if _bootstrap_open():
        return dict(_BOOTSTRAP_USER)
    raise HTTPException(401, "sign in required")


def current_account_id(user: dict = Depends(current_user)) -> str:
    from .. import accounts

    return accounts.current_account_id(user)

_RANK = {"viewer": 0, "member": 1, "editor": 1, "owner": 2}


def require_role(role: str) -> Callable:
    if role not in _RANK:
        raise ValueError(f"unknown role {role!r} (use viewer|editor|owner)")

    def _dep(user: dict = Depends(current_user)) -> dict:
        from ..auth import is_platform_admin, role_at_least

        if is_platform_admin(user) or role_at_least(user.get("role"), role):
            return user
        raise HTTPException(403, f"this action needs the {role} role")

    _dep.__name__ = f"require_role_{role}"
    return _mark(_dep)


def require_perm(name: str) -> Callable:
    def _dep(user: dict = Depends(current_user)) -> dict:
        from ..auth import has_permission, is_platform_admin

        if is_platform_admin(user) or has_permission(user, name):
            return user
        raise HTTPException(403, f"your role isn't allowed to {name}")

    _dep.__name__ = f"require_perm_{name.replace('.', '_')}"
    return _mark(_dep)


def require_platform_admin(user: dict = Depends(current_user)) -> dict:
    from ..auth import is_platform_admin

    if not is_platform_admin(user):
        raise HTTPException(403, "platform admin only")
    # Same rule as the middleware applies to /admin/api/*: when admin MFA is enforced,
    # the session must have passed a second factor, whatever path the route is on.
    from ..mfa import enforced_for_admins

    if not user.get("mfa") and enforced_for_admins():
        raise HTTPException(403, "sign in with two-factor authentication to use the admin console "
                                 "(set it up under Settings > Security)", headers={"X-AdPilot-Code": "mfa_required"})
    return user


_mark(require_platform_admin)


def require_active_account(user: dict = Depends(current_user)) -> dict:
    """The caller's account record, if it may use paid features right now."""
    from .. import accounts
    from ..auth import is_platform_admin

    acct = accounts.get_or_create(accounts.current_account_id(user))
    if is_platform_admin(user):
        return acct
    try:
        accounts.assert_active(acct)
    except accounts.AccountInactive as e:
        raise HTTPException(e.status_code, e.detail)
    return acct


_mark(require_active_account)


def check_brand_access(user: Optional[dict], brand: Optional[str], what: str = "creative") -> None:
    """404 when an agency member restricted to some clients asks for a record of a
    brand outside those clients. Routes keyed by a record id (a creative, video or
    concept) call this after loading the record, since the auth middleware only sees
    brand slugs in the path, query string or a top-level JSON ``brand``."""
    from .. import clients

    if not clients.brand_allowed(user, str(brand or "")):
        raise HTTPException(404, f"unknown {what}")


# --------------------------------------------------------------------------- #
# Deny-by-default routers
# --------------------------------------------------------------------------- #
DEFAULT_GUARD = require_role("editor")


def _has_guard(endpoint: Callable, dependencies) -> bool:
    for d in dependencies or []:
        if getattr(getattr(d, "dependency", None), "__adpilot_auth__", False):
            return True
    try:
        params = inspect.signature(endpoint).parameters.values()
    except (TypeError, ValueError):
        return False
    for p in params:
        dep = getattr(p.default, "dependency", None)
        if getattr(dep, "__adpilot_auth__", False):
            return True
    return False


class GuardedRoute(APIRoute):
    """An APIRoute that adds ``require_role("editor")`` when the endpoint declares no
    authorization dependency of its own (deny-by-default). Public endpoints must be
    registered with register_public_path AND declare ``Depends(optional_user)`` (a
    marked dependency) to opt out of the default guard."""

    def __init__(self, path: str, endpoint: Callable, **kwargs):
        deps = list(kwargs.get("dependencies") or [])
        if not _has_guard(endpoint, deps):
            kwargs["dependencies"] = [Depends(DEFAULT_GUARD)] + deps
        super().__init__(path, endpoint, **kwargs)


_mark(optional_user)


def new_router(**kwargs) -> APIRouter:
    """An APIRouter whose routes are deny-by-default (see GuardedRoute)."""
    kwargs.setdefault("route_class", GuardedRoute)
    return APIRouter(**kwargs)
