"""Campaign OS: the marketing team that plans unasked. Benchmarks carry sources; the
offline pipeline keeps the cadence, split and hook rotation invariants; the routes run
the team as a job, store the plan per tenant and adopt it into the Calendar."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from adpilot.campaign_os import benchmarks as B
from adpilot.campaign_os import team
from adpilot.models import BrandProfile


def _brand(**kw):
    base = dict(slug="acme", name="Acme Bikes", url="https://acme.example", languages=["en"], currency="EUR",
                value_props=["lifetime frame warranty", "assembled in Cluj"], products=["City e-bike", "Cargo trike"],
                tone=["warm", "direct"],
                site_intel={"positioning": "The e-bike built to be repaired, not replaced.",
                            "audience_profiles": [{"segment": "City commuters", "pain": "bikes that die after two winters",
                                                   "desire": "one bike for ten years"}],
                            "proof_points": ["7-year warranty", "4.8/5 from 1,200 riders"],
                            "objections": ["Too expensive upfront"], "competitors_mentioned": ["VanMoof"]})
    base.update(kw)
    return BrandProfile(**base)


# --------------------------------------------------------------------------- #
# benchmarks
# --------------------------------------------------------------------------- #
def test_every_benchmark_has_a_source_and_a_date():
    rows = B.all_sources()
    assert len(rows) >= 30
    assert all(r["text"] and r["source"] and r["date"] for r in rows)
    for p, c in B.CADENCE.items():
        assert c["min"] <= c["target"] <= c["max"] and p in B.WINDOWS and p in B.FORMAT_MIX
        assert abs(sum(sh for _, sh in B.FORMAT_MIX[p]) - 1.0) < 1e-6
    assert sum(s for _, s in B.PILLAR_SHARES) == 100


def test_split_and_creator_stage_follow_the_rules():
    assert B.split_for("b2b_services") == (50, 50)
    assert B.split_for("education") == (80, 20) and B.split_for("lifestyle") == (80, 20)
    assert B.split_for("general") == (60, 40) and B.split_for("media") == (60, 40)
    assert B.creator_stage(0)["key"] == "start" and B.creator_stage(999)["posts_per_week"] == 7
    assert B.creator_stage(5_000)["key"] == "systematise" and B.creator_stage(50_000)["key"] == "compound"
    assert B.creator_stage(10_000_000)["key"] == "scale"
    spec = B.specs_for("tiktok")
    assert spec["video_seconds"] == [15, 30] and spec["hashtags_max"] == 5 and spec["hook_seconds"] == 3
    assert B.specs_for("reddit")["video_seconds"] is None


# --------------------------------------------------------------------------- #
# the offline pipeline
# --------------------------------------------------------------------------- #
def _weekly(slots, platform, start):
    counts = {}
    for s in slots:
        if s["platform"] != platform:
            continue
        w = (date.fromisoformat(s["date"]) - start).days // 7
        counts[w] = counts.get(w, 0) + 1
    return counts


def test_offline_plan_keeps_cadence_windows_rotation_and_arc():
    start = date(2027, 3, 1)                                                     # a Monday
    plan = team.build(_brand(), {"intent": "company"}, account_id=None, objective="sales", start=start,
                      platforms=["meta", "linkedin"], language="en")
    assert [s["status"] for s in plan["steps"]] == ["done"] * len(team.STEPS)
    assert [s["key"] for s in plan["steps"]] == [k for k, _ in team.STEPS]
    assert plan["source"] == "offline" and plan["research"]["split"] == {"brand": 60, "activation": 40}
    assert "VanMoof" in plan["research"]["competitors"] and len(plan["research"]["entry_points"]) >= 3
    cal = plan["calendar"]
    slots = cal["slots"]
    assert cal["start"] == "2027-03-01" and cal["end"] == "2027-03-30" and cal["platforms"] == ["meta", "linkedin"]
    assert all("2027-03-01" <= s["date"] <= "2027-03-30" for s in slots)
    # full weeks: never under the floor, at the benchmark target
    for p in ("meta", "linkedin"):
        weekly = _weekly(slots, p, start)
        assert all(weekly[w] >= B.MIN_POSTS_PER_WEEK for w in range(4)), weekly
        assert weekly[0] == B.CADENCE[p]["target"]
    # the network's best weekdays come first
    meta_days = {date.fromisoformat(s["date"]).weekday() for s in slots if s["platform"] == "meta"}
    assert {1, 2} <= meta_days
    # formats follow the mix, pillars rotate by share, hook archetypes rotate
    assert {s["format"] for s in slots if s["platform"] == "meta"} == {"video", "carousel", "image"}
    assert set(B.HOOK_ARCHETYPES) <= {s["archetype"] for s in slots}
    pillars = [s["pillar"] for s in slots]
    assert pillars.count("show") > pillars.count("offer") and "proof" in pillars
    assert sum(r["share"] for r in plan["pillars"]["pillars"]) == 100
    # the month has an arc and the slots carry themes, hooks and ids
    arcs = [s["arc"] for s in slots]
    assert arcs[0] == "announce" and arcs[-1] == "payoff" and "escalate" in arcs
    assert all(s["theme"] and s["hook"] and s["sid"] == f"s{i + 1}" for i, s in enumerate(slots))
    # offline hooks follow the slot's archetype instead of repeating one line
    assert all(s["hook"].startswith("What you get:") for s in slots if s["archetype"] == "value_promise")
    assert all(s["hook"].startswith("We set out") for s in slots if s["archetype"] == "statement_of_intent")
    assert all(s["hook"].endswith("?") or "?" in s["hook"] for s in slots if s["archetype"] == "question")
    assert len({s["hook"] for s in slots}) >= 3
    # every step quotes its sources
    for key in ("research", "positioning", "idea", "pillars", "calendar", "specs", "publishing", "measurement", "refresh"):
        assert plan[key]["why"] and all(w["source"] for w in plan[key]["why"]), key
    ideas = plan["idea"]["ideas"]
    assert sum(1 for i in ideas if i["keep"]) == 2 and sum(1 for i in ideas if i["pilot"]) == 1
    assert ideas == sorted(ideas, key=lambda i: -i["score"])
    assert plan["positioning"]["promise"].startswith("The e-bike built")
    assert plan["publishing"]["not_connected"] == ["meta", "linkedin"]


def test_creator_intent_posts_daily_on_the_primary_network_and_quotes_the_stage():
    start = date(2027, 3, 1)
    profile = {"intent": "creator", "primary_platform": "tiktok", "followers": {"tiktok": 400}}
    plan = team.build(_brand(), profile, account_id=None, objective="engagement", start=start,
                      platforms=["tiktok", "meta"], language="en")
    cal = plan["calendar"]
    assert cal["stage"]["key"] == "start" and cal["per_week"]["tiktok"] == 7
    assert _weekly(cal["slots"], "tiktok", start)[0] == 7
    assert any("daily" in w["text"] for w in cal["why"])
    assert plan["pillars"]["pillars"][0]["description"]            # creator pillar text
    assert len(cal["slots"]) <= team.MAX_SLOTS


def test_x_posts_more_than_once_a_day_inside_its_window():
    plan = team.build(_brand(), {"intent": "company"}, account_id=None, objective="awareness", start=date(2027, 3, 1),
                      platforms=["x"], language="en")
    slots = plan["calendar"]["slots"]
    assert len(slots) == team.MAX_SLOTS                                             # thinned from 14 a week
    by_day = {}
    for s in slots:
        by_day.setdefault(s["date"], []).append(s["time"])
    assert any(len(v) > 1 for v in by_day.values())
    assert all(12 <= int(t[:2]) <= 18 for v in by_day.values() for t in v)


def test_edit_drops_and_changes_items_and_adopt_writes_the_calendar(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import planner

    plan = team.build(_brand(), {"intent": "company"}, account_id="acct_x", objective="sales", start=date(2027, 3, 1),
                      platforms=["meta"], language="en")
    plan["status"] = "ready"
    plan = team.save("acct_x", plan)
    n = len(plan["calendar"]["slots"])
    first_idea = plan["idea"]["ideas"][0]["title"]
    team.edit(plan, {"drop_slots": ["s1"], "slots": {"s2": {"theme": "New theme", "status": "skipped"}, "s999": {"theme": "x"}},
                     "drop_ideas": [first_idea], "positioning": {"promise": "A better promise"},
                     "drop_pillars": ["culture"]})
    assert len(plan["calendar"]["slots"]) == n - 1 and team.find_slot(plan, "s1") is None
    assert team.find_slot(plan, "s2")["theme"] == "New theme" and team.find_slot(plan, "s2")["status"] == "skipped"
    assert first_idea not in [i["title"] for i in plan["idea"]["ideas"]]
    assert plan["positioning"]["promise"] == "A better promise" and plan["edited"] is True
    assert "culture" not in [r["key"] for r in plan["pillars"]["pillars"]]
    saved = team.adopt("acct_x", plan)
    assert saved["id"].startswith("pl_") and plan["planner_id"] == saved["id"]
    assert len(saved["slots"]) == n - 2                                             # dropped + skipped
    assert saved["team_plan"] == plan["id"] and saved["slots"][0]["pillar"] in ("show", "proof", "community", "offer")
    rows = planner.slots_between("acct_x", date(2027, 3, 1), date(2027, 3, 30))
    assert len(rows) == n - 2 and all(r["theme"] for r in rows)
    assert planner.get(saved["id"], "acct_other") is None                           # tenant-scoped
    again = team.adopt("acct_x", plan)                                              # idempotent per plan
    assert again["id"] == saved["id"]
    assert planner.list_for("acct_x") and len(planner.list_for("acct_x")) == 1


# --------------------------------------------------------------------------- #
# routes + the job
# --------------------------------------------------------------------------- #
@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "none")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.providers import llm as llm_mod

    users.invalidate()
    accounts.invalidate()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: None)
    import importlib

    app_mod = importlib.import_module("adpilot.api.app")
    app = app_mod.app
    a, b = TestClient(app), TestClient(app)
    assert a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"}).status_code == 200
    assert b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"}).status_code == 200
    assert a.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example",
                                   "languages": ["de"], "products": ["Rad", "Lastenrad"]}).status_code == 200
    assert b.post("/brands", json={"slug": "globex", "name": "Globex"}).status_code == 200
    return {"a": a, "b": b}


def _drain(max_ticks=20):
    from adpilot import jobs

    for _ in range(max_ticks):
        if not jobs.run_pending():
            break


def test_profile_run_job_plan_and_adopt_end_to_end(env):
    a, b = env["a"], env["b"]
    assert a.get("/team/profile").json()["intent"] is None
    r = a.put("/team/profile", json={"intent": "creator", "primary_platform": "tiktok", "followers": {"tiktok": 1200, "bogus": 5},
                                      "goal": "10k followers by summer"})
    assert r.status_code == 200 and r.json()["intent"] == "creator" and r.json()["followers"] == {"tiktok": 1200}
    assert a.put("/team/profile", json={"intent": "boss"}).status_code == 422
    start = (date.today() + timedelta(days=3)).isoformat()
    r = a.post("/team/run", json={"brand": "acme", "objective": "engagement", "platforms": ["tiktok", "meta"], "start": start})
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["id"].startswith("tp_") and rec["status"] == "queued" and rec["job_id"] and "accountId" not in rec
    assert a.post("/team/run", json={"brand": "globex"}).status_code == 404                  # not a's brand
    assert a.post("/team/run", json={"brand": "acme", "start": "2020-01-01"}).status_code == 422
    assert a.patch(f"/team/plans/{rec['id']}", json={"drop_slots": ["s1"]}).status_code == 409   # still working
    _drain()
    j = a.get(f"/jobs/{rec['job_id']}").json()
    assert j["status"] == "succeeded", j
    p = a.get(f"/team/plans/{rec['id']}").json()
    assert p["status"] == "ready" and p["intent"] == "creator" and p["language"] == "de"
    assert p["calendar"]["start"] == start and p["calendar"]["per_week"]["tiktok"] == 5         # systematise stage
    assert all(s["status"] == "done" for s in p["steps"]) and p["source"] == "offline"
    assert "Rad" in " ".join(s["theme"] for s in p["calendar"]["slots"])
    lst = a.get("/team/plans?brand=acme").json()["plans"]
    assert lst[0]["id"] == rec["id"] and lst[0]["done"] == len(team.STEPS) and lst[0]["slots"] == len(p["calendar"]["slots"])
    # edit, then adopt into the Calendar
    r = a.patch(f"/team/plans/{rec['id']}", json={"drop_slots": ["s1"], "slots": {"s2": {"hook": "Neu"}},
                                                  "positioning": {"promise": "Versprechen"}})
    assert r.status_code == 200 and r.json()["positioning"]["promise"] == "Versprechen"
    assert team.find_slot(r.json(), "s2")["hook"] == "Neu" and team.find_slot(r.json(), "s1") is None
    r = a.post(f"/team/plans/{rec['id']}/adopt")
    assert r.status_code == 200, r.text
    assert r.json()["planner_id"].startswith("pl_") and r.json()["slots"] == len(p["calendar"]["slots"]) - 1
    assert a.get(f"/team/plans/{rec['id']}").json()["planner_id"] == r.json()["planner_id"]
    cal = a.get(f"/campaign-plans/slots?start={start}&end={p['calendar']['end']}").json()
    assert len(cal["slots"]) == len(p["calendar"]["slots"]) - 1
    # tenant isolation
    assert b.get(f"/team/plans/{rec['id']}").status_code == 404
    assert b.get("/team/plans").json()["plans"] == []
    assert b.patch(f"/team/plans/{rec['id']}", json={}).status_code == 404
    assert b.post(f"/team/plans/{rec['id']}/adopt").status_code == 404
    assert b.delete(f"/team/plans/{rec['id']}").status_code == 404
    assert b.get(f"/jobs/{rec['job_id']}").status_code == 404
    assert a.delete(f"/team/plans/{rec['id']}").status_code == 200
    assert a.get(f"/team/plans/{rec['id']}").status_code == 404
    bm = a.get("/team/benchmarks").json()
    assert bm["cadence"]["meta"]["target"] == 4 and bm["sources"] and bm["checked"]
    low = (r.text + a.get("/team/benchmarks").text).lower()
    assert "adpilot_" not in low


def test_team_routes_need_a_signed_in_user(env):
    from adpilot.api.app import app

    anon = TestClient(app)
    for method, path in (("get", "/team/profile"), ("put", "/team/profile"), ("post", "/team/run"), ("get", "/team/plans"),
                         ("get", "/team/plans/tp_0123456789abcdef"), ("get", "/team/benchmarks")):
        r = getattr(anon, method)(path, json={}) if method in ("put", "post") else getattr(anon, method)(path)
        assert r.status_code in (401, 403), (path, r.status_code)
