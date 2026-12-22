"""Token and image cost estimates, and per-account usage books.

LLM prices are USD per 1M tokens. Anthropic list prices come from Anthropic's
published model table; other providers' prices change often, so anything not
listed uses a conservative default and is marked ``estimated``. Operators can
override or add models with ``ADPILOT_LLM_PRICES`` (JSON:
``{"model-id": [input_per_1m, output_per_1m]}``).

Usage is booked on the records/counters API under the collection
``llm_usage``, one counter row per account and month (``rid`` = ``YYYY-MM``):
``calls``, ``tokens_in``, ``tokens_out``, ``usd`` and ``usd_byo`` (spend that ran
on the customer's own key, which the house does not pay for).
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Optional

# input, output per 1M tokens
_LLM_PRICES: dict[str, tuple[float, float]] = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-fable-5-1": (10.0, 50.0),
    "claude-fable-5": (10.0, 50.0),
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-opus-4-8": (5.0, 25.0),
    "claude-opus-4-7": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-haiku-4-5": (1.0, 5.0),
}
_DEFAULT_PRICE = (3.0, 15.0)
# cache-read USD per 1M tokens where the published table lists one; other
# models use _CACHE_READ_MULT x the input price
_CACHE_READ_PRICES: dict[str, float] = {
    "claude-fable-5-2": 0.20, "claude-opus-5-6": 0.40, "claude-opus-5-5": 0.20, "claude-sonnet-5-5": 0.10,
}
_CACHE_READ_MULT = 0.1
_CACHE_WRITE_MULT = 1.25

USAGE_COLLECTION = "llm_usage"


def _overrides() -> dict:
    raw = os.environ.get("ADPILOT_LLM_PRICES", "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return {str(k): (float(v[0]), float(v[1])) for k, v in data.items()
                if isinstance(v, (list, tuple)) and len(v) >= 2}
    except (ValueError, TypeError, IndexError):
        return {}


def llm_price(model: str) -> tuple[float, float, bool]:
    """(input_per_1m, output_per_1m, estimated)."""
    m = (model or "").strip().lower()
    ov = _overrides()
    if m in ov:
        return ov[m][0], ov[m][1], False
    if m in _LLM_PRICES:
        return _LLM_PRICES[m][0], _LLM_PRICES[m][1], False
    # strip a date or variant suffix the table does not list (e.g. -20260101)
    base = re.sub(r"-\d{8}$", "", m)
    if base in _LLM_PRICES:
        return _LLM_PRICES[base][0], _LLM_PRICES[base][1], False
    return _DEFAULT_PRICE[0], _DEFAULT_PRICE[1], True


def llm_cost(model: str, tokens_in: int = 0, tokens_out: int = 0,
             cache_read: int = 0, cache_write: int = 0) -> tuple[float, bool]:
    pin, pout, est = llm_price(model)
    m = re.sub(r"-\d{8}$", "", (model or "").strip().lower())
    cread = _CACHE_READ_PRICES.get(m, pin * _CACHE_READ_MULT)
    usd = (max(0, tokens_in) * pin + max(0, tokens_out) * pout
           + max(0, cache_read) * cread
           + max(0, cache_write) * pin * _CACHE_WRITE_MULT) / 1_000_000
    return round(usd, 6), est


def usage_from_response(provider: str, data: dict) -> dict:
    """Token counts from a provider response body, or {} when absent."""
    if not isinstance(data, dict):
        return {}
    p = (provider or "").lower()
    u = data.get("usage") if p != "gemini" else data.get("usageMetadata")
    if not isinstance(u, dict):
        return {}
    if p == "anthropic":
        return {"tokens_in": int(u.get("input_tokens") or 0),
                "tokens_out": int(u.get("output_tokens") or 0),
                "cache_read": int(u.get("cache_read_input_tokens") or 0),
                "cache_write": int(u.get("cache_creation_input_tokens") or 0)}
    if p == "gemini":
        return {"tokens_in": int(u.get("promptTokenCount") or 0),
                "tokens_out": int(u.get("candidatesTokenCount") or 0)
                + int(u.get("thoughtsTokenCount") or 0),
                "cache_read": int(u.get("cachedContentTokenCount") or 0)}
    # OpenAI-compatible
    details = u.get("prompt_tokens_details") or {}
    cached = int(details.get("cached_tokens") or 0) if isinstance(details, dict) else 0
    return {"tokens_in": max(0, int(u.get("prompt_tokens") or 0) - cached),
            "tokens_out": int(u.get("completion_tokens") or 0),
            "cache_read": cached}


def month_rid(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).strftime("%Y-%m")


def book_llm_usage(entry: dict, account_id: Optional[str] = None) -> None:
    """Add one call's usage to the account's monthly counters. Best-effort:
    accounting must never fail a generation."""
    try:
        from .. import request_ctx
        from ..store import get_store

        acct = account_id or request_ctx.get_account()
        store = get_store()
        rid = month_rid()
        usd = float(entry.get("usd") or 0)
        store.add_counter(USAGE_COLLECTION, rid, "calls", 1, acct)
        store.add_counter(USAGE_COLLECTION, rid, "tokens_in", int(entry.get("tokens_in") or 0), acct)
        store.add_counter(USAGE_COLLECTION, rid, "tokens_out", int(entry.get("tokens_out") or 0), acct)
        store.add_counter(USAGE_COLLECTION, rid, "usd_byo" if entry.get("byo") else "usd", usd, acct)
    except Exception:
        pass


def llm_usage(account_id: Optional[str], month: Optional[str] = None) -> dict:
    """The account's booked LLM usage for a month."""
    try:
        from ..store import get_store

        c = get_store().get_counters(USAGE_COLLECTION, month or month_rid(), account_id)
    except Exception:
        c = {}
    return {"month": month or month_rid(),
            "calls": int(c.get("calls", 0) or 0),
            "tokens_in": int(c.get("tokens_in", 0) or 0),
            "tokens_out": int(c.get("tokens_out", 0) or 0),
            "usd": round(float(c.get("usd", 0) or 0), 4),
            "usd_byo": round(float(c.get("usd_byo", 0) or 0), 4)}
