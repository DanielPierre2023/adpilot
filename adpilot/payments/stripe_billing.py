"""Stripe billing on ADD Individual Solutions Ltd's own Stripe account (a direct
account, not Connect).

What this module does
---------------------
* **Checkout** (:func:`create_checkout`): a hosted Stripe Checkout Session for a plan
  subscription (monthly or annual), a one-time pack (credits, publishes) or a
  recurring add-on (extra brand, extra seat). Stripe Tax computes VAT
  (``automatic_tax``), VAT IDs are collected (``tax_id_collection``), the billing
  address is required, promotion codes are allowed. Business and Agency get a
  one-time 14-day card trial. A customer that already has a plan subscription is
  sent to the Customer Portal's "confirm update" flow instead of a second
  subscription.
* **Customer Portal** (:func:`create_portal`): plan switch, cancel, payment method,
  invoices.
* **Webhook** (:func:`handle_webhook`): verifies ``Stripe-Signature`` over the raw
  body (HMAC-SHA256, 5-minute tolerance), processes each ``event.id`` once
  (``stripe_events`` platform records + an atomic claim counter) and maps events to
  :mod:`adpilot.entitlements`:

  ==========================================  ===========================================
  ``checkout.session.completed`` /            one-time purchase -> ``entitlements.grant``
  ``checkout.session.async_payment_succeeded``  (idempotent per session); links customer
  ``customer.subscription.created|updated``   status (active / trialing / past_due), a
                                              mid-period plan switch, add-on quantities
  ``customer.subscription.deleted|paused``    back to Free (read-only for paid features)
  ``invoice.paid``                            ``entitlements.start_period`` (resets the
                                              included allowance) on create / renewal
  ``invoice.payment_failed``                  ``past_due`` + grace (accounts.assert_active)
  ``charge.refunded``                         claws back what the refunded purchase granted
  ``charge.dispute.created``                  claws back + puts the account on hold
  ``customer.subscription.trial_will_end``    reminder email
  ==========================================  ===========================================

* **Summary** (:func:`summary`) and platform **MRR** (:func:`mrr_summary`) computed
  from the Stripe subscription data this module stores (never from plan labels).

Configuration (environment only — never the data store)
-------------------------------------------------------
``STRIPE_SECRET_KEY``       restricted or secret key of ADD's account (required)
``STRIPE_WEBHOOK_SECRET``   ``whsec_...`` of the webhook endpoint (required for /billing/webhook)
``STRIPE_PRICE_<PLAN>_<MONTHLY|ANNUAL>``  e.g. ``STRIPE_PRICE_CREATOR_MONTHLY=price_...``
``STRIPE_PRICE_PACK_<100|500|2000>``, ``STRIPE_PRICE_PUBLISHES_100``,
``STRIPE_PRICE_EXTRA_BRAND``, ``STRIPE_PRICE_EXTRA_SEAT``
                            Price IDs. Optional: when unset the price is found by its
                            lookup key (``adpilot_plan_creator_monthly`` ...), which
                            ``scripts/stripe_bootstrap.py`` sets.
``STRIPE_PORTAL_CONFIGURATION``  optional ``bpc_...`` portal configuration
``STRIPE_TRIAL_DAYS``       trial length for Business / Agency (default 14, 0 = off)
``STRIPE_REQUIRE_TOS``      default on: Checkout requires ticking the terms box (with
                            a link to /terms in the buyer's language). Needs a
                            terms-of-service URL under Stripe Settings > Public details
                            (https://<origin>/terms), else Checkout errors. ``0`` = off.
``ADPILOT_PUBLIC_ORIGIN``   success / cancel / return URLs

Storage (tenant records, adpilot/store/records.py)
--------------------------------------------------
* ``billing``/``stripe`` (account): customer id, plan subscription id + item,
  status, plan, interval, period, cancel-at-period-end, trial flags.
* ``stripe_subscriptions``/<sub id> (account): every subscription's items with
  unit amounts (source of MRR), status, period, the add-on quantity applied.
* ``stripe_payments``/<payment_intent> (account): what a one-time purchase granted,
  for refunds and disputes.
* ``stripe_customers``/<cus id> (platform): customer -> account.
* ``stripe_events``/<evt id> (platform): processed events; ``stripe_event_claims``
  counters make processing single-flight.

Security: the account an event acts on comes from our own customer -> account
mapping (created server-side at checkout), falling back to metadata we set
server-side; prices map to plans server-side only. Keys and payloads are never
logged.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional

_log = logging.getLogger("adpilot.payments.stripe")

STRIPE_API_VERSION = "2026-11-18.endive"     # the version stripe==17.1.0 pins
WEBHOOK_TOLERANCE_S = 300
MAX_WEBHOOK_BYTES = 512 * 1024
CURRENCY = "eur"
DEFAULT_TRIAL_DAYS = 14
TRIAL_PLANS = ("business", "agency")
PRICE_CACHE_TTL_S = 600
PROCESSING_LEASE_S = 300          # a webhook claim older than this is taken over

# store names
BILLING, BILLING_RID = "billing", "stripe"
SUBS = "stripe_subscriptions"
PAYMENTS = "stripe_payments"
INVOICES = "stripe_invoices"        # paid subscription invoices (amount + period), for withdrawals
CUSTOMERS = "stripe_customers"
EVENTS = "stripe_events"
EVENT_CLAIMS = "stripe_event_claims"

# Stripe subscription statuses
LIVE_STATUSES = ("active", "trialing", "past_due")          # still a customer
REVENUE_STATUSES = ("active", "past_due")                  # counts toward MRR
ENDED_STATUSES = ("canceled", "incomplete_expired", "paused")

INTERVALS = {"month": "MONTHLY", "year": "ANNUAL"}
ADDON_ENV = {"credits_100": "PACK_100", "credits_500": "PACK_500", "credits_2000": "PACK_2000",
             "publishes_100": "PUBLISHES_100", "extra_brand": "EXTRA_BRAND", "extra_seat": "EXTRA_SEAT"}
RECURRING_ADDONS = ("extra_brand", "extra_seat")            # monthly, per unit
MAX_QTY = {"extra_brand": 50, "extra_seat": 50}             # packs: 1..10

_ID_RE = re.compile(r"^[A-Za-z0-9_]{3,128}$")


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class BillingError(Exception):
    status_code = 400
    code = "billing"

    def __init__(self, detail: str, *, status_code: Optional[int] = None, code: Optional[str] = None):
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class NotConfigured(BillingError):
    status_code = 503
    code = "payments_not_configured"


class ProviderError(BillingError):
    status_code = 502
    code = "payments_provider_error"


class Conflict(BillingError):
    status_code = 409
    code = "billing_conflict"


class WebhookRejected(BillingError):
    status_code = 400
    code = "bad_signature"


# --------------------------------------------------------------------------- #
# Config + client
# --------------------------------------------------------------------------- #
def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def configured() -> bool:
    return bool(_env("STRIPE_SECRET_KEY"))


def webhook_configured() -> bool:
    return bool(_env("STRIPE_WEBHOOK_SECRET"))


def test_mode() -> Optional[bool]:
    k = _env("STRIPE_SECRET_KEY")
    if not k:
        return None
    return "_test_" in k


def _client():
    """A StripeClient for ADD's own account (no Stripe-Account header: not Connect)."""
    key = _env("STRIPE_SECRET_KEY")
    if not key:
        raise NotConfigured("payments are not configured yet — please try again later")
    from stripe import StripeClient

    return StripeClient(key, stripe_version=STRIPE_API_VERSION, max_network_retries=2)


def _plain(obj: Any) -> Any:
    """A Stripe response as plain dicts/lists (StripeObject is not a dict in v17)."""
    if obj is None:
        return None
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return obj


def _call(fn, *args, **kwargs):
    """Run one Stripe API call; any SDK error becomes ProviderError (no secrets logged)."""
    try:
        return _plain(fn(*args, **kwargs))
    except BillingError:
        raise
    except Exception as e:
        _log.error("stripe call failed: %s", type(e).__name__)
        msg = getattr(e, "user_message", None) or "the payment provider is unavailable — try again shortly"
        raise ProviderError(str(msg)[:300]) from None


def _store():
    from ..store import get_store

    return get_store()


def _platform() -> str:
    from ..store.records import PLATFORM

    return PLATFORM


def _now_iso(ts: Optional[float] = None) -> str:
    dt = datetime.fromtimestamp(ts, timezone.utc) if ts is not None else datetime.now(timezone.utc)
    return dt.isoformat(timespec="seconds")


def _norm(aid: Optional[str]) -> str:
    return (aid or "").strip().lower() or "default"


# --------------------------------------------------------------------------- #
# Catalog: what can be bought, and the Stripe Price behind each item
# --------------------------------------------------------------------------- #
def _ent():
    from .. import entitlements

    return entitlements


def plan_item(plan: str, interval: str) -> str:
    return f"plan:{plan}:{interval}"


def addon_item(addon: str) -> str:
    return f"addon:{addon}"


