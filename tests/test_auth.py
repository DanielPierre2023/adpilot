"""Phase 3 — auth: hashing, tokens, roles, signup/login, and API role-gating."""
import pytest
from fastapi.testclient import TestClient

from adpilot import accounts, auth, users
from adpilot.store.base import Store


class FakeStore(Store):
    """In-memory store. Inherits the KV-backed user/account/subscription defaults from
    Store, so it exercises the same identity logic the JSON store uses."""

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

    # abstract campaign/ad-set methods — unused by the auth tests
    def save_campaign(self, c):
        pass

    def get_campaign(self, cid):
        return None

    def list_campaigns(self, brand=None):
        return []

    def save_adset(self, a):
        return "x"

    def list_adsets(self, brand=None):
        return []


@pytest.fixture
def store(monkeypatch):
    fs = FakeStore()
    monkeypatch.setattr(users, "_store", lambda: fs)
    monkeypatch.setattr(accounts, "_store", lambda: fs)   # signup creates a tenant + subscription
    users.invalidate()
    accounts.invalidate()
    yield fs
    users.invalidate()
    accounts.invalidate()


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


def test_signup_first_admin_then_account_owner(store):
    # The first signup is the PLATFORM ADMIN (the operator) — no account, no subscription.
    admin = auth.signup("admin@x.com", "password1", "Admin")
    assert admin["platformAdmin"] is True and admin["accountId"] is None
    # Every later signup is a customer ACCOUNT OWNER with their own tenant + trial sub.
    owner = auth.signup("cust@x.com", "password2", "Cust")
    assert owner["platformAdmin"] is False and owner["role"] == "owner" and owner["accountId"]
    assert accounts.get_tenant(owner["accountId"])["ownerUserId"] == owner["id"]
    assert accounts.get_or_create(owner["accountId"])["plan"] == "trial"
    with pytest.raises(auth.AuthError):
        auth.signup("admin@x.com", "password3")        # duplicate email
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
    # first signup = PLATFORM ADMIN
    r = c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1", "name": "Admin"})
    assert r.status_code == 200 and r.json()["platformAdmin"] is True

    anon = TestClient(app)                                           # no cookie
    assert anon.get("/usage").status_code == 401                    # auth now enforced
    assert c.get("/usage").status_code == 200                       # admin cookie carried

    # second signup = a customer ACCOUNT OWNER, with their own account + trial subscription
    c2 = TestClient(app)
    owner = c2.post("/auth/signup", json={"email": "cust@x.com", "password": "password1"}).json()
    assert owner["platformAdmin"] is False and owner["role"] == "owner" and owner["accountId"]
    assert c2.get("/account/usage").status_code == 200              # may use their own account
    assert c2.get("/usage").status_code == 403                      # platform meter is admin-only

    # TENANT / PLATFORM boundary: an account owner must NOT reach the platform admin
    # console or diagnostics; only the platform admin can.
    assert c2.get("/admin/api/overview").status_code == 403
    assert c2.get("/diag/llm").status_code == 403
    assert c.get("/admin/api/overview").status_code == 200

    # the admin endpoints need a session at all
    assert anon.get("/admin/api/overview").status_code == 401
    assert anon.get("/auth/users").status_code == 401
