"""LLM providers + a failover router for ad-copy generation.

Four providers, one interface, and an ordered **fallback chain** so you can keep
generating when one key runs out of quota or rate-limits:

    openai      OpenAI Chat Completions
    anthropic   Anthropic Messages
    gemini      Google Gemini (generateContent)
    openrouter  OpenRouter (OpenAI-compatible; any model it proxies)

Keys and models resolve from **either** the environment **or** a per-request
config passed by your backend — so you can plug in different keys at call time and
rotate across providers/keys. The router tries each config in order and moves to
the next on *any* failure (quota, 429, auth, network, bad JSON), returning the
first success. If every provider fails, callers fall back to offline template copy.

Security: API keys live only in env or in the request you pass here. They are
never written to the store, the generated AdSet, or logs.
"""
from __future__ import annotations

import os
import re
from typing import Any, Optional
from urllib.parse import quote

from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from .base import _http_post, extract_json

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
_ENV_KEY = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "openrouter": ("OPENROUTER_API_KEY",),
}
_DEFAULT_BASE = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}
# When no explicit ADPILOT_LLM_CHAIN is configured, try every provider and use
# whichever one has a key (pasted in the admin or set in env). This is what makes
# "paste any key -> real AI copy" work with zero other configuration.
_DEFAULT_CHAIN = ["anthropic", "openai", "gemini", "openrouter"]


class LLMConfig(BaseModel):
    """One link in the fallback chain. Blank api_key/model fall back to env/settings."""
    provider: str                       # openai | anthropic | gemini | openrouter
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    label: str = ""                     # optional friendly name for logs

    def resolved(self, settings: Settings) -> "LLMConfig":
        p = self.provider.lower().strip()
        model = self.model or _default_model(p, settings)
        # SECURITY: for a known provider ALWAYS use its official API host, never a
        # request-supplied base_url — otherwise a request could set base_url to an
        # attacker host and, with a blank api_key, have the server send its OWN
        # stored key there (key exfiltration + SSRF). A custom base_url is only
        # honoured for an unknown provider, and then only with a key the request
        # itself supplied (never the server's).
        default_base = _DEFAULT_BASE.get(p)
        if default_base:
            base = default_base
            key = self.api_key or _env_key(p)        # server key is safe: goes to the real host
        else:
            base = self.base_url                     # unknown provider: request's own base
            key = self.api_key                       # and only the request's own key
        return LLMConfig(provider=p, api_key=key, model=model, base_url=base,
                         label=self.label or p)


# --------------------------------------------------------------------------- #
# Per-request configs (from an API caller) — what they may and may not do
# --------------------------------------------------------------------------- #
MAX_REQUEST_LLM_CONFIGS = 4
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,119}$")


class LLMConfigRejected(ValueError):
    """A per-request LLM config the server refuses to run."""


def house_models(provider: str, settings: Settings) -> set[str]:
    """Models a request may run on the HOUSE key for ``provider``: the configured
    defaults, plus any listed in ADPILOT_HOUSE_MODELS ("provider:model,...")."""
    p = (provider or "").lower().strip()
    allowed = {_default_model(p, settings)}
    if p == "anthropic":
        allowed.add(getattr(settings, "anthropic_fast_model", "") or "")
    for item in (os.environ.get("ADPILOT_HOUSE_MODELS", "") or "").split(","):
        prov, _, model = item.strip().partition(":")
        if prov.strip().lower() == p and model.strip():
            allowed.add(model.strip())
    return {m for m in allowed if m}


def check_request_configs(configs, settings: Optional[Settings] = None) -> list[LLMConfig]:
    """Validate an API caller's per-request LLM chain.

    - only the known providers (their official hosts are always used);
    - a config WITHOUT its own api_key runs on the house key, so its model must be
      one of :func:`house_models` (a caller can't pick an expensive model on our bill);
    - a config WITH its own key (BYO) may name any well-formed model;
    - model names are restricted to a safe charset (they are interpolated into URLs).
    Raises LLMConfigRejected."""
    settings = settings or get_settings()
    out: list[LLMConfig] = []
    items = list(configs or [])
    if len(items) > MAX_REQUEST_LLM_CONFIGS:
        raise LLMConfigRejected(f"at most {MAX_REQUEST_LLM_CONFIGS} llm configs")
    for c in items:
        cfg = c if isinstance(c, LLMConfig) else LLMConfig(**c)
        p = cfg.provider.lower().strip()
        if p not in _DEFAULT_BASE:
            raise LLMConfigRejected(f"unknown llm provider {cfg.provider!r}")
        model = (cfg.model or "").strip()
        if model and not _MODEL_RE.match(model):
            raise LLMConfigRejected("invalid model name")
        if not (cfg.api_key or "").strip():
            if model and model not in house_models(p, settings):
                raise LLMConfigRejected(
                    f"model {model!r} needs your own {p} api_key (house keys run the default models only)")
        out.append(LLMConfig(provider=p, api_key=(cfg.api_key or "").strip(), model=model,
                             label=(cfg.label or "")[:40]))
    return out


