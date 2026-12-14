"""The model ladder (adpilot/providers/catalog.py): three priced rungs per category,
complexity routing, safe overrides, language coverage for speech, and the invariant
that a rung never costs more than the one above it."""
from __future__ import annotations

import json

import pytest

from adpilot.providers import catalog as C


def test_every_category_has_three_rungs_with_real_ids_and_prices():
    for cat, rungs in C.LADDER.items():
        assert tuple(rungs) == C.RUNGS, cat
        for rung, m in rungs.items():
            assert C._MODEL_RE.match(m.id), (cat, rung, m.id)
            assert m.usd >= 0 and m.unit in ("image", "second", "1k_chars", "clone", "1m_tokens")
            assert m.label


def test_rungs_are_ordered_by_price():
    """Economy is never dearer than standard, standard never dearer than premium (so
    'cheapest model for simple work' holds by construction)."""
    for cat, rungs in C.LADDER.items():
        e, s, p = (rungs[r].usd for r in C.RUNGS)
        assert e <= s <= p, (cat, e, s, p)


def test_complexity_routes_to_the_expected_rung():
    assert C.pick("text", "simple").id == "openai/gpt-6-luna"
    assert C.pick("text", "standard").id == "anthropic/claude-sonnet-5.5"
    assert C.pick("text", "complex").id == "anthropic/claude-opus-5.5"
    assert C.pick("image", "simple").id == "wavespeed-ai/z-image/turbo"
    assert C.pick("image", "complex").id.startswith("google/nano-banana-3")
    assert C.pick("avatar", "simple").id == "wavespeed-ai/infinitetalk-fast"
    # unknown complexity falls back to standard, unknown category is an error
    assert C.pick("video", "whatever").id == C.LADDER["video"]["standard"].id
    with pytest.raises(ValueError):
        C.pick("hologram")


def test_speech_rungs_cover_the_five_studio_languages():
    for cat in ("speech", "clone"):
        for m in C.LADDER[cat].values():
            assert set(C.REQUIRED_LANGS) <= set(m.languages), (cat, m.id)


def test_usd_applies_minimum_and_maximum_seconds_and_text_output_tokens():
    # 1 s on a 3 s-minimum avatar model bills 3 s
    assert C.usd("avatar", "simple", 1) == pytest.approx(0.015 * 3)
    # 1,000 s on a 600 s-cap model bills 600 s
    assert C.usd("avatar", "simple", 1000) == pytest.approx(0.015 * 600)
    # pictures are flat
    assert C.usd("image", "simple", 10) == pytest.approx(0.05)
    # text: 1M in + 1M out on the economy rung
    assert C.usd("text", "simple", 1, tokens_out=1) == pytest.approx(0.60)
    assert C.usd("speech", "standard", 2.5) == pytest.approx(0.075)
    assert C.usd("video", "standard", 0) == pytest.approx(0.09 * 2)


def test_override_only_accepts_a_model_the_catalogue_prices(monkeypatch):
    monkeypatch.setenv("ADPILOT_LADDER", json.dumps({"image": {"economy": "bytedance/seedream-v5.5"}}))
    assert C.pick("image", "simple").id == "bytedance/seedream-v5.5"
    # a model nobody priced is ignored (never route to an unpriced endpoint)
    monkeypatch.setenv("ADPILOT_LADDER", json.dumps({"image": {"economy": "evil/unknown-model"}}))
    assert C.pick("image", "simple").id == "wavespeed-ai/z-image/turbo"
    # garbage is ignored
    monkeypatch.setenv("ADPILOT_LADDER", "not json")
    assert C.pick("image", "simple").id == "wavespeed-ai/z-image/turbo"
    monkeypatch.setenv("ADPILOT_LADDER", json.dumps({"image": {"economy": "../../etc"}}))
    assert C.pick("image", "simple").id == "wavespeed-ai/z-image/turbo"


def test_ladder_listing_is_operator_data_with_the_check_date():
    rows = C.ladder()
    assert len(rows) == len(C.LADDER) * 3
    assert all(r["checked"] == C.CHECKED for r in rows)
    assert {r["category"] for r in rows} == set(C.CATEGORIES)


def test_the_video_chain_already_prices_what_the_ladder_prices():
    """The existing WaveSpeed video provider's per-second table must not contradict the
    catalogue for the models both know (one source of truth drifting is how margins break)."""
    from adpilot.providers.video_router import WaveSpeedProvider as W

    # OmniHuman 2.0 is the premium avatar rung in both places
    assert W.AVATAR_USD["omni-human"] == C.LADDER["avatar"]["premium"].usd
    assert W.USD["minimax"]["480p"] <= C.LADDER["video"]["economy"].usd
