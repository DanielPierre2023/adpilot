"""The Agent engine (adpilot/agent/context.py, history.py, engine.py): the dynamic
context stays under the cap, the system prompt is stable per brand and skill (cacheable),
a reply that is not a card is never charged, a router failure refunds the exchange, an
explicit skill skips the routing call, the history window prefers recent turns, and the
context carries ids and text fields, never HTML."""
from __future__ import annotations

import json

import pytest

from tests.test_entitlements_agent import _acct, _fresh as _fresh_store  # noqa: F401


@pytest.fixture
def _fresh(monkeypatch, tmp_path):
    return _fresh_store(monkeypatch, tmp_path)


class FakeRouter:
    name = "fake"

    def __init__(self, replies=None, *, raise_on=None):
        self.calls = []
        self.replies = list(replies or [])
        self.raise_on = raise_on

    def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
        self.calls.append({"system": system, "user": user, "max_tokens": max_tokens, "fast": fast, "schema": schema})
        if self.raise_on is not None and len(self.calls) >= self.raise_on:
            raise RuntimeError("provider down")
        if self.replies:
            return self.replies.pop(0)
        if fast:
            return {"skill": "copy"}
        return {"cards": [{"type": "text", "text": "Three angles for the spring launch."}]}


CARD = {"cards": [{"type": "list", "title": "Angles", "items": ["Proof", "Price", "Place"]}]}


def _brand(slug="northwind", language="ro"):
    from adpilot.models import BrandProfile

    return BrandProfile(slug=slug, name="Northwind", url="https://northwind.example", languages=[language])


def _ctx(view="studio", **kw):
    from adpilot.agent.context import Context

    return Context(view=view, brand="northwind", selection_kind=kw.get("kind"), selection_id=kw.get("id"),
                   mentions=kw.get("mentions", []))


@pytest.fixture
def acct(_fresh):
    accounts, ent = _fresh
    return _acct(accounts, "eng1", "business")


def _usage(aid):
    from adpilot import entitlements as ent

    return ent.snapshot(aid)["agent"]


def test_dynamic_context_never_exceeds_the_cap(acct):
    from adpilot.agent import costs, engine, history

    r = FakeRouter([CARD] * 3)
    chat = history.start(acct, "northwind", "first")
    for i in range(200):
        history.append(acct, chat["id"], f"question {i} " + "lorem ipsum " * 40,
                       {"type": "text", "text": f"answer {i} " + "dolor sit amet " * 40})
    rep = engine.answer(aid=acct, user={"email": "e@x"}, brand_obj=_brand(), chat_id=chat["id"],
                        message="x" * 20000, ctx=_ctx(), tier="standard", skill_id="copy", router=r)
    assert rep.card.type == "list"
    main = [c for c in r.calls if c["schema"] is not None]
    assert len(main) == 1
    user = main[0]["user"]
    assert costs.estimate_tokens(user) <= costs.STANDARD_CAPS["dynamic"]
    assert main[0]["max_tokens"] == costs.STANDARD_CAPS["out"]
    assert "question 199" in user and "question 0" not in user         # the recent turns win
    # the summary call that follows runs on the fast model with a bounded window
    tail = r.calls[-1]
    assert tail["fast"] is True and tail["max_tokens"] <= 300 and costs.estimate_tokens(tail["user"]) <= 2600


def test_system_prompt_is_stable_across_two_messages_of_one_skill(acct):
    from adpilot.agent import costs, engine

    r = FakeRouter([CARD, CARD])
    a = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="Give me angles",
                      ctx=_ctx(), tier="standard", skill_id="copy", router=r)
    b = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=a.chat_id, message="And three more",
                      ctx=_ctx(kind="creative", id="cd1234567890"), tier="standard", skill_id="copy", router=r)
    assert a.chat_id == b.chat_id
    assert r.calls[0]["system"] == r.calls[1]["system"]
    assert costs.estimate_tokens(r.calls[0]["system"]) <= costs.STANDARD_CAPS["prefix"]
    assert "COPY CHIEF" in r.calls[0]["system"] and "LINGUIST" in r.calls[0]["system"]
    assert "cards" in r.calls[0]["system"]                               # the card rules ride in the prefix
    assert r.calls[0]["schema"] is not None
    assert _usage(acct)["exchanges"] == 2 and _usage(acct)["house_remaining"] == 8