def catalog_items() -> dict[str, dict]:
    """Every purchasable item: key -> {kind, plan|addon, interval, env, lookup_key,
    amount (cents, ex VAT), recurring, name}. Amounts come from entitlements' approved
    catalog; Stripe stays the source of truth for what is actually charged."""
    ent = _ent()
    out: dict[str, dict] = {}
    for key in ent.PURCHASABLE_PLANS:
        p = ent.PLANS[key]
        for interval, suffix in INTERVALS.items():
            monthly = p["price_net_eur"] if interval == "month" else p["price_annual_month_eur"]
            if monthly is None:
                continue
            amount = int(round(monthly * 100)) * (12 if interval == "year" else 1)
            out[plan_item(key, interval)] = {
                "kind": "plan", "plan": key, "interval": interval, "recurring": True,
                "env": f"STRIPE_PRICE_{key.upper()}_{suffix}",
                "lookup_key": f"adpilot_plan_{key}_{suffix.lower()}",
                "amount": amount, "name": f"AdPilot {p['name']}",
            }
    for addon, spec in ent.ADDONS.items():
        rec = addon in RECURRING_ADDONS
        out[addon_item(addon)] = {
            "kind": "addon", "addon": addon, "interval": "month" if rec else None, "recurring": rec,
            "grants": spec["grants"], "qty": spec["qty"],
            "env": f"STRIPE_PRICE_{ADDON_ENV[addon]}", "lookup_key": f"adpilot_addon_{addon}",
            "amount": int(round(spec["price_eur"] * 100)), "name": _addon_name(addon, spec),
        }
    return out


def product_description(spec: dict) -> str:
    """The one-line description the Stripe product carries (what the plan or add-on
    includes), so Stripe's catalogue, invoices and the customer portal show the same
    level as the landing page and the studio. Plain ASCII punctuation, under 400 chars."""
    ent = _ent()
    if spec["kind"] != "plan":
        g, q = spec["grants"], spec["qty"]
        return {"credits": f"{q} AdPilot credits, one-time; they never expire while the account is active.",
                "publishes": f"{q} extra publishes, one-time.",
                "brands": "One extra brand on the current plan, per month.",
                "seats": "One extra seat on the current plan, per month."}.get(g, spec["name"])
    p = ent.PLANS[spec["plan"]]
    f = p["features"]

    def n(v, unit):
        if v < 0:
            return unit + " without a fixed limit (fair use)"
        return f"{v} {unit[:-1] if v == 1 and unit.endswith('s') and ' ' not in unit else unit}"

    parts = [f"{n(p['credits'], 'credits')} and {n(p['publishes'], 'publishes')} per month; "
             f"{n(p['brands'], 'brands')}, {n(p['seats'], 'seats')}"]
    tools = ["Video"] if p["video"] else []
    if p["byo"]:
        tools.append("own API keys")
    if f["cartoon"]:
        tools.append("cartoon style")
    if f["remix"]:
        tools.append("static ad remix")
    if f["clone"]:
        tools.append("video ad clone")
    if f["restyle"]:
        tools.append("own-ad restyle")
    if f["mascots"]:
        tools.append(n(f["mascots"], "mascots") + " per brand")
    if f["presenters"]:
        tools.append(n(f["presenters"], "presenters") + " per brand" + (", premium tier" if f["premium_presenter"] else ""))
    if f.get("twins"):
        tools.append(n(f["twins"], "twins") + " (own face and voice)")
    if f.get("agent_credits"):
        tools.append(n(f["agent_credits"], "Agent credits") + "/month" + (", Maxim tier" if f.get("agent_maxim") else "") + (" + note" if f.get("agent_daily") else ""))
    nets = list(p["paid_networks"])
    if nets:
        tools.append("paid ads on " + ("all networks" if len(nets) >= len(ent.ALL_NETWORKS) else ", ".join(nets)))
    if tools:
        parts.append("; ".join(tools))
    return (". ".join(parts) + ".")[:400]


def product_metadata(spec: dict) -> dict[str, str]:
    """Stripe product metadata mirroring the catalogue (strings, as Stripe stores them)."""
    ent = _ent()
    if spec["kind"] != "plan":
        return {"adpilot_grants": spec["grants"], "adpilot_qty": str(spec["qty"])}
    p = ent.PLANS[spec["plan"]]
    md = {"adpilot_plan": spec["plan"], "adpilot_credits": str(p["credits"]), "adpilot_publishes": str(p["publishes"]),
          "adpilot_brands": str(p["brands"]), "adpilot_seats": str(p["seats"]),
          "adpilot_video": "1" if p["video"] else "0", "adpilot_byo_cap": str(p["byo_gen_cap"])}
    for k in ent.FEATURE_KEYS:
        v = p["features"][k]
        md["adpilot_" + k] = str(int(v)) if not isinstance(v, bool) else ("1" if v else "0")
    return md


def _addon_name(addon: str, spec: dict) -> str:
    return {"credits": f"AdPilot {spec['qty']} credits", "publishes": f"AdPilot +{spec['qty']} publishes",
            "brands": "AdPilot extra brand", "seats": "AdPilot extra seat"}.get(spec["grants"], addon)


_PRICE_LOCK = threading.Lock()
_PRICE_CACHE: dict = {"by_item": {}, "by_price": {}}


def reset_price_cache() -> None:
    with _PRICE_LOCK:
        _PRICE_CACHE["by_item"].clear()
        _PRICE_CACHE["by_price"].clear()


def price_id_for(item: str) -> str:
    """The Stripe Price ID for a catalog item: env var first, else the active Price with
    the item's lookup key (cached 10 minutes). NotConfigured if neither exists."""
    spec = catalog_items().get(item)
    if not spec:
        raise BillingError("that item can't be purchased")
    pid = _env(spec["env"])
    if pid:
        return pid
    now = time.time()
    with _PRICE_LOCK:
        hit = _PRICE_CACHE["by_item"].get(item)
        if hit and now - hit[1] < PRICE_CACHE_TTL_S:
            return hit[0]
    res = _call(_client().v1.prices.list, params={"lookup_keys": [spec["lookup_key"]], "active": True, "limit": 1})
    data = (res or {}).get("data") or []
    if not data:
        raise NotConfigured(f"this purchase isn't set up yet ({spec['env']} / lookup key {spec['lookup_key']})")
    pid = data[0]["id"]
    with _PRICE_LOCK:
        _PRICE_CACHE["by_item"][item] = (pid, now)
        _PRICE_CACHE["by_price"][pid] = item
    return pid


def item_for_price(price: Any, *, account_id: Optional[str] = None, allow_api: bool = True) -> Optional[str]:
    """Map a Stripe price (object or id) back to our catalog item — server side only.
    Order: env Price IDs, lookup key, cache, prices seen on the account's stored
    subscriptions, then (optionally) one API lookup. None = not one of ours."""
    if not price:
        return None
    pid = price if isinstance(price, str) else price.get("id")
    lk = None if isinstance(price, str) else price.get("lookup_key")
    items = catalog_items()
    for key, spec in items.items():
        if pid and _env(spec["env"]) == pid:
            return key
    if lk:
        for key, spec in items.items():
            if spec["lookup_key"] == lk:
                return key
    with _PRICE_LOCK:
        hit = _PRICE_CACHE["by_price"].get(pid)
    if hit:
        return hit
    if account_id and pid:
        try:
            for rec in _store().list_records(SUBS, _norm(account_id), limit=50):
                for it in rec.get("items") or []:
                    if it.get("priceId") == pid and it.get("item"):
                        return it["item"]
        except Exception as e:
            _log.warning("subscription lookup for a price failed: %s", type(e).__name__)
    if allow_api and pid and isinstance(price, str) and configured():
        try:
            p = _call(_client().v1.prices.retrieve, pid)
        except BillingError:
            return None
        if p and p.get("lookup_key"):
            for key, spec in items.items():
                if spec["lookup_key"] == p["lookup_key"]:
                    with _PRICE_LOCK:
                        _PRICE_CACHE["by_price"][pid] = key
                    return key
    return None


# --------------------------------------------------------------------------- #
# Account <-> customer
# --------------------------------------------------------------------------- #
def billing_record(account_id: Optional[str]) -> dict:
    try:
        return _store().get_record(BILLING, BILLING_RID, _norm(account_id)) or {}
    except Exception as e:
        raise BillingError("the billing store is unavailable — try again shortly", status_code=503,
                           code="store_unavailable") from e


_SAVE_LOCKS: dict = {}
_SAVE_LOCKS_GUARD = threading.Lock()


def _account_lock(aid: str) -> threading.Lock:
    with _SAVE_LOCKS_GUARD:
        lk = _SAVE_LOCKS.get(aid)
        if lk is None:
            if len(_SAVE_LOCKS) > 10_000:
                _SAVE_LOCKS.clear()
            lk = _SAVE_LOCKS[aid] = threading.Lock()
        return lk


BILLING_LOCKS = "billing_locks"
STORE_LOCK_BUCKET_S = 30          # a holder that died frees the lock within this window
STORE_LOCK_WAIT_S = 5.0           # then 503: Stripe retries the webhook later


def _store_lock(aid: str) -> Optional[str]:
    """Take the account's billing lock in the STORE, so uvicorn workers and container
    instances serialise too (the thread lock covers only this process). A counter
    ``held`` under a time-bucketed id is the mutex: the caller that raises it to 1
    holds it. Returns the id to release, or None when the store has no counters."""
    end = time.monotonic() + STORE_LOCK_WAIT_S
    while True:
        rid = f"save:{int(time.time() // STORE_LOCK_BUCKET_S)}"
        try:
            n = _store().add_counter(BILLING_LOCKS, rid, "held", 1, aid)
        except Exception as e:
            _log.warning("billing store lock unavailable (%s); process lock only", type(e).__name__)
            return None
        if int(n) == 1:
            return rid
        try:
            _store().add_counter(BILLING_LOCKS, rid, "held", -1, aid)
        except Exception:
            pass
        if time.monotonic() >= end:
            raise BillingError("billing is busy for this account — try again shortly", status_code=503,
                               code="billing_busy")
        time.sleep(0.05)


