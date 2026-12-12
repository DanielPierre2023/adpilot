"""The publish quota is reserved when posts are scheduled, not only when they go
live (R5): a plan's remaining publishes minus the posts already queued or held must
cover every new post. Cancelling or a failure releases the reservation. Nothing
reaches a network (the queue's sender is stubbed)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_agency_portal import _brand, env  # noqa: F401  (fixture)

_SOON = lambda d=2: (datetime.now(timezone.utc) + timedelta(days=d)).replace(microsecond=0).isoformat()  # noqa: E731
_URL = "https://cdn.example.com/a.jpg"


def _connect_more(aid):
    from adpilot.publish import connections

    connections.save_connection({"platform": "instagram", "token": "PT", "target": "1784", "name": "@demo",
                                 "kind": "ig_business", "parent": "meta:111"}, aid)
    connections.save_connection({"platform": "linkedin", "token": "LT", "target": "urn:li:organization:9",
                                 "name": "Acme LinkedIn"}, aid)
    connections.invalidate()


# --------------------------------------------------------------------------- #
# The quota is reserved when posts are scheduled (regression)
# --------------------------------------------------------------------------- #
def test_free_plan_cannot_schedule_more_posts_than_its_publishes(env):
    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    ids = []
    for i in range(3):
        r = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": f"p{i}",
                                         "scheduled_for": _SOON(i + 1)})
        assert r.status_code == 200, r.text
        ids.append(r.json()["posts"][0]["id"])
    r = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "p3",
                                     "scheduled_for": _SOON(5)})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "quota_exceeded"
    # cancelling a scheduled post frees its slot
    assert owner.delete(f"/publish/posts/{ids[0]}").status_code == 200
    r = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "p3",
                                     "scheduled_for": _SOON(5)})
    assert r.status_code == 200, r.text


def test_one_scheduled_request_to_many_destinations_counts_every_post(env):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    _connect_more(aid)                                    # 3 destinations, 3 publishes
    body = {"brand": "acme", "caption": "x", "media": [_URL], "scheduled_for": _SOON(), "idempotency_key": "k1",
            "destinations": ["meta:111", "instagram:1784", "linkedin:urn:li:organization:9"]}
    first = owner.post("/publish", json=body)
    assert first.status_code == 200
    r = owner.post("/publish", json={**body, "destinations": ["meta:111"], "idempotency_key": "k2"})
    assert r.status_code == 402
    # the same request again (same idempotency key) creates nothing new, so it is not refused
    again = owner.post("/publish", json=body)
    assert again.status_code == 200
    assert [p["id"] for p in again.json()["posts"]] == [p["id"] for p in first.json()["posts"]]


def test_failed_post_releases_its_reservation(env):
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    pid = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "x",
                                       "scheduled_for": _SOON()}).json()["posts"][0]["id"]
    assert scheduler.committed_publishes(aid) == 1
    scheduler.save_post({**scheduler.get_post(pid, aid), "status": "failed"})
    assert scheduler.committed_publishes(aid) == 0


@pytest.mark.parametrize("plan_name", ["owner"])
def test_unlimited_plans_are_not_capped(plan_name):
    from adpilot import entitlements

    assert entitlements.publish_room("default", committed=10_000) is None


def test_delete_does_not_remove_a_post_a_runner_just_claimed(env):
    """Regression: DELETE /publish/posts/{id} checked the status and then deleted, so a
    runner that had just claimed the post (status not yet saved as publishing) sent it
    while it was deleted here. The delete now takes the runner's claim first."""
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    pid = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "x",
                                       "scheduled_for": _SOON()}).json()["posts"][0]["id"]
    assert scheduler._claim(scheduler.get_post(pid, aid)) is not None      # a runner owns it now
    r = owner.delete(f"/publish/posts/{pid}")
    assert r.status_code == 409 and r.headers["X-AdPilot-Code"] == "busy"
    assert scheduler.get_post(pid, aid)["status"] == "scheduled"
    # an unclaimed post is cancelled (and claimed, so a runner arriving later loses it)
    pid2 = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "y",
                                        "scheduled_for": _SOON(3)}).json()["posts"][0]["id"]
    rec = scheduler.get_post(pid2, aid)
    assert owner.delete(f"/publish/posts/{pid2}").status_code == 200
    assert scheduler.get_post(pid2, aid) is None and scheduler._claim(rec) is None
