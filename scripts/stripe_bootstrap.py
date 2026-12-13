#!/usr/bin/env python3
"""Create AdPilot's Products, Prices, Customer Portal configuration and (optionally)
the webhook endpoint in a Stripe TEST-mode account, then print the env lines.

Run by the owner of ADD Individual Solutions Ltd's Stripe account, with a TEST key
in the environment (never on the command line, so it stays out of shell history):

    STRIPE_SECRET_KEY=sk_test_... python scripts/stripe_bootstrap.py \
        [--webhook-url https://<your-host>/billing/webhook] \
        [--terms-url https://.../terms --privacy-url https://.../privacy] [--dry-run]

What it does (idempotent — safe to run again):

* one Product per plan / add-on with a fixed id (``adpilot_plan_creator`` ...) and
  the product tax code for AI-as-a-service, business use (``txcd_10105002``);
* one EUR Price per catalog item, ``tax_behavior=exclusive`` (Stripe Tax adds VAT),
  with the lookup key AdPilot resolves (``adpilot_plan_creator_monthly`` ...). An
  existing Price with that lookup key and the same amount / interval is reused; a
  changed amount creates a new Price and moves the lookup key to it;
* a Customer Portal configuration: switch plan (prorated, downgrades at period end,
  a trialing subscription keeps its trial), cancel at period end with a reason,
  update payment method / billing details / tax ID, invoice history; the terms and
  privacy links default to the app's /terms and /privacy (origin from
  ADPILOT_PUBLIC_ORIGIN or --webhook-url; --terms-url / --privacy-url override);
* metered overage (opt-in, ``adpilot/billing_overage.py``): for each overage unit
  price set in the environment (``ADPILOT_OVERAGE_CREDIT_PRICE_EUR``,
  ``ADPILOT_OVERAGE_PUBLISH_PRICE_EUR``) a Billing Meter (sum of ``value`` per
  customer, event names ``adpilot_overage_credits`` / ``adpilot_overage_publishes``)
  and a monthly metered EUR Price on it (lookup key ``adpilot_overage_credit`` /
  ``adpilot_overage_publish``). Unset price = no meter, no price: overage stays off;
* with ``--webhook-url``: a webhook endpoint for exactly the events AdPilot handles,
  pinned to the API version the app uses. Its signing secret is printed ONCE —
  store it in your secret manager (``wrangler secret put STRIPE_WEBHOOK_SECRET``).

Live keys are refused. Amounts come from ``adpilot/entitlements.py`` (the approved
catalog), so the app and Stripe agree.
"""
from __future__ import annotations

import argparse
from typing import Optional
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adpilot.payments import stripe_billing as sb  # noqa: E402

TAX_CODE = "txcd_10105002"   # Artificial Intelligence as a Service - cloud based - business use


def _client():
    from stripe import StripeClient

    return StripeClient(os.environ["STRIPE_SECRET_KEY"].strip(), stripe_version=sb.STRIPE_API_VERSION)


def _plain(o):
    return o.to_dict() if hasattr(o, "to_dict") else o


def product_id(spec: dict) -> str:
    return f"adpilot_plan_{spec['plan']}" if spec["kind"] == "plan" else f"adpilot_addon_{spec['addon']}"


def check_key(key: str) -> None:
    if not key:
        raise SystemExit("STRIPE_SECRET_KEY is not set (use a TEST key: sk_test_... or rk_test_...)")
    if not (key.startswith("sk_test_") or key.startswith("rk_test_")):
        raise SystemExit("refusing to run with a non-test key: this script only sets up TEST mode")


def ensure_product(client, pid: str, name: str, dry: bool, spec: Optional[dict] = None) -> str:
    """The Stripe product for a catalogue item: created if missing; an existing one gets
    the catalogue's current description and metadata when they differ (``spec`` given),
    so Stripe shows the same plan level as the landing page and the studio."""
    import stripe

    desc = sb.product_description(spec) if spec else ""
    md = {"adpilot_product": pid, **(sb.product_metadata(spec) if spec else {})}
    try:
        cur = _plain(client.v1.products.retrieve(pid)) or {}
    except stripe.InvalidRequestError as e:
        if getattr(e, "code", None) != "resource_missing":
            raise
        cur = None
    if cur is not None:
        if spec and ((cur.get("description") or "") != desc or {**(cur.get("metadata") or {})} != md):
            if dry:
                print(f"# would update product {pid} description and metadata")
            else:
                client.v1.products.update(pid, params={"description": desc, "metadata": md})
        return pid
    if dry:
        print(f"# would create product {pid} ({name})")
        return pid
    params = {"id": pid, "name": name, "tax_code": TAX_CODE, "metadata": md}
    if desc:
        params["description"] = desc
    client.v1.products.create(params=params)
    return pid


