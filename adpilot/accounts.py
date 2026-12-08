"""Accounts — the per-tenant home for providers, keys and token balance.

Each customer workspace is one account. It carries:
  * ``plan`` and a ``tokens`` balance  (included / purchased / used)      -> billing
  * ``providers`` — the engine chosen per medium (image/video)            -> BYO choice
  * ``keys`` — the account's OWN provider API keys, server-side only      -> BYO keys

Daniel's model: GPT Image 2 (openai) is the house image default and Kling the house
video default; any account can switch to another engine by adding its own key.
Consumption is NOT capped — a user may top up and spend without limit; we only
meter what they used and show it in tokens and EUR.

One ``default`` account stands in for today's single workspace (unlimited, no key
needed — it uses the house keys) so everything keeps working before full signup-
per-tenant lands. Records live in the shared settings store, keyed
``__acct__<id>`` — same pattern as users and connections.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Optional

from . import billing

ACCT_PREFIX = "__acct__"
DEFAULT_ACCOUNT = "default"
_TTL = 10.0
_cache: dict = {"at": 0.0, "by_id": {}}


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(aid: str) -> str:
    return (aid or "").strip().lower() or DEFAULT_ACCOUNT


def _key(aid: str) -> str:
    return ACCT_PREFIX + _norm(aid)


def _blank(aid: str, name: str = "", plan: str = "starter") -> dict:
    included = -1 if _norm(aid) == DEFAULT_ACCOUNT else billing.PLAN_TOKENS.get(plan, 0)
    return {
        "id": _norm(aid),
        "name": name or _norm(aid),
        "plan": "owner" if _norm(aid) == DEFAULT_ACCOUNT else plan,
        "providers": {},                       # {"image": "openai", "video": "kling"}
        "keys": {},                            # {"openai": "...", "kling": "..."} server-side
        "tokens": {"included": included, "purchased": 0, "used": 0},  # included<0 => unlimited
        "created_at": _now_iso(),
    }


def _load() -> dict:
    now = time.time()
    if now - _cache["at"] < _TTL and _cache["by_id"]:
        return _cache["by_id"]
    out: dict = {}
    try:
        for k, v in (_store().list_settings() or {}).items():
            if isinstance(k, str) and k.startswith(ACCT_PREFIX):
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                    if isinstance(rec, dict) and rec.get("id"):
                        out[_norm(rec["id"])] = rec
                except Exception:
                    pass
    except Exception:
        out = {}
    _cache.update(at=now, by_id=out)
    return out


def invalidate() -> None:
    _cache.update(at=0.0, by_id={})


def list_accounts() -> list[dict]:
    return list(_load().values())


def get_account(aid: str) -> Optional[dict]:
    return _load().get(_norm(aid))


def save_account(rec: dict) -> dict:
    rec = dict(rec)
    rec["id"] = _norm(rec.get("id"))
    rec.setdefault("created_at", _now_iso())
    rec.setdefault("tokens", {"included": 0, "purchased": 0, "used": 0})
    rec.setdefault("providers", {})
    rec.setdefault("keys", {})
    _store().set_setting(_key(rec["id"]), json.dumps(rec))
    invalidate()
    return rec


def get_or_create(aid: str, **defaults) -> dict:
    rec = get_account(aid)
    if rec:
        return rec
    return save_account(_blank(aid, **defaults))


def ensure_default() -> dict:
    """The house account — unlimited, uses the house keys. Idempotent."""
    return get_or_create(DEFAULT_ACCOUNT)


def current_account_id(user: Optional[dict]) -> str:
    """The account behind a request. Multi-tenant signups will stamp
    ``account_id`` on the user; until then everyone is the default workspace."""
    return _norm((user or {}).get("account_id") or DEFAULT_ACCOUNT)


# --- providers & keys (BYO) --------------------------------------------- #
def provider_for(account: Optional[dict], media: str) -> str:
    """The engine this account uses for a medium — its override, else the house
    default (openai for images, kling for video)."""
    house = billing.DEFAULT_IMAGE_ENGINE if media == "image" else billing.DEFAULT_VIDEO_ENGINE
    if not account:
        return house
    return (account.get("providers") or {}).get(media) or house


def key_for(account: Optional[dict], provider: str) -> Optional[str]:
    """The account's OWN key for a provider (BYO), or None -> caller uses the
    house key. Never leaves the server."""
    if not account:
        return None
    return (account.get("keys") or {}).get((provider or "").lower()) or None


# which env-var name(s) each provider's key is looked up under (see secrets.get_secret)
PROVIDER_ENV = {
    "openai": ["OPENAI_API_KEY"],
    "anthropic": ["ANTHROPIC_API_KEY"],
    "google": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "openrouter": ["OPENROUTER_API_KEY"],
    "flux": ["FLUX_API_KEY", "BFL_API_KEY"],
    "replicate": ["REPLICATE_API_TOKEN"],
    "kling": ["KLING_API_KEY"],
    "seedance": ["SEEDANCE_API_KEY"],
    "runway": ["RUNWAY_API_KEY"],
    "veo": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
}


def env_key_overrides(account: Optional[dict]) -> dict:
    """Map this account's BYO keys to the env-var names providers resolve, so a
    request can install them via secrets.set_key_overrides. Empty when the account
    brought no keys -> the house keys are used."""
    out: dict = {}
    for provider, value in ((account or {}).get("keys") or {}).items():
        if not value:
            continue
        for env_name in PROVIDER_ENV.get((provider or "").lower(), []):
            out[env_name] = value
    return out


def set_provider(aid: str, media: str, engine: str) -> dict:
    rec = get_or_create(aid)
    rec.setdefault("providers", {})[media] = (engine or "").lower()
    return save_account(rec)


def set_key(aid: str, provider: str, key: str) -> dict:
    rec = get_or_create(aid)
    rec.setdefault("keys", {})[(provider or "").lower()] = key
    return save_account(rec)


def delete_key(aid: str, provider: str) -> dict:
    rec = get_or_create(aid)
    (rec.get("keys") or {}).pop((provider or "").lower(), None)
    return save_account(rec)


# --- token metering ------------------------------------------------------ #
def meter(aid: str, tokens: int, note: str = "") -> dict:
    """Record consumed tokens against an account. Never blocks and never raises —
    consumption is unlimited; we only count it. Returns the account's usage."""
    try:
        rec = get_or_create(aid)
        t = rec.setdefault("tokens", {"included": 0, "purchased": 0, "used": 0})
        t["used"] = int(t.get("used", 0)) + max(0, int(tokens))
        save_account(rec)
    except Exception:
        pass
    return usage(aid)


