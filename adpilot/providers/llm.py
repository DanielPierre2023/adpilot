"""LLM providers + a failover router for ad-copy generation.

Four providers, one interface, and an ordered **fallback chain** so you can keep
generating when one key runs out of quota or rate-limits:

    openai      OpenAI Chat Completions
    anthropic   Anthropic Messages
    gemini      Google Gemini (generateContent)
    openrouter  OpenRouter (OpenAI-compatible; any model it proxies)

Keys and models resolve from **either** the environment **or** a per-request
config passed by your backend — so you can plug in different keys at call time and
rotate across providers/keys. The router tries each config in order and returns
the first success. A rate limit or server error (429/5xx/529) gets ONE retry on
the same provider after a short backoff (Retry-After honoured) within an overall
deadline; auth, quota, bad-request and timeout errors move straight to the next
provider. A key that failed auth is rested for a few minutes. If every provider
fails, callers fall back to offline template copy.

Every successful call reports its token usage and an estimated cost
(``router.last_usage``), booked per account and month (providers/costs.py).
Callers may pass a JSON ``schema`` for structured output; providers that reject
it are retried once without it.

Security: API keys live only in env or in the request you pass here. They are
never written to the store, the generated AdSet, or logs.
"""
from __future__ import annotations

import hashlib
import os
import re
import threading
import time
from typing import Any, Optional
from urllib.parse import quote

from pydantic import BaseModel, Field, PrivateAttr

from ..config import Settings, get_settings
from .base import ProviderHTTPError, ProviderTimeout, _http_post, extract_json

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
    # True when the key came with the request/account (the customer pays the
    # provider), False when the house key is used. Not settable from a request.
    _byo: bool = PrivateAttr(default=False)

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
        out = LLMConfig(provider=p, api_key=key, model=model, base_url=base,
                        label=self.label or p, fast_model=fast)
        out._byo = bool(self.api_key) or self._byo or (bool(default_base) and _is_override_key(p))
        return out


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


def _is_override_key(provider: str) -> bool:
    """True when the key for ``provider`` is the account's own (per-request override)."""
    try:
        from ..secrets import _overrides

        ov = _overrides.get() or {}
        return any(ov.get(n) for n in _ENV_KEY.get(provider, ()))
    except Exception:
        return False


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
_PARAM_400 = re.compile(r"temperature|max_tokens|max_completion_tokens|response_format|json_schema|"
                        r"unsupported|not supported|unrecognized|unknown (?:param|field)|"
                        r"responseformat|responsemimetype|output_config|schema", re.I)
# accepted OpenAI-compatible payload shape per (host, model), so later calls skip
# the shapes a model already rejected
_SHAPE_CACHE: dict[tuple[str, str], int] = {}


