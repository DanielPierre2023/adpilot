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
