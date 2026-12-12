"""Secret resolution: admin-pasted keys (persisted in the store) first, then env.

This is what lets you paste API keys in the admin UI instead of redeploying with
new environment variables. Any provider (LLM copy, images, video, screenshots,
storage) resolves its key through :func:`get_secret`, which checks:

    1. a per-request override (a workspace's own key, set by the request handler)
    2. the process environment — Cloudflare Worker secrets copied into the container

Provider keys and app secrets (:data:`ENV_ONLY`) are **environment-only**: they are
set in the Cloudflare dashboard (Variables and Secrets) or Convex, never pasted into
the admin console, and a value that an older build stored in the settings store is
ignored. Plain settings (the usage cap, bootstrap markers) still come from the store,
cached briefly so a burst of reads doesn't hammer the database; call
:func:`invalidate_secrets_cache` right after saving one.

Keys are never logged and never returned to the browser in full (``/settings`` only
says whether a key is set).
"""
from __future__ import annotations

import contextvars
import os
import time
from typing import Optional

_TTL = 20.0  # seconds
_cache: dict = {"at": 0.0, "data": {}}

# Names that are read from the environment only (docs/OPERATOR_KEYS.md): a value stored
# in the settings store under one of these names is ignored.
ENV_ONLY = frozenset({
    "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY",
    "WAVESPEED_API_KEY", "FAL_KEY", "FAL_API_KEY", "IDEOGRAM_API_KEY", "RECRAFT_API_KEY", "ELEVENLABS_API_KEY",
    "RUNWAYML_API_SECRET", "RUNWAY_API_KEY", "REPLICATE_API_TOKEN", "ADPILOT_CF_ACCOUNT_ID", "ADPILOT_CF_BROWSER_TOKEN",
    "META_APP_ID", "META_APP_SECRET", "ADPILOT_META_AD_LIBRARY_TOKEN", "STRIPE_SECRET_KEY",
    "STRIPE_WEBHOOK_SECRET", "RESEND_API_KEY", "ADPILOT_BACKEND_KEY", "ADPILOT_AUTH_SECRET",
    "ADPILOT_ENCRYPTION_KEY", "ADPILOT_CRON_SECRET", "ADPILOT_SETUP_TOKEN",
})

# Per-request key overrides (an account's OWN "bring your own key" values), keyed
# by the same env-var names providers look up. Set at the top of a request and
# cleared in a finally, so one account's key never bleeds into another's. A
# contextvar (not a global) keeps it correct when sync handlers run in a
# threadpool. Overrides win over both the stored and the env key, so a customer's
# own key is used for their own generations instead of the house key.
_overrides: "contextvars.ContextVar[Optional[dict]]" = contextvars.ContextVar(
    "adpilot_key_overrides", default=None)


def set_key_overrides(mapping: Optional[dict]) -> object:
    """Install per-request key overrides ({ENV_NAME: value}); returns a token to
    pass to ``reset_key_overrides``."""
    return _overrides.set({k: v for k, v in (mapping or {}).items() if v} or None)


def reset_key_overrides(token: object) -> None:
    try:
        _overrides.reset(token)  # type: ignore[arg-type]
    except Exception:
        _overrides.set(None)


def _stored() -> dict:
    now = time.time()
    if now - _cache["at"] < _TTL and _cache["data"] is not None:
        return _cache["data"]
    data: dict = {}
    try:
        from .store import get_store

        data = get_store().list_settings() or {}
    except Exception:
        data = {}
    _cache["at"] = now
    _cache["data"] = data
    return data


def get_secret(*names: str) -> str:
    """First non-empty value for any of ``names``, checking a per-request override
    (an account's own key) first, then the settings store (admin-pasted), then the
    environment. Returns "" if none is set."""
    ov = _overrides.get()
    if ov:
        for n in names:
            v = ov.get(n)
            if v:
                return str(v).strip()
    if any(n not in ENV_ONLY for n in names):
        stored = _stored()
        for n in names:
            if n in ENV_ONLY:
                continue
            v = stored.get(n)
            if v:
                return str(v).strip()
    for n in names:
        v = os.environ.get(n)
        if v:
            return v.strip()
    return ""


def get_setting(name: str, default: str = "") -> str:
    """Like get_secret but for a single name (config values, not just secrets)."""
    return get_secret(name) or default


def invalidate_secrets_cache() -> None:
    """Drop the cached settings so the next read reflects a just-saved change."""
    _cache["at"] = 0.0
    _cache["data"] = {}
