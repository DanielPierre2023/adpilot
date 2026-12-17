"""One-click "Publish all" (R3), smart spacing, Undo, and the publish quota reserved
at scheduling time (R5). Nothing reaches a network: the queue's sender is stubbed
and no post is due during these tests (the first slot is >= 15 minutes ahead)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)

_SOON = lambda d=2: (datetime.now(timezone.utc) + timedelta(days=d)).replace(microsecond=0).isoformat()  # noqa: E731
_URL = "https://cdn.example.com/a.jpg"


def _L(caption: str) -> str:
    """A media post's caption as it goes out: the brand site on a "find out more" line."""
    from adpilot.publish import link_line

    return link_line.apply(caption, "https://acme.example.com", "en")


def _connect_more(aid):
    from adpilot.publish import connections

    connections.save_connection({"platform": "instagram", "token": "PT", "target": "1784", "name": "@demo",
                                 "kind": "ig_business", "parent": "meta:111"}, aid)
    connections.save_connection({"platform": "linkedin", "token": "LT", "target": "urn:li:organization:9",
                                 "name": "Acme LinkedIn"}, aid)
    connections.invalidate()


def _variants():
    return [
        {"platform": "meta", "caption": "Meta A", "media": [_URL]},
        {"platform": "meta", "caption": "Meta B", "media": [_URL]},
        {"platform": "linkedin", "caption": "LinkedIn A", "media": [_URL]},
        {"platform": "tiktok", "caption": "No TikTok connected", "media": [_URL]},
    ]


def _when(p):
    return datetime.fromisoformat(p["scheduled_for"])


# --------------------------------------------------------------------------- #
# The slot planner (pure)
# --------------------------------------------------------------------------- #
def test_slots_stay_in_the_posting_window_and_are_spaced_per_destination():
    from adpilot.publish import slots

    tz = "Europe/Bucharest"
    now = datetime(2027, 3, 10, 18, 50, tzinfo=ZoneInfo(tz))          # 18:50 local
    out = slots.plan([("fb", 3), ("li", 2)], {}, tz, now=now)
    fb, li = out["fb"], out["li"]
    assert [t.astimezone(ZoneInfo(tz)).strftime("%d %H:%M") for t in fb] == ["10 19:15", "11 09:00", "11 11:00"]
    assert [t.astimezone(ZoneInfo(tz)).strftime("%d %H:%M") for t in li] == ["10 19:30", "11 09:15"]
    for seq in (fb, li):
        assert all((b - a).total_seconds() >= slots.SPACING_S for a, b in zip(seq, seq[1:]))
        for t in seq:
            assert slots.WINDOW_START <= t.astimezone(ZoneInfo(tz)).hour < slots.WINDOW_END
    # a time already taken on that destination is never within the spacing
    busy = {"fb": [datetime(2027, 3, 10, 17, 30, tzinfo=timezone.utc)]}           # 19:30 local
    t = slots.plan([("fb", 1)], busy, tz, now=now)["fb"][0]
    assert abs((t - busy["fb"][0]).total_seconds()) >= slots.SPACING_S


def test_first_slot_leaves_time_to_undo_and_window_handles_dst():
    from adpilot.publish import slots

    now = datetime(2027, 3, 28, 0, 1, tzinfo=timezone.utc)
    first = slots.first_slot(now)
    assert first - now >= timedelta(minutes=15) and first.minute % 15 == 0
    # the night the clocks change in Europe the window still opens at 09:00 local
    t = slots.in_window(datetime(2027, 3, 28, 2, 0, tzinfo=timezone.utc), "Europe/Berlin")
    assert t.astimezone(ZoneInfo("Europe/Berlin")).strftime("%H:%M") == "09:00"


