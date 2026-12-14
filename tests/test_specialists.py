"""The creative council (adpilot/specialists.py): every specialist is defined, the bar
and the linguist's notes compose deterministically, and every LLM prompt in the product
carries the council."""
from __future__ import annotations

import pytest

from adpilot import specialists as SP

EXPECTED_ROLES = {"brand", "strategy", "seo", "social", "budget", "copy", "market", "linguist", "art",
                  "film", "cartoon", "presenter", "critic"}


def test_every_specialist_the_brief_asks_for_exists_and_is_substantial():
    assert set(SP.ROLES) == EXPECTED_ROLES
    for name, text in SP.ROLES.items():
        assert len(text) > 200, name
        assert text.split(":")[0].isupper() or text.split(" (")[0].isupper(), name     # the role's title


def test_the_bar_demands_nothing_common_a_story_and_truth_and_bans_the_cliches():
    bar = SP.BAR.lower()
    for phrase in ("nothing common", "a story with a relief", "specific beats impressive", "truth",
                   "native", "fit", "banned"):
        assert phrase in bar, phrase
    for cliche in ("cutting-edge", "game-changer", "unlock", "seamless", "world-class", "delve", "leverage"):
        assert cliche in SP.CLICHES and cliche in SP.BAR


def test_council_composes_deterministically_and_in_a_fixed_order():
    a = SP.council("art", "brand", "copy", language="ro", task="x", story="image", platform="meta")
    b = SP.council("copy", "art", "brand", language="ro", task="x", story="image", platform="meta")
    assert a == b                                           # prompt-cache stable whatever the call order
    assert SP.roles_in(a) == ["brand", "copy", "linguist", "art", "critic"]   # the linguist joins with a language; the board always
    assert a.index(SP.ROLES["brand"]) < a.index(SP.ROLES["copy"]) < a.index(SP.ROLES["art"])
    assert a.index(SP.BAR) < a.index("LANGUAGE — ") < a.index("STORY (image)") < a.index("PLATFORM — ")
    assert a.rstrip().endswith("THIS TASK: x")
    assert SP.council("nonsense") and SP.roles_in(SP.council("nonsense")) == ["critic"]


@pytest.mark.parametrize("lang", ["en", "ro", "el", "fr", "de"])
def test_the_linguist_has_notes_for_every_offered_language(lang):
    rule = SP.language_rule(lang)
    assert rule is not SP._GENERIC_RULE and len(rule) > 120
    assert SP.language_rule(lang + "-XX") == rule                 # BCP-47 regions resolve to the language


def test_romanian_and_greek_notes_name_their_known_pitfalls():
    assert "ș" in SP.language_rule("ro") and "cedilla" in SP.language_rule("ro")
    assert "tonos" in SP.language_rule("el") and "Greeklish" in SP.language_rule("el")
    assert SP.language_rule("xx") == SP._GENERIC_RULE


def test_story_and_virality_rules_cover_every_medium_and_platform():
    for kind in ("image", "video", "cartoon", "copy"):
        assert "relief" in SP.story_rules(kind) or "payoff" in SP.story_rules(kind), kind
    from adpilot.models import Platform

    for p in Platform:
        assert SP.virality_rules(p).lower().startswith(p.value[:2].lower()), p
    assert SP.virality_rules(None) == SP.virality_rules("meta")


def test_presenter_direction_keeps_the_users_words_first():
    d = SP.presenter_direction("  wink at  the end ")
    assert d.startswith("wink at the end ") and "lips exactly on every word" in d
    assert SP.presenter_direction("") == SP.PRESENTER_DIRECTION


