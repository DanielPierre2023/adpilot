"""Entitlements — what an account may generate and publish, metered atomically.

This is the ONE place paid work is gated. Two meters (approved pricing, Dec 2026):

* **credits** — generation on the HOUSE keys. Consumed included-then-purchased.
* **publishes** — posts that go live. Hard-capped by plan for everyone (R5): a
  customer on their own (BYO) keys skips credits but never publishing limits.

BYO-key generation is counted against the plan's ``byo_gen_cap`` (in credit units)
— never against house credits, never against the platform spend ceiling.

Flow for any paid operation (``/generate``, ``/video``, ``/autopilot/launch`` ...)::

    res = entitlements.reserve(account_id, "image", units=4, byo=False, meta={...})
    try:
        ... do the work, count what was actually produced ...
        entitlements.commit(res, used_units=made)     # refunds the unused part
    except Exception:
        entitlements.release(res)                     # failed work is not billed
        raise

``reserve`` is atomic (``Store.draw_down`` = one Convex mutation / file-locked JSON
write) and FAILS CLOSED: if the balance can't be read or written it raises
:class:`StoreUnavailable` (HTTP 503) before any provider money is spent.

Storage (tenant-scoped records, adpilot/store/records.py):

* counters ``entitlements``/``balance``: ``includedRemaining``, ``purchasedRemaining``,
  ``used`` (credits this period), ``publishesIncludedRemaining``,
  ``publishesPurchasedRemaining``, ``publishesUsed``, ``byoRemaining``, ``byoUsed``,
  ``extraBrands``, ``extraSeats``, ``houseSpendUsd``.
* record ``entitlements``/``period``: ``{plan, periodStart, periodEnd}``.
* records ``reservations``/<id>: one per reserve, ``status`` reserved|committed|released.
* records ``ledger``/<id>: every grant / consume / refund / publish (BIL-15):
  ``{ts, kind, meter, delta, ref, actor, note, reservationId}``.

Accounts created before entitlements existed are initialised lazily from their
subscription's ``credits`` ({included, purchased, used}); the house workspace
(plan ``owner``) is unlimited and never touches counters except ``used``.

Errors (all :class:`EntitlementError`, carrying ``status_code`` and ``code``):
``NotEntitled`` (403/402: the plan lacks the feature), ``QuotaExceeded`` (402; its subclass
``OverageCapReached`` when opt-in overage hit the account's cap),
``AccountNotActive`` (402/403), ``StoreUnavailable`` (503). Map them to HTTP with
:func:`http_error`.
"""
from __future__ import annotations

import hashlib
import logging
import math
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

_log = logging.getLogger("adpilot.entitlements")

# --------------------------------------------------------------------------- #
# Catalog (approved pricing; prices ex VAT, Stripe Tax computes VAT)
# --------------------------------------------------------------------------- #
ALL_NETWORKS = ("meta", "google", "tiktok", "linkedin", "x", "pinterest", "youtube", "snapchat")

# credits: per billing period (free: one-time). publishes: organic+paid posts per period.
# brands/seats/credits/publishes/byo_gen_cap: -1 = unlimited. paid_networks: networks a
# PAID launch (ads with budget) may target. byo: may run generation on its own keys.
PLANS: dict[str, dict] = {
    "free": {"name": "Free", "price_net_eur": 0.0, "price_annual_month_eur": 0.0,
             "credits": 10, "credits_one_time": True, "publishes": 3, "brands": 1, "seats": 1,
             "video": False, "byo": False, "byo_gen_cap": 0, "watermark": True,
             "paid_networks": (), "purchasable": False},
    "creator": {"name": "Creator", "price_net_eur": 29.0, "price_annual_month_eur": 24.0,
                "credits": 150, "publishes": 30, "brands": 1, "seats": 1,
                "video": True, "byo": True, "byo_gen_cap": 300, "watermark": False,
                "paid_networks": ("meta",), "purchasable": True},
    "business": {"name": "Business", "price_net_eur": 79.0, "price_annual_month_eur": 65.0,
                 "credits": 500, "publishes": 120, "brands": 3, "seats": 3,
                 "video": True, "byo": True, "byo_gen_cap": 1200, "watermark": False,
                 "paid_networks": ("meta", "google", "tiktok", "linkedin"), "purchasable": True},
    "agency": {"name": "Agency", "price_net_eur": 199.0, "price_annual_month_eur": 165.0,
               "credits": 1400, "publishes": 400, "brands": 10, "seats": 5,
               "video": True, "byo": True, "byo_gen_cap": 4000, "watermark": False,
               "paid_networks": ALL_NETWORKS, "purchasable": True},
    "agency_pro": {"name": "Agency Pro", "price_net_eur": 449.0, "price_annual_month_eur": 399.0,
                   "credits": 3500, "publishes": 1200, "brands": 30, "seats": 15,
                   "video": True, "byo": True, "byo_gen_cap": 12000, "watermark": False,
                   "paid_networks": ALL_NETWORKS, "purchasable": True},
    # custom contract: limits are set per account (record entitlements/overrides); these
    # are the defaults until sales sets them. Never self-serve.
    "enterprise": {"name": "Enterprise", "price_net_eur": None, "price_annual_month_eur": None,
                   "credits": 3500, "publishes": 1200, "brands": 30, "seats": 15,
                   "video": True, "byo": True, "byo_gen_cap": 12000, "watermark": False,
                   "paid_networks": ALL_NETWORKS, "purchasable": False, "custom": True},
    # the internal house workspace — unlimited, never purchasable, never shown.
    "owner": {"name": "Owner", "price_net_eur": 0.0, "price_annual_month_eur": 0.0,
              "credits": -1, "publishes": -1, "brands": -1, "seats": -1,
              "video": True, "byo": True, "byo_gen_cap": -1, "watermark": False,
              "paid_networks": ALL_NETWORKS, "purchasable": False, "internal": True},
}
DEFAULT_PLAN = "free"
PURCHASABLE_PLANS: tuple[str, ...] = tuple(k for k, p in PLANS.items() if p.get("purchasable"))
# plan names used before the approved catalog; stored subscriptions may still carry them
PLAN_ALIASES = {"trial": "free", "starter": "creator", "growth": "business", "pro": "agency",
                "scale": "agency_pro"}

# credit weights per unit. Video weights are per 15 seconds (longer = more blocks).
# Rule (owner, Dec 2026): every weight is at least TWICE the worst-case house cost of
# the item — the dearest provider the house chain can fall back to for that quality —
# at the cheapest price a credit sells for (Agency Pro annual fully used, 399/3500 =
# 0.114 EUR per credit). tests/test_margins.py enforces it from the real cost tables;
# PRICING_MARGINS.md has the numbers. Margin review (Dec 2026) raised image
# standard 1->3 and premium 3->4, video draft 25->30 and standard 55->59, mascot 4->11.
CREDIT_WEIGHTS: dict[str, dict[str, int]] = {
    # "cartoon": a still restyled in the brand's cartoon style; "remix": a static ad
    # remade from a reference ad (new copy, the brand's product and colours)
    "image": {"standard": 3, "premium": 4, "4k": 5, "cartoon": 2, "remix": 3},
    # "motion": the labelled template "motion graphic" (stills + text, no AI footage).
    # "clone" / "clone_hd": a video ad remade in the format of a reference (720p / 1080p);
    # "restyle" / "restyle_hd": the customer's own ad re-shot in a new look (720p / 1080p).
    # A presenter spot is "standard"; the premium presenter tier is "premium".
    "video": {"motion": 2, "draft": 30, "standard": 59, "premium": 130, "4k": 200,
              "clone": 55, "clone_hd": 80, "restyle": 65, "restyle_hd": 130},
    # one-time casting: a brand mascot sheet (portrait + poses) / a generated presenter (portraits)
    "cast": {"mascot": 11, "presenter": 12},
    "copy": {"standard": 0},
    # Twin Studio (adpilot/twin): the person's own face and voice on the model ladder
    # (providers/catalog.py). "avatar": a talking-twin clip per started 15 s, by rung;
    # "speech": the twin's cloned voice per started 1,000 characters (economy = reference-
    # audio clone, premium = the one-time premium clone's HD voice); "clone": making the
    # voice (economy once, premium once); image "look": one outfit / setting variant of the
    # portrait; video "broll": one cutaway clip (economy footage rung, at most 15 s).
    "avatar": {"economy": 4, "standard": 11, "premium": 25},
    "speech": {"economy": 1, "premium": 2},
    "clone": {"economy": 3, "premium": 30},
    # The Agent (adpilot/agent): one credit buys EXCHANGES_PER_CREDIT exchanges of the
    # tier (Standard: a block of 5, taken at the block's first exchange; Maxim: each one).
    "chat": {"standard": 1, "maxim": 1},
}
EXCHANGES_PER_CREDIT: dict[str, int] = {"standard": 5, "maxim": 1}
CREDIT_WEIGHTS["image"]["look"] = 3
CREDIT_WEIGHTS["video"]["broll"] = 10
BLOCK_KINDS = ("video", "avatar")       # charged per started VIDEO_BLOCK_SECONDS block
VIDEO_BLOCK_SECONDS = 15

# Creative features by plan (approved Dec 2026). Counts are per BRAND and -1 = unlimited:
# "mascots" / "presenters" are how many cast characters a brand may keep. "cartoon_trial"
# is the number of watermarked cartoon stills the Free plan may make in total. "twins" is
# per ACCOUNT: how many digital twins (own face + voice, Twin Studio) the account may keep.
# "agent_credits": Agent credits from the house per billing period (used before the plan's
# credits, not carried over; -1 = unlimited); "agent_maxim": the Agent's Maxim tier;
# "agent_daily": the council's note on the Dashboard's daily card (a house cost).
AGENT_CREDITS: dict[str, int] = {"free": 3, "creator": 3, "business": 9, "agency": 27, "agency_pro": 81,
                                 "enterprise": 81, "owner": -1}
PLAN_FEATURES: dict[str, dict] = {
    "free": {"cartoon": True, "cartoon_trial": 2, "mascots": 0, "remix": False, "clone": False,
             "restyle": False, "presenters": 0, "premium_presenter": False, "twins": 0,
            "agent_credits": AGENT_CREDITS["free"], "agent_maxim": False, "agent_daily": False},
    "creator": {"cartoon": True, "cartoon_trial": 0, "mascots": 1, "remix": True, "clone": False,
                "restyle": False, "presenters": 1, "premium_presenter": False, "twins": 1,
               "agent_credits": AGENT_CREDITS["creator"], "agent_maxim": False, "agent_daily": False},
    "business": {"cartoon": True, "cartoon_trial": 0, "mascots": 3, "remix": True, "clone": True,
                 "restyle": True, "presenters": 3, "premium_presenter": True, "twins": 3,
                "agent_credits": AGENT_CREDITS["business"], "agent_maxim": True, "agent_daily": True},
    "agency": {"cartoon": True, "cartoon_trial": 0, "mascots": -1, "remix": True, "clone": True,
               "restyle": True, "presenters": 10, "premium_presenter": True, "twins": 10,
              "agent_credits": AGENT_CREDITS["agency"], "agent_maxim": True, "agent_daily": True},
    "agency_pro": {"cartoon": True, "cartoon_trial": 0, "mascots": -1, "remix": True, "clone": True,
                   "restyle": True, "presenters": -1, "premium_presenter": True, "twins": -1,
                  "agent_credits": AGENT_CREDITS["agency_pro"], "agent_maxim": True, "agent_daily": True},
    "enterprise": {"cartoon": True, "cartoon_trial": 0, "mascots": -1, "remix": True, "clone": True,
                   "restyle": True, "presenters": -1, "premium_presenter": True, "twins": -1,
                  "agent_credits": AGENT_CREDITS["enterprise"], "agent_maxim": True, "agent_daily": True},
    "owner": {"cartoon": True, "cartoon_trial": 0, "mascots": -1, "remix": True, "clone": True,
              "restyle": True, "presenters": -1, "premium_presenter": True, "twins": -1,
             "agent_credits": AGENT_CREDITS["owner"], "agent_maxim": True, "agent_daily": True},
}
FEATURE_KEYS = ("cartoon", "cartoon_trial", "mascots", "remix", "clone", "restyle", "presenters",
                "premium_presenter", "twins", "agent_credits", "agent_maxim", "agent_daily")
