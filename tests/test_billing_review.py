"""Regression tests for the independent review of the Stripe billing track:
annual plans get a monthly allowance, event order doesn't lose a new period, an
ended subscription only downgrades when it is the current plan subscription, add-on
subscriptions stop with the plan, one open plan Checkout per account, and email
verification is only required by default when codes can actually be delivered.

Uses the recording fake Stripe client from test_stripe_billing (no network)."""
from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest

from test_stripe_billing import _customer, _event, _invoice, _link, _no_network, _post, _sub  # noqa: F401

DAY = 86400


@pytest.fixture(autouse=True)
def _one_credit_images(monkeypatch):
    """These tests spend "N credits" through N standard images; pin the image weight to
    one credit so the pricing table doesn't rewrite the period arithmetic."""
    from adpilot import entitlements as e

    monkeypatch.setitem(e.CREDIT_WEIGHTS["image"], "standard", 1)


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def test_annual_plan_allowance_resets_every_month(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    start = int(time.time()) - 2 * DAY
    end = start + 365 * DAY
    sub = _sub("sub_y", "active", "price_creator_y", "adpilot_plan_creator_annual", 28800, interval="year",
               start=start, end=end, aid=aid)
    assert _post(cust, _event("customer.subscription.created", sub)).status_code == 200
    inv = _invoice("in_y", "sub_y", "price_creator_y", start=start, end=end, total=28800)
    assert _post(cust, _event("invoice.paid", inv)).json()["status"] == "done"
    snap = entitlements.snapshot(aid)
    assert snap["plan"] == "creator" and snap["credits"]["includedRemaining"] == 150
    # the allowance window is one month, not the whole paid year
    assert 27 * DAY <= _ts(snap["periodEnd"]) - start <= 31 * DAY
    entitlements.commit(entitlements.reserve(aid, "image", 100))
    assert entitlements.snapshot(aid)["credits"]["includedRemaining"] == 50


def test_annual_plan_rolls_into_the_next_month(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    start = int(time.time()) - 45 * DAY          # paid 45 days ago: we're in month two
    end = start + 365 * DAY
    assert _post(cust, _event("invoice.paid", _invoice("in_y2", "sub_y2", "price_business_y", start=start, end=end,
                                                        total=78000))).status_code == 200
    entitlements.grant(aid, "credits", 100, ref="pack-roll")
    snap = entitlements.snapshot(aid)               # the read rolls the window
    assert snap["plan"] == "business" and snap["credits"]["includedRemaining"] == 500
    assert snap["credits"]["purchasedRemaining"] == 100
    ps = _ts(snap["periodStart"])
    assert start + 27 * DAY <= ps <= start + 31 * DAY and _ts(snap["periodEnd"]) > time.time()
    # spending inside the window isn't reset again by later reads (idempotent per window)
    entitlements.commit(entitlements.reserve(aid, "image", 20))
    assert entitlements.snapshot(aid)["credits"]["includedRemaining"] == 480
    assert entitlements.snapshot(aid)["publishes"]["includedRemaining"] == 120
    rolls = [e for e in entitlements.ledger(aid) if e.get("actor") == "annual"]
    assert len(rolls) == 1


def test_monthly_plan_is_not_rolled(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    start = int(time.time()) - 45 * DAY
    assert _post(cust, _event("invoice.paid", _invoice("in_m", "sub_m", "price_creator_m", start=start,
                                                        end=start + 31 * DAY))).status_code == 200
    entitlements.commit(entitlements.reserve(aid, "image", 30))
    # a monthly period is renewed by Stripe's next invoice.paid, never by a read
    assert entitlements.snapshot(aid)["credits"]["includedRemaining"] == 120


def test_admin_downgrade_of_an_annual_account_is_not_undone_by_a_roll(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    start = int(time.time()) - 45 * DAY
    assert _post(cust, _event("invoice.paid", _invoice("in_d", "sub_d", "price_agency_y", start=start,
                                                        end=start + 365 * DAY))).status_code == 200
    entitlements.change_plan(aid, "free", actor="test")
    assert entitlements.plan_of(aid) == "free"
    assert entitlements.snapshot(aid)["plan"] == "free"


def test_new_period_is_granted_when_the_subscription_event_arrives_first(monkeypatch, tmp_path):
    """Monthly Creator -> annual Business resets the billing cycle. Stripe usually sends
    customer.subscription.updated before invoice.paid; the new period must still start."""
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    t0 = int(time.time()) - 10 * DAY
    assert _post(cust, _event("customer.subscription.created",
                              _sub("sub_c", "active", "price_creator_m", "adpilot_plan_creator_monthly", 2900,
                                   start=t0, aid=aid))).status_code == 200
    assert _post(cust, _event("invoice.paid", _invoice("in_c1", "sub_c", "price_creator_m", start=t0))).status_code == 200
    entitlements.commit(entitlements.reserve(aid, "image", 100))
    t1 = int(time.time()) - 60
    up = _sub("sub_c", "active", "price_business_y", "adpilot_plan_business_annual", 78000, interval="year",
              start=t1, end=t1 + 365 * DAY, aid=aid)
    assert _post(cust, _event("customer.subscription.updated", up)).status_code == 200
    inv = _invoice("in_c2", "sub_c", "price_business_y", reason="subscription_update", start=t1,
                   end=t1 + 365 * DAY, total=78000)
    r = _post(cust, _event("invoice.paid", inv))
    assert r.status_code == 200 and r.json()["status"] == "done"
    snap = entitlements.snapshot(aid)
    assert snap["plan"] == "business" and snap["credits"]["includedRemaining"] == 500


def test_an_expired_checkout_subscription_never_downgrades_the_account(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "agency"}).status_code == 200
    now = int(time.time())
    inc = _sub("sub_i", "incomplete", "price_creator_m", "adpilot_plan_creator_monthly", 2900, aid=aid)
    assert _post(cust, _event("customer.subscription.created", inc, created=now)).status_code == 200
    gone = _sub("sub_i", "incomplete_expired", "price_creator_m", "adpilot_plan_creator_monthly", 2900, aid=aid)
    assert _post(cust, _event("customer.subscription.updated", gone, created=now + 1)).status_code == 200
    assert entitlements.plan_of(aid) == "agency"


def test_a_second_live_plan_subscription_takes_over_when_one_ends(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements
    from adpilot.payments import stripe_billing as sb

    now = int(time.time())
    a = _sub("sub_a", "active", "price_creator_m", "adpilot_plan_creator_monthly", 2900, aid=aid)
    assert _post(cust, _event("customer.subscription.created", a, created=now)).status_code == 200
    assert _post(cust, _event("invoice.paid", _invoice("in_a", "sub_a", "price_creator_m"))).status_code == 200
    b = _sub("sub_b2", "active", "price_business_m", "adpilot_plan_business_monthly", 7900, aid=aid)
    assert _post(cust, _event("customer.subscription.created", b, created=now + 1)).status_code == 200
    gone = _sub("sub_b2", "canceled", "price_business_m", "adpilot_plan_business_monthly", 7900, aid=aid)
    assert _post(cust, _event("customer.subscription.deleted", gone, created=now + 2)).status_code == 200
    assert entitlements.plan_of(aid) == "creator"
    assert sb.billing_record(aid)["planSubscriptionId"] == "sub_a"


def test_add_on_subscriptions_are_cancelled_when_the_plan_ends(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    now = int(time.time())
    plan = _sub("sub_p", "active", "price_business_m", "adpilot_plan_business_monthly", 7900, aid=aid)
    assert _post(cust, _event("customer.subscription.created", plan, created=now)).status_code == 200
    seat = _sub("sub_seat2", "active", "price_extra_seat", "adpilot_addon_extra_seat", 1000, qty=2, aid=aid)
    assert _post(cust, _event("customer.subscription.created", seat, created=now + 1)).status_code == 200
    gone = _sub("sub_p", "canceled", "price_business_m", "adpilot_plan_business_monthly", 7900, aid=aid)
    r = _post(cust, _event("customer.subscription.deleted", gone, created=now + 2))
    assert r.status_code == 200 and entitlements.plan_of(aid) == "free"
    assert [c[1] for c in fake.named("subscriptions.cancel")] == [{"prorate": False}]
    assert fake.calls[-1][0] == "subscriptions.cancel"
    # Stripe then confirms the add-on cancellation; the extra seats go away
    sg = _sub("sub_seat2", "canceled", "price_extra_seat", "adpilot_addon_extra_seat", 1000, qty=2, aid=aid)
    assert _post(cust, _event("customer.subscription.deleted", sg, created=now + 3)).status_code == 200
    assert cust.get("/billing/summary").json()["addons"] == {}


def test_only_one_plan_checkout_is_open_per_account(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    r1 = cust.post("/billing/checkout", json={"plan": "creator", "interval": "month"})
    r2 = cust.post("/billing/checkout", json={"plan": "business", "interval": "year"})
    assert r1.status_code == 200 and r2.status_code == 200 and r1.json()["id"] != r2.json()["id"]
    assert [c for c in fake.calls if c[0] == "checkout.expire"] == [("checkout.expire", {}, {})]
    # a pack checkout never expires the open plan checkout
    assert cust.post("/billing/checkout", json={"pack": 100}).status_code == 200
    assert len(fake.named("checkout.expire")) == 1


def test_email_verification_default_needs_an_email_provider(monkeypatch, tmp_path):
    from adpilot import auth, email_verify

    for k in ("ADPILOT_REQUIRE_EMAIL_VERIFICATION", "RESEND_API_KEY", "SMTP_HOST"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(auth, "is_production", lambda: True)
    assert email_verify.required() is False          # no code could ever arrive
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy")
    assert email_verify.required() is True
    monkeypatch.delenv("RESEND_API_KEY")
    monkeypatch.setenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", "1")
    assert email_verify.required() is True           # explicit opt-in still wins
    monkeypatch.setattr(auth, "is_production", lambda: False)
    monkeypatch.delenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    assert email_verify.required() is False          # development: off unless asked


@pytest.mark.parametrize("day,months,expect", [("2027-01-31", 1, "2027-02-28"), ("2028-01-31", 1, "2028-02-29"),
                                               ("2027-11-15", 3, "2028-02-15"), ("2027-05-31", 12, "2028-05-31")])
def test_add_months_clamps_the_day(day, months, expect):
    from adpilot import entitlements

    d = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    assert entitlements.add_months(d, months).date().isoformat() == expect


def test_concurrent_billing_record_updates_keep_every_field(monkeypatch, tmp_path):
    """checkout.session.completed, customer.subscription.created and invoice.paid
    arrive together; their billing-record writes must not overwrite each other."""
    import threading

    _fake, _admin, _cust, aid = _customer(monkeypatch, tmp_path)
    from adpilot.payments import stripe_billing as sb

    real = sb.billing_record

    def slow(a):
        rec = real(a)
        time.sleep(0.05)                 # widen the read-modify-write window
        return rec

    monkeypatch.setattr(sb, "billing_record", slow)
    fields = [{"hadSubscription": True}, {"planSubscriptionId": "sub_z"}, {"allowancePeriodStart": "x"},
              {"customerId": "cus_z"}]
    ts = [threading.Thread(target=sb._save_billing, args=(aid,), kwargs=f) for f in fields]
    [t.start() for t in ts]
    [t.join() for t in ts]
    rec = real(aid)
    for f in fields:
        for k, v in f.items():
            assert rec.get(k) == v, k
