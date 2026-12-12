"""scripts/stripe_bootstrap.py: test-mode only, EUR prices exclusive of tax with the
lookup keys the app resolves, idempotent re-runs, portal + webhook configuration.
The Stripe client is a recording fake (no network)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("stripe_bootstrap", ROOT / "scripts" / "stripe_bootstrap.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Fake:
    def __init__(self):
        import stripe

        self.products: dict = {}
        self.prices: list = []
        self.calls: list = []

        def p_retrieve(pid, params=None, options=None):
            if pid not in self.products:
                raise stripe.InvalidRequestError("No such product", "id", code="resource_missing")
            return self.products[pid]

        def p_create(params=None, options=None):
            self.products[params["id"]] = params
            self.calls.append(("product", params))
            return params

        def pr_list(params=None, options=None):
            lk = params["lookup_keys"][0]
            return {"data": [p for p in self.prices if p.get("lookup_key") == lk][-1:]}

        def pr_create(params=None, options=None):
            if params.get("transfer_lookup_key"):
                for p in self.prices:
                    if p.get("lookup_key") == params["lookup_key"]:
                        p["lookup_key"] = None
            rec = {**params, "id": f"price_{len(self.prices) + 1}", "active": True}
            self.prices.append(rec)
            self.calls.append(("price", params))
            return rec

        def portal(params=None, options=None):
            self.calls.append(("portal", params))
            return {"id": "bpc_1"}

        def hook(params=None, options=None):
            self.calls.append(("webhook", params))
            return {"id": "we_1", "secret": "whsec_shown_once"}

        self.v1 = SimpleNamespace(
            products=SimpleNamespace(retrieve=p_retrieve, create=p_create),
            prices=SimpleNamespace(list=pr_list, create=pr_create),
            billing_portal=SimpleNamespace(configurations=SimpleNamespace(create=portal)),
            webhook_endpoints=SimpleNamespace(create=hook),
        )


def test_refuses_live_or_missing_keys(monkeypatch):
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_live_123")
    with pytest.raises(SystemExit):
        mod.run([], client=Fake())
    monkeypatch.delenv("STRIPE_SECRET_KEY")
    with pytest.raises(SystemExit):
        mod.run([], client=Fake())


def test_creates_the_catalog_once(monkeypatch, capsys):
    mod = _load()
    from adpilot.payments import stripe_billing as sb

    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    fake = Fake()
    env = mod.run(["--webhook-url", "https://app.example/billing/webhook"], client=fake)
    items = sb.catalog_items()
    prices = [c[1] for c in fake.calls if c[0] == "price"]
    assert len(prices) == len(items)
    for p in prices:
        assert p["currency"] == "eur" and p["tax_behavior"] == "exclusive" and p["lookup_key"].startswith("adpilot_")
    by_lk = {p["lookup_key"]: p for p in prices}
    assert by_lk["adpilot_plan_business_monthly"]["unit_amount"] == 7900
    assert by_lk["adpilot_plan_business_monthly"]["recurring"] == {"interval": "month"}
    assert by_lk["adpilot_plan_business_annual"]["unit_amount"] == 65 * 12 * 100
    assert by_lk["adpilot_plan_business_annual"]["recurring"] == {"interval": "year"}
    assert "recurring" not in by_lk["adpilot_addon_credits_500"]
    assert by_lk["adpilot_addon_extra_seat"]["recurring"] == {"interval": "month"}
    assert all(p["tax_code"] == mod.TAX_CODE for p in fake.products.values())
    assert set(env) >= {s["env"] for s in items.values()} and env["STRIPE_PORTAL_CONFIGURATION"] == "bpc_1"
    (_, portal), = [c for c in fake.calls if c[0] == "portal"]
    su = portal["features"]["subscription_update"]
    assert su["enabled"] and su["proration_behavior"] == "always_invoice" and len(su["products"]) == 4
    assert portal["features"]["subscription_cancel"]["mode"] == "at_period_end"
    (_, hook), = [c for c in fake.calls if c[0] == "webhook"]
    assert set(hook["enabled_events"]) == set(sb.WEBHOOK_EVENTS) and hook["api_version"] == sb.STRIPE_API_VERSION
    out = capsys.readouterr().out
    assert "STRIPE_PRICE_CREATOR_MONTHLY=price_" in out and "STRIPE_WEBHOOK_SECRET=whsec_shown_once" in out
    # second run: everything is reused, nothing new is created
    n = len(fake.calls)
    mod.run([], client=fake)
    assert [c[0] for c in fake.calls[n:]] == ["portal"]


def test_changed_amount_moves_the_lookup_key(monkeypatch):
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    fake = Fake()
    mod.run([], client=fake)
    old = next(p for p in fake.prices if p["lookup_key"] == "adpilot_addon_credits_100")
    old["unit_amount"] = 1200                     # e.g. the catalog price changed since
    mod.run([], client=fake)
    new = [p for p in fake.prices if p.get("lookup_key") == "adpilot_addon_credits_100"]
    assert len(new) == 1 and new[0]["unit_amount"] == 1500 and new[0]["id"] != old["id"]


def _fake_with_meters():
    fake = Fake()
    fake.meters = []

    def m_list(params=None, options=None):
        return {"data": [m for m in fake.meters if m["status"] == params.get("status", "active")]}

    def m_create(params=None, options=None):
        rec = {**params, "id": f"mtr_{len(fake.meters) + 1}", "status": "active"}
        fake.meters.append(rec)
        fake.calls.append(("meter", params))
        return rec

    fake.v1.billing = SimpleNamespace(meters=SimpleNamespace(list=m_list, create=m_create))
    return fake


def test_overage_meters_and_metered_prices_only_for_configured_prices(monkeypatch, capsys):
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.setenv("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "0.125")
    monkeypatch.delenv("ADPILOT_OVERAGE_PUBLISH_PRICE_EUR", raising=False)
    fake = _fake_with_meters()
    env = mod.run([], client=fake)
    meters = [c[1] for c in fake.calls if c[0] == "meter"]
    assert meters == [{"display_name": "AdPilot overage credits", "event_name": "adpilot_overage_credits",
                       "default_aggregation": {"formula": "sum"},
                       "customer_mapping": {"event_payload_key": "stripe_customer_id", "type": "by_id"},
                       "value_settings": {"event_payload_key": "value"}}]
    ov = [c[1] for c in fake.calls if c[0] == "price" and c[1]["lookup_key"] == "adpilot_overage_credit"]
    assert len(ov) == 1
    p = ov[0]
    assert p["unit_amount_decimal"] == "12.5" and "unit_amount" not in p and p["currency"] == "eur"
    assert p["recurring"] == {"interval": "month", "usage_type": "metered", "meter": "mtr_1"}
    assert p["tax_behavior"] == "exclusive"
    assert not [c for c in fake.calls if c[0] == "price" and c[1]["lookup_key"] == "adpilot_overage_publish"]
    assert env["STRIPE_PRICE_OVERAGE_CREDIT"].startswith("price_") and "STRIPE_PRICE_OVERAGE_PUBLISH" not in env
    out = capsys.readouterr().out
    assert "STRIPE_PRICE_OVERAGE_CREDIT=price_" in out and "ADPILOT_OVERAGE_CREDIT_PRICE_EUR=0.125" in out
    # idempotent: the meter and the metered price are reused
    n = len(fake.calls)
    mod.run([], client=fake)
    assert [c[0] for c in fake.calls[n:]] == ["portal"]


def test_no_overage_price_means_no_meter(monkeypatch):
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.delenv("ADPILOT_OVERAGE_CREDIT_PRICE_EUR", raising=False)
    monkeypatch.delenv("ADPILOT_OVERAGE_PUBLISH_PRICE_EUR", raising=False)
    fake = _fake_with_meters()
    env = mod.run([], client=fake)
    assert not [c for c in fake.calls if c[0] == "meter"] and not any(k.startswith("STRIPE_PRICE_OVERAGE") for k in env)


def _portal_params(fake):
    (_, portal), = [c for c in fake.calls if c[0] == "portal"]
    return portal


def test_portal_keeps_the_trial_on_a_plan_switch(monkeypatch):
    """A plan change in the portal during the free trial must not end the trial and
    invoice at once (Stripe's default): trial_update_behavior=continue_trial."""
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    fake = Fake()
    mod.run([], client=fake)
    assert _portal_params(fake)["features"]["subscription_update"]["trial_update_behavior"] == "continue_trial"


def test_portal_legal_urls_default_to_the_app(monkeypatch):
    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://adpilot.example.test")
    fake = Fake()
    mod.run([], client=fake)
    assert _portal_params(fake)["business_profile"] == {
        "terms_of_service_url": "https://adpilot.example.test/terms",
        "privacy_policy_url": "https://adpilot.example.test/privacy"}
    # without the env var, the webhook URL's origin is used; explicit flags win
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN")
    fake = Fake()
    mod.run(["--webhook-url", "https://hooks.example.test/billing/webhook", "--privacy-url",
             "https://legal.example.test/p"], client=fake)
    assert _portal_params(fake)["business_profile"] == {
        "terms_of_service_url": "https://hooks.example.test/terms",
        "privacy_policy_url": "https://legal.example.test/p"}
    # nothing known: no business_profile at all (never a guessed host)
    fake = Fake()
    mod.run([], client=fake)
    assert "business_profile" not in _portal_params(fake)
