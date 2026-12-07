"""AI image providers (optional).

Creatives are rendered from HTML templates by default (see
``generate.creative``), which needs no external API. When you want a generated
hero/background image behind the template, set ``ADPILOT_IMAGE_PROVIDER=openai``
and the template renderer will request one per creative.

    none    -> no AI images; templates use brand-colour gradients (default)
    openai  -> OpenAI Images (gpt-image-1), needs OPENAI_API_KEY
"""
from __future__ import annotations

import base64
import os
from typing import Optional, Protocol

from ..config import Settings, get_settings
from .base import _http_post


class ImageProvider(Protocol):
    name: str

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]: ...


class NullImageProvider:
    name = "none"

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]:
        return None


class OpenAIImageProvider:
    name = "openai"
    # gpt-image-1 supports a fixed set of sizes; map to the nearest aspect.
    _SIZES = {"square": "1024x1024", "portrait": "1024x1536", "landscape": "1536x1024"}

    def __init__(self, settings: Settings):
        self.model = settings.openai_image_model
        self.key = settings.openai_api_key or os.environ.get("OPENAI_API_KEY", "")
        if not self.key:
            raise RuntimeError("OPENAI_API_KEY is not set")

    def _size_for(self, width: int, height: int) -> str:
        ratio = width / height if height else 1.0
        if ratio > 1.2:
            return self._SIZES["landscape"]
        if ratio < 0.85:
            return self._SIZES["portrait"]
        return self._SIZES["square"]

    def generate(self, prompt: str, width: int, height: int) -> Optional[bytes]:
        data = _http_post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            payload={
                "model": self.model,
                "prompt": prompt,
                "size": self._size_for(width, height),
                "n": 1,
            },
            timeout=120,
        )
        b64 = data["data"][0].get("b64_json")
        if b64:
            return base64.b64decode(b64)
        # some deployments return a URL instead
        url = data["data"][0].get("url")
        if url:
            try:
                import requests

                return requests.get(url, timeout=60).content
            except Exception:
                return None
        return None


def get_image_provider(settings: Optional[Settings] = None) -> ImageProvider:
    settings = settings or get_settings()
    provider = (settings.image_provider or "none").lower()
    if provider in ("", "none", "off"):
        return NullImageProvider()
    if provider == "openai":
        return OpenAIImageProvider(settings)
    raise ValueError(f"Unknown image provider: {provider!r}")
