"""AI image providers with multi-provider failover + cost estimates.

Direct provider keys (pasted in the dashboard, stored in Convex). The generator
tries the providers in order and uses the first that returns an image, so one
being down or rejecting a request never stops generation:

    openai  -> OpenAI Images (gpt-image-2)   needs OPENAI_API_KEY (org verified)
    google  -> Google Gemini image "Nano Banana"  needs GEMINI_API_KEY / GOOGLE_API_KEY
    none    -> no AI image; fall back to the branded graphic composer

Add more engines (FLUX, Ideogram) by adding a provider class below and a row to
``IMAGE_COSTS`` — the chain and the cost estimates pick them up automatically.
"""
from __future__ import annotations

import base64
import os
from typing import Optional, Protocol

from ..config import Settings, get_settings
from .base import _http_post


# Approx. USD per generated image (Dec 2026 list prices; see the market research
# in the build plan). Used only to ESTIMATE and compare cost before generating.
IMAGE_COSTS: dict[str, dict[str, float]] = {
    "openai": {"low": 0.02, "medium": 0.07, "high": 0.19},   # gpt-image-2 tiers
    "google": {"low": 0.03, "medium": 0.13, "high": 0.19},   # Nano Banana / Imagen
    "flux": {"low": 0.015, "medium": 0.03, "high": 0.07},    # FLUX.2 per ~1MP
    "none": {"low": 0.0, "medium": 0.0, "high": 0.0},
}


def estimate_image_cost(provider_name: str, quality: str = "medium") -> float:
    row = IMAGE_COSTS.get(provider_name, IMAGE_COSTS["none"])
    return row.get(quality, row.get("medium", 0.0))


def _key(settings: Settings, *names: str) -> str:
    """Resolve an API key from the Convex settings store first, then env."""
    try:
        from ..secrets import get_secret

        v = get_secret(*names)
        if v:
            return v
    except Exception:
        pass
    for n in names:
        v = os.environ.get(n, "")
        if v:
            return v
    return settings.openai_api_key if "OPENAI_API_KEY" in names else ""


class ImageProvider(Protocol):
    name: str

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]: ...


class NullImageProvider:
    name = "none"

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]:
        return None


class OpenAIImageProvider:
    name = "openai"
    _SIZES = {"square": "1024x1024", "portrait": "1024x1536", "landscape": "1536x1024"}

    def __init__(self, settings: Settings):
        self.model = settings.openai_image_model      # gpt-image-2
        self.key = _key(settings, "OPENAI_API_KEY")
        if not self.key:
            raise RuntimeError("OPENAI_API_KEY is not set")

    def _size_for(self, width: int, height: int) -> str:
        ratio = width / height if height else 1.0
        if ratio > 1.2:
            return self._SIZES["landscape"]
        if ratio < 0.85:
            return self._SIZES["portrait"]
        return self._SIZES["square"]

    def _extract(self, data: dict) -> Optional[bytes]:
        d0 = (data.get("data") or [{}])[0]
        b64 = d0.get("b64_json")
        if b64:
            return base64.b64decode(b64)
        url = d0.get("url")
        if url:
            try:
                from ..netguard import safe_get  # SSRF-guard the asset URL from the API response

                return safe_get(url, timeout=60).content
            except Exception:
                return None
        return None

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        url = "https://api.openai.com/v1/images/generations"
        size = self._size_for(width, height)
        variants = [
            {"model": self.model, "prompt": prompt, "size": size, "n": 1},
            {"model": self.model, "prompt": prompt, "size": size},
            {"model": self.model, "prompt": prompt},
        ]
        last_err: Optional[Exception] = None
        for payload in variants:
            try:
                return self._extract(_http_post(url, headers, payload, timeout=120))
            except Exception as e:
                last_err = e
        if last_err:
            raise last_err
        return None


class GoogleImageProvider:
    """Google Gemini image generation ("Nano Banana") via the Generative Language
    API. No org verification required. Model is configurable because Google's image
    model names change; a wrong name just fails over to the next provider."""

    name = "google"

    def __init__(self, settings: Settings):
        self.model = settings.gemini_image_model
        self.key = _key(settings, "GEMINI_API_KEY", "GOOGLE_API_KEY")
        if not self.key:
            raise RuntimeError("GEMINI_API_KEY is not set")

    def _extract(self, data: dict) -> Optional[bytes]:
        for cand in data.get("candidates", []) or []:
            for part in (cand.get("content", {}) or {}).get("parts", []) or []:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return base64.b64decode(inline["data"])
        return None

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {"x-goog-api-key": self.key, "Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        return self._extract(_http_post(url, headers, payload, timeout=120))


# Order of preference for the failover chain.
_CHAIN = ["openai", "google"]
_BUILDERS = {"openai": OpenAIImageProvider, "google": GoogleImageProvider}


def _available(settings: Settings, name: str) -> bool:
    if name == "openai":
        return bool(_key(settings, "OPENAI_API_KEY"))
    if name == "google":
        return bool(_key(settings, "GEMINI_API_KEY", "GOOGLE_API_KEY"))
    return False


def get_image_providers(settings: Optional[Settings] = None, *, engine: Optional[str] = None) -> list[ImageProvider]:
    """Ordered list of usable image providers for failover. Respects an explicit
    ADPILOT_IMAGE_PROVIDER (openai/google/none); 'auto' uses every keyed provider.
    ``engine`` overrides that choice per request (an account's chosen image engine);
    an unknown engine falls back to the configured behaviour."""
    settings = settings or get_settings()
    choice = (engine or settings.image_provider or "auto").lower()
    if engine and choice not in _BUILDERS and choice not in ("", "none", "off", "auto"):
        choice = (settings.image_provider or "auto").lower()   # unknown -> house behaviour
    if choice in ("", "none", "off"):
        return [NullImageProvider()]
    if choice in _BUILDERS:
        return [_BUILDERS[choice](settings)] if _available(settings, choice) else [NullImageProvider()]
    # auto: every provider that has a key, in preference order
    out: list[ImageProvider] = []
    for name in _CHAIN:
        if _available(settings, name):
            try:
                out.append(_BUILDERS[name](settings))
            except Exception:
                pass
    return out or [NullImageProvider()]


def get_image_provider(settings: Optional[Settings] = None) -> ImageProvider:
    """First usable provider (back-compat)."""
    return get_image_providers(settings)[0]
