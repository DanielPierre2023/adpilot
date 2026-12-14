"""Campaign planner: a deterministic dated skeleton (cadence, local holidays, launch /
build / push budget), themes from one LLM task or the brand's own facts, stored per
account, slots for the Calendar, a brief per slot that /generate follows."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from adpilot import planner
from adpilot.models import BrandProfile


def _brand(**kw):
    return BrandProfile(slug="tt", name="Transilvania Times", url="https://tt.example", languages=["ro"],
                        currency="RON", value_props=["local news first", "weekend edition"],
                        products=["Daily", "Weekend letter"], **kw)


# --------------------------------------------------------------------------- #
# skeleton
# --------------------------------------------------------------------------- #
def test_skeleton_keeps_the_cadence_inside_the_period_and_rotates_networks_and_markets():
    s, e = date(2026, 3, 2), date(2026, 3, 29)                     # four full weeks
    rows = planner.skeleton(s, e, cadence=3, platforms=["meta", "linkedin"], markets=["RO", "DE"])
    assert len(rows) == 12 and all(s.isoformat() <= r["date"] <= e.isoformat() for r in rows)
    assert [r["sid"] for r in rows] == [f"s{i}" for i in range(1, 13)]
    assert {r["platform"] for r in rows} == {"meta", "linkedin"} and {r["market"] for r in rows} == {"RO", "DE"}
    assert all(r["format"] in planner.FORMATS[r["platform"]] for r in rows)
    assert all(date.fromisoformat(r["date"]).weekday() in (1, 3, 5) for r in rows)   # Tue / Thu / Sat


def test_holidays_add_a_slot_two_days_ahead_and_name_the_market():
    s, e = date(2026, 11, 20), date(2026, 12, 31)
    hooks = planner.holiday_hooks(["RO", "DE"], s, e)
    names = {h["name"] for h in hooks}
    assert {"Black Friday", "Christmas Day", "National Day", "St Nicholas Day"} <= names
    rows = planner.skeleton(s, e, cadence=1, platforms=["meta"], markets=["RO", "DE"], hooks=hooks)
    bf = [r for r in rows if r["holiday"] == "Black Friday"][0]
    assert bf["date"] == "2026-11-25" and bf["market"] in ("RO", "DE")               # 27 Nov minus two days
    xmas = [r for r in rows if r["holiday"].startswith("Christmas")]
    assert xmas and all(r["date"] <= "2026-12-25" for r in xmas)
    assert len({r["date"] for r in rows}) == len(rows)                               # one slot per day


def test_long_periods_are_thinned_to_the_slot_cap_but_keep_the_holidays():
    s, e = date(2026, 9, 1), date(2026, 12, 29)                                     # 120 days
    hooks = planner.holiday_hooks(["DE"], s, e)
    rows = planner.skeleton(s, e, cadence=7, platforms=["meta"], markets=["DE"], hooks=hooks)
    assert len(rows) == planner.MAX_SLOTS
    assert "Christmas Eve (gift giving)" in {r["holiday"] for r in rows}
    assert [r["date"] for r in rows] == sorted(r["date"] for r in rows)


def test_budget_splits_over_launch_build_push_and_sums_exactly():
    s, e = date(2026, 3, 2), date(2026, 3, 31)
    rows = planner.skeleton(s, e, cadence=2, platforms=["meta"], markets=[])
    phases = planner.phases_for(s, e)
    assert [p["name"] for p in phases] == ["launch", "build", "push"]
    assert phases[0]["start"] == "2026-03-02" and phases[-1]["end"] == "2026-03-31"
    assert all(date.fromisoformat(phases[i]["end"]) + timedelta(days=1) == date.fromisoformat(phases[i + 1]["start"])
               for i in range(2))
    planner.split_budget(rows, phases, 1000)
    assert round(sum(r["budget"] for r in rows), 2) == 1000.0
    by = {}
    for r in rows:
        by[r["phase"]] = by.get(r["phase"], 0) + r["budget"]
    assert by["build"] > by["push"] > by["launch"] > 0
    planner.split_budget(rows, phases, 0)
    assert all(r["budget"] == 0 for r in rows)                                       # an organic plan


def test_offline_plan_rotates_the_brands_own_facts_and_marks_its_source():
    p = planner.build_plan(_brand(), objective="subscriptions", budget=300, start=date(2026, 11, 20),
                           end=date(2026, 12, 31), markets=["RO"], platforms=["meta"], cadence=2)
    assert p["source"] == "offline" and p["language"] == "ro" and p["currency"] == "RON"
    assert len(p["slots"]) >= 10 and all(s["theme"] and s["hook"] and s["angle"] for s in p["slots"])
    assert any("Black Friday" in s["theme"] for s in p["slots"])
    assert any(s["angle"] == "launch" for s in p["slots"]) and any(s["angle"] == "offer" for s in p["slots"])
    assert p["slots"][0]["status"] == "planned" and p["slots"][0]["brief_id"] is None
    text = planner.brief_text(p, p["slots"][0])
    assert "Theme:" in text and "Objective: subscriptions" in text and p["slots"][0]["date"] in text


class PlannerLLM:
    name = "fake"

    def __init__(self):
        self.calls = []

    def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
        self.calls.append({"system": system, "user": user})
        if "campaign planner" in system:
            n = int(re.search(r"Return exactly (\d+) slot entries", user).group(1))
            return {"summary": "Trei faze: lansare, dovezi, ofertă.",
                    "slots": [{"i": i, "theme": f"Tema {i}", "hook": f"Cârlig {i}", "angle": "Proof"} for i in range(n)]}
        raise RuntimeError("unexpected task")      # /generate's director: falls back offline


def test_llm_themes_are_used_when_they_cover_the_slots_and_gaps_fall_back():
    llm = PlannerLLM()
    p = planner.build_plan(_brand(), objective="sales", budget=100, start=date(2026, 3, 2), end=date(2026, 3, 15),
                           markets=[], platforms=["meta"], cadence=2, router=llm)
    assert p["source"] == "llm" and p["slots"][0]["theme"] == "Tema 0" and p["slots"][0]["angle"] == "proof"
    assert p["summary"].startswith("Trei faze") and "<<<BEGIN BRAND>>>" in llm.calls[0]["user"]

    class Half(PlannerLLM):
        def chat_json(self, system, user, **k):
            return {"summary": "x", "slots": [{"i": 0, "theme": "Only one", "hook": "h", "angle": "offer"}]}

    p = planner.build_plan(_brand(), objective="sales", budget=100, start=date(2026, 3, 2), end=date(2026, 3, 15),
                           markets=[], platforms=["meta"], cadence=2, router=Half())
    assert p["source"] == "offline"                                                  # under half: not trusted


# --------------------------------------------------------------------------- #
# routes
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
    fake = PlannerLLM()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: fake)
    import importlib

    app_mod = importlib.import_module("adpilot.api.app")
    monkeypatch.setattr(app_mod, "get_llm", lambda *a, **k: fake)
    app = app_mod.app
    admin, a, b = TestClient(app), TestClient(app), TestClient(app)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    assert a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"}).status_code == 200
    assert b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"}).status_code == 200
    assert a.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example",
                                   "languages": ["ro"]}).status_code == 200
    assert b.post("/brands", json={"slug": "globex", "name": "Globex"}).status_code == 200
    return {"a": a, "b": b, "fake": fake}


def _body(**kw):
    s = date.today() + timedelta(days=1)
    return {"brand": "acme", "objective": "subscriptions", "budget": 900, "start": s.isoformat(),
            "end": (s + timedelta(days=29)).isoformat(), "markets": ["ro", "DE"], "platforms": ["meta", "linkedin"],
            "cadence": 3, **kw}


def test_plan_is_directed_stored_listed_and_isolated_per_tenant(env):
    a, b = env["a"], env["b"]
    r = a.post("/campaign-plans", json=_body())
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["id"].startswith("pl_") and p["source"] == "llm" and p["markets"] == ["RO", "DE"]
    assert p["language"] == "ro" and p["currency"] == "EUR" and "accountId" not in p
    assert len(p["slots"]) >= 12 and round(sum(s["budget"] for s in p["slots"]), 2) == 900.0
    assert p["slots"][0]["theme"] == "Tema 0" and p["provenance"]["ai_generated"] is True
    assert a.get("/campaign-plans").json()["plans"][0]["id"] == p["id"]
    assert a.get("/campaign-plans?brand=acme").json()["plans"][0]["slots"] == len(p["slots"])
    assert a.get(f"/campaign-plans/{p['id']}").json()["slots"] == p["slots"]
    assert b.get(f"/campaign-plans/{p['id']}").status_code == 404                            # another account
    assert b.get("/campaign-plans").json()["plans"] == []
    assert b.patch(f"/campaign-plans/{p['id']}/slots/s1", json={"theme": "x"}).status_code == 404
    assert b.delete(f"/campaign-plans/{p['id']}").status_code == 404
    assert a.post("/campaign-plans", json=_body(brand="globex")).status_code == 404           # not a's brand
    low = r.text.lower()
    assert "adpilot_" not in low and "openai" not in low and "anthropic" not in low


def test_plan_validation(env):
    a = env["a"]
    s = date.today() + timedelta(days=1)
    assert a.post("/campaign-plans", json=_body(end=(s + timedelta(days=1)).isoformat())).status_code == 422
    assert a.post("/campaign-plans", json=_body(end=(s + timedelta(days=200)).isoformat())).status_code == 422
    assert a.post("/campaign-plans", json=_body(markets=["XX"])).status_code == 422
    assert a.post("/campaign-plans", json=_body(focus="no such section")).status_code == 422
    past = date.today() - timedelta(days=40)
    assert a.post("/campaign-plans", json=_body(start=past.isoformat(), end=(past + timedelta(days=10)).isoformat())).status_code == 422
    assert a.post("/campaign-plans", json=_body(platforms=["myspace"])).status_code == 422
    assert a.post("/campaign-plans", json=_body(budget=-1)).status_code == 422


def test_calendar_slots_and_slot_edits(env):
    a = env["a"]
    p = a.post("/campaign-plans", json=_body()).json()
    s0 = p["slots"][0]
    r = a.get(f"/campaign-plans/slots?start={p['start']}&end={p['end']}&brand=acme")
    assert r.status_code == 200
    rows = r.json()["slots"]
    assert len(rows) == len(p["slots"]) and rows[0]["plan_id"] == p["id"] and rows[0]["brand"] == "acme"
    assert a.get(f"/campaign-plans/slots?start={p['start']}&end={p['end']}&brand=globex").json()["slots"] == []   # not a's brand
    # outside the period: refused; inside: moved and re-phased
    assert a.patch(f"/campaign-plans/{p['id']}/slots/{s0['sid']}", json={"date": "2020-01-01"}).status_code == 422
    r = a.patch(f"/campaign-plans/{p['id']}/slots/{s0['sid']}", json={"date": p["end"], "theme": "Moved", "platform": "linkedin",
                                                            "status": "skipped", "budget": 12.5})
    assert r.status_code == 200, r.text
    slot = r.json()["slot"]
    assert slot["date"] == p["end"] and slot["phase"] == "push" and slot["theme"] == "Moved"
    assert slot["platform"] == "linkedin" and slot["status"] == "skipped" and slot["budget"] == 12.5
    doc = a.get(f"/campaign-plans/{p['id']}").json()
    assert [x["date"] for x in doc["slots"]] == sorted(x["date"] for x in doc["slots"])   # re-sorted by date
    assert [x for x in doc["slots"] if x["sid"] == s0["sid"]][0]["date"] == p["end"]
    assert a.patch(f"/campaign-plans/{p['id']}/slots/s999", json={"theme": "x"}).status_code == 404
    assert a.patch(f"/campaign-plans/{p['id']}/slots/{s0['sid']}", json={"status": "bogus"}).status_code == 422
    assert a.patch(f"/campaign-plans/{p['id']}/slots/{s0['sid']}", json={"market": "XX"}).status_code == 422
    assert a.delete(f"/campaign-plans/{p['id']}").json()["deleted"] is True
    assert a.get(f"/campaign-plans/{p['id']}").status_code == 404
    assert a.get(f"/campaign-plans/slots?start={p['start']}&end={p['end']}").json()["slots"] == []


def test_slot_brief_feeds_generate_and_the_slot_remembers_its_creatives(env):
    from adpilot import brand_memory as bm

    a = env["a"]
    p = a.post("/campaign-plans", json=_body()).json()
    sid = p["slots"][1]["sid"]
    r = a.post(f"/campaign-plans/{p['id']}/slots/{sid}/brief")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["brief_id"].startswith("br_") and out["generate"]["brief_id"] == out["brief_id"]
    assert out["generate"]["brand"] == "acme" and out["generate"]["platforms"] == [p["slots"][1]["platform"]]
    assert out["generate"]["language"] == "ro" and out["generate"]["objective"] == "subscriptions"
    assert a.post(f"/campaign-plans/{p['id']}/slots/{sid}/brief").json()["brief_id"] == out["brief_id"]   # idempotent
    assert a.get(f"/campaign-plans/{p['id']}").json()["slots"][1]["brief_id"] == out["brief_id"]
    # the brief is the slot's text, in the brand's record, and /generate accepts it
    rec = bm.get_brief(out["brief_id"], a.get("/account").json()["id"])
    assert rec["brand"] == "acme" and rec["kind"] == "plan" and "Tema 1" in rec["text"]
    g = a.post("/generate", json={**out["generate"], "want_images": False, "n_variants": 1})
    assert g.status_code == 200, g.text
    ids = [v.get("id") for v in g.json().get("variants") or [] if v.get("id")]
    r = a.patch(f"/campaign-plans/{p['id']}/slots/{sid}", json={"creative_ids": ids or ["c1"]})
    assert r.json()["slot"]["status"] == "generated"
    assert a.get("/campaign-plans").json()["plans"][0]["generated"] == 1


# --------------------------------------------------------------------------- #
# the Planner extension and the Calendar chips
# --------------------------------------------------------------------------- #
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNER_JS = ROOT / "adpilot" / "api" / "static" / "ext" / "45-planner.js"
PUBLISH_JS = ROOT / "adpilot" / "api" / "static" / "ext" / "40-publish.js"
CP_KEYS = ("cp.nav", "cp.title", "cp.sub", "cp.new", "cp.objective", "cp.budget", "cp.markets", "cp.platforms",
           "cp.cadence", "cp.make", "cp.made", "cp.generate", "cp.generated", "cp.openCreate", "cp.skip",
           "cp.unskip", "cp.calendar", "cp.delete", "cp.confirmDelete", "pub.planned", "pub.planMoved")


@pytest.fixture(scope="module")
def tables():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    from tests.test_i18n_register import _dump

    return _dump(ROOT)


def test_planner_strings_exist_in_all_five_languages(tables):
    en_keys = {k for k in tables["en"] if k.startswith("cp.")}
    assert len(en_keys) >= 30
    for L in ("en", "ro", "el", "fr", "de"):
        for k in sorted(en_keys | set(CP_KEYS)):
            v = str((tables.get(L, {}).get(k) or {}).get("v") or "").strip()
            assert v, (L, k)
            assert sorted(re.findall(r"\{\w+\}", v)) == sorted(re.findall(r"\{\w+\}", tables["en"][k]["v"])), (L, k)
    assert "{cur}" in tables["en"]["cp.budget"]["v"]


def test_planner_extension_is_wired_safely():
    src = PLANNER_JS.read_text(encoding="utf-8")
    assert "AP.registerView({ id: 'planner', label: 'cp.nav', icon: 'plan'" in src
    assert "api('/campaign-plans', { method: 'POST', body: body })" in src       # creates a plan
    assert "'/slots/' + enc(s.sid) + '/brief', { method: 'POST' }" in src        # a slot becomes a brief
    assert "api('/generate'" in src and "creative_ids" in src                   # ...generated, then remembered
    assert "window.AdPilotPlanner = Object.freeze({" in src                       # the Calendar opens a slot
    assert ".innerHTML" not in src and "eval(" not in src and "document.write" not in src
    assert "id: 'cp-css'" in src and "@media (max-width:640px)" in src           # phone-width layout


def test_calendar_shows_planned_slots_as_movable_chips():
    src = PUBLISH_JS.read_text(encoding="utf-8")
    assert "'/campaign-plans/slots?start=' + dayKey(r[0])" in src
    assert "function planChip(sl)" in src and "cls: 'appub-chip planned '" in src
    assert "W.AdPilotPlanner.open(sl.plan_id, sl.sid)" in src
    assert "if (p.plan_id) {" in src and "{ method: 'PATCH', body: { date: nk } }" in src
    assert "t('pub.planMoved')" in src and "sl.status === 'skipped'" in src
    assert ".appub-chip.planned{--st:var(--accent2);--st-bg:transparent;border:1px dashed var(--accent2)" in src   # Glass: accent as a line is --accent2


def test_planner_prompt_carries_the_site_brief_and_the_strategist_bar():
    """The LLM planner reads the brand's verified site facts and campaign brief (positioning,
    audiences, proof, hooks) and is held to the agency bar: real facts per theme, specific hooks."""
    from adpilot import planner as P
    from adpilot.models import BrandProfile

    seen = {}

    class R:
        def chat_json(self, system, user, max_tokens=1200):
            seen["system"], seen["user"] = system, user
            return {"summary": "arc", "slots": [{"i": 0, "theme": "Built for the 50k: the shoe", "hook": "Your 50k starts at the shoe.", "angle": "proof"}]}

    brand = BrandProfile(slug="t", name="Trail", url="https://trail.test",
                         site_intel={"positioning": "Trail shoes for runners who go past the marathon.",
                                     "audience_profiles": [{"segment": "Trail runners", "pain": "blisters", "desire": "forget the shoe"}],
                                     "hooks": ["Your 50k starts at the shoe."], "proof_points": ["12 years"]})
    slots = [{"date": "2026-03-02", "platform": "meta", "market": "RO", "format": "post", "phase": "launch", "holiday": None}]
    ideas, source = P.ideas_for(brand, None, objective="sales", budget=500, currency="EUR", language="en",
                                notes="", slots=slots, router=R())
    assert source == "llm" and ideas["slots"][0]["angle"] == "proof"
    u = seen["user"]
    assert "Positioning: Trail shoes" in u and "Trail runners — pain: blisters" in u and "12 years" in u
    assert "lead strategist of a top agency" in u and "proof and objections (build)" in u