def _store_unlock(aid: str, rid: Optional[str]) -> None:
    if rid is None:
        return
    try:
        _store().add_counter(BILLING_LOCKS, rid, "held", -1, aid)
    except Exception as e:
        _log.warning("billing store lock release failed (%s)", type(e).__name__)


def _save_billing(account_id: str, **changes) -> dict:
    """Merge ``changes`` into the account's billing record. The read-modify-write is
    serialised per account (a thread lock in this process plus a store-level lock
    across processes and instances), so webhook events Stripe delivers at the same
    time (checkout.session.completed + customer.subscription.created + invoice.paid)
    don't overwrite each other's fields."""
    aid = _norm(account_id)
    with _account_lock(aid):
        held = _store_lock(aid)
        try:
            cur = billing_record(aid)
            cur.update(changes)
            for k in ("id", "accountId", "updatedAt"):
                cur.pop(k, None)
            return _store().put_record(BILLING, BILLING_RID, cur, aid)
        finally:
            _store_unlock(aid, held)


def account_for_customer(customer_id: Optional[str]) -> Optional[str]:
    if not customer_id or not _ID_RE.match(str(customer_id)):
        return None
    rec = _store().get_record(CUSTOMERS, customer_id, _platform())
    return (rec or {}).get("account")


def _link_customer(account_id: str, customer_id: str) -> None:
    aid = _norm(account_id)
    if not customer_id or not _ID_RE.match(customer_id):
        return
    s = _store()
    if not (s.get_record(CUSTOMERS, customer_id, _platform()) or {}).get("account"):
        s.put_record(CUSTOMERS, customer_id, {"account": aid}, _platform())
    if billing_record(aid).get("customerId") != customer_id:
        _save_billing(aid, customerId=customer_id)


def ensure_customer(account_id: str, user: Optional[dict]) -> str:
    """The account's Stripe Customer, created once (metadata.accountId). Concurrent
    first purchases share one customer through a deterministic idempotency key."""
    aid = _norm(account_id)
    cid = billing_record(aid).get("customerId")
    if cid:
        return cid
    from .. import accounts

    params = {"metadata": {"accountId": aid}, "name": accounts.tenant_name(aid)[:200]}
    email = ((user or {}).get("email") or "").strip()
    if email:
        params["email"] = email[:200]
    cus = _call(_client().v1.customers.create, params=params,
                options={"idempotency_key": f"adpilot-customer-{aid}"})
    cid = cus["id"]
    _link_customer(aid, cid)
    return cid


def _resolve_account(obj: dict, customer_id: Optional[str] = None) -> Optional[str]:
    """Which account an event object belongs to: our customer mapping first, then the
    metadata we set server-side. The account must exist."""
    from .. import accounts

    cid = customer_id or obj.get("customer")
    if isinstance(cid, dict):
        cid = cid.get("id")
    aid = account_for_customer(cid) if cid else None
    meta = (obj.get("metadata") or {}).get("accountId") or obj.get("client_reference_id")
    if not meta:
        sd = ((obj.get("parent") or {}).get("subscription_details") or {})
        meta = (sd.get("metadata") or {}).get("accountId")
    if aid:
        if meta and _norm(meta) != aid:
            _log.warning("stripe object %s: metadata account differs from the customer mapping; "
                         "using the mapping", obj.get("id"))
        return aid
    if not meta:
        return None
    aid = _norm(meta)
    if aid == "default" or not accounts.get_tenant(aid):
        return None
    if cid:
        _link_customer(aid, cid)
    return aid


# --------------------------------------------------------------------------- #
# Checkout + portal
# --------------------------------------------------------------------------- #
def _trial_days() -> int:
    try:
        return max(0, min(60, int(_env("STRIPE_TRIAL_DAYS") or DEFAULT_TRIAL_DAYS)))
    except ValueError:
        return DEFAULT_TRIAL_DAYS


def plan_subscription(account_id: str) -> Optional[dict]:
    """The account's live plan subscription record, if any."""
    rec = billing_record(account_id)
    sid = rec.get("planSubscriptionId")
    if not sid:
        return None
    sub = _store().get_record(SUBS, sid, _norm(account_id))
    if sub and sub.get("status") in LIVE_STATUSES:
        return sub
    return None


def _withdrawal_text(lang: Optional[str] = None) -> str:
    """The Checkout submit-button message in the customer's language (English when it is
    unknown): the express request to start at once and what withdrawing within 14 days
    costs (only the period used / credits consumed), plus the VAT sentence. The text
    lives in adpilot/legal_texts.py, shared with the terms and the emails."""
    from .. import legal_texts

    return legal_texts.checkout_submit(lang)


def require_tos() -> bool:
    """Checkout requires ticking the terms box unless ``STRIPE_REQUIRE_TOS`` is 0/false/no.
    Stripe needs a terms-of-service URL under Settings > Public details for this."""
    return _env("STRIPE_REQUIRE_TOS").lower() not in ("0", "false", "no", "off")


def checkout_locale(lang: Optional[str]) -> Optional[str]:
    """One of our five UI languages from a client-supplied tag, or None."""
    from .. import legal_texts

    raw = str(lang or "").strip()
    if not raw:
        return None
    code = legal_texts.norm_lang(raw)
    return code if raw.lower().startswith(code) else None


def create_checkout(account_id: str, user: Optional[dict], origin: str, *, plan: Optional[str] = None,
                    interval: str = "month", addon: Optional[str] = None, quantity: int = 1,
                    locale: Optional[str] = None) -> dict:
    """A Stripe Checkout Session (or, for a plan change on an existing subscription, a
    Customer Portal "confirm update" session). Returns ``{url, id, mode}``. ``locale``
    is the studio's UI language: Checkout, its consent text and the confirmation email
    use it (and it is kept as the account's billing language)."""
    ent = _ent()
    aid = _norm(account_id)
    locale = checkout_locale(locale)
    if aid == "default":
        raise BillingError("the house workspace isn't billed", status_code=400, code="not_billable")
    if not configured():
        raise NotConfigured("payments are not configured yet — please try again later")
    origin = origin.rstrip("/")
    success = f"{origin}/app?billing=success#billing"
    cancel = f"{origin}/app?billing=cancel#billing"
    meta = {"accountId": aid}
    if plan:
        plan = ent.canonical_plan(plan) if plan in ent.PLANS or plan in ent.PLAN_ALIASES else plan
        if not ent.is_purchasable(plan):
            raise BillingError("that plan can't be bought online — contact sales for Enterprise",
                               code="not_purchasable")
        if interval not in INTERVALS:
            raise BillingError("interval must be 'month' or 'year'")
        item = plan_item(plan, interval)
        price = price_id_for(item)
        current = plan_subscription(aid)
        if current:
            return _portal_switch(aid, current, price, plan, interval, origin)
        brec = billing_record(aid)
        cid = ensure_customer(aid, user)
        sub_data: dict = {"metadata": {**meta, "kind": "plan", "plan": plan, "interval": interval}}
        days = _trial_days()
        trial = bool(days and plan in TRIAL_PLANS and not brec.get("trialUsed") and not brec.get("hadSubscription"))
        if trial:
            sub_data["trial_period_days"] = days
            sub_data["trial_settings"] = {"end_behavior": {"missing_payment_method": "cancel"}}
        params = {
            "mode": "subscription", "customer": cid, "client_reference_id": aid,
            "line_items": [{"price": price, "quantity": 1}],
            "metadata": {**meta, "kind": "plan", "plan": plan, "interval": interval},
            "subscription_data": sub_data,
            "payment_method_collection": "always",
        }
        mode_key = f"plan-{plan}-{interval}-{int(trial)}"
    elif addon:
        if addon not in ent.ADDONS:
            raise BillingError("unknown add-on")
        lim = MAX_QTY.get(addon, 10)
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            raise BillingError("quantity must be a whole number") from None
        if not 1 <= quantity <= lim:
            raise BillingError(f"quantity must be between 1 and {lim}")
        item = addon_item(addon)
        price = price_id_for(item)
        spec = ent.ADDONS[addon]
        cid = ensure_customer(aid, user)
        amd = {**meta, "kind": "addon", "addon": addon, "quantity": str(quantity)}
        if addon in RECURRING_ADDONS:
            if not plan_subscription(aid):
                raise BillingError(f"extra {spec['grants']} need a paid plan — choose a plan first",
                                   status_code=402, code="needs_paid_plan")
            params = {"mode": "subscription", "customer": cid, "client_reference_id": aid,
                      "line_items": [{"price": price, "quantity": quantity}],
                      "metadata": amd, "subscription_data": {"metadata": amd}}
        else:
            params = {"mode": "payment", "customer": cid, "client_reference_id": aid,
                      "line_items": [{"price": price, "quantity": quantity}],
                      "metadata": amd, "payment_intent_data": {"metadata": amd},
                      "invoice_creation": {"enabled": True, "invoice_data": {"metadata": amd}}}
        mode_key = f"addon-{addon}-{quantity}"
    else:
        raise BillingError("choose a plan or an add-on")
    params.update({
        "success_url": success, "cancel_url": cancel,
        "automatic_tax": {"enabled": True},
        "tax_id_collection": {"enabled": True},
        "billing_address_collection": "required",
        "customer_update": {"address": "auto", "name": "auto"},
        "allow_promotion_codes": True,
        "locale": locale or "auto",
        "custom_text": {"submit": {"message": _withdrawal_text(locale)}},
    })
    if require_tos():
        from .. import legal_texts

        params["consent_collection"] = {"terms_of_service": "required"}
        params["custom_text"]["terms_of_service_acceptance"] = {"message": legal_texts.checkout_tos(origin, locale)}
    if locale and billing_record(aid).get("locale") != locale:
        _save_billing(aid, locale=locale)
    # one session per (account, item, user) per minute: a double click reuses it
    who = ((user or {}).get("id") or "anon")[:32]
    idem = f"adpilot-checkout-{aid}-{who}-{mode_key}-{int(time.time() // 60)}"
    sess = _call(_client().v1.checkout.sessions.create, params=params, options={"idempotency_key": idem})
    if plan:
        _expire_other_plan_checkout(aid, sess.get("id"))
    return {"url": sess.get("url"), "id": sess.get("id"), "mode": params["mode"]}


