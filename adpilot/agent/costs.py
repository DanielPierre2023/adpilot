"""Hard caps and the worst-case house cost of one Agent exchange, per tier.

The margin rule (PRICING_MARGINS.md, tests/test_margins.py) prices a credit at the
cheapest plan rate and wants it to cover at least twice the worst-case house cost. For
the Agent the "worst case" is an exchange that fills every cap at list price with the
cached prefix WRITTEN (1.25x input) rather than read, plus the intent-routing call on
the fast model. The engine enforces the caps: it truncates the message, summarises the
history and stops the reply at ``out`` tokens, so no exchange can cost more than this.

Standard runs on the account's main model, never on a dearer one. Maxim may run on the
model named by ADPILOT_AGENT_MAXIM_MODEL (a stronger, dearer model by default) with
larger caps; its worst case is the dearer of the two.
"""
from __future__ import annotations

from ..config import get_settings as settings
from ..providers import costs as _costs

# tokens: "prefix" = the static system prompt (council + card rules, cacheable),
# "dynamic" = brand context + history window + the message, "out" = the reply
STANDARD_CAPS: dict[str, int] = {"prefix": 1500, "dynamic": 2000, "out": 400}
MAXIM_CAPS: dict[str, int] = {"prefix": 2000, "dynamic": 3000, "out": 900}
# the intent-routing call on the fast model: a short instruction over the dynamic context
ROUTING: dict[str, int] = {"prompt": 400, "out": 40}
CAPS: dict[str, dict[str, int]] = {"standard": STANDARD_CAPS, "maxim": MAXIM_CAPS}
# the Dashboard's daily note (phase 4): one short call on the fast model per brand per day
DAILY_CAPS: dict[str, int] = {"prompt": 1200, "out": 160}
DAILY_REFRESHES_PER_DAY = 3
CHARS_PER_TOKEN = 4


def caps(tier: str) -> dict[str, int]:
    if tier not in CAPS:
        raise ValueError(f"unknown agent tier {tier!r}")
    return dict(CAPS[tier])


def estimate_tokens(text: str) -> int:
    """A conservative token estimate for the caps (4 characters per token)."""
    return (len(text or "") + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN


def models_for(tier: str) -> list[str]:
    """The models an exchange of ``tier`` may run on (the dearest sets the worst case)."""
    s = settings()
    main = s.anthropic_model
    if tier == "maxim":
        mx = (getattr(s, "agent_maxim_model", "") or "").strip() or main
        return [main, mx] if mx != main else [main]
    return [main]


def model_for(tier: str, router) -> str:
    """The model an exchange of ``tier`` runs on. Standard is the router's own default
    (its first configured model), never a dearer one; Maxim is ADPILOT_AGENT_MAXIM_MODEL,
    falling back to that default."""
    if tier not in CAPS:
        raise ValueError(f"unknown agent tier {tier!r}")
    default = settings().anthropic_model
    cfgs = getattr(router, "configs", None) or []
    for c in cfgs:
        if getattr(c, "model", None):
            default = c.model
            break
    if tier == "maxim":
        return (getattr(settings(), "agent_maxim_model", "") or "").strip() or default
    return default


def exchange_usd(tier: str, model: str, *, cached: bool = False) -> float:
    """House cost in USD of one exchange of ``tier`` on ``model`` at the caps.
    ``cached``: the prefix is read from the prompt cache instead of written."""
    c = caps(tier)
    fast = settings().anthropic_fast_model
    if cached:
        main, _ = _costs.llm_cost(model, tokens_in=c["dynamic"], tokens_out=c["out"], cache_read=c["prefix"])
    else:
        main, _ = _costs.llm_cost(model, tokens_in=c["dynamic"], tokens_out=c["out"], cache_write=c["prefix"])
    route, _ = _costs.llm_cost(fast, tokens_in=c["dynamic"] + ROUTING["prompt"], tokens_out=ROUTING["out"])
    return round(main + route, 6)


def worst_exchange_usd(tier: str) -> tuple[str, float]:
    """(model, USD): the dearest exchange the tier can produce."""
    return max(((m, exchange_usd(tier, m)) for m in models_for(tier)), key=lambda x: x[1])


def daily_usd() -> float:
    """House cost in USD of one daily-card note at its caps, on the fast model."""
    usd, _ = _costs.llm_cost(settings().anthropic_fast_model, tokens_in=DAILY_CAPS["prompt"], tokens_out=DAILY_CAPS["out"])
    return round(usd, 6)


def daily_month_usd(plan_brands: int) -> float:
    """The worst month of daily notes for an account with ``plan_brands`` brands: the first
    build plus every refresh, every day, for every brand."""
    return round(daily_usd() * (1 + DAILY_REFRESHES_PER_DAY) * 31 * max(1, plan_brands), 6)
