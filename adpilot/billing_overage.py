"""Opt-in metered overage (BIL-04): an account that runs out of credits or publishes
can keep working, billed per unit through Stripe usage-based billing, up to a
monthly spending cap the account owner sets.

Safe by default
---------------
* OFF for every account. Only a user with ``billing.plan`` (the owner, or a member
  the owner delegated billing to) can turn it on, and only with a cap in EUR between
  :data:`CAP_MIN_EUR` and :data:`CAP_MAX_EUR`.
* Free and the internal owner plan can never use it (:func:`plan_eligible`).
* Unit prices come ONLY from the environment. Unset (the default) = overage is not
  offered at all:

  ``ADPILOT_OVERAGE_CREDIT_PRICE_EUR``   EUR per credit beyond the allowance
  ``ADPILOT_OVERAGE_PUBLISH_PRICE_EUR``  EUR per publish beyond the allowance

  Each meter is independent: set only one to offer only that kind of overage. The
  Stripe metered Price of a meter (``STRIPE_PRICE_OVERAGE_CREDIT`` /
  ``STRIPE_PRICE_OVERAGE_PUBLISH``, else the lookup key ``adpilot_overage_credit`` /
  ``adpilot_overage_publish``) must carry the same unit amount;
  ``scripts/stripe_bootstrap.py`` creates the meters and the prices from these
  variables. Overage also needs Stripe (``STRIPE_SECRET_KEY``).

How it is metered (``adpilot/entitlements.py``)
-----------------------------------------------
* When a reservation would fail for want of credits (or a post for want of
  publishes) and overage is on for that meter, the shortfall is taken as overage
  instead of a 402: its cost is added atomically to the period's ``ovReservedE4``
  counter (EUR x 10 000) and compared with the cap; past the cap the request gets
  402 ``overage_cap_reached`` (nothing is taken).
* Credits: the overage actually used is known at ``commit``; publishes: when the
  post goes live (``record_publish``). That writes ONE ledger entry
  (``kind="overage"``) and queues the job :data:`JOB_REPORT` for it.

Reporting to Stripe (Billing Meters)
------------------------------------
The job runner (``adpilot/jobs.py``) sends one meter event per ledger entry
(``v1.billing.meter_events.create`` with ``event_name``, ``payload.stripe_customer_id``,
``payload.value`` and ``timestamp``). The event ``identifier`` is derived from the
account and the ledger entry, and the same value is the request's idempotency key,
so a retry never bills twice; the ledger entry is marked ``reportedAt`` once Stripe
accepted it. A Stripe outage only delays the job (retried with backoff), never a
publish or a generation. A publish's report waits :data:`PUBLISH_SETTLE_S` so a
post that fails right after taking its publish is refunded (and skipped) first. A
post handed to Facebook's scheduler takes its publish at the handoff, days before it
goes live: its report waits until it is live (``liveAt``) plus the settle delay, so
cancelling it before then never bills it. A reported entry that is refunded later is
cancelled with a meter event adjustment while Stripe still accepts one
(:data:`CANCEL_WINDOW_S` after the report); past that, the customer's Stripe balance
is credited the entry's amount instead (``customers.balance_transactions``), so the
next invoice does not charge it.

When overage is turned on, the metered Prices are added to the account's plan
subscription (an annual subscription is moved to Stripe's flexible billing mode
first, which allows a monthly metered item on it). The report job re-checks this.
"""
from __future__ import annotations

import hashlib
import logging
import math
import os
from datetime import datetime, timezone
from typing import Optional

from . import jobs

_log = logging.getLogger("adpilot.billing_overage")

E4 = 10_000                      # money is counted in EUR x 10 000 (integers, no float drift)
CAP_MIN_EUR = 10
CAP_MAX_EUR = 1000
MAX_UNIT_PRICE_EUR = 100.0       # a guard against a typo in the environment
PUBLISH_SETTLE_S = 15 * 60       # > the scheduler's 10-minute publishing lease
REPORT_ATTEMPTS = 10             # 30 s .. 1 h backoff: about 8 hours of retries
MAX_EVENT_AGE_S = 34 * 86400     # Stripe accepts meter events up to 35 days old
CANCEL_WINDOW_S = 23 * 3600      # Stripe cancels a meter event only within 24 h of receiving it

SETTINGS_COLL, SETTINGS_RID = "entitlements", "overage"
JOB_REPORT = "billing.overage_report"
JOB_CANCEL = "billing.overage_cancel"