def _expire_other_plan_checkout(aid: str, new_id: Optional[str]) -> None:
    """Only one open plan Checkout per account: an older open session (another tab,
    an earlier click) is expired so the customer can't end up paying for two plan
    subscriptions. Best-effort: an already completed / expired session is fine."""
    old = billing_record(aid).get("openPlanCheckout")
    if old and old != new_id and _ID_RE.match(str(old)):
        try:
            _call(_client().v1.checkout.sessions.expire, old)
        except Exception as e:          # completed / already expired: nothing to do
            _log.info("previous checkout %s not expired: %s", old, type(e).__name__)
    if new_id and _ID_RE.match(str(new_id)) and old != new_id:
        _save_billing(aid, openPlanCheckout=new_id)


def _portal_switch(aid: str, current: dict, price: str, plan: str, interval: str, origin: str) -> dict:
    """An existing subscriber changes plan through the portal's confirm screen
    (proration, 3-D Secure and payment failures handled by Stripe)."""
    if current.get("plan") == plan and current.get("interval") == interval:
        raise Conflict("you're already on this plan")
    item_id = current.get("planItemId")
    flow = None
    if item_id and len(current.get("items") or []) == 1:
        flow = {"type": "subscription_update_confirm",
                "subscription_update_confirm": {"subscription": current["id"],
                                                "items": [{"id": item_id, "price": price, "quantity": 1}]},
                "after_completion": {"type": "redirect",
                                     "redirect": {"return_url": f"{origin}/app?billing=updated#billing"}}}
    out = create_portal(aid, origin, flow=flow)
    out["mode"] = "portal"
    return out


def create_portal(account_id: str, origin: str, *, flow: Optional[dict] = None) -> dict:
    aid = _norm(account_id)
    cid = billing_record(aid).get("customerId")
    if not cid:
        raise BillingError("there's no billing account yet — choose a plan first", status_code=404,
                           code="no_customer")
    params: dict = {"customer": cid, "return_url": f"{origin.rstrip('/')}/app#billing"}
    conf = _env("STRIPE_PORTAL_CONFIGURATION")
    if conf:
        params["configuration"] = conf
    if flow:
        params["flow_data"] = flow
    sess = _call(_client().v1.billing_portal.sessions.create, params=params)
    return {"url": sess.get("url"), "id": sess.get("id")}


def create_cancel_portal(account_id: str, origin: str) -> dict:
    """The portal opened on "cancel subscription" for the account's plan subscription
    (the visible cancel path, e.g. Germany's BGB s. 312k). 404 without one."""
    aid = _norm(account_id)
    sub = plan_subscription(aid)
    if not sub or not _ID_RE.match(str(sub.get("id") or "")):
        raise BillingError("there's no subscription to cancel", status_code=404, code="no_subscription")
    flow = {"type": "subscription_cancel", "subscription_cancel": {"subscription": sub["id"]},
            "after_completion": {"type": "redirect",
                                 "redirect": {"return_url": f"{origin.rstrip('/')}/app?billing=updated#billing"}}}
    return create_portal(aid, origin, flow=flow)


# --------------------------------------------------------------------------- #
# Summary (GET /billing/summary) and platform MRR
# --------------------------------------------------------------------------- #
def invoices(account_id: str, limit: int = 12) -> list[dict]:
    cid = billing_record(account_id).get("customerId")
    if not cid or not configured():
        return []
    res = _call(_client().v1.invoices.list, params={"customer": cid, "limit": max(1, min(24, limit))})
    out = []
    for inv in (res or {}).get("data") or []:
        out.append({
            "id": inv.get("id"), "number": inv.get("number"), "status": inv.get("status"),
            "total": inv.get("total"), "tax": _invoice_tax(inv), "currency": inv.get("currency"),
            "created": inv.get("created"),
            "hosted_invoice_url": _https(inv.get("hosted_invoice_url")),
            "invoice_pdf": _https(inv.get("invoice_pdf")),
        })
    return out


def _invoice_tax(inv: dict) -> Optional[int]:
    t = inv.get("tax")
    if isinstance(t, int):
        return t
    amounts = inv.get("total_taxes") or inv.get("total_tax_amounts") or []
    try:
        return sum(int(a.get("amount", 0)) for a in amounts)
    except Exception:
        return None


def _https(u: Any) -> Optional[str]:
    """Only Stripe-hosted https links reach the browser."""
    if not isinstance(u, str) or not u.startswith("https://"):
        return None
    host = u[8:].split("/", 1)[0].lower()
    return u if host == "stripe.com" or host.endswith(".stripe.com") else None


def _publishes_meter(aid: str, pubs: dict) -> dict:
    """The publishes meter, with the posts already scheduled (queued or held) counted
    in the billing period each one goes live in.

    * ``scheduled``: posts going live this period; each holds a publish until then.
    * ``available``: what a new post going live this period can still use (the
      remaining publishes minus this period's holds).
    * ``later``: one entry per later period with posts in it, ``{start, end,
      scheduled, allowance, available}`` (a later period's room is the plan's
      allowance for it); ``scheduled_later`` is their total."""
    out = dict(pubs or {})
    scheduled, held, later = 0, 0, []
    try:
        from .. import entitlements
        from ..publish import scheduler

        by = scheduler.committed_by_window(aid)
        if not out.get("unlimited"):
            cur = entitlements.publish_window(aid)
            ce = entitlements._key_epoch(cur["key"]) or 0
            held = entitlements.publish_held(aid, cur["key"])
            for key in sorted(by, key=lambda k: entitlements._key_epoch(k) or 0):
                ep = entitlements._key_epoch(key) or 0
                room = entitlements.window_room(aid, key) if ep > ce else None
                if room is None or room["current"]:
                    # this period (or an earlier one whose posts now go out in this one)
                    scheduled += by[key]["n"]
                    held += by[key]["unheld"] if key == cur["key"] else by[key]["n"]
                    continue
                later.append({"start": room["start"], "end": room["end"], "scheduled": by[key]["n"],
                              "allowance": room["cap"], "available": max(0, room["available"] - by[key]["unheld"])})
        else:
            scheduled = sum(v["n"] for v in by.values())
    except Exception as e:                      # store hiccup: show the meter without it
        _log.warning("billing summary: scheduled count unavailable (%s)", type(e).__name__)
    out["scheduled"] = scheduled
    rem = out.get("remaining")
    out["available"] = None if rem is None else max(0, int(rem) - max(held, 0))
    out["later"] = later
    out["scheduled_later"] = sum(x["scheduled"] for x in later)
    return out


def summary(account_id: str, *, include_invoices: bool = True) -> dict:
    from .. import accounts

    ent = _ent()
    aid = _norm(account_id)
    acct = accounts.get_or_create(aid)
    snap = ent.snapshot(aid)
    rec = billing_record(aid)
    sub = plan_subscription(aid) if rec.get("planSubscriptionId") else None
    try:
        from ..store import get_store

        brands_used = len([b for b in get_store().list_brands(account_id=aid)])
    except Exception:
        brands_used = None
    try:
        from ..users import list_users

        seats_used = len(list_users(account_id=aid))
    except Exception:
        seats_used = None
    inv: list = []
    inv_error = None
    if include_invoices:
        try:
            inv = invoices(aid)
        except BillingError as e:
            inv_error = e.detail
    addons = {}
    try:
        for s in _store().list_records(SUBS, aid, limit=50):
            if s.get("status") in LIVE_STATUSES:
                for it in s.get("items") or []:
                    a = (it.get("item") or "").split(":", 1)
                    if a[0] == "addon":
                        addons[a[1]] = addons.get(a[1], 0) + int(it.get("quantity") or 0)
    except Exception:
        pass
    from ..email_verify import status as _ev_status

    return {
        "account": aid, "plan": snap["plan"], "plan_name": snap["plan_name"],
        "status": acct.get("status"), "on_hold": bool(acct.get("adminHold")),
        "pastDueSince": acct.get("pastDueSince"),
        "periodStart": snap["periodStart"], "periodEnd": snap["periodEnd"],
        "subscription": None if not sub else {
            "id": sub.get("id"), "status": sub.get("status"), "interval": sub.get("interval"),
            "currentPeriodEnd": sub.get("currentPeriodEnd"), "cancelAtPeriodEnd": bool(sub.get("cancelAtPeriodEnd")),
            "trialEnd": sub.get("trialEnd"),
        },
        "meters": {
            "credits": snap["credits"], "publishes": _publishes_meter(aid, snap["publishes"]), "byo": snap["byo"],
            "brands": {"used": brands_used, "limit": snap["limits"]["brands"]},
            "seats": {"used": seats_used, "limit": snap["limits"]["seats"]},
            "agent": snap["agent"],
        },
        "limits": snap["limits"],
        "trial": snap.get("trial") or {"capped": False},
        "addons": addons,
        "has_customer": bool(rec.get("customerId")),
        "trial_available": bool(not rec.get("trialUsed") and not rec.get("hadSubscription") and _trial_days()),
        "trial_days": _trial_days(),
        "payments_configured": configured(),
        # the platform operator's own (house) workspace is never billed: no checkout there
        "billable": aid != "default",
        "overage": _overage_view(aid),
        "email": _ev_status(aid),
        "invoices": inv, "invoices_error": inv_error,
    }