# --------------------------------------------------------------------------- #
# POST /publish/all
# --------------------------------------------------------------------------- #
def test_publish_all_schedules_each_variant_to_its_own_network_spaced(env):
    from adpilot.publish import scheduler, slots

    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    _connect_more(aid)
    r = owner.post("/publish/all", json={"brand": "acme", "variants": _variants(), "timezone": "Europe/Athens"})
    assert r.status_code == 200, r.text
    out = r.json()
    posts = out["posts"]
    by_dest: dict = {}
    for p in posts:
        by_dest.setdefault(p["connection_id"], []).append(p)
    # meta variants -> the Page and Instagram; the LinkedIn one -> LinkedIn only; TikTok has nowhere to go
    # Facebook: a link post whose card carries the link (the photo-post fallback keeps the
    # link line); Instagram and LinkedIn: the link line in the caption
    assert sorted((p["connection_id"], p["caption"]) for p in posts) == sorted([
        ("meta:111", "Meta A"), ("meta:111", "Meta B"), ("instagram:1784", _L("Meta A")),
        ("instagram:1784", _L("Meta B")), ("linkedin:urn:li:organization:9", _L("LinkedIn A"))])
    assert sorted(p["options"]["link_card"]["photo_caption"] for p in posts if p["connection_id"] == "meta:111") \
        == [_L("Meta A"), _L("Meta B")]
    assert out["summary"]["skipped"] == [{"variant": 3, "network": "tiktok", "reason": "no_destination"}]
    assert out["summary"]["count"] == 5 and out["summary"]["timezone"] == "Europe/Athens"
    assert {p["status"] for p in posts} == {"scheduled"} and len({p["group_id"] for p in posts}) == 1
    now = datetime.now(timezone.utc)
    for seq in by_dest.values():
        ts = sorted(_when(p) for p in seq)
        assert ts[0] - now >= timedelta(minutes=14)
        assert all((b - a).total_seconds() >= slots.SPACING_S for a, b in zip(ts, ts[1:]))
        for t in ts:
            assert 9 <= t.astimezone(ZoneInfo("Europe/Athens")).hour < 21
    # the destinations don't all fire on the same minute
    assert len({min(_when(p) for p in seq) for seq in by_dest.values()}) == len(by_dest)
    # nothing goes out early (only Facebook posts are handed to Facebook's own scheduler)
    due = {p["id"] for p in scheduler.due_posts()}
    assert not due & {p["id"] for p in posts if p["platform"] != "meta"}
    # a second batch never lands within the spacing of the first on the same destination
    r2 = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1], "timezone": "Europe/Athens"})
    taken = [_when(p) for p in posts if p["connection_id"] == "meta:111"]
    for p in r2.json()["posts"]:
        if p["connection_id"] == "meta:111":
            assert all(abs((_when(p) - t).total_seconds()) >= slots.SPACING_S for t in taken)


def test_publish_all_undo_cancels_the_batch_and_frees_the_publishes(env):
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:2]}).json()
    assert len(out["posts"]) == 2 and scheduler.committed_publishes(aid) == 2
    r = owner.delete(f"/publish/groups/{out['group_id']}")
    assert r.status_code == 200 and r.json()["canceled"] == 2
    assert scheduler.committed_publishes(aid) == 0
    assert owner.get("/publish/posts").json()["posts"] == []
    assert owner.delete(f"/publish/groups/{out['group_id']}").status_code == 404
    assert owner.delete("/publish/groups/../x").status_code == 404


def test_publish_all_without_a_connected_account_asks_to_connect(env):
    from adpilot.publish import connections

    app, admin, owner, aid = env
    _brand(owner, "acme")
    connections.delete_by_id("meta:111", aid)
    connections.invalidate()
    r = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1]})
    assert r.status_code == 409 and r.json()["code"] == "no_destination_connected"
    assert owner.post("/publish/all", json={"brand": "nope", "variants": _variants()[:1]}).status_code == 404


def test_publish_all_respects_client_approval(env):
    from adpilot import approvals

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme"], "requireApproval": True})
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:2]}).json()
    assert out["held_for_approval"] is True and {p["status"] for p in out["posts"]} == {"awaiting_approval"}
    assert approvals.get(aid, out["approval_id"])["status"] == "pending"
    assert owner.delete(f"/publish/groups/{out['group_id']}").json()["canceled"] == 2
    assert approvals.get(aid, out["approval_id"])["status"] == "canceled"