def ensure_price(client, item: str, spec: dict, pid: str, dry: bool) -> str:
    found = _plain(client.v1.prices.list(params={"lookup_keys": [spec["lookup_key"]], "limit": 1})) or {}
    for p in found.get("data") or []:
        rec = p.get("recurring") or {}
        same = (p.get("unit_amount") == spec["amount"] and p.get("currency") == sb.CURRENCY
                and (rec.get("interval") if spec["recurring"] else None) == spec.get("interval")
                and p.get("tax_behavior") == "exclusive" and p.get("active", True))
        if same:
            return p["id"]
    params = {"product": pid, "currency": sb.CURRENCY, "unit_amount": spec["amount"],
              "tax_behavior": "exclusive", "lookup_key": spec["lookup_key"], "transfer_lookup_key": True,
              "nickname": spec["name"] + (f" ({spec['interval']}ly)" if spec["recurring"] else ""),
              "metadata": {"adpilot_item": item}}
    if spec["recurring"]:
        params["recurring"] = {"interval": spec["interval"]}
    if dry:
        print(f"# would create price {spec['lookup_key']}: {spec['amount']} {sb.CURRENCY}")
        return f"price_DRYRUN_{spec['lookup_key']}"
    return _plain(client.v1.prices.create(params=params))["id"]


def _cents(eur: float) -> str:
    """EUR -> a cent amount for ``unit_amount_decimal`` (sub-cent precision kept)."""
    from decimal import Decimal

    d = (Decimal(str(eur)) * 100).normalize()
    return format(d, "f")


def ensure_meter(client, meter: str, dry: bool) -> str:
    """The active Billing Meter for an overage event name (created once)."""
    from adpilot import billing_overage as bo

    spec = bo.METERS[meter]
    found = _plain(client.v1.billing.meters.list(params={"status": "active", "limit": 100})) or {}
    for m in found.get("data") or []:
        if m.get("event_name") == spec["event_name"]:
            return m["id"]
    if dry:
        print(f"# would create billing meter {spec['event_name']}")
        return f"mtr_DRYRUN_{meter}"
    return _plain(client.v1.billing.meters.create(params={
        "display_name": spec["name"], "event_name": spec["event_name"],
        "default_aggregation": {"formula": "sum"},
        "customer_mapping": {"event_payload_key": "stripe_customer_id", "type": "by_id"},
        "value_settings": {"event_payload_key": "value"}}))["id"]


def ensure_metered_price(client, meter: str, meter_id: str, eur: float, dry: bool) -> str:
    """A monthly metered EUR Price on the meter at ``eur`` per unit (exclusive of tax),
    found by lookup key; a changed amount creates a new Price and moves the key."""
    from adpilot import billing_overage as bo

    spec = bo.METERS[meter]
    pid = ensure_product(client, spec["product"], spec["name"], dry)
    amount = _cents(eur)
    found = _plain(client.v1.prices.list(params={"lookup_keys": [spec["lookup_key"]], "limit": 1})) or {}
    for p in found.get("data") or []:
        rec = p.get("recurring") or {}
        same = (str(p.get("unit_amount_decimal") or p.get("unit_amount") or "") == amount
                and p.get("currency") == sb.CURRENCY and rec.get("usage_type") == "metered"
                and rec.get("meter") == meter_id and rec.get("interval") == "month"
                and p.get("tax_behavior") == "exclusive" and p.get("active", True))
        if same:
            return p["id"]
    if dry:
        print(f"# would create metered price {spec['lookup_key']}: {amount} cents {sb.CURRENCY} per unit")
        return f"price_DRYRUN_{spec['lookup_key']}"
    return _plain(client.v1.prices.create(params={
        "product": pid, "currency": sb.CURRENCY, "unit_amount_decimal": amount, "tax_behavior": "exclusive",
        "recurring": {"interval": "month", "usage_type": "metered", "meter": meter_id},
        "lookup_key": spec["lookup_key"], "transfer_lookup_key": True, "nickname": spec["name"],
        "metadata": {"adpilot_item": f"overage:{meter}"}}))["id"]


def overage(client, dry: bool) -> dict:
    """Meters + metered prices for every overage price set in the environment."""
    from adpilot import billing_overage as bo

    env: dict[str, str] = {}
    for meter, spec in bo.METERS.items():
        eur = bo.unit_price_eur(meter)
        if eur is None:
            continue
        mid = ensure_meter(client, meter, dry)
        env[spec["price_env"]] = ensure_metered_price(client, meter, mid, eur, dry)
        env[spec["unit_env"]] = format(eur, "g")
    return env


