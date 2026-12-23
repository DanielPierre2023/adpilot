"""Margin rule (owner, Dec 2026): every credit weight is at least TWICE the worst-case
house provider cost of the item at the cheapest price a credit sells for (Agency Pro
annual fully used: 399 EUR / 3500 credits). The worst case is the dearest provider the
house chain can fall back to for that quality. The numbers come from the real cost
tables (never from this file), so a provider price change or a chain change that breaks
the rule fails here. PRICING_MARGINS.md is the written-out version."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHEAPEST_EUR_PER_CREDIT = 399 / 3500            # Agency Pro annual, every credit used
RULE = 2.0                                       # price >= 2x cost = 100% net on billed credits
BLOCK_S = 15                                     # video weights are per 15 s block


@pytest.fixture(autouse=True)
def _house_defaults(monkeypatch, tmp_path):
    # list prices only: no env overrides of models or per-second rates
    import os

    for k in list(os.environ):
        if k.startswith("ADPILOT_WAVESPEED_") or k.startswith("ADPILOT_IMAGE_"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))


def _fx() -> float:
    from adpilot import billing

    return billing.USD_TO_EUR


def worst_costs_usd() -> dict[tuple[str, str], tuple[str, float]]:
    """(kind, quality) -> (who, USD) for the dearest provider the house chain can reach."""
    from adpilot.providers import images as I
    from adpilot.providers import video_router as vr
    from adpilot.video import cartoon, casting, remix

    ws = vr.get_provider("wavespeed")
    out: dict[tuple[str, str], tuple[str, float]] = {}
    for tier, q in I.QUALITY_FOR_TIER.items():
        who, usd = max(((n, I.IMAGE_COSTS[n][q]) for n in I._CHAIN), key=lambda x: x[1])
        out[("image", tier)] = (who, usd)
    # a cartoon still: one edited 2k picture plus the base as reference (first choice or
    # the fallback engine, whichever is dearer)
    out[("image", "cartoon")] = max((("image-edit", ws.image_edit_cost_usd("2k", 2)),
                                     ("image-edit-fallback", ws.image_edit_fallback_cost_usd("2k", 2))),
                                    key=lambda x: x[1])
    out[("image", "remix")] = ("image-edit", remix.estimate_usd("static", refs=remix.MAX_REFS["static"]))
    for q in ("draft", "standard", "premium", "4k"):
        who, usd = max(((n, vr.get_provider(n).cost_usd(BLOCK_S, q)) for n in vr.DEFAULT_CHAIN[q]),
                       key=lambda x: x[1])
        out[("video", q)] = (who, usd)
    out[("video", "motion")] = ("template", 0.0)
    out[("video", "clone")] = ("clone-720p", remix.estimate_usd("clone", seconds=BLOCK_S))
    out[("video", "clone_hd")] = ("clone-1080p", remix.estimate_usd("clone", hd=True, seconds=BLOCK_S))
    out[("video", "restyle")] = ("restyle-720p", remix.estimate_usd("restyle", seconds=BLOCK_S, input_seconds=BLOCK_S))
    out[("video", "restyle_hd")] = ("restyle-1080p",
                                    remix.estimate_usd("restyle", hd=True, seconds=BLOCK_S, input_seconds=BLOCK_S))
    out[("cast", "mascot")] = ("portrait+poses", ws.portrait_cost_usd() + len(cartoon.POSES) * ws.mascot_cost_usd())
    out[("cast", "presenter")] = ("portraits", casting.PORTRAITS * ws.portrait_cost_usd())
    # presenter spots bill as video standard / premium: the avatar chains must fit too
    for tier, q in (("standard", "standard"), ("premium", "premium")):
        chain = ws.avatar_chain(tier)
        who, usd = max(((m, ws.avatar_cost_usd(BLOCK_S, m)) for m in chain), key=lambda x: x[1])
        out[("presenter", q)] = (who, usd)
    # Twin Studio: talking footage per block on each ladder rung, speech per started 1k
    # characters, a voice clone, a look (one 2k edit with the portrait as reference) and a
    # 5 s B-roll cutaway on the video ladder's economy rung
    from adpilot.providers import catalog
    from adpilot.twin import scripts as twin_scripts
    for rung, cx in twin_scripts.RUNG_COMPLEXITY.items():
        out[("avatar", rung)] = (catalog.pick("avatar", cx).id, catalog.usd("avatar", cx, BLOCK_S))
    for rung, cx in (("economy", "simple"), ("premium", "complex")):
        out[("speech", rung)] = (catalog.pick("speech", cx).id, catalog.usd("speech", cx, 1))
        out[("clone", rung)] = (catalog.pick("clone", cx).id, catalog.usd("clone", cx, 1))
    out[("image", "look")] = ("image-edit", ws.image_edit_cost_usd("2k", 2))
    out[("video", "broll")] = ("wavespeed-draft", ws.cost_usd(twin_scripts.BROLL_S, "draft"))
    # the Agent: a credit buys EXCHANGES_PER_CREDIT exchanges of the tier, so the cost a
    # credit must cover is that many worst-case exchanges (every cap filled, prefix written)
    from adpilot.agent import costs as agent_costs
    from adpilot.entitlements import EXCHANGES_PER_CREDIT
    for tier, n in EXCHANGES_PER_CREDIT.items():
        who, usd = agent_costs.worst_exchange_usd(tier)
        out[("chat", tier)] = (f"{n} x {who}", usd * n)
    return out


def test_every_metered_weight_is_at_least_twice_the_worst_case_cost():
    from adpilot import entitlements as e

    costs = worst_costs_usd()
    fx = _fx()
    short = []
    for kind, table in e.CREDIT_WEIGHTS.items():
        for quality, weight in table.items():
            if kind == "copy":
                continue        # un-metered LLM text (weight 0); its cost is in PRICING_MARGINS.md
            assert (kind, quality) in costs, f"no worst-case cost known for {kind}/{quality}"
            who, usd = costs[(kind, quality)]
            price = weight * CHEAPEST_EUR_PER_CREDIT
            cost = usd * fx
            if price < RULE * cost:
                short.append(f"{kind}/{quality}: {weight} credits = {price:.3f} EUR < {RULE}x {cost:.3f} EUR ({who})")
    assert not short, "\n".join(short)


def test_presenter_tiers_fit_the_video_weights_they_bill_as():
    from adpilot import entitlements as e

    costs = worst_costs_usd()
    fx = _fx()
    for q in ("standard", "premium"):
        who, usd = costs[("presenter", q)]
        assert e.CREDIT_WEIGHTS["video"][q] * CHEAPEST_EUR_PER_CREDIT >= RULE * usd * fx, (q, who, usd)


def test_the_worst_case_is_the_dearest_provider_in_the_chain_not_the_first():
    from adpilot.providers import video_router as vr

    first = vr.get_provider(vr.DEFAULT_CHAIN["standard"][0]).cost_usd(BLOCK_S, "standard")
    worst = worst_costs_usd()[("video", "standard")][1]
    assert worst >= first and worst == max(vr.get_provider(n).cost_usd(BLOCK_S, "standard")
                                           for n in vr.DEFAULT_CHAIN["standard"])


def test_agent_exchange_caps_keep_every_tier_under_the_rule_even_uncached():
    """Standard: 5 exchanges per credit on the main model; Maxim: one exchange on the
    dearer Maxim model. Both at full caps with the prefix written, not read."""
    from adpilot.agent import costs as ac
    from adpilot import entitlements as e

    fx = _fx()
    for tier, n in e.EXCHANGES_PER_CREDIT.items():
        who, usd = ac.worst_exchange_usd(tier)
        assert usd >= ac.exchange_usd(tier, who, cached=True)
        assert e.CREDIT_WEIGHTS["chat"][tier] * CHEAPEST_EUR_PER_CREDIT >= RULE * usd * n * fx, (tier, who, usd)
    assert ac.models_for("standard") == [ac.settings().anthropic_model]        # Standard never climbs
    assert ac.caps("maxim")["out"] > ac.caps("standard")["out"]
    with pytest.raises(ValueError):
        ac.caps("turbo")


def test_top_up_packs_sell_credits_above_the_cheapest_plan_rate():
    from adpilot import entitlements as e

    for key, a in e.ADDONS.items():
        if a["grants"] == "credits":
            assert a["price_eur"] / a["qty"] >= CHEAPEST_EUR_PER_CREDIT, key


def test_free_plan_credits_stay_under_the_signup_cost_ceiling():
    """The Free plan can only make pictures (no video): 10 credits at the dearest image
    cost per credit must stay under billing.FREE_SIGNUP_COST_CEILING_EUR."""
    from adpilot import billing
    from adpilot import entitlements as e

    free = e.PLANS["free"]
    assert free["video"] is False and free["credits"] == 10
    costs = worst_costs_usd()
    fx = _fx()
    per_credit = max(costs[("image", q)][1] * fx / w for q, w in e.CREDIT_WEIGHTS["image"].items())
    worst = free["credits"] * per_credit
    assert worst < billing.FREE_SIGNUP_COST_CEILING_EUR, worst
    assert billing.FREE_SIGNUP_COST_CEILING_EUR <= 0.5


def test_trial_cap_bounds_the_trial_exposure():
    from adpilot import entitlements as e

    costs = worst_costs_usd()
    fx = _fx()
    per_credit = max(usd * fx / e.CREDIT_WEIGHTS[k][q] for (k, q), (_who, usd) in costs.items()
                     if k in e.CREDIT_WEIGHTS and e.CREDIT_WEIGHTS[k].get(q))
    assert e.TRIAL_CAP == {"credits": 150, "publishes": 30}
    assert e.TRIAL_CAP["credits"] * per_credit < 10.0            # < 10 EUR of provider cost per trial
    # 4K tiers are closed during the trial
    assert e.TRIAL_CLOSED == {"image": ("4k",), "video": ("4k",)}


def test_pricing_margins_doc_names_every_weight():
    doc = (ROOT / "PRICING_MARGINS.md").read_text(encoding="utf-8")
    from adpilot import entitlements as e

    for kind, table in e.CREDIT_WEIGHTS.items():
        for quality in table:
            assert re.search(rf"\b{kind}/{quality}\b", doc), f"{kind}/{quality} missing from PRICING_MARGINS.md"
    assert "Trial" in doc and "VAT" in doc
    # the doc is internal: it may name providers, but it must never be served to tenants
    assert not (ROOT / "adpilot" / "PRICING_MARGINS.md").exists()


def test_daily_card_notes_stay_a_small_share_of_the_plan_price():
    """The Dashboard's daily note is a house cost on Business and up: every brand of the
    plan rebuilt to the refresh limit every day must stay under 2 % of the monthly price."""
    from adpilot.agent import costs as ac
    from adpilot import entitlements as e

    fx = _fx()
    assert ac.daily_usd() > 0
    for plan in ("business", "agency", "agency_pro"):
        p = e.PLANS[plan]
        assert p["features"]["agent_daily"]
        month_eur = ac.daily_month_usd(int(p["brands"])) * fx
        assert month_eur <= 0.02 * float(p["price_annual_month_eur"]), (plan, month_eur)
    assert not e.PLANS["free"]["features"]["agent_daily"] and not e.PLANS["creator"]["features"]["agent_daily"]