def test_publish_all_on_a_small_plan_schedules_what_it_covers(env):
    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    _connect_more(aid)
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()}).json()
    assert out["summary"]["count"] == 3 and out["summary"]["limited_by_quota"] == 2
    # every destination got its first post before any got a second
    assert len({p["connection_id"] for p in out["posts"]}) == 3
    r = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1]})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "quota_exceeded"


def test_publish_all_is_idempotent_with_a_key(env):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    body = {"brand": "acme", "variants": _variants()[:2], "idempotency_key": "batch-1"}
    one, two = owner.post("/publish/all", json=body).json(), owner.post("/publish/all", json=body).json()
    assert [p["id"] for p in one["posts"]] == [p["id"] for p in two["posts"]]
    assert one["group_id"] == two["group_id"] and len(owner.get("/publish/posts").json()["posts"]) == 2


def test_specs_and_destinations_carry_registry_badges(env):
    """The studio's destination chips read these instead of guessing FB/IG."""
    app, admin, owner, aid = env
    _connect_more(aid)
    labels = owner.get("/publish/specs").json()["labels"]
    assert labels["linkedin"]["short"] == "LI" and labels["google_business"]["short"] == "GBP"
    assert all(v["brand_color"].startswith("#") and len(v["brand_color"]) == 7 for v in labels.values())
    dests = {d["platform"]: d for d in owner.get("/publish/destinations").json()["destinations"]}
    assert dests["linkedin"]["network_short"] == "LI" and dests["meta"]["network_short"] == "FB"
    assert dests["instagram"]["network_short"] == "IG"


# --------------------------------------------------------------------------- #
# Undo races (review regressions)
# --------------------------------------------------------------------------- #
def test_undo_never_deletes_a_post_a_runner_has_already_claimed(env):
    """Regression: Undo read `scheduled`, then deleted the record while a runner that
    had just claimed it went on to publish it (and re-created the record as posted).
    Undo now takes the same claim first; a post the runner owns is kept and reported."""
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:2]}).json()
    racing, other = out["posts"]
    # a runner claimed the first post (its claim counter is taken) but has not saved
    # `publishing` yet: the record still reads `scheduled`
    rec = scheduler.get_post(racing["id"], aid)
    assert scheduler._claim(rec) is not None and scheduler.get_post(racing["id"], aid)["status"] == "scheduled"
    r = owner.delete(f"/publish/groups/{out['group_id']}").json()
    assert r["canceled"] == 1 and r["kept"] == [{"id": racing["id"], "status": "scheduled"}]
    assert scheduler.get_post(racing["id"], aid) is not None        # left to its runner
    assert scheduler.get_post(other["id"], aid) is None
    # and a runner that read the post just before Undo can no longer claim it
    out2 = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1]}).json()
    seen = scheduler.get_post(out2["posts"][0]["id"], aid)
    assert owner.delete(f"/publish/groups/{out2['group_id']}").json()["canceled"] == 1
    assert scheduler._claim(seen) is None


def test_undo_keeps_a_facebook_scheduled_post_that_facebook_would_not_delete(env, monkeypatch):
    """Regression: a post handed to Facebook's scheduler was dropped locally even when
    the remote delete failed, so Undo said "cancelled" while Facebook still published
    it. It is now kept and reported; one Facebook deleted is cancelled."""
    from adpilot.api import routes_publish
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:2]}).json()
    a, b = (scheduler.get_post(p["id"], aid) for p in out["posts"])
    for p, rid in ((a, "fb_1"), (b, "fb_2")):
        scheduler.save_post({**p, "status": "scheduled_remote", "remote_id": rid, "native": True})
    calls = []

    def fake_cancel(p, aid_, force=False):
        calls.append((p["remote_id"], force))
        if p["remote_id"] == "fb_1":
            return {"remote_deleted": False, "note": "the network refused to delete it"}
        return {"remote_deleted": True}

    monkeypatch.setattr(routes_publish, "_cancel_remote", fake_cancel)
    r = owner.delete(f"/publish/groups/{out['group_id']}").json()
    assert sorted(calls) == [("fb_1", True), ("fb_2", True)]
    assert r["canceled"] == 1 and r["kept"] == [{"id": a["id"], "status": "scheduled_remote"}]
    assert r["notes"] == ["the network refused to delete it"]
    assert scheduler.get_post(a["id"], aid)["status"] == "scheduled_remote"
    assert scheduler.get_post(b["id"], aid) is None