def _overage_view(aid: str) -> Optional[dict]:
    try:
        from .. import billing_overage

        return billing_overage.view(aid)
    except Exception as e:                      # never break the summary over it
        _log.warning("billing summary: overage unavailable (%s)", type(e).__name__)
        return None


def mrr_summary() -> dict:
    """Platform MRR from the Stripe subscription items this module stored (unit amount
    x quantity, annual / 12), net of VAT and before discounts. Trials don't count."""
    try:
        rows = _store().list_all_records(SUBS, limit=1000)
    except Exception as e:
        _log.error("mrr: subscription scan failed: %s", type(e).__name__)
        return {"source": "stripe", "available": False}
    by_plan: dict = {}
    addons_cents = 0
    total = 0
    counts = {"active": 0, "trialing": 0, "past_due": 0, "canceled": 0}
    other_currency = 0
    for r in rows:
        st = r.get("status")
        if st in counts:
            counts[st] += 1
        if st not in REVENUE_STATUSES:
            continue
        for it in r.get("items") or []:
            if (it.get("currency") or CURRENCY) != CURRENCY:
                other_currency += 1
                continue
            unit = int(it.get("unitAmount") or 0) * max(1, int(it.get("quantity") or 1))
            n = max(1, int(it.get("intervalCount") or 1))
            monthly = unit / (12 * n) if it.get("interval") == "year" else unit / n
            total += monthly
            key = (it.get("item") or "").split(":")
            if key[0] == "plan" and len(key) > 1:
                by_plan[key[1]] = by_plan.get(key[1], 0) + monthly
            else:
                addons_cents += monthly
    return {"source": "stripe", "available": True, "mrr_eur": round(total / 100, 2),
            "arr_eur": round(total * 12 / 100, 2),
            "by_plan_eur": {k: round(v / 100, 2) for k, v in by_plan.items()},
            "addons_eur": round(addons_cents / 100, 2), "subscriptions": counts,
            "non_eur_items": other_currency, "truncated": len(rows) >= 1000}


# --------------------------------------------------------------------------- #
# Webhook: verification + single-flight processing
# --------------------------------------------------------------------------- #
def verify_and_parse(raw: bytes, sig_header: Optional[str]) -> dict:
    """Verify ``Stripe-Signature`` over the raw body (v1 HMAC-SHA256, 300 s tolerance)
    and return the event as a dict. Raises NotConfigured / WebhookRejected."""
    secret = _env("STRIPE_WEBHOOK_SECRET")
    if not secret:
        raise NotConfigured("webhook secret not configured")
    if len(raw) > MAX_WEBHOOK_BYTES:
        raise WebhookRejected("payload too large", status_code=413, code="too_large")
    import stripe

    try:
        stripe.WebhookSignature.verify_header(raw, sig_header, secret, tolerance=WEBHOOK_TOLERANCE_S)
    except stripe.SignatureVerificationError:
        raise WebhookRejected("invalid signature") from None
    try:
        event = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise WebhookRejected("invalid payload", code="bad_payload") from None
    if not isinstance(event, dict) or event.get("object") != "event" or not _ID_RE.match(str(event.get("id") or "")):
        raise WebhookRejected("invalid payload", code="bad_payload")
    return event


def handle_webhook(raw: bytes, sig_header: Optional[str]) -> tuple[int, dict]:
    """The whole webhook: verify, dedupe, process. Returns (status, body). A failure
    while processing answers 500 so Stripe retries; the claim is released."""
    try:
        event = verify_and_parse(raw, sig_header)
    except BillingError as e:
        return e.status_code, {"detail": e.detail}
    return process_event(event)


def process_event(event: dict) -> tuple[int, dict]:
    eid = event["id"]
    s = _store()
    plat = _platform()
    try:
        prev = s.get_record(EVENTS, eid, plat)
        if prev and prev.get("status") in ("done", "ignored"):
            return 200, {"received": True, "duplicate": True}
        n = s.add_counter(EVENT_CLAIMS, eid, "n", 1, plat)
    except Exception as e:
        _log.error("stripe webhook: store unavailable: %s", type(e).__name__)
        return 503, {"detail": "store unavailable"}
    etype = str(event.get("type") or "")
    if n > 1:
        # another delivery is being processed right now (or just finished); a claim
        # whose worker died is taken over after PROCESSING_LEASE_S
        prev = s.get_record(EVENTS, eid, plat) or {}
        if prev.get("status") in ("done", "ignored"):
            return 200, {"received": True, "duplicate": True}
        started = float(prev.get("startedAt") or 0)
        # no marker at all: the claimer died between claiming and marking; Stripe's
        # retries are minutes apart, so the third delivery takes over
        busy = (time.time() - started < PROCESSING_LEASE_S) if started else n < 3
        if busy:
            return 409, {"detail": "event is being processed"}
        _log.warning("stripe webhook %s: taking over a stale processing claim", eid)
    s.put_record(EVENTS, eid, {"type": etype, "status": "processing", "startedAt": time.time(),
                               "created": event.get("created")}, plat)
    try:
        status, note, aid = _dispatch(event)
    except Exception as e:
        _log.error("stripe webhook %s (%s) failed: %s: %s", eid, etype, type(e).__name__, str(e)[:200])
        try:
            s.put_record(EVENTS, eid, {"type": etype, "status": "failed", "error": type(e).__name__,
                                       "created": event.get("created"), "processedAt": _now_iso()}, plat)
            s.set_counter(EVENT_CLAIMS, eid, "n", 0, plat)
        except Exception:
            pass
        return 500, {"detail": "processing failed"}
    s.put_record(EVENTS, eid, {"type": etype, "status": status, "note": note[:300], "account": aid,
                               "created": event.get("created"), "livemode": bool(event.get("livemode")),
                               "processedAt": _now_iso()}, plat)
    return 200, {"received": True, "status": status}


def _dispatch(event: dict) -> tuple[str, str, Optional[str]]:
    etype = event.get("type") or ""
    obj = ((event.get("data") or {}).get("object")) or {}
    handler = _HANDLERS.get(etype)
    if not handler:
        return "ignored", f"unhandled type {etype}", None
    return handler(event, obj)


# --------------------------------------------------------------------------- #
# Event handlers -> (status, note, account)
# --------------------------------------------------------------------------- #
def _on_checkout_completed(event: dict, sess: dict):
    ent = _ent()
    aid = _resolve_account(sess)
    if not aid:
        return "ignored", "no account for this checkout session", None
    meta = sess.get("metadata") or {}
    _record_checkout_tax_id(aid, sess)
    if sess.get("mode") == "subscription":
        changes = {"hadSubscription": True}
        if billing_record(aid).get("openPlanCheckout") == sess.get("id"):
            changes["openPlanCheckout"] = None
        if meta.get("kind") == "plan" and meta.get("plan") in TRIAL_PLANS:
            changes["trialUsed"] = True          # a trial can be started once per account
        _save_billing(aid, **changes)
        sent = send_order_confirmation(aid, sess)
        return "done", "subscription checkout linked" + ("; confirmation emailed" if sent else ""), aid
    if sess.get("mode") != "payment":
        return "ignored", "unsupported checkout mode", aid
    if sess.get("payment_status") not in ("paid", "no_payment_required"):
        return "ignored", "payment not completed yet (async)", aid
    addon = meta.get("addon")
    if addon not in ent.ADDONS or addon in RECURRING_ADDONS:
        return "ignored", "not a one-time add-on", aid
    try:
        qty = max(1, min(10, int(meta.get("quantity") or 1)))
    except ValueError:
        qty = 1
    spec = ent.ADDONS[addon]
    units = spec["qty"] * qty
    ent.grant(aid, spec["grants"], units, kind="purchase", ref=f"checkout:{sess['id']}", actor="stripe",
              note=f"{addon} x{qty}")
    pi = sess.get("payment_intent")
    if isinstance(pi, dict):
        pi = pi.get("id")
    if pi and _ID_RE.match(pi):
        _store().put_record(PAYMENTS, pi, {"session": sess.get("id"), "addon": addon, "quantity": qty,
                                           "grants": spec["grants"], "units": units,
                                           "amountTotal": sess.get("amount_total"),
                                           "created": int(sess.get("created") or time.time()),
                                           "clawedBack": 0}, aid)
    sent = send_order_confirmation(aid, sess)
    return "done", f"granted {units} {spec['grants']}" + ("; confirmation emailed" if sent else ""), aid


ORDER_MAILS = "order_confirmations"


def _session_email(aid: str, sess: dict) -> str:
    cd = sess.get("customer_details") or {}
    em = str(cd.get("email") or sess.get("customer_email") or "").strip()
    if "@" in em:
        return em
    try:
        from .. import accounts
        from ..users import get_user_by_id

        owner = get_user_by_id((accounts.get_tenant(aid) or {}).get("ownerUserId")) or {}
        return str(owner.get("email") or "")
    except Exception:
        return ""


