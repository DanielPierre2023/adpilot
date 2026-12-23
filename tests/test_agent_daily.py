"""The Agent's daily card (adpilot/agent/daily.py): deterministic steps in priority and
capped at three, built once per brand per day and cached, the council's note only on plans
with ``agent_daily`` and only through the fast model, a failed note keeps the steps, done
ticks and the dismissal persist in the day's record, the refresh limit holds, and the
tenant-facing shape carries no store bookkeeping."""
from __future__ import annotations

import time

import pytest

from tests.test_agent_engine import FakeRouter, _brand, _fresh, acct  # noqa: F401


def _full_brand(**kw):
    from adpilot.models import BrandColor, BrandProfile

    return BrandProfile(slug="northwind", name="Northwind", url="https://northwind.example", languages=["ro"],
                        colors=[BrandColor(hex="#1F6F78", role="primary")], logo_url="https://northwind.example/l.png",
                        **kw)


def _campaign(aid, brand="northwind"):
    from adpilot.models import Campaign
    from adpilot.store import get_store

    get_store().save_campaign(Campaign(id="c1", brand=brand, platform="meta", objective="traffic", daily_budget=5.0),
                              account_id=aid)


def _connect(aid, brand="northwind", platform="instagram", cid="conn1"):
    from adpilot.publish import connections

    # as the connect flows save it: a token makes it connected; the record has no "connected" key
    return connections.save_connection({"platform": platform, "target": "@northwind", "token": "tok-" + cid,
                                        "brands": [brand], "id": cid}, aid, cid=cid)


def _schedule(aid, brand="northwind", days=2):
    from datetime import datetime, timedelta, timezone

    from adpilot.publish import scheduler

    when = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    return scheduler.save_post({"brand": brand, "status": "scheduled", "scheduled_for": when, "platform": "instagram",
                               "accountId": aid, "text": "hello"})


def _scan(aid, brand="northwind", age_days=0):
    from adpilot.radar import service
    from adpilot.store import get_store

    get_store().put_record(service.SCANS, service._rid(brand),
                           {"brand": brand, "ads": [], "clusters": [], "scanned_at": int(time.time() - age_days * 86400)},
                           service._acct(aid))


def _reading(aid, cid, **kw):
    from adpilot.store import get_store

    rec = {"followers": 5000, "interactions_per_post": 10, "denominator_per_post": 5000, "posts_per_week": 1.0,
           "fetched_at": "2026-12-22T08:00:00+00:00"}
    rec.update(kw)
    get_store().put_record("insights", cid, rec, aid)


def test_steps_follow_the_priority_and_stop_at_three(acct):  # noqa: F811
    from adpilot.agent import daily

    steps = daily.signals(acct, _brand(), plan="business")
    assert [s["code"] for s in steps] == ["kit", "campaign", "connect"]        # the first-run guide comes first
    assert all(s["view"] == daily.STEPS[s["code"]][0] for s in steps)
    _campaign(acct)
    _connect(acct)
    steps = daily.signals(acct, _full_brand(), plan="business")
    assert [s["code"] for s in steps] == ["radar_scan", "schedule_empty"]
    _scan(acct, age_days=30)
    _schedule(acct)
    steps = daily.signals(acct, _full_brand(), plan="business")
    assert [s["code"] for s in steps] == ["radar_stale"] and steps[0]["args"]["days"] >= 29
    _scan(acct)
    assert daily.signals(acct, _full_brand(), plan="business") == []           # nothing to do today


def test_scorecard_steps_name_the_weakest_network_and_the_cadence(acct):  # noqa: F811
    from adpilot.agent import daily

    _campaign(acct)
    _connect(acct, platform="instagram", cid="ig1")
    _connect(acct, platform="tiktok", cid="tt1")
    _scan(acct)
    _schedule(acct)
    _reading(acct, "ig1", interactions_per_post=5, posts_per_week=0.5)        # 0.1 % on Instagram, half a post a week
    _reading(acct, "tt1", interactions_per_post=400, denominator_per_post=5000, posts_per_week=5)
    steps = daily.signals(acct, _full_brand(), plan="business")
    codes = [s["code"] for s in steps]
    assert codes[:2] == ["score_weak", "score_cadence"]
    assert steps[0]["args"]["platform"] == "instagram" and steps[0]["args"]["rate"] < steps[0]["args"]["avg"]
    assert steps[1]["args"]["platform"] == "instagram" and steps[1]["args"]["ppw"] == 0.5
    assert steps[0]["view"] == "engage" and steps[0]["skill"] == "analysis"


def test_low_credits_only_on_paid_plans(_fresh):  # noqa: F811
    from adpilot import entitlements as ent
    from adpilot.agent import daily

    accounts, _ = _fresh
    aid = accounts.get_or_create("low", plan="creator")["id"]
    ent.commit(ent.reserve(aid, "image", 48))                                  # 144 of the 150 Creator credits
    _campaign(aid)
    _connect(aid)
    _scan(aid)
    _schedule(aid)
    steps = daily.signals(aid, _full_brand(), plan="creator")
    assert [s["code"] for s in steps] == ["credits_low"] and steps[0]["args"]["left"] <= 15
    free = accounts.get_or_create("fr", plan="free")["id"]
    assert "credits_low" not in [s["code"] for s in daily.signals(free, _full_brand(), plan="free")]