def _env_key(provider: str) -> str:
    # Resolve from the settings store (admin-pasted keys) first, then env.
    from ..secrets import get_secret

    return get_secret(*_ENV_KEY.get(provider, ()))


def _default_model(provider: str, settings: Settings) -> str:
    return {
        "openai": settings.openai_model,
        "anthropic": settings.anthropic_model,
        "gemini": settings.gemini_model,
        "openrouter": settings.openrouter_model,
    }.get(provider, "")


# --------------------------------------------------------------------------- #
# Clients
# --------------------------------------------------------------------------- #
class _OpenAICompatClient:
    """OpenAI Chat Completions — also serves OpenRouter and any OpenAI-compatible
    endpoint via base_url."""

    def __init__(self, cfg: LLMConfig, json_mode: bool = True):
        if not cfg.api_key:
            raise RuntimeError(f"{cfg.label}: no API key")
        if not cfg.model:
            raise RuntimeError(f"{cfg.label}: no model")
        self.cfg = cfg
        self.json_mode = json_mode

    def chat_json(self, system: str, user: str, max_tokens: int = 1200) -> Any:
        headers = {"Authorization": f"Bearer {self.cfg.api_key}", "Content-Type": "application/json"}
        if "openrouter" in self.cfg.base_url:
            headers["HTTP-Referer"] = os.environ.get("ADPILOT_OPENROUTER_REFERER", "https://adpilot.local")
            headers["X-Title"] = os.environ.get("ADPILOT_OPENROUTER_TITLE", "AdPilot")
        url = f"{self.cfg.base_url}/chat/completions"
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        rf = {"response_format": {"type": "json_object"}} if self.json_mode else {}
        # Newer OpenAI models reject temperature!=1 and want `max_completion_tokens`
        # instead of `max_tokens`; older models want `max_tokens` and accept
        # temperature; some reject response_format. Try the shapes in order and use
        # whichever the model/account accepts — instead of failing the whole
        # provider on the first 400 (which silently dropped OpenAI before).
        variants = [
            {"temperature": 0.8, "max_tokens": max_tokens, **rf},       # classic + json
            {"max_completion_tokens": max_tokens, **rf},                # newer models + json
            {"max_completion_tokens": max_tokens},                      # newer models, no json
            {"temperature": 0.8, "max_tokens": max_tokens},             # classic, no json
        ]
        last_err: Optional[Exception] = None
        for extra in variants:
            try:
                data = _http_post(url, headers, {"model": self.cfg.model, "messages": msgs, **extra})
                return extract_json(data["choices"][0]["message"]["content"])
            except Exception as e:
                last_err = e
        raise last_err if last_err else RuntimeError("OpenAI chat: no response")


class _AnthropicClient:
    def __init__(self, cfg: LLMConfig):
        if not cfg.api_key:
            raise RuntimeError(f"{cfg.label}: no API key")
        self.cfg = cfg

    def chat_json(self, system: str, user: str, max_tokens: int = 1200) -> Any:
        headers = {"x-api-key": self.cfg.api_key, "anthropic-version": "2023-06-01",
                   "Content-Type": "application/json"}
        payload = {
            "model": self.cfg.model, "max_tokens": max_tokens, "temperature": 0.8,
            "system": system + "\nRespond with valid JSON only, no prose.",
            "messages": [{"role": "user", "content": user}],
        }
        data = _http_post(f"{self.cfg.base_url}/messages", headers, payload)
        text = "".join(b.get("text", "") for b in data.get("content", []))
        return extract_json(text)


class _GeminiClient:
    def __init__(self, cfg: LLMConfig):
        if not cfg.api_key:
            raise RuntimeError(f"{cfg.label}: no API key")
        self.cfg = cfg

    def chat_json(self, system: str, user: str, max_tokens: int = 1200) -> Any:
        # key goes in a header (x-goog-api-key), never the URL
        headers = {"x-goog-api-key": self.cfg.api_key, "Content-Type": "application/json"}
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json",
                                 "maxOutputTokens": max_tokens},
        }
        url = f"{self.cfg.base_url}/models/{quote(self.cfg.model, safe='-._')}:generateContent"
        data = _http_post(url, headers, payload)
        parts = data["candidates"][0]["content"]["parts"]
        return extract_json("".join(p.get("text", "") for p in parts))


