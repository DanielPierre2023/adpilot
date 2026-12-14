"""Core data models for AdPilot.

Everything in the system speaks these types: the brand extractor produces a
``BrandProfile``, the generators produce ``AdCopy`` + ``Creative`` bundled into
``AdVariant`` / ``AdSet``, and the autopilot orchestrates ``Campaign`` objects
against live ``Metrics``.

Pydantic v2 is used so every boundary (CLI, API, storage, provider) validates
the same way.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return re.sub(r"-+", "-", value).strip("-") or "brand"


# --------------------------------------------------------------------------- #
# Enums
# --------------------------------------------------------------------------- #
class Platform(str, Enum):
    meta = "meta"          # Facebook + Instagram
    google = "google"      # Search + Display + YouTube
    tiktok = "tiktok"
    linkedin = "linkedin"
    x = "x"                # Twitter/X
    reddit = "reddit"
    amazon = "amazon"

    @property
    def label(self) -> str:
        return {
            "meta": "Meta (Facebook/Instagram)",
            "google": "Google Ads",
            "tiktok": "TikTok Ads",
            "linkedin": "LinkedIn Ads",
            "x": "X (Twitter) Ads",
            "reddit": "Reddit Ads",
            "amazon": "Amazon Ads",
        }[self.value]


class Objective(str, Enum):
    awareness = "awareness"
    traffic = "traffic"
    leads = "leads"
    sales = "sales"
    app_installs = "app_installs"
    engagement = "engagement"
    subscriptions = "subscriptions"


class CreativeFormat(str, Enum):
    square = "square"        # 1:1
    story = "story"          # 9:16
    portrait = "portrait"    # 4:5
    landscape = "landscape"  # 1.91:1


class CampaignStatus(str, Enum):
    draft = "draft"
    scheduled = "scheduled"
    live = "live"
    paused = "paused"
    ended = "ended"


# --------------------------------------------------------------------------- #
# Brand
# --------------------------------------------------------------------------- #
class BrandColor(BaseModel):
    hex: str
    role: str = "accent"  # primary | secondary | accent | bg | fg

    def normalized(self) -> str:
        h = self.hex.strip()
        if not h.startswith("#"):
            h = "#" + h
        return h.lower()


class BrandProfile(BaseModel):
    """The single source of truth about a brand.

    Produced by the extractor (from a URL) or loaded from ``brands.yaml``.
    Everything downstream — copy, creative colours, channel strategy — reads
    from here, so getting this right is 80% of ad quality.
    """
    slug: str
    name: str
    url: str
    tagline: Optional[str] = None
    description: Optional[str] = None
    audience: Optional[str] = None
    tone: list[str] = Field(default_factory=list)
    value_props: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    colors: list[BrandColor] = Field(default_factory=list)
    fonts: list[str] = Field(default_factory=list)
    logo_url: Optional[str] = None
    logo_source: Optional[str] = None    # where the logo came from: img, render, header, icon, manifest, probe, og
    hero_image_url: Optional[str] = None
    languages: list[str] = Field(default_factory=lambda: ["en"])
    default_cta: str = "Learn more"
    default_landing_url: Optional[str] = None
    currency: str = "EUR"
    # free-form extra hints for the copywriter (offers, USPs, banned words...)
    notes: Optional[str] = None
    # Legal / business details pulled from the site (company name, address,
    # contact, VAT/registration, and policy URLs) — used to register and verify
    # the brand on ad platforms (Meta Business, app review). Free-form so new
    # fields don't need a migration; see brand.extractor.extract_business().
    business: dict[str, Any] = Field(default_factory=dict)
    # The brand map (Phase 3): every advertisable section/service/pasted link,
    # each already wired with its own destination URL, purpose, objective, CTA,
    # voice, proof points and language — so a user picks a target and clicks
    # Generate. Free-form dicts (see brand.intelligence.build_brand_map) so this
    # needs no schema migration on the Convex store. Status per target:
    # auto | reviewed | edited.
    targets: list[dict[str, Any]] = Field(default_factory=list)
    # When the brand map was last built, ISO-8601 (None = never mapped).
    mapped_at: Optional[str] = None
    # The site's homepage IS where people act (single-page sites): conversion ads
    # may link to it without a compliance warning.
    homepage_is_action_page: bool = False
    # Compact site intelligence (platform, currency, featured products with real
    # prices, offers, USPs, guarantees, testimonials, FAQs, rating, trust signals);
    # the full catalogue lives in the ``brand_intel`` records collection. See
    # brand.structured.compact_intel().
    site_intel: dict[str, Any] = Field(default_factory=dict)
    # Opt-in visible "AI-generated" label on published captions (EU AI Act Art. 50(4) is
    # the deployer's disclosure duty; off by default, see shield/ai_label.py).
    # ``ai_label_text`` replaces the default wording (max 60 characters).
    ai_label: bool = False
    ai_label_text: Optional[str] = None

    # -- colour helpers (with sensible fallbacks so templates never break) --- #
    def _by_role(self, role: str, fallback: str) -> str:
        for c in self.colors:
            if c.role == role:
                return c.normalized()
        return fallback

    @property
    def primary_color(self) -> str:
        return self._by_role("primary", self.colors[0].normalized() if self.colors else "#0f172a")

    @property
    def secondary_color(self) -> str:
        return self._by_role("secondary", self.primary_color)

    @property
    def accent_color(self) -> str:
        return self._by_role("accent", self.secondary_color)

    @property
    def bg_color(self) -> str:
        return self._by_role("bg", "#0b1120")

    @property
    def fg_color(self) -> str:
        return self._by_role("fg", "#ffffff")


# --------------------------------------------------------------------------- #
# Copy + creative
# --------------------------------------------------------------------------- #
class AdCopy(BaseModel):
    platform: Platform
    headline: str
    primary_text: str
    description: Optional[str] = None
    long_headline: Optional[str] = None
    cta: str = "Learn more"
    angle: str = "benefit"          # benefit | pain | proof | how | offer | curiosity
    variant: str = "A"
    language: str = "en"
    # any per-platform extras (e.g. Google RSA multi-headlines)
    extra: dict[str, Any] = Field(default_factory=dict)


class Creative(BaseModel):
    format: CreativeFormat
    width: int
    height: int
    headline: str
    subhead: Optional[str] = None
    cta: str = "Learn more"
    image_path: Optional[str] = None
    video_path: Optional[str] = None
    template: str = "gradient"


class AdVariant(BaseModel):
    id: str
    platform: Platform
    objective: Objective
    ad_copy: AdCopy                 # named ad_copy (not `copy`) to avoid shadowing BaseModel.copy
    creatives: list[Creative] = Field(default_factory=list)


# Request bounds: one request can never fan out into an unbounded amount of paid work.
MAX_VARIANTS = 6
MAX_PLATFORMS = 6


def _dedupe(items):
    """Order-preserving de-duplication."""
    if items is None:
        return None
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def bounded_list(items, limit: int, what: str):
    """De-duplicate, then refuse more than ``limit`` distinct entries."""
    items = _dedupe(items)
    if items is not None and len(items) > limit:
        raise ValueError(f"at most {limit} {what}")
    return items


class AdRequest(BaseModel):
    """A request to generate one batch of ads for a brand."""
    brand: str = Field(max_length=200)                       # brand slug
    platforms: list[Platform] = Field(default_factory=lambda: [Platform.meta])
    objective: Objective = Objective.traffic
    formats: list[CreativeFormat] = Field(default_factory=lambda: [CreativeFormat.square])
    n_variants: int = Field(2, ge=1, le=MAX_VARIANTS)
    language: str = Field("en", max_length=20)
    landing_url: Optional[str] = Field(None, max_length=2048)
    want_images: bool = True
    want_video: bool = False
    notes: Optional[str] = Field(None, max_length=4000)

    @field_validator("platforms")
    @classmethod
    def _platforms_bounded(cls, v):
        v = bounded_list(v, MAX_PLATFORMS, "platforms")
        if not v:
            raise ValueError("at least one platform")
        return v

    @field_validator("formats")
    @classmethod
    def _formats_bounded(cls, v):
        return bounded_list(v, len(CreativeFormat), "formats")


class AdSet(BaseModel):
    brand: str
    objective: Objective
    variants: list[AdVariant] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utcnow)
    # optional run metadata (e.g. token/EUR cost + account usage after /generate)
    meta: Optional[dict[str, Any]] = None


# --------------------------------------------------------------------------- #
# Campaign + metrics (autopilot)
# --------------------------------------------------------------------------- #
class Metrics(BaseModel):
    impressions: int = 0
    clicks: int = 0
    spend: float = 0.0
    conversions: int = 0
    revenue: float = 0.0

    @property
    def ctr(self) -> float:
        return self.clicks / self.impressions if self.impressions else 0.0

    @property
    def cpc(self) -> float:
        return self.spend / self.clicks if self.clicks else 0.0

    @property
    def cpa(self) -> float:
        return self.spend / self.conversions if self.conversions else 0.0

    @property
    def roas(self) -> float:
        return self.revenue / self.spend if self.spend else 0.0

    def merge(self, other: "Metrics") -> "Metrics":
        return Metrics(
            impressions=self.impressions + other.impressions,
            clicks=self.clicks + other.clicks,
            spend=round(self.spend + other.spend, 2),
            conversions=self.conversions + other.conversions,
            revenue=round(self.revenue + other.revenue, 2),
        )


class Campaign(BaseModel):
    id: str
    brand: str
    platform: Platform
    objective: Objective
    daily_budget: float
    currency: str = "EUR"
    status: CampaignStatus = CampaignStatus.draft
    variant_ids: list[str] = Field(default_factory=list)
    external_id: Optional[str] = None       # id assigned by the ad platform
    adset_ids: list[str] = Field(default_factory=list)   # platform ad set / ad group ids (budgets live here)
    ad_ids: list[str] = Field(default_factory=list)      # platform ad ids
    landing_url: Optional[str] = None
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)
    metrics: Metrics = Field(default_factory=Metrics)
