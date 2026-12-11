"""Checkout-only plan/credit changes, the active-subscription gate, the admin hold,
and store errors that must never look like "no account"."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit._hits.clear()
    from adpilot.api.app import app

    return app


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Nothing in this module may open a real connection (TestClient doesn't need one)."""
    import socket

    def _refuse(*a, **k):
        raise OSError("network disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)


def _iso(dt):
    return dt.isoformat()


# --------------------------------------------------------------------------- #
# plans
# --------------------------------------------------------------------------- #
def test_purchasable_plans_exclude_owner_and_trial():
    from adpilot import billing

    assert "owner" not in billing.PURCHASABLE_PLANS and "trial" not in billing.PURCHASABLE_PLANS
    assert set(billing.PURCHASABLE_PLANS) <= set(billing.PLANS)
    assert not billing.is_purchasable("owner")


def test_plans_endpoint_marks_purchasable(monkeypatch, tmp_path):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    plans = {p["plan"]: p for p in c.get("/plans").json()["plans"]}
    assert "owner" not in plans
    assert plans["free"]["purchasable"] is False and plans["agency"]["purchasable"] is True


def test_customer_cannot_take_the_owner_plan(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    r = cust.post("/account/plan", json={"plan": "owner"})
    assert r.status_code == 402 and r.json()["checkout"] is True
    assert cust.post("/account/topup", json={"credits": 10**9}).status_code == 402
    a = cust.get("/account").json()
    assert a["plan"] == "free" and a["credits"]["unlimited"] is False and a["credits"]["purchased"] == 0


# --------------------------------------------------------------------------- #
# assert_active
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("status", ["active", "trialing", "trial"])
def test_active_statuses_pass(status):
    from adpilot import accounts

    accounts.assert_active({"status": status})


@pytest.mark.parametrize("status", ["canceled", "blocked", "incomplete", "", None])
def test_inactive_statuses_refused(status):
    from adpilot import accounts

    with pytest.raises(accounts.AccountInactive) as e:
        accounts.assert_active({"status": status})
    assert e.value.status_code == 402


def test_past_due_grace(monkeypatch):
    from adpilot import accounts

    monkeypatch.setenv("ADPILOT_PAST_DUE_GRACE_DAYS", "7")
    now = datetime.now(timezone.utc)
    accounts.assert_active({"status": "past_due", "pastDueSince": _iso(now - timedelta(days=2))})
    with pytest.raises(accounts.AccountInactive):
        accounts.assert_active({"status": "past_due", "pastDueSince": _iso(now - timedelta(days=9))})
    with pytest.raises(accounts.AccountInactive):
        accounts.assert_active({"status": "past_due"})          # unknown start: fail closed


def test_admin_hold_refused_even_when_active():
    from adpilot import accounts

    with pytest.raises(accounts.AccountInactive) as e:
        accounts.assert_active({"status": "active", "adminHold": True})
    assert e.value.status_code == 403


def test_set_plan_never_clears_hold_or_cancel(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import accounts

    accounts.get_or_create("acme")
    accounts.set_status("acme", "blocked")
    rec = accounts.set_plan("acme", "pro")
    assert rec["adminHold"] is True
    accounts.set_status("acme", "canceled")
    rec = accounts.set_plan("acme", "growth")
    assert rec["status"] == "canceled" and rec["adminHold"] is True
    accounts.set_status("acme", "active")                     # the explicit admin lever lifts both
    rec = accounts.get_account("acme")
    assert rec["status"] == "active" and rec["adminHold"] is False


def test_trial_upgrade_moves_status_to_active(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import accounts

    assert accounts.get_or_create("t1")["status"] == "trial"
    assert accounts.set_plan("t1", "starter")["status"] == "active"


# --------------------------------------------------------------------------- #
# the gate on paid / mutating routes — two tenants
# --------------------------------------------------------------------------- #
PAID = [
    ("/generate", {"brand": "demo", "platforms": ["meta"], "n_variants": 1, "want_images": False}),
    ("/video", {"brand": "demo", "platform": "meta", "duration": 15}),
    ("/autopilot/launch", {"brand": "demo"}),
    ("/publish", {"platform": "meta", "text": "hi"}),
    ("/brands/extract", {"url": "http://127.0.0.1/"}),
    ("/brands/extract-business", {"url": "http://127.0.0.1/"}),
    ("/brands/demo/map", {}),
]


def _tenants(app):
    admin, acme, globex = TestClient(app), TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    acme_id = acme.post("/auth/signup", json={"email": "a@acme.com", "password": "password1"}).json()["accountId"]
    globex.post("/auth/signup", json={"email": "b@globex.com", "password": "password1"})
    return admin, acme, globex, acme_id


@pytest.mark.parametrize("path,body", PAID)
def test_held_tenant_blocked_other_tenant_not(monkeypatch, tmp_path, path, body):
    app = _fresh(monkeypatch, tmp_path)
    admin, acme, globex, acme_id = _tenants(app)
    assert admin.post(f"/admin/api/accounts/{acme_id}/status", json={"status": "blocked"}).status_code == 200
    r = acme.post(path, json=body)
    assert r.status_code == 403 and r.json()["code"] == "account_inactive"
    # the other tenant is not affected by acme's hold (it may fail for other reasons,
    # e.g. no brand, but never with the inactive-account refusal)
    r2 = globex.post(path, json=body)
    assert not (r2.status_code in (402, 403) and (r2.json() or {}).get("code") == "account_inactive")
    # reads still work while held
    assert acme.get("/brands").status_code == 200


def test_media_upload_blocked_when_canceled(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, acme, _, acme_id = _tenants(app)
    admin.post(f"/admin/api/accounts/{acme_id}/status", json={"status": "canceled"})
    r = acme.post("/media/upload", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")})
    assert r.status_code == 402 and r.json()["code"] == "account_inactive"


def test_platform_admin_is_not_gated(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, _, _, _ = _tenants(app)
    from adpilot import accounts

    admin_aid = accounts.current_account_id(admin.get("/auth/me").json())
    accounts.set_status(admin_aid, "blocked")
    r = admin.post("/brands/extract", json={"url": "not a url"})
    assert (r.json() or {}).get("code") != "account_inactive"


# --------------------------------------------------------------------------- #
# store errors are not "no account"
# --------------------------------------------------------------------------- #
class _FlakyStore:
    def __init__(self, real):
        self.real = real
        self.saved = []

    def get_subscription(self, aid):
        raise ConnectionError("store down")

    def save_subscription(self, rec):
        self.saved.append(rec)
        return rec

    def __getattr__(self, name):
        return getattr(self.real, name)


def test_read_error_never_creates_or_overwrites(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import accounts

    accounts.set_plan("acme", "pro")
    flaky = _FlakyStore(accounts._store())
    monkeypatch.setattr(accounts, "_store", lambda: flaky)
    with pytest.raises(accounts.AccountStoreError):
        accounts.get_or_create("acme")
    with pytest.raises(accounts.AccountStoreError):
        accounts.topup("acme", 5)
    with pytest.raises(accounts.AccountStoreError):
        accounts.set_plan("acme", "starter")
    assert flaky.saved == []                                   # nothing written


def test_read_error_is_503_over_http(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    c = TestClient(app)
    from adpilot import accounts

    flaky = _FlakyStore(accounts._store())
    monkeypatch.setattr(accounts, "_store", lambda: flaky)
    r = c.get("/account")
    assert r.status_code == 503 and r.json()["code"] == "store_unavailable"
    assert flaky.saved == []


def test_convex_store_always_sends_admin_hold(monkeypatch):
    from adpilot.store.convex_store import ConvexStore

    s = ConvexStore(url="https://example-123.convex.cloud")
    sent = []
    monkeypatch.setattr(s, "_mutation", lambda name, args: sent.append((name, args)))
    s.save_subscription({"accountId": "a", "plan": "pro", "status": "active", "credits": {},
                         "adminHold": False, "pastDueSince": None})
    s.save_subscription({"accountId": "a", "plan": "pro", "status": "past_due", "credits": {},
                         "adminHold": True, "pastDueSince": "2026-12-10T00:00:00+00:00"})
    assert sent[0][1]["adminHold"] is False and "pastDueSince" not in sent[0][1]
    assert sent[1][1]["adminHold"] is True and sent[1][1]["pastDueSince"].startswith("2026-12-10")
    monkeypatch.setattr(s, "_query", lambda name, args: {"accountId": "a", "plan": "pro", "status": "past_due",
                                                          "adminHold": True, "pastDueSince": "x"})
    got = s.get_subscription("a")
    assert got["adminHold"] is True and got["pastDueSince"] == "x"
