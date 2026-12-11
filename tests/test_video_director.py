"""The video director (Phase 5): brief -> storyboard -> master prompt -> QA."""
from __future__ import annotations

from adpilot.generate.video_director import direct_video
from adpilot.models import BrandProfile, Objective, Platform


def _brand():
    return BrandProfile(
        slug="tt", name="Transilvania Times", url="https://transilvaniatimes.com",
        languages=["ro"], tone=["trusted", "local", "warm"],
        value_props=["Daily local edition", "Independent newsroom", "Free to read"],
        tagline="Your morning read",
    )


_TARGET = {
    "label": "Buletin informativ",
    "destination_url": "https://transilvaniatimes.com/newsletter",
    "purpose": "Grow the free email subscriber base", "objective": "subscriptions",
    "cta": "Abonează-te", "voice": {"adjectives": ["trusted", "local", "warm"]},
    "proof_points": ["Ediție zilnică", "Independent", "Gratuit"], "languages": ["ro"],
}


def test_offline_spec_is_complete():
    spec = direct_video(_brand(), target=_TARGET, platform=Platform.meta,
                        objective=Objective.subscriptions, language="ro",
                        user_brief={"message": "Promovează ediția de weekend"},
                        duration=15, router=None)
    assert spec["source"] == "offline"
    assert spec["brief"]["concept"]
    assert spec["aspect"] == "9:16" and spec["duration_s"] == 15
    assert len(spec["storyboard"]["beats"]) >= 3
    assert spec["master_prompt"]["shots"]                       # generated shots
    assert spec["scenes"]                                       # fallback-render scenes


def test_user_brief_overrides_concept():
    spec = direct_video(_brand(), target=_TARGET, platform=Platform.meta,
                        language="ro", user_brief={"message": "Ediția de weekend"},
                        duration=12, router=None)
    assert "weekend" in spec["brief"]["concept"].lower()


def test_end_card_carries_destination():
    spec = direct_video(_brand(), target=_TARGET, platform=Platform.meta,
                        language="ro", duration=15, router=None)
    ec = spec["brief"]["end_card"]
    assert ec["destination_url"].endswith("/newsletter")
    assert ec["cta_label"] == "Abonează-te"
    assert spec["qa"]["verdict"] == "pass"


def test_qa_blocks_homepage_end_card():
    # the brand map has a real newsletter page, so a homepage end card is blocked
    brand = _brand()
    brand.targets = [dict(_TARGET)]
    bad = dict(_TARGET, destination_url="https://transilvaniatimes.com")
    spec = direct_video(brand, target=bad, platform=Platform.meta,
                        language="ro", duration=12, router=None)
    assert spec["qa"]["verdict"] == "block"
    assert any("homepage" in b for b in spec["qa"]["blocks"])


def test_qa_warns_on_homepage_end_card_without_better_page():
    bad = dict(_TARGET, destination_url="https://transilvaniatimes.com")
    spec = direct_video(_brand(), target=bad, platform=Platform.meta,
                        language="ro", duration=12, router=None)
    assert spec["qa"]["verdict"] == "revise"
    assert any("homepage" in i for i in spec["qa"]["issues"])


def test_aspect_defaults_by_platform():
    s_meta = direct_video(_brand(), platform=Platform.meta, language="en", router=None)
    s_li = direct_video(_brand(), platform=Platform.linkedin, language="en", router=None)
    assert s_meta["aspect"] == "9:16"
    assert s_li["aspect"] == "1:1"


def test_qa_uses_requested_conversion_objective():
    # CTA text that does not look like a conversion must not relax the check
    brand = _brand()
    brand.targets = [dict(_TARGET)]
    bad = dict(_TARGET, destination_url="https://transilvaniatimes.com", cta="Citește")
    spec = direct_video(brand, target=bad, platform=Platform.meta,
                        language="ro", duration=12, router=None)
    assert spec["qa"]["verdict"] == "block"