def _is_param_error(e: Exception) -> bool:
    return isinstance(e, ProviderHTTPError) and e.status in (400, 422) and bool(_PARAM_400.search(str(e)))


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
        self.last_usage: dict = {}

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False,
                  schema: Optional[dict] = None) -> Any:
        headers = {"Authorization": f"Bearer {self.cfg.api_key}", "Content-Type": "application/json"}
        if "openrouter" in self.cfg.base_url:
            headers["HTTP-Referer"] = os.environ.get("ADPILOT_OPENROUTER_REFERER", "https://adpilot.local")
            headers["X-Title"] = os.environ.get("ADPILOT_OPENROUTER_TITLE", "AdPilot")
        url = f"{self.cfg.base_url}/chat/completions"
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        rf = {"response_format": {"type": "json_object"}} if self.json_mode else {}
        sf = ({"response_format": {"type": "json_schema", "json_schema": {
            "name": "result", "strict": True, "schema": schema}}} if (schema and self.json_mode) else {})
        # Newer OpenAI models reject temperature!=1 and want `max_completion_tokens`
        # instead of `max_tokens`; older models want `max_tokens` and accept
        # temperature; some reject response_format. The next shape is tried ONLY
        # when the provider rejected a parameter (HTTP 400/422 naming it) — a rate
        # limit, timeout or auth error is raised at once so the router can decide —
        # and the accepted shape is remembered per model.
        variants = []
        if sf:
            variants += [{"max_completion_tokens": max_tokens, **sf},
                         {"temperature": 0.8, "max_tokens": max_tokens, **sf}]
        variants += [
            {"max_completion_tokens": max_tokens, **rf},                # newer models + json
            {"temperature": 0.8, "max_tokens": max_tokens, **rf},       # classic + json
            {"max_completion_tokens": max_tokens},                      # newer models, no json
            {"temperature": 0.8, "max_tokens": max_tokens},             # classic, no json
        ]
        ckey = (self.cfg.base_url, self.cfg.model + ("+schema" if sf else ""))
        start = _SHAPE_CACHE.get(ckey, 0)
        order = list(range(start, len(variants))) + list(range(0, start))
        last_err: Optional[Exception] = None
        for idx in order:
            try:
                data = _http_post(url, headers, {"model": self.cfg.model, "messages": msgs, **variants[idx]})
            except Exception as e:
                last_err = e
                if _is_param_error(e):
                    continue
                raise
            _SHAPE_CACHE[ckey] = idx
            from .costs import usage_from_response

            self.last_usage = usage_from_response("openai", data)
            return extract_json(data["choices"][0]["message"]["content"])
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
        self.last_usage: dict = {}

    def build_request(self, system: str, user: str, max_tokens: int = 1200,
                      fast: bool = False, schema: Optional[dict] = None) -> tuple[dict, dict]:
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
        if schema:
            # structured output: the first text block is valid JSON for the schema
            payload.setdefault("output_config", {})["format"] = {"type": "json_schema", "schema": schema}
        return headers, payload

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False,
                  schema: Optional[dict] = None) -> Any:
        headers, payload = self.build_request(system, user, max_tokens, fast, schema=schema)
        try:
            data = _http_post(f"{self.cfg.base_url}/messages", headers, payload, timeout=120)
        except ProviderHTTPError as e:
            if not (schema and _is_param_error(e)):
                raise
            headers, payload = self.build_request(system, user, max_tokens, fast)
            data = _http_post(f"{self.cfg.base_url}/messages", headers, payload, timeout=120)
        from .costs import usage_from_response

        self.last_usage = usage_from_response("anthropic", data)
        if self.last_usage:
            self.last_usage["model"] = data.get("model") or payload.get("model")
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
        self.last_usage: dict = {}

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False,
                  schema: Optional[dict] = None) -> Any:
        # key goes in a header (x-goog-api-key), never the URL
        headers = {"x-goog-api-key": self.cfg.api_key, "Content-Type": "application/json"}

        def payload(with_schema: bool) -> dict:
            gc: dict = {"temperature": 0.8, "maxOutputTokens": max_tokens}
            if with_schema:
                gc["responseFormat"] = {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}}
            else:
                gc["responseMimeType"] = "application/json"
            return {
                "system_instruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": gc,
            }

        url = f"{self.cfg.base_url}/models/{quote(self.cfg.model, safe='-._')}:generateContent"
        try:
            data = _http_post(url, headers, payload(bool(schema)))
        except ProviderHTTPError as e:
            if not (schema and _is_param_error(e)):
                raise
            data = _http_post(url, headers, payload(False))
        from .costs import usage_from_response

        self.last_usage = usage_from_response("gemini", data)
        parts = data["candidates"][0]["content"]["parts"]
        return extract_json("".join(p.get("text", "") for p in parts if not p.get("thought")))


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


def _provider_failed(provider: str) -> None:
    """Count a failed provider call (ops metrics, platform admin dashboard). Never raises."""
    try:
        from ..observability import metrics

        metrics.incr(f"provider_failure_llm_{provider}")
    except Exception:
        pass


# Keys that just failed authentication rest for a while instead of being
# retried on every call (key fingerprint -> monotonic time it may be used again).
_COOLDOWN: dict[str, float] = {}
_COOLDOWN_LOCK = threading.Lock()


def _fingerprint(cfg: LLMConfig) -> str:
    return cfg.provider + ":" + hashlib.sha256((cfg.api_key or "").encode()).hexdigest()[:16]


def _cooling(cfg: LLMConfig) -> bool:
    with _COOLDOWN_LOCK:
        until = _COOLDOWN.get(_fingerprint(cfg))
    return bool(until and until > time.monotonic())


def _rest(cfg: LLMConfig, seconds: float) -> None:
    with _COOLDOWN_LOCK:
        _COOLDOWN[_fingerprint(cfg)] = time.monotonic() + seconds


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return default


def classify_error(e: Exception) -> str:
    """'transient' (429/5xx/529: one retry after backoff), 'auth' (401/403: rest
    the key), 'timeout', 'bad_request' (other 4xx), or 'other'."""
    if isinstance(e, ProviderTimeout):
        return "timeout"
    if isinstance(e, ProviderHTTPError):
        if e.transient:
            return "transient"
        if e.status in (401, 403):
            return "auth"
        return "bad_request"
    name = type(e).__name__.lower()
    if "timeout" in name:
        return "timeout"
    return "other"