for _k, _p in PLANS.items():
    _p["features"] = dict(PLAN_FEATURES[_k])

# add-ons (EUR ex VAT). kind -> what it grants.
ADDONS: dict[str, dict] = {
    "credits_100": {"grants": "credits", "qty": 100, "price_eur": 15.0},
    "credits_500": {"grants": "credits", "qty": 500, "price_eur": 75.0},
    "credits_2000": {"grants": "credits", "qty": 2000, "price_eur": 299.0},
    "publishes_100": {"grants": "publishes", "qty": 100, "price_eur": 15.0},
    "extra_brand": {"grants": "brands", "qty": 1, "price_eur": 12.0},
    "extra_seat": {"grants": "seats", "qty": 1, "price_eur": 10.0},
}

BAL = "entitlements"      # counters collection (rid "balance") + period record
BAL_RID = "balance"
PERIOD_RID = "period"
RES = "reservations"
LEDGER = "ledger"
PERIOD_DAYS = 30

# Card trial (Business / Agency, 14 days): while Stripe reports the plan subscription
# as "trialing" (no invoice paid yet) the INCLUDED allowance is capped regardless of
# plan, the 4K tiers are closed and overage is off, so a trial that burns everything
# and cancels on day 13 costs the house at most TRIAL_CAP worth of credits. Purchased
# packs are untouched. When the first invoice is paid (status "active") the counters
# are topped up to the plan's full allowance for the current period (lift_trial_cap).
TRIAL_CAP = {"credits": 150, "publishes": 30}
TRIAL_CLOSED = {"image": ("4k",), "video": ("4k",)}     # kind -> qualities closed during the trial
TRIAL_CAP_KEY = "trialCap"                               # on the period record while capped


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class EntitlementError(Exception):
    status_code = 402
    code = "entitlement"

    def __init__(self, detail: str, *, status_code: Optional[int] = None, code: Optional[str] = None):
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class NotEntitled(EntitlementError):
    status_code = 402
    code = "not_in_plan"


class QuotaExceeded(EntitlementError):
    status_code = 402
    code = "quota_exceeded"


class OverageCapReached(QuotaExceeded):
    """Overage is on, but this would take the period's overage past the account's
    monthly spending cap (billing_overage)."""
    code = "overage_cap_reached"


class AccountNotActive(EntitlementError):
    code = "account_inactive"


class StoreUnavailable(EntitlementError):
    status_code = 503
    code = "store_unavailable"


def http_error(e: EntitlementError):
    """The FastAPI HTTPException for an entitlement error (detail + code)."""
    from fastapi import HTTPException

    return HTTPException(e.status_code, e.detail, headers={"X-AdPilot-Code": e.code})


# --------------------------------------------------------------------------- #
# Catalog helpers
# --------------------------------------------------------------------------- #
def canonical_plan(name: Optional[str]) -> str:
    n = (name or "").strip().lower()
    n = PLAN_ALIASES.get(n, n)
    return n if n in PLANS else DEFAULT_PLAN


def plan(name: Optional[str]) -> dict:
    return PLANS[canonical_plan(name)]


def is_purchasable(name: str) -> bool:
    return (name or "") in PURCHASABLE_PLANS


def feature(plan_name: Optional[str], key: str):
    """A plan's value for a creative feature (see PLAN_FEATURES)."""
    if key not in FEATURE_KEYS:
        raise ValueError(f"unknown feature {key!r}")
    return plan(plan_name)["features"][key]


# what to call a feature in an entitlement error (tenant-facing, no provider names)
_FEATURE_LABEL = {"cartoon": "Cartoon style", "remix": "Ad remix", "clone": "Video ad clone",
                  "restyle": "Own-ad restyle", "premium_presenter": "The premium presenter tier",
                  "mascots": "Brand mascots", "presenters": "Generated presenters", "twins": "Twin Studio",
                  "agent_maxim": "The Agent's Maxim tier",
                  "agent_daily": "The Agent's daily note"}


def require_feature(account_id: Optional[str], key: str) -> dict:
    """Raise NotEntitled unless the account's plan includes ``key``; returns the plan."""
    p = plan(plan_of(_norm(account_id)))
    v = p["features"].get(key)
    if v is False or v == 0:
        raise NotEntitled(f"{_FEATURE_LABEL.get(key, key)} isn't included in the {p['name']} plan — "
                          "upgrade to use it.")
    return p


def cast_limit(account_id: Optional[str], key: str) -> int:
    """How many cast ``key`` ("mascots" / "presenters") a brand may keep, or "twins" an
    account may keep (-1 = unlimited)."""
    if key not in ("mascots", "presenters", "twins"):
        raise ValueError(f"unknown cast kind {key!r}")
    return int(plan(plan_of(_norm(account_id)))["features"][key])


def credits_for(kind: str, units: int = 1, *, quality: str = "standard",
                duration_s: int = VIDEO_BLOCK_SECONDS) -> int:
    """Credits ``units`` of ``kind`` cost. Video is charged per started 15 s block."""
    table = CREDIT_WEIGHTS.get(kind)
    if table is None:
        raise ValueError(f"unknown kind {kind!r}")
    w = table.get(quality)
    if w is None:
        raise ValueError(f"unknown quality {quality!r} for {kind}")
    n = max(0, int(units))
    if kind in BLOCK_KINDS:
        n *= max(1, math.ceil(max(1, int(duration_s)) / VIDEO_BLOCK_SECONDS))
    return w * n


def catalog() -> list[dict]:
    """The customer-facing plan list (internal plans excluded)."""
    out = []
    for key, p in PLANS.items():
        if p.get("internal"):
            continue
        out.append({"plan": key, **{k: (list(v) if isinstance(v, tuple) else v) for k, v in p.items()}})
    return out


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _store():
    from .store import get_store

    return get_store()


def _now_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).isoformat(timespec="seconds")


def _norm(aid: Optional[str]) -> str:
    return (aid or "").strip().lower() or "default"


def _subscription(aid: str) -> dict:
    from . import accounts

    try:
        return accounts.get_or_create(aid)
    except accounts.AccountStoreError as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e


def plan_of(aid: str) -> str:
    return canonical_plan(_subscription(_norm(aid)).get("plan"))


def unlimited(aid: str) -> bool:
    return plan(plan_of(aid))["credits"] < 0


def _count_credits(kind: str, meter: str, delta: float) -> None:
    """Platform-wide credit movement per day (ops metrics). Never raises."""
    try:
        from .observability import metrics

        metrics.incr(f"credits_{kind}_{meter}", abs(float(delta or 0)))
    except Exception:
        pass


def _ledger(aid: str, kind: str, meter: str, delta: float, *, ref: str = "", actor: str = "",
            note: str = "", reservation: str = "", rid: Optional[str] = None,
            extra: Optional[dict] = None) -> dict:
    rec = {"ts": _now_iso(), "kind": kind, "meter": meter, "delta": delta, "ref": ref,
           "actor": actor, "note": (note or "")[:300], "reservationId": reservation, **(extra or {})}
    _count_credits(kind, meter, delta)
    try:
        return _store().put_record(LEDGER, rid or secrets.token_hex(12), rec, _norm(aid))
    except Exception as e:   # the balance change already happened; never lose it silently
        _log.error("ledger write failed for %s (%s %s %s): %s", aid, kind, meter, delta, e)
        return rec


def _idem_rid(prefix: str, ref: str) -> str:
    return prefix + hashlib.sha256(ref.encode("utf-8")).hexdigest()[:32]