def test_invalid_card_is_not_charged_and_falls_back(acct):
    from adpilot.agent import engine

    before = _usage(acct)
    r = FakeRouter(["Here are three angles: proof, price, place."])
    rep = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                        ctx=_ctx(), tier="standard", skill_id="copy", router=r)
    assert rep.card.type == "error" and rep.card.code == "agent_no_answer"
    after = _usage(acct)
    assert after["exchanges"] == before["exchanges"] and after["house_remaining"] == before["house_remaining"]
    assert rep.usage["charged"] is False
    assert rep.chat_id and not rep.card.fix_view


def test_router_failure_refunds_the_exchange(acct):
    from adpilot.agent import engine, history

    before = _usage(acct)
    r = FakeRouter(raise_on=1)
    rep = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                        ctx=_ctx(), tier="standard", skill_id="copy", router=r)
    assert rep.card.type == "error"
    assert _usage(acct) == before
    # the failed turn is not kept in the conversation
    chat = history.get(acct, rep.chat_id)
    assert chat is not None and [t["role"] for t in chat["turns"]] == ["user"]
    # no router at all: an error card, nothing charged
    rep2 = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                         ctx=_ctx(), tier="standard", skill_id=None, router=None)
    assert rep2.card.type == "error" and _usage(acct) == before


def test_explicit_skill_skips_the_fast_routing_call(acct):
    from adpilot.agent import engine

    r = FakeRouter([CARD])
    engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                  ctx=_ctx(), tier="standard", skill_id="copy", router=r)
    assert len(r.calls) == 1 and r.calls[0]["fast"] is False
    r2 = FakeRouter([{"skill": "audience"}, CARD])
    rep = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="who buys this?",
                        ctx=_ctx(), tier="standard", skill_id=None, router=r2)
    assert len(r2.calls) == 2 and r2.calls[0]["fast"] is True and rep.skill == "audience"
    assert "who buys this?" in r2.calls[0]["user"]
    # a routing reply naming an unknown skill falls back to the view's first suggestion
    r3 = FakeRouter([{"skill": "hacking"}, CARD])
    rep3 = engine.answer(aid=acct, user={}, brand_obj=_brand(), chat_id=None, message="?",
                         ctx=_ctx(view="dashboard"), tier="standard", skill_id=None, router=r3)
    assert rep3.skill == "market"


def test_maxim_needs_the_plan_and_runs_with_its_caps(_fresh):
    from adpilot import entitlements as ent
    from adpilot.agent import costs, engine

    accounts, _ = _fresh
    creator = _acct(accounts, "cr1", "creator")
    r = FakeRouter([CARD])
    with pytest.raises(ent.NotEntitled):
        engine.answer(aid=creator, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                      ctx=_ctx(), tier="maxim", skill_id="copy", router=r)
    assert r.calls == []
    biz = _acct(accounts, "bz1", "business")
    rep = engine.answer(aid=biz, user={}, brand_obj=_brand(), chat_id=None, message="angles",
                        ctx=_ctx(), tier="maxim", skill_id="copy", router=r)
    assert rep.card.type == "list" and r.calls[0]["max_tokens"] == costs.MAXIM_CAPS["out"]
    assert rep.usage["tier"] == "maxim" and rep.usage["charged"] is True
    # a skill above the plan is refused too
    with pytest.raises(ent.NotEntitled):
        engine.answer(aid=creator, user={}, brand_obj=_brand(), chat_id=None, message="x",
                      ctx=_ctx(), tier="standard", skill_id="recreate", router=FakeRouter([CARD]))


