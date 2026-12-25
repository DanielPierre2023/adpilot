"""The model ladder: which WaveSpeed model does which job, at which price.

Three rungs per category — ``economy`` for simple work, ``standard`` for everyday work,
``premium`` for hero assets — each with the exact WaveSpeed model id and the LIST price
checked on 15 Dec 2026 (promotional discounts ignored, as the margin rule budgets on
list). ``pick(category, complexity)`` returns the rung for a task; ``usd(category, rung,
units)`` prices it. ``ADPILOT_LADDER`` (JSON ``{"category": {"rung": "model id"}}``)
overrides a rung's model without a deploy; an override must be a model the catalogue
knows, so a typo can never route a render to an unpriced endpoint.

Units: ``image`` per picture, ``video``/``avatar``/``lipsync`` per second of output,
``speech`` per 1,000 characters, ``clone`` per clone, ``text`` per 1M tokens (in, out).
Language coverage is what the model's own option list on wavespeed.ai enumerates; a
model that does not list Romanian AND Greek is never on a speech rung (the studio
serves EN/RO/EL/FR/DE). MARKETING_TEAM_PROGRAM.md explains the ladder.
"""
from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass
from typing import Optional

CHECKED = "2026-12-15"
RUNGS = ("economy", "standard", "premium")
COMPLEXITIES = ("simple", "standard", "complex")
COMPLEXITY_RUNG = {"simple": "economy", "standard": "standard", "complex": "premium"}

_MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,60}(?:/[a-z0-9][a-z0-9._-]{0,80}){1,2}$")


@dataclass(frozen=True)
class Model:
    id: str                 # WaveSpeed model id (the URL path after /api/v3/)
    usd: float              # list price per unit (see the module docstring)
    unit: str               # "image" | "second" | "1k_chars" | "clone" | "1m_tokens"
    label: str              # what it is good at, for the operator panel (never shown to tenants)
    usd_out: float = 0.0    # text models: per 1M output tokens
    max_s: int = 0          # per-second models: longest output in seconds (0 = n/a)
    min_s: int = 0          # per-second models: minimum billed seconds
    languages: tuple = ()   # speech models: ISO codes the model's option list enumerates
    resolution: str = ""    # the resolution the price is for


