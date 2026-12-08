"""Monthly spend tracking + cap — Phase 3 cost governance.

Images-first is lean, but "lean" needs a governor you can see. This records what
AdPilot spends on AI images each month and enforces a monthly ceiling, so a burst
of generations can never quietly run up a bill. It rides the existing settings
store (one JSON value per month under a reserved key), so there's no database
schema change — it works the same on the JSON store and on Convex.

    get_usage()      -> {"month": "2026-12", "spend": 1.23, "images": 18}
    get_cap()        -> the monthly ceiling in USD (setting or env, default 50)
    budget_images(n) -> how many of n AI images still fit under the cap
    add_usage(c, n)  -> record a generation's actual cost + image count

The cap is advisory-but-enforced: generation never fails when the cap is hit, it
just stops spending — remaining variants fall back to the no-cost branded graphic,
and the dashboard shows the cap was reached.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

# Nominal per-image price used only to decide how many images fit the remaining
# budget before generating (actual cost is recorded from the provider estimate).
NOMINAL_IMAGE_COST = 0.07
DEFAULT_CAP = 50.0
CAP_KEY = "ADPILOT_MONTHLY_CAP"


def month_key(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).strftime("%Y-%m")


def _usage_key(month: Optional[str] = None) -> str:
    return f"__usage__{month or month_key()}"


def _store():
    from .store import get_store

    return get_store()


def get_usage(month: Optional[str] = None) -> dict:
    """Month-to-date spend + image count (zero if nothing recorded / store down)."""
    month = month or month_key()
    try:
        raw = _store().get_setting(_usage_key(month))
        if raw:
            d = json.loads(raw)
            return {"month": month, "spend": round(float(d.get("spend", 0)), 4),
                    "images": int(d.get("images", 0))}
    except Exception:
        pass
    return {"month": month, "spend": 0.0, "images": 0}


def add_usage(cost: float, images: int, month: Optional[str] = None) -> dict:
    """Add a generation's spend to the running monthly total. Best-effort."""
    month = month or month_key()
    cur = get_usage(month)
    cur["spend"] = round(cur["spend"] + float(cost or 0), 4)
    cur["images"] = int(cur["images"]) + int(images or 0)
    try:
        _store().set_setting(_usage_key(month), json.dumps({"spend": cur["spend"], "images": cur["images"]}))
    except Exception:
        pass
    return cur


def get_cap() -> float:
    """The monthly USD ceiling — from the settings store, then env, else default."""
    try:
        v = _store().get_setting(CAP_KEY)
        if v:
            return float(v)
    except Exception:
        pass
    import os

    ev = os.environ.get(CAP_KEY)
    if ev:
        try:
            return float(ev)
        except ValueError:
            pass
    return DEFAULT_CAP


def set_cap(cap: float) -> float:
    cap = max(0.0, float(cap))
    _store().set_setting(CAP_KEY, str(cap))
    try:
        from .secrets import invalidate_secrets_cache

        invalidate_secrets_cache()
    except Exception:
        pass
    return cap


def remaining() -> float:
    return max(0.0, round(get_cap() - get_usage()["spend"], 4))


def budget_images(desired: int, per_image: float = NOMINAL_IMAGE_COST) -> int:
    """How many of `desired` AI images still fit under this month's cap."""
    rem = remaining()
    if rem <= 0 or desired <= 0:
        return 0
    if per_image <= 0:
        return desired
    return max(0, min(desired, int(rem // per_image)))


def status() -> dict:
    """Everything the dashboard needs in one call."""
    u = get_usage()
    cap = get_cap()
    rem = max(0.0, round(cap - u["spend"], 4))
    pct = round(100 * u["spend"] / cap, 1) if cap > 0 else 0.0
    return {
        "month": u["month"], "spend": u["spend"], "images": u["images"],
        "cap": cap, "remaining": rem, "percent": pct, "over": u["spend"] >= cap > 0,
    }
