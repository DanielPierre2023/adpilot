"""Regression tests (paid ads) from the independent review of the agency track."""
from __future__ import annotations

from datetime import datetime, timezone

from tests.test_agency_ads import _R, _launch_live, env, fake  # noqa: F401  (fixtures)


def test_monthly_cap_counts_month_to_date_spend_including_today(env, fake, monkeypatch):
    from adpilot.ads import insights, safety

    app, admin, owner, aid = env
    month_calls = []
    base_get = fake.get

    def get(url, params=None, headers=None, timeout=None):
        if url.endswith("/insights") and (params or {}).get("date_preset") == "this_month":
            month_calls.append(url)
            return _R({"data": [{"spend": "45.10"}]})      # includes today's spend
        return base_get(url, params=params, headers=headers, timeout=timeout)

    import httpx

    monkeypatch.setattr(httpx, "get", get)
    camp = _launch_live(owner, aid, fake)
    # rows of last_7d (which excludes today) add up to only 10.00
    fake.daily = [{"ad_id": camp["ads"][0]["adId"], "adset_id": "as", "date_start": "2000-01-01",
                   "impressions": "100", "clicks": "1", "spend": "10"}]
    owner.put("/ads/settings", json={"maxMonthly": 40})
    out = insights.sync_account(aid)
    assert month_calls, "the month-to-date spend is read from Meta (date_preset this_month)"
    assert safety.month_spend(aid)["EUR"] == 45.10
    assert out["paused_for_cap"] == [camp["id"]]


def test_month_spend_is_not_truncated_by_the_insights_row_limit(env, fake):
    from adpilot.ads import launch, safety
    from adpilot.store import get_store

    app, admin, owner, aid = env
    camp = _launch_live(owner, aid, fake)
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    s = get_store()
    # 1200 per-ad rows of 1.00 this month: more than one list call returns
    for i in range(1200):
        s.put_record("ad_insights", f"{camp['id']}.ad{i}.{month}-01", {
            "campaignId": camp["id"], "adId": f"ad{i}", "date": f"{month}-01", "spend": 1.0,
            "currency": "EUR"}, aid)
    rec = launch.get_campaign(aid, camp["id"])
    launch.save_campaign(aid, dict(rec, spendDays={f"{month}-01": 1200.0}))
    assert safety.month_spend(aid)["EUR"] == 1200.0


def test_loop_swap_counts_as_a_publish_and_stops_at_the_plan_cap(env, fake, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot.ads import loop

    app, admin, owner, aid = env
    camp = _launch_live(owner, aid, fake)
    ad_a = camp["ads"][0]["adId"]
    used = ent.snapshot(aid)["publishes"]["used"]
    variant = {"headline": "Fresh", "primary_text": "New angle.", "cta": "Shop now", "image_id": ""}
    loop.swap(aid, camp["id"], ad_a, variant)
    assert ent.snapshot(aid)["publishes"]["used"] == used + 1      # a new ad going live is a publish
    # with no publishes left, nothing is sent to Meta
    def no_room(*a, **k):
        raise ent.QuotaExceeded("limit reached")

    monkeypatch.setattr(ent, "record_publish", no_room)
    fake.posts.clear()
    import pytest

    with pytest.raises(ent.QuotaExceeded):
        loop.swap(aid, camp["id"], camp["ads"][1]["adId"], variant)
    assert not fake.posts


def test_failed_swap_refunds_the_publish(env, fake, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot.ads import loop
    from adpilot.platforms.meta import MetaPublisher

    app, admin, owner, aid = env
    camp = _launch_live(owner, aid, fake)
    used = ent.snapshot(aid)["publishes"]["used"]

    def boom(self, *a, **k):
        raise RuntimeError("Meta API 400: bad creative")

    monkeypatch.setattr(MetaPublisher, "create_ad", boom)
    import pytest

    with pytest.raises(RuntimeError):
        loop.swap(aid, camp["id"], camp["ads"][0]["adId"], {"headline": "H", "primary_text": "T"})
    assert ent.snapshot(aid)["publishes"]["used"] == used
