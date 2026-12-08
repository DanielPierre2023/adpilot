"""Token economics — the money model behind subscriptions and consumption.

Daniel's rule (Dec 2026): multi-user accounts do NOT get a hard spend cap. Each
subscription includes a balance of **tokens**; a user can top up and spend without
limit; the dashboard shows tokens used and the EUR equivalent, where EUR = our
provider cost + our margin.

A "token" here is a BILLING CREDIT, deliberately decoupled from an LLM's own
tokens, so one unit means the same tiny slice of money whatever engine produced
the work. One token = ``TOKEN_COST_EUR`` of OUR cost. What the customer is billed
for a token is that cost plus margin.

Two margins, both expressed as gross margin (share of revenue that is profit),
so ``sell = cost / (1 - margin)``:
  * plans          — 50% after VAT  (MARGIN_PLAN)
  * billed tokens  — 30%            (MARGIN_TOKENS)   (overage / top-ups)

EVERY NUMBER HERE IS A TUNABLE DEFAULT. The token value, the per-op costs and the
plan sizes are Daniel's to set; this module just makes the maths consistent and
testable. All functions are pure (no store, no I/O).
"""
from __future__ import annotations

import math

# --- knobs -------------------------------------------------------------- #
TOKEN_COST_EUR = 0.01          # 1 token = €0.01 of OUR provider cost
USD_TO_EUR = 0.92              # ~Dec 2026; providers quote USD
MARGIN_PLAN = 0.50            # gross margin on subscriptions, after VAT
MARGIN_TOKENS = 0.30          # gross margin on billed/overage tokens
VAT = 0.19                    # DE VAT, for plan gross price

# --- our cost basis (USD), from provider list prices (Dec 2026) --------- #
# image: medium tier per engine (gpt-image-2 is the house default)
IMAGE_COST_USD = {"openai": 0.07, "google": 0.13, "flux": 0.03, "none": 0.0}
# video: USD per second of 1080p output (see the provider comparison)
VIDEO_COST_USD_PER_S = {
    "kling-turbo": 0.07, "kling": 0.112, "kling-4k": 0.42,
    "seedance": 0.24, "seedance-2.5": 0.345,
    "veo-fast": 0.12, "veo": 0.40,
    "runway-turbo": 0.05, "runway": 0.12,
    "gemini": 0.12,
}
COPY_COST_USD = 0.003          # one LLM copy variant (headline+body+cta)
DEFAULT_VIDEO_ENGINE = "kling"
DEFAULT_IMAGE_ENGINE = "openai"


def _eur(usd: float) -> float:
    return round(float(usd) * USD_TO_EUR, 6)


# --- our EUR cost for one operation ------------------------------------- #
def cost_eur_image(engine: str = DEFAULT_IMAGE_ENGINE, quality: str = "medium") -> float:
    usd = IMAGE_COST_USD.get((engine or "").lower(), IMAGE_COST_USD["openai"])
    # quality tiers roughly scale the medium price
    mult = {"low": 0.3, "medium": 1.0, "high": 2.7}.get(quality, 1.0)
    return _eur(usd * mult)


def cost_eur_video(engine: str = DEFAULT_VIDEO_ENGINE, seconds: float = 15) -> float:
    per_s = VIDEO_COST_USD_PER_S.get((engine or "").lower(), VIDEO_COST_USD_PER_S[DEFAULT_VIDEO_ENGINE])
    return _eur(per_s * max(1.0, float(seconds)))


def cost_eur_copy(n_variants: int = 1) -> float:
    return _eur(COPY_COST_USD * max(0, int(n_variants)))


# --- cost <-> tokens <-> billed EUR ------------------------------------- #
def to_tokens(cost_eur: float) -> int:
    """Our EUR cost -> whole tokens (round up; any non-zero cost is >= 1 token)."""
    if cost_eur <= 0:
        return 0
    return max(1, math.ceil(cost_eur / TOKEN_COST_EUR))


def tokens_to_eur(tokens: int, *, billed: bool = True) -> float:
    """What `tokens` are worth in EUR. billed=True adds the token margin (the price
    the customer sees / pays); billed=False is our raw cost."""
    cost = max(0, int(tokens)) * TOKEN_COST_EUR
    sell = cost / (1 - MARGIN_TOKENS) if billed else cost
    return round(sell, 4)


def op_tokens(kind: str, **kw) -> int:
    """Tokens one operation consumes. kind in {image, video, copy}."""
    if kind == "image":
        return to_tokens(cost_eur_image(kw.get("engine", DEFAULT_IMAGE_ENGINE), kw.get("quality", "medium")))
    if kind == "video":
        return to_tokens(cost_eur_video(kw.get("engine", DEFAULT_VIDEO_ENGINE), kw.get("seconds", 15)))
    if kind == "copy":
        return to_tokens(cost_eur_copy(kw.get("n_variants", 1)))
    return 0


# --- plans -------------------------------------------------------------- #
def plan_price_eur(included_tokens: int) -> dict:
    """Subscription price that earns MARGIN_PLAN after VAT on the included tokens'
    cost. Returns our cost, the net (ex-VAT) price and the gross (incl-VAT) price."""
    cost = included_tokens * TOKEN_COST_EUR
    net = cost / (1 - MARGIN_PLAN)
    gross = net * (1 + VAT)
    return {"cost_eur": round(cost, 2), "net_eur": round(net, 2), "gross_eur": round(gross, 2)}


# included token allowances per tier (Daniel to confirm the sizes)
PLAN_TOKENS = {"free": 500, "starter": 15_000, "pro": 60_000, "scale": 200_000}


def plans() -> list[dict]:
    """The plan catalogue with computed prices — for the pricing page / API."""
    out = []
    for name, toks in PLAN_TOKENS.items():
        p = plan_price_eur(toks)
        out.append({
            "plan": name, "included_tokens": toks,
            "price_net_eur": 0.0 if name == "free" else p["net_eur"],
            "price_gross_eur": 0.0 if name == "free" else p["gross_eur"],
            "token_topup_eur_per_1k": round(tokens_to_eur(1000, billed=True), 2),
        })
    return out
