"""Every route of the merged app is authorized.

Enumerates ``app.routes`` and checks three things:

1. each route mounted from a feature router (``routers.ROUTERS``) declares an
   authorization dependency (``deps._has_guard``), so the deny-by-default guard is
   never bypassed by a route without one;
2. the set of paths the auth middleware lets through without a session is exactly the
   reviewed list below (a new public path must be added here on purpose);
3. once the first account exists, an anonymous request to every other route is
   refused with 401 before any handler runs.
"""
from __future__ import annotations

import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

# Paths reachable without a session. Each one authenticates itself (signature, cron
# secret, review-link token, API key, signed media URL) or serves public content.
EXPECTED_PUBLIC = {
    "/", "/app", "/admin", "/docs", "/help", "/help/api/articles", "/health", "/readyz", "/favicon.ico",
    "/auth/config", "/auth/me", "/auth/signup", "/auth/login", "/auth/logout",
}


class _R:
    """One mounted route: full path, methods, endpoint and the dependencies it runs."""

    def __init__(self, path, methods, endpoint, dependencies):
        self.path, self.methods, self.endpoint, self.dependencies = path, set(methods), endpoint, dependencies


def _flat(routes, prefix: str = "", deps: tuple = ()):
    for r in routes:
        if type(r).__name__ == "_IncludedRouter":      # FastAPI's lazily included router
            ctx = r.include_context
            yield from _flat(r.original_router.routes, prefix + (ctx.prefix or ""),
                             deps + tuple(ctx.dependencies or ()))
        elif isinstance(r, APIRoute):
            yield _R(prefix + r.path, r.methods, r.endpoint, list(r.dependencies) + list(deps))


def _routes(app):
    return list(_flat(app.routes))


def _router_endpoints():
    from adpilot.api.routers import ROUTERS

    out = set()
    for rt in ROUTERS:
        for r in _flat(rt.routes):
            out.add((r.path, frozenset(r.methods), r.endpoint))
    return out


def _is_public(path: str) -> bool:
    import importlib

    appmod = importlib.import_module("adpilot.api.app")
    from adpilot.api.deps import is_public_path

    return path in appmod._PUBLIC_PATHS or path in appmod._AUTH_PUBLIC or is_public_path(path)


def _concrete(path: str) -> str:
    """A request path for a route template (every parameter filled with a safe id)."""
    return re.sub(r"\{[^}]+\}", "x1", path)


