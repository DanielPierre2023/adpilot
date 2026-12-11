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
    # cheaper model for simple extraction tasks (``fast=True`` calls); set from settings
    # only when the model itself wasn't chosen explicitly
    fast_model: str = ""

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
        fast = self.fast_model
        if not fast and not self.model and p == "anthropic":
            fast = getattr(settings, "anthropic_fast_model", "") or ""
        return LLMConfig(provider=p, api_key=key, model=model, base_url=base,
                         label=self.label or p, fast_model=fast)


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

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False) -> Any:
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


# Claude models that reject non-default sampling parameters (temperature/top_p/top_k)
# and run adaptive thinking by default: the 5 family (Opus/Sonnet/Haiku/Fable/Mythos 5.x)
# and Opus 4.7/4.8. Older models still accept temperature.
_CLAUDE_NO_SAMPLING = re.compile(r"^claude-(?:(?:opus|sonnet|haiku|fable|mythos)-5|opus-4-[78])")
# Models with a server-side refusal fallback (beta). Claude Haiku 5.5 has none: sending
# `fallbacks` there is pointless ("default") or a 400 (a list).
_CLAUDE_SERVER_FALLBACK = re.compile(r"^claude-(?:sonnet-5-5|opus-5|fable-5)")
_ANTHROPIC_FALLBACK_BETA = "server-side-fallback-2026-07-01"
_ANTHROPIC_EFFORTS = ("low", "medium", "high", "xhigh", "max")


class _AnthropicClient:
    """Anthropic Messages API over raw HTTP (the project's providers share one httpx
    path). Current-model rules applied here, per Anthropic's docs:
    - no temperature on the Claude 5 family / Opus 4.7+ (non-default values are a 400);
    - adaptive thinking is on by default and spends output tokens, so max_tokens gets
      headroom and depth is set with output_config.effort (low for fast tasks);
    - the reply may contain thinking blocks: only ``text`` blocks are read;
    - stop_reason "refusal" / "max_tokens" are failures (the router moves on)."""

    def __init__(self, cfg: LLMConfig):
        if not cfg.api_key:
            raise RuntimeError(f"{cfg.label}: no API key")
        self.cfg = cfg

    def build_request(self, system: str, user: str, max_tokens: int = 1200,
                      fast: bool = False) -> tuple[dict, dict]:
        model = (self.cfg.fast_model if (fast and self.cfg.fast_model) else self.cfg.model)
        headers = {"x-api-key": self.cfg.api_key, "anthropic-version": "2023-06-01",
                   "Content-Type": "application/json"}
        payload: dict = {
            "model": model, "max_tokens": max_tokens,
            # one explicit cache breakpoint on the system prompt: it is stable per task and
            # brand (brand memory leads it), so repeat calls read it from the prompt cache.
            # Below the model's minimum cacheable length this is a silent no-op.
            "system": [{"type": "text", "text": system + "\nRespond with valid JSON only, no prose.",
                        "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user}],
        }
        if _CLAUDE_NO_SAMPLING.match(model or ""):
            payload["max_tokens"] = max(int(max_tokens) * 4, 8000)
            effort = "low" if fast else (os.environ.get("ADPILOT_ANTHROPIC_EFFORT", "") or "medium").strip().lower()
            if effort not in _ANTHROPIC_EFFORTS:
                effort = "medium"
            payload["output_config"] = {"effort": effort}
            if _CLAUDE_SERVER_FALLBACK.match(model) and os.environ.get("ADPILOT_ANTHROPIC_FALLBACKS", "1") != "0":
                headers["anthropic-beta"] = _ANTHROPIC_FALLBACK_BETA
                payload["fallbacks"] = "default"
        else:
            payload["temperature"] = 0.8
        return headers, payload

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False) -> Any:
        headers, payload = self.build_request(system, user, max_tokens, fast)
        data = _http_post(f"{self.cfg.base_url}/messages", headers, payload, timeout=120)
        stop = data.get("stop_reason")
        if stop == "refusal":
            raise RuntimeError("anthropic: the request was declined (stop_reason=refusal)")
        if stop == "max_tokens":
            raise RuntimeError("anthropic: the reply hit max_tokens before finishing")
        text = "".join(b.get("text", "") for b in (data.get("content") or [])
                       if isinstance(b, dict) and b.get("type") == "text")
        return extract_json(text)


class _GeminiClient:
    def __init__(self, cfg: LLMConfig):
        if not cfg.api_key:
            raise RuntimeError(f"{cfg.label}: no API key")
        self.cfg = cfg

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False) -> Any:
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

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False) -> Any:
        """``fast=True`` marks a simple extraction task: providers with a cheaper
        configured model (Anthropic: ADPILOT_ANTHROPIC_FAST_MODEL) use it."""
        errors: list[str] = []
        for cfg in self.configs:
            try:
                client = build_client(cfg)
            except Exception as e:  # missing key/model — skip this link
                errors.append(f"{cfg.label}: {e}")
                continue
            try:
                result = client.chat_json(system, user, max_tokens, fast=fast)
                used = cfg.fast_model if (fast and cfg.fast_model) else cfg.model
                self.last_provider = f"{cfg.label}:{used}"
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


def chat_fast(router, system: str, user: str, max_tokens: int = 1200) -> Any:
    """Run a cheap extraction call on ``router`` (the fast model where one is set).
    Any other object with a ``chat_json(system, user, max_tokens)`` is called as is."""
    if isinstance(router, LLMRouter):
        return router.chat_json(system, user, max_tokens, fast=True)
    return router.chat_json(system, user, max_tokens=max_tokens)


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