METERS: dict[str, dict] = {
    "credits": {"unit_env": "ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "event_name": "adpilot_overage_credits",
                "price_env": "STRIPE_PRICE_OVERAGE_CREDIT", "lookup_key": "adpilot_overage_credit",
                "product": "adpilot_overage_credits", "name": "AdPilot overage credits",
                "counter": "ovCredits"},
    "publishes": {"unit_env": "ADPILOT_OVERAGE_PUBLISH_PRICE_EUR", "event_name": "adpilot_overage_publishes",
                  "price_env": "STRIPE_PRICE_OVERAGE_PUBLISH", "lookup_key": "adpilot_overage_publish",
                  "product": "adpilot_overage_publishes", "name": "AdPilot overage publishes",
                  "counter": "ovPublishes"},
}


class OverageError(Exception):
    """A refused overage setting change (HTTP status + machine code)."""

    def __init__(self, detail: str, status_code: int, code: str):
        super().__init__(detail)
        self.detail, self.status_code, self.code = detail, status_code, code


# --------------------------------------------------------------------------- #
# Configuration (environment only)
# --------------------------------------------------------------------------- #
def unit_price_eur(meter: str) -> Optional[float]:
    """The configured EUR price of one overage unit of ``meter``; None = not offered."""
    spec = METERS.get(meter)
    if not spec:
        return None
    raw = (os.environ.get(spec["unit_env"]) or "").strip()
    if not raw:
        return None
    try:
        v = float(raw)
    except ValueError:
        _log.warning("%s is not a number; overage for %s is off", spec["unit_env"], meter)
        return None
    if not math.isfinite(v) or v <= 0 or v > MAX_UNIT_PRICE_EUR:
        _log.warning("%s is out of range; overage for %s is off", spec["unit_env"], meter)
        return None
    return round(v, 4)


def unit_price_e4(meter: str) -> Optional[int]:
    v = unit_price_eur(meter)
    return None if v is None else max(1, int(round(v * E4)))


def _stripe():
    from .payments import stripe_billing as sb

    return sb


def offered(meter: Optional[str] = None) -> bool:
    """Overage can be offered at all: Stripe is configured and the meter has a price
    (any meter when ``meter`` is None)."""
    if not _stripe().configured():
        return False
    meters = [meter] if meter else list(METERS)
    return any(unit_price_e4(m) is not None for m in meters)


def plan_eligible(plan_key: str) -> bool:
    """Free (one-time credits) and the internal unlimited owner plan never get overage."""
    from . import entitlements as ent

    p = ent.PLANS.get(ent.canonical_plan(plan_key)) or {}
    return bool(p) and not p.get("credits_one_time") and not p.get("internal") and p.get("credits", -1) >= 0


# --------------------------------------------------------------------------- #
# Settings (tenant record entitlements/overage)
# --------------------------------------------------------------------------- #
def _norm(aid: Optional[str]) -> str:
    return (aid or "").strip().lower() or "default"


def _store():
    from .store import get_store

    return get_store()


def settings(account_id: Optional[str]) -> dict:
    """``{"enabled": bool, "capEur": float | None, ...}`` — disabled when never set."""
    try:
        rec = _store().get_record(SETTINGS_COLL, SETTINGS_RID, _norm(account_id)) or {}
    except Exception as e:
        from . import entitlements as ent

        raise ent.StoreUnavailable("the billing store is unavailable — try again shortly") from e
    return {**rec, "enabled": bool(rec.get("enabled")), "capEur": rec.get("capEur")}


def active(account_id: Optional[str], meter: str) -> Optional[tuple[int, int]]:
    """``(unit price, cap)`` in EUR x 10 000 when overage of ``meter`` may be used by
    the account right now, else None (off, not offered, or a plan without it)."""
    price = unit_price_e4(meter)
    if price is None or not _stripe().configured():
        return None
    from . import entitlements as ent

    aid = _norm(account_id)
    if not plan_eligible(ent.plan_of(aid)):
        return None
    st = settings(aid)
    cap = _cap_e4(st.get("capEur"))
    if not st["enabled"] or cap is None:
        return None
    return price, cap


def _cap_e4(cap) -> Optional[int]:
    try:
        v = float(cap)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v) or v < CAP_MIN_EUR or v > CAP_MAX_EUR:
        return None
    return int(round(v * E4))


