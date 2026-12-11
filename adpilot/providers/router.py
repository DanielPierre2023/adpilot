"""Task-based image model router.

Each job names a TASK and the router picks the models that are good at it, in
order, among the providers that have a key (house env/settings, or the
account's own key through the per-request key overrides):

    draft       fast, cheap previews             fal FLUX.2 -> Gemini -> OpenAI (low)
    photoreal   final photographic scenes        OpenAI GPT Image -> Gemini -> fal FLUX.2
    typography  words that must render cleanly   Ideogram -> OpenAI -> Recraft
    vector      logos, icons, flat illustration  Recraft -> Ideogram
    edit        change/insert with a reference   OpenAI images/edits -> Gemini -> fal Kontext

``ADPILOT_IMAGE_ROUTES`` (JSON ``{"task": ["provider", ...]}``) overrides an order.

Paid calls are never repeated blindly. A provider that times out may still have
made (and billed) the image, so it is not called again for that job; a 429/503
answered before any work is retried once after a backoff; any other error moves
to the next provider. Every attempt is reported in ``RouteResult.attempts``.

``estimate(task, quality)`` gives the expected USD cost and the entitlements
credit tier (standard 1 / premium 3 / 4K 5 credits), so callers reserve credits
for what the router will actually run.

Keys go only in headers to each provider's official host; image URLs returned
by a provider are downloaded through netguard.
"""
from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from .base import ProviderHTTPError, ProviderTimeout, _http_post, _raise_with_body

TASKS = ("draft", "photoreal", "typography", "vector", "edit")

DEFAULT_ROUTES: dict[str, list[str]] = {
    "draft": ["fal", "gemini", "openai"],
    "photoreal": ["openai", "gemini", "fal"],
    "typography": ["ideogram", "openai", "recraft"],
    "vector": ["recraft", "ideogram"],
    "edit": ["openai", "gemini", "fal"],
}

# Approximate USD per image by provider and quality (list prices, Dec 2026;
# estimates for budgeting, the provider's invoice is authoritative).
COSTS: dict[str, dict[str, float]] = {
    "openai": {"low": 0.02, "medium": 0.07, "high": 0.19},
    "gemini": {"low": 0.04, "medium": 0.04, "high": 0.13},
    "fal": {"low": 0.012, "medium": 0.03, "high": 0.06},
    "ideogram": {"low": 0.03, "medium": 0.06, "high": 0.09},
    "recraft": {"low": 0.04, "medium": 0.04, "high": 0.25},
}
# entitlements credit tier per quality
CREDIT_TIER = {"low": "standard", "medium": "standard", "high": "premium"}

_KEYS = {
    "openai": ("OPENAI_API_KEY",),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "fal": ("FAL_KEY", "FAL_API_KEY"),
    "ideogram": ("IDEOGRAM_API_KEY",),
    "recraft": ("RECRAFT_API_KEY",),
}


class NoImageProvider(RuntimeError):
    """No provider with a key can run this task."""


def _key(provider: str) -> str:
    from ..secrets import get_secret

    return get_secret(*_KEYS.get(provider, ()))


def _download(url: str, max_bytes: int = 25_000_000) -> bytes:
    from ..netguard import safe_get

    if isinstance(url, str) and url.startswith("data:image/"):
        head, _, b64 = url.partition(",")
        return base64.b64decode(b64)[:max_bytes]
    r = safe_get(url, timeout=60, max_bytes=max_bytes)
    r.raise_for_status()
    return r.content


def _post_multipart(url: str, headers: dict, data: dict, files: list, timeout: int = 120) -> dict:
    import httpx

    try:
        r = httpx.post(url, headers=headers, data=data, files=files, timeout=timeout)
    except httpx.TimeoutException as e:
        raise ProviderTimeout(f"timed out after {timeout}s") from e
    if r.status_code >= 400:
        _raise_with_body(r.status_code, r.text, url, r.headers)
    return r.json()


def _aspect(width: int, height: int) -> str:
    import math

    options = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9"]
    r = width / height if height else 1.0

    def val(a):
        w, h = a.split(":")
        return float(w) / float(h)

    return min(options, key=lambda a: abs(math.log(val(a) / r)))


