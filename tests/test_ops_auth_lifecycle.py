"""Auth lifecycle: password hashing upgrade, session revocation, password change and
reset, team invites, two-factor sign-in, consent at signup."""
from __future__ import annotations

import re
import time

import pytest
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    return app


def _client(app) -> TestClient:
    # https base URL: with an https ADPILOT_PUBLIC_ORIGIN the session cookie is Secure
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    def fake_send(to, subject, text, **k):
        sent.append({"to": to, "subject": subject, "text": text})
        return True

    import adpilot.email

    monkeypatch.setattr(adpilot.email, "send", fake_send)
    return sent


def _link_token(mail: dict, key: str) -> str:
    m = re.search(rf"/app#{key}=([A-Za-z0-9_-]+)", mail["text"])
    assert m, mail["text"]
    return m.group(1)


def _setup(app):
    admin, owner = _client(app), _client(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    r = owner.post("/auth/signup", json={"email": "o@acme.com", "password": "password1", "name": "Olga"})
    assert r.status_code == 200
    return admin, owner, r.json()["accountId"]


# --------------------------------------------------------------------------- #
# hashing
# --------------------------------------------------------------------------- #
def test_old_hashes_are_upgraded_on_login(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import auth, users

    old = auth.hash_password.__wrapped__ if hasattr(auth.hash_password, "__wrapped__") else None
    assert old is None
    monkeypatch.setattr(auth, "_PBKDF2_ITERS", 210_000)
    users.save_user({"id": "u1", "email": "a@b.com", "name": "A", "role": "owner", "platformAdmin": True,
                     "accountId": None, "permissions": [], "password": auth.hash_password("password1"),
                     "created_at": "2026-01-01T00:00:00Z"})
    monkeypatch.setattr(auth, "_PBKDF2_ITERS", 600_000)
    assert auth.needs_rehash(users.get_user("a@b.com")["password"])
    auth.login("a@b.com", "password1")
    stored = users.get_user("a@b.com")["password"]
    assert stored.split("$")[1] == "600000" and auth.verify_password("password1", stored)


def test_password_policy_caps_length(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    c = _client(app)
    c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    r = c.post("/auth/signup", json={"email": "z@x.com", "password": "p" * 300})
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# --------------------------------------------------------------------------- #
# sessions
# --------------------------------------------------------------------------- #
def test_logout_all_revokes_every_session(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, owner, _ = _setup(app)
    laptop = _client(app)
    assert laptop.post("/auth/login", json={"email": "o@acme.com", "password": "password1"}).status_code == 200
    stolen = laptop.cookies.get("adpilot_session")
    assert owner.get("/auth/me").status_code == 200 and laptop.get("/auth/me").status_code == 200
    assert owner.post("/auth/logout-all").status_code == 200
    from adpilot import auth

    auth._reset_session_cache()
    assert laptop.get("/auth/me").status_code == 401
    thief = _client(app)
    thief.cookies.set("adpilot_session", stolen)
    assert thief.get("/brands").status_code == 401
    # signing in again works
    assert laptop.post("/auth/login", json={"email": "o@acme.com", "password": "password1"}).status_code == 200
    assert laptop.get("/auth/me").status_code == 200


def test_password_change_keeps_this_device_and_signs_out_others(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, owner, _ = _setup(app)
    other = _client(app)
    other.post("/auth/login", json={"email": "o@acme.com", "password": "password1"})
    r = owner.post("/auth/password/change", json={"current_password": "wrong", "new_password": "newpass123"})
    assert r.status_code == 400
    r = owner.post("/auth/password/change", json={"current_password": "password1", "new_password": "newpass123"})
    assert r.status_code == 200
    from adpilot import auth

    auth._reset_session_cache()
    assert owner.get("/auth/me").status_code == 200
    assert other.get("/auth/me").status_code == 401
    fresh = _client(app)
    assert fresh.post("/auth/login", json={"email": "o@acme.com", "password": "password1"}).status_code == 401
    assert fresh.post("/auth/login", json={"email": "o@acme.com", "password": "newpass123"}).status_code == 200


# --------------------------------------------------------------------------- #
# password reset
# --------------------------------------------------------------------------- #
def test_password_reset_flow_is_single_use_and_does_not_enumerate(monkeypatch, tmp_path, outbox):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_PUBLIC_ORIGIN="https://app.example.com")
    _, owner, _ = _setup(app)
    anon = _client(app)
    a = anon.post("/auth/password/forgot", json={"email": "nobody@acme.com"})
    b = anon.post("/auth/password/forgot", json={"email": "o@acme.com"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    assert len(outbox) == 1 and outbox[0]["to"] == "o@acme.com"
    assert "https://app.example.com/app#reset=" in outbox[0]["text"]
    token = _link_token(outbox[0], "reset")
    # the token is not stored in clear
    blob = "".join(p.read_text() for p in (tmp_path / "data").rglob("*.json"))
    assert token not in blob
    assert anon.post("/auth/password/reset", json={"token": token, "password": "short"}).status_code == 400
    assert anon.post("/auth/password/reset", json={"token": token, "password": "brandnew123"}).status_code == 200
    assert anon.post("/auth/password/reset", json={"token": token, "password": "another123"}).status_code == 400
    from adpilot import auth

    auth._reset_session_cache()
    assert owner.get("/auth/me").status_code == 401              # sessions revoked
    assert anon.post("/auth/login", json={"email": "o@acme.com", "password": "brandnew123"}).status_code == 200


def test_reset_token_expires_and_is_bound_to_purpose(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import auth_lifecycle as lc

    t = lc.issue_token("reset", {"uid": "u1"}, ttl_s=60)
    assert lc.peek_token(t, "invite") is None
    assert lc.peek_token(t, "reset") is not None
    real = time.time
    monkeypatch.setattr(lc.time, "time", lambda: real() + 120)
    assert lc.peek_token(t, "reset") is None
    with pytest.raises(lc.LifecycleError):
        lc.redeem_token(t, "reset")


def test_reset_link_needs_public_origin_in_production(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_ENV="production")
    from adpilot import auth_lifecycle as lc

    assert lc.link("reset", "tok", dev_base="http://evil.example") is None
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example.com")
    assert lc.link("reset", "tok", dev_base="http://evil.example") == "https://app.example.com/app#reset=tok"


# --------------------------------------------------------------------------- #
# invites
# --------------------------------------------------------------------------- #
def test_invite_flow(monkeypatch, tmp_path, outbox):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_PUBLIC_ORIGIN="https://app.example.com")
    admin, owner, aid = _setup(app)
    # free plan: one seat
    assert owner.post("/account/invites", json={"email": "m@acme.com"}).status_code == 402
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    r = owner.post("/account/invites", json={"email": "M@acme.com", "permissions": ["campaigns.manage", "bogus"]})
    assert r.status_code == 200, r.text
    inv = r.json()
    assert inv["email"] == "m@acme.com" and inv["permissions"] == ["campaigns.manage"] and inv["email_sent"]
    assert "tokenRid" not in inv
    # nothing was created for the address yet (no squatting)
    from adpilot import users

    assert users.get_user("m@acme.com") is None
    token = _link_token(outbox[-1], "invite")
    anon = _client(app)
    p = anon.post("/auth/invite/preview", json={"token": token})
    assert p.status_code == 200 and p.json()["email"] == "m@acme.com"
    r = anon.post("/auth/invite/accept", json={"token": token, "password": "memberpw1", "name": "Mia"})
    assert r.status_code == 200 and r.json()["accountId"] == aid and r.json()["role"] == "member"
    assert anon.get("/auth/me").json()["email"] == "m@acme.com"            # signed in
    assert anon.post("/auth/invite/accept", json={"token": token, "password": "memberpw1"}).status_code == 400
    listed = owner.get("/account/invites").json()["invites"]
    assert listed[0]["status"] == "accepted"


def test_invite_seat_limit_counts_pending_and_revoke(monkeypatch, tmp_path, outbox):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_PUBLIC_ORIGIN="https://app.example.com")
    admin, owner, aid = _setup(app)
    admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"})          # 3 seats
    assert owner.post("/account/invites", json={"email": "a1@acme.com"}).status_code == 200
    r2 = owner.post("/account/invites", json={"email": "a2@acme.com"})
    assert r2.status_code == 200
    assert owner.post("/account/invites", json={"email": "a3@acme.com"}).status_code == 402   # 1 + 2 pending
    assert owner.delete(f"/account/invites/{r2.json()['id']}").status_code == 200
    token2 = _link_token(outbox[1], "invite")
    assert _client(app).post("/auth/invite/accept", json={"token": token2, "password": "pw123456"}).status_code == 400
    assert owner.post("/account/invites", json={"email": "a3@acme.com"}).status_code == 200


def test_invites_are_tenant_scoped_and_need_permission(monkeypatch, tmp_path, outbox):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_PUBLIC_ORIGIN="https://app.example.com")
    admin, owner, aid = _setup(app)
    admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"})
    iid = owner.post("/account/invites", json={"email": "x1@acme.com"}).json()["id"]
    other = _client(app)
    other.post("/auth/signup", json={"email": "g@globex.com", "password": "password1"})
    assert other.get("/account/invites").json()["invites"] == []
    assert other.delete(f"/account/invites/{iid}").status_code == 404
    # an existing login cannot be invited
    r = owner.post("/account/invites", json={"email": "g@globex.com"})
    assert r.status_code == 409


# --------------------------------------------------------------------------- #
# MFA
# --------------------------------------------------------------------------- #
def test_totp_matches_rfc6238_vectors():
    import base64
    import hashlib

    from adpilot import mfa

    key = b"12345678901234567890"
    for t, want in ((59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"),
                    (1234567890, "89005924"), (2000000000, "69279037"), (20000000000, "65353130")):
        assert mfa.hotp(key, t // 30, digits=8, digest=hashlib.sha1) == want
    secret = base64.b32encode(key).decode()
    assert mfa.totp(secret, at=59, digits=8) == "94287082"


def _enrol(client, password="password1"):
    from adpilot import mfa

    r = client.post("/auth/mfa/setup", json={"password": password})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    assert r.json()["otpauth_uri"].startswith("otpauth://totp/AdPilot")
    r = client.post("/auth/mfa/activate", json={"code": mfa.totp(secret)})
    assert r.status_code == 200, r.text
    return secret, r.json()["recovery_codes"]


def test_mfa_enrolment_and_login(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, owner, _ = _setup(app)
    assert owner.post("/auth/mfa/setup", json={"password": "nope"}).status_code == 400
    secret, recovery = _enrol(owner)
    assert len(recovery) == 10
    assert owner.get("/auth/security").json()["mfa"]["enabled"] is True
    from adpilot import mfa

    c = _client(app)
    r = c.post("/auth/login", json={"email": "o@acme.com", "password": "password1"})
    assert r.status_code == 401 and r.headers["x-adpilot-code"] == "mfa_required"
    r = c.post("/auth/login", json={"email": "o@acme.com", "password": "password1", "totp": "000000"})
    assert r.status_code == 401
    # next time step (the activation already used the current one)
    code = mfa.totp(secret, at=time.time() + 30)
    r = c.post("/auth/login", json={"email": "o@acme.com", "password": "password1", "totp": code})
    assert r.status_code == 200 and c.get("/auth/me").json()["mfa"] is True
    # replay of the same code is refused
    d = _client(app)
    assert d.post("/auth/login", json={"email": "o@acme.com", "password": "password1", "totp": code}).status_code == 401
    # a recovery code works once
    e = _client(app)
    assert e.post("/auth/login", json={"email": "o@acme.com", "password": "password1",
                                       "totp": recovery[0]}).status_code == 200
    f = _client(app)
    assert f.post("/auth/login", json={"email": "o@acme.com", "password": "password1",
                                       "totp": recovery[0]}).status_code == 401


def test_mfa_secret_is_sealed_at_rest(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, owner, _ = _setup(app)
    secret, _ = _enrol(owner)
    blob = "".join(p.read_text() for p in (tmp_path / "data").rglob("*.json"))
    assert secret not in blob


def test_platform_admin_routes_require_mfa_when_enforced(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_REQUIRE_ADMIN_MFA="1")
    admin = _client(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    r = admin.get("/admin/api/ops/metrics")
    assert r.status_code == 403 and r.json()["code"] == "mfa_required"
    assert admin.get("/auth/security").json()["mfa_required"] is True
    _enrol(admin)                                  # activation re-issues the session with mfa
    assert admin.get("/admin/api/ops/metrics").status_code == 200
    assert admin.post("/auth/mfa/disable", json={"password": "password1"}).status_code == 400


def test_replacing_an_active_factor_needs_a_current_code(monkeypatch, tmp_path):
    """A session plus the password must not be enough to swap the authenticator."""
    app = _fresh(monkeypatch, tmp_path)
    _, owner, _ = _setup(app)
    from adpilot import mfa

    # TOTP steps are single-use per user: remember the ones this test spends so the
    # last code never reuses one when the run crosses a 30 s boundary
    lo = time.time()
    secret, _ = _enrol(owner)
    used = {int(lo // mfa.STEP_S), int(time.time() // mfa.STEP_S)}

    r = owner.post("/auth/mfa/setup", json={"password": "password1"})
    assert r.status_code == 400 and r.headers["x-adpilot-code"] == "mfa_invalid"
    r = owner.post("/auth/mfa/setup", json={"password": "password1", "code": "123456"})
    assert r.status_code == 400
    assert owner.post("/auth/mfa/activate", json={"code": mfa.totp(secret, at=time.time() + 30)}).status_code == 400
    # with a current code from the enrolled factor, re-enrolment works
    at = time.time() + 30
    r = owner.post("/auth/mfa/setup", json={"password": "password1", "code": mfa.totp(secret, at=at)})
    assert r.status_code == 200, r.text
    used.add(int(at // mfa.STEP_S))
    new = r.json()["secret"]
    now = time.time()
    at = next(t for t in (now - 30, now, now + 30) if int(t // mfa.STEP_S) not in used)
    assert owner.post("/auth/mfa/activate", json={"code": mfa.totp(new, at=at)}).status_code == 200


def test_router_platform_admin_dependency_requires_mfa_when_enforced(monkeypatch, tmp_path):
    """deps.require_platform_admin enforces admin MFA on any path, not only /admin/api/*."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient as TC

    from adpilot.api.deps import require_platform_admin

    _fresh(monkeypatch, tmp_path, ADPILOT_REQUIRE_ADMIN_MFA="1")
    from adpilot import auth, users

    users.save_user({"id": "adm1", "email": "admin@x.com", "name": "A", "role": "owner", "platformAdmin": True,
                     "accountId": None, "permissions": [], "password": auth.hash_password("password1"),
                     "created_at": "2026-01-01T00:00:00Z"})
    mini = FastAPI()

    @mini.get("/ext/admin-thing")
    def _thing(_a=Depends(require_platform_admin)):
        return {"ok": True}

    rec = users.get_user("admin@x.com")
    c = TC(mini)
    c.cookies.set(auth.COOKIE_NAME, auth.make_token(rec, mfa=False))
    r = c.get("/ext/admin-thing")
    assert r.status_code == 403 and r.headers["x-adpilot-code"] == "mfa_required"
    c.cookies.set(auth.COOKIE_NAME, auth.make_token(rec, mfa=True))
    assert c.get("/ext/admin-thing").status_code == 200
    monkeypatch.setenv("ADPILOT_REQUIRE_ADMIN_MFA", "0")
    c.cookies.set(auth.COOKIE_NAME, auth.make_token(rec, mfa=False))
    assert c.get("/ext/admin-thing").status_code == 200


# --------------------------------------------------------------------------- #
# consent
# --------------------------------------------------------------------------- #
def test_consent_required_at_signup(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_REQUIRE_CONSENT="1")
    first = _client(app)
    assert first.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    c = _client(app)
    r = c.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    assert r.status_code == 400 and r.headers["x-adpilot-code"] == "consent_required"
    assert c.post("/auth/consent", json={"accept": True}).json()["accepted"] is True
    r = c.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    assert r.status_code == 200
    from adpilot import consent

    rec = consent.get(r.json()["id"])
    assert rec["terms"] == consent.versions()["terms"] and rec["via"] == "cookie"
    d = _client(app)
    r = d.post("/auth/signup", json={"email": "d@x.com", "password": "password1", "accept_terms": True})
    assert r.status_code == 200 and consent.get(r.json()["id"])["via"] == "body"


def test_consent_cookie_is_signed_and_versioned(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import consent

    ck = consent.make_cookie()
    assert consent.read_cookie(ck)["via"] == "cookie"
    # a wrong signature of the right length: never the real one, whatever its last characters
    body64, sig64 = ck.rsplit(".", 1)
    wrong = "".join("A" if c != "A" else "B" for c in sig64)
    assert consent.read_cookie(body64 + "." + wrong) is None
    monkeypatch.setenv("ADPILOT_TERMS_VERSION", "2027-01-01")
    assert consent.read_cookie(ck) is None