def app_origin(args) -> str | None:
    """The app's https origin for the default terms / privacy URLs: ADPILOT_PUBLIC_ORIGIN,
    else the origin of --webhook-url. None when neither is known."""
    from urllib.parse import urlsplit

    for cand in ((os.environ.get("ADPILOT_PUBLIC_ORIGIN") or "").strip(), getattr(args, "webhook_url", None) or ""):
        if not cand:
            continue
        u = urlsplit(cand if "://" in cand else "https://" + cand)
        if u.scheme == "https" and u.netloc:
            return f"https://{u.netloc}"
    return None


def portal_config(client, plan_prices: dict, args, dry: bool) -> str | None:
    products = [{"product": prod, "prices": prices} for prod, prices in plan_prices.items()]
    params = {
        "name": "AdPilot",
        "features": {
            "customer_update": {"enabled": True, "allowed_updates": ["email", "address", "name", "tax_id"]},
            "invoice_history": {"enabled": True},
            "payment_method_update": {"enabled": True},
            "subscription_cancel": {"enabled": True, "mode": "at_period_end",
                                    "cancellation_reason": {"enabled": True, "options": [
                                        "too_expensive", "missing_features", "switched_service", "unused",
                                        "other"]}},
            "subscription_update": {"enabled": True, "default_allowed_updates": ["price"],
                                    "proration_behavior": "always_invoice", "products": products,
                                    # a plan switch during the free trial keeps the trial (Stripe's
                                    # default ends it and invoices at once); supported by the
                                    # pinned API version (changelog 2025-09-30.clover)
                                    "trial_update_behavior": "continue_trial",
                                    "schedule_at_period_end": {"conditions": [
                                        {"type": "decreasing_item_amount"}, {"type": "shortening_interval"}]}},
        },
        "metadata": {"adpilot": "portal"},
    }
    bp = {}
    origin = app_origin(args)
    terms = args.terms_url or (f"{origin}/terms" if origin else None)
    privacy = args.privacy_url or (f"{origin}/privacy" if origin else None)
    if terms:
        bp["terms_of_service_url"] = terms
    if privacy:
        bp["privacy_policy_url"] = privacy
    if bp:
        params["business_profile"] = bp
    if dry:
        print("# would create a customer portal configuration")
        return None
    return _plain(client.v1.billing_portal.configurations.create(params=params))["id"]


def webhook(client, url: str, dry: bool) -> tuple[str | None, str | None]:
    if not url.startswith("https://") or not url.rstrip("/").endswith("/billing/webhook"):
        raise SystemExit("--webhook-url must be https://<host>/billing/webhook")
    if dry:
        print(f"# would create webhook endpoint {url}")
        return None, None
    ep = _plain(client.v1.webhook_endpoints.create(params={
        "url": url, "enabled_events": list(sb.WEBHOOK_EVENTS), "api_version": sb.STRIPE_API_VERSION,
        "description": "AdPilot billing", "metadata": {"adpilot": "billing"}}))
    return ep.get("id"), ep.get("secret")


def run(argv=None, client=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--webhook-url")
    ap.add_argument("--terms-url")
    ap.add_argument("--privacy-url")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    check_key((os.environ.get("STRIPE_SECRET_KEY") or "").strip())
    client = client or _client()
    env: dict[str, str] = {}
    plan_prices: dict[str, list] = {}
    for item, spec in sb.catalog_items().items():
        pid = ensure_product(client, product_id(spec), spec["name"], args.dry_run, spec)
        price = ensure_price(client, item, spec, pid, args.dry_run)
        env[spec["env"]] = price
        if spec["kind"] == "plan":
            plan_prices.setdefault(pid, []).append(price)
    env.update(overage(client, args.dry_run))
    conf = portal_config(client, plan_prices, args, args.dry_run)
    if conf:
        env["STRIPE_PORTAL_CONFIGURATION"] = conf
    secret = None
    if args.webhook_url:
        _wid, secret = webhook(client, args.webhook_url, args.dry_run)
    print("# --- AdPilot Stripe env (TEST mode) — set these on the backend ---")
    for k in sorted(env):
        print(f"{k}={env[k]}")
    if secret:
        print("# webhook signing secret — shown once; put it in your secret manager, not in git:")
        print(f"STRIPE_WEBHOOK_SECRET={secret}")
    print("# Also: Settings > Tax: enable Stripe Tax with ADD's origin address and OSS registration;")
    print("# Settings > Public details: Terms of service URL (Checkout requires the terms box unless")
    print("# STRIPE_REQUIRE_TOS=0) and Privacy policy URL;")
    print("# Settings > Billing > Subscriptions: Smart Retries + failed-payment emails.")
    return env


if __name__ == "__main__":
    run()