# --------------------------------------------------------------------------- #
# Adapters. Each: generate(prompt, w, h, quality, reference=None) -> bytes
# --------------------------------------------------------------------------- #
class OpenAIAdapter:
    name = "openai"
    supports_reference = True

    def __init__(self, key: str):
        from ..config import get_settings

        self.key = key
        self.model = os.environ.get("ADPILOT_OPENAI_IMAGE_MODEL") or get_settings().openai_image_model

    def _size(self, w: int, h: int) -> str:
        r = w / h if h else 1.0
        return "1536x1024" if r > 1.2 else "1024x1536" if r < 0.85 else "1024x1024"

    def generate(self, prompt, width, height, quality="medium", reference: Optional[bytes] = None) -> bytes:
        hdr = {"Authorization": f"Bearer {self.key}"}
        q = quality if quality in ("low", "medium", "high") else "medium"
        if reference:
            data = _post_multipart("https://api.openai.com/v1/images/edits", hdr,
                                   {"model": self.model, "prompt": prompt, "size": self._size(width, height),
                                    "quality": q},
                                   [("image[]", ("product.png", reference, "image/png"))], timeout=180)
        else:
            data = _http_post("https://api.openai.com/v1/images/generations",
                              {**hdr, "Content-Type": "application/json"},
                              {"model": self.model, "prompt": prompt, "size": self._size(width, height),
                               "quality": q, "n": 1}, timeout=180)
        d0 = (data.get("data") or [{}])[0]
        if d0.get("b64_json"):
            return base64.b64decode(d0["b64_json"])
        if d0.get("url"):
            return _download(d0["url"])
        raise RuntimeError("openai: no image in the response")


class GeminiAdapter:
    name = "gemini"
    supports_reference = True

    def __init__(self, key: str):
        from ..config import get_settings

        self.key = key
        self.model = os.environ.get("ADPILOT_GEMINI_IMAGE_MODEL") or get_settings().gemini_image_model

    def generate(self, prompt, width, height, quality="medium", reference: Optional[bytes] = None) -> bytes:
        from urllib.parse import quote

        parts: list = [{"text": prompt}]
        if reference:
            parts.append({"inline_data": {"mime_type": "image/png",
                                          "data": base64.b64encode(reference).decode("ascii")}})
        payload = {"contents": [{"role": "user", "parts": parts}],
                   "generationConfig": {"responseModalities": ["IMAGE"],
                                        "imageConfig": {"aspectRatio": _aspect(width, height)}}}
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{quote(self.model, safe='-._')}:generateContent")
        data = _http_post(url, {"x-goog-api-key": self.key, "Content-Type": "application/json"}, payload,
                          timeout=180)
        for cand in data.get("candidates") or []:
            for part in (cand.get("content") or {}).get("parts") or []:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return base64.b64decode(inline["data"])
        raise RuntimeError("gemini: no image in the response")


class FalAdapter:
    name = "fal"
    supports_reference = True

    def __init__(self, key: str):
        self.key = key
        self.t2i = os.environ.get("ADPILOT_FAL_T2I_MODEL", "fal-ai/flux-2")
        self.edit = os.environ.get("ADPILOT_FAL_EDIT_MODEL", "fal-ai/flux-pro/kontext")

    def generate(self, prompt, width, height, quality="medium", reference: Optional[bytes] = None) -> bytes:
        import re

        model = self.edit if reference else self.t2i
        if not re.fullmatch(r"[a-z0-9-]+(?:/[a-z0-9.-]+){1,3}", model):
            raise RuntimeError("fal: invalid model path")
        payload: dict = {"prompt": prompt, "num_images": 1, "output_format": "png"}
        if reference:
            payload["image_url"] = "data:image/png;base64," + base64.b64encode(reference).decode("ascii")
            payload["aspect_ratio"] = _aspect(width, height)
        else:
            payload["image_size"] = {"width": max(512, min(2048, width)), "height": max(512, min(2048, height))}
        data = _http_post(f"https://fal.run/{model}",
                          {"Authorization": f"Key {self.key}", "Content-Type": "application/json"},
                          payload, timeout=180)
        imgs = data.get("images") or []
        if imgs and isinstance(imgs[0], dict) and imgs[0].get("url"):
            return _download(imgs[0]["url"])
        raise RuntimeError("fal: no image in the response")