def send_order_confirmation(aid: str, sess: dict) -> bool:
    """The order confirmation on a durable medium (Consumer Rights Directive Art. 8(7)),
    sent ONCE per Checkout Session (a store counter claims it; the email provider gets an
    idempotency key too), in the account's billing language. Never fails the webhook."""
    sid = str(sess.get("id") or "")
    if not _ID_RE.match(sid):
        return False
    try:
        if int(_store().add_counter(ORDER_MAILS, sid, "n", 1, aid)) != 1:
            return False
    except Exception as e:
        _log.warning("order confirmation claim failed: %s", type(e).__name__)
        return False
    try:
        from .. import consent, email, legal_mail
        from ..media_urls import public_origin

        ent = _ent()
        meta = sess.get("metadata") or {}
        lang = billing_record(aid).get("locale") or sess.get("locale")
        kind = meta.get("kind")
        try:
            qty = max(1, int(meta.get("quantity") or 1))
        except ValueError:
            qty = 1
        interval = meta.get("interval") or "month"
        net = None
        if kind == "plan" and meta.get("plan") in ent.PLANS:
            p = ent.PLANS[meta["plan"]]
            item = legal_mail.item_label(lang, kind="plan", plan_name=p["name"], interval=interval)
            spec = catalog_items().get(plan_item(meta["plan"], interval)) or {}
            net, recurring = spec.get("amount"), True
        elif meta.get("addon") in ent.ADDONS:
            a = ent.ADDONS[meta["addon"]]
            item = legal_mail.item_label(lang, kind="addon", grants=a["grants"], units=a["qty"] * qty, quantity=qty)
            recurring, interval = meta["addon"] in RECURRING_ADDONS, "month"
        else:
            return False
        trial = _trial_days() if (kind == "plan" and meta.get("plan") in TRIAL_PLANS
                                  and not int(sess.get("amount_total") or 0)) else 0
        subject, text = legal_mail.order_confirmation(
            lang, item=item, recurring=recurring, interval=interval, amount_total=sess.get("amount_total"),
            amount_tax=((sess.get("total_details") or {}).get("amount_tax")), currency=sess.get("currency") or CURRENCY,
            trial_days=trial, net_cents=net, origin=public_origin(), terms_version=consent.versions()["terms"])
        to = _session_email(aid, sess)
        if not to:
            return False
        sent = bool(email.send(to, subject, text, idempotency_key=f"adpilot-order-{sid}"))
    except Exception as e:
        _log.warning("order confirmation for %s failed: %s", sid, type(e).__name__)
        sent = False
    if sent:
        _order_retry_done(sid)
    else:
        _order_retry_later(aid, sid, sess)
    return sent


ORDER_RETRY = "order_mail_retry"
ORDER_RETRY_MAX = 8


def _order_retry_later(aid: str, sid: str, sess: dict) -> None:
    """The confirmation could not be sent (provider outage): give the claim back and
    queue it for :func:`retry_order_confirmations` (the scheduler tick), since the
    webhook itself is already done and Stripe will not send it again."""
    try:
        s = _store()
        s.set_counter(ORDER_MAILS, sid, "n", 0, aid)
        prev = s.get_record(ORDER_RETRY, sid, _platform()) or {}
        keep = {k: sess.get(k) for k in ("id", "metadata", "locale", "amount_total", "total_details", "currency",
                                         "customer_details", "customer_email") if sess.get(k) is not None}
        n = int(prev.get("attempts") or 0) + 1
        s.put_record(ORDER_RETRY, sid, {"account": aid, "session": keep, "attempts": n,
                                        "status": "pending" if n < ORDER_RETRY_MAX else "gave_up",
                                        "lastTry": time.time()}, _platform())
        if n >= ORDER_RETRY_MAX:
            _log.error("order confirmation for %s not sent after %d attempts", sid, n)
    except Exception as e:
        _log.warning("order confirmation retry not queued: %s", type(e).__name__)


def _order_retry_done(sid: str) -> None:
    try:
        s = _store()
        prev = s.get_record(ORDER_RETRY, sid, _platform())
        if prev and prev.get("status") != "sent":
            body = {k: v for k, v in prev.items() if k not in ("id", "accountId", "updatedAt")}
            s.put_record(ORDER_RETRY, sid, {**body, "status": "sent", "sentAt": time.time()}, _platform())
    except Exception as e:
        _log.warning("order confirmation retry not cleared: %s", type(e).__name__)


def retry_order_confirmations(limit: int = 50) -> int:
    """Send the order confirmations that failed earlier. Returns how many went out."""
    n = 0
    for rec in _store().list_records(ORDER_RETRY, _platform(), where={"status": "pending"}, limit=limit):
        sess, aid = rec.get("session") or {}, rec.get("account") or ""
        if sess.get("id") and aid and send_order_confirmation(aid, sess):
            n += 1
    return n


def _period(sub: dict) -> tuple[Optional[int], Optional[int]]:
    """(start, end) of the subscription's current period: item-level since 2025-03-31.basil."""
    s, e = sub.get("current_period_start"), sub.get("current_period_end")
    items = ((sub.get("items") or {}).get("data")) or []
    if (s is None or e is None) and items:
        s = items[0].get("current_period_start", s)
        e = items[0].get("current_period_end", e)
    return s, e


def _sub_items(sub: dict, aid: str) -> list[dict]:
    out = []
    for it in ((sub.get("items") or {}).get("data")) or []:
        price = it.get("price") or {}
        rec = price.get("recurring") or {}
        out.append({
            "itemId": it.get("id"), "priceId": price.get("id"),
            "item": item_for_price(price, account_id=aid, allow_api=False),
            # a metered (overage) price has no fixed amount: it adds nothing to MRR
            "quantity": int(it.get("quantity") or 1),
            "unitAmount": 0 if rec.get("usage_type") == "metered" else price.get("unit_amount"),
            "metered": rec.get("usage_type") == "metered",
            "currency": price.get("currency"), "interval": rec.get("interval"),
            "intervalCount": rec.get("interval_count") or 1,
        })
    return out


def _on_subscription(event: dict, sub: dict):
    from .. import accounts

    ent = _ent()
    aid = _resolve_account(sub)
    if not aid:
        return "ignored", "no account for this subscription", None
    sid = sub.get("id")
    if not sid or not _ID_RE.match(sid):
        return "ignored", "bad subscription id", aid
    s = _store()
    prev = s.get_record(SUBS, sid, aid) or {}
    created = int(event.get("created") or 0)
    if prev and int(prev.get("lastEventCreated") or 0) > created:
        return "ignored", "stale subscription event", aid
    etype = event.get("type")
    status = "canceled" if etype == "customer.subscription.deleted" else (sub.get("status") or "")
    items = _sub_items(sub, aid)
    plan_items = [i for i in items if (i.get("item") or "").startswith("plan:")]
    start, end = _period(sub)
    rec = {
        "status": status, "items": items, "customer": sub.get("customer"),
        "currentPeriodStart": _now_iso(start) if start else None,
        "currentPeriodEnd": _now_iso(end) if end else None,
        "cancelAtPeriodEnd": bool(sub.get("cancel_at_period_end")),
        "trialEnd": _now_iso(sub["trial_end"]) if sub.get("trial_end") else None,
        "lastEventCreated": created,
        # when the contract was concluded (the withdrawal period runs from here)
        "created": int(sub.get("created") or prev.get("created") or 0) or None,
        "firstSeen": prev.get("firstSeen") or int(time.time()),
        "appliedBrands": int(prev.get("appliedBrands") or 0), "appliedSeats": int(prev.get("appliedSeats") or 0),
    }
    notes = []
    if plan_items:
        _, plan, interval = plan_items[0]["item"].split(":")
        rec.update({"kind": "plan", "plan": plan, "interval": interval, "planItemId": plan_items[0]["itemId"]})
    else:
        rec["kind"] = "addon"
    # recurring add-ons: apply the change in quantity (never clobber admin goodwill)
    live = status in LIVE_STATUSES
    for addon, fld, what in (("extra_brand", "appliedBrands", "brands"), ("extra_seat", "appliedSeats", "seats")):
        want = sum(i["quantity"] for i in items if i.get("item") == addon_item(addon)) if live else 0
        delta = want - rec[fld]
        if delta:
            ent.grant(aid, what, delta, kind="purchase" if delta > 0 else "adjustment",
                      ref=f"sub:{sid}:{what}:{created}:{want}", actor="stripe", note=f"{addon} -> {want}")
            rec[fld] = want
            notes.append(f"{what} {delta:+d}")
    s.put_record(SUBS, sid, rec, aid)

    if rec["kind"] != "plan":
        return "done", "; ".join(notes) or "add-on subscription recorded", aid
    brec = billing_record(aid)
    current_sid = brec.get("planSubscriptionId")
    if status in LIVE_STATUSES:
        if current_sid and current_sid != sid:
            other = s.get_record(SUBS, current_sid, aid) or {}
            if other.get("status") in LIVE_STATUSES:
                _log.warning("account %s has two live plan subscriptions (%s, %s)", aid, current_sid, sid)
        old_plan = ent.plan_of(aid)
        # a plan change inside the period whose allowance invoice.paid already granted
        # (allowancePeriodStart is written by invoice.paid only, so the order in which
        # Stripe delivers subscription and invoice events doesn't matter)
        same_period = (current_sid == sid and bool(rec["currentPeriodStart"])
                       and brec.get("allowancePeriodStart") == rec["currentPeriodStart"])
        _save_billing(aid, planSubscriptionId=sid, planItemId=rec["planItemId"], plan=rec["plan"],
                      interval=rec["interval"], subscriptionStatus=status, hadSubscription=True,
                      currentPeriodStart=rec["currentPeriodStart"], currentPeriodEnd=rec["currentPeriodEnd"],
                      cancelAtPeriodEnd=rec["cancelAtPeriodEnd"], trialEnd=rec["trialEnd"],
                      **({"trialUsed": True} if status == "trialing" else {}))
        if same_period and old_plan != rec["plan"] and status in ("active", "trialing"):
            ent.switch_plan(aid, rec["plan"], ref=f"switch:{sid}:{event['id']}")
            notes.append(f"plan {old_plan} -> {rec['plan']} mid-period")
        # the card trial: the included allowance is capped until the first invoice is
        # paid, whatever order Stripe delivers the subscription and invoice events in
        if status == "trialing":
            ent.apply_trial_cap(aid, ends_at=rec["trialEnd"])
            notes.append("trial allowance capped")
        elif status == "active":
            ent.lift_trial_cap(aid)
            if brec.get("subscriptionStatus") == "trialing":
                notes.append("trial ended: full allowance")
        if status == "past_due" or status == "unpaid":
            accounts.set_billing_status(aid, "past_due")
        elif status == "trialing":
            accounts.set_billing_status(aid, "trialing")
        elif status == "active":
            accounts.set_billing_status(aid, "active")
        return "done", "; ".join(notes) or f"plan subscription {status}", aid
    if status == "unpaid":
        accounts.set_billing_status(aid, "past_due")
        return "done", "unpaid", aid
    if status in ENDED_STATUSES:
        if current_sid != sid:
            # never the account's current plan subscription: an older one, or one that
            # never started (incomplete_expired). The plan (maybe set by an admin) stays.
            return "done", f"a plan subscription that isn't the current one ended ({status})", aid
        other = _other_live_plan_subscription(aid, sid)
        if other:
            # a second live plan subscription takes over instead of dropping to Free
            _save_billing(aid, planSubscriptionId=other["id"], planItemId=other.get("planItemId"),
                          plan=other.get("plan"), interval=other.get("interval"),
                          subscriptionStatus=other.get("status"),
                          currentPeriodStart=other.get("currentPeriodStart"),
                          currentPeriodEnd=other.get("currentPeriodEnd"))
            return "done", f"subscription {status}; {other['id']} is the plan subscription now", aid
        ent.change_plan(aid, "free", actor="stripe")
        accounts.set_billing_status(aid, "trial")
        _save_billing(aid, planSubscriptionId=None, planItemId=None, plan="free", subscriptionStatus=status,
                      cancelAtPeriodEnd=False)
        cancelled = _cancel_addon_subscriptions(aid)
        _notify(aid, "subscription_ended")
        return "done", f"subscription {status}: moved to Free" + (f"; {cancelled} add-on subscription(s) cancelled"
                                                                  if cancelled else ""), aid
    return "done", f"subscription {status} recorded", aid


