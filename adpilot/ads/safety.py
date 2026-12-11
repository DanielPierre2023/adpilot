"""Spend caps and loop settings per account (record ``ad_settings/caps``).

    {currency, maxDailyPerLaunch, maxDailyTotal, maxMonthly,
     mode: "off" | "ask" | "auto", fatigue{frequency, ctrDrop, cpaRise},
     autoConsentAt, autoConsentBy}

* Caps are in the ad account's currency and are REQUIRED before any live launch
  (fail closed: no caps, no live spend).
* ``maxDailyPerLaunch``: the daily budget of one launch, per network.
* ``maxDailyTotal``: the sum of daily budgets of the account's ACTIVE campaigns,
  checked when a campaign is activated.
* ``maxMonthly``: spend this calendar month (from ingested insights); reaching it
  refuses activation, and the insights job pauses the account's active campaigns.
* ``mode``: the closed loop. ``ask`` queues fresh variants for approval; ``auto``
  swaps them in automatically (Agency plans, and only after the owner consented with
  a password re-auth).
"""
from __future__ import annotations

import time
from typing import Optional

COLLECTION = "ad_settings"
RID = "caps"
MODES = ("off", "ask", "auto")
AUTO_PLANS = ("agency", "agency_pro", "enterprise", "owner")
FATIGUE_DEFAULTS = {"frequency": 3.5, "ctrDrop": 0.30, "cpaRise": 0.40}
_MAX_AMOUNT = 10_000_000.0


class SafetyError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from ..store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def get_settings(account_id: Optional[str]) -> dict:
    try:
        rec = _store().get_record(COLLECTION, RID, _aid(account_id)) or {}
    except Exception:
        rec = {}
    fat = dict(FATIGUE_DEFAULTS)
    fat.update({k: float(v) for k, v in (rec.get("fatigue") or {}).items() if k in FATIGUE_DEFAULTS})
    return {"currency": rec.get("currency") or "", "maxDailyPerLaunch": rec.get("maxDailyPerLaunch"),
            "maxDailyTotal": rec.get("maxDailyTotal"), "maxMonthly": rec.get("maxMonthly"),
            "mode": rec.get("mode") if rec.get("mode") in MODES else "off", "fatigue": fat,
            "autoConsentAt": rec.get("autoConsentAt"), "autoConsentBy": rec.get("autoConsentBy")}


def _amount(v, name: str) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise SafetyError(f"{name} must be a number")
    if not (0 < f <= _MAX_AMOUNT):
        raise SafetyError(f"{name} must be above 0")
    return round(f, 2)


def set_settings(account_id: Optional[str], data: dict, actor: Optional[dict] = None,
                 reauthed: bool = False) -> dict:
    from .. import entitlements as ent
    from ..platforms.meta import SUPPORTED_CURRENCIES

    aid = _aid(account_id)
    cur = get_settings(aid)
    rec = {k: cur[k] for k in ("currency", "maxDailyPerLaunch", "maxDailyTotal", "maxMonthly", "mode",
                               "fatigue", "autoConsentAt", "autoConsentBy")}
    if "currency" in data:
        c = str(data.get("currency") or "").upper()
        if c not in SUPPORTED_CURRENCIES:
            raise SafetyError("choose your ad account's currency (e.g. EUR)")
        rec["currency"] = c
    for k in ("maxDailyPerLaunch", "maxDailyTotal", "maxMonthly"):
        if k in data and data[k] is not None:
            rec[k] = _amount(data[k], k)
    if rec.get("maxDailyPerLaunch") and rec.get("maxDailyTotal") and rec["maxDailyPerLaunch"] > rec["maxDailyTotal"]:
        raise SafetyError("the per-launch cap can't be above the daily total cap")
    if "fatigue" in data and isinstance(data["fatigue"], dict):
        f = dict(rec["fatigue"])
        for k, lo, hi in (("frequency", 1.0, 20.0), ("ctrDrop", 0.05, 0.95), ("cpaRise", 0.05, 5.0)):
            if k in data["fatigue"]:
                try:
                    v = float(data["fatigue"][k])
                except (TypeError, ValueError):
                    raise SafetyError(f"fatigue.{k} must be a number")
                if not lo <= v <= hi:
                    raise SafetyError(f"fatigue.{k} must be between {lo} and {hi}")
                f[k] = v
        rec["fatigue"] = f
    if "mode" in data:
        mode = str(data.get("mode") or "off")
        if mode not in MODES:
            raise SafetyError("mode must be off, ask or auto")
        if mode == "auto":
            if ent.plan_of(aid) not in AUTO_PLANS:
                raise SafetyError("Autopilot swaps are part of the Agency plans", 402)
            if not reauthed:
                raise SafetyError("confirm with your password to turn on automatic swaps", 401)
            rec["autoConsentAt"], rec["autoConsentBy"] = time.time(), str((actor or {}).get("id") or "")[:64]
        rec["mode"] = mode
    _store().put_record(COLLECTION, RID, rec, aid)
    return get_settings(aid)


def require_caps(account_id: Optional[str], currency: str) -> dict:
    s = get_settings(account_id)
    if not (s["maxDailyPerLaunch"] and s["maxDailyTotal"] and s["maxMonthly"] and s["currency"]):
        raise SafetyError("set your ad spend caps (per launch, per day and per month) before launching", 409)
    if s["currency"] != (currency or "").upper():
        raise SafetyError(f"your spend caps are in {s['currency']} but the ad account bills in {currency}; "
                          "update the caps", 409)
    return s


def check_launch(account_id: Optional[str], daily_budget: float, currency: str) -> dict:
    s = require_caps(account_id, currency)
    if daily_budget > s["maxDailyPerLaunch"]:
        raise SafetyError(f"{daily_budget:.2f} {currency}/day is above your per-launch cap of "
                          f"{s['maxDailyPerLaunch']:.2f}", 409)
    return s


def month_spend(account_id: Optional[str]) -> dict:
    """Spend this calendar month per currency.

    Per campaign it takes the larger of the month-to-date spend Meta reported at the
    last sync (``monthSpend``, includes today) and the sum of the campaign's daily
    spend (``spendDays``), so it never depends on how many per-ad insight rows exist.
    Months are UTC; Meta reports in the ad account's time zone."""
    from datetime import datetime, timezone

    from . import launch

    month = datetime.now(timezone.utc).strftime("%Y-%m")
    out: dict = {}
    try:
        camps = launch.list_campaigns(account_id)
    except Exception:
        camps = []
    for c in camps:
        days = sum(float(v or 0) for d, v in (c.get("spendDays") or {}).items() if str(d).startswith(month))
        ms = c.get("monthSpend") or {}
        mtd = float(ms.get("spend") or 0) if ms.get("month") == month else 0.0
        cur = str(c.get("currency") or "")
        out[cur] = round(out.get(cur, 0.0) + max(days, mtd), 2)
    return out


def check_activation(account_id: Optional[str], daily_budget: float, currency: str,
                     active_daily_total: float) -> dict:
    s = require_caps(account_id, currency)
    if active_daily_total + daily_budget > s["maxDailyTotal"]:
        raise SafetyError(f"activating would put {active_daily_total + daily_budget:.2f} {currency}/day live, "
                          f"above your daily cap of {s['maxDailyTotal']:.2f}", 409)
    spent = month_spend(account_id).get(currency.upper(), 0.0)
    if spent >= s["maxMonthly"]:
        raise SafetyError(f"this month's spend ({spent:.2f} {currency}) reached your monthly cap", 409)
    return s