@pytest.fixture()
def app_with_owner(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    owner = TestClient(app)
    assert owner.post("/auth/signup", json={"email": "owner@x.com", "password": "password1"}).status_code == 200
    return app


def test_every_router_route_declares_an_authorization_dependency():
    from adpilot.api.app import app
    from adpilot.api.deps import _has_guard

    mounted: dict = {}
    for r in _routes(app):
        mounted.setdefault((r.path, frozenset(r.methods)), []).append(r)
    missing = []
    for path, methods, endpoint in _router_endpoints():
        rs = [r for r in mounted.get((path, methods), []) if r.endpoint is endpoint]
        assert rs, f"router route {sorted(methods)} {path} is not mounted on the app"
        for r in rs:
            if not _has_guard(r.endpoint, r.dependencies):
                missing.append(f"{sorted(methods)} {path}")
    assert not missing, "routes without an authorization dependency: " + ", ".join(sorted(missing))


def test_public_router_routes_opt_out_explicitly():
    """A router route under a registered public path must still declare a marked
    dependency (``optional_user`` or a guard), never rely on nothing."""
    from adpilot.api.app import app
    from adpilot.api.deps import _has_guard

    router_paths = {p for p, _, _ in _router_endpoints()}
    for r in _routes(app):
        if r.path in router_paths and _is_public(_concrete(r.path)):
            assert _has_guard(r.endpoint, r.dependencies), r.path


def test_the_public_surface_is_the_reviewed_list():
    from adpilot.api.app import app
    from adpilot.api.deps import public_paths

    paths = {r.path for r in _routes(app)}
    # registered public paths that this app serves (other tests register probes of
    # their own in the process-wide registry; those match no route here)
    registered = {e for e in public_paths()
                  if any(p == e or (e.endswith("/") and p.startswith(e)) for p in paths)}
    # what the routers registered (exact paths and prefixes ending in "/")
    expected_registered = {
        "/private-device/enroll",  # one-use secret, then device bearer authentication
        "/private-device/poll", "/private-device/approve", "/private-device/finish", "/private-device/stop", "/private-device/check",
        "/web-worker/claim", "/web-worker/check", "/web-worker/finish",  # tenant worker credential only
        "/publish/run-due", "/m/", "/jobs/run", "/static/", "/app/extensions.js",
        "/app/studio.js", "/app/studio.css",   # the studio page's split-out CSS/JS (no account data)
        "/billing/webhook", "/plans",
        "/meta/deauthorize", "/meta/data-deletion", "/meta/data-deletion/status",
        # public site legal pages (routes_public.py; adpilot/public_site.py LEGAL_PATHS)
        "/privacy", "/terms", "/legal", "/cookies", "/accessibility", "/withdraw", "/report",
        "/withdraw/verify",   # the emailed single-use confirmation link (signed, adpilot/withdrawal.py)
        "/review", "/review/api/", "/api/v1/", "/mcp", "/actions/preview",  # bearer API key only
        # crawler files (routes_seo.py): static text built from public_site.PAGES
        "/robots.txt", "/sitemap.xml",
        "/help/api/articles",   # the help center as JSON for the studio: the same public content as /help
        # ops: account lifecycle steps that run before a session exists, cron, probe
        "/auth/consent", "/auth/invite/accept", "/auth/invite/preview",
        "/auth/password/forgot", "/auth/password/reset", "/ops/maintenance/run", "/ops/readyz",
        "/ops/legacy-media/migrate",          # cron secret (X-Cron-Secret), like maintenance
    }
    unexpected = registered - expected_registered
    assert not unexpected, f"new public paths need review: {sorted(unexpected)}"
    public_routes = {r.path for r in _routes(app) if _is_public(_concrete(r.path))}
    allowed = EXPECTED_PUBLIC | {p for p in public_routes if any(
        p == e or (e.endswith("/") and p.startswith(e)) for e in registered)}
    assert public_routes <= allowed, sorted(public_routes - allowed)


def test_anonymous_requests_to_every_private_route_get_401(app_with_owner):
    anon = TestClient(app_with_owner)
    checked, leaks = 0, []
    for r in _routes(app_with_owner):
        path = _concrete(r.path)
        if _is_public(path):
            continue
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            res = anon.request(method, path)
            checked += 1
            if res.status_code != 401:
                leaks.append(f"{method} {r.path} -> {res.status_code}")
    assert checked > 150
    assert not leaks, "anonymous access to private routes: " + "; ".join(leaks)


def _plain_routes(routes):
    """Starlette routes that are not FastAPI routes (no dependency system)."""
    from starlette.routing import Route

    for r in routes:
        if type(r).__name__ == "_IncludedRouter":
            yield from _plain_routes(r.original_router.routes)
        elif isinstance(r, Route) and not isinstance(r, APIRoute):
            yield r


def test_plain_routes_are_reviewed_and_authenticate_themselves(app_with_owner):
    """Routes outside FastAPI's dependency system (the MCP endpoint) have no guard to
    inspect: each must be on the reviewed list and refuse an anonymous call itself."""
    from adpilot.api.routers import ROUTERS

    plain = [r for rt in ROUTERS for r in _plain_routes(rt.routes)]
    assert {r.path for r in plain} == {"/mcp"}
    anon = TestClient(app_with_owner)
    for r in plain:
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            assert anon.request(method, r.path, json={}).status_code == 401, (method, r.path)


def test_openapi_schema_builds_without_duplicate_operation_ids():
    """app.openapi() warns on a duplicate operation id (e.g. one function mounted for
    GET and HEAD); the schema must build cleanly and every operation id be unique."""
    import warnings

    from adpilot.api.app import app

    app.openapi_schema = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        schema = app.openapi()
    dup = [str(w.message) for w in caught if "Duplicate Operation ID" in str(w.message)]
    assert not dup, dup
    ids = [op["operationId"] for item in schema["paths"].values() for op in item.values()
           if isinstance(op, dict) and "operationId" in op]
    assert len(ids) == len(set(ids))
    assert "get" in schema["paths"]["/video/file/{video_id}"]
