"""Opt-in metered overage (BIL-04): off by default, refused on Free / the house plan,
prices only from the environment, the monthly cap enforced atomically (402
overage_cap_reached), idempotent Stripe meter-event reporting from the job runner
with retries, publish overage refunded when a post doesn't go live, and tenant
isolation of the setting. Stripe is a recording fake; sockets are disabled."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BASE = "https://testserver"
ORIGIN = "https://app.example.test"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    import socket

    def _refuse(*a, **k):
        raise OSError("network disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)


class FakeStripe:
    """Records every call; ``fail_meter_events`` makes the next N meter events fail."""

    def __init__(self):
        self.calls: list[tuple[str, tuple, dict, dict]] = []
        self.fail_meter_events = 0
        self.events: dict[str, dict] = {}          # identifier -> event (Stripe dedupes on it)

        def rec(name, fn):
            def _f(*args, params=None, options=None):
                self.calls.append((name, args, params or {}, options or {}))
                return fn(*args, params or {})
            return _f

        def _meter_event(p):
            if self.fail_meter_events > 0:
                self.fail_meter_events -= 1
                raise RuntimeError("stripe is down")
            self.events.setdefault(p["identifier"], p)
            return {"object": "billing.meter_event", **p}

        n = {"si": 0}

        def _si(p):
            n["si"] += 1
            return {"id": f"si_ov{n['si']}", "price": {"id": p["price"]}}

        self.v1 = SimpleNamespace(
            prices=SimpleNamespace(list=rec("prices.list", lambda p: {"data": []})),
            invoices=SimpleNamespace(list=rec("invoices.list", lambda p: {"data": []})),
            subscription_items=SimpleNamespace(create=rec("subscription_items.create", _si)),
            subscriptions=SimpleNamespace(migrate=rec("subscriptions.migrate", lambda sid, p: {"id": sid})),
            customers=SimpleNamespace(balance_transactions=SimpleNamespace(
                create=rec("customers.balance_transactions.create",
                           lambda cid, p: {"id": "cbtxn_1", "customer": cid, **p}))),
            billing=SimpleNamespace(
                meter_events=SimpleNamespace(create=rec("meter_events.create", _meter_event)),
                meter_event_adjustments=SimpleNamespace(create=rec("meter_event_adjustments.create",
                                                                   lambda p: {"status": "pending", **p}))),
        )

    def named(self, name):
        return [c for c in self.calls if c[0] == name]


def _env(monkeypatch, tmp_path, *, prices=True):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.delenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", raising=False)
    for k in ("ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"):
        monkeypatch.delenv(k, raising=False)
    if prices:
        monkeypatch.setenv("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "0.5")
        monkeypatch.setenv("ADPILOT_OVERAGE_PUBLISH_PRICE_EUR", "2")
        monkeypatch.setenv("STRIPE_PRICE_OVERAGE_CREDIT", "price_ov_credit")
        monkeypatch.setenv("STRIPE_PRICE_OVERAGE_PUBLISH", "price_ov_publish")
    else:
        for k in ("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "ADPILOT_OVERAGE_PUBLISH_PRICE_EUR",
                  "STRIPE_PRICE_OVERAGE_CREDIT", "STRIPE_PRICE_OVERAGE_PUBLISH"):
            monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.payments import stripe_billing as sb

    users.invalidate()
    accounts.invalidate()
    sb.reset_price_cache()
    fake = FakeStripe()
    monkeypatch.setattr(sb, "_client", lambda: fake)
    return fake


def _signup(email):
    from adpilot.api.app import app

    c = TestClient(app, base_url=BASE)
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c, r.json()["accountId"]


def _subscribe(admin, aid, plan="business", *, interval="month", sid=None):
    """Put the account on a paid plan with a live Stripe plan subscription record."""
    from adpilot.payments import stripe_billing as sb
    from adpilot.store import get_store

    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": plan}).status_code == 200
    sid = sid or f"sub_{aid[:8]}"
    get_store().put_record(sb.SUBS, sid, {"status": "active", "kind": "plan", "plan": plan, "interval": interval,
                                          "items": [{"itemId": "si_plan", "priceId": f"price_{plan}"}]}, aid)
    sb._save_billing(aid, customerId=f"cus_{aid[:8]}", planSubscriptionId=sid, plan=plan)
    return sid


def _setup(monkeypatch, tmp_path, *, prices=True, plan="business", interval="month"):
    # these tests count overage in single credits ("8 credits with 5 left"); pin the
    # standard image to one credit so a pricing change doesn't rewrite the arithmetic
    from adpilot import entitlements as _e

    monkeypatch.setitem(_e.CREDIT_WEIGHTS["image"], "standard", 1)
    fake = _env(monkeypatch, tmp_path, prices=prices)
    admin, _ = _signup("admin@x.com")                 # the first sign-up is the platform admin
    owner, aid = _signup("owner@x.com")
    if plan:
        _subscribe(admin, aid, plan, interval=interval)
    return fake, admin, owner, aid


def _drain(e, aid):
    """Use up every included + purchased credit and publish of the account."""
    s = e._store()
    e._ensure(aid)
    for f in ("includedRemaining", "purchasedRemaining", "publishesIncludedRemaining", "publishesPurchasedRemaining"):
        s.set_counter(e.BAL, e.BAL_RID, f, 0, aid)


def _run_jobs(monkeypatch, at=None):
    from adpilot import jobs

    if at is not None:
        monkeypatch.setattr(jobs, "_now", lambda: at)
    return jobs.run_pending(limit=50)


# --------------------------------------------------------------------------- #
# safe by default
# --------------------------------------------------------------------------- #
def test_overage_is_off_by_default_and_running_out_still_answers_402(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    r = owner.get("/billing/overage")
    assert r.status_code == 200
    v = r.json()
    assert v["offered"] is True and v["eligible"] is True and v["enabled"] is False and v["cap_eur"] is None
    assert owner.get("/billing/summary").json()["overage"]["enabled"] is False
    from adpilot import entitlements as e

    _drain(e, aid)
    with pytest.raises(e.QuotaExceeded) as ex:
        e.reserve(aid, "image", 3)
    assert ex.value.code == "quota_exceeded"
    with pytest.raises(e.QuotaExceeded) as ex:
        e.record_publish(aid, 1, ref="post:x:1")
    assert ex.value.code == "quota_exceeded"
    assert not fake.named("meter_events.create") and not fake.named("subscription_items.create")


def test_overage_is_not_offered_without_prices_in_the_environment(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path, prices=False)
    assert owner.get("/billing/overage").json()["offered"] is False
    assert owner.get("/plans").json()["overage"] == {"available": False, "credit_price_eur": None,
                                                     "publish_price_eur": None, "cap_min_eur": 10,
                                                     "cap_max_eur": 1000}
    r = owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50})
    assert r.status_code == 409 and r.json()["code"] == "overage_unavailable"
    from adpilot import billing_overage as bo

    for bad in ("abc", "-1", "0", "1000000", "nan", "inf"):
        monkeypatch.setenv("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", bad)
        assert bo.unit_price_eur("credits") is None, bad
    monkeypatch.setenv("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "0.15")
    assert bo.unit_price_eur("credits") == 0.15 and bo.unit_price_e4("credits") == 1500


def test_free_and_house_plans_cannot_enable_overage(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path, plan=None)     # stays on Free
    r = owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50})
    assert r.status_code == 403 and r.json()["code"] == "overage_plan_ineligible"
    assert owner.get("/billing/overage").json()["eligible"] is False
    from adpilot import billing_overage as bo

    assert not bo.plan_eligible("free") and not bo.plan_eligible("owner") and not bo.plan_eligible("trial")
    assert bo.plan_eligible("creator") and bo.plan_eligible("agency_pro")
    # a setting stored while on a paid plan stops applying when the account drops to Free
    _subscribe(admin, aid, "business")
    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    from adpilot import entitlements as e

    e.change_plan(aid, "free")
    assert bo.active(aid, "credits") is None and owner.get("/billing/overage").json()["enabled"] is False


def test_cap_is_required_and_bounded(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    for body, code in (({"enabled": True}, "overage_cap_required"), ({"enabled": True, "cap_eur": ""}, "overage_cap_required"),
                       ({"enabled": True, "cap_eur": 9.99}, "overage_cap_invalid"),
                       ({"enabled": True, "cap_eur": 1000.01}, "overage_cap_invalid"),
                       ({"enabled": True, "cap_eur": "lots"}, "overage_cap_invalid"),
                       ({"enabled": True, "cap_eur": True}, "overage_cap_required"),
                       ({"enabled": "yes", "cap_eur": 50}, "overage_bad_request")):
        r = owner.put("/billing/overage", json=body)
        assert r.status_code == 400 and r.json()["code"] == code, (body, r.text)
    assert owner.get("/billing/overage").json()["enabled"] is False
    r = owner.put("/billing/overage", json={"enabled": True, "cap_eur": 25})
    assert r.status_code == 200 and r.json()["enabled"] is True and r.json()["cap_eur"] == 25
    r = owner.put("/billing/overage", json={"enabled": False})
    assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["cap_eur"] == 25


def test_only_billing_admins_change_it_and_members_can_read_it(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    for email, perms in (("m@x.com", ["tokens.add"]), ("b@x.com", ["billing.plan"])):
        r = owner.post("/account/members", json={"email": email, "password": "memberpass1", "permissions": perms})
        assert r.status_code == 200, r.text
    from adpilot.api.app import app

    m = TestClient(app, base_url=BASE)
    assert m.post("/auth/login", json={"email": "m@x.com", "password": "memberpass1"}).status_code == 200
    assert m.get("/billing/overage").status_code == 200
    r = m.put("/billing/overage", json={"enabled": True, "cap_eur": 50})
    assert r.status_code == 403 and r.json()["code"] == "no_permission"
    b = TestClient(app, base_url=BASE)
    assert b.post("/auth/login", json={"email": "b@x.com", "password": "memberpass1"}).status_code == 200
    assert b.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    anon = TestClient(app, base_url=BASE)
    assert anon.get("/billing/overage").status_code == 401


def test_one_tenant_cannot_read_or_change_anothers_overage(monkeypatch, tmp_path):
    fake, admin, owner_a, aid_a = _setup(monkeypatch, tmp_path)
    owner_b, aid_b = _signup("b-owner@x.com")
    _subscribe(admin, aid_b, "business")
    assert owner_a.put("/billing/overage", json={"enabled": True, "cap_eur": 300}).status_code == 200
    # B sees only its own (off) setting, whatever it passes
    for url in ("/billing/overage", f"/billing/overage?account={aid_a}", f"/billing/overage?account_id={aid_a}"):
        v = owner_b.get(url).json()
        assert v["enabled"] is False and v["cap_eur"] is None, url
    # B's change (even naming A) lands on B only
    r = owner_b.put("/billing/overage", json={"enabled": True, "cap_eur": 10, "account": aid_a, "accountId": aid_a})
    assert r.status_code == 200 and r.json()["cap_eur"] == 10
    assert owner_a.get("/billing/overage").json()["cap_eur"] == 300
    r = owner_b.put("/billing/overage", json={"enabled": False})
    assert owner_a.get("/billing/overage").json()["enabled"] is True
    # usage is per tenant too
    from adpilot import entitlements as e

    _drain(e, aid_a)
    e.commit(e.reserve(aid_a, "image", 4))
    assert owner_a.get("/billing/overage").json()["usage"]["credits"] == 4
    assert owner_b.get("/billing/overage").json()["usage"]["credits"] == 0


# --------------------------------------------------------------------------- #
# metering + cap
# --------------------------------------------------------------------------- #
def test_enabling_attaches_the_metered_prices_once(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    items = fake.named("subscription_items.create")
    assert sorted(c[2]["price"] for c in items) == ["price_ov_credit", "price_ov_publish"]
    for c in items:
        assert c[2]["subscription"].startswith("sub_") and c[3]["idempotency_key"].startswith("adpilot-overage-item-")
        assert "quantity" not in c[2]                  # metered items carry no quantity
    assert not fake.named("subscriptions.migrate")      # monthly plan: no billing-mode change
    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 60}).status_code == 200
    assert len(fake.named("subscription_items.create")) == 2      # not added twice


def test_annual_subscriptions_move_to_flexible_billing_first(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path, interval="year")
    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    mig = fake.named("subscriptions.migrate")
    assert len(mig) == 1 and mig[0][2] == {"billing_mode": {"type": "flexible"}}
    names = [c[0] for c in fake.calls]
    assert names.index("subscriptions.migrate") < names.index("subscription_items.create")


def test_enabling_needs_a_subscription_and_a_stripe_failure_changes_nothing(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path, plan=None)
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    r = owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50})
    assert r.status_code == 409 and r.json()["code"] == "overage_needs_subscription"
    _subscribe(admin, aid, "business")

    def boom(*a, **k):
        raise RuntimeError("down")

    fake.v1.subscription_items.create = boom
    r = owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50})
    assert r.status_code == 502 and r.json()["code"] == "payments_provider_error"
    assert owner.get("/billing/overage").json()["enabled"] is False


def test_credits_beyond_the_allowance_become_overage_until_the_cap(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    s = e._store()
    s.set_counter(e.BAL, e.BAL_RID, "includedRemaining", 5, aid)
    # 8 credits with 5 left: 5 from the balance, 3 as overage (0.50 EUR each)
    r1 = e.reserve(aid, "image", 8)
    assert r1.overage["units"] == 3 and sum(r1.taken.values()) == 5
    assert e._counters(aid)["includedRemaining"] == 0
    assert e._counters(aid)[e.OV_RESERVED] == 3 * 5000
    # cap 10 EUR = 20 credits of overage: 17 more fit, 18 don't
    with pytest.raises(e.OverageCapReached) as ex:
        e.reserve(aid, "image", 18)
    assert ex.value.status_code == 402 and ex.value.code == "overage_cap_reached"
    assert e._counters(aid)[e.OV_RESERVED] == 3 * 5000             # a refusal takes nothing
    r2 = e.reserve(aid, "image", 17)
    with pytest.raises(e.OverageCapReached):
        e.reserve(aid, "image", 1)
    # released work gives its overage back; committed work bills only what was made
    e.release(r2)
    e.commit(r1, used_units=6)                       # 2 unused: both refunded from the overage first
    c = e._counters(aid)
    assert c["includedRemaining"] == 0 and c["ovCredits"] == 1 and c[e.OV_SPEND] == 5000
    assert c[e.OV_RESERVED] == 5000
    v = owner.get("/billing/overage").json()
    assert v["usage"] == {"credits": 1, "publishes": 0, "cost_eur": 0.5, "reserved_eur": 0.5}
    entries = [x for x in e.ledger(aid) if x["kind"] == "overage"]
    assert len(entries) == 1 and entries[0]["units"] == 1 and entries[0]["amountE4"] == 5000
    # a new period resets the cap
    e.start_period(aid, "business", None, ref="inv_2")
    c = e._counters(aid)
    assert all(c.get(f, 0) == 0 for f in e.OV_FIELDS)


def test_overage_over_http_answers_the_distinct_code(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    e.reserve(aid, "image", 20)                      # uses the whole cap
    exc = e.http_error(e.OverageCapReached("x"))
    assert exc.status_code == 402 and exc.headers["X-AdPilot-Code"] == "overage_cap_reached"


def test_byo_and_unlimited_never_use_overage(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    e._ensure(aid)
    e._store().set_counter(e.BAL, e.BAL_RID, "byoRemaining", 0, aid)
    with pytest.raises(e.QuotaExceeded) as ex:
        e.reserve(aid, "image", 1, byo=True)
    assert ex.value.code == "quota_exceeded"


def test_overage_is_not_used_while_the_subscription_is_on_its_trial(monkeypatch, tmp_path):
    """A trial that burns past its capped allowance must not run up a metered bill."""
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e
    from adpilot.payments import stripe_billing as sb

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    sb._save_billing(aid, subscriptionStatus="trialing", trialEnd="2027-01-15T00:00:00+00:00")
    e.apply_trial_cap(aid)
    _drain(e, aid)
    with pytest.raises(e.QuotaExceeded) as ex:
        e.reserve(aid, "image", 1)
    assert ex.value.code == "quota_exceeded" and e._counters(aid).get(e.OV_RESERVED, 0) == 0
    # the first payment lifts the cap and overage works again
    sb._save_billing(aid, subscriptionStatus="active")
    e.lift_trial_cap(aid)
    _drain(e, aid)
    assert e.reserve(aid, "image", 1).overage["units"] == 1


# --------------------------------------------------------------------------- #
# reporting to Stripe
# --------------------------------------------------------------------------- #
def test_usage_is_reported_once_per_ledger_entry(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import billing_overage as bo, entitlements as e, jobs

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    _drain(e, aid)
    res = e.reserve(aid, "image", 4)
    e.commit(res)
    e.commit(res)                                     # a repeated commit bills nothing more
    entry = next(x for x in e.ledger(aid) if x["kind"] == "overage")
    assert not fake.named("meter_events.create")      # reporting happens in the job runner
    out = _run_jobs(monkeypatch)
    assert out["succeeded"] >= 1
    ev = fake.named("meter_events.create")
    assert len(ev) == 1
    p, opts = ev[0][2], ev[0][3]
    ident = bo.event_identifier(aid, entry["id"])
    assert p["event_name"] == "adpilot_overage_credits" and p["identifier"] == ident
    assert p["payload"] == {"stripe_customer_id": f"cus_{aid[:8]}", "value": "4"}
    assert isinstance(p["timestamp"], int) and opts["idempotency_key"] == ident
    # the same entry is never reported twice: queueing again returns the same job,
    # and a re-run of the handler sees reportedAt
    again = jobs.enqueue(bo.JOB_REPORT, {"ledger": entry["id"]}, aid, idempotency_key=f"report:{entry['id']}")
    assert again["status"] == "succeeded"
    ctx = jobs.JobContext(id="x", kind=bo.JOB_REPORT, account_id=aid, payload={"ledger": entry["id"]}, attempt=1)
    assert bo._report_job(ctx)["skipped"] == "already reported"
    assert len(fake.named("meter_events.create")) == 1
    rec = e._store().get_record(e.LEDGER, entry["id"], aid)
    assert rec["reportedAt"] and rec["identifier"] == ident
    # another tenant's job cannot reach this entry
    other_owner, other = _signup("o2@x.com")
    ctx = jobs.JobContext(id="y", kind=bo.JOB_REPORT, account_id=other, payload={"ledger": entry["id"]}, attempt=1)
    assert bo._report_job(ctx)["skipped"] == "no such overage entry"


def test_a_stripe_outage_is_retried_and_never_blocks_the_work(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e, jobs

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 50}).status_code == 200
    _drain(e, aid)
    fake.fail_meter_events = 2
    e.commit(e.reserve(aid, "image", 2))              # the work itself is unaffected
    now = time.time()
    out = _run_jobs(monkeypatch, now)
    assert out["retried"] == 1 and not fake.events
    job = next(j for j in e._store().list_all_records(jobs.COLLECTION, limit=50) if j["kind"] == "billing.overage_report")
    assert job["status"] == "queued" and job["error"] == jobs.RETRY_MESSAGE and job["maxAttempts"] == 10
    assert _run_jobs(monkeypatch, now + 5)["ran"] == 0                 # backing off
    out = _run_jobs(monkeypatch, now + 31)
    assert out["retried"] == 1 and not fake.events
    out = _run_jobs(monkeypatch, now + 200)
    assert out["succeeded"] == 1 and len(fake.events) == 1
    idents = {c[2]["identifier"] for c in fake.named("meter_events.create")}
    assert len(fake.named("meter_events.create")) == 3 and len(idents) == 1   # every retry, the same identifier


def test_publish_overage_is_billed_when_live_and_refunded_when_not(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import billing_overage as bo, entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    # a hold for a new post fits under the cap (2 EUR per publish: 5 of them)
    g = e.hold_publishes(aid, 5)
    assert g["n"] == 5
    with pytest.raises(e.OverageCapReached) as ex:
        e.hold_publishes(aid, 1)
    assert ex.value.code == "overage_cap_reached"
    e.give_back_holds(aid, g["window"], 5)
    taken = e.record_publish(aid, 1, ref="post:p1:1")
    assert taken["overage"]["units"] == 1 and taken["overageEntry"]
    assert e._counters(aid)["ovPublishes"] == 1
    # the post failed right after: refunded, and its report (still settling) sends nothing
    e.refund_publish(aid, taken, ref="post:p1:1")
    e.refund_publish(aid, taken, ref="post:p1:1")      # twice: given back once
    c = e._counters(aid)
    assert c["ovPublishes"] == 0 and c[e.OV_SPEND] == 0 and c[e.OV_RESERVED] == 0 and c["publishesUsed"] == 0
    _run_jobs(monkeypatch, time.time() + bo.PUBLISH_SETTLE_S + 5)
    assert not fake.named("meter_events.create")
    from adpilot import jobs

    monkeypatch.setattr(jobs, "_now", time.time)       # back to the real clock
    # a post that went live is reported after the settle delay
    t2 = e.record_publish(aid, 1, ref="post:p2:1")
    assert _run_jobs(monkeypatch, time.time() + 5)["ran"] == 0
    _run_jobs(monkeypatch, time.time() + bo.PUBLISH_SETTLE_S + 5)
    ev = fake.named("meter_events.create")
    assert len(ev) == 1 and ev[0][2]["event_name"] == "adpilot_overage_publishes" and ev[0][2]["payload"]["value"] == "1"
    # cancelled later (a Facebook-scheduled post): the reported event is cancelled in Stripe
    e.refund_publish(aid, t2, ref="post:p2:cancel")
    _run_jobs(monkeypatch, time.time() + bo.PUBLISH_SETTLE_S + 10)
    adj = fake.named("meter_event_adjustments.create")
    assert len(adj) == 1 and adj[0][2]["type"] == "cancel"
    assert adj[0][2]["cancel"]["identifier"] == ev[0][2]["identifier"]


def test_the_cap_holds_under_concurrent_reservations(monkeypatch, tmp_path):
    import threading

    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    ok, refused = [], []

    def one():
        try:
            ok.append(e.reserve(aid, "image", 3))
        except e.OverageCapReached:
            refused.append(1)

    th = [threading.Thread(target=one) for _ in range(12)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    assert len(ok) == 6 and len(refused) == 6          # 20 credits of cap: 6 x 3 fit, never 7
    assert e._counters(aid)[e.OV_RESERVED] == 18 * 5000


# --------------------------------------------------------------------------- #
# Stripe data + catalogue
# --------------------------------------------------------------------------- #
def test_metered_items_add_nothing_to_mrr():
    from adpilot.payments import stripe_billing as sb

    sub = {"items": {"data": [{"id": "si_1", "quantity": 1, "price": {
        "id": "price_ov_credit", "unit_amount": 50, "currency": "eur",
        "recurring": {"interval": "month", "usage_type": "metered"}}}]}}
    it = sb._sub_items(sub, "acct")[0]
    assert it["unitAmount"] == 0 and it["metered"] is True


def test_plans_catalogue_shows_overage_prices(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot.api.app import app

    ov = TestClient(app).get("/plans").json()["overage"]
    assert ov == {"available": True, "credit_price_eur": 0.5, "publish_price_eur": 2.0,
                  "cap_min_eur": 10, "cap_max_eur": 1000}


def test_a_facebook_post_handed_over_early_is_billed_only_once_live(monkeypatch, tmp_path):
    """Regression: a Facebook-scheduled post took its overage publish at the handoff
    and reported it to Stripe 15 minutes later, days before it went live; cancelling
    it then could only rely on a meter event cancel, which Stripe refuses after 24 h."""
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import billing_overage as bo, entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    now = time.time()
    live = datetime.fromtimestamp(now + 5 * 86400, timezone.utc).replace(microsecond=0)
    taken = e.record_publish(aid, 1, ref="post:fb1:1", live_at=live.isoformat())
    assert taken["overage"]["units"] == 1
    _run_jobs(monkeypatch, now + bo.PUBLISH_SETTLE_S + 60)
    _run_jobs(monkeypatch, now + 2 * 86400)
    assert not fake.named("meter_events.create")              # not live yet: nothing billed
    # cancelled on day 3, before it went live: nothing is ever billed or adjusted
    e.refund_publish(aid, taken, ref="post:fb1:cancel")
    for at in (now + 3 * 86400, now + 6 * 86400, now + 7 * 86400):
        _run_jobs(monkeypatch, at)
    assert not fake.named("meter_events.create")
    assert not fake.named("meter_event_adjustments.create")
    assert not fake.named("customers.balance_transactions.create")
    # another one that does go live is reported after it, with its go-live time
    from adpilot import jobs

    monkeypatch.setattr(jobs, "_now", time.time)              # back to the real clock
    t2 = e.record_publish(aid, 1, ref="post:fb2:1", live_at=live.isoformat())
    _run_jobs(monkeypatch, now + 4 * 86400)
    assert not fake.named("meter_events.create")
    _run_jobs(monkeypatch, now + 5 * 86400 + bo.PUBLISH_SETTLE_S + 60)
    ev = fake.named("meter_events.create")
    assert len(ev) == 1 and ev[0][2]["timestamp"] == int(live.timestamp())
    assert t2["overageEntry"]


def test_a_refund_after_the_cancel_window_credits_the_customer(monkeypatch, tmp_path):
    """A reported entry refunded more than a day after the report cannot be cancelled
    in Stripe any more: the customer's balance is credited its amount instead."""
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import billing_overage as bo, entitlements as e

    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    _drain(e, aid)
    now = time.time()
    taken = e.record_publish(aid, 1, ref="post:p9:1")
    _run_jobs(monkeypatch, now + bo.PUBLISH_SETTLE_S + 5)
    assert len(fake.named("meter_events.create")) == 1
    e.refund_publish(aid, taken, ref="post:p9:cancel")
    _run_jobs(monkeypatch, now + bo.PUBLISH_SETTLE_S + 25 * 3600)
    assert not fake.named("meter_event_adjustments.create")
    cr = fake.named("customers.balance_transactions.create")
    assert len(cr) == 1
    args, params, opts = cr[0][1], cr[0][2], cr[0][3]
    assert args == (f"cus_{aid[:8]}",) and params["amount"] == -200 and params["currency"] == "eur"
    assert opts["idempotency_key"].startswith("credit-")
    rec = e._store().get_record(e.LEDGER, taken["overageEntry"], aid)
    assert rec["creditedAt"] and rec["creditId"] == "cbtxn_1"
    # a re-run never credits twice
    from adpilot import jobs

    ctx = jobs.JobContext(id="z", kind=bo.JOB_CANCEL, account_id=aid, payload={"ledger": taken["overageEntry"]},
                          attempt=1)
    assert bo._cancel_job(ctx)["skipped"] == "already undone"
    assert len(fake.named("customers.balance_transactions.create")) == 1