def test_history_window_prefers_recent_turns_and_the_summary(acct):
    from adpilot.agent import costs, history

    chat = history.start(acct, "northwind", "Where do we start?")
    assert chat["brand"] == "northwind" and chat["title"] == "Where do we start?" and chat["turns"] == []
    for i in range(12):
        chat = history.append(acct, chat["id"], f"q{i}", {"type": "text", "text": f"a{i}"})
    assert len(chat["turns"]) == 24 and chat["turns"][-1]["card"]["text"] == "a11"
    chat["summary"] = "Earlier: the brand sells lamps."
    w = history.window(chat, cap_tokens=60)
    assert w.startswith("SUMMARY OF EARLIER TURNS: Earlier: the brand sells lamps.")
    assert "a11" in w and "a0" not in w and costs.estimate_tokens(w) <= 60 + 8
    assert history.window({"turns": [], "summary": ""}) == ""
    # listing and deleting
    rows = history.list_for(acct, "northwind")
    assert [r["id"] for r in rows] == [chat["id"]] and "turns" not in rows[0] and rows[0]["turnCount"] == 24
    assert history.list_for(acct, "other") == []
    assert history.get("other-account", chat["id"]) is None
    assert history.delete(acct, chat["id"]) is True and history.get(acct, chat["id"]) is None
    assert history.delete(acct, chat["id"]) is False
    with pytest.raises(ValueError):
        history.get(acct, "../x")


def test_summarise_runs_on_the_fast_model_and_falls_back(acct):
    from adpilot.agent import history

    chat = history.start(acct, "northwind", "hi")
    for i in range(6):
        chat = history.append(acct, chat["id"], f"q{i}", {"type": "text", "text": f"a{i}"})
    r = FakeRouter([{"summary": "The brand asked for angles; the council gave three."}])
    assert history.summarise(r, chat) == "The brand asked for angles; the council gave three."
    assert r.calls[0]["fast"] is True and r.calls[0]["max_tokens"] <= 300
    assert history.summarise(FakeRouter(["prose"]), chat) == ""
    assert history.summarise(None, chat) == ""


def test_context_carries_only_ids_and_fields_never_html(acct, monkeypatch):
    from adpilot import creative_doc
    from adpilot.agent import context

    doc = creative_doc.CreativeDoc(id="cd1234567890", kind="image", brand="northwind", placement="meta_feed",
                                   width=400, height=500,
                                   layers=[creative_doc.TextLayer(id="t1", text="<script>alert(1)</script> Spring sale",
                                                                  x=0.0, y=0.0, w=1.0, h=0.2),
                                           creative_doc.CtaLayer(id="c1", text="Shop now", x=0.0, y=0.3, w=1.0, h=0.2)])
    creative_doc.save_doc(doc, acct)
    monkeypatch.setattr("adpilot.radar.service.last_scan",
                        lambda aid, brand: {"ads": [{"id": "1", "page_name": "Rival"}] * 7, "clusters": [{"label": "price"}],
                                            "scanned_at": 1766400000})
    ctx = context.Context(view="studio", brand="northwind", selection_kind="creative", selection_id="cd1234567890",
                          mentions=["product:lamp-1"])
    text = context.build(ctx, acct, _brand())
    assert "<script>" not in text and "alert(1)" in text                  # text fields as DATA, tags defused
    assert "Spring sale" in text and "Shop now" in text and "cd1234567890" in text
    assert "<<<BEGIN" in text and "studio" in text and "northwind" in text
    assert "7 competitor ads" in text and "price" in text
    assert "product:lamp-1" in text
    assert context.estimate_tokens(text) <= 1200
    # unknown selection: named by id only, nothing read
    text2 = context.build(context.Context(view="dashboard", brand="northwind", selection_kind="creative",
                                          selection_id="cdnotthere00", mentions=[]), acct, _brand())
    assert "cdnotthere00" in text2 and "Spring sale" not in text2
    with pytest.raises(ValueError):
        context.Context(view="studio", brand="northwind", selection_kind="creative", selection_id="../x", mentions=[])
    with pytest.raises(ValueError):
        context.Context(view="studio", brand="northwind", mentions=["a"] * 6)


