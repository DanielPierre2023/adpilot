"""The Agent routes (adpilot/api/routes_agent.py): a message returns cards and the agent
usage, Maxim is refused with a code below Business, chats are per brand and deletable,
suggestions are free, a failed model reply is not counted, and the operator switch
pauses the service. The LLM is a fake; nothing leaves the process."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

CARD = {"cards": [{"type": "list", "title": "Angles", "items": ["Proof", "Price", "Place"]},
                  {"type": "text", "text": "Test the proof angle first."}]}


class FakeLLM:
    name = "fake"

    def __init__(self):
        self.calls = []
        self.replies = []

    def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
        self.calls.append({"system": system, "user": user, "fast": fast, "schema": schema})
        if self.replies:
            r = self.replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        return {"skill": "copy"} if fast else CARD


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("ADPILOT_INTELLIGENCE_TOOLS", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.providers import llm as llm_mod

    users.invalidate()
    accounts.invalidate()
    fake = FakeLLM()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: fake)
    from adpilot.api.app import app

    admin, owner, other = TestClient(app), TestClient(app), TestClient(app)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    aid = owner.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).json()["accountId"]
    assert other.post("/auth/signup", json={"email": "p@x.com", "password": "password1"}).status_code == 200
    assert owner.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example.com"}).status_code == 200
    assert other.post("/brands", json={"slug": "globex", "name": "Globex"}).status_code == 200
    return {"app": app, "admin": admin, "owner": owner, "other": other, "aid": aid, "fake": fake}


def _plan(env, plan):
    assert env["admin"].post(f"/admin/api/accounts/{env['aid']}/plan", json={"plan": plan}).status_code == 200


def _msg(c, **kw):
    body = {"brand": "acme", "message": "Give me three angles for the spring launch",
            "context": {"view": "studio", "brand": "acme", "selection_kind": None, "selection_id": None, "mentions": []}}
    body.update(kw)
    return c.post("/agent/messages", json=body)


def test_message_returns_a_card_and_the_agent_usage(env):
    owner, fake = env["owner"], env["fake"]
    r = _msg(owner, skill="copy")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["card"]["type"] == "list" and [c["type"] for c in j["cards"]] == ["list", "text"]
    assert j["skill"] == "copy" and j["chat_id"].startswith("chat")
    assert j["usage"]["charged"] is True and j["usage"]["source"] == "house" and j["usage"]["tier"] == "standard"
    assert j["usage"]["agent"]["exchanges"] == 1 and j["usage"]["agent"]["house_remaining"] == 2
    assert len(fake.calls) == 1 and fake.calls[0]["fast"] is False
    # the brand's context and the message reach the model; the vendor never reaches the tenant
    assert "acme" in fake.calls[0]["user"] and "spring launch" in fake.calls[0]["user"]
    assert "fake" not in r.text and "anthropic" not in r.text.lower()
    # a second message in the same chat, routed by the fast model
    r2 = _msg(owner, chat_id=j["chat_id"], message="And who buys this?")
    assert r2.status_code == 200 and r2.json()["chat_id"] == j["chat_id"]
    assert fake.calls[1]["fast"] is True and fake.calls[2]["fast"] is False
    assert "spring launch" in fake.calls[2]["user"]                      # the history window
    # the usage endpoint
    u = owner.get("/agent/usage").json()
    assert u["agent"]["exchanges"] == 2 and u["tiers"] == ["standard"] and "copy" in u["skills"]
    assert "recreate" not in u["skills"]                                   # business and up
    assert u["plan"] == "free"


def test_maxim_on_creator_is_refused_with_a_code(env):
    owner, fake = env["owner"], env["fake"]
    _plan(env, "creator")
    r = _msg(owner, tier="maxim", skill="copy")
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "agent_tier_not_in_plan"
    assert fake.calls == []
    r = _msg(owner, skill="recreate")
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "agent_skill_not_in_plan"
    _plan(env, "business")
    r = _msg(owner, tier="maxim", skill="copy")
    assert r.status_code == 200 and r.json()["usage"]["tier"] == "maxim"
    assert owner.get("/agent/usage").json()["tiers"] == ["standard", "maxim"]
    # bad input
    assert _msg(owner, tier="ultra").status_code == 422
    assert _msg(owner, message="").status_code == 422
    assert _msg(owner, chat_id="chat-not-an-id").status_code == 422
    assert _msg(owner, context={"view": "studio", "brand": "acme", "selection_kind": "creative",
                                "selection_id": "../x", "mentions": []}).status_code == 422
    assert _msg(owner, brand="globex").status_code == 404                # another tenant's brand
    assert _msg(owner, brand="nope").status_code == 404
    # the chat id must belong to this brand of this account
    cid = _msg(owner, skill="copy").json()["chat_id"]
    assert env["other"].post("/agent/messages", json={"brand": "globex", "message": "x", "chat_id": cid,
                                                       "context": {"view": "studio", "brand": "globex"}}).status_code == 404


def test_chats_are_listed_per_brand_and_deleted(env):
    owner, other = env["owner"], env["other"]
    a = _msg(owner, skill="copy").json()["chat_id"]
    b = _msg(owner, skill="copy", message="Second conversation").json()["chat_id"]
    rows = owner.get("/agent/chats", params={"brand": "acme"}).json()["chats"]
    assert {r["id"] for r in rows} == {a, b} and all("turns" not in r for r in rows)
    assert rows[0]["title"] == "Second conversation" and rows[0]["turnCount"] == 2
    one = owner.get(f"/agent/chats/{a}").json()
    assert one["id"] == a and [t["role"] for t in one["turns"]] == ["user", "agent"]
    assert one["turns"][1]["card"]["type"] == "list"
    # tenant isolation
    assert other.get(f"/agent/chats/{a}").status_code == 404
    assert other.delete(f"/agent/chats/{a}").status_code == 404
    assert other.get("/agent/chats", params={"brand": "acme"}).status_code == 404
    assert owner.get("/agent/chats/chat-bad").status_code == 422
    assert owner.delete(f"/agent/chats/{a}").status_code == 200
    assert owner.get(f"/agent/chats/{a}").status_code == 404
    assert [r["id"] for r in owner.get("/agent/chats", params={"brand": "acme"}).json()["chats"]] == [b]


def test_suggestions_are_free_and_need_no_model(env, monkeypatch):
    owner, fake = env["owner"], env["fake"]
    from adpilot.providers import llm as llm_mod

    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model")))
    r = owner.get("/agent/suggestions", params={"brand": "acme", "view": "dashboard"})
    assert r.status_code == 200
    assert r.json()["suggestions"] == [{"skill": "market", "key": "ag2.sug.market"},
                                       {"skill": "audience", "key": "ag2.sug.audience"}]
    assert fake.calls == []
    # the calendar view suggests the brief, a plan above free: it is left out
    r = owner.get("/agent/suggestions", params={"brand": "acme", "view": "ext-calendar"})
    assert r.json()["suggestions"] == []
    _plan(env, "creator")
    r = owner.get("/agent/suggestions", params={"brand": "acme", "view": "ext-calendar"})
    assert [s["skill"] for s in r.json()["suggestions"]] == ["brief", "analysis"]
    assert owner.get("/agent/suggestions", params={"brand": "acme", "view": "nowhere"}).json()["suggestions"] == []
    assert owner.get("/agent/suggestions", params={"brand": "acme", "view": "<b>"}).status_code == 422
    assert owner.get("/agent/suggestions", params={"brand": "globex", "view": "dashboard"}).status_code == 404
    assert owner.get("/agent/usage").json()["agent"]["exchanges"] == 0


def test_failed_model_reply_does_not_count(env):
    owner, fake = env["owner"], env["fake"]
    fake.replies = ["Here are three angles, in prose."]
    r = _msg(owner, skill="copy")
    assert r.status_code == 200
    j = r.json()
    assert j["card"] == {"type": "error", "code": "agent_no_answer", "fix_view": None}
    assert j["usage"]["charged"] is False and j["usage"]["agent"]["exchanges"] == 0
    assert j["usage"]["agent"]["house_remaining"] == 3
    fake.replies = [RuntimeError("provider down")]
    j = _msg(owner, skill="copy").json()
    assert j["card"]["code"] == "agent_no_answer" and j["usage"]["agent"]["exchanges"] == 0
    # the house allowance runs out on Free: the plan's credits are spent next
    for _ in range(15):
        assert _msg(owner, skill="copy").status_code == 200
    u = owner.get("/agent/usage").json()["agent"]
    assert u["exchanges"] == 15 and u["house_remaining"] == 0 and u["credits"] == 3


def test_the_operator_switch_pauses_the_agent(env, monkeypatch):
    owner = env["owner"]
    monkeypatch.setenv("ADPILOT_INTELLIGENCE_TOOLS", "docs,design")
    r = _msg(owner, skill="copy")
    assert r.status_code == 404 and r.headers["X-AdPilot-Code"] == "agent_disabled"
    assert owner.get("/agent/usage").status_code == 404
    assert owner.get("/agent/suggestions", params={"brand": "acme", "view": "dashboard"}).status_code == 404
    monkeypatch.setenv("ADPILOT_INTELLIGENCE_TOOLS", "docs,agent")
    assert _msg(owner, skill="copy").status_code == 200


def test_reads_are_for_viewers_and_writes_for_editors():
    from pathlib import Path
    import re

    src = (Path(__file__).resolve().parent.parent / "adpilot" / "api" / "routes_agent.py").read_text("utf-8")
    routes = re.findall(r'@router\.(get|post|delete)\("([^"]+)"[^\n]*\n(?:[^\n]*\n){0,3}?[^\n]*require_role\("(\w+)"\)', src)
    roles = {(m, p): r for m, p, r in routes}
    assert roles[("get", "/agent/chats")] == "viewer" and roles[("get", "/agent/chats/{cid}")] == "viewer"
    assert roles[("get", "/agent/suggestions")] == "viewer" and roles[("get", "/agent/usage")] == "viewer"
    assert roles[("post", "/agent/messages")] == "editor" and roles[("delete", "/agent/chats/{cid}")] == "editor"


def test_daily_card_is_built_once_and_the_note_follows_the_plan(env):
    owner, fake = env["owner"], env["fake"]
    r = owner.get("/agent/daily", params={"brand": "acme"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert [s["code"] for s in j["steps"]] == ["kit", "campaign", "connect"]
    assert j["note"] == "" and j["noted"] is False and j["refresh_left"] == 3 and j["dismissed"] is False
    assert fake.calls == []                                                 # Free: the steps, no model call
    assert set(j) == {"brand", "date", "built_at", "steps", "note", "noted", "done", "dismissed", "refresh_left"}
    assert "accountId" not in r.text and "fake" not in r.text
    # done / undo / dismiss persist in the day's record
    r = owner.post("/agent/daily", json={"brand": "acme", "op": "done", "step": "campaign"})
    assert r.status_code == 200 and r.json()["done"] == ["campaign"]
    assert owner.get("/agent/daily", params={"brand": "acme"}).json()["done"] == ["campaign"]
    assert owner.post("/agent/daily", json={"brand": "acme", "op": "undo", "step": "campaign"}).json()["done"] == []
    assert owner.post("/agent/daily", json={"brand": "acme", "op": "done", "step": "nope"}).status_code == 422
    assert owner.post("/agent/daily", json={"brand": "acme", "op": "done"}).status_code == 422
    assert owner.post("/agent/daily", json={"brand": "acme", "op": "dismiss"}).json()["dismissed"] is True
    # Business: the refresh writes the note on the fast model, three times a day at most
    _plan(env, "business")
    fake.replies = [{"note": "Conectați contul și porniți prima campanie. Restul vine după."}] * 3
    r = owner.post("/agent/daily", json={"brand": "acme", "op": "refresh"})
    assert r.status_code == 200, r.text
    assert r.json()["note"].startswith("Conecta") and r.json()["noted"] is True and r.json()["refresh_left"] == 2
    assert len(fake.calls) == 1 and fake.calls[0]["fast"] is True
    assert "STEPS" in fake.calls[0]["user"] and "Acme" in fake.calls[0]["user"]
    owner.post("/agent/daily", json={"brand": "acme", "op": "refresh"})
    owner.post("/agent/daily", json={"brand": "acme", "op": "refresh"})
    r = owner.post("/agent/daily", json={"brand": "acme", "op": "refresh"})
    assert r.status_code == 429 and r.headers["X-AdPilot-Code"] == "agent_daily_limit"
    assert owner.get("/agent/daily", params={"brand": "acme"}).json()["refresh_left"] == 0
    # another tenant's brand is unknown here; the usage meter never moved (the note is a house cost)
    assert owner.get("/agent/daily", params={"brand": "globex"}).status_code == 404
    assert owner.post("/agent/daily", json={"brand": "globex", "op": "dismiss"}).status_code == 404
    assert owner.get("/agent/usage").json()["agent"]["exchanges"] == 0
    assert owner.post("/agent/daily", json={"brand": "acme", "op": "burn"}).status_code == 422