def _other_live_plan_subscription(aid: str, sid: str) -> Optional[dict]:
    try:
        for r in _store().list_records(SUBS, aid, limit=50):
            if r.get("id") != sid and r.get("kind") == "plan" and r.get("status") in LIVE_STATUSES:
                return r
    except Exception as e:
        _log.warning("plan subscription lookup failed: %s", type(e).__name__)
    return None


def _cancel_addon_subscriptions(aid: str) -> int:
    """The plan ended: cancel the account's live recurring add-on subscriptions
    (extra brand / seat need a paid plan), so they stop billing. Their
    customer.subscription.deleted events then remove the extra brands / seats.
    Best-effort: a failure is logged and the operator sees it in Stripe."""
    try:
        live = [r for r in _store().list_records(SUBS, aid, limit=50)
                if r.get("kind") == "addon" and r.get("status") in LIVE_STATUSES and _ID_RE.match(str(r.get("id")))]
    except Exception as e:
        _log.error("add-on subscription lookup failed for %s: %s", aid, type(e).__name__)
        return 0
    if not live or not configured():
        return 0
    n = 0
    for r in live:
        try:
            _call(_client().v1.subscriptions.cancel, r["id"], params={"prorate": False},
                  options={"idempotency_key": f"adpilot-addon-cancel-{r['id']}"})
            n += 1
        except BillingError as e:
            _log.error("could not cancel add-on subscription %s of %s: %s", r["id"], aid, e.detail)
    return n


def _invoice_subscription(inv: dict) -> Optional[str]:
    sid = ((inv.get("parent") or {}).get("subscription_details") or {}).get("subscription")
    if not sid:
        sid = inv.get("subscription")
    if isinstance(sid, dict):
        sid = sid.get("id")
    return sid if sid and _ID_RE.match(str(sid)) else None


def _line_price(line: dict) -> Any:
    pr = ((line.get("pricing") or {}).get("price_details") or {}).get("price")
    return pr or line.get("price")


def _on_invoice_paid(event: dict, inv: dict):
    from .. import accounts

    ent = _ent()
    aid = _resolve_account(inv)
    if not aid:
        return "ignored", "no account for this invoice", None
    sid = _invoice_subscription(inv)
    if not sid:
        return "ignored", "not a subscription invoice", aid
    reason = inv.get("billing_reason")
    _record_invoice(aid, sid, inv)
    acct = accounts.get_or_create(aid)
    if acct.get("status") == "past_due":
        accounts.set_billing_status(aid, "active")
    brec = billing_record(aid)
    for line in ((inv.get("lines") or {}).get("data")) or []:
        if _is_proration(line):
            continue                      # mid-period upgrade: handled by switch_plan
        item = item_for_price(_line_price(line), account_id=aid)
        if not item or not item.startswith("plan:"):
            continue
        _, plan, interval = item.split(":")
        per = line.get("period") or {}
        start, end = per.get("start"), per.get("end")
        new_period = bool(start) and brec.get("allowancePeriodStart") != _now_iso(start)
        if reason not in ("subscription_create", "subscription_cycle") and not new_period:
            continue
        # one reset per (subscription, period): a replayed or reordered event is a no-op.
        # Annual plans: the allowance is monthly; the first month starts now and
        # entitlements rolls the next ones until the paid term ends.
        window_end, paid_through = end, None
        if interval == "year" and start and end:
            first = ent.add_months(datetime.fromtimestamp(start, timezone.utc), 1)
            window_end, paid_through = min(first.timestamp(), end), end
        ent.start_period(aid, plan, window_end, period_start=start, ref=f"period:{sid}:{start}",
                         actor="stripe", paid_through=paid_through)
        _save_billing(aid, currentPeriodStart=_now_iso(start) if start else None,
                      currentPeriodEnd=_now_iso(end) if end else None,
                      allowancePeriodStart=_now_iso(start) if start else None, lastInvoice=inv.get("id"))
        return "done", f"period started on {plan}", aid
    return "done", f"invoice paid ({reason}); no period change", aid


def _invoice_payment_intent(inv: dict) -> Optional[str]:
    """The PaymentIntent that paid an invoice, when the payload carries it (the
    ``payments`` list since 2025-03-31.basil, ``payment_intent`` before)."""
    for p in (((inv.get("payments") or {}).get("data")) or []):
        pi = ((p or {}).get("payment") or {}).get("payment_intent")
        if isinstance(pi, dict):
            pi = pi.get("id")
        if pi and _ID_RE.match(str(pi)) and (p.get("status") in (None, "paid")):
            return pi
    pi = inv.get("payment_intent")
    if isinstance(pi, dict):
        pi = pi.get("id")
    return pi if pi and _ID_RE.match(str(pi)) else None


def _record_invoice(aid: str, sid: str, inv: dict) -> None:
    """Keep what a paid subscription invoice charged and for which period, so a consumer
    who withdraws within 14 days is refunded the unused share (adpilot/withdrawal.py).
    Best-effort: never fails the webhook."""
    iid = inv.get("id")
    if not iid or not _ID_RE.match(str(iid)):
        return
    start = end = None
    lines = ((inv.get("lines") or {}).get("data")) or []
    for line in sorted(lines, key=_is_proration):          # the plan line before prorations
        per = line.get("period") or {}
        if per.get("start") and per.get("end"):
            start, end = per["start"], per["end"]
            break
    try:
        _store().put_record(INVOICES, iid, {
            "subscription": sid, "amountPaid": int(inv.get("amount_paid", inv.get("total")) or 0),
            "tax": _invoice_tax(inv), "currency": inv.get("currency") or CURRENCY,
            "periodStart": start or inv.get("period_start"), "periodEnd": end or inv.get("period_end"),
            "paymentIntent": _invoice_payment_intent(inv), "billingReason": inv.get("billing_reason"),
            "created": int(inv.get("created") or time.time())}, aid)
    except Exception as e:
        _log.warning("could not record invoice %s: %s", iid, type(e).__name__)


def _is_proration(line: dict) -> bool:
    if line.get("proration"):
        return True
    det = ((line.get("parent") or {}).get("subscription_item_details") or {})
    return bool(det.get("proration"))


def _on_invoice_failed(event: dict, inv: dict):
    from .. import accounts

    aid = _resolve_account(inv)
    if not aid:
        return "ignored", "no account for this invoice", None
    if not _invoice_subscription(inv):
        return "ignored", "not a subscription invoice", aid
    accounts.set_billing_status(aid, "past_due")
    _notify(aid, "payment_failed")
    return "done", "past due (grace period running)", aid


def _charge_payment_intent(obj: dict) -> Optional[str]:
    pi = obj.get("payment_intent")
    if isinstance(pi, dict):
        pi = pi.get("id")
    return pi if pi and _ID_RE.match(str(pi)) else None