def topup(aid: str, tokens: int) -> dict:
    """Add purchased tokens to the balance (payment itself is handled elsewhere —
    Stripe — this just credits the account once paid)."""
    rec = get_or_create(aid)
    t = rec.setdefault("tokens", {"included": 0, "purchased": 0, "used": 0})
    t["purchased"] = int(t.get("purchased", 0)) + max(0, int(tokens))
    save_account(rec)
    return usage(aid)


def usage(aid: str) -> dict:
    """Token + EUR usage for the dashboard. EUR is what the customer sees =
    our cost + token margin."""
    rec = get_or_create(aid)
    t = rec.get("tokens") or {}
    included = int(t.get("included", 0))
    purchased = int(t.get("purchased", 0))
    used = int(t.get("used", 0))
    unlimited = included < 0
    allowance = None if unlimited else included + purchased
    remaining = None if unlimited else max(0, allowance - used)
    over = 0 if unlimited else max(0, used - allowance)
    return {
        "account": rec["id"], "plan": rec.get("plan"),
        "included": included, "purchased": purchased, "used": used,
        "unlimited": unlimited, "allowance": allowance, "remaining": remaining,
        "over_allowance": over,
        "used_eur": billing.tokens_to_eur(used, billed=True),
        "used_cost_eur": billing.tokens_to_eur(used, billed=False),
        "providers": {"image": provider_for(rec, "image"), "video": provider_for(rec, "video")},
        "keys_set": sorted((rec.get("keys") or {}).keys()),
    }


def public(rec: Optional[dict]) -> Optional[dict]:
    """Account view safe for the browser — key VALUES are never included, only
    which providers have one."""
    if not rec:
        return None
    u = usage(rec["id"])
    return {
        "id": rec["id"], "name": rec.get("name"), "plan": rec.get("plan"),
        "providers": {"image": provider_for(rec, "image"), "video": provider_for(rec, "video")},
        "keys_set": sorted((rec.get("keys") or {}).keys()),
        "tokens": {"included": u["included"], "purchased": u["purchased"], "used": u["used"],
                   "unlimited": u["unlimited"], "remaining": u["remaining"],
                   "over_allowance": u["over_allowance"]},
        "used_eur": u["used_eur"],
    }
