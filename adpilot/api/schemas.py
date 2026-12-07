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