def _claw_back(aid: str, pi: Optional[str], fraction: float, ref: str) -> str:
    """Take back the share of a one-time purchase that was refunded / disputed. What
    was already spent can't be recovered; the shortfall is recorded in the ledger."""
    ent = _ent()
    if not pi:
        return "no payment intent"
    s = _store()
    pay = s.get_record(PAYMENTS, pi, aid)
    if not pay:
        return "not a one-time purchase"
    units = int(pay.get("units") or 0)
    target = min(units, int(math.floor(units * max(0.0, min(1.0, fraction)) + 1e-9)))
    already = int(pay.get("clawedBack") or 0)
    want = target - already
    if want <= 0:
        return "nothing more to claw back"
    fld = {"credits": "purchasedRemaining", "publishes": "publishesPurchasedRemaining"}.get(pay.get("grants"))
    if not fld:
        return "nothing to claw back"
    have = int(s.get_counters(ent.BAL, ent.BAL_RID, aid).get(fld, 0) or 0)
    take = max(0, min(want, have))
    if take:
        ent.grant(aid, pay["grants"], -take, kind="chargeback", ref=ref, actor="stripe",
                  note=f"refund/dispute of {pay.get('addon')} (wanted {want})")
    pay["clawedBack"] = already + want
    for k in ("id", "accountId", "updatedAt"):
        pay.pop(k, None)
    s.put_record(PAYMENTS, pi, pay, aid)
    return f"clawed back {take} of {want} {pay.get('grants')}"


def _on_charge_refunded(event: dict, ch: dict):
    aid = _resolve_account(ch)
    if not aid:
        return "ignored", "no account for this charge", None
    amount = int(ch.get("amount") or 0)
    refunded = int(ch.get("amount_refunded") or 0)
    frac = (refunded / amount) if amount else 1.0
    note = _claw_back(aid, _charge_payment_intent(ch), frac, ref=f"refund:{ch.get('id')}:{refunded}")
    return "done", note, aid


def _on_dispute(event: dict, dp: dict):
    from .. import accounts

    aid = None
    pi = _charge_payment_intent(dp)
    ch_id = dp.get("charge")
    if isinstance(ch_id, dict):
        aid = _resolve_account(ch_id)
        ch_id = ch_id.get("id")
    if not aid and pi:
        try:
            for r in _store().list_all_records(PAYMENTS, limit=1000):
                if r.get("id") == pi:
                    aid = r.get("accountId")
                    break
        except Exception:
            pass
    if not aid and configured() and ch_id:
        try:
            ch = _call(_client().v1.charges.retrieve, ch_id)
            aid = _resolve_account(ch or {})
            pi = pi or _charge_payment_intent(ch or {})
        except BillingError:
            pass
    if not aid:
        return "ignored", "no account for this dispute", None
    note = _claw_back(aid, pi, 1.0, ref=f"dispute:{dp.get('id')}")
    accounts.set_admin_hold(aid, True)
    _save_billing(aid, disputeOpen=dp.get("id"))
    _log.warning("account %s put on hold: payment dispute %s", aid, dp.get("id"))
    return "done", f"{note}; account on hold (dispute)", aid


def _on_trial_will_end(event: dict, sub: dict):
    aid = _resolve_account(sub)
    if not aid:
        return "ignored", "no account", None
    _notify(aid, "trial_will_end")
    return "done", "trial reminder sent", aid


# --------------------------------------------------------------------------- #
# VAT numbers (Stripe Tax validates EU numbers with VIES; we only record the result)
# --------------------------------------------------------------------------- #
# billing record field ``taxId``: {id, type, value, country, verification, updatedAt}.
# A missing or unverified number never blocks a purchase (consumers buy too): the
# admin console shows the status so B2B reverse charge can be checked by a human.
TAX_VERIFICATIONS = ("verified", "unverified", "pending", "unavailable")
_TAX_TEXT_RE = re.compile(r"[^A-Za-z0-9 ._-]")


def _tax_text(v: Any, cap: int) -> str:
    return _TAX_TEXT_RE.sub("", str(v or ""))[:cap]


def _tax_id_view(tid: dict, *, verification: Optional[str] = None, country: Optional[str] = None) -> dict:
    ver = verification or ((tid.get("verification") or {}).get("status") if isinstance(tid.get("verification"), dict)
                           else None) or "unavailable"
    tid_id = tid.get("id")
    return {"id": tid_id if tid_id and _ID_RE.match(str(tid_id)) else None,
            "type": _tax_text(tid.get("type"), 32), "value": _tax_text(tid.get("value"), 40),
            "country": _tax_text(country or tid.get("country"), 2).upper() or None,
            "verification": ver if ver in TAX_VERIFICATIONS else "unavailable", "updatedAt": _now_iso()}


def _on_tax_id(event: dict, tid: dict):
    aid = _resolve_account(tid)
    if not aid:
        return "ignored", "no account for this tax id", None
    cur = billing_record(aid).get("taxId") or {}
    if event.get("type") == "customer.tax_id.deleted":
        same = (cur.get("id") and cur.get("id") == tid.get("id")) or \
            (cur.get("value") and cur.get("value") == _tax_text(tid.get("value"), 40))
        if cur and not same:
            return "done", "another tax id was removed", aid
        _save_billing(aid, taxId=None)
        return "done", "tax id removed", aid
    view = _tax_id_view(tid)
    if not view["value"]:
        return "ignored", "tax id without a value", aid
    _save_billing(aid, taxId=view)
    return "done", f"tax id {view['verification']}", aid


def _record_checkout_tax_id(aid: str, sess: dict) -> None:
    """The number typed at Checkout (``customer_details.tax_ids``: type + value only).
    Stripe validates it afterwards and sends customer.tax_id.* with the result, so a
    number we already hold is left alone (never downgrade a verified one)."""
    cd = sess.get("customer_details") or {}
    ids = cd.get("tax_ids") if isinstance(cd, dict) else None
    first = ids[0] if isinstance(ids, list) and ids and isinstance(ids[0], dict) else None
    if not first:
        return
    view = _tax_id_view(first, verification="pending", country=((cd.get("address") or {}).get("country")))
    if not view["value"]:
        return
    cur = billing_record(aid).get("taxId") or {}
    if cur.get("value") == view["value"]:
        return
    _save_billing(aid, taxId=view)


def tax_id_of(account_id: Optional[str]) -> Optional[dict]:
    """The account's VAT number status for the admin console (read-only), or None."""
    try:
        t = billing_record(account_id).get("taxId")
    except BillingError:
        return None
    if not isinstance(t, dict) or not t.get("value"):
        return None
    return {k: t.get(k) for k in ("type", "value", "country", "verification")}


_HANDLERS = {
    "checkout.session.completed": _on_checkout_completed,
    "checkout.session.async_payment_succeeded": _on_checkout_completed,
    "customer.subscription.created": _on_subscription,
    "customer.subscription.updated": _on_subscription,
    "customer.subscription.deleted": _on_subscription,
    "customer.subscription.paused": _on_subscription,
    "customer.subscription.resumed": _on_subscription,
    "customer.subscription.trial_will_end": _on_trial_will_end,
    "invoice.paid": _on_invoice_paid,
    "invoice.payment_failed": _on_invoice_failed,
    "charge.refunded": _on_charge_refunded,
    "charge.dispute.created": _on_dispute,
    "customer.tax_id.created": _on_tax_id,
    "customer.tax_id.updated": _on_tax_id,
    "customer.tax_id.deleted": _on_tax_id,
}

WEBHOOK_EVENTS = tuple(_HANDLERS.keys())


# --------------------------------------------------------------------------- #
# Notifications + account deletion
# --------------------------------------------------------------------------- #
_MESSAGES = {
    "payment_failed": ("Your AdPilot payment failed",
                       "We couldn't take your latest AdPilot payment. Paid features keep working for "
                       "a few days while Stripe retries; update your card under Billing to avoid an "
                       "interruption."),
    "subscription_ended": ("Your AdPilot subscription has ended",
                           "Your subscription has ended and your workspace is now on the Free plan. "
                           "Your brands and creatives are kept; choose a plan under Billing to continue."),
    "trial_will_end": ("Your AdPilot trial ends soon",
                       "Your AdPilot trial ends in a few days. Your plan continues automatically on "
                       "the card you added; manage or cancel it under Billing."),
}


def _notify(account_id: str, kind: str) -> None:
    """Best-effort email to the account owner (never fails the webhook)."""
    try:
        from .. import accounts, email
        from ..users import get_user_by_id

        t = accounts.get_tenant(account_id) or {}
        owner = get_user_by_id(t.get("ownerUserId")) or {}
        if not owner.get("email"):
            return
        subject, body = _MESSAGES[kind]
        email.send(owner["email"], subject, body, idempotency_key=f"adpilot-{kind}-{account_id}-{int(time.time() // 3600)}")
    except Exception as e:
        _log.warning("billing notification %s failed: %s", kind, type(e).__name__)


def cancel_for_deleted_account(account_id: str) -> int:
    """Cancel every live Stripe subscription of an account that is being deleted.
    Raises ProviderError if any cancellation fails (the caller must not delete)."""
    aid = _norm(account_id)
    try:
        subs = _store().list_records(SUBS, aid, limit=100)
    except Exception as e:
        raise BillingError("the billing store is unavailable", status_code=503, code="store_unavailable") from e
    live = [r for r in subs if r.get("status") in LIVE_STATUSES]
    if not live:
        return 0
    if not configured():
        raise NotConfigured("the account has live Stripe subscriptions but Stripe isn't configured")
    client = _client()
    for r in live:
        _call(client.v1.subscriptions.cancel, r["id"], params={"prorate": False})
    return len(live)