# --------------------------------------------------------------------------- #
# every prompt in the product carries the council
# --------------------------------------------------------------------------- #
def _prompts() -> dict[str, str]:
    from adpilot import planner
    from adpilot.brand import extractor, intelligence, structured
    from adpilot.expand import transcreate
    from adpilot.generate import copy as copy_mod
    from adpilot.generate import director, video_director
    from adpilot.models import BrandProfile, Objective, Platform
    from adpilot.radar import angles
    from adpilot.score import judge
    from adpilot.platforms.specs import get_spec

    brand = BrandProfile(slug="acme", name="Acme", url="https://acme.test", value_props=["Ships in 2 days"])
    copy_sys, _ = copy_mod._llm_prompt(brand, get_spec(Platform.meta), Objective.sales, 2, "ro")
    return {
        "copy": copy_sys,
        "director": director.director_system("de", "tiktok"),
        "critic": director.critic_system("el"),
        "video": video_director.oneshot_system("fr", "meta"),
        "video_brief": video_director.VIDEO_BRIEF_SYSTEM,
        "storyboard": video_director.STORYBOARD_SYSTEM,
        "master": video_director.MASTER_SYSTEM,
        "transcreate": transcreate.system_for("ro"),
        "planner": planner.PLANNER_SYSTEM,
        "brand_analysis": extractor._ANALYZE_SYSTEM,
        "target_intel": intelligence.TARGET_INTEL_SYSTEM,
        "site_intel": structured.SITE_INTEL_SYSTEM,
        "radar": angles._SYSTEM,
        "counter": angles._COUNTER_SYSTEM,
        "judge": judge.system_for("de"),
    }


def test_every_llm_prompt_carries_the_council_and_the_bar():
    for name, system in _prompts().items():
        assert "creative council" in system and SP.BAR in system, name
        assert "critic" in SP.roles_in(system), name           # the review board signs everything
        assert "THIS TASK:" in system, name


def test_the_right_specialists_sit_at_each_table():
    p = _prompts()
    assert {"brand", "art", "copy", "social", "linguist"} <= set(SP.roles_in(p["director"]))
    assert {"film", "art", "copy"} <= set(SP.roles_in(p["video"]))
    assert {"budget", "strategy", "market"} <= set(SP.roles_in(p["planner"]))
    assert {"seo", "brand"} <= set(SP.roles_in(p["brand_analysis"])) and "seo" in SP.roles_in(p["site_intel"])
    assert {"market", "linguist"} <= set(SP.roles_in(p["transcreate"]))
    assert "market" in SP.roles_in(p["radar"]) and "market" in SP.roles_in(p["counter"])
    # the linguist's note follows the language of the call
    assert "ș" in p["copy"] and "ß" in p["director"] and "tonos" in p["critic"] and "«" in p["video"]
    assert "TikTok:" in p["director"] and "Meta:" in p["video"]


def test_prompts_are_cache_stable_per_language_and_platform():
    from adpilot.generate import director

    assert director.director_system("ro", "meta") == director.director_system("ro", "meta")
    assert director.director_system("ro", "meta") != director.director_system("de", "meta")
    assert director.DIRECTOR_SYSTEM == director.director_system()


def test_the_critic_raises_the_bar_to_eight(monkeypatch):
    """A concept scored 7 (what a competent agency would write) is rewritten, not kept."""
    from adpilot.generate import director as D
    from adpilot.models import BrandProfile, Objective, Platform
    from adpilot.providers.llm import LLMConfig, LLMRouter

    class _Client:
        def __init__(self):
            self.n = 0

        def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
            self.n += 1
            if self.n == 1:
                return {"concepts": [
                    {"angle": "benefit", "funnel_role": "hook", "format": "single_image", "headline": "Fine",
                     "primary_text": "Fine body.", "description": "d", "cta": "Learn More",
                     "overlay_lines": {"kicker": "k", "headline": "h", "subhead": "s"}, "scene": "s",
                     "image_prompt": "p", "hashtags": []}]}
            return {"reviews": [{"index": 0, "score": 7.0, "issues": ["common"], "headline": "Ships in 2 days",
                                 "primary_text": "", "description": ""}]}

    cli = _Client()
    monkeypatch.setattr(LLMRouter, "chat_json", lambda self, *a, **k: cli.chat_json(*a, **k))
    router = LLMRouter([LLMConfig(provider="openai", api_key="k", model="m")])
    monkeypatch.delenv("ADPILOT_DIRECTOR_CRITIQUE", raising=False)
    out = D.direct_campaign(BrandProfile(slug="a", name="A", url="https://a.test"), Platform.meta,
                            Objective.traffic, 1, "en", router=router)
    assert out[0]["headline"] == "Ships in 2 days" and out[0]["review_score"] == 7.0