# -- the ladder ------------------------------------------------------------------- #
# Every id below is a real endpoint on wavespeed.ai/models/<id> (checked CHECKED).
LADDER: dict[str, dict[str, Model]] = {
    # stills from a prompt
    "image": {
        "economy": Model("wavespeed-ai/z-image/turbo", 0.005, "image",
                         "photoreal, sub-second, cheapest", resolution="1536"),
        "standard": Model("bytedance/seedream-v5.5", 0.02, "image",
                          "photoreal, transparent PNG, 15 aspect ratios", resolution="1k"),
        "premium": Model("google/nano-banana-3/text-to-image", 0.054, "image",
                         "brand and product consistency, up to 8K", resolution="2k"),
    },
    # stills that must keep a product, a face or a layout (reference images in)
    "image_edit": {
        "economy": Model("bytedance/seedream-v5.0-flash/edit", 0.027, "image",
                         "fast edit, up to 10 references", resolution="1k-2k"),
        "standard": Model("bytedance/seedream-v5.5/edit", 0.0276, "image",
                          "consistent multi-turn edits, 10 references", resolution="1k"),
        "premium": Model("google/nano-banana-3/edit", 0.0558, "image",
                         "identity kept across 14 references, transparent", resolution="2k"),
    },
    # posters and typographic ads (text must render)
    "typography": {
        "economy": Model("black-forest-labs/flux-3.1-image/text-to-image", 0.015, "image",
                         "typography, fast mode", resolution="1K"),
        "standard": Model("black-forest-labs/flux-3.1-image/text-to-image", 0.03, "image",
                          "typography, bounding-box layout control", resolution="1K quality"),
        "premium": Model("openai/gpt-image-2.6-sunburst/text-to-image", 0.05, "image",
                         "finished ads with copy: every label legible (Arena #1, Nov 2026)",
                         resolution="1k medium"),
    },
    # footage from a still (the storyboard's shots)
    "video": {
        "economy": Model("wavespeed-ai/minimax-h3/image-to-video", 0.04, "second",
                         "native audio, 3-15 s", max_s=15, min_s=3, resolution="480p"),
        "standard": Model("alibaba/wan-3.0/image-to-video", 0.09, "second",
                          "2-30 s, optional audio, first/last frame", max_s=30, min_s=2,
                          resolution="720p"),
        "premium": Model("bytedance/seedance-2.5/image-to-video", 0.324, "second",
                         "director-level camera and lighting, native A/V", max_s=30, min_s=4,
                         resolution="720p"),
    },
    # true 1080p and 4K hero footage
    "video_hd": {
        "economy": Model("alibaba/wan-3.0/image-to-video", 0.18, "second",
                         "1080p, 2-30 s", max_s=30, min_s=2, resolution="1080p"),
        "standard": Model("kwaivgi/kling-v4.0/image-to-video", 0.2115, "second",
                          "true 1080p, up to 8 keyframes, 30 s", max_s=30, min_s=3,
                          resolution="1080p"),
        "premium": Model("kwaivgi/kling-v4.0/image-to-video", 0.4941, "second",
                         "4K, keyframes", max_s=30, min_s=3, resolution="4K"),
    },
    # re-shoot or restyle existing footage (input + output seconds are billed)
    "video_edit": {
        "economy": Model("wavespeed-ai/minimax-h3/video-edit", 0.05, "second",
                         "input + output seconds", max_s=15, min_s=3, resolution="768p"),
        "standard": Model("alibaba/wan-3.0/video-edit", 0.09, "second",
                          "input + output seconds, 15 s in", max_s=30, min_s=2,
                          resolution="720p"),
        "premium": Model("bytedance/seedance-2.5/video-edit", 0.396, "second",
                         "flagship restyle", max_s=30, min_s=4, resolution="720p"),
    },
    # a portrait + speech -> the person saying it
    "avatar": {
        "economy": Model("wavespeed-ai/infinitetalk-fast", 0.015, "second",
                         "long-form talking head, 10 min cap", max_s=600, min_s=3),
        "standard": Model("heygen/avatar-iv", 0.045, "second",
                          "expression control, backgrounds, 1080p", max_s=600, min_s=1,
                          resolution="1080p"),
        "premium": Model("bytedance/omni-human-2.0", 0.10, "second",
                         "natural body motion", max_s=300, min_s=4),
    },
    # new speech on existing footage (dubbing, re-takes)
    "lipsync": {
        "economy": Model("wavespeed-ai/latentsync", 0.01, "second", "cheapest lip-sync",
                         max_s=600, min_s=3),
        "standard": Model("bytedance/lipsync/audio-to-video", 0.03, "second", "clean lip-sync",
                          max_s=600, min_s=3),
        "premium": Model("sync/lipsync-2-pro", 0.105, "second", "studio-grade", max_s=300, min_s=1),
    },
    # text -> speech; every rung lists EN, RO, EL, FR and DE on its WaveSpeed option list
    "speech": {
        "economy": Model("heygen/voice/turbo", 0.005, "1k_chars", "39 languages, instant clone",
                         languages=("en", "ro", "el", "fr", "de")),
        "standard": Model("bytedance/seed-speech-tts-3.0", 0.03, "1k_chars",
                          "100+ languages, emotion tags, ~2 s", languages=("en", "ro", "el", "fr", "de")),
        "premium": Model("minimax/speech-2.8-hd", 0.10, "1k_chars", "HD, 40 languages",
                         languages=("en", "ro", "el", "fr", "de")),
    },
    # a person's own voice; the economy rung is the same model as speech, with reference audio
    "clone": {
        "economy": Model("heygen/voice/turbo", 0.0, "clone", "instant clone from reference audio",
                         languages=("en", "ro", "el", "fr", "de")),
        "standard": Model("heygen/voice", 0.0, "clone", "instant clone, HeyGen Voice quality",
                          languages=("en", "ro", "el", "fr", "de")),
        "premium": Model("minimax/voice-clone", 1.60, "clone", "one-time clone, then HD speech",
                         languages=("en", "ro", "el", "fr", "de")),
    },
    # language models on WaveSpeed's OpenAI-compatible gateway (failover for the house chain)
    "text": {
        "economy": Model("openai/gpt-6-luna", 0.10, "1m_tokens", "extraction, captions, hashtags",
                         usd_out=0.50),
        "standard": Model("anthropic/claude-sonnet-5.5", 2.0, "1m_tokens", "copy, briefs, storyboards",
                          usd_out=10.0),
        "premium": Model("anthropic/claude-opus-5.5", 4.0, "1m_tokens",
                         "positioning, big idea, plans, judge", usd_out=20.0),
    },
}