def test_the_card_is_built_once_a_day_and_the_note_needs_the_plan(acct):  # noqa: F811
    from adpilot import entitlements as ent
    from adpilot.agent import daily

    r = FakeRouter([{"note": "Azi aș conecta contul și aș porni prima campanie. Restul vine după."}])
    rec = daily.today(acct, _brand(), plan="business", router=r)
    assert rec["note"].startswith("Azi") and rec["noted"] and rec["refreshes"] == 0
    assert len(r.calls) == 1 and r.calls[0]["fast"] is True and r.calls[0]["max_tokens"] == 160
    assert "STEPS" in r.calls[0]["user"] and "- kit" in r.calls[0]["user"]
    assert "Northwind" in r.calls[0]["user"]
    again = daily.today(acct, _brand(), plan="business", router=r)
    assert again["note"] == rec["note"] and len(r.calls) == 1                 # cached: no second call today
    # Creator: the steps, no call, no note
    accounts = __import__("adpilot.accounts", fromlist=["x"])
    cre = accounts.get_or_create("cre", plan="creator")["id"]
    r2 = FakeRouter([{"note": "never"}])
    rec2 = daily.today(cre, _brand(), plan=ent.plan_of(cre), router=r2)
    assert rec2["steps"] and rec2["note"] == "" and rec2["noted"] is False and r2.calls == []


def test_a_failed_note_keeps_the_steps_and_the_router_may_be_absent(acct):  # noqa: F811
    from adpilot.agent import daily

    rec = daily.today(acct, _brand(), plan="business", router=FakeRouter(raise_on=1))
    assert [s["code"] for s in rec["steps"]] == ["kit", "campaign", "connect"] and rec["note"] == ""
    rec = daily.today(acct, _brand(), plan="business", router=None, refresh=True)
    assert rec["steps"] and rec["note"] == "" and rec["refreshes"] == 1
    bad = daily.today(acct, _brand(), plan="business", router=FakeRouter([{"note": "x" * 900}]), refresh=True)
    assert bad["note"] == ""                                                  # a note over the cap does not validate


def test_refresh_limit_done_ticks_and_dismissal(acct):  # noqa: F811
    from adpilot.agent import daily

    daily.today(acct, _brand(), plan="business")
    for _ in range(daily.DAILY_REFRESHES_PER_DAY):
        daily.today(acct, _brand(), plan="business", refresh=True)
    with pytest.raises(daily.DailyLimit):
        daily.today(acct, _brand(), plan="business", refresh=True)
    assert daily.public(daily.get(acct, "northwind"))["refresh_left"] == 0
    rec = daily.mark(acct, "northwind", "campaign", True)
    assert rec["done"] == ["campaign"]
    assert daily.mark(acct, "northwind", "campaign", True)["done"] == ["campaign"]   # idempotent
    assert daily.mark(acct, "northwind", "campaign", False)["done"] == []
    with pytest.raises(ValueError):
        daily.mark(acct, "northwind", "credits_low", True)                  # not one of today's steps
    daily.mark(acct, "northwind", "kit", True)
    _campaign(acct)
    tomorrow = time.time() + 86400
    nxt = daily.today(acct, _brand(), plan="business", now=tomorrow)
    assert nxt["date"] != daily.get(acct, "northwind")["date"] and nxt["done"] == []   # a new day starts clean
    assert daily.dismiss(acct, "northwind")["dismissed"] is True
    assert daily.get(acct, "northwind", nxt["date"])["dismissed"] is False
    assert daily.mark(acct, "other", "kit", True) is None and daily.dismiss(acct, "other") is None


def test_public_shape_has_no_bookkeeping_and_tenants_are_apart(acct, _fresh):  # noqa: F811
    from adpilot.agent import daily

    accounts, _ = _fresh
    other = accounts.get_or_create("other", plan="business")["id"]
    rec = daily.today(acct, _brand(), plan="business")
    pub = daily.public(rec)
    assert set(pub) == {"brand", "date", "built_at", "steps", "note", "noted", "done", "dismissed", "refresh_left"}
    assert daily.public(rec, "creator")["noted"] is False and daily.public(rec, "agency")["noted"] is True
    assert daily.get(other, "northwind") is None
    assert set(daily.STEPS) >= {s["code"] for s in rec["steps"]}
    for code, (view, skill) in daily.STEPS.items():
        assert view and (skill is None or skill in ("copy", "competitors", "market", "analysis"))


def test_a_read_drops_a_step_whose_cause_is_gone(acct):  # noqa: F811
    """Connecting a network after the card was built clears the connect step on the next
    read, not at the next refresh or tomorrow; done ticks for the other steps stay; on a
    plan with the note the note is rewritten, on one without it is simply gone."""
    from adpilot.agent import daily

    aid = acct
    b = _full_brand()
    r = FakeRouter([{"note": "Connect first, then the campaign."}] * 3)
    rec = daily.today(aid, b, plan="business", router=r)
    assert [s["code"] for s in rec["steps"]] == ["campaign", "connect", "radar_scan"] and len(r.calls) == 1
    daily.mark(aid, b.slug, "campaign", True)
    _connect(aid)
    rec = daily.today(aid, b, plan="business", router=r)
    assert [s["code"] for s in rec["steps"]] == ["campaign", "radar_scan", "schedule_empty"]
    assert rec["done"] == ["campaign"] and rec["note"] and len(r.calls) == 2      # note rewritten once
    assert daily.today(aid, b, plan="business", router=r) == rec and len(r.calls) == 2   # unchanged: no call
    assert daily.public(rec, "business")["refresh_left"] == 3                       # a read is not a refresh
    # without the plan's note the stale note is dropped rather than kept
    _scan(aid)
    rec = daily.today(aid, b, plan="creator", router=r)
    assert "radar_scan" not in [s["code"] for s in rec["steps"]] and rec["note"] == "" and len(r.calls) == 2