class LLMRouter:
    """Tries each config in order and returns the first success; see the module
    docstring for the retry policy. ``sleep`` is injectable for tests."""

    def __init__(self, configs: list[LLMConfig], settings: Optional[Settings] = None, *, sleep=None):
        self.settings = settings or get_settings()
        self.configs = [c.resolved(self.settings) for c in configs]
        self.last_provider: Optional[str] = None
        self.last_usage: Optional[dict] = None
        self.usage_log: list[dict] = []
        self._sleep = sleep or time.sleep

    @property
    def name(self) -> str:
        return self.last_provider or "llm"

    @property
    def usable(self) -> bool:
        return any(c.api_key and c.model for c in self.configs)

    def total_usage(self) -> dict:
        """Sum of the usage of every call this router made."""
        out = {"calls": len(self.usage_log), "tokens_in": 0, "tokens_out": 0, "usd": 0.0}
        for u in self.usage_log:
            out["tokens_in"] += int(u.get("tokens_in") or 0)
            out["tokens_out"] += int(u.get("tokens_out") or 0)
            out["usd"] = round(out["usd"] + float(u.get("usd") or 0), 6)
        return out

    def _record(self, cfg: LLMConfig, client, model: str, fast: bool) -> None:
        raw = getattr(client, "last_usage", None)
        if not isinstance(raw, dict) or not (raw.get("tokens_in") or raw.get("tokens_out")):
            self.last_usage = None
            return
        from .costs import book_llm_usage, llm_cost

        used_model = str(raw.get("model") or model)
        usd, est = llm_cost(used_model, raw.get("tokens_in", 0), raw.get("tokens_out", 0),
                            raw.get("cache_read", 0), raw.get("cache_write", 0))
        entry = {"provider": cfg.provider, "model": used_model, "op": "fast" if fast else "chat",
                 "tokens_in": int(raw.get("tokens_in") or 0), "tokens_out": int(raw.get("tokens_out") or 0),
                 "cache_read": int(raw.get("cache_read") or 0), "usd": usd, "estimated": est,
                 "byo": bool(getattr(cfg, "_byo", False))}
        self.last_usage = entry
        self.usage_log.append(entry)
        if len(self.usage_log) > 200:
            del self.usage_log[:100]
        book_llm_usage(entry)

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, fast: bool = False,
                  schema: Optional[dict] = None) -> Any:
        """``fast=True`` marks a simple extraction task: providers with a cheaper
        configured model (Anthropic: ADPILOT_ANTHROPIC_FAST_MODEL) use it.
        ``schema`` asks for structured output matching a JSON schema."""
        errors: list[str] = []
        deadline = time.monotonic() + _env_float("ADPILOT_LLM_DEADLINE_S", 180.0)
        retries = int(_env_float("ADPILOT_LLM_RETRIES", 1))
        usable = [c for c in self.configs if c.api_key and c.model]
        # a resting key is skipped while another usable link remains
        live = [c for c in usable if not _cooling(c)] or usable
        for cfg in self.configs:
            if cfg not in live:
                errors.append(f"{cfg.label}: " + ("resting after an auth error" if cfg in usable
                                                   else "no API key or model"))
                continue
            try:
                client = build_client(cfg)
            except Exception as e:  # missing key/model — skip this link
                errors.append(f"{cfg.label}: {e}")
                continue
            used = cfg.fast_model if (fast and cfg.fast_model) else cfg.model
            attempt = 0
            while True:
                if time.monotonic() > deadline:
                    errors.append(f"{cfg.label}: deadline reached")
                    break
                try:
                    if schema is not None:
                        result = client.chat_json(system, user, max_tokens, fast=fast, schema=schema)
                    else:
                        result = client.chat_json(system, user, max_tokens, fast=fast)
                    self.last_provider = f"{cfg.label}:{used}"
                    self._record(cfg, client, used, fast)
                    return result
                except Exception as e:
                    kind = classify_error(e)
                    errors.append(f"{cfg.label}({used}): {type(e).__name__}: {str(e)[:160]}")
                    _provider_failed(cfg.provider)
                    if kind == "auth":
                        _rest(cfg, _env_float("ADPILOT_LLM_AUTH_REST_S", 600.0))
                    if kind == "transient" and attempt < retries:
                        ra = getattr(e, "retry_after", None)
                        wait = min(ra if ra is not None else 1.5 * (2 ** attempt), 8.0)
                        if time.monotonic() + wait < deadline:
                            attempt += 1
                            self._sleep(wait)
                            continue
                    break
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
    # An explicit ADPILOT_LLM_CHAIN is used in the order given. With no chain set
    # (every provider that has a key is tried), an OpenAI key goes first ("use my
    # GPT key"), unless ADPILOT_LLM_PREFER_OPENAI=0. ADPILOT_LLM_PREFER_OPENAI=1
    # also moves OpenAI first in an explicit chain.
    prefer = (os.environ.get("ADPILOT_LLM_PREFER_OPENAI", "") or "").strip()
    explicit = bool((settings.llm_chain or "").strip())
    if prefer == "1" or (not explicit and prefer != "0"):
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


def chat_fast(router, system: str, user: str, max_tokens: int = 1200,
              schema: Optional[dict] = None) -> Any:
    """Run a cheap extraction call on ``router`` (the fast model where one is set).
    Any other object with a ``chat_json(system, user, max_tokens)`` is called as is
    (``schema`` is only passed to an LLMRouter)."""
    if isinstance(router, LLMRouter):
        return router.chat_json(system, user, max_tokens, fast=True, schema=schema)
    return router.chat_json(system, user, max_tokens=max_tokens)


def chat_structured(router, system: str, user: str, max_tokens: int = 1200,
                    schema: Optional[dict] = None, fast: bool = False) -> Any:
    """``router.chat_json`` with a structured-output schema when the router
    supports it (an LLMRouter); other router objects are called without it."""
    if isinstance(router, LLMRouter):
        return router.chat_json(system, user, max_tokens, fast=fast, schema=schema)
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