CATEGORIES = tuple(LADDER)
LLM_GATEWAY = "https://llm.wavespeed.ai/v1"
REQUIRED_LANGS = ("en", "ro", "el", "fr", "de")


def known() -> set[str]:
    """Every model id the catalogue prices."""
    return {m.id for rungs in LADDER.values() for m in rungs.values()}


def _overrides() -> dict[str, dict[str, str]]:
    raw = os.environ.get("ADPILOT_LADDER", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _lookup(model_id: str) -> Optional[Model]:
    for rungs in LADDER.values():
        for m in rungs.values():
            if m.id == model_id:
                return m
    return None


def rung_for(complexity: str) -> str:
    """The rung a task complexity maps to (unknown -> standard)."""
    return COMPLEXITY_RUNG.get(complexity or "", "standard")


def pick(category: str, complexity: str = "standard") -> Model:
    """The model for ``category`` at ``complexity`` (simple / standard / complex), honouring
    an ``ADPILOT_LADDER`` override only when it names a model the catalogue prices."""
    rungs = LADDER.get(category)
    if rungs is None:
        raise ValueError(f"unknown category {category!r}")
    rung = rung_for(complexity)
    model = rungs[rung]
    over = _overrides().get(category, {})
    if isinstance(over, dict):
        want = over.get(rung)
        if isinstance(want, str) and _MODEL_RE.match(want):
            alt = _lookup(want)
            if alt is not None:
                return alt
    return model


def usd(category: str, complexity: str = "standard", units: float = 1.0, *,
        tokens_out: float = 0.0) -> float:
    """List-price cost of ``units`` of ``category`` at ``complexity``: pictures, seconds
    (minimum billed seconds applied), thousands of characters, clones, or millions of
    input tokens (``tokens_out`` in millions for text)."""
    m = pick(category, complexity)
    n = max(0.0, float(units))
    if m.unit == "second":
        n = max(n, float(m.min_s))
        if m.max_s:
            n = min(n, float(m.max_s))
        # WaveSpeed bills these two presenters per started second per request.
        if m.id in {"heygen/avatar-iv", "bytedance/omni-human-2.0"}:
            n = math.ceil(n)
    cost = m.usd * n
    if m.unit == "1m_tokens":
        cost += m.usd_out * max(0.0, float(tokens_out))
    return round(cost, 6)


def ladder() -> list[dict]:
    """The whole ladder as plain dicts (operator panel; never for tenants)."""
    out = []
    for cat, rungs in LADDER.items():
        for rung in RUNGS:
            m = rungs[rung]
            out.append({"category": cat, "rung": rung, "model": m.id, "usd": m.usd,
                        "unit": m.unit, "label": m.label, "resolution": m.resolution,
                        "max_s": m.max_s, "min_s": m.min_s, "languages": list(m.languages),
                        "checked": CHECKED})
    return out
