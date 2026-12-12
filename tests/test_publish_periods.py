"""Each scheduled post counts against the billing period in which it goes live (R5):
next month's posts never use this month's room, a later period's room is the plan's
allowance for it, and the billing summary shows both. Nothing reaches a network."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from adpilot.publish.scheduler import process_post as _real_process_post   # before env stubs it
from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)

_URL = "https://cdn.example.com/a.jpg"


def _at(days: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0).isoformat()


def _post(owner, when, caption="x"):
    return owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": caption,
                                        "scheduled_for": when})


def test_free_plan_can_publish_this_month_while_next_months_posts_are_queued(env):
    """Regression: posts reserved for a later billing period counted against this one,
    so three posts queued for next month blocked the free plan from posting this month."""
    app, admin, owner, aid = env
    _brand(owner, "acme")                                  # free: 3 publishes a month
    for i in range(3):                                     # all next month
        assert _post(owner, _at(35 + i), f"next{i}").status_code == 200
    r = _post(owner, _at(1), "this month")
    assert r.status_code == 200, r.text
    # next month's room is the plan's allowance: a 4th post there is refused
    r = _post(owner, _at(40), "next3")
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "quota_exceeded"
    assert "that period" in str(r.json())
    # this month still has two
    assert _post(owner, _at(2), "this month 2").status_code == 200
    assert _post(owner, _at(3), "this month 3").status_code == 200
    assert _post(owner, _at(4), "this month 4").status_code == 402


def test_billing_summary_counts_each_post_in_its_own_period(env):
    from adpilot.payments import stripe_billing

    app, admin, owner, aid = env
    _brand(owner, "acme")
    for i in range(2):
        assert _post(owner, _at(35 + i), f"next{i}").status_code == 200
    assert _post(owner, _at(1), "now-ish").status_code == 200
    pub = stripe_billing.summary(aid, include_invoices=False)["meters"]["publishes"]
    assert pub["scheduled"] == 1 and pub["available"] == 2 and pub["remaining"] == 3
    assert pub["scheduled_later"] == 2 and len(pub["later"]) == 1
    nxt = pub["later"][0]
    assert nxt["scheduled"] == 2 and nxt["allowance"] == 3 and nxt["available"] == 1
    assert nxt["start"] < _at(35) < nxt["end"]


def test_moving_a_post_to_next_month_frees_this_months_room(env):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    ids = [_post(owner, _at(1 + i), f"p{i}").json()["posts"][0]["id"] for i in range(3)]
    assert _post(owner, _at(5)).status_code == 402
    r = owner.patch(f"/publish/posts/{ids[0]}", json={"scheduled_for": _at(36)})
    assert r.status_code == 200, r.text
    assert _post(owner, _at(5), "fits now").status_code == 200


def test_paid_plan_periods_follow_the_period_end(env):
    from adpilot import entitlements

    app, admin, owner, aid = env
    _plan(admin, aid, "creator")                           # 30 publishes, period ends in ~30 days
    _brand(owner, "acme")
    end = datetime.fromisoformat(entitlements.snapshot(aid)["periodEnd"])
    w_now = entitlements.publish_window(aid, _at(1))
    w_next = entitlements.publish_window(aid, (end + timedelta(days=2)).isoformat())
    assert w_now["current"] and not w_now["later"]
    assert w_next["later"] and w_next["start"] == end and w_next["key"] != w_now["key"]


def test_a_facebook_post_handed_over_early_counts_in_its_own_period(env, monkeypatch):
    """A Facebook post due next period but handed to Facebook's scheduler now uses its
    hold in that period, not this period's balance; cancelling gives it back there."""
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _plan(admin, aid, "creator")
    _brand(owner, "acme")
    # this period ends in 2 days: a post due in 3 days belongs to the next one
    entitlements.start_period(aid, "creator", _at(2), period_start=_at(-28))
    rec = scheduler.get_post(_post(owner, _at(3)).json()["posts"][0]["id"], aid)
    hold = rec["pub_hold"]
    assert entitlements.publish_window(aid, rec["scheduled_for"])["later"]
    before = entitlements.snapshot(aid)["publishes"]["remaining"]
    out = _real_process_post(rec, lambda call: {"ok": True, "scheduled": True, "remote_id": "fb_9"})
    assert out["status"] == "scheduled_remote" and out["pub_hold"] is None
    assert entitlements.snapshot(aid)["publishes"]["remaining"] == before        # this period untouched
    assert entitlements.publish_held(aid, hold["w"]) == 1                        # counted next period
    entitlements.refund_publish(aid, out["publish_taken"], ref="cancel")
    assert entitlements.publish_held(aid, hold["w"]) == 0


def test_free_plan_publishes_renew_each_month(env):
    from adpilot import entitlements
    from adpilot.store import get_store

    app, admin, owner, aid = env
    for _ in range(3):
        entitlements.record_publish(aid)
    assert entitlements.snapshot(aid)["publishes"]["remaining"] == 0
    st = get_store()
    per = st.get_record(entitlements.BAL, entitlements.PERIOD_RID, aid)
    st.put_record(entitlements.BAL, entitlements.PERIOD_RID, {**per, "periodStart": _at(-40)}, aid)
    snap = entitlements.snapshot(aid)
    assert snap["publishes"]["remaining"] == 3 and snap["periodEnd"] is None    # credits stay one-time
    assert entitlements.snapshot(aid)["publishes"]["remaining"] == 3            # once per month


def test_renewal_keeps_the_holds_made_for_the_new_period(env):
    """Posts held for next period stay counted when the renewal starts it, even a few
    seconds off the old period's end (Stripe's timestamps)."""
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _plan(admin, aid, "creator")
    _brand(owner, "acme")
    entitlements.start_period(aid, "creator", _at(2), period_start=_at(-28))
    end = datetime.fromisoformat(entitlements.snapshot(aid)["periodEnd"])
    pid = _post(owner, (end + timedelta(days=3)).isoformat()).json()["posts"][0]["id"]
    hold = scheduler.get_post(pid, aid)["pub_hold"]
    assert entitlements.publish_window(aid, (end + timedelta(days=3)).isoformat())["later"]
    entitlements.start_period(aid, "creator", end + timedelta(days=30), period_start=end + timedelta(seconds=5))
    w = entitlements.publish_window(aid, (end + timedelta(days=3)).isoformat())
    assert w["current"] and w["key"] == hold["w"]
    assert not entitlements.hold_is_later(aid, hold)
    room = entitlements.window_room(aid, hold["w"])
    assert room["held"] == 1 and room["available"] == 29