def _ensure(aid: str, *, roll: bool = True) -> dict:
    """Initialise the account's counters once (race-safe: set only if absent).
    ``roll``: also start the next monthly allowance window of an annual plan."""
    aid = _norm(aid)
    s = _store()
    try:
        per = s.get_record(BAL, PERIOD_RID, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if per:
        return _roll_publish_window(aid, _roll_if_due(aid, per)) if roll else per
    sub = _subscription(aid)
    p = plan(sub.get("plan"))
    c = sub.get("credits") or {}
    inc = int(c.get("included", p["credits"]) if c else p["credits"])
    pur = int(c.get("purchased", 0) or 0)
    used = int(c.get("used", 0) or 0)
    if inc < 0 or p["credits"] < 0:
        inc_rem, pur_rem = 0, pur
    else:
        remaining = max(0, inc + pur - used)
        inc_rem = max(0, inc - used)
        pur_rem = max(0, remaining - inc_rem)
    now = datetime.now(timezone.utc)
    try:
        for fld, val in (("includedRemaining", inc_rem), ("purchasedRemaining", pur_rem), ("used", used),
                         ("publishesIncludedRemaining", max(0, p["publishes"])),
                         ("publishesPurchasedRemaining", 0), ("publishesUsed", 0),
                         ("byoRemaining", max(0, p["byo_gen_cap"])), ("byoUsed", 0),
                         ("extraBrands", 0), ("extraSeats", 0), ("houseSpendUsd", 0),
                         (AG_HOUSE, max(0, _agent_allowance(p))), *((f, 0) for f in AG_FIELDS)):
            s.set_counter(BAL, BAL_RID, fld, val, aid, only_if_absent=True)
        per = s.put_record(BAL, PERIOD_RID, {
            "plan": canonical_plan(sub.get("plan")),
            "periodStart": _now_iso(now),
            "periodEnd": None if p.get("credits_one_time") else _now_iso(now + timedelta(days=PERIOD_DAYS)),
        }, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    _ledger(aid, "init", "credits", inc_rem + pur_rem, note="initialised from subscription")
    trial = _stripe_trial(aid)
    if trial:
        per = _apply_cap(aid, per, ends_at=trial.get("endsAt"), quiet=True)
    return per


def _counters(aid: str) -> dict:
    try:
        return _store().get_counters(BAL, BAL_RID, _norm(aid)) or {}
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e


# --------------------------------------------------------------------------- #
# Opt-in metered overage (adpilot/billing_overage.py)
# --------------------------------------------------------------------------- #
# Counters (balance): ovReservedE4 = overage taken against this period's cap (EUR x
# 10 000, reserved + used), ovSpendE4 = overage actually used (billed), ovCredits /
# ovPublishes = units used. All reset when a period starts. A reservation remembers
# the period it took overage in; giving it back after the reset is a no-op.
OV_RESERVED, OV_SPEND = "ovReservedE4", "ovSpendE4"
OV_FIELDS = (OV_RESERVED, OV_SPEND, "ovCredits", "ovPublishes")


def _period_key(aid: str) -> str:
    try:
        per = _store().get_record(BAL, PERIOD_RID, _norm(aid)) or {}
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    return str(per.get("periodStart") or "")


def _ov_take(aid: str, meter: str, units: int) -> Optional[dict]:
    """Take ``units`` of ``meter`` as overage against the account's monthly cap, in
    ONE atomic add (then compared with the cap; over it, the add is given back).
    None when overage is off for the account / meter. Raises OverageCapReached."""
    units = int(units)
    if units <= 0:
        return None
    from . import billing_overage as bo

    cfg = bo.active(aid, meter)
    if cfg is None:
        return None
    price, cap = cfg
    cost = units * price
    s = _store()
    try:
        total = int(s.add_counter(BAL, BAL_RID, OV_RESERVED, cost, aid))
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if total > cap:
        try:
            s.add_counter(BAL, BAL_RID, OV_RESERVED, -cost, aid)
        except Exception as e:                    # kept: less room, never more
            _log.error("overage give-back failed for %s: %s", aid, type(e).__name__)
        used = max(0, total - cost)
        raise OverageCapReached(
            f"Your monthly overage cap of €{cap / bo.E4:.2f} is reached (€{used / bo.E4:.2f} used this "
            f"period; this needs €{cost / bo.E4:.2f}). Raise the cap in Billing, top up or upgrade.")
    return {"meter": meter, "units": units, "priceE4": price, "e4": cost, "period": _period_key(aid)}


def _ov_give_back(aid: str, ov: Optional[dict], units: Optional[int] = None) -> None:
    """Give back reserved overage (all, or ``units`` of it) to this period's cap."""
    if not ov:
        return
    n = int(ov.get("units") or 0) if units is None else min(int(units), int(ov.get("units") or 0))
    if n <= 0:
        return
    try:
        if ov.get("period") != _period_key(aid):
            return                                   # a new period started: its counter is fresh
        _store().add_counter(BAL, BAL_RID, OV_RESERVED, -n * int(ov.get("priceE4") or 0), aid)
    except Exception as e:
        _log.error("overage give-back failed for %s: %s", aid, type(e).__name__)


def _ov_record_use(aid: str, ov: dict, units: int, *, rid: str, ref: str = "", reservation: str = "",
                   settle_s: float = 0.0, live_at: Optional[str] = None) -> Optional[str]:
    """Bill ``units`` of overage that were really used: period counters, ONE ledger
    entry (the unit of Stripe reporting) and its report job. Returns the entry id.
    ``live_at``: when the use really happens (a post handed to Facebook's scheduler
    goes live later); it is reported then, ``settle_s`` after it."""
    units = int(units)
    if not ov or units <= 0:
        return None
    from . import billing_overage as bo

    meter = ov["meter"]
    price = int(ov.get("priceE4") or 0)
    s = _store()
    for fld, amt in ((OV_SPEND, units * price), (bo.METERS[meter]["counter"], units)):
        try:
            s.add_counter(BAL, BAL_RID, fld, amt, aid)
        except Exception as e:
            _log.error("overage counter %s failed for %s: %s", fld, aid, type(e).__name__)
    _ledger(aid, "overage", meter, -units, ref=ref, reservation=reservation, rid=rid,
            note=f"{units} {meter} beyond the allowance",
            extra={"units": units, "priceE4": price, "amountE4": units * price, "refunded": False,
                   "reportedAt": None, **({"liveAt": live_at} if live_at else {})})
    bo.queue_report(aid, rid, delay_s=settle_s)
    return rid


def _ov_refund_use(aid: str, taken: dict) -> bool:
    """Undo a used publish overage (the post did not go live after all). Once per
    ledger entry; False when there was nothing (left) to undo."""
    from . import billing_overage as bo

    ov = taken.get("overage") or {}
    n = int(ov.get("units") or 0)
    if n <= 0:
        return False
    s = _store()
    lid = str(taken.get("overageEntry") or "")
    rec = None
    try:
        rec = s.get_record(LEDGER, lid, aid) if lid else None
        if rec and rec.get("refunded"):
            return False                             # given back already
        if rec:
            s.put_record(LEDGER, lid, {**{k: v for k, v in rec.items() if k not in ("id", "accountId")},
                                       "refunded": True, "refundedAt": _now_iso()}, aid)
    except Exception as e:
        _log.error("overage ledger refund failed for %s: %s", aid, type(e).__name__)
    if ov.get("period") == _period_key(aid):
        for fld, amt in ((OV_SPEND, -n * int(ov.get("priceE4") or 0)), (bo.METERS[ov["meter"]]["counter"], -n)):
            try:
                s.add_counter(BAL, BAL_RID, fld, amt, aid)
            except Exception as e:
                _log.error("overage counter %s refund failed for %s: %s", fld, aid, type(e).__name__)
    _ov_give_back(aid, ov)
    if rec and rec.get("reportedAt"):
        bo.queue_cancel(aid, lid)
    return True


# --------------------------------------------------------------------------- #
# Account state
# --------------------------------------------------------------------------- #
def require_active(account_id: Optional[str]) -> dict:
    """The account's subscription record if it may use paid features, else raises
    AccountNotActive (402 past due / canceled, 403 admin hold)."""
    from . import accounts

    acct = _subscription(_norm(account_id))
    try:
        accounts.assert_active(acct)
    except accounts.AccountInactive as e:
        raise AccountNotActive(e.detail, status_code=e.status_code) from None
    return acct


def snapshot(account_id: Optional[str]) -> dict:
    """Everything a dashboard needs: plan, period, both meters, BYO usage, limits."""
    aid = _norm(account_id)
    sub = _subscription(aid)
    pkey = canonical_plan(sub.get("plan"))
    p = PLANS[pkey]
    per = _ensure(aid)
    c = _counters(aid)
    unl = p["credits"] < 0
    inc_rem, pur_rem = int(c.get("includedRemaining", 0)), int(c.get("purchasedRemaining", 0))
    pub_unl = p["publishes"] < 0
    cap = trial_cap(per)
    return {
        "account": aid, "plan": pkey, "plan_name": p["name"], "status": sub.get("status"),
        "periodStart": per.get("periodStart"), "periodEnd": per.get("periodEnd"),
        # the trial cap, so the studio can say what the allowance is until the first payment
        "trial": ({"capped": True, "credits_cap": int(cap["credits"]), "publishes_cap": int(cap["publishes"]),
                   "ends_at": cap.get("endsAt")} if cap else {"capped": False}),
        "credits": {
            "unlimited": unl, "one_time": bool(p.get("credits_one_time")),
            "allowance": min(p["credits"], int(cap["credits"])) if cap and not unl else p["credits"],
            "includedRemaining": None if unl else inc_rem,
            "purchasedRemaining": pur_rem,
            "remaining": None if unl else inc_rem + pur_rem,
            "used": int(c.get("used", 0)),
        },
        "publishes": {
            "unlimited": pub_unl,
            "allowance": min(p["publishes"], int(cap["publishes"])) if cap and not pub_unl else p["publishes"],
            "includedRemaining": None if pub_unl else int(c.get("publishesIncludedRemaining", 0)),
            "purchasedRemaining": int(c.get("publishesPurchasedRemaining", 0)),
            "remaining": None if pub_unl else int(c.get("publishesIncludedRemaining", 0))
            + int(c.get("publishesPurchasedRemaining", 0)),
            "used": int(c.get("publishesUsed", 0)),
        },
        "byo": {"allowed": bool(p["byo"]), "cap": p["byo_gen_cap"],
                "remaining": None if p["byo_gen_cap"] < 0 else int(c.get("byoRemaining", 0)),
                "used": int(c.get("byoUsed", 0))},
        "limits": {"brands": brand_limit(aid, _plan=p, _c=c), "seats": seat_limit(aid, _plan=p, _c=c),
                   "video": bool(p["video"]), "watermark": bool(p["watermark"]),
                   "paid_networks": list(p["paid_networks"]), "features": dict(p["features"])},
        "houseSpendUsd": round(float(c.get("houseSpendUsd", 0) or 0), 4),
        "agent": _agent_block(p, c),
    }


# --------------------------------------------------------------------------- #
# Reservations (credits / BYO cap)
# --------------------------------------------------------------------------- #
@dataclass
class Reservation:
    id: str
    account_id: str
    kind: str
    units: int
    credits: int
    byo: bool = False
    unlimited: bool = False
    taken: dict = field(default_factory=dict)       # {counter field: amount drawn}
    meta: dict = field(default_factory=dict)
    status: str = "reserved"
    overage: dict = field(default_factory=dict)     # credits taken as overage (billing_overage)

    @property
    def per_unit(self) -> float:
        return (self.credits / self.units) if self.units else 0.0


def reserve(account_id: Optional[str], kind: str, units: int = 1, *, byo: bool = False,
            quality: str = "standard", duration_s: int = VIDEO_BLOCK_SECONDS,
            meta: Optional[dict] = None, idempotency_key: Optional[str] = None) -> Reservation:
    """Atomically set aside what ``units`` of ``kind`` cost, before doing the work.

    House keys draw from includedRemaining then purchasedRemaining; ``byo=True``
    draws from the plan's BYO cap (byoRemaining) instead. Raises NotEntitled (the
    plan lacks video / BYO), QuotaExceeded (not enough left), StoreUnavailable."""
    aid = _norm(account_id)
    units = max(0, int(units))
    p = plan(plan_of(aid))
    if kind == "video" and not p["video"]:
        raise NotEntitled(f"Video isn't available on the {p['name']} plan — upgrade to a paid plan "
                          "to generate video spots.")
    if byo and not p["byo"]:
        raise NotEntitled(f"Using your own API keys isn't available on the {p['name']} plan.")
    if p.get("credits_one_time") and units:
        _require_verified_email(aid)
    credits = credits_for(kind, units, quality=quality, duration_s=duration_s)
    rid = _idem_rid("r", idempotency_key) if idempotency_key else secrets.token_hex(12)
    s = _store()
    if idempotency_key:
        try:
            prev = s.get_record(RES, rid, aid)
        except Exception as e:
            raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
        if prev:
            return _res_from(prev, aid)
    cap = trial_cap(_ensure(aid))
    if cap and quality in TRIAL_CLOSED.get(kind, ()):
        raise NotEntitled("The 4K tier isn't available during the trial — it opens with your first payment. "
                          "Choose the standard or premium tier meanwhile.", code="trial_cap")
    unl = (p["byo_gen_cap"] < 0) if byo else (p["credits"] < 0)
    taken: dict = {}
    ov: dict = {}
    if credits and not unl:
        fields = ["byoRemaining"] if byo else ["includedRemaining", "purchasedRemaining"]
        from .store.records import InsufficientBalance

        try:
            taken = s.draw_down(BAL, BAL_RID, fields, credits, aid)
        except InsufficientBalance as e:
            left = _left(aid, fields, e)
            if not byo and not cap:          # no metered overage on an unpaid card trial
                got = _reserve_with_overage(aid, fields, credits, left)
                if got is not None:
                    taken, ov = got
            if not ov:
                what = "BYO generation allowance" if byo else "credits"
                raise QuotaExceeded(f"Not enough {what}: this needs {credits}, {left} left. "
                                    "Top up or upgrade your plan to continue.") from None
        except EntitlementError:
            raise
        except Exception as e:
            raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    res = Reservation(id=rid, account_id=aid, kind=kind, units=units, credits=credits, byo=byo,
                      unlimited=unl, taken=taken, meta=dict(meta or {}), overage=ov)
    try:
        s.put_record(RES, rid, _res_to(res), aid)
    except Exception as e:
        _refund(res, res.taken)          # don't keep credits we can't account for
        _ov_give_back(aid, res.overage)
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    _ledger(aid, "reserve", "byo" if byo else "credits", -credits, reservation=rid,
            note=f"{kind} x{units}")
    return res


def _left(aid: str, fields: list, e) -> int:
    """What the fields still hold after an InsufficientBalance (Convex doesn't say)."""
    if getattr(e, "available", None) is not None:
        return max(0, int(e.available or 0))
    c = _counters(aid)
    return sum(max(0, int(c.get(f, 0) or 0)) for f in fields)


def _reserve_with_overage(aid: str, fields: list, credits: int, left: int):
    """Credits ran out: draw what is left and take the shortfall as overage (within the
    cap). ``(taken, overage)``, or None when overage is off. Raises OverageCapReached."""
    from .store.records import InsufficientBalance

    for _ in range(4):
        ov = _ov_take(aid, "credits", credits - left)
        if ov is None:
            return None
        if left <= 0:
            return {}, ov
        try:
            return _store().draw_down(BAL, BAL_RID, fields, left, aid), ov
        except InsufficientBalance as e:         # someone drew meanwhile: try again
            _ov_give_back(aid, ov)
            left = _left(aid, fields, e)
        except Exception as e:
            _ov_give_back(aid, ov)
            raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    raise QuotaExceeded(f"Not enough credits: this needs {credits}. Try again in a moment.")


def _res_to(r: Reservation) -> dict:
    return {"kind": r.kind, "units": r.units, "credits": r.credits, "byo": r.byo,
            "unlimited": r.unlimited, "taken": r.taken, "meta": r.meta, "status": r.status,
            "overage": r.overage, "ts": _now_iso()}


def _res_from(rec: dict, aid: str) -> Reservation:
    return Reservation(id=rec["id"], account_id=aid, kind=rec.get("kind", ""), units=int(rec.get("units", 0)),
                       credits=int(rec.get("credits", 0)), byo=bool(rec.get("byo")),
                       unlimited=bool(rec.get("unlimited")), taken=dict(rec.get("taken") or {}),
                       meta=dict(rec.get("meta") or {}), status=rec.get("status", "reserved"),
                       overage=dict(rec.get("overage") or {}))


def get_reservation(account_id: Optional[str], reservation_id: str) -> Optional[Reservation]:
    """A stored reservation of ``account_id`` (None if unknown) — for background jobs
    that reserve in the request and commit/release when the work finishes."""
    aid = _norm(account_id)
    try:
        rec = _store().get_record(RES, reservation_id, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    return _res_from(rec, aid) if rec else None


def _refund(res: Reservation, amounts: dict) -> None:
    """Give drawn amounts back to the fields they came from."""
    s = _store()
    for fld, amt in (amounts or {}).items():
        if amt:
            try:
                s.add_counter(BAL, BAL_RID, fld, amt, res.account_id)
            except Exception as e:
                _log.error("refund failed for %s %s=%s (reservation %s): %s",
                           res.account_id, fld, amt, res.id, e)


def _split_refund(res: Reservation, refund_credits: int) -> dict:
    """Which fields to refund ``refund_credits`` to: purchased first (it was drawn
    last), then included; BYO back to byoRemaining."""
    out: dict = {}
    left = refund_credits
    for fld in ("byoRemaining", "purchasedRemaining", "includedRemaining"):
        t = min(int(res.taken.get(fld, 0) or 0), left)
        if t:
            out[fld] = t
            left -= t
    return out


def commit(res: Reservation, used_units: Optional[int] = None, *, ref: str = "") -> Reservation:
    """Bill the work actually done. ``used_units`` < reserved units refunds the rest
    (e.g. 6 images reserved, 4 produced). Idempotent per reservation."""
    if res.status != "reserved":
        return res
    used_units = res.units if used_units is None else max(0, min(res.units, int(used_units)))
    used_credits = int(round(res.per_unit * used_units))
    refund = res.credits - used_credits
    ov_units = int((res.overage or {}).get("units") or 0)
    ov_back = min(ov_units, max(0, refund))          # overage was drawn last: refunded first
    if refund > 0 and not res.unlimited:
        _refund(res, _split_refund(res, refund - ov_back))
    if ov_back:
        _ov_give_back(res.account_id, res.overage, ov_back)
    if ov_units - ov_back > 0:
        _ov_record_use(res.account_id, res.overage, ov_units - ov_back, rid=_idem_rid("o", "credits:" + res.id),
                       ref=ref, reservation=res.id)
    s = _store()
    try:
        if used_credits:
            s.add_counter(BAL, BAL_RID, "byoUsed" if res.byo else "used", used_credits, res.account_id)
    except Exception as e:
        _log.error("usage counter update failed for %s: %s", res.account_id, e)
    res.status = "committed"
    try:
        s.put_record(RES, res.id, {**_res_to(res), "usedUnits": used_units, "usedCredits": used_credits},
                     res.account_id)
    except Exception as e:
        _log.error("reservation %s commit record failed: %s", res.id, e)
    _ledger(res.account_id, "consume", "byo" if res.byo else "credits", -used_credits, ref=ref,
            reservation=res.id, note=f"{res.kind} x{used_units}")
    if refund > 0:
        _ledger(res.account_id, "refund", "byo" if res.byo else "credits", refund,
                reservation=res.id, note="unused part of the reservation")
    return res


def release(res: Optional[Reservation], *, note: str = "work failed") -> None:
    """Cancel a reservation: everything drawn goes back (failed work isn't billed)."""
    if res is None or res.status != "reserved":
        return
    if not res.unlimited:
        _refund(res, res.taken)
    _ov_give_back(res.account_id, res.overage)
    res.status = "released"
    try:
        _store().put_record(RES, res.id, _res_to(res), res.account_id)
    except Exception as e:
        _log.error("reservation %s release record failed: %s", res.id, e)
    _ledger(res.account_id, "refund", "byo" if res.byo else "credits", res.credits,
            reservation=res.id, note=note)


# --------------------------------------------------------------------------- #
# The Agent: exchanges metered in credits (adpilot/agent)
# --------------------------------------------------------------------------- #
# Counters (balance, reset every period): agentHouseRemaining = house Agent credits left
# (PLAN_FEATURES agent_credits), agentExchanges = exchanges this period (all tiers),
# agentStdExchanges = Standard exchanges this period (the block position is derived from
# it: credit n buys exchanges 5n-4 .. 5n), agentCredits = credits the Agent took this
# period (house + plan). BYO exchanges (the account's own model key) cost nothing.
AG_HOUSE = "agentHouseRemaining"
AG_FIELDS = ("agentExchanges", "agentStdExchanges", "agentCredits")
AGENT_TIERS = tuple(EXCHANGES_PER_CREDIT)


def _agent_allowance(p: dict) -> int:
    return int(p["features"].get("agent_credits", 0))


def _agent_block(p: dict, c: dict) -> dict:
    """The snapshot's "agent" block from the plan and the counters."""
    allowance = _agent_allowance(p)
    std = int(c.get("agentStdExchanges", 0) or 0)
    size = EXCHANGES_PER_CREDIT["standard"]
    return {"exchanges": int(c.get("agentExchanges", 0) or 0), "credits": int(c.get("agentCredits", 0) or 0),
            "house_allowance": None if allowance < 0 else allowance,
            "house_remaining": None if allowance < 0 else max(0, int(c.get(AG_HOUSE, 0) or 0)),
            "in_block": std % size if std % size else (size if std else 0), "block_size": size,
            "tier_max": bool(p["features"].get("agent_maxim"))}


def take_exchange(account_id: Optional[str], tier: str, *, byo: bool = False) -> dict:
    """Count one Agent exchange of ``tier`` ("standard" | "maxim") and charge it when it
    opens a new credit: Standard blocks of EXCHANGES_PER_CREDIT exchanges pay at their
    first exchange, Maxim pays every exchange. House Agent credits go first, then the
    plan's credits through :func:`reserve`. Returns what was taken (give it to
    :func:`refund_exchange` if the model call fails): ``charged``, ``source`` (house |
    included | purchased | byo | None), ``in_block`` (1..size, 0 for BYO), ``block_size``,
    ``house_remaining`` (None = unlimited), ``counted``, ``tier``, ``fields``.
    Raises NotEntitled (Maxim outside the plan), QuotaExceeded (nothing left at the start
    of a block; the exchange is not counted) or StoreUnavailable."""
    if tier not in EXCHANGES_PER_CREDIT:
        raise ValueError(f"unknown agent tier {tier!r}")
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    if tier == "maxim" and not p["features"].get("agent_maxim"):
        raise NotEntitled("The Agent's Maxim tier is not part of your plan. Use the Standard tier, or upgrade "
                          "to Business to open it.", code="agent_tier_not_in_plan")
    _ensure(aid)
    size = EXCHANGES_PER_CREDIT[tier]
    allowance = _agent_allowance(p)
    out = {"charged": False, "source": None, "in_block": 0, "block_size": size,
           "house_remaining": None, "counted": True, "tier": tier, "fields": {}}
    s = _store()
    try:
        s.add_counter(BAL, BAL_RID, "agentExchanges", 1, aid)
        if byo:
            out["source"] = "byo"
            out["house_remaining"] = None if allowance < 0 else max(0, int(_counters(aid).get(AG_HOUSE, 0) or 0))
            return out
        if tier == "standard":
            n = int(s.add_counter(BAL, BAL_RID, "agentStdExchanges", 1, aid))
            out["in_block"] = (n - 1) % size + 1
        else:
            out["in_block"] = 1
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if allowance < 0:                                   # the house workspace: nothing to charge
        return out
    if out["in_block"] != 1:                            # inside a paid block
        out["house_remaining"] = max(0, int(_counters(aid).get(AG_HOUSE, 0) or 0))
        return out
    # the first exchange of a credit: house Agent credits first, then the plan's credits
    from .store.records import InsufficientBalance

    try:
        s.draw_down(BAL, BAL_RID, [AG_HOUSE], 1, aid)
        out["source"] = "house"
    except InsufficientBalance:
        try:
            res = reserve(aid, "chat", 1, quality=tier, meta={"agent": tier})
        except EntitlementError as e:
            _agent_uncount(aid, tier)
            if isinstance(e, QuotaExceeded):
                raise QuotaExceeded("No Agent credits left for this period: top up or upgrade your plan to keep "
                                    "the conversation going.", code=e.code) from None
            raise
        commit(res, ref="agent")
        out["fields"] = dict(res.taken)
        out["source"] = "purchased" if res.taken.get("purchasedRemaining") else "included"
    except EntitlementError:
        raise
    except Exception as e:
        _agent_uncount(aid, tier)
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    out["charged"] = True
    try:
        s.add_counter(BAL, BAL_RID, "agentCredits", 1, aid)
    except Exception as e:
        _log.error("agent credit counter failed for %s: %s", aid, e)
    out["house_remaining"] = max(0, int(_counters(aid).get(AG_HOUSE, 0) or 0))
    _ledger(aid, "agent", "house" if out["source"] == "house" else "credits", -1,
            note=f"agent {tier}: exchanges {size} per credit" if size > 1 else f"agent {tier}")
    return out


def _agent_uncount(aid: str, tier: str) -> None:
    s = _store()
    for fld in ("agentExchanges",) + (("agentStdExchanges",) if tier == "standard" else ()):
        try:
            s.add_counter(BAL, BAL_RID, fld, -1, aid, floor=0)
        except Exception as e:
            _log.error("agent counter rollback failed for %s %s: %s", aid, fld, e)


def refund_exchange(account_id: Optional[str], taken: Optional[dict]) -> None:
    """The model gave no answer: the exchange is not counted and whatever
    :func:`take_exchange` charged goes back (house credit, or the plan's credits).
    Idempotent per ``taken`` (never raises)."""
    if not taken or not taken.get("counted"):
        return
    aid = _norm(account_id)
    taken["counted"] = False
    _agent_uncount(aid, taken.get("tier", "standard"))
    if not taken.get("charged"):
        return
    s = _store()
    try:
        s.add_counter(BAL, BAL_RID, "agentCredits", -1, aid, floor=0)
        if taken.get("source") == "house":
            s.add_counter(BAL, BAL_RID, AG_HOUSE, 1, aid)
        else:
            for fld, amt in (taken.get("fields") or {}).items():
                if amt:
                    s.add_counter(BAL, BAL_RID, fld, amt, aid)
            s.add_counter(BAL, BAL_RID, "used", -1, aid, floor=0)
    except Exception as e:
        _log.error("agent refund failed for %s: %s", aid, e)
    taken["charged"] = False
    _ledger(aid, "refund", "house" if taken.get("source") == "house" else "credits", 1,
            note="agent exchange without an answer")


def record_house_spend(account_id: Optional[str], usd: float) -> None:
    """Track house-key provider spend per account (never call for BYO work)."""
    if usd and usd > 0:
        try:
            _store().add_counter(BAL, BAL_RID, "houseSpendUsd", float(usd), _norm(account_id))
        except Exception as e:
            _log.error("house spend counter failed for %s: %s", account_id, e)


def available(account_id: Optional[str], *, byo: bool = False) -> Optional[int]:
    """Credits (or, with ``byo``, BYO-cap units) left right now; None = unlimited."""
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    if (p["byo_gen_cap"] if byo else p["credits"]) < 0:
        return None
    _ensure(aid)
    c = _counters(aid)
    if byo:
        return max(0, int(c.get("byoRemaining", 0)))
    return max(0, int(c.get("includedRemaining", 0))) + max(0, int(c.get("purchasedRemaining", 0)))


def affordable(account_id: Optional[str], kind: str, *, quality: str = "standard",
               byo: bool = False) -> Optional[int]:
    """How many units of ``kind`` the balance still covers (None = unlimited). Callers that
    size a run from the leftover balance must use this, not ``available`` (credits)."""
    left = available(account_id, byo=byo)
    if left is None:
        return None
    return left // max(1, credits_for(kind, 1, quality=quality))


def uses_byo(account: Optional[dict], provider: str) -> bool:
    """True when this account's work on ``provider`` runs on the account's OWN key:
    the plan allows BYO and a key for that provider is stored. Plans without BYO
    always run on the house keys (and pay credits), even if a key was saved."""
    from . import accounts

    if not account or not plan(account.get("plan"))["byo"]:
        return False
    try:
        return bool(accounts.key_for(account, (provider or "").lower()))
    except Exception:
        return False


# Per-account house-key spend cap (ENG-21 / BIL-10). Credits already bound what an
# account can consume; this is the money backstop if a provider's real price drifts
# above the credit price. Default: USD_PER_CREDIT_CEILING x (allowance + purchased
# + already used) per period. ADPILOT_ACCOUNT_SPEND_CAP_USD overrides it with a flat
# per-period number for every customer plan. The house workspace (unlimited) has no
# per-account cap; the platform-wide ceiling (usage.py, ADPILOT_MONTHLY_CAP) still
# applies to all house-key spend.
DEFAULT_USD_PER_CREDIT_CEILING = 0.10


def account_spend_cap_usd(account_id: Optional[str]) -> float:
    """This period's house-key spend cap for the account in USD; -1 = none."""
    import os

    aid = _norm(account_id)
    p = plan(plan_of(aid))
    if p["credits"] < 0:
        return -1.0
    flat = (os.environ.get("ADPILOT_ACCOUNT_SPEND_CAP_USD") or "").strip()
    if flat:
        try:
            return max(0.0, float(flat))
        except ValueError:
            _log.warning("ADPILOT_ACCOUNT_SPEND_CAP_USD is not a number; using the plan default")
    try:
        ceiling = float(os.environ.get("ADPILOT_USD_PER_CREDIT_CEILING") or DEFAULT_USD_PER_CREDIT_CEILING)
    except ValueError:
        ceiling = DEFAULT_USD_PER_CREDIT_CEILING
    _ensure(aid)
    c = _counters(aid)
    pool = int(c.get("includedRemaining", 0)) + int(c.get("purchasedRemaining", 0)) + int(c.get("used", 0))
    return round(max(p["credits"], pool) * ceiling, 4)


def house_budget_units(account_id: Optional[str], desired: int, per_unit_usd: float) -> int:
    """How many of ``desired`` house-key units still fit under the account's spend cap."""
    desired = max(0, int(desired))
    cap = account_spend_cap_usd(account_id)
    if cap < 0 or desired == 0 or per_unit_usd <= 0:
        return desired
    spent = float(_counters(_norm(account_id)).get("houseSpendUsd", 0) or 0)
    left = cap - spent
    if left <= 0:
        return 0
    return max(0, min(desired, int(left // per_unit_usd)))


# --------------------------------------------------------------------------- #
# Publishing meter (hard cap for everyone, BYO included)
# --------------------------------------------------------------------------- #
def check_publish(account_id: Optional[str], n: int = 1, *, committed: int = 0) -> None:
    """Raise QuotaExceeded if ``n`` more publishes would exceed the plan (no change).

    ``committed`` is the number of posts already queued (scheduled, pending,
    retrying, held for approval) that have not consumed a publish yet: they will
    draw from the same allowance when they go live, so they count as reserved.
    The meter itself is only drawn when a post goes live (``record_publish``); a
    cancelled or failed post simply stops counting as committed."""
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    if p["publishes"] < 0:
        return
    _ensure(aid)
    c = _counters(aid)
    left = int(c.get("publishesIncludedRemaining", 0)) + int(c.get("publishesPurchasedRemaining", 0))
    free = max(0, left - max(0, int(committed or 0)))
    if free < n:
        if committed:
            raise QuotaExceeded(f"Your plan's publishing limit is reached ({left} left, {int(committed)} "
                                f"already scheduled; this needs {n}). Add publishes, upgrade, or cancel "
                                "scheduled posts.")
        raise QuotaExceeded(f"Your plan's publishing limit is reached ({left} left). "
                            "Add publishes or upgrade to post more.")


def publish_room(account_id: Optional[str], *, committed: int = 0) -> Optional[int]:
    """How many more posts may be queued now: remaining publishes minus the
    ``committed`` (queued, not yet published) ones. None = unlimited."""
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    if p["publishes"] < 0:
        return None
    _ensure(aid)
    c = _counters(aid)
    left = int(c.get("publishesIncludedRemaining", 0)) + int(c.get("publishesPurchasedRemaining", 0))
    return max(0, left - max(0, int(committed or 0)))


def record_publish(account_id: Optional[str], n: int = 1, *, ref: str = "", live_at=None) -> dict:
    """Atomically consume ``n`` publishes (included first). Raises QuotaExceeded.

    ``live_at``: when the post goes live (a Facebook-scheduled post is handed over
    days early). A publish billed as overage is reported to Stripe only once that time
    has passed (plus :data:`billing_overage.PUBLISH_SETTLE_S`), so cancelling the post
    before it goes live never bills it."""
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    s = _store()
    taken: dict = {}
    if p["publishes"] >= 0:
        _ensure(aid)
        from .store.records import InsufficientBalance

        try:
            taken = s.draw_down(BAL, BAL_RID, ["publishesIncludedRemaining", "publishesPurchasedRemaining"],
                                n, aid)
        except InsufficientBalance:
            # overage (opt-in): the publish goes live and is billed per unit, within the cap
            ov = _ov_take(aid, "publishes", n)
            if ov is None:
                raise QuotaExceeded("Your plan's publishing limit is reached. "
                                    "Add publishes or upgrade to post more.") from None
            from . import billing_overage as bo

            lid = "o" + secrets.token_hex(15)
            taken = {"overage": ov, "overageEntry": lid}
            now = datetime.now(timezone.utc)
            live = _as_utc(live_at)
            ahead = max(0.0, (live - now).total_seconds()) if live else 0.0
            _ov_record_use(aid, ov, n, rid=lid, ref=ref, settle_s=bo.PUBLISH_SETTLE_S + ahead,
                           live_at=_now_iso(live) if live and ahead else None)
        except Exception as e:
            raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    try:
        s.add_counter(BAL, BAL_RID, "publishesUsed", n, aid)
    except Exception as e:
        _log.error("publishesUsed update failed for %s: %s", aid, e)
    _ledger(aid, "publish", "publishes", -n, ref=ref)
    return taken


def refund_publish(account_id: Optional[str], taken: dict, *, ref: str = "") -> None:
    """Give back publishes recorded for a post that then failed to go live (or a
    Facebook-scheduled post cancelled before it went live). A publish counted in a
    later window (:func:`consume_hold`) is given back to that window."""
    aid = _norm(account_id)
    if isinstance(taken, dict) and "hold" in taken:
        if release_hold(aid, str(taken.get("post") or ""), taken.get("hold")):
            _ledger(aid, "refund", "publishes", 1, ref=ref)
        return
    s = _store()
    n = 0
    taken = dict(taken or {})
    if isinstance(taken.get("overage"), dict):          # a publish billed as overage
        ov = taken.pop("overage")
        if _ov_refund_use(aid, {"overage": ov, "overageEntry": taken.pop("overageEntry", "")}):
            n += int(ov.get("units") or 0)
    for fld, amt in taken.items():
        if amt:
            s.add_counter(BAL, BAL_RID, fld, amt, aid)
            n += amt
    if n:
        s.add_counter(BAL, BAL_RID, "publishesUsed", -n, aid)
        _ledger(aid, "refund", "publishes", n, ref=ref)


# --------------------------------------------------------------------------- #
# Publish holds: posts reserve their publish when they are scheduled
# --------------------------------------------------------------------------- #
# A queued (or held-for-approval) post holds one publish until it goes live, is
# cancelled or fails for good. Holds are an atomic counter per billing window
# (``publish_holds``/<window key>, field ``held``): reserving N is ONE ``add_counter``
# of +N, then the new total is compared with the window's room; a reservation that
# went over gives its N back and is refused. Two concurrent requests therefore can
# never both take the same free room (the later increment sees the earlier one).
# A post records its hold as ``pub_hold = {"w": <window key>, "id": <token>}``;
# releasing it is idempotent (a claim counter per post and token), so two cancels
# racing each other give the publish back once.
HOLDS = "publish_holds"
HOLD_CLAIMS = "publish_hold_claims"


def _epoch_key(dt: Optional[datetime]) -> str:
    return "w" + str(int(dt.timestamp())) if dt else "w0"


def _as_utc(when) -> Optional[datetime]:
    if when is None:
        return None
    if isinstance(when, datetime):
        return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    d = _parse_iso(str(when))
    return d.astimezone(timezone.utc) if d else None


def _anchor_day(start: Optional[datetime], end: datetime) -> int:
    """The day of month the subscription renews on, from one stored period. Stripe
    keeps the anchor day and clamps it to short months (anchor 31: Jan 31 -> Feb 28 ->
    Mar 31), so a period ending on a month's last day, earlier in the month than it
    started, still renews on its start day; otherwise the end's day is the anchor."""
    import calendar

    last = calendar.monthrange(end.year, end.month)[1]
    if start is not None and start.day > end.day and end.day == last:
        return start.day
    return end.day


def _month_step(base: datetime, n: int, day: int) -> datetime:
    """``base`` moved ``n`` calendar months, on ``day`` clamped to that month's length
    (the time of day kept): the renewal boundaries of an anchored subscription."""
    import calendar

    m = base.month - 1 + n
    y, m = base.year + m // 12, m % 12 + 1
    return base.replace(year=y, month=m, day=min(day, calendar.monthrange(y, m)[1]))


def _bounds(per: dict, t: datetime) -> tuple:
    """(start, end) of the billing window containing ``t``. Window 0 is the stored
    period [periodStart, periodEnd); later windows renew monthly on the subscription's
    anchor day from periodEnd (as Stripe renews: anchor 31 gives Feb 28, Mar 31,
    Apr 30, never a drifting Mar 28). A plan without a period end (Free: one-time
    credits) has monthly publishing windows from periodStart."""
    start = _parse_iso(per.get("periodStart")) or t
    end = _parse_iso(per.get("periodEnd"))
    if end is None:
        k = 0
        while add_months(start, k + 1) <= t and k < 1200:
            k += 1
        return add_months(start, k), add_months(start, k + 1)
    if t < end:
        return start, end
    day = _anchor_day(_parse_iso(per.get("periodStart")), end)
    j = 1
    while _month_step(end, j, day) <= t and j < 1200:
        j += 1
    return _month_step(end, j - 1, day), _month_step(end, j, day)


def _current_bounds(per: dict, now: datetime) -> tuple:
    """The window the live balance belongs to: the stored period (until the next one
    is started, e.g. by Stripe's renewal webhook), or Free's current month."""
    if per.get("periodEnd"):
        return _parse_iso(per.get("periodStart")) or now, _parse_iso(per.get("periodEnd"))
    return _bounds(per, now)


def _key_epoch(key: Optional[str]) -> Optional[int]:
    try:
        return int(str(key)[1:]) if key and str(key).startswith("w") else None
    except ValueError:
        return None


def _key_for(per: dict, start: datetime) -> str:
    """A window's counter key: its start time. A paid period started by the renewal a
    few seconds off the previous period's end keeps the key its posts were held
    under then (``publishWindow``, set by :func:`start_period`)."""
    if per.get("periodEnd") and per.get("publishWindow"):
        ps = _parse_iso(per.get("periodStart"))
        if ps is not None and int(ps.timestamp()) == int(start.timestamp()):
            return str(per["publishWindow"])
    return _epoch_key(start)


def _window_of(per: dict, when, now: datetime) -> dict:
    t = max(_as_utc(when) or now, now)
    start, end = _bounds(per, t)
    cs, _ce = _current_bounds(per, now)
    later = int(start.timestamp()) > int(cs.timestamp())
    return {"key": _key_for(per, start), "start": start, "end": end, "current": not later, "later": later}


def publish_window(account_id: Optional[str], when=None) -> dict:
    """The billing window a post going live at ``when`` (None = now) counts against:
    ``{"key", "start", "end", "current", "later"}``. Each scheduled post counts
    against the period in which it is due to go live, so next month's posts never
    use this month's room (and the other way round)."""
    return _window_of(_ensure(_norm(account_id)), when, datetime.now(timezone.utc))


def publish_windows(account_id: Optional[str], whens: list) -> list[dict]:
    """:func:`publish_window` for many times at once (one read of the period)."""
    per = _ensure(_norm(account_id))
    now = datetime.now(timezone.utc)
    return [_window_of(per, w, now) for w in whens]


def _window_cap(aid: str, w: dict, p: dict) -> int:
    """How many publishes the window holds in all: the live balance (remaining
    included + purchased publishes) for the current period, the plan's allowance for
    a later one."""
    if w.get("later"):
        return max(0, int(p["publishes"]))
    c = _counters(aid)
    return int(c.get("publishesIncludedRemaining", 0)) + int(c.get("publishesPurchasedRemaining", 0))


def hold_is_later(account_id: Optional[str], hold: Optional[dict], *, when=None) -> bool:
    """True when the hold belongs to a billing window after the one the live balance
    is for (a Facebook post handed over a month early, or a post going live before
    the renewal has reset the balance): such a post uses its hold in its own window
    (``consume_hold``) instead of this period's balance.

    ``when``: the post's go-live time. The hold then also has to be under the key of
    the window that time falls in now: a hold left under a key no window has any more
    (the period's dates changed and it was not moved, :func:`rekey_holds`) is never
    "later" — the post draws this period's balance instead of going out for free."""
    if not isinstance(hold, dict):
        return False
    w = _key_epoch(hold.get("w"))
    if w is None:
        return False
    aid = _norm(account_id)
    per = _ensure(aid)
    now = datetime.now(timezone.utc)
    if when is not None:
        win = _window_of(per, when, now)
        return bool(win["later"]) and win["key"] == str(hold.get("w"))
    cs, _ce = _current_bounds(per, now)
    return w > (_key_epoch(_key_for(per, cs)) or int(cs.timestamp()))


def move_hold(account_id: Optional[str], old_key: Optional[str], new_key: Optional[str]) -> bool:
    """Move one held (or window-counted) publish from window ``old_key`` to ``new_key``
    without a room check (the post was accepted already). The new window is counted
    first: a failure in between leaves less room, never more."""
    if not old_key or not new_key or old_key == new_key:
        return False
    aid = _norm(account_id)
    s = _store()
    try:
        s.add_counter(HOLDS, str(new_key), "held", 1, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    try:
        s.add_counter(HOLDS, str(old_key), "held", -1, aid)
    except Exception as e:                       # kept in the old window too: less room, never more
        _log.error("publish hold move failed for %s: %s", aid, type(e).__name__)
    return True


def rekey_holds(account_id: Optional[str]) -> int:
    """After the billing period's dates changed (a new period that is not the plain
    renewal, an upgrade from Free, an admin plan change), move every post's publish
    hold to the window its go-live time falls in under the new dates. Returns how
    many moved. Never raises: a hold it cannot move stays where it is, and the post
    then draws its window's balance when it goes live (:func:`hold_is_later`)."""
    try:
        from .publish import scheduler

        return scheduler.rekey_holds(_norm(account_id))
    except Exception as e:
        _log.error("publish holds could not be re-keyed for %s: %s", account_id, type(e).__name__)
        return 0


def consume_hold(account_id: Optional[str], post_id: str, hold: dict) -> dict:
    """Count a post's publish in its own (later) window: the hold stays counted there
    for good (that window's room is the plan allowance minus its holds) and nothing
    is drawn from this period's balance. Returns the ``taken`` to store on the post;
    :func:`refund_publish` gives it back if the post is cancelled before it goes live."""
    return {"hold": dict(hold), "post": str(post_id)}


def log_window_publish(account_id: Optional[str], hold: dict, *, ref: str = "") -> None:
    """Ledger line for a publish counted in a later window (:func:`consume_hold`)."""
    _ledger(_norm(account_id), "publish", "publishes", -1, ref=ref,
            note=f"counted in window {(hold or {}).get('w')}")


def publish_held(account_id: Optional[str], window_key: str) -> int:
    """Publishes held by queued posts in a billing window (and, in a later window,
    by posts already counted there)."""
    try:
        return max(0, int((_store().get_counters(HOLDS, window_key, _norm(account_id)) or {}).get("held", 0)))
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e


def window_room(account_id: Optional[str], window_key: str) -> Optional[dict]:
    """``{"start", "end", "current", "held", "cap", "available"}`` for a window key
    (None for an unknown key or an unlimited plan)."""
    aid = _norm(account_id)
    p = plan(plan_of(aid))
    ep = _key_epoch(window_key)
    if p["publishes"] < 0 or ep is None:
        return None
    w = publish_window(aid, datetime.fromtimestamp(ep, timezone.utc))
    if w["key"] != window_key:
        return None
    held = publish_held(aid, window_key)
    cap = _window_cap(aid, w, p)
    return {"start": _now_iso(w["start"]), "end": _now_iso(w["end"]) if w["end"] else None,
            "current": w["current"], "held": held, "cap": cap, "available": max(0, cap - held)}


def hold_publishes(account_id: Optional[str], n: int, *, when=None, partial: bool = False) -> dict:
    """Reserve ``n`` publishes for posts going live at ``when`` in ONE atomic step.

    Returns ``{"window": key | None, "n": granted}`` (``window`` is None on unlimited
    plans: nothing is held). All or nothing unless ``partial``, which grants what the
    window still covers (at least one). Raises QuotaExceeded / StoreUnavailable."""
    aid = _norm(account_id)
    n = max(0, int(n))
    p = plan(plan_of(aid))
    if n == 0 or p["publishes"] < 0:
        return {"window": None, "n": n}
    w = publish_window(aid, when)
    s = _store()
    try:
        total = int(s.add_counter(HOLDS, w["key"], "held", n, aid))
        cap = _window_cap(aid, w, p)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    over = total - cap
    if over <= 0:
        return {"window": w["key"], "n": n}
    # overage (opt-in): this period's posts beyond the allowance may still be queued as
    # far as the spending cap reaches; they are billed when they go live (record_publish)
    extra = _ov_publish_room(aid) if w.get("current") else None
    if extra:
        over -= extra
        if over <= 0:
            return {"window": w["key"], "n": n}
    give = n if not partial else min(n, over)
    try:
        s.add_counter(HOLDS, w["key"], "held", -give, aid)
    except Exception as e:                       # the hold stays: less room, never more
        _log.error("publish hold give-back failed for %s: %s", aid, type(e).__name__)
    granted = n - give
    if granted > 0:
        return {"window": w["key"], "n": granted}
    before = max(0, total - n)
    if extra is not None:
        raise OverageCapReached(f"Your monthly overage cap is reached ({before} posts already scheduled; this "
                                f"needs {n}). Raise the cap in Billing, add publishes, or cancel scheduled posts.")
    if w.get("current"):
        left = cap
        if before:
            raise QuotaExceeded(f"Your plan's publishing limit is reached ({left} left, {before} "
                                f"already scheduled; this needs {n}). Add publishes, upgrade, or cancel "
                                "scheduled posts.")
        raise QuotaExceeded(f"Your plan's publishing limit is reached ({left} left). "
                            "Add publishes or upgrade to post more.")
    raise QuotaExceeded(f"Your plan's publishing limit for that period is reached ({cap} per period, "
                        f"{before} already scheduled; this needs {n}). Pick another date, upgrade, or "
                        "cancel scheduled posts.")


def _ov_publish_room(aid: str) -> Optional[int]:
    """How many more publishes the overage cap still covers this period (None when
    publish overage is off for the account)."""
    from . import billing_overage as bo

    cfg = bo.active(aid, "publishes")
    if cfg is None:
        return None
    price, cap = cfg
    used = max(0, int(_counters(aid).get(OV_RESERVED, 0) or 0))
    return max(0, (cap - used) // price)


def new_hold(window_key: Optional[str]) -> Optional[dict]:
    """One post's share of a :func:`hold_publishes` grant (None when nothing is held)."""
    return {"w": window_key, "id": secrets.token_hex(6)} if window_key else None


def give_back_holds(account_id: Optional[str], window_key: Optional[str], n: int) -> None:
    """Return granted publishes that no post took (e.g. the post already existed)."""
    if not window_key or n <= 0:
        return
    try:
        _store().add_counter(HOLDS, window_key, "held", -int(n), _norm(account_id))
    except Exception as e:
        _log.error("publish hold give-back failed for %s: %s", account_id, type(e).__name__)


def release_hold(account_id: Optional[str], post_id: str, hold: Optional[dict]) -> bool:
    """Give back one post's hold, once (idempotent per post and hold token)."""
    if not isinstance(hold, dict) or not hold.get("w") or not hold.get("id"):
        return False
    aid = _norm(account_id)
    s = _store()
    try:
        if int(s.add_counter(HOLD_CLAIMS, str(post_id), "h" + str(hold["id"]), 1, aid)) != 1:
            return False
        s.add_counter(HOLDS, str(hold["w"]), "held", -1, aid)
    except Exception as e:                       # kept held: less room, never more
        _log.error("publish hold release failed for %s: %s", post_id, type(e).__name__)
        return False
    return True


# --------------------------------------------------------------------------- #
# Brand / seat limits
# --------------------------------------------------------------------------- #
def brand_limit(account_id: Optional[str], *, _plan: Optional[dict] = None, _c: Optional[dict] = None) -> int:
    p = _plan or plan(plan_of(_norm(account_id)))
    if p["brands"] < 0:
        return -1
    c = _c if _c is not None else _counters(_norm(account_id))
    return p["brands"] + int(c.get("extraBrands", 0) or 0)


def seat_limit(account_id: Optional[str], *, _plan: Optional[dict] = None, _c: Optional[dict] = None) -> int:
    p = _plan or plan(plan_of(_norm(account_id)))
    if p["seats"] < 0:
        return -1
    c = _c if _c is not None else _counters(_norm(account_id))
    return p["seats"] + int(c.get("extraSeats", 0) or 0)


def check_brand_limit(account_id: Optional[str], current_count: int) -> None:
    lim = brand_limit(account_id)
    if lim >= 0 and current_count >= lim:
        raise QuotaExceeded(f"Your plan allows {lim} brand{'s' if lim != 1 else ''} — "
                            "add a brand or upgrade to add more.")


def check_seat_limit(account_id: Optional[str], current_count: int) -> None:
    lim = seat_limit(account_id)
    if lim >= 0 and current_count >= lim:
        raise QuotaExceeded(f"Your plan allows {lim} seat{'s' if lim != 1 else ''} — "
                            "add a seat or upgrade to add more.")


# --------------------------------------------------------------------------- #
# Grants: billing periods (Stripe webhook), purchases, goodwill
# --------------------------------------------------------------------------- #
def start_period(account_id: Optional[str], plan_name: str, period_end, *, period_start=None,
                 ref: str = "", actor: str = "stripe", paid_through=None) -> dict:
    """Begin a billing period on ``plan_name`` (the Stripe ``invoice.paid`` /
    ``customer.subscription.updated`` handler calls this). Resets included credits,
    included publishes and the BYO cap to the plan's allowance (unused included
    credits expire; purchased credits carry over), sets the subscription's plan and
    records periodStart/periodEnd. Idempotent per ``ref`` (e.g. the invoice id).
    ``period_end``/``period_start``: datetime, ISO string or unix seconds.
    ``paid_through`` (annual billing): the end of the paid term. The allowance is
    monthly, so the period ends after one month and :func:`_roll_if_due` starts the
    next monthly allowance window, until ``paid_through``."""
    from . import accounts

    aid = _norm(account_id)
    pkey = canonical_plan(plan_name)
    if pkey not in PLANS:
        raise ValueError(f"unknown plan {plan_name!r}")
    s = _store()
    if ref:
        grid = _idem_rid("g", ref)
        if s.get_record(LEDGER, grid, aid):
            return s.get_record(BAL, PERIOD_RID, aid) or {}
    p = PLANS[pkey]
    accounts.set_plan(aid, pkey, _from_entitlements=True)
    prev_per = _ensure(aid, roll=False)

    def _ts(v, default):
        if v is None:
            return default
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(float(v), timezone.utc)
        if isinstance(v, str):
            d = datetime.fromisoformat(v.replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        return v

    start = _ts(period_start, datetime.now(timezone.utc))
    end = _ts(period_end, start + timedelta(days=PERIOD_DAYS))
    if p["credits"] >= 0:
        s.set_counter(BAL, BAL_RID, "includedRemaining", p["credits"], aid)
    s.set_counter(BAL, BAL_RID, "used", 0, aid)
    s.set_counter(BAL, BAL_RID, "publishesIncludedRemaining", max(0, p["publishes"]), aid)
    s.set_counter(BAL, BAL_RID, "publishesUsed", 0, aid)
    s.set_counter(BAL, BAL_RID, "byoRemaining", max(0, p["byo_gen_cap"]), aid)
    s.set_counter(BAL, BAL_RID, "byoUsed", 0, aid)
    s.set_counter(BAL, BAL_RID, "houseSpendUsd", 0, aid)
    for fld in OV_FIELDS:                       # the overage cap is per period
        s.set_counter(BAL, BAL_RID, fld, 0, aid)
    s.set_counter(BAL, BAL_RID, AG_HOUSE, max(0, _agent_allowance(p)), aid)     # house Agent credits: per period
    for fld in AG_FIELDS:
        s.set_counter(BAL, BAL_RID, fld, 0, aid)
    rec = {"plan": pkey, "periodStart": _now_iso(start), "periodEnd": _now_iso(end)}
    # posts scheduled into this period were held under the previous period's end
    # (``publish_window``): keep that key when the renewal starts within a day of it
    prev_end = _parse_iso((prev_per or {}).get("periodEnd"))
    if prev_end is not None and abs((start - prev_end).total_seconds()) <= 86400:
        rec["publishWindow"] = _epoch_key(prev_end)
    if paid_through is not None:
        pt = _ts(paid_through, end)
        if pt > end:
            rec["paidThrough"] = _now_iso(pt)
    per = s.put_record(BAL, PERIOD_RID, rec, aid)
    _ledger(aid, "grant_plan", "credits", max(0, p["credits"]), ref=ref, actor=actor,
            note=f"period on {pkey}", rid=_idem_rid("g", ref) if ref else None)
    trial = _stripe_trial(aid)
    if trial:                   # the $0 trial invoice: the allowance stays capped until the first payment
        per = _apply_cap(aid, per, ends_at=trial.get("endsAt"), actor=actor)
    rekey_holds(aid)            # the windows may have new dates: queued posts follow them
    return per


def change_plan(account_id: Optional[str], plan_name: str, *, actor: str = "admin") -> dict:
    """An immediate plan change outside Stripe (admin). Paid plans start a fresh
    period; moving to Free keeps at most Free's allowance of what is left."""
    aid = _norm(account_id)
    pkey = canonical_plan(plan_name)
    if PLANS[pkey].get("credits_one_time"):
        from . import accounts

        accounts.set_plan(aid, pkey, _from_entitlements=True)
        _ensure(aid, roll=False)
        c = _counters(aid)
        cap = PLANS[pkey]["credits"]
        s = _store()
        s.set_counter(BAL, BAL_RID, "includedRemaining", min(cap, int(c.get("includedRemaining", 0))), aid)
        s.set_counter(BAL, BAL_RID, "publishesIncludedRemaining",
                      min(PLANS[pkey]["publishes"], int(c.get("publishesIncludedRemaining", 0))), aid)
        s.set_counter(BAL, BAL_RID, "byoRemaining", 0, aid)
        s.set_counter(BAL, BAL_RID, AG_HOUSE, min(max(0, _agent_allowance(PLANS[pkey])), int(c.get(AG_HOUSE, 0))), aid)
        per = s.put_record(BAL, PERIOD_RID, {"plan": pkey, "periodStart": _now_iso(), "periodEnd": None}, aid)
        _ledger(aid, "plan_change", "credits", 0, actor=actor, note=f"moved to {pkey}")
        rekey_holds(aid)
        return per
    return start_period(aid, pkey, None, actor=actor)


def grant(account_id: Optional[str], what: str, qty: int, *, kind: str = "purchase", ref: str = "",
          actor: str = "", note: str = "") -> dict:
    """Add purchased/goodwill ``credits`` | ``publishes`` | ``brands`` | ``seats``.
    ``kind``: purchase (Stripe add-on) | goodwill (admin) | chargeback (negative qty).
    Idempotent per ``ref``. Returns the new snapshot."""
    aid = _norm(account_id)
    fld = {"credits": "purchasedRemaining", "publishes": "publishesPurchasedRemaining",
           "brands": "extraBrands", "seats": "extraSeats"}.get(what)
    if not fld:
        raise ValueError(f"unknown grant {what!r}")
    s = _store()
    rid = _idem_rid("p", f"{what}:{ref}") if ref else None
    if rid and s.get_record(LEDGER, rid, aid):
        return snapshot(aid)
    _ensure(aid)
    s.add_counter(BAL, BAL_RID, fld, int(qty), aid)
    _ledger(aid, kind, what, int(qty), ref=ref, actor=actor, note=note, rid=rid)
    return snapshot(aid)


def ledger(account_id: Optional[str], limit: int = 100) -> list[dict]:
    """The account's ledger, newest first."""
    return _store().list_records(LEDGER, _norm(account_id), limit=limit)


def consume_unchecked(account_id: Optional[str], credits: int, *, note: str = "") -> None:
    """Legacy metering (accounts.meter): take what is available, count it all as used,
    never raise for an empty balance. New code must use reserve/commit."""
    aid = _norm(account_id)
    credits = max(0, int(credits))
    if not credits:
        return
    _ensure(aid)
    s = _store()
    if not unlimited(aid):
        c = _counters(aid)
        avail = max(0, int(c.get("includedRemaining", 0))) + max(0, int(c.get("purchasedRemaining", 0)))
        take = min(avail, credits)
        if take:
            from .store.records import InsufficientBalance

            try:
                s.draw_down(BAL, BAL_RID, ["includedRemaining", "purchasedRemaining"], take, aid)
            except InsufficientBalance:
                pass
    s.add_counter(BAL, BAL_RID, "used", credits, aid)
    _ledger(aid, "consume", "credits", -credits, note=note or "metered")


# --------------------------------------------------------------------------- #
# Free-plan abuse control and mid-period plan switches (billing track)
# --------------------------------------------------------------------------- #
def _require_verified_email(aid: str) -> None:
    """Free-plan generation on the house keys needs a verified owner email
    (BIL-19). Paid plans are verified by their payment method."""
    from . import email_verify

    if not email_verify.required():
        return
    try:
        ok = email_verify.is_verified(aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if not ok:
        raise NotEntitled("Verify your email address to start generating — we sent you a code "
                          "(Billing → Verify email).", status_code=403, code="email_unverified")


def switch_plan(account_id: Optional[str], plan_name: str, *, ref: str = "", actor: str = "stripe") -> dict:
    """A plan change inside the current billing period (a Stripe upgrade or downgrade
    applied immediately, prorated by Stripe). The period dates stay; the included
    credits, included publishes and BYO cap move by the difference between the two
    plans' allowances (never below 0), so an upgrade adds the extra allowance and a
    downgrade removes it. Purchased balances are untouched. Idempotent per ``ref``."""
    from . import accounts

    aid = _norm(account_id)
    new_key = canonical_plan(plan_name)
    s = _store()
    rid = _idem_rid("s", ref) if ref else None
    if rid and s.get_record(LEDGER, rid, aid):
        return s.get_record(BAL, PERIOD_RID, aid) or {}
    old_key = plan_of(aid)
    old, new = PLANS[old_key], PLANS[new_key]
    _ensure(aid)
    accounts.set_plan(aid, new_key, _from_entitlements=True)
    c = _counters(aid)
    deltas = {}
    for fld, key in (("includedRemaining", "credits"), ("publishesIncludedRemaining", "publishes"),
                     ("byoRemaining", "byo_gen_cap")):
        if old[key] < 0 or new[key] < 0:
            continue
        d = new[key] - old[key]
        if d:
            s.set_counter(BAL, BAL_RID, fld, max(0, int(c.get(fld, 0) or 0) + d), aid)
            deltas[fld] = d
    per = s.get_record(BAL, PERIOD_RID, aid) or {}
    # only the plan changes: the dates, paidThrough and publishWindow (the key the
    # current period's posts are held under) all stay
    per = s.put_record(BAL, PERIOD_RID, {**_per_fields(per), "plan": new_key}, aid)
    _ledger(aid, "plan_switch", "credits", deltas.get("includedRemaining", 0), ref=ref, actor=actor,
            note=f"{old_key} -> {new_key} mid-period", rid=rid)
    if trial_cap(per):          # a switch inside the trial never lifts the cap
        per = _apply_cap(aid, per, actor=actor)
    return per


# --------------------------------------------------------------------------- #
# Trial cap (see TRIAL_CAP)
# --------------------------------------------------------------------------- #
def _per_fields(per: dict) -> dict:
    return {k: v for k, v in (per or {}).items() if k not in ("id", "accountId", "updatedAt")}


def trial_cap(per: Optional[dict]) -> Optional[dict]:
    """The cap recorded on a period record while the subscription is on its trial, else None."""
    cap = (per or {}).get(TRIAL_CAP_KEY)
    return cap if isinstance(cap, dict) and cap.get("credits") is not None else None


def _stripe_trial(aid: str) -> Optional[dict]:
    """``{"endsAt": iso | None}`` while the account's Stripe plan subscription is trialing
    (the billing record stripe_billing keeps), else None. The account status alone is
    not enough: a plan change marks a paid plan "active" even inside the trial."""
    from .payments.stripe_billing import BILLING, BILLING_RID

    try:
        rec = _store().get_record(BILLING, BILLING_RID, _norm(aid)) or {}
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if rec.get("subscriptionStatus") != "trialing":
        return None
    return {"endsAt": rec.get("trialEnd")}


def _apply_cap(aid: str, per: dict, *, ends_at=None, actor: str = "stripe", quiet: bool = False) -> dict:
    """Lower the included counters to what the trial cap leaves (never raises one) and
    record the cap on the period. Safe to repeat. ``quiet``: no ledger line (the init
    period, which the Stripe event that follows replaces and logs itself)."""
    s = _store()
    c = _counters(aid)
    p = plan(per.get("plan"))
    prev = trial_cap(per)
    cut = 0                                   # credits the cap took off the balance (ledger only when > 0)
    try:
        if p["credits"] >= 0:
            room = max(0, int(TRIAL_CAP["credits"]) - int(c.get("used", 0) or 0))
            cur = int(c.get("includedRemaining", 0) or 0)
            cut = max(0, cur - room)
            s.set_counter(BAL, BAL_RID, "includedRemaining", min(cur, room), aid)
        if p["publishes"] >= 0:
            room = max(0, int(TRIAL_CAP["publishes"]) - int(c.get("publishesUsed", 0) or 0))
            s.set_counter(BAL, BAL_RID, "publishesIncludedRemaining",
                          min(int(c.get("publishesIncludedRemaining", 0) or 0), room), aid)
        cap = {"credits": int(TRIAL_CAP["credits"]), "publishes": int(TRIAL_CAP["publishes"]),
               "endsAt": ends_at or (prev or {}).get("endsAt")}
        per = s.put_record(BAL, PERIOD_RID, {**_per_fields(per), TRIAL_CAP_KEY: cap}, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    if cut and not quiet:
        _ledger(aid, "trial_cap", "credits", -cut, actor=actor,
                note=f"trial: included allowance capped at {cap['credits']} credits / {cap['publishes']} publishes")
    return per


def apply_trial_cap(account_id: Optional[str], *, ends_at=None, actor: str = "stripe") -> dict:
    """Cap the account's included allowance for the trial (the Stripe ``trialing``
    subscription event calls this; the $0 trial invoice reaches it via start_period)."""
    aid = _norm(account_id)
    return _apply_cap(aid, _ensure(aid, roll=False), ends_at=ends_at, actor=actor)


def lift_trial_cap(account_id: Optional[str], *, actor: str = "stripe") -> dict:
    """The first invoice was paid: top the included counters up to the plan's full
    allowance for the current period and forget the cap. No-op when not capped."""
    aid = _norm(account_id)
    per = _ensure(aid, roll=False)
    cap = trial_cap(per)
    if not cap:
        return per
    s = _store()
    p = plan(per.get("plan"))
    more_c = max(0, p["credits"] - int(cap["credits"])) if p["credits"] >= 0 else 0
    more_p = max(0, p["publishes"] - int(cap["publishes"])) if p["publishes"] >= 0 else 0
    try:
        if more_c:
            s.add_counter(BAL, BAL_RID, "includedRemaining", more_c, aid)
        if more_p:
            s.add_counter(BAL, BAL_RID, "publishesIncludedRemaining", more_p, aid)
        per = s.put_record(BAL, PERIOD_RID, {k: v for k, v in _per_fields(per).items() if k != TRIAL_CAP_KEY}, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
    _ledger(aid, "trial_lift", "credits", more_c, actor=actor,
            note=f"first payment: full {per.get('plan')} allowance (+{more_p} publishes)")
    return per


# --------------------------------------------------------------------------- #
# Annual billing: the allowance is monthly (billing track)
# --------------------------------------------------------------------------- #
def add_months(dt: datetime, n: int) -> datetime:
    """``dt`` plus ``n`` calendar months, the day clamped to the month's length
    (Jan 31 + 1 month = Feb 28/29), as Stripe does for billing anchors."""
    import calendar

    m = dt.month - 1 + n
    y, m = dt.year + m // 12, m % 12 + 1
    return dt.replace(year=y, month=m, day=min(dt.day, calendar.monthrange(y, m)[1]))


def _parse_iso(v) -> Optional[datetime]:
    if not v or not isinstance(v, str):
        return None
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _roll_publish_window(aid: str, per: dict) -> dict:
    """A plan without a period end (Free: its credits are one-time) still has a
    monthly publishing allowance ("3 publishes / month"): when a new month from
    periodStart begins, the included publishes reset to the allowance, once per
    window (claim counter). Posts scheduled into that month already hold their
    publishes there (``publish_holds``), so they still count."""
    if per.get("periodEnd") or not per.get("periodStart"):
        return per
    p = plan(per.get("plan"))
    if p["publishes"] < 0:
        return per
    start, _end = _bounds(per, datetime.now(timezone.utc))
    key = _epoch_key(start)
    if per.get("publishWindow", _epoch_key(_parse_iso(per.get("periodStart")))) == key:
        return per
    s = _store()
    try:
        if int(s.add_counter(BAL, "publish_rolls", key, 1, aid)) == 1:
            s.set_counter(BAL, BAL_RID, "publishesIncludedRemaining", max(0, p["publishes"]), aid)
            s.set_counter(BAL, BAL_RID, "publishesUsed", 0, aid)
            _ledger(aid, "grant_window", "publishes", max(0, p["publishes"]), note=f"publishing month {key}")
        return s.put_record(BAL, PERIOD_RID, {**per, "publishWindow": key}, aid)
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e


def _roll_if_due(aid: str, per: dict) -> dict:
    """An annual plan pays for 12 monthly allowances. When the current monthly window
    has ended and the paid term (``paidThrough``) hasn't, start the window that
    contains now: included credits, publishes and the BYO cap reset to the plan's
    monthly allowance (purchased balances carry over). Idempotent per window."""
    paid = _parse_iso(per.get("paidThrough"))
    end = _parse_iso(per.get("periodEnd"))
    start = _parse_iso(per.get("periodStart"))
    now = datetime.now(timezone.utc)
    if not paid or not end or not start or now < end or now >= paid:
        return per
    if canonical_plan(per.get("plan")) != plan_of(aid):
        return per                         # the plan changed outside this period record
    # the window containing now, on the subscription's anchor day (as _bounds): a roll
    # from Feb 28 on a Jan 31 anchor ends Mar 31, not a drifting Mar 28
    w_start, w_end = _bounds(per, now)
    w_end = min(w_end, paid)
    try:
        return start_period(aid, per.get("plan") or "free", w_end, period_start=w_start,
                            ref=f"roll:{aid}:{_now_iso(w_start)}", actor="annual", paid_through=paid)
    except StoreUnavailable:
        raise
    except Exception as e:
        raise StoreUnavailable("the billing store is unavailable — try again shortly") from e
