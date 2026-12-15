"""The production team: an adopted plan's visuals built unasked. Routing per slot,
the honest estimate, the ``team.produce`` job (stills through the Create run, a video
slot through the video pipeline, a twin slot through Twin Studio), the critic round
with one rebuild, the budget stop, the review reel and the Calendar write-back.

Providers are faked (image provider ``none`` for stills; the video and twin fakes of
their own test modules)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from adpilot.campaign_os import production as pr
from adpilot.campaign_os import team
from tests.test_campaign_os import _brand
from tests.test_twin_studio import _ready_twin, tenv  # noqa: F401  (fixture)
from tests.test_video_pipeline import Clock, _drain as _vdrain, _job, env  # noqa: F401  (fixture)


# --------------------------------------------------------------------------- #
# routing and the estimate
# --------------------------------------------------------------------------- #
def _pplan(start=date(2027, 3, 1)):
    return {"id": "pl_0123456789abcdef", "brand": "acme", "objective": "sales", "language": "en", "start": start.isoformat(),
            "end": (start + timedelta(days=27)).isoformat(),
            "slots": [{"sid": "s1", "date": start.isoformat(), "platform": "meta", "format": "image", "status": "planned",
                       "theme": "Warranty", "hook": "Ten winters, one bike", "pillar": "proof"},
                      {"sid": "s2", "date": (start + timedelta(days=2)).isoformat(), "platform": "tiktok", "format": "video",
                       "status": "planned", "theme": "Repair day", "hook": "Watch us fix it in 4 minutes", "pillar": "show"},
                      {"sid": "s3", "date": (start + timedelta(days=9)).isoformat(), "platform": "meta", "format": "carousel",
                       "status": "planned", "theme": "Three riders", "hook": "Three commutes", "pillar": "community"},
                      {"sid": "s4", "date": (start + timedelta(days=10)).isoformat(), "platform": "meta", "format": "story",
                       "status": "skipped", "theme": "x", "hook": "y", "pillar": "offer"},
                      {"sid": "s5", "date": (start + timedelta(days=16)).isoformat(), "platform": "linkedin", "format": "video",
                       "status": "generated", "theme": "z", "hook": "w", "pillar": "culture"}]}


def test_routing_seconds_and_estimate_are_honest(monkeypatch):
    from adpilot import entitlements as ent

    twin = {"id": "tw_1", "status": "ready", "voice": {"status": "ready", "rung": "economy"}}
    assert pr.engine_for({"format": "image"}, twin) == "still" and pr.engine_for({"format": "carousel"}, None) == "still"
    assert pr.engine_for({"format": "video"}, None) == "video" and pr.engine_for({"format": "video"}, twin) == "twin"
    assert pr.engine_for({"format": "video"}, {"status": "ready", "voice": {"status": "none"}}) == "video"
    assert pr.video_seconds("tiktok") == 15 and pr.video_seconds("meta") == 30 and pr.video_seconds("reddit") == 15
    assert pr.twin_text({"hook": "Ten winters,  one bike", "theme": "Warranty"}) == "Ten winters, one bike Warranty"
    assert pr.week_of(_pplan(), {"date": "2027-03-10"}) == 2
    monkeypatch.setattr(ent, "available", lambda aid, **k: 40)
    monkeypatch.setattr(ent, "plan_of", lambda aid: "business")
    est = pr.estimate("acct_x", _pplan(), tier="draft")
    items = pr.plan_items(_pplan(), tier="draft", twin=None)
    assert [i["sid"] for i in items] == ["s1", "s2", "s3"] and [i["engine"] for i in items] == ["still", "video", "still"]
    assert [i["week"] for i in items] == [1, 1, 2]
    still = ent.credits_for("image", 1, quality="standard")
    draft = ent.credits_for("video", 1, quality="draft", duration_s=15)
    assert est["items"] == 3 and est["credits"] == 2 * still + draft and est["retry_reserve"] == 2 * still
    assert est["ceiling"] == est["credits"] + est["retry_reserve"] and est["by_engine"]["video"]["credits"] == draft
    assert est["balance"] == 40 and est["affordable"] is (40 >= est["credits"]) and est["weeks"] == [1, 2]
    assert est["video"] is True and est["unavailable"] == 0
    # a plan without video: the slot is listed, costs nothing, and the run will mark it
    monkeypatch.setattr(ent, "plan_of", lambda aid: "free")
    free = pr.estimate("acct_x", _pplan(), tier="draft")
    assert free["video"] is False and free["unavailable"] == 1 and free["credits"] == 2 * still
    monkeypatch.setattr(ent, "plan_of", lambda aid: "business")
    # standard footage costs more; a twin turns the video slot into avatar + speech
    assert pr.estimate("acct_x", _pplan(), tier="standard")["credits"] > est["credits"]
    tw = pr.estimate("acct_x", _pplan(), twin=twin)
    assert tw["twin_id"] == "tw_1" and tw["by_engine"]["twin"]["items"] == 1
    assert tw["by_engine"]["twin"]["credits"] == ent.credits_for("avatar", 1, quality="economy", duration_s=10) + 1
    # only week 2
    assert pr.estimate("acct_x", _pplan(), weeks=[2])["items"] == 1
    assert pr.estimate("acct_x", {"slots": [], "start": "2027-03-01"})["items"] == 0


# --------------------------------------------------------------------------- #
# routes + the job (stills through the Create run, provider ``none``)
# --------------------------------------------------------------------------- #
@pytest.fixture()
def penv(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "none")
    monkeypatch.setenv("ADPILOT_RATE_TEAM_PER_MIN", "1000")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, jobs, users
    from adpilot.providers import llm as llm_mod

    users.invalidate()
    accounts.invalidate()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: None)
    clock = Clock()
    monkeypatch.setattr(jobs, "_now", clock)
    from adpilot.api.app import app

    admin, a, b = TestClient(app), TestClient(app), TestClient(app)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    assert a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"}).status_code == 200
    aid = a.get("/auth/me").json()["accountId"]
    assert b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"}).status_code == 200
    assert a.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example",
                                   "languages": ["en"], "products": ["Bike", "Cargo trike"]}).status_code == 200
    return {"a": a, "b": b, "aid": aid, "clock": clock}


def _drain(penv, max_ticks=60):
    from adpilot import jobs

    for _ in range(max_ticks):
        penv["clock"].t += 30
        out = jobs.run_pending(limit=20)
        if out["ran"] == 0 and not jobs._due(penv["clock"].t + 3600, 1):
            return
    raise AssertionError("jobs did not finish")


def _adopted_plan(penv, platforms=("meta",), objective="sales"):
    """A ready team plan, adopted into the Calendar; returns (team plan, planner plan)."""
    from adpilot import planner

    a = penv["a"]
    start = (date.today() + timedelta(days=3)).isoformat()
    r = a.post("/team/run", json={"brand": "acme", "objective": objective, "platforms": list(platforms), "start": start})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    _drain(penv)
    assert a.get(f"/team/plans/{pid}").json()["status"] == "ready"
    r = a.post(f"/team/plans/{pid}/adopt")
    assert r.status_code == 200, r.text
    return a.get(f"/team/plans/{pid}").json(), planner.get(r.json()["planner_id"], penv["aid"])


def test_production_builds_stills_reviews_and_writes_the_calendar(penv, monkeypatch):
    from adpilot import planner

    a, b, aid = penv["a"], penv["b"], penv["aid"]
    # before adoption: no estimate, and a start is refused
    start = (date.today() + timedelta(days=3)).isoformat()
    r = a.post("/team/run", json={"brand": "acme", "objective": "sales", "platforms": ["meta"], "start": start})
    pid = r.json()["id"]
    assert a.post(f"/team/plans/{pid}/production", json={}).status_code == 409       # still planning
    _drain(penv)
    g = a.get(f"/team/plans/{pid}/production").json()
    assert g["adopted"] is False and g["estimate"] is None and g["production"] is None
    assert g["options"]["tiers"] == ["draft", "standard"] and g["options"]["twins"] == [] and g["options"]["video"] is False
    assert a.post(f"/team/plans/{pid}/production", json={}).status_code == 422
    r = a.post(f"/team/plans/{pid}/adopt")
    pplan = planner.get(r.json()["planner_id"], aid)
    # keep the run small: the first two stills and the first video of the plan
    kept = []
    for s in pplan["slots"]:
        if s["format"] != "video" and sum(1 for k in kept if k["format"] != "video") < 2:
            kept.append(s)
        elif s["format"] == "video" and not any(k["format"] == "video" for k in kept):
            kept.append(s)
        else:
            s["status"] = "skipped"
    planner.save(aid, pplan)
    assert len(kept) == 3
    g = a.get(f"/team/plans/{pid}/production").json()
    est = g["estimate"]
    assert g["adopted"] is True and est["items"] == 3 and est["by_engine"]["still"]["items"] == 2
    assert est["credits"] == 2 * est["per_item"]["still"] and est["unavailable"] == 1 and est["video"] is False
    # the critic: the first still scores weak once and is rebuilt; the rebuild is kept
    calls = {"n": 0}
    real_critic = pr._critic

    def critic(aid_, acct, rec, variant):
        calls["n"] += 1
        out = real_critic(aid_, acct, rec, variant)
        out["score"] = 20 if calls["n"] == 1 else 90
        out["issues"] = ["The hook is a label, not a promise."] if calls["n"] == 1 else []
        return out

    monkeypatch.setattr(pr, "_critic", critic)
    r = a.post(f"/team/plans/{pid}/production", json={"tier": "draft"})
    assert r.status_code == 202, r.text
    run = r.json()
    assert run["id"].startswith("pr_") and run["status"] == "queued" and run["job_id"] and len(run["items"]) == 3
    assert "accountId" not in r.text and "ADPILOT_" not in r.text
    assert a.post(f"/team/plans/{pid}/production", json={}).status_code == 409        # one run at a time
    assert a.get(f"/team/plans/{pid}").json()["production_id"] == run["id"]
    _drain(penv)
    j = a.get(f"/jobs/{run['job_id']}").json()
    assert j["status"] == "succeeded", j
    p = a.get(f"/team/plans/{pid}/production").json()["production"]
    assert p["status"] == "ready" and p["retries_left"] == 1 and calls["n"] == 3
    stills = [i for i in p["items"] if i["engine"] == "still"]
    video = [i for i in p["items"] if i["engine"] == "video"][0]
    assert [i["status"] for i in stills] == ["review", "review"]
    first, second = stills
    assert first["verdict"] == "rebuilt" and first["attempts"] == 2 and first["score"] == 90 and first["critic"] == []
    assert second["verdict"] == "kept" and second["attempts"] == 1 and second["score"] == 90
    for it in stills:
        assert len(it["creative_ids"]) == 1 and it["image_url"] and it["headline"] and it["grade"]
    # video is not in the free plan: an authored failure, no vendor name, no raw exception
    assert video["status"] == "failed" and video["note"] == pr.FAILED_NO_VIDEO and video["available"] is False
    assert p["totals"] == {"items": 3, "done": 2, "approved": 0, "failed": 1, "credits_est": p["totals"]["credits_est"],
                           "credits_used": 0}
    # the Calendar: produced slots are generated with the creative ids, the failed one stays planned
    pplan = planner.get(pplan["id"], aid)
    by = {s["sid"]: s for s in pplan["slots"]}
    for it in stills:
        assert by[it["sid"]]["status"] == "generated" and by[it["sid"]]["creative_ids"] == it["creative_ids"]
    assert by[video["sid"]]["status"] == "planned"
    # the reviewer's brief carried the critique to the rebuild
    from adpilot import brand_memory as bm
    from adpilot.store import get_store

    briefs = [x for x in get_store().list_records(bm.BRIEFS, aid, limit=200) if x.get("kind") == "production"]
    assert len(briefs) == 3 and any("rejected the first attempt" in (x.get("text") or "") for x in briefs)
    # review: approve one, approve the week, redo one (a new job tick), bad actions
    sid1, sid2 = first["sid"], second["sid"]
    r = a.post(f"/team/plans/{pid}/production/items/{sid1}", json={"action": "approve"})
    assert r.status_code == 200 and pr.find_item({"items": r.json()["items"]}, sid1)["status"] == "approved"
    assert a.post(f"/team/plans/{pid}/production/items/{sid1}", json={"action": "approve"}).status_code == 409
    assert a.post(f"/team/plans/{pid}/production/items/s999", json={"action": "approve"}).status_code == 404
    assert a.post(f"/team/plans/{pid}/production/items/{sid1}", json={"action": "burn"}).status_code == 422
    r = a.post(f"/team/plans/{pid}/production/approve", json={"week": 9})
    assert pr.find_item({"items": r.json()["items"]}, sid2)["status"] == "review"
    r = a.post(f"/team/plans/{pid}/production/approve", json={})
    assert pr.find_item({"items": r.json()["items"]}, sid2)["status"] == "approved" and r.json()["totals"]["approved"] == 2
    r = a.post(f"/team/plans/{pid}/production/items/{sid2}", json={"action": "redo"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "queued" and r.json()["job_id"] != run["job_id"]
    assert pr.find_item({"items": r.json()["items"]}, sid2)["status"] == "pending"
    _drain(penv)
    p = a.get(f"/team/plans/{pid}/production").json()["production"]
    assert p["status"] == "ready" and pr.find_item(p, sid2)["status"] == "review" and pr.find_item(p, sid2)["attempts"] == 2
    assert pr.find_item(p, sid1)["status"] == "approved"
    # tenant isolation
    for method, path in (("get", f"/team/plans/{pid}/production"), ("post", f"/team/plans/{pid}/production"),
                         ("post", f"/team/plans/{pid}/production/items/{sid1}"), ("post", f"/team/plans/{pid}/production/approve")):
        r = getattr(b, method)(path, json={"action": "approve"}) if method == "post" else b.get(path)
        assert r.status_code == 404, (path, r.status_code)
    assert b.get(f"/jobs/{run['job_id']}").status_code == 404
    assert pr.get(run["id"], "acct_other") is None


def test_production_stops_at_the_balance_and_marks_unfunded_items(penv, monkeypatch):
    from adpilot import entitlements as ent

    a = penv["a"]
    tp, pplan = _adopted_plan(penv)
    pid = tp["id"]
    # refused up front when the balance cannot cover the estimate (with real credit prices)
    monkeypatch.setattr(pr, "item_credits", lambda engine, slot, *, tier, twin: 3 if engine == "still" else 30)
    monkeypatch.setattr(ent, "available", lambda aid, **k: 2)
    r = a.post(f"/team/plans/{pid}/production", json={})
    assert r.status_code == 402 and r.headers.get("X-AdPilot-Code") == "production_budget"
    assert "credits" in r.json()["detail"] and "ADPILOT_" not in r.text
    assert a.get(f"/team/plans/{pid}/production").json()["estimate"]["affordable"] is False
    # enough for the run to start; the balance then drops mid-run -> remaining items wait unfunded
    monkeypatch.setattr(ent, "available", lambda aid, **k: 10_000)
    r = a.post(f"/team/plans/{pid}/production", json={"weeks": [1]})
    assert r.status_code == 202, r.text
    run = r.json()
    assert all(i["week"] == 1 for i in run["items"]) and len(run["items"]) >= 2
    monkeypatch.setattr(ent, "available", lambda aid, **k: 0)
    _drain(penv)
    p = a.get(f"/team/plans/{pid}/production").json()["production"]
    funded = [i for i in p["items"] if i["available"]]
    assert p["status"] == "ready" and funded and all(i["status"] == "unfunded" and i["note"] == pr.UNFUNDED for i in funded)
    assert all(i["status"] == "failed" for i in p["items"] if not i["available"])
    # a redo re-queues once there is money again
    monkeypatch.setattr(ent, "available", lambda aid, **k: None)
    sid = next(i["sid"] for i in p["items"] if i["engine"] == "still")
    r = a.post(f"/team/plans/{pid}/production/items/{sid}", json={"action": "redo"})
    assert r.status_code == 200 and r.json()["status"] == "queued"
    _drain(penv)
    p = a.get(f"/team/plans/{pid}/production").json()["production"]
    assert pr.find_item(p, sid)["status"] == "review"


def test_blocked_copy_fails_the_item_with_an_authored_note(penv, monkeypatch):
    a = penv["a"]
    tp, pplan = _adopted_plan(penv)
    pid = tp["id"]

    def blocked(aid, acct, rec, it, critique=""):
        return {"blocked": True, "credits_used": 0}

    monkeypatch.setattr(pr, "_build_still", blocked)
    r = a.post(f"/team/plans/{pid}/production", json={"weeks": [1]})
    assert r.status_code == 202, r.text
    _drain(penv)
    p = a.get(f"/team/plans/{pid}/production").json()["production"]
    stills = [i for i in p["items"] if i["engine"] == "still"]
    assert stills and all(i["status"] == "failed" and i["note"] == pr.FAILED_BLOCKED for i in stills)


def test_production_routes_need_a_signed_in_user(penv):
    from adpilot.api.app import app

    anon = TestClient(app)
    base = "/team/plans/tp_0123456789abcdef/production"
    for method, path in (("get", base), ("post", base), ("post", base + "/items/s1"), ("post", base + "/approve")):
        r = getattr(anon, method)(path, json={}) if method == "post" else anon.get(path)
        assert r.status_code in (401, 403), (path, r.status_code)


# --------------------------------------------------------------------------- #
# a video slot through the video pipeline; a twin slot through Twin Studio
# --------------------------------------------------------------------------- #
def _one_video_slot(venv_, twin=None, tier="draft"):
    """A ready, adopted team plan for the Demo brand with every slot but the first
    video skipped; starts the production and returns (team plan id, item sid)."""
    from adpilot import planner
    from adpilot.config import load_brands

    aid = venv_["aid"]
    brand = load_brands(account_id=aid)["demo"]
    plan = team.build(brand, {"intent": "company"}, account_id=aid, objective="awareness",
                      start=date.today() + timedelta(days=7), platforms=["meta"], language="en")
    plan["status"] = "ready"
    plan = team.save(aid, plan)
    pplan = team.adopt(aid, plan)
    team.save(aid, plan)
    keep = next(s for s in pplan["slots"] if s["format"] == "video")
    for s in pplan["slots"]:
        if s["sid"] != keep["sid"]:
            s["status"] = "skipped"
    planner.save(aid, pplan)
    c = venv_["cust"]
    body = {"tier": tier, "twin_id": twin["id"] if twin else None}
    r = c.post(f"/team/plans/{plan['id']}/production", json=body)
    assert r.status_code == 202, r.text
    return plan["id"], keep["sid"], r.json()


def test_video_slot_renders_a_directed_spot_and_bills_the_tier(env):
    from adpilot import planner

    c, aid, e = env["cust"], env["aid"], env["e"]
    before = e.available(aid)
    pid, sid, run = _one_video_slot(env)
    assert [i["engine"] for i in run["items"]] == ["video"] and run["items"][0]["credits_est"] == e.credits_for(
        "video", 2, quality="draft", duration_s=15)                                    # meta: 30 s -> two blocks
    _vdrain(env, max_ticks=80)
    assert _job(env, run["job_id"])["status"] == "succeeded"
    p = c.get(f"/team/plans/{pid}/production").json()["production"]
    it = p["items"][0]
    assert it["status"] == "review" and it["video_url"] and it["poster_url"] and it["credits_used"] > 0, it
    assert it["creative_ids"] == [it["creative_ids"][0]] and it["creative_ids"][0].startswith("v")
    assert e.available(aid) == before - it["credits_used"]
    assert c.get(it["video_url"]).status_code in (200, 206)
    slot = planner.find_slot(planner.get(p["planner_id"], aid), sid)
    assert slot["status"] == "generated" and slot["creative_ids"] == it["creative_ids"]
    assert env["fal"].submits()                                                    # the house chain rendered it
    assert env["other"].get(f"/team/plans/{pid}/production").status_code == 404


def test_twin_slot_casts_the_twin_and_renders_through_twin_studio(tenv):
    from adpilot import planner

    c, aid, e = tenv["cust"], tenv["aid"], tenv["e"]
    t, _ = _ready_twin(tenv)
    assert c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"}).status_code == 200
    # the options name the ready twin; an unready twin is refused
    other, _ = __import__("tests.test_twin_studio", fromlist=["_make_twin"])._make_twin(tenv, name="Nobody")
    before = e.available(aid)
    pid, sid, run = _one_video_slot(tenv, twin=c.get(f"/twins/{t['id']}").json())
    g = c.get(f"/team/plans/{pid}/production?twin_id={t['id']}").json()
    assert [x["id"] for x in g["options"]["twins"]] == [t["id"]] and g["estimate"]["twin_id"] == t["id"]
    assert c.post(f"/team/plans/{pid}/production", json={"twin_id": other["id"]}).status_code in (409, 422)
    assert run["twin_id"] == t["id"] and run["items"][0]["engine"] == "twin"
    _vdrain(tenv, max_ticks=120)
    assert _job(tenv, run["job_id"])["status"] == "succeeded"
    p = c.get(f"/team/plans/{pid}/production").json()["production"]
    it = p["items"][0]
    assert it["status"] == "review", it
    assert it["video_url"] and it["creative_ids"][0].startswith("ts") and it["primary_text"] and it["credits_used"] > 0
    assert e.available(aid) == before - it["credits_used"]
    s = c.get(f"/twins/scripts/{it['creative_ids'][0]}").json()
    assert s["status"] == "ready" and s["twin_id"] == t["id"] and s["scenes"][0]["text"] == it["primary_text"]
    slot = planner.find_slot(planner.get(p["planner_id"], aid), sid)
    assert slot["status"] == "generated" and slot["creative_ids"] == it["creative_ids"]