def parse_cap(value) -> float:
    """A cap from a client: a number of EUR in [CAP_MIN_EUR, CAP_MAX_EUR], 2 decimals."""
    if isinstance(value, bool) or value is None or value == "":
        raise OverageError(f"set a monthly spending cap between €{CAP_MIN_EUR} and €{CAP_MAX_EUR}",
                           400, "overage_cap_required")
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise OverageError("the spending cap must be a number of euros", 400, "overage_cap_invalid") from None
    if not math.isfinite(v) or v < CAP_MIN_EUR or v > CAP_MAX_EUR:
        raise OverageError(f"the spending cap must be between €{CAP_MIN_EUR} and €{CAP_MAX_EUR}",
                           400, "overage_cap_invalid")
    return round(v, 2)


def update(account_id: Optional[str], *, enabled: bool, cap_eur=None, actor: str = "") -> dict:
    """Turn overage on (needs a valid cap, an eligible plan, Stripe and a live plan
    subscription; the metered prices are attached to it) or off. Returns :func:`view`."""
    from . import entitlements as ent

    aid = _norm(account_id)
    cur = settings(aid)
    cap = parse_cap(cap_eur) if (enabled or cap_eur not in (None, "")) else cur.get("capEur")
    rec = {k: v for k, v in cur.items() if k not in ("id", "accountId", "updatedAt", "createdAt")}
    if enabled:
        if not plan_eligible(ent.plan_of(aid)):
            raise OverageError("Overage isn't available on this plan — upgrade to a paid plan to use it.",
                               403, "overage_plan_ineligible")
        if not offered():
            raise OverageError("Overage isn't available yet.", 409, "overage_unavailable")
        sb = _stripe()
        if not sb.billing_record(aid).get("customerId") or not sb.plan_subscription(aid):
            raise OverageError("Overage needs an active paid subscription.", 409, "overage_needs_subscription")
        try:
            rec.update(attach(aid, rec))
        except sb.BillingError as e:
            raise OverageError(e.detail, e.status_code, e.code) from None
    rec.update({"enabled": bool(enabled), "capEur": cap, "changedBy": (actor or "")[:200],
                "changedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    try:
        _store().put_record(SETTINGS_COLL, SETTINGS_RID, rec, aid)
    except Exception as e:
        raise ent.StoreUnavailable("the billing store is unavailable — try again shortly") from e
    ent._ledger(aid, "overage_setting", "overage", 0, actor=actor,
                note=("on, cap €%s" % cap) if enabled else "off")
    return view(aid)


# --------------------------------------------------------------------------- #
# Stripe: metered prices on the plan subscription
# --------------------------------------------------------------------------- #
def metered_price_id(meter: str) -> str:
    """The Stripe metered Price for ``meter``: env first, else its lookup key."""
    sb = _stripe()
    spec = METERS[meter]
    pid = (os.environ.get(spec["price_env"]) or "").strip()
    if pid:
        return pid
    res = sb._call(sb._client().v1.prices.list,
                   params={"lookup_keys": [spec["lookup_key"]], "active": True, "limit": 1})
    data = (res or {}).get("data") or []
    if not data:
        raise sb.NotConfigured(f"overage isn't set up yet ({spec['price_env']} / lookup key {spec['lookup_key']})")
    return data[0]["id"]


def attach(account_id: str, rec: Optional[dict] = None) -> dict:
    """Make sure the account's live plan subscription carries the metered price of
    every offered meter. Idempotent (stored per subscription + Stripe idempotency
    keys). Returns the fields to store in the settings record."""
    sb = _stripe()
    aid = _norm(account_id)
    rec = dict(rec if rec is not None else settings(aid))
    sub = sb.plan_subscription(aid)
    if not sub:
        return {}
    sid = sub.get("id") or sb.billing_record(aid).get("planSubscriptionId")
    items = dict(rec.get("items") or {}) if rec.get("subscription") == sid else {}
    present = {it.get("priceId") for it in sub.get("items") or []}
    client = None
    for meter in METERS:
        if unit_price_e4(meter) is None or items.get(meter):
            continue
        client = client or sb._client()
        pid = metered_price_id(meter)
        if pid in present:
            items[meter] = next((it.get("itemId") for it in sub.get("items") or [] if it.get("priceId") == pid),
                                pid)
            continue
        if sub.get("interval") == "year" and not rec.get("flexible") == sid:
            # a monthly metered item on an annual subscription needs flexible billing mode
            sb._call(client.v1.subscriptions.migrate, sid, params={"billing_mode": {"type": "flexible"}},
                     options={"idempotency_key": f"adpilot-overage-flex-{sid}"})
            rec["flexible"] = sid
        it = sb._call(client.v1.subscription_items.create,
                      params={"subscription": sid, "price": pid, "proration_behavior": "none",
                              "metadata": {"accountId": aid, "adpilot": "overage", "meter": meter}},
                      options={"idempotency_key": f"adpilot-overage-item-{sid}-{meter}"})
        items[meter] = (it or {}).get("id") or pid
    out = {"subscription": sid, "items": items}
    if rec.get("flexible"):
        out["flexible"] = rec["flexible"]
    return out


def event_identifier(account_id: str, ledger_id: str) -> str:
    """The meter event identifier of one ledger entry: stable, unique per account."""
    return "adpo_" + hashlib.sha256(f"{_norm(account_id)}|{ledger_id}".encode()).hexdigest()[:40]


# --------------------------------------------------------------------------- #
# Reporting (durable jobs)
# --------------------------------------------------------------------------- #
def queue_report(account_id: str, ledger_id: str, *, delay_s: float = 0.0) -> None:
    """Queue the Stripe report of one overage ledger entry. Never raises: a failure
    to queue is logged (the entry stays ``reportedAt``-less for reconciliation)."""
    try:
        jobs.enqueue(JOB_REPORT, {"ledger": ledger_id}, _norm(account_id), idempotency_key=f"report:{ledger_id}",
                     max_attempts=REPORT_ATTEMPTS, delay_s=delay_s)
    except Exception as e:
        _log.error("overage report for ledger entry %s could not be queued: %s", ledger_id, type(e).__name__)


def queue_cancel(account_id: str, ledger_id: str) -> None:
    try:
        jobs.enqueue(JOB_CANCEL, {"ledger": ledger_id}, _norm(account_id), idempotency_key=f"cancel:{ledger_id}",
                     max_attempts=REPORT_ATTEMPTS)
    except Exception as e:
        _log.error("overage cancel for ledger entry %s could not be queued: %s", ledger_id, type(e).__name__)


def _ledger_rec(aid: str, lid: str) -> Optional[dict]:
    from . import entitlements as ent

    return _store().get_record(ent.LEDGER, lid, aid)


def _epoch(ts) -> Optional[int]:
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp())


@jobs.register(JOB_REPORT)
def _report_job(ctx: jobs.JobContext) -> dict:
    from . import entitlements as ent

    sb = _stripe()
    aid = _norm(ctx.account_id)
    lid = str((ctx.payload or {}).get("ledger") or "")
    rec = _ledger_rec(aid, lid) if lid else None
    if not rec or rec.get("kind") != "overage" or rec.get("meter") not in METERS:
        return {"skipped": "no such overage entry"}
    if rec.get("refunded"):
        return {"skipped": "refunded"}
    if rec.get("reportedAt"):
        return {"skipped": "already reported", "identifier": rec.get("identifier")}
    units = int(rec.get("units") or 0)
    if units <= 0:
        return {"skipped": "nothing to report"}
    if not sb.configured():
        raise RuntimeError("payments are not configured")            # retried: config may arrive
    cid = sb.billing_record(aid).get("customerId")
    if not cid:
        raise jobs.PermanentError("the account has no Stripe customer")
    now = int(jobs._now())
    live = _epoch(rec.get("liveAt")) if rec.get("liveAt") else None
    if live is not None and live > now:
        raise jobs.Reschedule(live - now + 60, "the post is not live yet")   # never bill it early
    ts = live or _epoch(rec.get("ts")) or now
    if now - ts > MAX_EVENT_AGE_S:
        _log.error("overage entry %s is too old for Stripe meter events; report it by hand", lid)
        raise jobs.PermanentError("the usage is older than Stripe accepts")
    try:
        st = settings(aid)
        add = attach(aid, st)
        if add and (add.get("items") != st.get("items") or add.get("subscription") != st.get("subscription")):
            _store().put_record(SETTINGS_COLL, SETTINGS_RID,
                                {**{k: v for k, v in st.items() if k not in ("id", "accountId")}, **add}, aid)
    except sb.BillingError:
        raise                                                         # retried
    ident = event_identifier(aid, lid)
    sb._call(sb._client().v1.billing.meter_events.create,
             params={"event_name": METERS[rec["meter"]]["event_name"], "identifier": ident,
                     "timestamp": min(ts, now),
                     "payload": {"stripe_customer_id": cid, "value": str(units)}},
             options={"idempotency_key": ident})
    latest = _ledger_rec(aid, lid) or rec
    _store().put_record(ent.LEDGER, lid, {**{k: v for k, v in latest.items() if k not in ("id", "accountId")},
                                          "reportedAt": datetime.fromtimestamp(now, timezone.utc)
                                          .isoformat(timespec="seconds"), "identifier": ident}, aid)
    if latest.get("refunded"):              # refunded while the report was in flight
        queue_cancel(aid, lid)
    return {"reported": units, "meter": rec["meter"], "identifier": ident}


@jobs.register(JOB_CANCEL)
def _cancel_job(ctx: jobs.JobContext) -> dict:
    """Undo a reported overage entry that was refunded: cancel its meter event while
    Stripe still accepts that, else credit the customer's balance by its amount."""
    from . import entitlements as ent

    sb = _stripe()
    aid = _norm(ctx.account_id)
    lid = str((ctx.payload or {}).get("ledger") or "")
    rec = _ledger_rec(aid, lid) if lid else None
    if not rec or not rec.get("reportedAt") or rec.get("meter") not in METERS:
        return {"skipped": "nothing reported"}
    if rec.get("cancelledAt") or rec.get("creditedAt"):
        return {"skipped": "already undone"}
    ident = rec.get("identifier") or event_identifier(aid, lid)
    now = int(jobs._now())
    reported = _epoch(rec.get("reportedAt")) or now
    if now - reported < CANCEL_WINDOW_S:
        sb._call(sb._client().v1.billing.meter_event_adjustments.create,
                 params={"event_name": METERS[rec["meter"]]["event_name"], "type": "cancel",
                         "cancel": {"identifier": ident}},
                 options={"idempotency_key": "cancel-" + ident})
        out, mark = {"cancelled": ident}, {"cancelledAt": datetime.fromtimestamp(now, timezone.utc)
                                           .isoformat(timespec="seconds")}
    else:
        # too late to cancel the event: it will be invoiced, so credit the same amount
        cents = int(round(int(rec.get("amountE4") or 0) / (E4 / 100)))
        if cents <= 0:
            return {"skipped": "nothing to credit"}
        cid = sb.billing_record(aid).get("customerId")
        if not cid:
            raise jobs.PermanentError("the account has no Stripe customer")
        tx = sb._call(sb._client().v1.customers.balance_transactions.create, cid,
                      params={"amount": -cents, "currency": "eur",
                              "description": f"Refund: {int(rec.get('units') or 0)} overage "
                                             f"{rec['meter']} that did not go live",
                              "metadata": {"adpilot_ledger": lid}},
                      options={"idempotency_key": "credit-" + ident})
        out = {"credited": cents, "identifier": ident}
        mark = {"creditedAt": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
                "creditId": str((tx or {}).get("id") or "")}
    latest = _ledger_rec(aid, lid) or rec
    _store().put_record(ent.LEDGER, lid, {**{k: v for k, v in latest.items() if k not in ("id", "accountId")},
                                          **mark}, aid)
    return out


# --------------------------------------------------------------------------- #
# Read model for the Billing view
# --------------------------------------------------------------------------- #
def view(account_id: Optional[str]) -> dict:
    """Everything the Billing view shows about overage for this account only."""
    from . import entitlements as ent

    aid = _norm(account_id)
    st = settings(aid)
    pkey = ent.plan_of(aid)
    try:
        c = ent._counters(aid)
    except ent.StoreUnavailable:
        c = {}
    prices = {m: unit_price_eur(m) for m in METERS}
    return {
        "offered": offered(), "eligible": plan_eligible(pkey),
        "enabled": bool(st["enabled"]) and plan_eligible(pkey),
        "cap_eur": st.get("capEur"), "cap_min_eur": CAP_MIN_EUR, "cap_max_eur": CAP_MAX_EUR,
        "prices_eur": {"credit": prices["credits"], "publish": prices["publishes"]},
        "usage": {"credits": int(c.get("ovCredits", 0) or 0), "publishes": int(c.get("ovPublishes", 0) or 0),
                  "cost_eur": round(float(c.get("ovSpendE4", 0) or 0) / E4, 2),
                  "reserved_eur": round(max(0.0, float(c.get("ovReservedE4", 0) or 0)) / E4, 2)},
        "currency": "EUR",
    }


def public_offer() -> dict:
    """For the public catalogue (/plans): whether overage exists and its prices."""
    return {"available": offered(), "credit_price_eur": unit_price_eur("credits") if offered("credits") else None,
            "publish_price_eur": unit_price_eur("publishes") if offered("publishes") else None,
            "cap_min_eur": CAP_MIN_EUR, "cap_max_eur": CAP_MAX_EUR}
