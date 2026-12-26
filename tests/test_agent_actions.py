"""Phase 3 of the Agent: action cards. The engine turns a phase-3 skill's proposal into an
``ActionCard`` whose estimate the server computes (never the model), ``POST /agent/actions``
runs the proposal through the existing route functions (same role, plan and brand checks,
same credits), the governed planner only previews, and a foreign brand is unknown."""
from __future__ import annotations

import pytest

from tests.test_agent_engine import FakeRouter, _brand, _ctx, _fresh, acct  # noqa: F401
from tests.test_routes_agent import _plan, env  # noqa: F401

ACTION = {"cards": [
    {"type": "text", "text": "Two variants keep the kit and move the offer."},
    {"type": "action", "title": "Variant A: street scene at dawn", "action": "remix_static",
     "args": {"prompt": "the same cup on a wet street at dawn, logo top left"}, "estimate_credits": 99},
]}


def _png() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 40, 40)).save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- the engine's estimate
def test_variator_card_estimates_three_credits_per_remix(_fresh, acct):  # noqa: F811
    """The model's own estimate is ignored; ``credits_for('image', quality='remix')`` wins,
    and the selected creative's picture becomes the remix source."""
    from adpilot import creative_doc as cd, entitlements as ent, gallery
    from adpilot.agent import engine

    aid = acct
    img_id, _ = gallery.save(_png(), account_id=aid)
    doc = cd.CreativeDoc(id="cdvariant0001", kind="image", brand="northwind", placement="meta_feed", width=1080,
                         height=1080, layers=[cd.ImageLayer(id="i1", asset_id=img_id),
                                              cd.TextLayer(id="t1", text="Wake the street", x=0.1, y=0.1, w=0.8, h=0.2)])
    cd.save_doc(doc, aid)
    router = FakeRouter([ACTION])
    rep = engine.answer(aid=aid, user={"id": "u1"}, brand_obj=_brand(), chat_id=None, message="variants please",
                        ctx=_ctx(kind="creative", id=doc.id), tier="standard", skill_id="variator", router=router)
    kinds = [c.type for c in rep.cards]
    assert kinds == ["text", "action"]
    card = rep.cards[1]
    assert card.estimate_credits == ent.credits_for("image", 1, quality="remix") == 3
    assert card.args["image_id"] == img_id and card.args["prompt"].startswith("the same cup")
    # the stored turn keeps the proposal, so the chat can be reopened
    assert rep.usage["charged"] is True


def test_phase_two_skills_never_return_action_cards(_fresh, acct):  # noqa: F811
    """A read-only skill whose model strays into an action card loses that card; when
    nothing is left the exchange is refunded."""
    from adpilot.agent import engine

    router = FakeRouter([{"cards": [ACTION["cards"][1]]}])
    rep = engine.answer(aid=acct, user={"id": "u1"}, brand_obj=_brand(), chat_id=None, message="angles",
                        ctx=_ctx(), tier="standard", skill_id="copy", router=router)
    assert rep.card.type == "error" and rep.card.code == "agent_no_answer" and rep.usage["charged"] is False


# ---------------------------------------------------------------- the route
def _act(c, **kw):
    body = {"brand": "acme", "action": "remix_static", "args": {"image_id": "x" * 20, "prompt": "a brighter cup"}}
    body.update(kw)
    return c.post("/agent/actions", json=body)


def test_running_an_action_reuses_the_route_and_its_entitlement_checks(env, monkeypatch):  # noqa: F811
    from adpilot import gallery
    from adpilot.video import remix

    owner, aid = env["owner"], env["aid"]
    monkeypatch.setattr(remix, "available", lambda mode: True)
    img_id, _ = gallery.save(_png(), account_id=aid)
    # Free: the remix feature is not in the plan → the remix route's own 402, with its code
    r = _act(owner, args={"image_id": img_id, "prompt": "a brighter cup"})
    assert r.status_code == 402 and r.headers.get("X-AdPilot-Code") == "not_in_plan", r.text
    # Creator: the remix starts through remix.start with the account, the brand and the picture
    _plan(env, "creator")
    seen = {}

    def fake_start(**kw):
        seen.update(kw)
        return {"job_id": "j" + "1" * 23, "id": "x" + "a" * 20, "status": "queued"}
    monkeypatch.setattr(remix, "start", fake_start)
    r = _act(owner, args={"image_id": img_id, "prompt": "a brighter cup", "aspect": "4:5"})
    assert r.status_code == 202, r.text
    j = r.json()
    assert j["action"] == "remix_static" and j["status"] == "started" and j["open_view"] == "remix"
    assert j["estimate_credits"] == 3 and j["result"]["job_id"].startswith("j")
    assert seen["account_id"] == aid and seen["brand"] == "acme" and seen["source_id"] == img_id
    assert seen["mode"] == "static" and seen["aspect"] == "4:5"
    # another account's picture is unknown, exactly as on the remix route
    other_img, _ = gallery.save(_png(), account_id=env["other"].get("/auth/me").json()["accountId"])
    r = _act(owner, args={"image_id": other_img, "prompt": "a brighter cup"})
    assert r.status_code == 404
    # a viewer may not run actions (Business: seats for a second member)
    _plan(env, "business")
    assert owner.post("/account/members", json={"email": "v@x.com", "password": "password1", "role": "viewer"}).status_code in (200, 201)
    from fastapi.testclient import TestClient
    viewer = TestClient(env["app"])
    assert viewer.post("/auth/login", json={"email": "v@x.com", "password": "password1"}).status_code == 200
    assert _act(viewer, args={"image_id": img_id, "prompt": "a brighter cup"}).status_code == 403


