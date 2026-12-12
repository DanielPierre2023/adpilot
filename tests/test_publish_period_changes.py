"""Publish holds survive a change of the billing period's dates.

Regressions (each one let a scheduled post go live without drawing a publish, and
left it out of the period's room):

* a Free -> paid upgrade (Stripe ``start_period(period_start=now)``) and the admin
  ``change_plan`` start a new window scheme: holds made under the old one were left
  under keys no window has any more;
* later windows were built as ``periodEnd + j months``, which drifts off Stripe's
  anchor for month-end anchors (Jan 31 -> Feb 28 -> Mar 28 instead of Mar 31); the
  annual roll drifted the same way;
* ``switch_plan`` dropped ``publishWindow`` from the period record.

Nothing reaches a network: the publisher is a stub."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from adpilot.publish.scheduler import process_post as _real_process_post   # before env stubs it
from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)


def _at(days: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0).isoformat()


def _post(owner, when, caption="x"):
    r = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": caption,
                                     "scheduled_for": when})
    assert r.status_code == 200, r.text
    return r.json()["posts"][0]["id"]


def _free_period_started(aid, days_ago):
    from adpilot import entitlements
    from adpilot.store import get_store

    entitlements.snapshot(aid)
    st = get_store()
    per = st.get_record(entitlements.BAL, entitlements.PERIOD_RID, aid)
    st.put_record(entitlements.BAL, entitlements.PERIOD_RID,
                  {k: v for k, v in {**per, "periodStart": _at(-days_ago)}.items() if k not in ("id", "accountId")},
                  aid)


_LIVE = lambda call: {"ok": True, "remote_id": "r1"}            # noqa: E731


@pytest.mark.parametrize("how", ["stripe", "admin"])
def test_upgrade_with_queued_posts_counts_them_in_the_new_period(env, how):
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    _free_period_started(aid, 20)                     # Free's next month starts in ~10 days
    ids = [_post(owner, _at(12 + i), f"later{i}") for i in range(3)]
    old = scheduler.get_post(ids[0], aid)
    assert entitlements.publish_window(aid, old["scheduled_for"])["later"]
    if how == "stripe":
        entitlements.start_period(aid, "creator", _at(30), period_start=_at(0), ref="inv_up")
    else:
        entitlements.change_plan(aid, "creator")
    cur = entitlements.publish_window(aid)
    room = entitlements.window_room(aid, cur["key"])
    assert room["held"] == 3 and room["available"] == 27            # the queued posts count here
    rec = scheduler.get_post(ids[0], aid)
    assert rec["pub_hold"]["w"] == cur["key"] and rec["pub_hold"]["id"] == old["pub_hold"]["id"]
    assert not entitlements.hold_is_later(aid, rec["pub_hold"], when=rec["scheduled_for"])
    # even a stale copy of the post (read before the upgrade) is not treated as "later"
    assert not entitlements.hold_is_later(aid, old["pub_hold"], when=old["scheduled_for"])
    before = entitlements.snapshot(aid)["publishes"]["remaining"]
    out = _real_process_post(rec, _LIVE)
    assert out["status"] == "posted"
    assert entitlements.snapshot(aid)["publishes"]["remaining"] == before - 1   # drawn, not free
    assert entitlements.window_room(aid, cur["key"])["held"] == 2


def test_upgrade_moves_a_post_already_handed_to_facebook(env):
    """A Facebook post handed over early counts in its own window (consume_hold): after
    the upgrade that window is the new current period, so it must count there."""
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    _free_period_started(aid, 20)
    rec = scheduler.get_post(_post(owner, _at(12)), aid)
    out = _real_process_post(rec, lambda call: {"ok": True, "scheduled": True, "remote_id": "fb_1"})
    assert out["status"] == "scheduled_remote" and "hold" in out["publish_taken"]
    entitlements.start_period(aid, "creator", _at(30), period_start=_at(0), ref="inv_up2")
    cur = entitlements.publish_window(aid)
    assert entitlements.window_room(aid, cur["key"])["held"] == 1
    after = scheduler.get_post(rec["id"], aid)
    assert after["publish_taken"]["hold"]["w"] == cur["key"]
    entitlements.refund_publish(aid, after["publish_taken"], ref="cancel")       # cancel: given back there
    assert entitlements.window_room(aid, cur["key"])["held"] == 0


def test_switch_plan_keeps_the_publish_window(env):
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _plan(admin, aid, "creator")
    _brand(owner, "acme")
    entitlements.start_period(aid, "creator", _at(2), period_start=_at(-28))
    end = datetime.fromisoformat(entitlements.snapshot(aid)["periodEnd"])
    entitlements.start_period(aid, "creator", end + timedelta(days=30), period_start=end + timedelta(seconds=5))
    pid = _post(owner, _at(3))
    hold = scheduler.get_post(pid, aid)["pub_hold"]
    assert entitlements.publish_window(aid)["key"] == hold["w"]
    entitlements.switch_plan(aid, "business", ref="sw1")
    per = entitlements._ensure(aid)
    assert per.get("publishWindow") == hold["w"]
    assert entitlements.publish_window(aid)["key"] == hold["w"]
    assert entitlements.window_room(aid, hold["w"])["held"] == 1


# --------------------------------------------------------------------------- #
# month-end anchors (frozen clock)
# --------------------------------------------------------------------------- #
class _Clock:
    now = datetime(2027, 2, 10, 12, tzinfo=timezone.utc)


@pytest.fixture
def frozen(monkeypatch):
    from adpilot import entitlements

    class FrozenDT(datetime):
        @classmethod
        def now(cls, tz=None):
            n = _Clock.now
            return n.astimezone(tz) if tz else n.replace(tzinfo=None)

    monkeypatch.setattr(entitlements, "datetime", FrozenDT)
    return _Clock


def _u(s):
    return datetime.fromisoformat(s).astimezone(timezone.utc)


def test_month_end_anchor_windows_follow_stripe(env, frozen):
    from adpilot import entitlements

    app, admin, owner, aid = env
    frozen.now = _u("2027-02-10T12:00:00+00:00")
    entitlements.start_period(aid, "creator", "2027-02-28T12:00:00+00:00", period_start="2027-01-31T12:00:00+00:00")
    w = entitlements.publish_window(aid, "2027-03-29T12:00:00+00:00")
    assert w["start"] == _u("2027-02-28T12:00:00+00:00") and w["end"] == _u("2027-03-31T12:00:00+00:00")
    w2 = entitlements.publish_window(aid, "2027-04-15T12:00:00+00:00")
    assert w2["start"] == _u("2027-03-31T12:00:00+00:00") and w2["end"] == _u("2027-04-30T12:00:00+00:00")
    g = entitlements.hold_publishes(aid, 1, when="2027-03-29T12:00:00+00:00")
    hold = entitlements.new_hold(g["window"])
    # Stripe renews Feb 28 -> Mar 31 (anchor day 31)
    frozen.now = _u("2027-02-28T12:00:01+00:00")
    entitlements.start_period(aid, "creator", "2027-03-31T12:00:00+00:00",
                              period_start="2027-02-28T12:00:00+00:00", ref="inv_feb")
    frozen.now = _u("2027-03-29T12:00:00+00:00")
    cur = entitlements.publish_window(aid)
    assert cur["key"] == hold["w"]
    room = entitlements.window_room(aid, cur["key"])
    assert room["held"] == 1 and room["available"] == 29
    assert not entitlements.hold_is_later(aid, hold, when="2027-03-29T12:00:00+00:00")


def test_annual_roll_keeps_the_month_end_anchor(env, frozen):
    from adpilot import entitlements

    app, admin, owner, aid = env
    frozen.now = _u("2027-01-31T12:00:05+00:00")
    entitlements.start_period(aid, "creator", "2027-02-28T12:00:00+00:00", period_start="2027-01-31T12:00:00+00:00",
                              paid_through="2028-01-31T12:00:00+00:00", ref="inv_year")
    frozen.now = _u("2027-03-01T00:00:00+00:00")
    s = entitlements.snapshot(aid)
    assert (_u(s["periodStart"]), _u(s["periodEnd"])) == (_u("2027-02-28T12:00:00+00:00"),
                                                          _u("2027-03-31T12:00:00+00:00"))
    frozen.now = _u("2027-04-01T00:00:00+00:00")
    s = entitlements.snapshot(aid)
    assert (_u(s["periodStart"]), _u(s["periodEnd"])) == (_u("2027-03-31T12:00:00+00:00"),
                                                          _u("2027-04-30T12:00:00+00:00"))
