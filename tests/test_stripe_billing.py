"""Stripe billing: checkout / portal parameters, webhook signature verification with a
real HMAC, idempotency, every lifecycle event, refunds and disputes, MRR from Stripe
data, the public pricing catalogue and email verification for the Free plan.

The Stripe SDK client is replaced by a recording fake: no request leaves the process
(sockets are disabled too)."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

WHSEC = "whsec_test_signing_secret"
ORIGIN = "https://app.example.test"
BASE = "https://testserver"     # ADPILOT_PUBLIC_ORIGIN is https -> Secure session cookies


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    import socket

    def _refuse(*a, **k):
        raise OSError("network disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)


# --------------------------------------------------------------------------- #
# fake Stripe client
# --------------------------------------------------------------------------- #
class FakeStripe:
    def __init__(self):
        self.calls: list[tuple[str, dict, dict]] = []
        self.invoices_data: list[dict] = []
        self.prices_by_lookup: dict = {}
        n = {"cus": 0, "cs": 0, "bps": 0}

        def rec(name, fn):
            def _f(*args, params=None, options=None):
                self.calls.append((name, params or {}, options or {}))
                return fn(*args, params or {})
            return _f

        def _cus(p):
            n["cus"] += 1
            return {"id": f"cus_test{n['cus']}", "metadata": p.get("metadata")}

        def _cs(p):
            n["cs"] += 1
            return {"id": f"cs_test_{n['cs']}", "url": f"https://checkout.stripe.com/c/pay/cs_test_{n['cs']}"}

        def _bps(p):
            n["bps"] += 1
            return {"id": f"bps_{n['bps']}", "url": f"https://billing.stripe.com/p/session/bps_{n['bps']}"}

        def _prices(p):
            lk = (p.get("lookup_keys") or [None])[0]
            pid = self.prices_by_lookup.get(lk)
            return {"object": "list", "data": [{"id": pid, "lookup_key": lk}] if pid else []}

        self.v1 = SimpleNamespace(
            customers=SimpleNamespace(create=rec("customers.create", _cus)),
            checkout=SimpleNamespace(sessions=SimpleNamespace(
                create=rec("checkout.create", _cs),
                expire=rec("checkout.expire", lambda sid, p: {"id": sid, "status": "expired"}))),
            billing_portal=SimpleNamespace(sessions=SimpleNamespace(create=rec("portal.create", _bps))),
            prices=SimpleNamespace(list=rec("prices.list", _prices),
                                   retrieve=rec("prices.retrieve", lambda pid, p: {"id": pid, "lookup_key": None})),
            invoices=SimpleNamespace(list=rec("invoices.list", lambda p: {"data": self.invoices_data})),
            subscriptions=SimpleNamespace(cancel=rec("subscriptions.cancel", lambda sid, p: {"id": sid, "status": "canceled"})),
            charges=SimpleNamespace(retrieve=rec("charges.retrieve", lambda cid, p: {"id": cid})),
        )

    def named(self, name):
        return [c for c in self.calls if c[0] == name]


PRICES = {
    "STRIPE_PRICE_CREATOR_MONTHLY": "price_creator_m", "STRIPE_PRICE_CREATOR_ANNUAL": "price_creator_y",
    "STRIPE_PRICE_BUSINESS_MONTHLY": "price_business_m", "STRIPE_PRICE_BUSINESS_ANNUAL": "price_business_y",
    "STRIPE_PRICE_AGENCY_MONTHLY": "price_agency_m", "STRIPE_PRICE_AGENCY_ANNUAL": "price_agency_y",
    "STRIPE_PRICE_AGENCY_PRO_MONTHLY": "price_agency_pro_m", "STRIPE_PRICE_AGENCY_PRO_ANNUAL": "price_agency_pro_y",
    "STRIPE_PRICE_PACK_100": "price_pack_100", "STRIPE_PRICE_PACK_500": "price_pack_500",
    "STRIPE_PRICE_PACK_2000": "price_pack_2000", "STRIPE_PRICE_PUBLISHES_100": "price_pub_100",
    "STRIPE_PRICE_EXTRA_BRAND": "price_extra_brand", "STRIPE_PRICE_EXTRA_SEAT": "price_extra_seat",
}


def _env(monkeypatch, tmp_path, *, prices=True, stripe=True):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", raising=False)
    monkeypatch.delenv("STRIPE_TRIAL_DAYS", raising=False)
    monkeypatch.delenv("STRIPE_REQUIRE_TOS", raising=False)
    monkeypatch.delenv("STRIPE_PORTAL_CONFIGURATION", raising=False)
    if stripe:
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", WHSEC)
    else:
        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
    for k, v in PRICES.items():
        if prices:
            monkeypatch.setenv(k, v)
        else:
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


def _customer(monkeypatch, tmp_path, **kw):
    fake = _env(monkeypatch, tmp_path, **kw)
    from adpilot.api.app import app

    admin, cust = TestClient(app, base_url=BASE), TestClient(app, base_url=BASE)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    r = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    return fake, admin, cust, r.json()["accountId"]


def _sign(payload: str, secret: str = WHSEC, ts: int | None = None) -> str:
    ts = int(time.time()) if ts is None else ts
    mac = hmac.new(secret.encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


_EVT = {"n": 0}


def _event(etype: str, obj: dict, *, created: int | None = None, eid: str | None = None) -> dict:
    _EVT["n"] += 1
    return {"id": eid or f"evt_test_{_EVT['n']}_{int(time.time() * 1000)}", "object": "event", "type": etype,
            "created": created if created is not None else int(time.time()) + _EVT["n"],
            "livemode": False, "api_version": "2026-11-18.endive", "data": {"object": obj}}


def _post(client, event: dict, secret: str = WHSEC, ts: int | None = None):
    payload = json.dumps(event)
    return client.post("/billing/webhook", content=payload,
                       headers={"stripe-signature": _sign(payload, secret, ts), "content-type": "application/json"})


def _link(aid, cus="cus_test1"):
    from adpilot.payments import stripe_billing as sb

    sb._link_customer(aid, cus)
    return cus


def _sub(sid, status, price_id, lookup_key, unit, *, interval="month", start=None, end=None, cus="cus_test1",
         aid=None, item_id=None, qty=1, cancel_at_period_end=False, trial_end=None):
    start = start or 1_800_000_000
    end = end or start + (31 if interval == "month" else 365) * 86400
    return {"id": sid, "object": "subscription", "customer": cus, "status": status,
            "cancel_at_period_end": cancel_at_period_end, "trial_end": trial_end,
            "metadata": {"accountId": aid} if aid else {},
            "items": {"object": "list", "data": [{
                "id": item_id or f"si_{sid}", "quantity": qty,
                "current_period_start": start, "current_period_end": end,
                "price": {"id": price_id, "lookup_key": lookup_key, "unit_amount": unit, "currency": "eur",
                          "recurring": {"interval": interval, "interval_count": 1}}}]}}


def _invoice(iid, sid, price_id, *, reason="subscription_create", start=1_800_000_000, end=None, cus="cus_test1",
             proration=False, total=7900):
    end = end or start + 31 * 86400
    return {"id": iid, "object": "invoice", "customer": cus, "billing_reason": reason, "total": total,
            "parent": {"type": "subscription_details", "subscription_details": {"subscription": sid, "metadata": {}}},
            "lines": {"object": "list", "data": [{
                "id": f"il_{iid}", "period": {"start": start, "end": end},
                "pricing": {"type": "price_details", "price_details": {"price": price_id, "product": "prod_x"}},
                "parent": {"type": "subscription_item_details",
                           "subscription_item_details": {"proration": proration, "subscription": sid}}}]}}


# --------------------------------------------------------------------------- #
# public pricing
# --------------------------------------------------------------------------- #
def test_plans_is_public_and_net_of_vat(monkeypatch, tmp_path):
    _fake, _admin, _cust, _aid = _customer(monkeypatch, tmp_path)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)                     # no session, and the app is no longer bootstrap-open
    assert anon.get("/account").status_code == 401
    js = anon.get("/plans").json()
    plans = {p["plan"]: p for p in js["plans"]}
    # the amounts stay NET (the Stripe unit_amount); the gross ones are display-only extras
    assert js["prices_exclude_vat"] is True and js["vat"]["country"] == "CY"
    assert plans["business"]["price_net_eur"] == 79 and plans["business"]["price_annual_month_eur"] == 65
    assert {a["addon"] for a in js["addons"]} == {"credits_100", "credits_500", "credits_2000", "publishes_100",
                                                   "extra_brand", "extra_seat"}
    assert js["trial_days"] == 14 and set(js["trial_plans"]) == {"business", "agency"}
    assert "owner" not in plans and all("margin_at_full_use" not in p for p in js["plans"])


def test_catalog_items_match_approved_pricing():
    from adpilot.payments import stripe_billing as sb

    items = sb.catalog_items()
    assert items["plan:creator:month"]["amount"] == 2900 and items["plan:creator:year"]["amount"] == 24 * 12 * 100
    assert items["plan:agency_pro:year"]["amount"] == 399 * 12 * 100
    assert items["addon:credits_2000"]["amount"] == 29900 and items["addon:extra_seat"]["recurring"] is True
    assert items["addon:credits_100"]["recurring"] is False
    assert "plan:free:month" not in items and "plan:enterprise:month" not in items and "plan:owner:month" not in items
    assert items["plan:business:month"]["lookup_key"] == "adpilot_plan_business_monthly"


# --------------------------------------------------------------------------- #
# checkout
# --------------------------------------------------------------------------- #
def test_plan_checkout_parameters(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    r = cust.post("/billing/checkout", json={"plan": "creator", "interval": "year"})
    assert r.status_code == 200, r.text
    assert r.json()["url"].startswith("https://checkout.stripe.com/") and r.json()["mode"] == "subscription"
    (_, cp, copt), = fake.named("customers.create")
    assert cp["metadata"] == {"accountId": aid} and cp["email"] == "c@x.com"
    assert copt["idempotency_key"] == f"adpilot-customer-{aid}"
    (_, p, opt), = fake.named("checkout.create")
    assert p["mode"] == "subscription" and p["customer"] == "cus_test1" and p["client_reference_id"] == aid
    assert p["line_items"] == [{"price": "price_creator_y", "quantity": 1}]
    assert p["automatic_tax"] == {"enabled": True}
    assert p["tax_id_collection"] == {"enabled": True}
    assert p["billing_address_collection"] == "required"
    assert p["customer_update"] == {"address": "auto", "name": "auto"}
    assert p["allow_promotion_codes"] is True
    assert p["success_url"].startswith(ORIGIN + "/app") and p["cancel_url"].startswith(ORIGIN + "/app")
    assert p["metadata"]["accountId"] == aid and p["subscription_data"]["metadata"]["plan"] == "creator"
    assert "trial_period_days" not in p["subscription_data"]          # Creator has no trial
    assert opt["idempotency_key"].startswith(f"adpilot-checkout-{aid}-")
    # a second purchase reuses the customer
    assert cust.post("/billing/checkout", json={"pack": 500}).status_code == 200
    assert len(fake.named("customers.create")) == 1


def test_business_checkout_has_a_one_time_card_trial(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    assert cust.post("/billing/checkout", json={"plan": "business"}).status_code == 200
    p = fake.named("checkout.create")[-1][1]
    assert p["subscription_data"]["trial_period_days"] == 14
    assert p["subscription_data"]["trial_settings"] == {"end_behavior": {"missing_payment_method": "cancel"}}
    assert p["payment_method_collection"] == "always"
    # once a checkout with a trial completed, no second trial
    _link(aid)
    sess = {"id": "cs_test_1", "object": "checkout.session", "mode": "subscription", "customer": "cus_test1",
            "client_reference_id": aid, "metadata": {"accountId": aid, "kind": "plan", "plan": "business"}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200
    assert cust.post("/billing/checkout", json={"plan": "agency"}).status_code == 200
    assert "trial_period_days" not in fake.named("checkout.create")[-1][1]["subscription_data"]


def test_pack_checkout_is_one_time_payment_with_invoice(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    r = cust.post("/billing/checkout", json={"pack": 2000})
    assert r.status_code == 200 and r.json()["mode"] == "payment"
    p = fake.named("checkout.create")[-1][1]
    assert p["mode"] == "payment" and p["line_items"] == [{"price": "price_pack_2000", "quantity": 1}]
    assert p["invoice_creation"]["enabled"] is True and p["automatic_tax"] == {"enabled": True}
    assert p["metadata"] == {"accountId": aid, "kind": "addon", "addon": "credits_2000", "quantity": "1"}
    assert p["payment_intent_data"]["metadata"]["addon"] == "credits_2000"
    assert cust.post("/billing/checkout", json={"addon": "credits_100", "quantity": 11}).status_code == 400
    assert cust.post("/billing/checkout", json={"pack": 7}).status_code == 400


def test_checkout_refusals(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    for plan in ("enterprise", "owner", "free", "nonsense"):
        assert cust.post("/billing/checkout", json={"plan": plan}).status_code == 400, plan
    assert cust.post("/billing/checkout", json={"plan": "creator", "interval": "week"}).status_code == 400
    assert cust.post("/billing/checkout", json={}).status_code == 400
    assert cust.post("/billing/checkout", json={"plan": "creator", "pack": 100}).status_code == 400
    # recurring brand/seat add-ons need a paid plan first
    r = cust.post("/billing/checkout", json={"addon": "extra_seat", "quantity": 2})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "needs_paid_plan"
    assert not fake.named("checkout.create")


def test_checkout_unconfigured_fails_closed(monkeypatch, tmp_path):
    _fake, _admin, cust, _aid = _customer(monkeypatch, tmp_path, stripe=False)
    r = cust.post("/billing/checkout", json={"plan": "creator"})
    assert r.status_code == 503 and r.headers["X-AdPilot-Code"] == "payments_not_configured"
    r = cust.post("/account/plan", json={"plan": "creator"})
    assert r.status_code == 402 and r.json()["checkout"] is True and "url" not in r.json()
    assert cust.post("/billing/portal").status_code == 503


def test_price_found_by_lookup_key_when_env_unset(monkeypatch, tmp_path):
    fake, _admin, cust, _aid = _customer(monkeypatch, tmp_path, prices=False)
    fake.prices_by_lookup["adpilot_plan_creator_monthly"] = "price_from_lookup"
    assert cust.post("/billing/checkout", json={"plan": "creator"}).status_code == 200
    (_, lp, _), = fake.named("prices.list")
    assert lp["lookup_keys"] == ["adpilot_plan_creator_monthly"] and lp["active"] is True
    assert fake.named("checkout.create")[-1][1]["line_items"][0]["price"] == "price_from_lookup"
    # cached: a second checkout doesn't list prices again
    assert cust.post("/billing/checkout", json={"plan": "creator"}).status_code == 200
    assert len(fake.named("prices.list")) == 1
    # an item with no env var and no lookup key isn't sold
    r = cust.post("/billing/checkout", json={"plan": "agency"})
    assert r.status_code == 503


def test_legacy_plan_and_topup_routes_return_checkout_urls(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    r = cust.post("/account/plan", json={"plan": "growth"})            # old name of Business
    assert r.status_code == 200 and r.json()["checkout"] is True and r.json()["url"].startswith("https://")
    assert fake.named("checkout.create")[-1][1]["line_items"][0]["price"] == "price_business_m"
    r = cust.post("/account/topup", json={"credits": 300})              # -> smallest pack that covers it
    assert r.status_code == 200
    assert fake.named("checkout.create")[-1][1]["line_items"][0]["price"] == "price_pack_500"
    from adpilot import entitlements

    assert entitlements.plan_of(aid) == "free"                           # nothing granted
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0


def test_member_permissions_on_checkout_and_portal(monkeypatch, tmp_path):
    fake, admin, owner, aid = _customer(monkeypatch, tmp_path)
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    r = owner.post("/account/members", json={"email": "m@x.com", "password": "memberpass1",
                                             "permissions": ["tokens.add"]})
    assert r.status_code == 200, r.text
    from adpilot.api.app import app

    member = TestClient(app, base_url=BASE)
    assert member.post("/auth/login", json={"email": "m@x.com", "password": "memberpass1"}).status_code == 200
    assert member.post("/billing/checkout", json={"pack": 100}).status_code == 200      # tokens.add
    assert member.post("/billing/checkout", json={"plan": "agency"}).status_code == 403  # no billing.plan
    assert member.post("/billing/portal").status_code == 403
    s = member.get("/billing/summary")
    assert s.status_code == 200 and s.json()["invoices"] == []                         # no invoices for members
    assert not fake.named("invoices.list")


def test_existing_subscriber_switches_plan_in_the_portal(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    assert _post(cust, _event("customer.subscription.created",
                              _sub("sub_1", "active", "price_creator_m", None, 2900, aid=aid))).status_code == 200
    r = cust.post("/billing/checkout", json={"plan": "agency"})
    assert r.status_code == 200 and r.json()["mode"] == "portal"
    assert r.json()["url"].startswith("https://billing.stripe.com/")
    (_, p, _), = fake.named("portal.create")
    flow = p["flow_data"]
    assert flow["type"] == "subscription_update_confirm"
    assert flow["subscription_update_confirm"]["subscription"] == "sub_1"
    assert flow["subscription_update_confirm"]["items"] == [{"id": "si_sub_1", "price": "price_agency_m", "quantity": 1}]
    assert p["customer"] == "cus_test1" and p["return_url"].startswith(ORIGIN)
    assert not fake.named("checkout.create")                         # never a second subscription
    assert cust.post("/billing/checkout", json={"plan": "creator"}).status_code == 409   # same plan
    # the portal button
    r = cust.post("/billing/portal")
    assert r.status_code == 200 and "flow_data" not in fake.named("portal.create")[-1][1]


# --------------------------------------------------------------------------- #
# webhook: signature, idempotency
# --------------------------------------------------------------------------- #
def test_webhook_signature_is_verified_over_the_raw_body(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)                     # the webhook needs no session
    ev = _event("invoice.paid", {"id": "in_x", "customer": "cus_none"})
    payload = json.dumps(ev)
    ok = anon.post("/billing/webhook", content=payload, headers={"stripe-signature": _sign(payload)})
    assert ok.status_code == 200
    # tampered body, wrong secret, missing header, stale timestamp, junk header
    ev2 = _event("invoice.paid", {"id": "in_y"})
    p2 = json.dumps(ev2)
    assert anon.post("/billing/webhook", content=p2 + " ", headers={"stripe-signature": _sign(p2)}).status_code == 400
    assert anon.post("/billing/webhook", content=p2, headers={"stripe-signature": _sign(p2, "whsec_other")}).status_code == 400
    assert anon.post("/billing/webhook", content=p2).status_code == 400
    old = int(time.time()) - 301
    assert anon.post("/billing/webhook", content=p2, headers={"stripe-signature": _sign(p2, ts=old)}).status_code == 400
    assert anon.post("/billing/webhook", content=p2, headers={"stripe-signature": "garbage"}).status_code == 400
    # signed but not an event
    junk = json.dumps({"hello": "world"})
    assert anon.post("/billing/webhook", content=junk, headers={"stripe-signature": _sign(junk)}).status_code == 400


def test_webhook_fails_closed_without_secret(monkeypatch, tmp_path):
    _fake, _admin, cust, _aid = _customer(monkeypatch, tmp_path)
    monkeypatch.delenv("STRIPE_WEBHOOK_SECRET")
    ev = _event("invoice.paid", {"id": "in_x"})
    assert _post(cust, ev).status_code == 503


def test_webhook_is_idempotent_on_event_id(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    sess = {"id": "cs_pack_1", "object": "checkout.session", "mode": "payment", "payment_status": "paid",
            "customer": "cus_test1", "payment_intent": "pi_pack_1", "amount_total": 7500,
            "metadata": {"accountId": aid, "kind": "addon", "addon": "credits_500", "quantity": "1"}}
    ev = _event("checkout.session.completed", sess, eid="evt_once_1")
    r1, r2 = _post(cust, ev), _post(cust, ev)
    assert r1.status_code == 200 and r1.json()["status"] == "done"
    assert r2.status_code == 200 and r2.json()["duplicate"] is True
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 500
    # a different event about the same session (async success) grants nothing more
    assert _post(cust, _event("checkout.session.async_payment_succeeded", sess)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 500
    from adpilot.store import get_store
    from adpilot.store.records import PLATFORM

    assert get_store().get_record("stripe_events", "evt_once_1", PLATFORM)["status"] == "done"


def test_failed_processing_answers_500_and_can_be_retried(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements
    from adpilot.payments import stripe_billing as sb

    real = sb._HANDLERS["checkout.session.completed"]
    monkeypatch.setitem(sb._HANDLERS, "checkout.session.completed",
                        lambda e, o: (_ for _ in ()).throw(RuntimeError("boom")))
    sess = {"id": "cs_pack_2", "mode": "payment", "payment_status": "paid", "customer": "cus_test1",
            "metadata": {"accountId": aid, "addon": "credits_100", "quantity": "1"}}
    ev = _event("checkout.session.completed", sess, eid="evt_retry_1")
    assert _post(cust, ev).status_code == 500
    monkeypatch.setitem(sb._HANDLERS, "checkout.session.completed", real)
    r = _post(cust, ev)                                   # Stripe's retry
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 100


def test_a_concurrent_delivery_waits_and_a_dead_claim_is_taken_over(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements
    from adpilot.store import get_store
    from adpilot.store.records import PLATFORM

    s = get_store()
    sess = {"id": "cs_lease", "mode": "payment", "payment_status": "paid", "customer": "cus_test1",
            "metadata": {"accountId": aid, "addon": "credits_100", "quantity": "1"}}
    ev = _event("checkout.session.completed", sess, eid="evt_lease_1")
    # another worker holds a fresh claim -> 409 (Stripe retries later)
    s.add_counter("stripe_event_claims", "evt_lease_1", "n", 1, PLATFORM)
    s.put_record("stripe_events", "evt_lease_1", {"status": "processing", "startedAt": time.time()}, PLATFORM)
    assert _post(cust, ev).status_code == 409
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0
    # that worker died: after the lease the next delivery processes it, once
    s.put_record("stripe_events", "evt_lease_1", {"status": "processing", "startedAt": time.time() - 301}, PLATFORM)
    assert _post(cust, ev).json()["status"] == "done"
    assert _post(cust, ev).json()["duplicate"] is True
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 100


def test_unpaid_async_checkout_grants_nothing_until_it_succeeds(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    sess = {"id": "cs_sepa", "mode": "payment", "payment_status": "unpaid", "customer": "cus_test1",
            "payment_intent": "pi_sepa", "metadata": {"accountId": aid, "addon": "publishes_100", "quantity": "2"}}
    assert _post(cust, _event("checkout.session.completed", sess)).json()["status"] == "ignored"
    assert entitlements.snapshot(aid)["publishes"]["purchasedRemaining"] == 0
    sess["payment_status"] = "paid"
    assert _post(cust, _event("checkout.session.async_payment_succeeded", sess)).json()["status"] == "done"
    assert entitlements.snapshot(aid)["publishes"]["purchasedRemaining"] == 200


def test_events_for_unknown_accounts_are_ignored(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    from adpilot import entitlements

    # metadata naming an account that doesn't exist, the house account, or no link at all
    for meta in ({"accountId": "nope123"}, {"accountId": "default"}, {}):
        sess = {"id": "cs_x", "mode": "payment", "payment_status": "paid", "customer": "cus_unknown",
                "metadata": {**meta, "addon": "credits_2000", "quantity": "1"}}
        r = _post(cust, _event("checkout.session.completed", sess))
        assert r.status_code == 200 and r.json()["status"] == "ignored"
    assert entitlements.snapshot("default")["credits"]["purchasedRemaining"] == 0
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0


def test_customer_mapping_wins_over_metadata(monkeypatch, tmp_path):
    fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    from adpilot.api.app import app

    other = TestClient(app, base_url=BASE)
    aid2 = other.post("/auth/signup", json={"email": "o2@x.com", "password": "password1"}).json()["accountId"]
    _link(aid, "cus_a")
    from adpilot import entitlements

    sess = {"id": "cs_m", "mode": "payment", "payment_status": "paid", "customer": "cus_a",
            "metadata": {"accountId": aid2, "addon": "credits_100", "quantity": "1"}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 100
    assert entitlements.snapshot(aid2)["credits"]["purchasedRemaining"] == 0


# --------------------------------------------------------------------------- #
# subscription lifecycle
# --------------------------------------------------------------------------- #
def test_subscription_lifecycle(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import accounts, entitlements

    t0 = 1_800_000_000
    # trial starts: subscription created (trialing) + the $0 trial invoice is paid
    sub = _sub("sub_b", "trialing", "price_business_m", "adpilot_plan_business_monthly", 7900, start=t0, aid=aid,
               trial_end=t0 + 14 * 86400)
    assert _post(cust, _event("customer.subscription.created", sub)).status_code == 200
    assert accounts.get_account(aid)["status"] == "trialing"
    inv = _invoice("in_1", "sub_b", "price_business_m", start=t0, total=0)
    assert _post(cust, _event("invoice.paid", inv)).json()["status"] == "done"
    snap = entitlements.snapshot(aid)
    # the trial runs on the capped allowance (150 credits / 30 publishes), not Business's 500 / 120
    assert snap["plan"] == "business" and snap["credits"]["includedRemaining"] == 150
    assert snap["credits"]["allowance"] == 150 and snap["trial"]["capped"] is True
    assert snap["trial"]["ends_at"].startswith("2027-") and snap["trial"]["credits_cap"] == 150
    assert snap["publishes"]["includedRemaining"] == 30 and snap["byo"]["remaining"] == 1200
    assert snap["periodEnd"].startswith("2027-")
    # spend some (40 images = 120 credits), then a replayed / reordered invoice.paid for the
    # same period is a no-op
    entitlements.commit(entitlements.reserve(aid, "image", 40))
    assert _post(cust, _event("invoice.paid", inv)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["includedRemaining"] == 30
    # mid-period upgrade to Agency and the first payment (status active): the cap is lifted
    # and the counters are topped up to the full Agency allowance minus what was used
    up = _sub("sub_b", "active", "price_agency_m", "adpilot_plan_agency_monthly", 19900, start=t0, aid=aid)
    assert _post(cust, _event("customer.subscription.updated", up)).status_code == 200
    snap = entitlements.snapshot(aid)
    assert snap["plan"] == "agency" and snap["credits"]["includedRemaining"] == 1400 - 120
    assert snap["trial"] == {"capped": False} and snap["credits"]["allowance"] == 1400
    assert snap["publishes"]["includedRemaining"] == 400 and accounts.get_account(aid)["status"] == "active"
    # the proration invoice doesn't reset the period
    pr = _invoice("in_pr", "sub_b", "price_agency_m", reason="subscription_update", start=t0 + 86400, proration=True)
    assert _post(cust, _event("invoice.paid", pr)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["includedRemaining"] == 1280
    # renewal: payment fails -> past due, paid features continue within the grace period
    t1 = t0 + 31 * 86400
    assert _post(cust, _event("invoice.payment_failed",
                              _invoice("in_2", "sub_b", "price_agency_m", reason="subscription_cycle", start=t1))).status_code == 200
    acct = accounts.get_account(aid)
    assert acct["status"] == "past_due" and acct["pastDueSince"]
    entitlements.require_active(aid)                                   # inside the 7-day grace
    accounts.save_account({**acct, "pastDueSince": "2020-01-01T00:00:00+00:00"})
    with pytest.raises(entitlements.AccountNotActive):
        entitlements.require_active(aid)                               # read-only after grace
    r = cust.post("/generate", json={"brand": "x", "platforms": ["meta"], "n_variants": 1})
    assert r.status_code == 402 and r.json()["code"] == "account_inactive"
    # the retry succeeds: active again, new period, allowance reset (purchased kept)
    entitlements.grant(aid, "credits", 100, ref="pack-x")
    assert _post(cust, _event("invoice.paid",
                              _invoice("in_2", "sub_b", "price_agency_m", reason="subscription_cycle", start=t1))).status_code == 200
    acct = accounts.get_account(aid)
    assert acct["status"] == "active" and not acct.get("pastDueSince")
    snap = entitlements.snapshot(aid)
    assert snap["credits"]["includedRemaining"] == 1400 and snap["credits"]["purchasedRemaining"] == 100
    # cancel at period end is shown, then the subscription ends -> Free
    ce = _sub("sub_b", "active", "price_agency_m", None, 19900, start=t1, aid=aid, cancel_at_period_end=True)
    assert _post(cust, _event("customer.subscription.updated", ce)).status_code == 200
    s = cust.get("/billing/summary").json()
    assert s["subscription"]["cancelAtPeriodEnd"] is True and s["plan"] == "agency"
    gone = _sub("sub_b", "canceled", "price_agency_m", None, 19900, start=t1, aid=aid)
    assert _post(cust, _event("customer.subscription.deleted", gone)).status_code == 200
    snap = entitlements.snapshot(aid)
    assert snap["plan"] == "free" and accounts.get_account(aid)["status"] == "trial"
    assert snap["credits"]["includedRemaining"] <= 10 and snap["credits"]["purchasedRemaining"] == 100
    assert cust.get("/billing/summary").json()["subscription"] is None


def test_stale_subscription_events_are_ignored(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import accounts

    now = int(time.time())
    newer = _event("customer.subscription.updated", _sub("sub_s", "past_due", "price_creator_m", None, 2900, aid=aid),
                   created=now + 10)
    older = _event("customer.subscription.updated", _sub("sub_s", "active", "price_creator_m", None, 2900, aid=aid),
                   created=now)
    assert _post(cust, newer).status_code == 200
    r = _post(cust, older)                                   # delivered late: out of order
    assert r.status_code == 200 and r.json()["status"] == "ignored"
    assert accounts.get_account(aid)["status"] == "past_due"


def test_stripe_status_never_lifts_an_admin_hold(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import accounts

    assert admin.post(f"/admin/api/accounts/{aid}/status", json={"status": "blocked"}).status_code == 200
    assert _post(cust, _event("customer.subscription.created",
                              _sub("sub_h", "active", "price_creator_m", None, 2900, aid=aid))).status_code == 200
    assert accounts.get_account(aid)["adminHold"] is True


def test_recurring_addons_follow_the_subscription_quantity(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    entitlements.grant(aid, "seats", 1, kind="goodwill", ref="gw")           # admin goodwill: kept
    base = entitlements.seat_limit(aid)
    now = int(time.time())
    s2 = _sub("sub_seat", "active", "price_extra_seat", "adpilot_addon_extra_seat", 1000, qty=2, aid=aid)
    assert _post(cust, _event("customer.subscription.created", s2, created=now)).status_code == 200
    assert entitlements.seat_limit(aid) == base + 2
    s1 = _sub("sub_seat", "active", "price_extra_seat", None, 1000, qty=1, aid=aid)
    assert _post(cust, _event("customer.subscription.updated", s1, created=now + 1)).status_code == 200
    assert entitlements.seat_limit(aid) == base + 1
    d = _sub("sub_seat", "canceled", "price_extra_seat", None, 1000, qty=1, aid=aid)
    assert _post(cust, _event("customer.subscription.deleted", d, created=now + 2)).status_code == 200
    assert entitlements.seat_limit(aid) == base
    assert entitlements.plan_of(aid) == "business"                          # an add-on ending isn't a downgrade
    s = cust.get("/billing/summary").json()
    assert s["addons"] == {}


def test_refund_and_dispute_claw_back_purchases(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import accounts, entitlements

    sess = {"id": "cs_r", "mode": "payment", "payment_status": "paid", "customer": "cus_test1",
            "payment_intent": "pi_r", "amount_total": 7500,
            "metadata": {"accountId": aid, "addon": "credits_500", "quantity": "1"}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 500
    ch = {"id": "ch_r", "object": "charge", "customer": "cus_test1", "payment_intent": "pi_r",
          "amount": 7500, "amount_refunded": 3750}
    assert _post(cust, _event("charge.refunded", ch)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 250
    # the same refund amount again changes nothing; a full refund takes the rest
    assert _post(cust, _event("charge.refunded", ch)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 250
    entitlements.commit(entitlements.reserve(aid, "image", 70))             # 210 credits: free 10 + 200 purchased spent
    ch["amount_refunded"] = 7500
    assert _post(cust, _event("charge.refunded", ch)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0  # what was spent can't come back
    led = [e for e in entitlements.ledger(aid) if e.get("kind") == "chargeback"]
    assert sum(e["delta"] for e in led) == -300
    # a dispute on another purchase: clawed back and the account goes on hold
    sess2 = {**sess, "id": "cs_d", "payment_intent": "pi_d"}
    assert _post(cust, _event("checkout.session.completed", sess2)).status_code == 200
    dp = {"id": "dp_1", "object": "dispute", "charge": "ch_d", "payment_intent": "pi_d", "amount": 7500}
    assert _post(cust, _event("charge.dispute.created", dp)).status_code == 200
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0
    assert accounts.get_account(aid)["adminHold"] is True


def test_trial_will_end_and_payment_failed_send_email(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    sent = []
    monkeypatch.setattr("adpilot.email.send", lambda to, subj, text, **k: sent.append((to, subj)) or True)
    sub = _sub("sub_t", "trialing", "price_business_m", None, 7900, aid=aid)
    assert _post(cust, _event("customer.subscription.trial_will_end", sub)).status_code == 200
    assert _post(cust, _event("invoice.payment_failed",
                              _invoice("in_f", "sub_t", "price_business_m", reason="subscription_cycle"))).status_code == 200
    assert [s[0] for s in sent] == ["c@x.com", "c@x.com"]
    assert "trial" in sent[0][1].lower() and "payment" in sent[1][1].lower()


# --------------------------------------------------------------------------- #
# summary, MRR, deletion
# --------------------------------------------------------------------------- #
def test_summary_meters_and_invoices(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    fake.invoices_data = [
        {"id": "in_a", "number": "ADD-0001", "status": "paid", "total": 9401, "currency": "eur", "created": 1,
         "total_taxes": [{"amount": 1501}], "hosted_invoice_url": "https://invoice.stripe.com/i/acct/abc",
         "invoice_pdf": "https://pay.stripe.com/invoice/acct/abc/pdf"},
        {"id": "in_b", "status": "open", "total": 100, "currency": "eur", "created": 2,
         "hosted_invoice_url": "https://evil.example/phish", "invoice_pdf": "javascript:alert(1)"},
    ]
    s = cust.get("/billing/summary").json()
    assert s["plan"] == "free" and s["meters"]["credits"]["remaining"] == 10
    assert s["meters"]["brands"] == {"used": 0, "limit": 1} and s["meters"]["seats"] == {"used": 1, "limit": 1}
    assert s["payments_configured"] is True and s["has_customer"] is True and s["trial_available"] is True
    a, b = s["invoices"]
    assert a["hosted_invoice_url"].startswith("https://invoice.stripe.com/") and a["tax"] == 1501
    assert b["hosted_invoice_url"] is None and b["invoice_pdf"] is None      # only Stripe-hosted links
    assert fake.named("invoices.list")[0][1]["customer"] == "cus_test1"


def test_summary_can_skip_invoices_for_the_dashboard(monkeypatch, tmp_path):
    """The dashboard's plan card asks /billing/summary?invoices=false: same plan and
    meters, no invoice list and no Stripe invoices call; the default still lists them."""
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    fake.invoices_data = [{"id": "in_a", "status": "paid", "total": 100, "currency": "eur", "created": 1}]
    s = cust.get("/billing/summary?invoices=false")
    assert s.status_code == 200
    body = s.json()
    assert body["invoices"] == [] and body["plan"] == "free"
    assert body["meters"]["credits"]["remaining"] == 10 and body["meters"]["brands"] == {"used": 0, "limit": 1}
    assert not fake.named("invoices.list")
    assert [i["id"] for i in cust.get("/billing/summary").json()["invoices"]] == ["in_a"]
    assert len(fake.named("invoices.list")) == 1
    from fastapi.testclient import TestClient as _TC
    from adpilot.api.app import app
    assert _TC(app, base_url=BASE).get("/billing/summary?invoices=false").status_code == 401   # still signed-in only


def test_mrr_comes_from_stripe_subscriptions(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot.api.app import app

    c2 = TestClient(app, base_url=BASE)
    aid2 = c2.post("/auth/signup", json={"email": "c2@x.com", "password": "password1"}).json()["accountId"]
    _link(aid2, "cus_two")
    c3 = TestClient(app, base_url=BASE)
    aid3 = c3.post("/auth/signup", json={"email": "c3@x.com", "password": "password1"}).json()["accountId"]
    _link(aid3, "cus_three")
    _post(cust, _event("customer.subscription.created", _sub("sub_m1", "active", "price_business_m", None, 7900, aid=aid)))
    _post(cust, _event("customer.subscription.created",
                       _sub("sub_m2", "active", "price_agency_y", None, 165 * 12 * 100, interval="year",
                            cus="cus_two", aid=aid2)))
    _post(cust, _event("customer.subscription.created",
                       _sub("sub_m3", "trialing", "price_business_m", None, 7900, cus="cus_three", aid=aid3)))
    _post(cust, _event("customer.subscription.created",
                       _sub("sub_m4", "active", "price_extra_seat", None, 1000, qty=3, aid=aid)))
    # an admin plan override is NOT revenue
    assert admin.post(f"/admin/api/accounts/{aid3}/plan", json={"plan": "agency_pro"}).status_code == 200
    ov = admin.get("/admin/api/overview").json()["revenue"]
    assert ov["mrr_eur"] == 79 + 165 + 30 and ov["mrr_source"] == "stripe"
    assert ov["mrr_by_plan_eur"] == {"business": 79.0, "agency": 165.0} and ov["addons_mrr_eur"] == 30.0
    assert ov["subscriptions"]["trialing"] == 1
    b = admin.get("/admin/api/billing").json()
    assert b["mrr"]["arr_eur"] == round((79 + 165 + 30) * 12, 2) and b["test_mode"] is True
    assert cust.get("/admin/api/billing").status_code == 403


def test_deleting_an_account_cancels_its_subscriptions(monkeypatch, tmp_path):
    fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    _post(cust, _event("customer.subscription.created", _sub("sub_del", "active", "price_creator_m", None, 2900, aid=aid)))
    assert admin.delete(f"/admin/api/accounts/{aid}").status_code == 200
    (_, _, _), = fake.named("subscriptions.cancel")
    assert fake.named("subscriptions.cancel")[0][1] == {"prorate": False}


def test_deleting_an_account_stops_if_stripe_fails(monkeypatch, tmp_path):
    fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    _post(cust, _event("customer.subscription.created", _sub("sub_x", "active", "price_creator_m", None, 2900, aid=aid)))

    def boom(*a, **k):
        raise RuntimeError("stripe down")

    fake.v1.subscriptions.cancel = boom
    assert admin.delete(f"/admin/api/accounts/{aid}").status_code == 502
    from adpilot import accounts

    assert accounts.get_tenant(aid) is not None


# --------------------------------------------------------------------------- #
# email verification (Free plan)
# --------------------------------------------------------------------------- #
def test_free_generation_requires_a_verified_email(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    monkeypatch.setenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", "1")
    from adpilot import entitlements

    with pytest.raises(entitlements.NotEntitled) as ei:
        entitlements.reserve(aid, "image", 1)
    assert ei.value.code == "email_unverified" and ei.value.status_code == 403
    sent = []
    monkeypatch.setattr("adpilot.email.send", lambda to, subj, text, **k: sent.append((to, text)) or True)
    r = cust.post("/account/email/verify/start")
    assert r.status_code == 200 and r.json()["sent"] is True
    to, text = sent[-1]
    import re

    code = re.search(r"\b(\d{6})\b", text).group(1)
    wrong = "000000" if code != "000000" else "111111"
    assert cust.post("/account/email/verify/confirm", json={"code": wrong}).status_code == 400
    assert cust.post("/account/email/verify/confirm", json={"code": code}).json() == {"verified": True}
    assert cust.get("/billing/summary").json()["email"] == {"verified": True, "required": True}
    entitlements.commit(entitlements.reserve(aid, "image", 1))          # now allowed
    # paid plans and BYO aren't gated by this
    monkeypatch.setenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", "0")
    assert cust.post("/account/email/verify/start").json()["verified"] is True


def test_verification_code_attempts_are_limited(monkeypatch, tmp_path):
    _fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    sent = []
    monkeypatch.setattr("adpilot.email.send", lambda to, subj, text, **k: sent.append(text) or True)
    assert cust.post("/account/email/verify/start").status_code == 200
    import re

    code = re.search(r"\b(\d{6})\b", sent[-1]).group(1)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert cust.post("/account/email/verify/confirm", json={"code": wrong}).status_code == 400
    assert cust.post("/account/email/verify/confirm", json={"code": code}).status_code == 429
    # sends are rate limited too
    assert cust.post("/account/email/verify/start").status_code == 200
    assert cust.post("/account/email/verify/start").status_code == 200
    assert cust.post("/account/email/verify/start").status_code == 429


def test_paid_plan_generation_is_not_gated_by_email(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    monkeypatch.setenv("ADPILOT_REQUIRE_EMAIL_VERIFICATION", "1")
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "creator"}).status_code == 200
    from adpilot import entitlements

    entitlements.commit(entitlements.reserve(aid, "image", 1))


def test_email_send_logs_nothing_secret_and_never_raises(monkeypatch, caplog):
    from adpilot import email

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setenv("ADPILOT_ENV", "production")
    with caplog.at_level("INFO"):
        assert email.send("a@b.co", "Subject", "code 123456") is False
    assert "123456" not in caplog.text                     # production never logs bodies
    monkeypatch.setenv("RESEND_API_KEY", "re_secret_key")

    def boom(*a, **k):
        raise OSError("network down")

    monkeypatch.setattr("httpx.post", boom)
    with caplog.at_level("INFO"):
        assert email.send("a@b.co", "S", "t") is False
    assert "re_secret_key" not in caplog.text


def test_resend_request_shape(monkeypatch):
    from adpilot import email

    monkeypatch.setenv("RESEND_API_KEY", "re_k")
    monkeypatch.setenv("ADPILOT_EMAIL_FROM", "AdPilot <billing@add.example>")
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, json=json)
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr("httpx.post", fake_post)
    assert email.send("a@b.co\r\nBcc: x@y.z", "Hi\nthere", "Body", idempotency_key="k1") is True
    assert seen["url"] == "https://api.resend.com/emails"
    assert seen["headers"]["Authorization"] == "Bearer re_k" and seen["headers"]["Idempotency-Key"] == "k1"
    assert seen["json"]["to"] == ["a@b.co Bcc: x@y.z"] and seen["json"]["subject"] == "Hi there"
    assert seen["json"]["from"] == "AdPilot <billing@add.example>"


# --------------------------------------------------------------------------- #
# cross-process billing lock (uvicorn runs several workers)
# --------------------------------------------------------------------------- #
def test_billing_writes_take_a_store_level_lock(monkeypatch, tmp_path):
    """The per-account thread lock only covers one process; the container runs
    several uvicorn workers, so the read-modify-write also holds a store lock."""
    _fake, _admin, _cust, aid = _customer(monkeypatch, tmp_path)
    import time as _t

    from adpilot.payments import stripe_billing as sb
    from adpilot.store import get_store

    sb._save_billing(aid, note="first")
    rid = f"save:{int(_t.time() // sb.STORE_LOCK_BUCKET_S)}"
    assert get_store().get_counters(sb.BILLING_LOCKS, rid, aid).get("held", 0) == 0     # released
    # another worker holds the lock: this one waits, then answers 503 (Stripe retries)
    monkeypatch.setattr(sb, "STORE_LOCK_WAIT_S", 0.2)
    monkeypatch.setattr(sb, "STORE_LOCK_BUCKET_S", 3600)
    rid = f"save:{int(_t.time() // 3600)}"
    get_store().add_counter(sb.BILLING_LOCKS, rid, "held", 1, aid)
    with pytest.raises(sb.BillingError) as ei:
        sb._save_billing(aid, note="second")
    assert ei.value.status_code == 503 and sb.billing_record(aid).get("note") == "first"
    get_store().add_counter(sb.BILLING_LOCKS, rid, "held", -1, aid)               # the other worker is done
    assert sb._save_billing(aid, note="third")["note"] == "third"


# --------------------------------------------------------------------------- #
# shared Stripe account: other products' events
# --------------------------------------------------------------------------- #
def test_other_products_events_in_a_shared_account_are_ignored(monkeypatch, tmp_path):
    """The live Stripe account also bills other products (their own customers,
    prices and metadata). The AdPilot webhook receives their events too: each must
    answer 200 "ignored" (a 500 would make Stripe retry for days and then disable the
    endpoint), change no AdPilot account and make no Stripe write call."""
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid, "cus_adpilot")
    from adpilot import accounts, entitlements

    before = entitlements.snapshot(aid)
    cus = "cus_other_product"
    # what another product's integration typically puts on its objects
    meta = {"user_id": "5b0c2f1e-8a1d-4c3e-9b7a-0d6f4e2a1c99", "plan": "pro"}
    ref = "5b0c2f1e-8a1d-4c3e-9b7a-0d6f4e2a1c99"
    sub = {"id": "sub_other", "object": "subscription", "customer": cus, "status": "active",
           "metadata": meta, "cancel_at_period_end": False, "trial_end": None,
           "items": {"object": "list", "data": [{
               "id": "si_other", "quantity": 1,
               "current_period_start": 1_800_000_000, "current_period_end": 1_802_678_400,
               "price": {"id": "price_other_crm", "lookup_key": "crm_pro_monthly", "unit_amount": 4900,
                         "currency": "eur", "recurring": {"interval": "month"}}}]}}
    inv = {"id": "in_other", "object": "invoice", "customer": cus, "status": "paid", "metadata": meta,
           "billing_reason": "subscription_cycle", "amount_paid": 4900, "currency": "eur",
           "parent": {"type": "subscription_details",
                      "subscription_details": {"subscription": "sub_other", "metadata": meta}},
           "lines": {"object": "list", "data": [{"amount": 4900, "pricing": {
               "price_details": {"price": "price_other_crm"}}}]}}
    ch = {"id": "ch_other", "object": "charge", "customer": cus, "metadata": meta,
          "amount": 4900, "amount_refunded": 4900, "payment_intent": "pi_other"}
    events = [
        ("checkout.session.completed",
         {"id": "cs_other", "object": "checkout.session", "mode": "subscription", "customer": cus,
          "client_reference_id": ref, "payment_status": "paid", "subscription": "sub_other", "metadata": meta}),
        ("checkout.session.completed",
         {"id": "cs_other_pay", "object": "checkout.session", "mode": "payment", "customer": cus,
          "client_reference_id": ref, "payment_status": "paid", "metadata": meta}),
        ("checkout.session.async_payment_succeeded",
         {"id": "cs_other_async", "object": "checkout.session", "mode": "payment", "customer": cus,
          "payment_status": "paid", "metadata": meta}),
        ("customer.subscription.created", sub),
        ("customer.subscription.updated", sub),
        ("customer.subscription.deleted", {**sub, "status": "canceled"}),
        ("customer.subscription.paused", {**sub, "status": "paused"}),
        ("customer.subscription.resumed", sub),
        ("customer.subscription.trial_will_end", {**sub, "status": "trialing", "trial_end": 1_800_500_000}),
        ("invoice.paid", inv),
        ("invoice.payment_failed", {**inv, "status": "open", "amount_paid": 0}),
        ("charge.refunded", ch),
        ("charge.dispute.created",
         {"id": "dp_other", "object": "dispute", "charge": "ch_other", "payment_intent": "pi_other",
          "amount": 4900, "metadata": {}}),
    ]
    tid = {"id": "txi_other", "object": "tax_id", "customer": cus, "type": "eu_vat", "value": "DE123456789",
           "country": "DE", "verification": {"status": "verified"}}
    events += [("customer.tax_id.created", tid), ("customer.tax_id.updated", tid), ("customer.tax_id.deleted", tid)]
    from adpilot.payments import stripe_billing as sb

    assert {t for t, _ in events} == set(sb.WEBHOOK_EVENTS)    # every subscribed type is covered
    for etype, obj in events:
        r = _post(cust, _event(etype, obj))
        assert r.status_code == 200, (etype, r.status_code, r.text)
        assert r.json()["status"] == "ignored", (etype, r.json())
    assert sb.account_for_customer(cus) is None
    assert entitlements.snapshot(aid) == before
    assert not accounts.get_tenant(aid).get("adminHold")
    writes = {"customers.create", "checkout.create", "checkout.expire", "portal.create", "subscriptions.cancel"}
    assert not [c for c in fake.calls if c[0] in writes or "refund" in c[0]]


def test_plans_carry_gross_prices_for_the_visitors_country(monkeypatch, tmp_path):
    """Consumers must see VAT-inclusive prices (CRD Art. 6(1)(e)): /plans adds the gross
    amount for the visitor's country with the landing page's rounding, and the landing's
    own VAT sentences in every language, so the studio's Billing view matches the landing."""
    _fake, _admin, _cust, _aid = _customer(monkeypatch, tmp_path)
    from adpilot.api.app import app
    from adpilot.payments import pricing_html

    anon = TestClient(app, base_url=BASE)
    fi = anon.get("/plans", headers={"X-Visitor-Country": "FI"}).json()
    plans = {p["plan"]: p for p in fi["plans"]}
    assert fi["vat"]["country"] == "FI" and fi["vat"]["rate"] == "25.5"
    assert plans["creator"]["price_net_eur"] == 29
    assert plans["creator"]["price_gross_eur"] == 36.4          # 29 x 1.255 = 36.395, half-up
    assert plans["creator"]["price_annual_month_gross_eur"] == pricing_html.gross_eur(24, "FI")
    assert plans["creator"]["price_annual_gross_eur"] == pricing_html.gross_eur(24 * 12, "FI")
    assert plans["free"]["price_gross_eur"] == 0
    assert all(p["price_gross_eur"] is None for p in fi["plans"] if p.get("custom"))
    assert {a["addon"]: a["price_gross_eur"] for a in fi["addons"]}["credits_100"] == 18.83   # 15 x 1.255
    for lang in ("en", "ro", "el", "fr", "de"):
        txt = fi["vat"]["text"][lang]
        assert txt["incl"] == pricing_html.t(lang, "incl", rate=pricing_html.rate_label(pricing_html.vat_rates.rate("FI"), lang),
                                             country=pricing_html.country_name("FI", lang))
        assert txt["checkout"] == pricing_html.t(lang, "checkout") and txt["business"]
    # outside the EU, or no header: the seller's country (Cyprus, 19 %)
    us = anon.get("/plans", headers={"X-Visitor-Country": "US"}).json()
    assert us["vat"]["country"] == "CY"
    assert {p["plan"]: p for p in us["plans"]}["business"]["price_gross_eur"] == 94.01   # 79 x 1.19


