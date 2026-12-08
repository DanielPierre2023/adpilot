"""Request bodies for the HTTP API (responses reuse the core models)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from ..models import AdRequest, CreativeFormat, Objective, Platform
from ..providers.llm import LLMConfig


class ExtractRequest(BaseModel):
    url: str
    sample_image: bool = True


class GenerateRequest(AdRequest):
    # Optional per-request LLM chain so your backend can plug in keys and rotate
    # providers. Tried in order; first success wins. Keys are never persisted.
    llm: Optional[list[LLMConfig]] = None
    # Optional category/product focus (e.g. "The Saturday Letter") so a campaign
    # targets one section of the brand rather than the brand as a whole.
    focus: Optional[str] = None
    # Language to write in. None -> the brand's own primary language (so a Romanian
    # paper gets Romanian ads, not English).
    language: Optional[str] = None


class LaunchRequest(BaseModel):
    brand: str
    objective: Objective = Objective.traffic
    daily_budget: float = 20.0
    platforms: Optional[list[Platform]] = None
    language: Optional[str] = None
    n_variants: int = 2
    formats: Optional[list[CreativeFormat]] = None
    want_images: bool = True
    want_video: bool = False
    # going live requires BOTH: dry_run false AND a confirm_token matching env.
    dry_run: bool = True
    confirm_token: str = ""
    # optional per-request LLM chain (backend-pluggable keys + failover)
    llm: Optional[list[LLMConfig]] = None


class OptimizeRequest(BaseModel):
    brand: Optional[str] = None
    apply: bool = False
    dry_run: bool = True
    confirm_token: str = ""


class MapBuildRequest(BaseModel):
    """Build (or rebuild) the brand map for a brand."""
    depth: str = "balanced"                 # "balanced" (read each section) | "shallow"
    max_targets: int = 8
    capture_screens: bool = False           # best-effort section screenshots
    llm: Optional[list[LLMConfig]] = None


class MapSaveRequest(BaseModel):
    """Save the reviewed/edited brand map (the one-time review screen)."""
    targets: list[dict]


class LinkAnalyzeRequest(BaseModel):
    """Add any URL as a target — analysed the same way a mapped section is."""
    url: str
    save: bool = True                       # append to the brand's map and persist
    llm: Optional[list[LLMConfig]] = None


class VideoRequest(BaseModel):
    """A high-end video spot for a brand (optionally one of its targets)."""
    brand: str
    focus: Optional[str] = None             # a target key/label from the brand map
    platform: Platform = Platform.meta
    objective: Optional[Objective] = None
    language: Optional[str] = None
    duration: int = 15
    aspect: Optional[str] = None            # "9:16" | "1:1" | "16:9" (default per platform)
    render: bool = False                    # also render a fallback template MP4
    # the user's own wishes for THIS spot (offer, must_say, mood, feature, length…)
    user_brief: Optional[dict] = None
    llm: Optional[list[LLMConfig]] = None


class ConnectRequest(BaseModel):
    """Register a platform connection. In production the token arrives from the
    platform's OAuth callback, never from the browser; this body lets the backend
    (or an integration test) store the resolved token + target. The user never
    types a password — OAuth only."""
    token: Optional[str] = None             # scoped access token from OAuth
    target: Optional[str] = None            # Page id / IG business id / org urn
    name: Optional[str] = None              # human label (Page name, @handle)
    status: Optional[str] = None            # override status (else derived from token)


class PublishRequest(BaseModel):
    """Post now, or schedule for later. ``scheduled_for`` (ISO 8601) future-dates
    it; omit it to publish on the next run. ``platform`` is a social destination
    (meta, instagram, linkedin, tiktok, x) — a broader set than the ad platforms,
    and validated against the connectable platforms in the endpoint."""
    brand: str
    platform: str = "meta"
    caption: str
    link: Optional[str] = None
    image: Optional[str] = None             # image URL for a photo post
    scheduled_for: Optional[str] = None     # ISO 8601; None = publish now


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