class IdeogramAdapter:
    name = "ideogram"
    supports_reference = False

    def __init__(self, key: str):
        self.key = key

    def generate(self, prompt, width, height, quality="medium", reference: Optional[bytes] = None) -> bytes:
        speed = {"low": "TURBO", "medium": "DEFAULT", "high": "QUALITY"}.get(quality, "DEFAULT")
        data = _post_multipart("https://api.ideogram.ai/v1/ideogram-v3/generate", {"Api-Key": self.key},
                               {"prompt": prompt, "aspect_ratio": _aspect(width, height).replace(":", "x"),
                                "rendering_speed": speed}, [], timeout=180)
        items = data.get("data") or []
        if items and isinstance(items[0], dict) and items[0].get("url"):
            return _download(items[0]["url"])
        raise RuntimeError("ideogram: no image in the response")


class RecraftAdapter:
    name = "recraft"
    supports_reference = False

    def __init__(self, key: str):
        self.key = key
        self.model = os.environ.get("ADPILOT_RECRAFT_MODEL", "recraftv4_1")

    def generate(self, prompt, width, height, quality="medium", reference: Optional[bytes] = None,
                 style: Optional[str] = None) -> bytes:
        r = width / height if height else 1.0
        size = "1365x1024" if r > 1.2 else "1024x1365" if r < 0.85 else "1024x1024"
        payload = {"prompt": prompt, "model": self.model, "size": size, "response_format": "b64_json"}
        if style:
            payload["style"] = style
        data = _http_post("https://external.api.recraft.ai/v1/images/generations",
                          {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                          payload, timeout=180)
        d0 = (data.get("data") or [{}])[0]
        if d0.get("b64_json"):
            return base64.b64decode(d0["b64_json"])
        if d0.get("url"):
            return _download(d0["url"])
        raise RuntimeError("recraft: no image in the response")

    def remove_background(self, image: bytes) -> bytes:
        data = _post_multipart("https://external.api.recraft.ai/v1/images/removeBackground",
                               {"Authorization": f"Bearer {self.key}"}, {"response_format": "b64_json"},
                               [("file", ("product.png", image, "image/png"))], timeout=120)
        img = data.get("image") or {}
        if img.get("b64_json"):
            return base64.b64decode(img["b64_json"])
        if img.get("url"):
            return _download(img["url"])
        raise RuntimeError("recraft: no image in the response")


ADAPTERS: dict[str, Callable] = {
    "openai": OpenAIAdapter, "gemini": GeminiAdapter, "fal": FalAdapter,
    "ideogram": IdeogramAdapter, "recraft": RecraftAdapter,
}


# --------------------------------------------------------------------------- #
# routing
# --------------------------------------------------------------------------- #
def routes() -> dict[str, list[str]]:
    out = {k: list(v) for k, v in DEFAULT_ROUTES.items()}
    raw = os.environ.get("ADPILOT_IMAGE_ROUTES", "")
    if raw:
        try:
            for task, order in (json.loads(raw) or {}).items():
                if task in TASKS and isinstance(order, list):
                    out[task] = [p for p in order if p in ADAPTERS]
        except (ValueError, AttributeError):
            pass
    return out


def available(task: str, *, need_reference: bool = False) -> list[str]:
    """Providers for ``task`` that have a key, in routing order."""
    if task not in TASKS:
        raise ValueError(f"unknown image task {task!r}")
    order = routes()[task]
    return [p for p in order if _key(p) and (not need_reference or ADAPTERS[p].supports_reference)]


def estimate(task: str, quality: str = "medium") -> dict:
    """Expected cost of one image for ``task``: the first available provider's
    price (or the dearest in the route when none has a key yet)."""
    q = quality if quality in ("low", "medium", "high") else "medium"
    if task == "draft":
        q = "low"
    order = available(task, need_reference=(task == "edit")) or routes().get(task, [])
    prov = order[0] if order else None
    usd = COSTS.get(prov, {}).get(q, 0.0) if prov else 0.0
    return {"task": task, "provider": prov, "quality": q, "usd": usd, "credit_tier": CREDIT_TIER[q]}


@dataclass
class RouteResult:
    image: Optional[bytes]
    provider: Optional[str] = None
    usd: float = 0.0
    quality: str = "medium"
    attempts: list = field(default_factory=list)


def run(task: str, prompt: str, width: int = 1024, height: int = 1024, *, quality: str = "medium",
        reference: Optional[bytes] = None, deadline_s: float = 300.0, sleep=time.sleep,
        adapters: Optional[dict] = None) -> RouteResult:
    """Run ``task`` on the first provider that succeeds (policy in the module
    docstring). Raises NoImageProvider when no provider has a key."""
    q = quality if quality in ("low", "medium", "high") else "medium"
    if task == "draft":
        q = "low"
    adapters = adapters or ADAPTERS
    order = available(task, need_reference=reference is not None) if adapters is ADAPTERS else [
        p for p in routes()[task] if p in adapters]
    if not order:
        raise NoImageProvider(f"no image provider with a key can run '{task}'")
    end = time.monotonic() + deadline_s
    res = RouteResult(image=None, quality=q)
    for name in order:
        adapter = adapters[name](_key(name)) if adapters is ADAPTERS else adapters[name]()
        tries = 0
        while time.monotonic() < end:
            tries += 1
            try:
                img = adapter.generate(prompt, width, height, q, reference=reference)
            except ProviderTimeout as e:
                # the provider may have produced and billed the image: never call it again here
                res.attempts.append({"provider": name, "error": "timeout", "possible_charge": True,
                                     "detail": str(e)[:160]})
                break
            except ProviderHTTPError as e:
                res.attempts.append({"provider": name, "error": f"http_{e.status}", "detail": str(e)[:160]})
                if e.status in (429, 503, 529) and tries == 1:
                    wait = min(e.retry_after if e.retry_after is not None else 2.0, 10.0)
                    if time.monotonic() + wait < end:
                        sleep(wait)
                        continue
                break
            except Exception as e:  # malformed answer, download refused, ...
                res.attempts.append({"provider": name, "error": type(e).__name__, "detail": str(e)[:160]})
                break
            if img:
                res.image, res.provider = img, name
                res.usd = COSTS.get(name, {}).get(q, 0.0)
                res.attempts.append({"provider": name, "ok": True})
                return res
            res.attempts.append({"provider": name, "error": "empty"})
            break
    return res


def describe() -> dict:
    """Routing table with which providers have a key (never the keys). Operator view:
    tenants get :func:`describe_public`."""
    return {"routes": routes(), "configured": {p: bool(_key(p)) for p in ADAPTERS},
            "costs": COSTS}


# Opaque engine ids shown to tenants, consistent with the studio's image engines
# (i1 = openai, i2 = google/gemini, i3 = flux via fal); the house providers, their keys
# and their prices stay server-side.
ALIASES: dict[str, str] = {"openai": "i1", "gemini": "i2", "fal": "i3", "ideogram": "i4", "recraft": "i5"}


def alias_of(provider: Optional[str]) -> str:
    return ALIASES.get((provider or "").strip().lower(), "")


def describe_public() -> dict:
    """The routing table for tenants: engine aliases per task and the credit tier of
    each quality. No provider names, key status or provider prices."""
    out_routes = {t: [a for a in (alias_of(p) for p in order) if a] for t, order in routes().items()}
    est = {t: {q: {"task": t, "quality": e["quality"], "credit_tier": e["credit_tier"],
                   "engine": alias_of(e.get("provider"))}
               for q, e in ((q, estimate(t, q)) for q in ("low", "medium", "high"))}
           for t in TASKS}
    return {"routes": out_routes, "estimates": est}