def test_context_carries_the_site_facts_the_profile_and_what_is_known(acct, monkeypatch):
    """The Agent never asks for data AdPilot already holds: the site read (products, prices,
    positioning, audiences), the brand profile, the markets, the radar and the memory travel
    in the context, with a KNOWN/UNKNOWN line that names the views for what is missing."""
    from adpilot.agent import context
    from adpilot.models import BrandProfile

    b = BrandProfile(slug="northwind", name="Northwind", url="https://northwind.example", languages=["en", "de"],
                     tagline="Lamps for small flats", description="<b>Handmade</b> lamps shipped from Vienna",
                     audience="renters 25-40", value_props=["two-year warranty"], products=["Arc lamp"],
                     tone=["warm", "direct"], currency="EUR",
                     targets=[{"url": "https://northwind.example/de", "market": "DE", "language": "de"}],
                     site_intel={"currency": "EUR", "product_count": 14, "languages": ["en", "de"],
                                 "featured_products": [{"name": "Arc lamp", "price": 129.0, "currency": "EUR"}],
                                 "offers": ["-20% this week"], "positioning": "Quiet light for small rooms",
                                 "audience_profiles": [{"segment": "renters", "pain": "dark corners", "desire": "cosy"}],
                                 "proof_points": ["4.8 from 212 reviews"], "competitors_mentioned": ["Lumo"]})
    monkeypatch.setattr("adpilot.radar.service.last_scan", lambda aid, brand: None)
    text = context.build(context.Context(view="dashboard", brand="northwind", mentions=[]), acct, b)
    # the site read, as facts: products with prices, offers, positioning, audiences, proof
    assert "Arc lamp" in text and "129.00 EUR" in text and "-20% this week" in text
    assert "Quiet light for small rooms" in text and "renters" in text and "4.8 from 212 reviews" in text
    # the profile, defused
    assert "Lamps for small flats" in text and "Handmade" in text and "<b>" not in text
    assert "two-year warranty" in text and "warm" in text
    # markets and languages
    assert "DE" in text and "de" in text
    # the known/unknown line: the site was read (so never ask for a scan), the radar was not
    assert "KNOWN:" in text and "site read" in text and "14 products" in text
    assert "UNKNOWN:" in text and "radar" in text.split("UNKNOWN:")[1][:200]
    assert "<script" not in text and context.estimate_tokens(text) <= 1200

    # no site read yet: KNOWN says so and names the view that gathers it
    b2 = BrandProfile(slug="northwind", name="Northwind", url="https://northwind.example", languages=["en"])
    t2 = context.build(context.Context(view="dashboard", brand="northwind", mentions=[]), acct, b2)
    assert "UNKNOWN:" in t2 and "site" in t2.split("UNKNOWN:")[1] and "SITE FACTS" not in t2


def test_rules_forbid_asking_for_held_data_and_model_error_cards_are_dropped(acct, monkeypatch):
    from adpilot.agent import actions, cards, engine, skills
    from adpilot.agent.context import Context

    rules = engine.CARD_RULES
    assert "never ask the person for" in rules.lower() or "never ask for data" in rules.lower()
    assert '"type":"error"' not in rules                 # the engine alone raises error cards
    kept = actions.prepare([cards.ErrorCard(code="needs_site_scan", fix_view="brand"),
                            cards.TextCard(text="ok")], skills.SKILLS["market"],
                           Context(view="dashboard", brand="northwind", mentions=[]), acct)
    assert [c.type for c in kept] == ["text"]
