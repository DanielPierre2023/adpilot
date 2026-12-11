"""Credit economics — the money model behind subscriptions and consumption.

The customer-facing unit is a **credit**. One credit = one AI ad image. A 15s
video costs ``VIDEO_CREDITS`` credits, because a 15s 1080p+audio spot costs us
about 50× what one image does. Copy is bundled (free) — the credit is for the
visual, the expensive part. This matches how the market sells (Playad, Creatify,
AdCreative all meter in credits/generations).

Verified cost basis (Dec 2026, so margins are real, not guessed):
  * image  — GPT Image 2 medium, 1024×1536: ~$0.041/image + prompt overhead
             -> budget $0.05 = €0.046 per credit.
  * video  — Kling 3.0, 1080p + audio, 15s: $0.168/s -> $2.52 = €2.32
             -> 50 credits (≈ 50 × the image cost). 720p is cheaper, so this is
             the conservative basis; real margin runs higher.
  (Note: gpt-image-2 is deprecated with shutdown ~Feb 2027; move to gpt-image-2.6
   before then — expected to be priced similarly. FX: $1 = €0.92.)

Margins (gross, share of revenue): ``sell = cost / (1 - margin)``.
  * plans          — at least 50% after VAT (the allowance is sized to hold it)
  * top-up credits — 70%

All functions are pure (no store, no I/O).
"""
from __future__ import annotations

# --- cost basis (verified Dec 2026) ------------------------------------- #
COST_PER_CREDIT_EUR = 0.046      # our cost for 1 credit = 1 GPT Image 2 image
VIDEO_CREDITS = 50               # a 15s 1080p+audio Kling spot, in credits
USD_TO_EUR = 0.92

# --- margins / tax ------------------------------------------------------ #
MARGIN_PLAN = 0.50               # floor margin on plans (after VAT)
MARGIN_CREDITS = 0.70            # margin on purchased top-up credits
VAT = 0.19                       # DE VAT, for the gross sticker price

# house default engines (an account may override with its own key)
DEFAULT_IMAGE_ENGINE = "openai"  # GPT Image 2
DEFAULT_VIDEO_ENGINE = "kling"   # Kling 3.0

# --- the plan ladder (Daniel's numbers, Dec 2026) ----------------------- #
# price_net_eur = monthly, ex-VAT; credits = monthly allowance (1 credit = 1
# image; video = VIDEO_CREDITS). brands/seats: -1 = unlimited. video=False blocks
# video generation entirely (the trial guard).
PLANS: dict[str, dict] = {
    "trial":   {"name": "Trial",   "price_net_eur": 0.0,   "credits": 3,    "brands": 1,  "seats": 1,  "video": False},
    "starter": {"name": "Starter", "price_net_eur": 19.0,  "credits": 100,  "brands": 1,  "seats": 1,  "video": True},
    "growth":  {"name": "Growth",  "price_net_eur": 49.0,  "credits": 400,  "brands": 3,  "seats": 3,  "video": True},
    "pro":     {"name": "Pro",     "price_net_eur": 99.0,  "credits": 1000, "brands": 10, "seats": 10, "video": True},
    "scale":   {"name": "Scale",   "price_net_eur": 199.0, "credits": 2000, "brands": -1, "seats": 10, "video": True},
    # the house/owner workspace — unlimited, uses house keys
    "owner":   {"name": "Owner",   "price_net_eur": 0.0,   "credits": -1,   "brands": -1, "seats": -1, "video": True},
}
DEFAULT_PLAN = "trial"           # a new signup starts on the trial
# Plans a customer can buy (through checkout). "trial" is the signup default and
# "owner" is the house workspace: neither is ever accepted from a customer path.
PURCHASABLE_PLANS: tuple[str, ...] = ("starter", "growth", "pro", "scale")


def is_purchasable(plan: str) -> bool:
    return plan in PURCHASABLE_PLANS


# --- credits an operation consumes -------------------------------------- #
def op_credits(kind: str, n: int = 1) -> int:
    """Credits one operation consumes. image=1 each, video=VIDEO_CREDITS each,
    copy=0 (bundled)."""
    if kind == "image":
        return max(0, int(n))
    if kind == "video":
        return VIDEO_CREDITS * max(0, int(n))
    return 0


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
    """Gross margin on a plan at FULL credit consumption (our worst case). Unlimited
    plans and free plans return 0.0 here (not meaningful)."""
    p = PLANS.get(plan_key)
    if not p or p["price_net_eur"] <= 0 or p["credits"] < 0:
        return 0.0
    cost = p["credits"] * COST_PER_CREDIT_EUR
    return round(1 - cost / p["price_net_eur"], 3)


def plans() -> list[dict]:
    """The plan catalogue for the pricing page / API."""
    out = []
    for key, p in PLANS.items():
        if key == "owner":
            continue
        out.append({
            "plan": key, "name": p["name"],
            "price_net_eur": p["price_net_eur"],
            "price_gross_eur": plan_gross_eur(p["price_net_eur"]),
            "credits": p["credits"],
            "images": p["credits"],                                  # 1 credit = 1 image
            "videos": (p["credits"] // VIDEO_CREDITS) if p["credits"] >= 0 else -1,
            "brands": p["brands"], "seats": p["seats"], "video": p["video"],
            "margin_at_full_use": plan_margin(key),
            "purchasable": is_purchasable(key),
        })
    return out
