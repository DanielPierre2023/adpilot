"""Request bodies for the HTTP API (responses reuse the core models)."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from ..models import (MAX_PLATFORMS, MAX_VARIANTS, AdRequest, CreativeFormat, Objective, Platform,
                      bounded_list)
from ..providers.llm import MAX_REQUEST_LLM_CONFIGS, LLMConfig

_LLMList = Optional[list[LLMConfig]]


def _llm_bounded(v):
    if v is not None and len(v) > MAX_REQUEST_LLM_CONFIGS:
        raise ValueError(f"at most {MAX_REQUEST_LLM_CONFIGS} llm configs")
    return v


def _web_url(v):
    from ..brand.urls import web_url_field

    return web_url_field(v)


def _abs_url(v):
    from ..brand.urls import web_url_field

    return web_url_field(v, normalize=True)


_GALLERY_REF = re.compile(r"^/gallery/[A-Za-z0-9_-]{8,128}(?:\.(?:png|jpe?g|webp))?$")


class ExtractRequest(BaseModel):
    url: str = Field(max_length=2048)
    sample_image: bool = True

    @field_validator("url")
    @classmethod
    def _url_ok(cls, v):
        return _web_url(v)


class GenerateRequest(AdRequest):
    # Optional per-request LLM chain so your backend can plug in keys and rotate
    # providers. Tried in order; first success wins. Keys are never persisted.
    llm: _LLMList = None
    # Optional category/product focus (e.g. "The Saturday Letter") so a campaign
    # targets one section of the brand rather than the brand as a whole.
    focus: Optional[str] = Field(None, max_length=300)
    # Language to write in. None -> the brand's own primary language (so a Romanian
    # paper gets Romanian ads, not English).
    language: Optional[str] = Field(None, max_length=20)
    # Placements to build per concept (adpilot/render/placements.py keys: square,
    # portrait, story, reel, landscape, wide, pin). None -> `formats` if given, else
    # each platform's preferred formats. One AI background is shared by all of them.
    placements: Optional[list[str]] = None
    # a saved campaign brief (competitor counter-concept, market variant) to follow
    brief_id: Optional[str] = Field(None, pattern=r"^br_[0-9a-f]{16}$")
    # target market (ISO country) — scopes the brand memory's market disclaimers
    market: Optional[str] = Field(None, pattern=r"^[A-Za-z]{2}$")

    @field_validator("llm")
    @classmethod
    def _llm_ok(cls, v):
        return _llm_bounded(v)

    @field_validator("placements")
    @classmethod
    def _placements_ok(cls, v):
        if v is None:
            return v
        from ..render.placements import PLACEMENTS

        v = bounded_list(v, len(PLACEMENTS), "placements")
        bad = [k for k in v if str(k).strip().lower() not in PLACEMENTS]
        if bad:
            raise ValueError("unknown placement(s); use: " + ", ".join(PLACEMENTS))
        return [str(k).strip().lower() for k in v]


class LaunchRequest(BaseModel):
    brand: str = Field(max_length=200)
    objective: Objective = Objective.traffic
    daily_budget: float = Field(20.0, ge=0, le=1_000_000)
    platforms: Optional[list[Platform]] = None
    language: Optional[str] = Field(None, max_length=20)
    n_variants: int = Field(2, ge=1, le=MAX_VARIANTS)
    formats: Optional[list[CreativeFormat]] = None
    want_images: bool = True
    want_video: bool = False
    # going live requires BOTH: dry_run false AND a confirm_token matching env.
    dry_run: bool = True
    confirm_token: str = ""
    # optional per-request LLM chain (backend-pluggable keys + failover)
    llm: _LLMList = None

    @field_validator("platforms")
    @classmethod
    def _platforms_bounded(cls, v):
        return bounded_list(v, MAX_PLATFORMS, "platforms")

    @field_validator("formats")
    @classmethod
    def _formats_bounded(cls, v):
        return bounded_list(v, len(CreativeFormat), "formats")

    @field_validator("llm")
    @classmethod
    def _llm_ok(cls, v):
        return _llm_bounded(v)


class OptimizeRequest(BaseModel):
    brand: Optional[str] = None
    apply: bool = False
    dry_run: bool = True
    confirm_token: str = ""


class MapBuildRequest(BaseModel):
    """Build (or rebuild) the brand map for a brand."""
    depth: str = Field("balanced", max_length=20)   # "balanced" (read each section) | "shallow"
    max_targets: int = Field(8, ge=1, le=20)
    capture_screens: bool = False           # best-effort section screenshots
    llm: _LLMList = None

    @field_validator("llm")
    @classmethod
    def _llm_ok(cls, v):
        return _llm_bounded(v)


class MapSaveRequest(BaseModel):
    """Save the reviewed/edited brand map (the one-time review screen)."""
    targets: list[dict] = Field(max_length=60)

    @field_validator("targets")
    @classmethod
    def _targets_ok(cls, v):
        from ..brand.intelligence import clean_target_urls

        return [clean_target_urls(t) if isinstance(t, dict) else t for t in v]


class LinkAnalyzeRequest(BaseModel):
    """Add any URL as a target — analysed the same way a mapped section is."""
    url: str = Field(max_length=2048)
    save: bool = True                       # append to the brand's map and persist
    llm: _LLMList = None

    @field_validator("llm")
    @classmethod
    def _llm_ok(cls, v):
        return _llm_bounded(v)


class VideoRequest(BaseModel):
    """A high-end video spot for a brand (optionally one of its targets)."""
    brand: str
    focus: Optional[str] = None             # a target key/label from the brand map
    platform: Platform = Platform.meta
    objective: Optional[Objective] = None
    language: Optional[str] = None
    duration: int = Field(15, ge=1, le=60)
    aspect: Optional[str] = Field(None, max_length=8)   # "9:16" | "1:1" | "16:9" (default per platform)
    render: bool = False                    # also render a fallback template MP4
    # the user's own wishes for THIS spot (offer, must_say, mood, feature, length…)
    user_brief: Optional[dict] = None
    llm: _LLMList = None

    @field_validator("llm")
    @classmethod
    def _llm_ok(cls, v):
        return _llm_bounded(v)


class ConnectRequest(BaseModel):
    """Register a platform connection. In production the token arrives from the
    platform's OAuth callback, never from the browser; this body lets the backend
    (or an integration test) store the resolved token + target. The user never
    types a password — OAuth only."""
    token: Optional[str] = None             # scoped access token from OAuth
    target: Optional[str] = None            # Page id / IG business id / org urn
    name: Optional[str] = None              # human label (Page name, @handle)
    status: Optional[str] = None            # override status (else derived from token)


class BrandUpsert(BaseModel):
    """Create or update a project/brand — from a URL (auto-extract) or fully manual
    (for projects that don't have a website yet). All fields optional except that
    you need either a name or an extractable url."""
    name: Optional[str] = None
    slug: Optional[str] = None
    url: Optional[str] = None
    extract: bool = False                  # if true and url set, scrape to prefill
    tagline: Optional[str] = None
    description: Optional[str] = None
    audience: Optional[str] = None
    tone: Optional[list[str]] = None
    value_props: Optional[list[str]] = None
    products: Optional[list[str]] = None
    keywords: Optional[list[str]] = None
    colors: Optional[list[dict]] = None    # [{"hex": "#0e7490", "role": "primary"}, ...]
    fonts: Optional[list[str]] = None
    logo_url: Optional[str] = None
    hero_image_url: Optional[str] = None
    languages: Optional[list[str]] = None
    default_cta: Optional[str] = None
    default_landing_url: Optional[str] = None
    currency: Optional[str] = None
    notes: Optional[str] = None
    business: Optional[dict] = None        # legal/business details for platform apps
    ai_label: Optional[bool] = None        # visible "AI-generated" caption label (shield/ai_label.py)
    ai_label_text: Optional[str] = Field(None, max_length=200)

    @field_validator("url")
    @classmethod
    def _site_url_ok(cls, v):
        return _web_url(v)

    @field_validator("logo_url")
    @classmethod
    def _logo_url_ok(cls, v):
        # the brand kit's own upload is saved as a gallery reference ("/gallery/<id>");
        # the render pipeline resolves it to the asset without any fetch
        if isinstance(v, str) and _GALLERY_REF.match(v.strip()):
            return v.strip()
        return _abs_url(v)

    @field_validator("hero_image_url", "default_landing_url")
    @classmethod
    def _asset_url_ok(cls, v):
        return _abs_url(v)
