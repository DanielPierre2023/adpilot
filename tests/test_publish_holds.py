"""Publish holds are reserved atomically (R5): concurrent requests can never queue
more posts than the plan allows. Checked on the JSON store and on the in-memory
Convex stand-in (the real ConvexStore record/counter methods), with threads, and
end to end through POST /publish and POST /publish/all with the two requests
forced to interleave. Nothing reaches a network."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_agency_portal import _brand, env  # noqa: F401  (fixture)

_SOON = lambda d=2: (datetime.now(timezone.utc) + timedelta(days=d)).replace(microsecond=0).isoformat()  # noqa: E731
_URL = "https://cdn.example.com/a.jpg"


@pytest.fixture(params=["json", "convex"])
def held_store(request, tmp_path, monkeypatch):
    """entitlements on a fresh store of each kind, the account on the Free plan."""
    from adpilot import entitlements
    from adpilot.store.jsonstore import JSONStore
    from tests.convex_fake import FakeConvexStore

    st = JSONStore(tmp_path / "data") if request.param == "json" else FakeConvexStore()
    monkeypatch.setattr(entitlements, "_store", lambda: st)
    monkeypatch.setattr(entitlements, "_subscription", lambda aid: {"plan": "free", "status": "active"})
    return st


def _race(fn, n_threads):
    out, errs = [], []
    start = threading.Barrier(n_threads)

    def run():
        start.wait()
        try:
            out.append(fn())
        except Exception as e:          # noqa: BLE001 - collected for the assertion
            errs.append(e)
    ts = [threading.Thread(target=run) for _ in range(n_threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(30)
    return out, errs


def test_concurrent_holds_never_exceed_the_plan(held_store):
    from adpilot import entitlements

    out, errs = _race(lambda: entitlements.hold_publishes("acme", 1), 12)     # Free: 3 publishes
    assert sum(g["n"] for g in out) == 3
    assert len(errs) == 9 and all(isinstance(e, entitlements.QuotaExceeded) for e in errs)
    key = out[0]["window"]
    assert entitlements.publish_held("acme", key) == 3


def test_concurrent_batch_holds_are_all_or_nothing_or_partial(held_store):
    from adpilot import entitlements

    out, errs = _race(lambda: entitlements.hold_publishes("acme", 2), 6)
    assert sum(g["n"] for g in out) <= 3 and all(g["n"] == 2 for g in out)      # all or nothing
    assert all(isinstance(e, entitlements.QuotaExceeded) for e in errs)
    held = entitlements.publish_held("acme", entitlements.publish_window("acme")["key"])
    assert held == sum(g["n"] for g in out)
    out2, _ = _race(lambda: entitlements.hold_publishes("acme", 3, partial=True), 4)
    assert held + sum(g["n"] for g in out2) <= 3


def test_released_holds_come_back_once(held_store):
    from adpilot import entitlements

    g = entitlements.hold_publishes("acme", 3)
    holds = [entitlements.new_hold(g["window"]) for _ in range(3)]
    with pytest.raises(entitlements.QuotaExceeded):
        entitlements.hold_publishes("acme", 1)
    # two cancels racing on the same post give its publish back once
    out, _ = _race(lambda: entitlements.release_hold("acme", "p1", holds[0]), 5)
    assert out.count(True) == 1
    assert entitlements.publish_held("acme", g["window"]) == 2
    assert entitlements.hold_publishes("acme", 1)["n"] == 1
    with pytest.raises(entitlements.QuotaExceeded):
        entitlements.hold_publishes("acme", 1)


def _interleave(monkeypatch):
    """Make every request wait inside its first enqueue until the other one got there
    too (or a short timeout), so both requests have passed the quota step before
    either writes a post: the worst case for a check-then-write reservation."""
    from adpilot.publish import scheduler

    real = scheduler.enqueue
    meet = threading.Barrier(2, timeout=3)
    seen = threading.local()

    def enqueue(*a, **k):
        if not getattr(seen, "done", False):
            seen.done = True
            try:
                meet.wait()
            except threading.BrokenBarrierError:
                pass
        return real(*a, **k)
    monkeypatch.setattr(scheduler, "enqueue", enqueue)


def _queued(aid):
    from adpilot.publish import scheduler

    return [p for p in scheduler.list_posts(account_id=aid) if p.get("status") in scheduler.COMMITTED]


def test_two_concurrent_publish_all_cannot_overbook(env, monkeypatch):
    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    _interleave(monkeypatch)
    body = {"brand": "acme", "variants": [{"platform": "meta", "caption": f"v{i}", "media": [_URL]}
                                          for i in range(3)]}
    out, errs = _race(lambda: owner.post("/publish/all", json=body), 2)
    assert not errs
    codes = sorted(r.status_code for r in out)
    assert len(_queued(aid)) == 3, codes
    assert codes == [200, 402]


def test_two_concurrent_scheduled_publishes_cannot_overbook(env, monkeypatch):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    _interleave(monkeypatch)
    out, errs = _race(lambda: owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "x",
                                                           "scheduled_for": _SOON()}), 2)
    assert not errs and all(r.status_code == 200 for r in out)
    out, errs = _race(lambda: owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "y",
                                                           "scheduled_for": _SOON(3)}), 2)
    assert not errs
    assert len(_queued(aid)) == 3
    assert sorted(r.status_code for r in out) == [200, 402]


def test_holds_follow_the_post_through_cancel_failure_and_go_live(env):
    from adpilot import entitlements
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    ids = [owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": f"p{i}",
                                        "scheduled_for": _SOON(i + 1)}).json()["posts"][0]["id"] for i in range(3)]
    key = scheduler.get_post(ids[0], aid)["pub_hold"]["w"]
    assert entitlements.publish_held(aid, key) == 3
    # cancel: the hold goes back
    assert owner.delete(f"/publish/posts/{ids[0]}").status_code == 200
    assert entitlements.publish_held(aid, key) == 2
    # a failure for good gives it back; a retry holds one again
    scheduler.save_post({**scheduler.get_post(ids[1], aid), "status": "failed"})
    assert entitlements.publish_held(aid, key) == 1 and scheduler.get_post(ids[1], aid)["pub_hold"] is None
    assert owner.post(f"/publish/posts/{ids[1]}/retry").status_code == 200
    assert entitlements.publish_held(aid, key) == 2
    # going live: the publish is drawn from the meter and the hold released
    scheduler.save_post({**scheduler.get_post(ids[2], aid), "status": "posted"})
    assert entitlements.publish_held(aid, key) == 1