# --------------------------------------------------------------------------- #
# the house (platform operator) workspace is not billed
# --------------------------------------------------------------------------- #
def test_house_workspace_summary_says_not_billable_and_the_studio_explains_it(monkeypatch, tmp_path):
    """The operator's own workspace refuses checkout (not_billable). The summary says so,
    so the studio disables the buy buttons and explains, in five languages, instead of
    showing the raw English error after a click (seen live)."""
    import re
    from pathlib import Path

    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    house = admin.get("/billing/summary").json()
    assert house["account"] == "default" and house["billable"] is False
    r = admin.post("/billing/checkout", json={"plan": "creator", "interval": "month"})
    assert r.status_code == 400 and r.headers.get("X-AdPilot-Code") == "not_billable"
    assert cust.get("/billing/summary").json()["billable"] is True

    src = Path("adpilot/api/static/ext/40-billing.js").read_text(encoding="utf-8")
    assert len(re.findall(r"'bill\.house': '", src)) == 5                    # EN RO EL FR DE
    assert "s.billable === false ? t('bill.house')" in src                    # plan buttons
    assert "var allowed = s.billable !== false &&" in src                     # add-on buttons
    assert "if (s.billable === false) p.appendChild(h('div', 'bl-note', t('bill.house')))" in src


# --------------------------------------------------------------------------- #
# trial cap over the webhooks + VAT number status
# --------------------------------------------------------------------------- #
def test_trial_over_webhooks_caps_then_tops_up_on_the_first_payment(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot import entitlements

    t0 = 1_800_000_000
    sub = _sub("sub_t", "trialing", "price_agency_pro_m", "adpilot_plan_agency_pro_monthly", 44900, start=t0,
               aid=aid, trial_end=t0 + 14 * 86400)
    assert _post(cust, _event("customer.subscription.created", sub)).json()["status"] == "done"
    assert _post(cust, _event("invoice.paid", _invoice("in_t0", "sub_t", "price_agency_pro_m", start=t0,
                                                       total=0))).status_code == 200
    s = cust.get("/billing/summary").json()
    assert s["plan"] == "agency_pro" and s["meters"]["credits"]["allowance"] == 150
    assert s["trial"]["capped"] is True and s["trial"]["credits_cap"] == 150 and s["trial"]["publishes_cap"] == 30
    assert s["trial"]["ends_at"].startswith("2027-")
    # 4K stays closed on the trial and the refusal names no engine
    with pytest.raises(entitlements.NotEntitled) as ex:
        entitlements.reserve(aid, "video", 1, quality="4k")
    assert ex.value.code == "trial_cap" and "openai" not in str(ex.value).lower()
    entitlements.commit(entitlements.reserve(aid, "video", 1))             # 59 credits
    # the trial converts: subscription active + the first real invoice
    up = _sub("sub_t", "active", "price_agency_pro_m", "adpilot_plan_agency_pro_monthly", 44900,
              start=t0 + 14 * 86400, aid=aid)
    assert _post(cust, _event("customer.subscription.updated", up)).status_code == 200
    s = cust.get("/billing/summary").json()
    assert s["trial"] == {"capped": False} and s["meters"]["credits"]["allowance"] == 3500
    assert s["meters"]["credits"]["includedRemaining"] == 3500 - 59
    assert _post(cust, _event("invoice.paid", _invoice("in_t1", "sub_t", "price_agency_pro_m", reason="subscription_cycle",
                                                       start=t0 + 14 * 86400))).status_code == 200
    s = cust.get("/billing/summary").json()
    assert s["meters"]["credits"]["includedRemaining"] == 3500 and s["trial"] == {"capped": False}
    entitlements.commit(entitlements.reserve(aid, "video", 1, quality="4k"))


def _tax_id(value="DE123456789", *, status="verified", tid="txi_1", cus="cus_test1", country="DE"):
    return {"id": tid, "object": "tax_id", "customer": cus, "type": "eu_vat", "value": value, "country": country,
            "verification": {"status": status, "verified_name": None, "verified_address": None}}


def test_tax_id_webhooks_keep_the_vat_status_for_the_admin_list(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    from adpilot.payments import stripe_billing as sb

    assert sb.tax_id_of(aid) is None
    # unknown customer: ignored, nothing stored
    r = _post(cust, _event("customer.tax_id.created", _tax_id(cus="cus_nobody")))
    assert r.status_code == 200 and r.json()["status"] == "ignored"
    _link(aid)
    assert _post(cust, _event("customer.tax_id.created", _tax_id(status="pending"))).json()["status"] == "done"
    assert sb.tax_id_of(aid) == {"type": "eu_vat", "value": "DE123456789", "country": "DE", "verification": "pending"}
    assert _post(cust, _event("customer.tax_id.updated", _tax_id(status="verified"))).status_code == 200
    assert sb.tax_id_of(aid)["verification"] == "verified"
    rows = {a["id"]: a for a in admin.get("/admin/api/accounts").json()["accounts"]}
    assert rows[aid]["vat"] == {"type": "eu_vat", "value": "DE123456789", "country": "DE", "verification": "verified"}
    # an odd status is stored as "unavailable"; a value over 40 chars is cut, never stored raw
    assert _post(cust, _event("customer.tax_id.updated", _tax_id(status="weird"))).status_code == 200
    assert sb.tax_id_of(aid)["verification"] == "unavailable"
    long = _tax_id(value="X" * 80 + "<script>", status="verified")
    assert _post(cust, _event("customer.tax_id.updated", long)).status_code == 200
    assert len(sb.tax_id_of(aid)["value"]) <= 40 and "<" not in sb.tax_id_of(aid)["value"]
    assert _post(cust, _event("customer.tax_id.updated", _tax_id(status="verified"))).status_code == 200
    # deleting a different id leaves the one we hold; deleting ours clears it
    r = _post(cust, _event("customer.tax_id.deleted", _tax_id(value="FR999", tid="txi_other")))
    assert r.json()["status"] == "done" and sb.tax_id_of(aid)["value"] == "DE123456789"
    assert _post(cust, _event("customer.tax_id.deleted", _tax_id())).status_code == 200
    assert sb.tax_id_of(aid) is None
    assert rows[aid]["plan"] == "free"                      # tenants never see this: admin only
    assert cust.get("/admin/api/accounts").status_code in (401, 403)
    assert "vat" not in cust.get("/billing/summary").json()


def test_checkout_records_the_typed_vat_number_as_pending_and_never_downgrades(monkeypatch, tmp_path):
    _fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot.payments import stripe_billing as sb

    sess = {"id": "cs_vat_1", "object": "checkout.session", "mode": "subscription", "customer": "cus_test1",
            "client_reference_id": aid, "metadata": {"accountId": aid, "kind": "plan", "plan": "business"},
            "customer_details": {"address": {"country": "cy"}, "tax_ids": [{"type": "eu_vat", "value": "CY10259033P"}]}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200
    assert sb.tax_id_of(aid) == {"type": "eu_vat", "value": "CY10259033P", "country": "CY", "verification": "pending"}
    # Stripe's validation result wins; a later checkout with the same number doesn't reset it
    assert _post(cust, _event("customer.tax_id.created", _tax_id("CY10259033P", country="CY"))).status_code == 200
    assert sb.tax_id_of(aid)["verification"] == "verified"
    sess2 = {**sess, "id": "cs_vat_2"}
    assert _post(cust, _event("checkout.session.completed", sess2)).status_code == 200
    assert sb.tax_id_of(aid)["verification"] == "verified"
    # a checkout without tax ids changes nothing; VAT never blocks the checkout itself
    sess3 = {**sess, "id": "cs_vat_3", "customer_details": {"address": {"country": "CY"}}}
    assert _post(cust, _event("checkout.session.completed", sess3)).status_code == 200
    assert sb.tax_id_of(aid)["value"] == "CY10259033P"
    assert set(sb.WEBHOOK_EVENTS) >= {"customer.tax_id.created", "customer.tax_id.updated", "customer.tax_id.deleted"}