def test_publish_all_says_the_overage_cap_stopped_the_rest(monkeypatch, tmp_path):
    """Regression (browser e2e): with overage on, "Publish all" scheduled what the cap
    covered and reported the rest as "did not fit your plan's publishing limit"; the
    summary now says which limit stopped them (``limited_by``)."""
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path)
    from adpilot import entitlements as e
    from adpilot.publish import connections, scheduler

    monkeypatch.setattr(scheduler, "process_post", lambda rec, *a, **k: rec)
    connections.save_connection({"platform": "meta", "token": "PT", "target": "111", "name": "Page"}, aid)
    connections.invalidate()
    assert owner.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example.com"}).status_code == 200
    variants = [{"platform": "meta", "caption": f"post {i}", "media": []} for i in range(7)]
    _drain(e, aid)
    # overage off: the plan's allowance is what stops them (402: nothing at all is left)
    r = owner.post("/publish/all", json={"brand": "acme", "timezone": "UTC", "variants": variants[:1]})
    assert r.status_code == 402
    # on, with a 10 EUR cap at 2 EUR a publish: 5 go, 2 are stopped by the cap
    assert owner.put("/billing/overage", json={"enabled": True, "cap_eur": 10}).status_code == 200
    r = owner.post("/publish/all", json={"brand": "acme", "timezone": "UTC", "variants": variants})
    assert r.status_code == 200, r.text
    sm = r.json()["summary"]
    assert sm["count"] == 5 and sm["limited_by_quota"] == 2 and sm["limited_by"] == "overage_cap"


def test_publish_all_limited_by_the_plan_says_so(monkeypatch, tmp_path):
    fake, admin, owner, aid = _setup(monkeypatch, tmp_path, plan=None)            # Free: 3 publishes
    from adpilot.publish import connections, scheduler

    monkeypatch.setattr(scheduler, "process_post", lambda rec, *a, **k: rec)
    connections.save_connection({"platform": "meta", "token": "PT", "target": "111", "name": "Page"}, aid)
    connections.invalidate()
    assert owner.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example.com"}).status_code == 200
    r = owner.post("/publish/all", json={"brand": "acme", "timezone": "UTC", "variants": [
        {"platform": "meta", "caption": f"post {i}", "media": []} for i in range(4)]})
    assert r.status_code == 200, r.text
    sm = r.json()["summary"]
    assert sm["count"] == 3 and sm["limited_by_quota"] == 1 and sm["limited_by"] == "plan"
    full = owner.post("/publish/all", json={"brand": "acme", "timezone": "UTC", "variants": [
        {"platform": "meta", "caption": "one", "media": []}]})
    assert full.status_code == 402
