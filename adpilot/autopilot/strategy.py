"""Channel strategy: brand + objective + budget -> a channel plan.

Rules-based and transparent (no black box): classify the brand, pick a channel
mix, split the daily budget by weight, and cap each channel at the spend guard.
Swap in an ML/bandit allocator later behind the same function signature.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..models import BrandProfile, Objective, Platform
from ..platforms.registry import supported_platforms

# category -> {platform: weight}. Only supported publishers are used.
_MIX: dict[str, dict[Platform, float]] = {
    "b2b_services": {Platform.linkedin: 0.50, Platform.google: 0.40, Platform.meta: 0.10},
    "education": {Platform.meta: 0.40, Platform.google: 0.30, Platform.tiktok: 0.20, Platform.linkedin: 0.10},
    "media": {Platform.meta: 0.55, Platform.google: 0.45},
    "lifestyle": {Platform.meta: 0.55, Platform.google: 0.30, Platform.linkedin: 0.15},
    "general": {Platform.meta: 0.50, Platform.google: 0.50},
}


@dataclass
class ChannelPlan:
    platform: Platform
    daily_budget: float
    objective: Objective


def classify(brand: BrandProfile) -> str:
    text = " ".join([
        brand.name, brand.description or "", brand.audience or "",
        " ".join(brand.products), " ".join(brand.keywords), " ".join(brand.tone),
    ]).lower()

    def has(*words: str) -> bool:
        # whole-word match so "learn" doesn't fire on "machine learning"
        return any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words)

    if has("course", "academy", "learn", "curriculum", "lecture", "training"):
        return "education"
    if has("news", "journalism", "magazine", "times", "editorial", "reader", "newsroom"):
        return "media" if has("news", "journalism", "times", "newsroom") else "lifestyle"
    if has("consulting", "engineering", "development firm", "agency", "b2b", "enterprise") or \
       has("founder", "cto", "ciso", "product leader"):
        return "b2b_services"
    if has("lifestyle", "property", "relocation", "travel", "luxury"):
        return "lifestyle"
    return "general"


def plan_channels(
    brand: BrandProfile,
    objective: Objective,
    total_daily_budget: float,
    max_per_channel: float | None = None,
    platforms: list[Platform] | None = None,
) -> list[ChannelPlan]:
    category = classify(brand)
    mix = _MIX.get(category, _MIX["general"])
    if platforms:
        mix = {p: mix.get(p, 0.0) for p in platforms}
        if not any(mix.values()):  # requested platforms not in mix -> even split
            mix = {p: 1.0 for p in platforms}
    supported = set(supported_platforms())
    mix = {p: w for p, w in mix.items() if p in supported and w > 0}
    total_w = sum(mix.values()) or 1.0

    plans: list[ChannelPlan] = []
    for platform, weight in mix.items():
        budget = round(total_daily_budget * weight / total_w, 2)
        if max_per_channel:
            budget = min(budget, max_per_channel)
        plans.append(ChannelPlan(platform=platform, daily_budget=budget, objective=objective))
    return plans
