"""Features taken over from the Northpost tool set (DanielPierre2023/northwind): best
posting windows per network on the audience's clock, caption fit (the feed's "more"
fold, the recommended hashtag count, X's weighted counting) and the invisible-character
cleaner for copy pasted from AI tools. Pure parts are tested directly; the routes run
through the FastAPI test client with the Publish-all fixture."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)
from tests.test_publish_all import _URL, _connect_more

TZ = "Europe/Bucharest"
Z = ZoneInfo(TZ)


def _local(t: datetime) -> str:
    return t.astimezone(Z).strftime("%a %H:%M")


# --------------------------------------------------------------------------- #
# best_times (pure)
# --------------------------------------------------------------------------- #
def test_every_window_names_real_weekdays_and_hours_with_a_source():
    from adpilot.publish import best_times as bt

    for net, w in bt.WINDOWS.items():
        assert w["days"] and all(0 <= d <= 6 for d in w["days"]), net
        assert 0 <= w["hours"][0] < w["hours"][1] <= 24, net
        d = bt.describe(net)
        assert d["source"] and d["why"] and d["from"] == w["hours"][0]
    assert bt.describe("google_business") is None and bt.window_for("facebook") == bt.WINDOWS["meta"]


def test_next_window_skips_a_finished_day_and_crosses_the_weekend():
    from adpilot.publish import best_times as bt

    # Wednesday 18:50: Facebook's Tue-Thu 9-11 window is over for today -> Thursday 09:00
    now = datetime(2027, 3, 10, 18, 50, tzinfo=Z)
    w = bt.next_window("meta", TZ, now)
    assert _local(w["start"]) == "Thu 09:00" and _local(w["end"]) == "Thu 11:00" and w["open"] is False
    # Thursday 12:00 -> next Tuesday
    w = bt.next_window("linkedin", TZ, datetime(2027, 3, 11, 12, 0, tzinfo=Z))
    assert w["start"].astimezone(Z).strftime("%a %d %H:%M") == "Tue 16 09:00"
    # inside Instagram's window: open, and the slot is just the lead time ahead
    noon = datetime(2027, 3, 10, 12, 0, tzinfo=Z)
    w = bt.next_window("instagram", TZ, noon)
    assert w["open"] is True
    assert _local(bt.best_slot("instagram", TZ, noon)) == "Wed 12:15"
    # ten minutes before the window closes it no longer counts as open (the lead would miss it)
    late = datetime(2027, 3, 10, 17, 50, tzinfo=Z)
    assert bt.next_window("instagram", TZ, late)["open"] is False
    assert bt.next_window("nowhere", TZ, now) is None
    # no window: the general first slot (now + lead, quarter-rounded)
    assert _local(bt.best_slot("google_business", TZ, now)) == "Wed 19:15"


def test_windows_follow_the_audience_zone_through_dst():
    from adpilot.publish import best_times as bt

    # the Sunday the clocks change in Europe: Monday's Pinterest window still opens 20:00 local
    now = datetime(2027, 3, 28, 1, 30, tzinfo=timezone.utc)
    w = bt.next_window("pinterest", "Europe/Berlin", now)
    assert w["start"].astimezone(ZoneInfo("Europe/Berlin")).strftime("%a %H:%M") == "Sun 20:00"
    # an audience in New York shifts the same window six hours later in UTC
    ny = bt.next_window("x", "America/New_York", datetime(2027, 3, 9, 8, 0, tzinfo=timezone.utc))
    assert ny["start"].isoformat() == "2027-03-09T14:00:00+00:00"       # Tue 09:00 EST


def test_slot_planner_keeps_a_batch_inside_the_network_windows():
    from adpilot.publish import best_times as bt, slots

    now = datetime(2027, 3, 10, 18, 50, tzinfo=Z)                 # Wednesday evening
    wins = bt.plan_windows({"fb": "meta", "ig": "instagram", "gb": "google_business"})
    assert set(wins) == {"fb", "ig"}
    out = slots.plan([("fb", 3), ("ig", 2), ("gb", 1)], {}, TZ, now=now, windows=wins)
    # Facebook: 9-11 holds one spaced post a day -> Thu, next Tue, next Wed
    assert [t.astimezone(Z).strftime("%a %d %H:%M") for t in out["fb"]] == ["Thu 11 09:00", "Tue 16 09:00", "Wed 17 09:00"]
    assert [_local(t) for t in out["ig"]] == ["Thu 11:15", "Thu 13:15"]       # staggered 15 min, 2 h apart
    assert [_local(t) for t in out["gb"]] == ["Wed 19:45"]                      # general window: tonight, third stagger
    for t in out["fb"]:
        loc = t.astimezone(Z)
        assert loc.weekday() in (1, 2, 3) and 9 <= loc.hour < 11
    # a time already taken inside the window pushes to the next window day, never outside the hours
    busy = {"fb": [datetime(2027, 3, 11, 7, 0, tzinfo=timezone.utc)]}          # Thu 09:00 local
    t = slots.plan([("fb", 1)], busy, TZ, now=now, windows=wins)["fb"][0]
    assert t.astimezone(Z).strftime("%a %d %H:%M") == "Tue 16 09:00"
    # without windows the planner behaves exactly as before
    assert [_local(t) for t in slots.plan([("fb", 2)], {}, TZ, now=now)["fb"]] == ["Wed 19:15", "Thu 09:00"]


# --------------------------------------------------------------------------- #
# specs: fold, recommended hashtags, X weighting
# --------------------------------------------------------------------------- #
def test_x_counts_links_as_23_and_emoji_as_2():
    from adpilot.publish import specs

    assert specs.x_length("hello") == 5
    assert specs.x_length("https://mouflon.top/a/very/long/path/that/goes/on/and/on") == 23
    assert specs.x_length("see mouflon.top now") == 4 + 23 + 4
    assert specs.x_length("👨‍👩‍👧") == 2 and specs.x_length("🇷🇴 ok") == 2 + 3
    assert specs.x_length("日本") == 4 and specs.x_length("Ωραία") == 5
    # the validator uses the weighted length for X only
    long = "y" * 270 + " https://x.test/abc"
    issues = specs.validate("x", "post", long, [])
    assert [i["code"] for i in issues] == ["caption_length"] and "weighs 294 of 280" in issues[0]["message"]
    assert specs.errors(specs.validate("linkedin", "post", long, [])) == []
    assert specs.public_specs()["x"]["weighted"] is True and specs.spec("x")["hashtags_best"] == 2


def test_recommended_hashtags_and_fold_are_published_and_instagram_warns_past_five():
    from adpilot.publish import specs
    from adpilot.publish.media import MediaRef

    pub = specs.public_specs()
    assert pub["instagram"]["fold"] == 125 and pub["instagram"]["hashtags_best"] == 5
    assert pub["meta"]["fold"] == 477 and pub["linkedin"]["fold"] == 210 and pub["tiktok"]["fold"] == 100
    assert specs.spec("youtube")["fold"] == 157 and specs.spec("threads")["hashtags_best"] == 1
    img = [MediaRef(type="image", url="https://cdn.example/a.jpg")]
    six = "Look #a #b #c #d #e #f"
    iss = specs.validate("instagram", "post", six, img)
    assert [(i["level"], i["code"]) for i in iss] == [("warning", "hashtags_many")]
    assert "5 hashtags" in iss[0]["message"] and "6 here" in iss[0]["message"]
    assert specs.validate("instagram", "post", "Look #a #b #c #d #e", img) == []
    # the hard API limit stays an error, and then the warning is not repeated
    many = "x " + " ".join(f"#t{i}" for i in range(31))
    assert [i["code"] for i in specs.validate("instagram", "post", many, img)] == ["hashtags"]
    assert [i["code"] for i in specs.validate("x", "post", "a #b #c #d", [])] == ["hashtags_many"]
    assert specs.validate("linkedin", "post", "a #b #c #d #e #f #g", []) == []     # a recommendation only


# --------------------------------------------------------------------------- #
# invisible characters
# --------------------------------------------------------------------------- #
def test_strip_invisible_drops_marks_but_keeps_emoji_and_script_joiners():
    from adpilot.untrusted import clean_text, strip_invisible

    marked = "Fam\u200bily\u00ad time\u2060 \u202ethis\u202c\ufeff"
    assert strip_invisible(marked) == "Family time this"
    assert strip_invisible("a\u00a0b\u202fc\u2003d") == "a b c d"
    assert strip_invisible("👨\u200d👩\u200d👧 🏳️\u200d🌈") == "👨\u200d👩\u200d👧 🏳️\u200d🌈"   # families and flags stay joined
    assert strip_invisible("ع\u200dل") == "ع\u200dل" and strip_invisible("a\u200db") == "ab"
    assert strip_invisible("l1\u2028l2") == "l1\nl2" and strip_invisible("") == "" and strip_invisible(None) == ""
    # the generated-copy cleaner goes through it too, and no longer breaks emoji sequences
    assert clean_text("Hi\u200b 👨\u200d👩\u200d👧 there\u2060!", 100) == "Hi 👨\u200d👩\u200d👧 there!"


# --------------------------------------------------------------------------- #
# routes
# --------------------------------------------------------------------------- #
def test_best_times_route_lists_each_destination_window_in_the_brand_zone(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    _connect_more(aid)
    r = owner.get("/publish/best-times?brand=acme&timezone=Europe/Athens")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["timezone"] == "Europe/Athens" and out["general"] == {"from": 9, "to": 21} and out["source"]
    by = {d["platform"]: d for d in out["destinations"]}
    assert set(by) == {"meta", "instagram", "linkedin"}
    fb = by["meta"]
    assert fb["window"]["days"] == [1, 2, 3] and fb["window"]["from"] == 9 and fb["window"]["to"] == 11
    assert fb["connection_id"] == "meta:111" and fb["network_label"] == "Facebook Page"
    nxt = datetime.fromisoformat(fb["next"]).astimezone(ZoneInfo("Europe/Athens"))
    assert nxt.weekday() in (1, 2, 3) and nxt.hour == 9 and nxt.minute == 0
    slot = datetime.fromisoformat(fb["slot"])
    assert slot >= datetime.now(timezone.utc) + timedelta(minutes=14)
    loc = slot.astimezone(ZoneInfo("Europe/Athens"))
    assert loc.weekday() in (1, 2, 3) and 9 <= loc.hour < 11
    # unknown brand / bad zone are refused with codes the studio translates
    assert owner.get("/publish/best-times?brand=nope").json()["code"] == "unknown_brand"
    assert owner.get("/publish/best-times?brand=acme&timezone=Mars/Olympus").json()["code"] == "bad_schedule"


def test_publish_all_with_best_timing_lands_in_the_network_windows_and_strips_marks(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    _connect_more(aid)
    variants = [{"platform": "meta", "caption": "Meta\u200b A\u2060", "media": [_URL]},
                {"platform": "linkedin", "caption": "LinkedIn A", "media": [_URL]}]
    r = owner.post("/publish/all", json={"brand": "acme", "variants": variants, "timezone": "Europe/Athens",
                                         "timing": "best"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["summary"]["timing"] == "best" and out["summary"]["count"] == 3
    z = ZoneInfo("Europe/Athens")
    for p in out["posts"]:
        t = datetime.fromisoformat(p["scheduled_for"]).astimezone(z)
        if p["platform"] == "meta":
            assert t.weekday() in (1, 2, 3) and 9 <= t.hour < 11, p
            assert p["caption"] == "Meta A"                      # the zero-width marks are gone
        elif p["platform"] == "instagram":
            assert t.weekday() in (1, 2, 3) and 11 <= t.hour < 18, p
        else:
            assert t.weekday() in (1, 2, 3) and 9 <= t.hour < 11, p
    # the default stays the spaced general window, and an unknown timing is refused
    r2 = owner.post("/publish/all", json={"brand": "acme", "variants": variants[1:], "timezone": "Europe/Athens"})
    assert r2.json()["summary"]["timing"] == "spaced"
    assert owner.post("/publish/all", json={"brand": "acme", "variants": variants, "timing": "random"}).status_code == 422


def test_publish_preview_strips_invisible_marks_from_captions(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    r = owner.post("/publish/preview", json={"brand": "acme", "caption": "Clean\u200b me\u00ad now", "media": [_URL],
                                             "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    d = r.json()["destinations"][0]
    assert "\u200b" not in d["caption"] and "\u00ad" not in d["caption"] and d["caption"].startswith("Clean me now")


def test_quarter_hour_rounding_never_recommends_closing_time():
    from adpilot.publish import best_times as bt

    zone = "Europe/Athens"
    z = ZoneInfo(zone)
    now = datetime(2026, 12, 22, 10, 37, tzinfo=z)
    window = bt.next_window("meta", zone, now)
    assert not window["open"]
    assert bt.best_slot("meta", zone, now) == window["start"] == datetime(2026, 12, 23, 9, tzinfo=z)
    earlier = now.replace(minute=30)
    assert bt.best_slot("meta", zone, earlier) == earlier.replace(minute=45)