def test_undo_also_cancels_failed_posts_of_the_batch(env):
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:2]}).json()
    p = scheduler.get_post(out["posts"][0]["id"], aid)
    scheduler.save_post({**p, "status": "failed", "error": "x"})
    r = owner.delete(f"/publish/groups/{out['group_id']}").json()
    assert r["canceled"] == 2 and r["kept"] == []
    assert owner.get("/publish/posts").json()["posts"] == []


def test_retrying_a_post_that_already_holds_its_reservation_needs_no_extra_room(env):
    """Regression: retrying a `retrying` post (already counted as committed) asked the
    plan for one more publish, so at the cap it was refused with 402."""
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    _connect_more(aid)
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()}).json()
    assert out["summary"]["count"] == 3 and scheduler.committed_publishes(aid) == 3
    p = scheduler.get_post(out["posts"][0]["id"], aid)
    scheduler.save_post({**p, "status": "retrying", "attempts": 1})
    r = owner.post(f"/publish/posts/{p['id']}/retry")
    assert r.status_code == 200, r.text
    assert scheduler.committed_publishes(aid) == 3
    # a failed one does need room again: at the cap it is refused
    q = scheduler.get_post(out["posts"][1]["id"], aid)
    scheduler.save_post({**q, "status": "failed"})
    assert scheduler.committed_publishes(aid) == 2
    assert owner.post(f"/publish/posts/{q['id']}/retry").status_code == 200    # 3rd slot is free again


def test_billing_meter_counts_scheduled_posts_against_the_publishes_left(env):
    """Regression (e2e): with 3 posts scheduled on the free plan the Billing view still read
    "Publishes 0 of 3 · 3 left" while a 4th post was refused for the plan's limit."""
    app, admin, owner, aid = env
    _brand(owner, "acme")                                 # free plan: 3 publishes
    _connect_more(aid)
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()}).json()
    assert out["summary"]["count"] == 3
    pubs = owner.get("/billing/summary").json()["meters"]["publishes"]
    assert pubs["remaining"] == 3                         # nothing has gone live yet
    assert pubs["scheduled"] == 3 and pubs["available"] == 0
    owner.delete(f"/publish/groups/{out['group_id']}")
    pubs = owner.get("/billing/summary").json()["meters"]["publishes"]
    assert pubs["scheduled"] == 0 and pubs["available"] == 3


@pytest.mark.parametrize("route", ["/publish", "/publish/all"])
def test_posts_needing_approval_are_never_queued_even_for_a_moment(env, monkeypatch, route):
    """Regression: posts were written queued and only then held for the client's
    approval, so a scheduler run in between could hand a Facebook post to Facebook's
    own scheduler and skip the approval. They are now created held."""
    from adpilot.publish import scheduler

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme"], "requireApproval": True})
    real = scheduler.save_post
    seen = []

    def save_post(rec):
        out = real(rec)
        # a cron run at this moment: nothing of this account may be due
        seen.extend(p["id"] for p in scheduler.due_posts() if p.get("accountId") == aid)
        return out
    monkeypatch.setattr(scheduler, "save_post", save_post)
    when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0).isoformat()
    body = ({"brand": "acme", "platform": "meta", "caption": "x", "scheduled_for": when} if route == "/publish"
            else {"brand": "acme", "variants": _variants()[:2]})
    out = owner.post(route, json=body).json()
    assert out["held_for_approval"] is True and {p["status"] for p in out["posts"]} == {"awaiting_approval"}
    assert all(p["approvalId"] == out["approval_id"] for p in out["posts"])
    assert seen == []
    # an idempotent repeat keeps the first approval request
    key = {"idempotency_key": "same-1"}
    first = owner.post(route, json={**body, **key}).json()
    again = owner.post(route, json={**body, **key}).json()
    assert again["approval_id"] == first["approval_id"] and again["held_for_approval"] is True


