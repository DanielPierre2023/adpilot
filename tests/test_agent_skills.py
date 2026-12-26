"""The Agent's closed skill catalogue, its card models and the cost caps
(adpilot/agent/skills.py, cards.py, costs.py)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from adpilot import specialists
from adpilot.agent import cards, costs, skills

ROOT = Path(__file__).resolve().parent.parent


def test_every_skill_names_known_council_roles():
    assert set(skills.SKILLS) == {"market", "competitors", "audience", "copy", "analysis", "virality",
                                  "variator", "recreate", "brief", "localize"}
    for sid, sk in skills.SKILLS.items():
        assert sk.id == sid and sk.label_key == f"ag2.skill.{sid}"
        assert sk.roles and set(sk.roles) <= set(specialists.ROLES), sid
        assert 40 <= len(sk.instruction) <= 600, sid
        assert sk.min_plan in ("free", "creator", "business", "agency", "agency_pro", "enterprise")
        assert sk.phase in (2, 3)
    assert skills.SKILLS["copy"].roles[:2] == ("copy", "linguist")


def test_phase_two_skills_are_read_only():
    for sk in skills.SKILLS.values():
        assert sk.read_only == (sk.phase == 2), sk.id
    assert {s.id for s in skills.SKILLS.values() if not s.read_only} == {"variator", "recreate", "brief", "localize"}


def test_for_plan_filters_on_the_plan_ladder():
    free = [s.id for s in skills.for_plan("free")]
    business = [s.id for s in skills.for_plan("business")]
    assert free and set(free) <= set(business)
    assert skills.for_plan("owner") == skills.for_plan("enterprise")
    with pytest.raises(ValueError):
        skills.for_plan("platinum")


def test_suggestions_only_name_registered_views_and_skills():
    src = (ROOT / "adpilot" / "api" / "static").glob("ext/*.js")
    ext_views = set()
    for f in src:
        ext_views |= {"ext-" + m for m in re.findall(r"registerView\(\{ id: '([a-z0-9-]+)'", f.read_text("utf-8"))}
    shell = (ROOT / "adpilot" / "api" / "studio.html").read_text("utf-8")
    core = set(re.search(r"const CORE_VIEWS=\[([^\]]+)\]", shell).group(1).replace("'", "").split(","))
    assert set(skills.SUGGESTIONS) == {"dashboard", "studio", "ext-video", "ext-calendar", "ext-ip-radar",
                                       "ext-ag-clients", "ext-engage"}
    for view, items in skills.SUGGESTIONS.items():
        assert view in core | ext_views, view
        assert 1 <= len(items) <= 3
        for sid, key in items:
            assert sid in skills.SKILLS and key.startswith("ag2.sug."), (view, sid, key)


def test_card_union_rejects_unknown_type():
    ta = TypeAdapter(cards.Card)
    text = ta.validate_python({"type": "text", "text": "Hello"})
    assert isinstance(text, cards.TextCard)
    lst = ta.validate_python({"type": "list", "title": "Angles", "items": ["a", "b"]})
    assert isinstance(lst, cards.ListCard)
    draft = ta.validate_python({"type": "draft", "title": "H", "body": "Buy", "copy_key": "headline"})
    assert isinstance(draft, cards.DraftCard)
    err = ta.validate_python({"type": "error", "code": "agent_no_answer", "fix_view": None})
    assert isinstance(err, cards.ErrorCard) and err.fix_view is None
    for bad in ({"type": "image", "url": "x"}, {"type": "list", "title": "t", "items": ["x"] * 13},
                {"type": "draft", "title": "t", "body": "b", "copy_key": "slogan"},
                {"type": "text", "text": 5}, {"type": "text", "text": "x", "extra": 1}):
        with pytest.raises(ValidationError):
            ta.validate_python(bad)
    assert cards.CARD_SCHEMA.get("oneOf") or cards.CARD_SCHEMA.get("discriminator")
    assert "text" in cards.CARDS_SCHEMA["$defs"]["TextCard"]["properties"]


def test_worst_exchange_usd_matches_list_prices():
    from adpilot.providers import costs as prices
    s = costs.settings()
    c = costs.STANDARD_CAPS
    main, _ = prices.llm_cost(s.anthropic_model, tokens_in=c["dynamic"], tokens_out=c["out"], cache_write=c["prefix"])
    route, _ = prices.llm_cost(s.anthropic_fast_model, tokens_in=c["dynamic"] + costs.ROUTING["prompt"],
                               tokens_out=costs.ROUTING["out"])
    who, usd = costs.worst_exchange_usd("standard")
    assert who == s.anthropic_model and usd == pytest.approx(main + route, abs=1e-6)
    _, mx = costs.worst_exchange_usd("maxim")
    assert mx > usd
    with pytest.raises(ValueError):
        costs.worst_exchange_usd("ultra")


def test_model_for_never_climbs_for_standard():
    class R:
        configs = [type("C", (), {"model": "a-cheap-model", "api_key": "k"})()]
    assert costs.model_for("standard", R()) == "a-cheap-model"
    assert costs.model_for("maxim", R()) == (costs.settings().agent_maxim_model or "a-cheap-model")
    assert costs.model_for("standard", None) == costs.settings().anthropic_model
