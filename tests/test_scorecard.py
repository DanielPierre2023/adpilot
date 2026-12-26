"""The social media scorecard: benchmarks and grading (``score/scorecard.py``), the
insights readers (``publish/insights.py``, against fake networks: nothing is called for
real) and ``GET /publish/scorecard`` with its hour-long cache and manual figures."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.graph_fake import FakeGraph
from tests.networks_fake import FakeNet
from tests.test_agency_portal import _brand, env  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def _ago(days: float, reference: datetime = NOW) -> str:
    return (reference - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S+0000")


# --------------------------------------------------------------------------- #
# The engine (pure)
# --------------------------------------------------------------------------- #
def test_engagement_points_follow_the_benchmark_ladder():
    from adpilot.score import scorecard as s

    b = s.BENCH["instagram"]                       # avg 0.45, strong 1, excellent 3
    assert s.engagement_points(0, b) == 0
    assert s.engagement_points(0.45, b) == 50
    assert s.engagement_points(1.0, b) == 80
    assert s.engagement_points(3.0, b) == 100
    assert s.engagement_points(9.0, b) == 100
    assert round(s.engagement_points(0.225, b)) == 25
    assert s.tier_for(3.1, b) == "excellent" and s.tier_for(1.2, b) == "strong"
    assert s.tier_for(0.4, b) == "around" and s.tier_for(0.2, b) == "below"


def test_cadence_spread_size_and_letters():
    from adpilot.score import scorecard as s

    assert s.cadence_points(0, (3, 5)) == 0
    assert round(s.cadence_points(1.5, (3, 5))) == 50
    assert s.cadence_points(3, (3, 5)) == 100 and s.cadence_points(10, (3, 5)) == 100
    assert s.cadence_points(20, (3, 5)) == 80          # far above the range: at most -20
    assert s.spread_points(1, 1.0) == 50
    assert s.spread_points(2, 0.9) == 55               # one network holds 85 %+
    assert s.spread_points(3, 0.5) == 75
    assert [s.size_tier(f) for f in (0, 999, 1000, 10000, 50000, 500000, 1000000)] == \
        ["starting", "starting", "nano", "micro", "macro", "mega", "celebrity"]
    assert [s.letter(v) for v in (85, 70, 55, 40, 39)] == ["A", "B", "C", "D", "F"]
    assert s.bench_for("facebook") is s.BENCH["meta"] and s.bench_for("google") is s.BENCH["youtube"]
    assert s.bench_for("reddit") is None


def test_score_card_weights_engagement_by_followers_and_names_the_lever():
    from adpilot.score import scorecard as s

    card = s.score_card([
        {"platform": "instagram", "followers": 12000, "interactions_per_post": 60, "posts_per_week": 2},
        {"platform": "meta", "followers": 3000, "interactions_per_post": 3, "posts_per_week": 6},
        {"platform": "reddit", "followers": 500},                       # no benchmark: listed nowhere
        {"platform": "tiktok", "followers": 0, "interactions_per_post": 10},   # no audience: not scored
    ])
    ig, fb = card["networks"]
    assert ig["rate"] == 0.5 and ig["tier"] == "around" and ig["engagement_points"] == 53
    assert ig["cadence_points"] == 67 and ig["score"] == 58 and ig["grade"] == "C"
    assert ig["targets"] == {"unit": "interactions", "average": 54.0, "strong": 120.0, "excellent": 360.0}
    assert fb["rate"] == 0.1 and fb["tier"] == "below" and fb["cadence_points"] == 100
    assert card["engagement"] == 49 and card["cadence"] == 84 and card["spread"] == 65
    assert card["score"] == 62 and card["grade"] == "C" and card["based_on"] == "engagement_cadence_spread"
    assert card["lever"] == {"kind": "post_more", "platform": "instagram", "per_week": 2.0, "low": 3, "high": 5}
    assert card["active"] == 2 and card["total_followers"] == 15000
    # a views-based network divides by views per post, not followers
    tk = s.score_platform("tiktok", followers=2000, interactions_per_post=77, denominator_per_post=1000)
    assert tk["rate"] == 7.7 and tk["tier"] == "strong" and tk["targets"]["unit"] == "rate"
    # with cadence only, the card scores cadence and spread
    only = s.score_card([{"platform": "linkedin", "followers": 800, "posts_per_week": 1}])
    assert only["based_on"] == "cadence_spread" and only["engagement"] is None and only["score"] is not None
    assert s.score_card([])["lever"] == {"kind": "need_followers"} and s.score_card([])["score"] is None
    assert all({"source", "cadence_source", "avg", "strong", "excellent"} <= set(v) for v in s.public_benchmarks().values())


# --------------------------------------------------------------------------- #
# The readers (fake networks)
# --------------------------------------------------------------------------- #
def test_summarize_counts_28_days_for_cadence_and_the_sample_for_the_rate():
    from adpilot.publish import insights as i

    posts = [{"at": _ago(d), "interactions": 10 + d, "denominator": 1000} for d in (1, 5, 9, 30, 80, 100)]
    out = i.summarize(posts, NOW)
    assert out["posts_28d"] == 3 and out["posts_per_week"] == 0.75
    assert out["sample"] == 5                         # the 100-day-old post is outside the sample
    assert out["interactions_per_post"] == 35.0 and out["interactions_28d"] == 45.0
    assert out["denominator_per_post"] == 1000.0
    assert i.summarize([{"at": _ago(2)}], NOW)["interactions_per_post"] is None


def test_meta_page_and_instagram_readers(monkeypatch):
    from adpilot.publish import insights as i

    fake = FakeGraph(monkeypatch)
    fake.on("GET", "111", {"followers_count": 5200, "fan_count": 5000, "name": "Mouflon"})
    fake.on("GET", "111/posts", {"data": [
        {"created_time": _ago(2), "shares": {"count": 3}, "reactions": {"summary": {"total_count": 20}},
         "comments": {"summary": {"total_count": 4}}},
        {"created_time": _ago(10), "reactions": {"summary": {"total_count": 10}}, "comments": {"summary": {"total_count": 1}}},
        {"created_time": _ago(40), "reactions": {"summary": {"total_count": 2}}},
    ]})
    r = i.read({"platform": "meta", "token": "PT", "target": "111", "name": "Page"}, "acct", now=NOW)
    assert r["available"] and r["followers"] == 5200 and r["name"] == "Mouflon"
    assert r["posts_28d"] == 2 and r["posts_per_week"] == 0.5 and r["interactions_per_post"] == 13.33
    assert r["interactions_28d"] == 38.0
    assert all("access_token" in d for (_m, _p, d) in fake.calls)       # the Page token is used
    assert "fields" in fake.sent("GET", "111/posts")[0]

    fake.on("GET", "1784", {"followers_count": 900, "username": "mouflon.top"})
    fake.on("GET", "1784/media", {"data": [{"like_count": 50, "comments_count": 5, "timestamp": _ago(1)},
                                           {"like_count": 30, "comments_count": 0, "timestamp": _ago(3)}]})
    r = i.read({"platform": "instagram", "token": "PT", "target": "1784"}, "acct", now=NOW)
    assert r["available"] and r["followers"] == 900 and r["name"] == "mouflon.top"
    assert r["interactions_per_post"] == 42.5 and r["posts_28d"] == 2


def test_meta_reader_retries_without_comments_when_that_field_is_refused(monkeypatch):
    from adpilot.publish import insights as i

    fake = FakeGraph(monkeypatch)
    fake.on("GET", "111", {"followers_count": 10})
    fake.on("GET", "111/posts", [
        (400, {"error": {"message": "(#10) permission", "code": 10}}),
        {"data": [{"created_time": _ago(1), "reactions": {"summary": {"total_count": 7}}}]},
    ])
    r = i.read({"platform": "meta", "token": "PT", "target": "111"}, "acct", now=NOW)
    assert r["available"] and r["interactions_per_post"] == 7.0
    assert len(fake.sent("GET", "111/posts")) == 2


def test_reader_never_raises_and_names_a_missing_permission(monkeypatch):
    from adpilot.publish import insights as i

    fake = FakeGraph(monkeypatch)
    fake.on("GET", "111", (400, {"error": {"message": "(#200) Requires pages_read_engagement", "code": 200}}))
    r = i.read({"platform": "meta", "token": "PT", "target": "111"}, "acct", now=NOW)
    assert r["available"] is False and r["reason"] == "permission"
    assert i.read({"platform": "reddit", "token": "T"}, "acct")["reason"] == "no_insights"
    assert i.read({"platform": "meta", "target": "1"}, "acct")["reason"] == "no_token"


def test_youtube_reader_walks_channel_uploads_and_video_statistics(monkeypatch):
    from adpilot.publish import insights as i
    from adpilot.publish.networks import _common

    fake = FakeNet()
    fake.on("GET", "https://www.googleapis.com/youtube/v3/channels", json={"items": [{
        "snippet": {"title": "Mouflon TV"}, "statistics": {"subscriberCount": "1500"},
        "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
    fake.on("GET", "https://www.googleapis.com/youtube/v3/playlistItems", json={"items": [
        {"contentDetails": {"videoId": "a", "videoPublishedAt": _ago(3).replace("+0000", "Z")}},
        {"contentDetails": {"videoId": "b", "videoPublishedAt": _ago(20).replace("+0000", "Z")}}]})
    fake.on("GET", "https://www.googleapis.com/youtube/v3/videos", json={"items": [
        {"id": "a", "statistics": {"viewCount": "1000", "likeCount": "40", "commentCount": "5"}},
        {"id": "b", "statistics": {"viewCount": "500", "likeCount": "10", "commentCount": "0"}}]})
    _common.set_transport(fake.transport())
    try:
        r = i.read({"platform": "youtube", "token": "GT", "target": "UC1", "name": "yt"}, "acct", now=NOW)
    finally:
        _common.set_transport(None)
    assert r["available"] and r["followers"] == 1500 and r["name"] == "Mouflon TV"
    assert r["posts_28d"] == 2 and r["interactions_per_post"] == 27.5 and r["denominator_per_post"] == 750.0
    assert fake.find("GET", "https://www.googleapis.com/youtube/v3/videos")[0].params["id"] == "a,b"
    assert fake.calls[0].headers["authorization"] == "Bearer GT"


def test_tiktok_without_the_stats_scope_reports_the_permission(monkeypatch):
    from adpilot.publish import insights as i
    from adpilot.publish.networks import _common

    fake = FakeNet()
    fake.on("GET", "https://open.tiktokapis.com/v2/user/info/", status=401,
            json={"error": {"code": "scope_not_authorized", "message": "scope"}})
    _common.set_transport(fake.transport())
    try:
        r = i.read({"platform": "tiktok", "token": "TT", "target": "open1"}, "acct", now=NOW)
    finally:
        _common.set_transport(None)
    assert r["available"] is False and r["reason"] == "permission"
    assert r["missing_permission"] == "user.info.stats, video.list"


# --------------------------------------------------------------------------- #
# The route
# --------------------------------------------------------------------------- #
def test_scorecard_route_reads_once_an_hour_and_merges_manual_figures(env, monkeypatch):
    app, admin, owner, aid = env
    # The route uses the live UTC clock. Keep all six fixtures in its rolling 28-day window.
    monkeypatch.setitem(globals(), "NOW", datetime.now(timezone.utc))
    _brand(owner, "acme")
    from adpilot.publish import connections

    connections.save_connection({"platform": "instagram", "token": "PT", "target": "1784", "name": "@acme",
                                 "kind": "ig_business", "parent": "meta:111"}, aid)
    connections.save_connection({"platform": "tiktok", "token": "TT", "target": "open1", "name": "acme tt"}, aid)
    connections.invalidate()
    # The HTTP route uses the live clock. Keep all six sample posts in its 28-day window.
    reference = datetime.now(timezone.utc)
    fake = FakeGraph(monkeypatch)
    fake.on("GET", "111", {"followers_count": 5000, "name": "Acme"})
    fake.on("GET", "111/posts", {"data": [{"created_time": _ago(d, reference), "reactions": {"summary": {"total_count": 10}},
                                           "comments": {"summary": {"total_count": 2}}} for d in (1, 4, 8, 12, 16, 20)]})
    fake.on("GET", "1784", {"followers_count": 20000, "username": "acme"})
    fake.on("GET", "1784/media", {"data": [{"like_count": 150, "comments_count": 10, "timestamp": _ago(d, reference)} for d in (2, 9)]})
    from adpilot.publish import insights as _ins

    monkeypatch.setattr(_ins, "_tiktok", lambda c, conn, now: _ins._blank("tiktok", reason="permission",
                                                                            missing_permission="user.info.stats, video.list"))
    from adpilot.publish.networks import _common
    _common.set_transport(FakeNet().transport())           # TikTok must not be called for real either
    try:
        r = owner.get("/publish/scorecard?brand=acme")
    finally:
        _common.set_transport(None)
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["brand"] == "acme" and card["grade"] and card["active"] == 2
    by = {n["platform"]: n for n in card["networks"]}
    fb, ig = by["meta"], by["instagram"]
    assert fb["followers"] == 5000 and fb["posts_per_week"] == 1.5 and fb["rate"] == 0.24 and fb["tier"] == "around"
    assert ig["followers"] == 20000 and ig["rate"] == 0.8 and ig["source"] == "api" and ig["available"]
    assert card["unscored"][0]["platform"] == "tiktok" and card["unscored"][0]["reason"] == "permission"
    assert card["unscored"][0]["missing_permission"] == "user.info.stats, video.list"
    assert "benchmarks" in card and card["benchmarks"]["meta"]["avg"] == 0.15
    assert card["lever"]["kind"] == "post_more" and card["lever"]["platform"] == "instagram"   # 0.5 of 3 a week
    n_calls = len(fake.calls)
    owner.get("/publish/scorecard?brand=acme")
    assert len(fake.calls) == n_calls                      # the second read comes from the cache
    owner.get("/publish/scorecard?brand=acme&refresh=true")
    assert len(fake.calls) > n_calls

    # the TikTok figures typed by hand score it; followers from the API win over manual ones
    r = owner.put("/publish/scorecard/manual", json={"brand": "acme", "connection_id": "tiktok:open1",
                                                     "followers": 3000, "posts_28d": 8,
                                                     "interactions_per_post": 70, "denominator_per_post": 1000})
    assert r.status_code == 200 and r.json()["manual"]["followers"] == 3000
    card = owner.get("/publish/scorecard?brand=acme").json()
    tk = {n["platform"]: n for n in card["networks"]}["tiktok"]
    assert tk["source"] == "manual" and tk["followers"] == 3000 and tk["rate"] == 7.0 and tk["tier"] == "strong"
    assert tk["posts_per_week"] == 2.0 and tk["manual"]["posts_28d"] == 8 and card["active"] == 3
    r = owner.put("/publish/scorecard/manual", json={"brand": "acme", "connection_id": "tiktok:open1"})
    assert r.json()["cleared"] is True
    assert {n["platform"] for n in owner.get("/publish/scorecard?brand=acme").json()["networks"]} == {"meta", "instagram"}

    # guards
    assert owner.get("/publish/scorecard?brand=nope").status_code == 404
    assert owner.put("/publish/scorecard/manual", json={"brand": "acme", "connection_id": "x:1", "followers": 1}).status_code == 404
    assert owner.get("/publish/scorecard?brand=acme").json()["networks"][0]["bench"]["source"].startswith("Socialinsider")
    for n in card["networks"] + card["unscored"]:
        assert "token" not in n and "PT" not in str(n)