def test_publish_all_posts_in_the_brands_saved_zone_before_the_browsers(env):
    """Regression: the studio always sends the browser's zone, so the brand's saved
    zone (the audience's) was never used. The brand's zone now comes first; the
    request's is the fallback and is never saved as the brand's."""
    from adpilot.api import routes_publish

    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    # no saved zone yet: the request's zone, not remembered for the brand
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1],
                                           "timezone": "America/New_York"}).json()
    assert out["summary"]["timezone"] == "America/New_York"
    assert owner.get("/publish/destinations", params={"brand": "acme"}).json()["timezone"] is None
    # the brand has a saved zone (chosen in the publish sheet): it wins over the browser's
    routes_publish._save_prefs("acme", aid, ["meta:111"], "Asia/Tokyo")
    out = owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[1:2],
                                           "timezone": "America/New_York"}).json()
    assert out["summary"]["timezone"] == "Asia/Tokyo"
    for p in out["posts"]:
        local = _when(p).astimezone(ZoneInfo("Asia/Tokyo"))
        assert 9 <= local.hour < 21 and p["timezone"] == "Asia/Tokyo"
    assert owner.get("/publish/destinations", params={"brand": "acme"}).json()["timezone"] == "Asia/Tokyo"
    # a bad request zone is still refused; with neither zone it is UTC
    assert owner.post("/publish/all", json={"brand": "acme", "variants": _variants()[:1],
                                            "timezone": "Mars/Base"}).status_code == 400


def test_brand_ai_label_is_opt_in_and_added_once_to_queued_captions(env):
    """EU AI Act Art. 50(4) is the publisher's duty: the visible label is a per-brand
    switch (Brand kit), off by default. Off: captions go out exactly as written. On: the
    label is appended once, on its own line, to every caption Publish all and Publish queue."""
    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    b = owner.get("/brands/acme").json()
    assert b["ai_label"] is False and b["ai_label_text"] is None
    one = [{"platform": "meta", "caption": "Meta A", "media": [_URL]}]
    off = owner.post("/publish/all", json={"brand": "acme", "variants": one, "timezone": "Europe/Athens"}).json()
    assert [p["caption"] for p in off["posts"]] == ["Meta A"]                        # link post: the card has the link
    assert [p["options"]["link_card"]["photo_caption"] for p in off["posts"]] == [_L("Meta A")]

    r = owner.put("/brands/acme", json={"name": "Acme", "ai_label": True, "ai_label_text": " Made with AI\n "})
    assert r.status_code == 200, r.text
    assert r.json()["ai_label"] is True and r.json()["ai_label_text"] == "Made with AI"
    on = owner.post("/publish/all", json={"brand": "acme", "variants": one, "timezone": "Europe/Athens"}).json()
    assert [p["caption"] for p in on["posts"]] == ["Meta A\n\nMade with AI"]
    assert [p["options"]["link_card"]["photo_caption"] for p in on["posts"]] == [_L("Meta A") + "\n\nMade with AI"]   # link line, then the label
    one_post = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "Hello\n\nMade with AI",
                                            "scheduled_for": _SOON(3)}).json()
    assert [p["caption"] for p in one_post["posts"]] == ["Hello\n\nMade with AI"]       # never doubled
    # an empty text falls back to the default for the brand's first language
    owner.put("/brands/acme", json={"name": "Acme", "ai_label_text": "", "languages": ["fr"]})
    p = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "Salut",
                                     "scheduled_for": _SOON(4)}).json()
    assert [x["caption"] for x in p["posts"]] == ["Salut\n\nGénéré par IA"]
    # switching it off leaves captions alone again
    owner.put("/brands/acme", json={"name": "Acme", "ai_label": False})
    p = owner.post("/publish", json={"brand": "acme", "platform": "meta", "caption": "Plain",
                                     "scheduled_for": _SOON(5)}).json()
    assert [x["caption"] for x in p["posts"]] == ["Plain"]
