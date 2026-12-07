"""Secret resolution: admin-pasted keys (persisted in the store) first, then env.

This is what lets you paste API keys in the admin UI instead of redeploying with
new environment variables. Any provider (LLM copy, images, video, screenshots,
storage) resolves its key through :func:`get_secret`, which checks:

    1. the settings store (Convex / JSON) — keys saved from the admin panel
    2. the process environment — keys set as container secrets / .env

Stored settings are cached briefly so a burst of provider calls doesn't hammer
the database. Call :func:`invalidate_secrets_cache` right after saving settings.

Keys are never logged and never returned to the browser in full (see the
``/settings`` endpoint, which masks them).
"""
from __future__ import annotations

import os
import time
from typing import Optional

_TTL = 20.0  # seconds
_cache: dict = {"at": 0.0, "data": {}}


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
    """First non-empty value for any of ``names``, checking the settings store
    (admin-pasted) before the environment. Returns "" if none is set."""
    stored = _stored()
    for n in names:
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
