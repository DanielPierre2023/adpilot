"""Route authorization helpers (adpilot/api/deps.py): guards, deny-by-default
routers, and the public-path registry the auth middleware consults."""
from __future__ import annotations

import json

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from adpilot.api import deps

USERS = {
    "viewer": {"id": "v", "role": "viewer", "accountId": "acme", "permissions": []},
    "member": {"id": "m", "role": "member", "accountId": "acme", "permissions": ["campaigns.manage"]},
    "owner": {"id": "o", "role": "owner", "accountId": "acme", "permissions": []},
    "admin": {"id": "a", "role": "owner", "platformAdmin": True, "accountId": None, "permissions": []},
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(deps, "_bootstrap_open", lambda: False)
    app = FastAPI()

    @app.middleware("http")
    async def fake_auth(request: Request, call_next):     # stands in for app.py's guard
        who = request.headers.get("x-test-user")
        if who:
            request.state.user = USERS[who]
        return await call_next(request)

    r = deps.new_router(prefix="/t")

    @r.get("/default")
    def default_guarded():
        return {"ok": True}

    @r.get("/viewer", dependencies=[Depends(deps.require_role("viewer"))])
    def viewer_ok(aid: str = Depends(deps.current_account_id)):
        return {"aid": aid}

    @r.get("/owner", dependencies=[Depends(deps.require_role("owner"))])
    def owner_only():
        return {"ok": True}

    @r.get("/perm")
    def perm(user=Depends(deps.require_perm("campaigns.manage"))):
        return {"uid": user["id"]}

    @r.get("/admin", dependencies=[Depends(deps.require_platform_admin)])
    def admin_only():
        return {"ok": True}

    @r.get("/public")
    def public(user=Depends(deps.optional_user)):
        return {"user": (user or {}).get("id")}

    @r.get("/only-account")
    def only_account(aid: str = Depends(deps.current_account_id)):
        return {"aid": aid}

    app.include_router(r)
    return TestClient(app)


def _get(c, path, who=None):
    return c.get(path, headers={"x-test-user": who} if who else {})


def test_unguarded_route_defaults_to_editor(client):
    assert _get(client, "/t/default").status_code == 401
    assert _get(client, "/t/default", "viewer").status_code == 403
    assert _get(client, "/t/default", "member").status_code == 200
    assert _get(client, "/t/default", "owner").status_code == 200
    assert _get(client, "/t/default", "admin").status_code == 200


def test_current_account_id_alone_is_not_a_guard(client):
    assert _get(client, "/t/only-account", "viewer").status_code == 403
    assert _get(client, "/t/only-account", "member").json() == {"aid": "acme"}


def test_explicit_roles_and_perms(client):
    assert _get(client, "/t/viewer", "viewer").json() == {"aid": "acme"}
    assert _get(client, "/t/viewer", "admin").json() == {"aid": "default"}
    assert _get(client, "/t/owner", "member").status_code == 403
    assert _get(client, "/t/owner", "owner").status_code == 200
    assert _get(client, "/t/perm", "viewer").status_code == 403
    assert _get(client, "/t/perm", "member").json() == {"uid": "m"}
    assert _get(client, "/t/perm", "owner").status_code == 200
    assert _get(client, "/t/admin", "owner").status_code == 403
    assert _get(client, "/t/admin", "admin").status_code == 200


def test_optional_user_route_is_open(client):
    assert _get(client, "/t/public").json() == {"user": None}
    assert _get(client, "/t/public", "viewer").json() == {"user": "v"}


def test_bootstrap_principal_is_never_platform_admin(monkeypatch, client):
    monkeypatch.setattr(deps, "_bootstrap_open", lambda: True)
    assert _get(client, "/t/default").status_code == 200        # house owner while open
    assert _get(client, "/t/admin").status_code == 403


def test_public_registry_rules():
    deps.register_public_path("/zz-test/hook")
    deps.register_public_path("/zz-static/")
    assert deps.is_public_path("/zz-test/hook")
    assert not deps.is_public_path("/zz-test/hook2")
    assert deps.is_public_path("/zz-static/a/b.js")
    assert not deps.is_public_path("/zz-staticx")
    for bad in ("", "/", "relative", "/a/../b"):
        with pytest.raises(ValueError):
            deps.register_public_path(bad)
    deps._PUBLIC_EXACT.discard("/zz-test/hook")
    deps._PUBLIC_PREFIXES.discard("/zz-static/")


def test_app_middleware_consults_registry(monkeypatch, tmp_path):
    """The real middleware lets a registered public path through without a session
    and attaches a valid session when one is present."""
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    probe = deps.new_router()

    @probe.get("/zz-probe/public")
    def _pub(user=Depends(deps.optional_user)):
        return {"user": (user or {}).get("email")}

    @probe.get("/zz-probe/private")
    def _priv():
        return {"ok": True}

    deps.register_public_path("/zz-probe/public")
    app.include_router(probe)
    try:
        c = TestClient(app)
        assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
        c.post("/auth/signup", json={"email": "c@acme.com", "password": "password1"})
        anon = TestClient(app)
        assert anon.get("/zz-probe/public").json() == {"user": None}
        assert anon.get("/zz-probe/private").status_code == 401
        cust = TestClient(app)
        cust.post("/auth/login", json={"email": "c@acme.com", "password": "password1"})
        assert cust.get("/zz-probe/public").json() == {"user": "c@acme.com"}
        assert cust.get("/zz-probe/private").status_code == 200     # owner of own account
    finally:
        # FastAPI may keep an included router as one lazy entry: drop that entry too
        app.router.routes[:] = [r for r in app.router.routes
                                if not getattr(r, "path", "").startswith("/zz-probe")
                                and getattr(r, "original_router", None) is not probe]
        deps._PUBLIC_EXACT.discard("/zz-probe/public")
