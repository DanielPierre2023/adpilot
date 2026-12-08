"""Creative director v2 — target-aware, mixed-format, native overlay (Phase 3)."""
from __future__ import annotations

from adpilot.generate.director import _FORMATS, _ROLES, direct_campaign
from adpilot.models import BrandProfile, Objective, Platform


def _brand():
    return BrandProfile(
        slug="tt", name="Transilvania Times", url="https://transilvaniatimes.com",
        languages=["ro"], tone=["trusted", "local", "warm"],
        value_props=["Daily local edition", "Independent newsroom", "Free to read"],
        tagline="Your morning read",
    )


_TARGET = {
    "key": "newsletter", "label": "Buletin informativ",
    "destination_url": "https://transilvaniatimes.com/newsletter",
    "objective": "subscriptions", "cta": "Subscribe",
    "voice": {"adjectives": ["trusted", "local"], "do": "neighbourly", "dont": "hype"},
    "proof_points": ["Daily", "Independent", "Free"], "languages": ["ro"],
}


def test_offline_concepts_have_new_fields():
    cs = direct_campaign(_brand(), Platform.meta, Objective.subscriptions, n=4,
                         language="ro", target=_TARGET, router=None)
    assert len(cs) == 4
    for c in cs:
        assert c["funnel_role"] in _ROLES
        assert c["format"] in _FORMATS
        assert isinstance(c["overlay_lines"], dict)
        assert {"kicker", "headline", "subhead"} <= set(c["overlay_lines"])
        assert c["cta"] == "Subscribe"          # the target's CTA wins


def test_set_ladders_the_funnel():
    cs = direct_campaign(_brand(), Platform.meta, Objective.subscriptions, n=4,
                         language="ro", target=_TARGET, router=None)
    roles = {c["funnel_role"] for c in cs}
    # a 4-ad set should span more than one funnel stage
    assert len(roles) >= 2


def test_target_objective_overrides_request():
    # even if the request says traffic, a subscriptions target drives subscriptions
    cs = direct_campaign(_brand(), Platform.meta, Objective.traffic, n=2,
                         language="ro", target=_TARGET, router=None)
    assert cs[0]["cta"] == "Subscribe"


def test_backward_compatible_without_target():
    cs = direct_campaign(_brand(), Platform.meta, Objective.traffic, n=3, language="en")
    assert len(cs) == 3
    assert all("format" in c and "overlay_lines" in c for c in cs)
