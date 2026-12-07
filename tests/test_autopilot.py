import pytest

from adpilot.autopilot.optimizer import optimize
from adpilot.autopilot.strategy import classify, plan_channels
from adpilot.models import BrandColor, BrandProfile, Campaign, Metrics, Objective, Platform
from adpilot.platforms.base import SpendGuard
from adpilot.platforms.registry import supported_platforms


def _brand(**kw) -> BrandProfile:
    base = dict(slug="b", name="B", url="https://b.example",
                colors=[BrandColor(hex="#111111", role="primary")])
    base.update(kw)
    return BrandProfile(**base)


def test_classify():
    assert classify(_brand(products=["Build LLMs course"], description="an academy")) == "education"
    assert classify(_brand(name="Daily Times", description="independent journalism newsroom")) == "media"
    assert classify(_brand(description="AI engineering consulting firm", audience="CTOs")) == "b2b_services"
    assert classify(_brand(description="luxury property and relocation lifestyle")) == "lifestyle"


def test_plan_channels_budget_and_platforms():
    b = _brand(description="AI engineering consulting", audience="CTOs")
    plans = plan_channels(b, Objective.leads, 100.0)
    assert plans
    assert all(p.platform in supported_platforms() for p in plans)
    assert sum(p.daily_budget for p in plans) <= 100.0 + 0.05  # rounding tolerance


def _campaign(cid, budget, metrics) -> Campaign:
    return Campaign(id=cid, brand="b", platform=Platform.meta, objective=Objective.sales,
                    daily_budget=budget, metrics=metrics)


def test_optimizer_pauses_money_burner():
    guard = SpendGuard(max_daily_budget=100)
    burner = _campaign("burn", 20, Metrics(impressions=50000, clicks=50, spend=60, conversions=0))
    winner = _campaign("win", 20, Metrics(impressions=40000, clicks=800, spend=60, conversions=30, revenue=1500))
    actions = {a.campaign_id: a for a in optimize([burner, winner], guard)}
    assert actions["burn"].action == "pause"
    assert actions["win"].action in ("scale", "keep")
    assert actions["win"].new_daily_budget <= guard.max_daily_budget


def test_optimizer_keeps_when_low_spend():
    guard = SpendGuard(max_daily_budget=100)
    c = _campaign("x", 20, Metrics(impressions=100, clicks=1, spend=2))
    actions = optimize([c], guard)
    assert actions[0].action == "keep"
