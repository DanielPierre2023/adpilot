"""Phase 3 — auth: hashing, tokens, roles, signup/login, and API role-gating."""
import pytest
from fastapi.testclient import TestClient

from adpilot import auth, users


class FakeStore:
    def __init__(self):
        self.d = {}

    def get_setting(self, k):
        return self.d.get(k)

    def set_setting(self, k, v):
        self.d[k] = v

    def delete_setting(self, k):
        self.d.pop(k, None)

    def list_settings(self):
        return dict(self.d)


@pytest.fixture
def store(monkeypatch):
    fs = FakeStore()
    monkeypatch.setattr(users, "_store", lambda: fs)
    users.invalidate()
    yield fs
    users.invalidate()   # don't let the cached fake users leak into other tests


def test_password_hash_roundtrip():
    h = auth.hash_password("correct horse battery staple")
    assert h.startswith("pbkdf2_sha256$")
    assert auth.verify_password("correct horse battery staple", h)
    assert not auth.verify_password("wrong", h)


def test_token_roundtrip_and_tamper(store):
    t = auth.make_token({"id": "u1", "email": "a@b.com", "role": "owner", "name": "A"})
    p = auth.parse_token(t)
    assert p and p["sub"] == "u1" and p["role"] == "owner"
    assert auth.parse_token("garbage") is None
    assert auth.parse_token(t + "x") is None          # tampered signature


def test_role_ladder():
    assert auth.role_at_least("owner", "viewer")
    assert auth.role_at_least("editor", "editor")
    assert not auth.role_at_least("viewer", "editor")
    assert not auth.role_at_least(None, "viewer")


def test_signup_first_owner_then_viewer(store):
    assert auth.signup("owner@x.com", "password1", "Owner")["role"] == "owner"
    assert auth.signup("two@x.com", "password2")["role"] == "viewer"
    with pytest.raises(auth.AuthError):
        auth.signup("owner@x.com", "password3")        # duplicate email
    with pytest.raises(auth.AuthError):
        auth.signup("x@x.com", "short")                # too short


def test_login_and_authenticate(store):
    auth.signup("me@x.com", "password1", "Me")
    rec = auth.login("me@x.com", "password1")
    assert rec["email"] == "me@x.com"
    with pytest.raises(auth.AuthError):
        auth.login("me@x.com", "nope")
    who = auth.authenticate_token(auth.make_token(rec))
    assert who["email"] == "me@x.com" and "password" not in who


def test_api_auth_flow_and_role_gating(store):
    from adpilot.api.app import app

    c = TestClient(app)
    assert c.get("/auth/config").json()["needs_setup"] is True      # bootstrap
    r = c.post("/auth/signup", json={"email": "owner@x.com", "password": "password1", "name": "Owner"})
    assert r.status_code == 200 and r.json()["role"] == "owner"

    anon = TestClient(app)                                           # no cookie
    assert anon.get("/usage").status_code == 401                    # auth now enforced
    assert c.get("/usage").status_code == 200                       # owner cookie carried

    c2 = TestClient(app)
    assert c2.post("/auth/signup", json={"email": "ed@x.com", "password": "password1"}).json()["role"] == "viewer"
    assert c2.post("/usage/cap", json={"cap": 10}).status_code == 403   # viewer blocked (owner-only)

    us = c.get("/auth/users").json()["users"]
    vid = next(u for u in us if u["email"] == "ed@x.com")["id"]
    assert c.post(f"/auth/users/{vid}/role", json={"role": "editor"}).json()["role"] == "editor"
    oid = next(u for u in us if u["email"] == "owner@x.com")["id"]
    assert c.delete(f"/auth/users/{oid}").status_code == 400        # can't remove last owner

    # SECURITY REGRESSION: the admin /auth/users* endpoints must NOT be reachable
    # without an owner session (the middleware used to exempt all of /auth/*).
    assert anon.get("/auth/users").status_code == 401                       # not signed in
    assert anon.post(f"/auth/users/{vid}/role", json={"role": "owner"}).status_code == 401
    assert anon.delete(f"/auth/users/{vid}").status_code == 401
    # a viewer (ed) can't list or change users either
    assert c2.get("/auth/users").status_code == 403
    assert c2.post(f"/auth/users/{oid}/role", json={"role": "viewer"}).status_code == 403
