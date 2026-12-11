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
