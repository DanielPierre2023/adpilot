"""AI image providers with multi-provider failover + cost estimates.

Direct provider keys (pasted in the dashboard, stored in Convex). The generator
tries the providers in order and uses the first that returns an image, so one
being down or rejecting a request never stops generation:

    openai    -> OpenAI Images (gpt-image-2.6-sunburst)   needs OPENAI_API_KEY (org verified)
    google    -> Google Gemini image "Nano Banana"  needs GEMINI_API_KEY / GOOGLE_API_KEY
    wavespeed -> the house aggregator's still ladder (catalog.LADDER["image"]), the
                 same WAVESPEED_API_KEY the video / twin / cartoon engines use; house only
    none      -> no AI image; fall back to the branded graphic composer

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
    "openai": {"low": 0.02, "medium": 0.07, "high": 0.19},   # gpt-image-2.6 tiers (~1.5 MP; 2k high list $0.12)
    "google": {"low": 0.03, "medium": 0.13, "high": 0.19},   # Nano Banana / Imagen
    "flux": {"low": 0.015, "medium": 0.03, "high": 0.07},    # FLUX.2 per ~1MP
    "none": {"low": 0.0, "medium": 0.0, "high": 0.0},
}


def _ladder_costs() -> dict[str, float]:
    """The house aggregator's still ladder (catalog.LADDER["image"]): economy / standard /
    premium priced per picture, mapped onto the low / medium / high qualities."""
    from .catalog import LADDER

    rungs = LADDER["image"]
    return {"low": rungs["economy"].usd, "medium": rungs["standard"].usd, "high": rungs["premium"].usd}


IMAGE_COSTS["wavespeed"] = _ladder_costs()


def estimate_image_cost(provider_name: str, quality: str = "medium") -> float:
    row = IMAGE_COSTS.get(provider_name, IMAGE_COSTS["none"])
    return row.get(quality, row.get("medium", 0.0))


# Credit tier (entitlements: standard 1, premium 3, 4K 5 credits) -> provider quality.
# The quality is SENT to the provider and the cost is booked at the same quality.
QUALITY_FOR_TIER = {"standard": "medium", "premium": "high", "4k": "high"}

# Aspect ratios Gemini image models accept (imageConfig.aspectRatio).
GEMINI_ASPECTS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
# Aspects a master background may be requested at (w, h ratios).
COMMON_ASPECTS = [(1, 1), (4, 5), (2, 3), (9, 16), (191, 100), (16, 9), (3, 4), (4, 3), (3, 2)]


def _ratio(a: str) -> float:
    w, h = a.split(":")
    return float(w) / float(h)


def nearest_gemini_aspect(width: int, height: int) -> str:
    import math

    r = width / height if height else 1.0
    return min(GEMINI_ASPECTS, key=lambda a: abs(math.log(_ratio(a) / r)))


def _rejected_request(err: Exception) -> bool:
    """True when the provider rejected the request's parameters (HTTP 400/422), the
    only case where retrying with fewer parameters can help (see base._raise_with_body)."""
    return str(err).startswith(("HTTP 400 ", "HTTP 422 "))


def generate_with(provider, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]:
    """Call ``provider.generate`` with the quality when it accepts one (third-party or
    test providers may implement the older 3-argument signature)."""
    import inspect

    try:
        params = inspect.signature(provider.generate).parameters
    except (TypeError, ValueError):
        params = {}
    if "quality" in params or any(p.kind == p.VAR_KEYWORD for p in params.values()):
        return provider.generate(prompt, width, height, quality=quality)
    return provider.generate(prompt, width, height)


def candidate_sizes(provider) -> list[tuple[int, int]]:
    """Native (w, h) the provider can return, for choosing a master background aspect."""
    fn = getattr(provider, "candidate_sizes", None)
    if callable(fn):
        try:
            return list(fn())
        except Exception:
            pass
    return [(1024, 1024), (1024, 1536), (1536, 1024)]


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

    def generate(self, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]: ...


class NullImageProvider:
    name = "none"

    def generate(self, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]:
        return None


class OpenAIImageProvider:
    name = "openai"
    _SIZES = {"square": "1024x1024", "portrait": "1024x1536", "landscape": "1536x1024"}

    # Models that accept any WIDTHxHEIGHT (multiples of 16, aspect 1:3..3:1).
    _FREE_SIZE = ("gpt-image-2", "gpt-image-2-2026-04-21")
    _FREE_SIZE_PREFIX = ("gpt-image-2.5", "gpt-image-2.6")    # Sunburst / Flare: WxH, 1:3..3:1
    _PIXELS = 1536 * 1024                          # keep cost/latency of the standard sizes

    def __init__(self, settings: Settings):
        self.model = settings.openai_image_model      # gpt-image-2.6-sunburst (Arena #1 for finished ads, Nov 2026)
        self.key = _key(settings, "OPENAI_API_KEY")
        if not self.key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        self.last: dict = {}

    def free_size(self) -> bool:
        m = (self.model or "").lower()
        return m in self._FREE_SIZE or m.startswith(self._FREE_SIZE_PREFIX)

    def candidate_sizes(self) -> list[tuple[int, int]]:
        if self.free_size():
            return [(w * 100, h * 100) for w, h in COMMON_ASPECTS]
        return [(1024, 1024), (1024, 1536), (1536, 1024)]

    def _size_for(self, width: int, height: int) -> str:
        import math

        ratio = width / height if height else 1.0
        if self.free_size():
            ratio = max(1 / 3, min(3.0, ratio))
            w = math.sqrt(self._PIXELS * ratio)
            h = w / ratio
            w16, h16 = max(256, int(round(w / 16)) * 16), max(256, int(round(h / 16)) * 16)
            return f"{min(2560, w16)}x{min(2560, h16)}"
        if ratio > 1.2:
            return self._SIZES["landscape"]
        if ratio < 0.85:
            return self._SIZES["portrait"]
        return self._SIZES["square"]

    def _std_size(self, width: int, height: int) -> str:
        ratio = width / height if height else 1.0
        return self._SIZES["landscape" if ratio > 1.2 else "portrait" if ratio < 0.85 else "square"]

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

    def generate(self, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        url = "https://api.openai.com/v1/images/generations"
        size = self._size_for(width, height)
        quality = quality if quality in ("low", "medium", "high") else "medium"
        std = self._size_for(width, height) if not self.free_size() else self._std_size(width, height)
        variants = [
            {"model": self.model, "prompt": prompt, "size": size, "quality": quality, "n": 1},
            {"model": self.model, "prompt": prompt, "size": std, "quality": quality},
            {"model": self.model, "prompt": prompt, "size": std},
        ]
        last_err: Optional[Exception] = None
        for payload in variants:
            try:
                out = self._extract(_http_post(url, headers, payload, timeout=120))
                self.last = {"model": self.model, "size": payload.get("size"),
                             "quality": payload.get("quality", "auto")}
                return out
            except Exception as e:
                last_err = e
                if not _rejected_request(e):     # timeout / 5xx / 429: no paid retry
                    break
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
        self.last: dict = {}

    def candidate_sizes(self) -> list[tuple[int, int]]:
        return [(int(_ratio(a) * 1000), 1000) for a in GEMINI_ASPECTS]

    def _extract(self, data: dict) -> Optional[bytes]:
        for cand in data.get("candidates", []) or []:
            for part in (cand.get("content", {}) or {}).get("parts", []) or []:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return base64.b64decode(inline["data"])
        return None

    def generate(self, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {"x-goog-api-key": self.key, "Content-Type": "application/json"}
        aspect = nearest_gemini_aspect(width, height)
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}},
        }
        try:
            out = self._extract(_http_post(url, headers, payload, timeout=120))
            self.last = {"model": self.model, "aspect": aspect, "quality": quality}
            return out
        except Exception as e:
            # an older model may reject imageConfig (HTTP 400): retry once without it
            # (square). Timeouts, rate limits and server errors are not retried here —
            # the caller fails over to the next provider.
            if not _rejected_request(e):
                raise
            payload["generationConfig"] = {"responseModalities": ["IMAGE"]}
            out = self._extract(_http_post(url, headers, payload, timeout=120))
            self.last = {"model": self.model, "aspect": "1:1", "quality": quality}
            return out


# Order of preference for the failover chain.
class WaveSpeedImageProvider:
    """Stills on the house aggregator's model ladder (``catalog.LADDER["image"]``): the
    cheapest photoreal model for ``low``, Seedream for ``medium``, the brand-consistent
    premium model for ``high``. One key (``WAVESPEED_API_KEY``) powers it, the same key
    the video, twin and cartoon engines use, so a house with that key alone still makes
    real pictures. House only: it has no customer key name (see ``accounts``), so a
    bring-your-own-key run never reaches it. The key goes to ``api.wavespeed.ai`` only;
    the output URL is untrusted and fetched through :func:`fetch_media` without it."""
    name = "wavespeed"
    RUNG = {"low": "simple", "medium": "standard", "high": "complex"}
    ASPECTS = ("1:1", "4:5", "5:4", "3:4", "4:3", "2:3", "3:2", "9:16", "16:9", "21:9")
    RESOLUTION = {"low": "1k", "medium": "1k", "high": "2k"}
    POLL_S = 2.0
    MAX_WAIT_S = 150.0

    def __init__(self, settings: Settings):
        self.key = _key(settings, "WAVESPEED_API_KEY")
        if not self.key:
            raise RuntimeError("WAVESPEED_API_KEY is not set")
        self.last: dict = {}

    @classmethod
    def aspect_of(cls, width: int, height: int) -> str:
        r = max(1, int(width)) / max(1, int(height))
        return min(cls.ASPECTS, key=lambda a: abs(int(a.split(":")[0]) / int(a.split(":")[1]) - r))

    @staticmethod
    def models(quality: str) -> list[str]:
        """The rung's model, then the standard rung as the failover when it differs."""
        from .catalog import pick

        first = pick("image", WaveSpeedImageProvider.RUNG.get(quality, "standard")).id
        std = pick("image", "standard").id
        return [first] if first == std else [first, std]

    def body(self, model: str, prompt: str, width: int, height: int, quality: str) -> dict:
        if "z-image" in model:
            side = 1536 if quality == "high" else 1024
            if width >= height:
                w, h = side, max(512, int(round(side * height / max(1, width) / 16)) * 16)
            else:
                h, w = side, max(512, int(round(side * width / max(1, height) / 16)) * 16)
            return {"prompt": prompt[:2000], "size": f"{w}*{h}", "output_format": "png"}
        return {"prompt": prompt[:2000], "aspect_ratio": self.aspect_of(width, height),
                "resolution": self.RESOLUTION.get(quality, "1k"), "output_format": "png"}

    def _one(self, model: str, prompt: str, width: int, height: int, quality: str) -> Optional[bytes]:
        import time

        from ..video.fetch import fetch_media
        from . import video_router as vr

        ws = vr.get_provider("wavespeed")
        hdr = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        st, raw = vr._http("POST", f"{ws.BASE}/{model}", headers=hdr,
                           json_body=self.body(model, prompt, width, height, quality), timeout=90)
        rid = str(ws._data(st, raw, "wavespeed").get("id") or "")
        if not ws._ID_RE.match(rid):
            raise vr.ProviderError("wavespeed: no prediction id in the response")
        deadline = time.monotonic() + self.MAX_WAIT_S
        while True:
            st, raw = vr._http("GET", f"{ws.BASE}/predictions/{rid}/result",
                               headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
            d = ws._data(st, raw, "wavespeed")
            state = str(d.get("status") or "").lower()
            if state == "completed":
                outs = d.get("outputs") or []
                url = str(outs[0]) if isinstance(outs, list) and outs else ""
                if not url.startswith("https://"):
                    raise vr.ProviderError("wavespeed: no picture in the result")
                self.last = {"model": model, "quality": quality, "aspect": self.aspect_of(width, height)}
                return fetch_media(url, timeout=60)
            if state in ("failed", "cancelled", "canceled", "timeout", "deleted"):
                raise vr.ProviderError(f"wavespeed: {str(d.get('error') or state)[:200]}")
            if time.monotonic() > deadline:
                raise vr.ProviderError("wavespeed: the picture took too long")
            time.sleep(self.POLL_S)

    def generate(self, prompt: str, width: int, height: int, quality: str = "medium") -> Optional[bytes]:
        from . import video_router as vr

        last: Optional[Exception] = None
        for model in self.models(quality):
            try:
                return self._one(model, prompt, width, height, quality)
            except vr.ProviderError as e:
                last = e
        if last:
            raise last
        return None


# House chain in preference order: the primary key engines first, the aggregator's
# ladder as the always-cheaper failover (and the whole chain when only its key is set).
_CHAIN = ["openai", "google", "wavespeed"]
_BUILDERS = {"openai": OpenAIImageProvider, "google": GoogleImageProvider, "wavespeed": WaveSpeedImageProvider}


def _available(settings: Settings, name: str) -> bool:
    if name == "openai":
        return bool(_key(settings, "OPENAI_API_KEY"))
    if name == "google":
        return bool(_key(settings, "GEMINI_API_KEY", "GOOGLE_API_KEY"))
    if name == "wavespeed":
        return bool(_key(settings, "WAVESPEED_API_KEY"))
    return False


def get_image_providers(settings: Optional[Settings] = None, *, engine: Optional[str] = None,
                        failover: bool = True) -> list[ImageProvider]:
    """Ordered list of usable image providers. An explicit ADPILOT_IMAGE_PROVIDER
    (openai/google/wavespeed/none) is the operator's word and stands alone; 'auto' (the
    default) uses every keyed provider in preference order. ``engine`` is an account's
    chosen image engine: it leads, and with ``failover`` the other keyed house engines
    follow it, so a house without that engine's key still makes real pictures on the
    engines it has. A bring-your-own-key run passes ``failover=False``: only the
    customer's engine, never a house key."""
    settings = settings or get_settings()
    house = (settings.image_provider or "auto").lower()
    if house in ("", "none", "off"):
        return [NullImageProvider()]
    choice = (engine or "").lower()
    if choice not in _BUILDERS:
        choice = ""
    names: list[str] = []
    if house in _BUILDERS:                        # the operator pinned one engine
        names = [house]
    else:
        names = ([choice] if choice else []) + [n for n in _CHAIN if n != choice]
        if choice and not failover:
            names = [choice]
    out: list[ImageProvider] = []
    for name in names:
        if _available(settings, name):
            try:
                out.append(_BUILDERS[name](settings))
            except Exception:
                pass
    return out or [NullImageProvider()]


def get_image_provider(settings: Optional[Settings] = None) -> ImageProvider:
    """First usable provider (back-compat)."""
    return get_image_providers(settings)[0]
