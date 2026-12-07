import pytest

from adpilot.models import AdCopy, AdVariant, Campaign, Objective, Platform
from adpilot.platforms.base import SpendGuard, SpendGuardError
from adpilot.platforms.meta import MetaPublisher
from adpilot.platforms.registry import get_publisher


def _campaign(budget=20.0) -> Campaign:
    return Campaign(id="c1", brand="demo", platform=Platform.meta,
                    objective=Objective.traffic, daily_budget=budget,
                    landing_url="https://demo.example")


def _variant() -> AdVariant:
    copy = AdCopy(platform=Platform.meta, headline="Great headline",
                  primary_text="Great primary text", description="desc", cta="Learn More")
    return AdVariant(id="demo-meta-A", platform=Platform.meta, objective=Objective.traffic, ad_copy=copy)


def test_dry_run_returns_payload_and_sends_nothing():
    pub = MetaPublisher(credentials={}, spend_guard=SpendGuard(max_daily_budget=50), dry_run=True)
    res = pub.create_campaign(_campaign(), [_variant()])
    assert res.dry_run is True and res.ok is True
    assert res.payload["campaign"]["status"] == "PAUSED"
    assert res.payload["adset"]["daily_budget"] == 2000  # 20.00 -> minor units
    assert res.external_id is None


def test_spend_guard_blocks_overbudget():
    pub = MetaPublisher(credentials={}, spend_guard=SpendGuard(max_daily_budget=10), dry_run=True)
    with pytest.raises(SpendGuardError):
        pub.create_campaign(_campaign(budget=25.0), [_variant()])


def test_live_blocked_without_token():
    # dry_run False but no matching confirm token -> still treated as not-live (dry-run payload)
    pub = MetaPublisher(credentials={}, spend_guard=SpendGuard(), dry_run=False,
                        confirm_token="", expected_token="SECRET")
    res = pub.create_campaign(_campaign(), [_variant()])
    assert res.dry_run is True  # refused to go live without the token


def test_registry_builds_publisher_dry_run():
    pub = get_publisher(Platform.tiktok, dry_run=True)
    res = pub.create_campaign(
        Campaign(id="c2", brand="demo", platform=Platform.tiktok, objective=Objective.traffic, daily_budget=15.0),
        [AdVariant(id="v", platform=Platform.tiktok, objective=Objective.traffic,
                   ad_copy=AdCopy(platform=Platform.tiktok, headline="", primary_text="hi", cta="Learn More"))],
    )
    assert res.dry_run and res.payload["campaign"]["operation_status"] == "DISABLE"