def build_client(cfg: LLMConfig):
    p = cfg.provider.lower()
    if p == "anthropic":
        return _AnthropicClient(cfg)
    if p == "gemini":
        return _GeminiClient(cfg)
    if p == "openrouter":
        return _OpenAICompatClient(cfg, json_mode=False)  # not all OR models accept json_mode
    if p == "openai":
        return _OpenAICompatClient(cfg, json_mode=True)
    raise ValueError(f"Unknown LLM provider: {cfg.provider!r}")


# --------------------------------------------------------------------------- #
# Router (the fallback chain)
# --------------------------------------------------------------------------- #
class LLMAllFailed(RuntimeError):
    pass


class LLMRouter:
    """Tries each config in order; returns the first success. Moves to the next on
    ANY error (quota/rate-limit/auth/network/parse) so a drained key never stops you."""

    def __init__(self, configs: list[LLMConfig], settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.configs = [c.resolved(self.settings) for c in configs]
        self.last_provider: Optional[str] = None

    @property
    def name(self) -> str:
        return self.last_provider or "llm"

    @property
    def usable(self) -> bool:
        return any(c.api_key and c.model for c in self.configs)

    def chat_json(self, system: str, user: str, max_tokens: int = 1200) -> Any:
        errors: list[str] = []
        for cfg in self.configs:
            try:
                client = build_client(cfg)
            except Exception as e:  # missing key/model — skip this link
                errors.append(f"{cfg.label}: {e}")
                continue
            try:
                result = client.chat_json(system, user, max_tokens)
                self.last_provider = f"{cfg.label}:{cfg.model}"
                return result
            except Exception as e:  # quota, 429, auth, network, bad JSON -> next link
                errors.append(f"{cfg.label}({cfg.model}): {type(e).__name__}: {str(e)[:160]}")
                continue
        raise LLMAllFailed("all LLM providers failed: " + " | ".join(errors))


# --------------------------------------------------------------------------- #
# Factory
# --------------------------------------------------------------------------- #
def _chain_from_env(settings: Settings) -> list[LLMConfig]:
    """Build a chain from ADPILOT_LLM_CHAIN (e.g. 'anthropic,openai,gemini,openrouter'),
    keeping only providers that actually have a key. Falls back to the single
    ADPILOT_LLM_PROVIDER for backward compatibility."""
    chain = [p.strip().lower() for p in (settings.llm_chain or "").split(",") if p.strip()]
    if not chain:
        single = (settings.llm_provider or "echo").lower()
        if single and single not in ("echo", "offline", "none"):
            chain = [single]
        else:
            chain = list(_DEFAULT_CHAIN)  # try all; keep whichever has a key
    configs: list[LLMConfig] = []
    for p in chain:
        cfg = LLMConfig(provider=p).resolved(settings)
        if cfg.api_key and cfg.model:
            configs.append(cfg)
    # Honour "use my GPT key": when OpenAI has a usable key, try it first. Stable
    # sort keeps the rest of the configured order, and the chain still falls back
    # to the other providers if OpenAI errors.
    configs.sort(key=lambda c: 0 if c.provider == "openai" else 1)
    return configs


def get_llm(
    settings: Optional[Settings] = None,
    configs: Optional[list] = None,
) -> Optional[LLMRouter]:
    """Return a router, or None for offline.

    ``configs`` (from a request / backend) wins over env. Each item may be an
    ``LLMConfig`` or a plain dict ``{provider, api_key?, model?, base_url?}``.
    """
    settings = settings or get_settings()
    if configs:
        normalized = [c if isinstance(c, LLMConfig) else LLMConfig(**c) for c in configs]
        router = LLMRouter(normalized, settings)
        return router if router.usable else None
    env_chain = _chain_from_env(settings)
    if not env_chain:
        return None
    return LLMRouter(env_chain, settings)


def describe_chain(settings: Optional[Settings] = None) -> list[dict]:
    """Summarise the configured LLM chain for ops/visibility — provider + model +
    whether a key is present. **Never returns the keys themselves.**"""
    settings = settings or get_settings()
    chain = [p.strip().lower() for p in (settings.llm_chain or "").split(",") if p.strip()]
    if not chain:
        single = (settings.llm_provider or "echo").lower()
        if single and single not in ("echo", "offline", "none"):
            chain = [single]
        else:
            chain = list(_DEFAULT_CHAIN)
    out: list[dict] = []
    for p in chain:
        cfg = LLMConfig(provider=p).resolved(settings)
        out.append({"provider": p, "model": cfg.model, "has_key": bool(cfg.api_key)})
    return out
