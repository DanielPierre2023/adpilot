"""Credit economics — the money model behind subscriptions and consumption.

The customer-facing unit is a **credit**. One credit = one standard AI ad image. A
standard 15s video costs ``VIDEO_CREDITS`` (55) credits; the full weight table
(image standard/premium/4K = 1/3/5, video draft/standard/premium/4K = 25/55/130/200
per 15 s) and the approved plan catalog live in ``entitlements.py``. Copy is bundled (free) — the credit is for the
visual, the expensive part. This matches how the market sells (Playad, Creatify,
AdCreative all meter in credits/generations).

Verified cost basis (Dec 2026, so margins are real, not guessed):
  * image  — GPT Image 2 medium, 1024×1536: ~$0.041/image + prompt overhead
             -> budget $0.05 = €0.046 per credit.
  * video  — Kling 3.0, 1080p + audio, 15s: $0.168/s -> $2.52 = €2.32
             -> priced at 55 credits (standard). 720p is cheaper, so this is
             the conservative basis; real margin runs higher.
  (Note: gpt-image-2 is deprecated with shutdown ~Feb 2027; move to gpt-image-2.6
   before then — expected to be priced similarly. FX: $1 = €0.92.)

Margins (gross, share of revenue): ``sell = cost / (1 - margin)``.
  * plans          — at least 50% after VAT (the allowance is sized to hold it)
  * top-up credits — 70%

All functions are pure (no store, no I/O); metering is in entitlements.py.
"""
from __future__ import annotations

# --- cost basis (verified Dec 2026) ------------------------------------- #
COST_PER_CREDIT_EUR = 0.046      # our cost for 1 credit = 1 GPT Image 2 image
USD_TO_EUR = 0.92

# --- margins / tax ------------------------------------------------------ #
MARGIN_PLAN = 0.50               # floor margin on plans (after VAT)
MARGIN_CREDITS = 0.70            # margin on purchased top-up credits
VAT = 0.19                       # DE VAT, for the gross sticker price

# house default engines (an account may override with its own key)
DEFAULT_IMAGE_ENGINE = "openai"  # GPT Image 2
DEFAULT_VIDEO_ENGINE = "kling"   # Kling 3.0

# --- the plan ladder: the APPROVED catalog lives in entitlements.py ------- #
# Re-exported so existing callers keep working. Plan keys: free, creator, business,
# agency, agency_pro, enterprise (+ the internal "owner" house plan). Old names
# (trial/starter/growth/pro/scale) are accepted via entitlements.canonical_plan.
from .entitlements import (  # noqa: E402,F401  (re-exported for callers of billing)
    CREDIT_WEIGHTS, DEFAULT_PLAN, PLAN_ALIASES, PLANS, PURCHASABLE_PLANS, canonical_plan,
    credits_for, is_purchasable,
)

VIDEO_CREDITS = CREDIT_WEIGHTS["video"]["standard"]   # a standard 15s video, in credits


# --- credits an operation consumes -------------------------------------- #
def op_credits(kind: str, n: int = 1) -> int:
    """Credits one operation consumes at standard quality: image=1 each, a 15s video =
    VIDEO_CREDITS each, copy=0 (bundled). Use entitlements.credits_for for quality /
    duration variants."""
    if kind not in CREDIT_WEIGHTS:
        return 0
    return credits_for(kind, max(0, int(n)))


# --- credits <-> EUR ---------------------------------------------------- #
def credits_to_eur(credits: int, *, billed: bool = True) -> float:
    """EUR value of credits. billed=True = retail (our cost + top-up margin), which
    is what a credit is 'worth'; billed=False = our raw cost."""
    cost = max(0, int(credits)) * COST_PER_CREDIT_EUR
    return round(cost / (1 - MARGIN_CREDITS) if billed else cost, 4)


def topup_price_eur(credits: int) -> float:
    """Price of a top-up pack of `credits`, at the 70% credit margin."""
    return round(COST_PER_CREDIT_EUR * max(0, int(credits)) / (1 - MARGIN_CREDITS), 2)


# --- plan pricing / margin ---------------------------------------------- #
def plan_gross_eur(net_eur: float) -> float:
    return round(net_eur * (1 + VAT), 2)


def plan_margin(plan_key: str) -> float:
    """Gross margin on a plan at FULL credit consumption (our worst case). Unlimited,
    free and custom-priced plans return 0.0 (not meaningful)."""
    p = PLANS.get(canonical_plan(plan_key))
    if not p or not p.get("price_net_eur") or p["credits"] < 0:
        return 0.0
    cost = p["credits"] * COST_PER_CREDIT_EUR
    return round(1 - cost / p["price_net_eur"], 3)


def plans() -> list[dict]:
    """The plan catalogue for the pricing page / API (internal plans excluded)."""
    out = []
    for key, p in PLANS.items():
        if p.get("internal"):
            continue
        net = p.get("price_net_eur")
        out.append({
            "plan": key, "name": p["name"],
            "price_net_eur": net,
            "price_gross_eur": plan_gross_eur(net) if net is not None else None,
            "price_annual_month_eur": p.get("price_annual_month_eur"),
            "credits": p["credits"],
            "credits_one_time": bool(p.get("credits_one_time")),
            "images": p["credits"],                                  # 1 credit = 1 standard image
            "videos": (p["credits"] // VIDEO_CREDITS) if p["credits"] >= 0 else -1,
            "publishes": p["publishes"],
            "brands": p["brands"], "seats": p["seats"], "video": p["video"],
            "byo": p["byo"], "byo_gen_cap": p["byo_gen_cap"],
            "paid_networks": list(p["paid_networks"]), "watermark": p["watermark"],
            "custom": bool(p.get("custom")),
            "margin_at_full_use": plan_margin(key),
            "purchasable": is_purchasable(key),
        })
    return out
