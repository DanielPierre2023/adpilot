"""Shared provider plumbing: JSON extraction + a tiny HTTP helper.

Providers are intentionally thin wrappers over REST endpoints (via ``httpx`` when
available, falling back to ``requests``) so the package has no hard dependency on
any vendor SDK. Swapping OpenAI for Anthropic (or a self-hosted model) is a
config change, not a code change.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional


def _http_post(url: str, headers: dict, payload: dict, timeout: int = 60) -> dict:
    try:
        import httpx

        r = httpx.post(url, headers=headers, json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except ImportError:
        import requests

        r = requests.post(url, headers=headers, json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json()


def extract_json(text: str) -> Any:
    """Best-effort parse of a model response that should contain JSON.

    Handles ```json fenced blocks and leading/trailing prose.
    """
    if not text:
        raise ValueError("empty model response")
    text = text.strip()
    # strip code fences
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # find the first balanced [...] or {...}
    for opener, closer in (("[", "]"), ("{", "}")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            snippet = text[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                continue
    raise ValueError(f"could not parse JSON from model response: {text[:200]!r}")