def test_plan_preview_never_executes_publish(env, monkeypatch):  # noqa: F811
    from adpilot.api import tool_control as ctl

    owner = env["owner"]
    _plan(env, "business")
    monkeypatch.setenv("ADPILOT_INTELLIGENCE", "*")        # the governed workspace is targeted at this account
    called = []
    monkeypatch.setattr(ctl, "preview", lambda *a, **k: called.append(a) or {})
    # a read step previews fine and executes nothing
    r = _act(owner, action="plan_preview", args={"steps": [{"intent": "creatives"}]})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "preview" and j["result"]["executed_actions"] == 0 and j["estimate_credits"] == 0
    assert j["open_view"] == "workspace"
    # a publish step is only described: no preview is issued, no post is scheduled
    r = _act(owner, action="plan_preview", args={"steps": [{"intent": "publish", "arguments": {"caption": "hello"}}],
                                                 "reviewer": "owner"})
    assert r.status_code in (200, 403), r.text
    if r.status_code == 200:
        assert r.json()["result"]["executed_actions"] == 0
    assert not called


def test_team_intent_starts_a_team_run_with_the_copy_weight(env, monkeypatch):  # noqa: F811
    from adpilot.campaign_os import team

    owner, aid = env["owner"], env["aid"]
    _plan(env, "creator")
    seen = {}

    def fake_start(account_id, brand_slug, **kw):
        seen.update(account_id=account_id, brand=brand_slug, **kw)
        return {"id": "tp" + "a" * 22, "accountId": account_id, "brand": brand_slug, "status": "queued"}
    monkeypatch.setattr(team, "start", fake_start)
    r = _act(owner, action="team_intent", args={"objective": "leads", "platforms": ["meta", "tiktok"], "language": "ro"})
    assert r.status_code == 202, r.text
    j = r.json()
    assert j["status"] == "started" and j["open_view"] == "team" and j["estimate_credits"] == 0
    assert seen["account_id"] == aid and seen["brand"] == "acme" and seen["objective"] == "leads"
    assert seen["platforms"] == ["meta", "tiktok"] and "accountId" not in j["result"]


def test_action_on_a_foreign_brand_is_404(env):  # noqa: F811
    owner = env["owner"]
    _plan(env, "business")
    for action, args in (("remix_static", {"image_id": "x" * 20, "prompt": "a brighter cup"}),
                         ("score_variant", {"headline": "Wake up"}),
                         ("team_intent", {"objective": "leads"}),
                         ("plan_preview", {"steps": [{"intent": "find"}]})):
        r = _act(owner, brand="globex", action=action, args=args)
        assert r.status_code == 404, (action, r.text)
    # an unknown action or an extra argument is rejected before anything runs
    assert _act(owner, action="delete_everything", args={}).status_code == 422
    assert _act(owner, args={"image_id": "x" * 20, "prompt": "ok", "danger": True}).status_code == 422


def test_action_cards_are_in_the_schema_and_the_rules():
    from adpilot.agent import actions, cards, engine, skills

    assert "action" in str(cards.CARDS_SCHEMA)
    assert set(actions.ACTIONS) == {"remix_static", "score_variant", "team_intent", "plan_preview", "localization_studio"}
    # phase-3 prompts list their actions; phase-2 prompts stay unchanged (and cacheable)
    assert "remix_static" in engine.system_prompt(skills.SKILLS["variator"], "en")
    assert "remix_static" not in engine.system_prompt(skills.SKILLS["copy"], "en")
