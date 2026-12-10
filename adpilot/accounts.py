"""Accounts — the per-tenant home for plan, credits, providers and keys.

Each customer workspace is one account. It carries:
  * ``plan`` + a ``credits`` balance (included / purchased / used)         -> billing
  * ``video_allowed`` — False on the trial (3 images, no video)            -> trial guard
  * ``providers`` — the engine chosen per medium (image/video)            -> BYO choice
  * ``keys`` — the account's OWN provider API keys, server-side only      -> BYO keys

Daniel's model: GPT Image 2 (openai) is the house image default and Kling the house
video default; any account can switch engines by adding its own key. One credit =
one AI image; a 15s video = ``billing.VIDEO_CREDITS`` credits. A new signup starts
on the trial (3 image credits, video blocked); paid plans set their allowance from
``billing.PLANS``.

One ``default`` account stands in for today's single workspace (the owner plan:
unlimited, video on, house keys). Records live in the shared settings store, keyed
``__acct__<id>`` — same pattern as users and connections.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from typing import Optional

from . import billing

ACCT_PREFIX = "__acct__"
DEFAULT_ACCOUNT = "default"
_TTL = 10.0
_cache: dict = {"at": 0.0, "by_id": {}}
# Serialises read-modify-write on an account so concurrent requests can't lose an
# update (two /generate calls both reading used=10 and both writing 11). Process-
# local: for a horizontally-scaled deploy (several Worker containers) the durable
# fix is a store-atomic increment (Convex mutation / SQL UPDATE ... SET used=used+n).
_LOCK = threading.RLock()


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(aid: str) -> str:
    return (aid or "").strip().lower() or DEFAULT_ACCOUNT


def _key(aid: str) -> str:
    return ACCT_PREFIX + _norm(aid)


def _blank(aid: str, name: str = "", plan: Optional[str] = None) -> dict:
    is_default = _norm(aid) == DEFAULT_ACCOUNT
    plan = "owner" if is_default else (plan or billing.DEFAULT_PLAN)
    spec = billing.PLANS.get(plan, billing.PLANS[billing.DEFAULT_PLAN])
    return {
        "id": _norm(aid),
        "name": name or _norm(aid),
        "plan": plan,
        "providers": {},                       # {"image": "openai", "video": "kling"}
        "keys": {},                            # {"openai": "...", "kling": "..."} server-side
        "credits": {"included": spec["credits"], "purchased": 0, "used": 0},  # included<0 => unlimited
        "video_allowed": bool(spec["video"]),  # the trial blocks video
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


def _read_account(aid: str) -> Optional[dict]:
    """Read one account straight from the store, bypassing the 10s read cache. Used
    inside the lock so a concurrent *cached* read (e.g. usage()) can't repopulate the
    shared cache mid-update and feed a stale value into a read-modify-write."""
    try:
        v = _store().get_setting(_key(aid))
        if v:
            rec = json.loads(v) if isinstance(v, str) else v
            if isinstance(rec, dict) and rec.get("id"):
                return rec
    except Exception:
        pass
    return None


def _apply(aid: str, mutate) -> dict:
    """Atomic read-modify-write of one account. Holds the process lock and reads the
    record straight from the store (not the cache) so concurrent mutations can't
    clobber one another. ``mutate(rec)`` edits the record in place; it is then saved."""
    with _LOCK:
        rec = _read_account(aid) or _blank(aid)
        mutate(rec)
        return save_account(rec)


def list_accounts() -> list[dict]:
    return list(_load().values())


def get_account(aid: str) -> Optional[dict]:
    return _load().get(_norm(aid))


def save_account(rec: dict) -> dict:
    rec = dict(rec)
    rec["id"] = _norm(rec.get("id"))
    rec.setdefault("created_at", _now_iso())
    rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
    rec.setdefault("providers", {})
    rec.setdefault("keys", {})
    rec.setdefault("video_allowed", True)
    _store().set_setting(_key(rec["id"]), json.dumps(rec))
    invalidate()
    return rec


def get_or_create(aid: str, **defaults) -> dict:
    rec = get_account(aid)
    if rec:
        return rec
    return save_account(_blank(aid, **defaults))


def ensure_default() -> dict:
    """The house account — unlimited, video on, uses the house keys. Idempotent."""
    return get_or_create(DEFAULT_ACCOUNT)


def current_account_id(user: Optional[dict]) -> str:
    """The account behind a request. Multi-tenant signups will stamp
    ``account_id`` on the user; until then everyone is the default workspace."""
    return _norm((user or {}).get("account_id") or DEFAULT_ACCOUNT)


def set_plan(aid: str, plan: str) -> dict:
    """Move an account to a plan — resets its included allowance and video access
    to that plan's spec (purchased credits and usage are kept)."""
    spec = billing.PLANS.get(plan)
    if not spec:
        raise ValueError(f"unknown plan '{plan}'")

    def _m(rec: dict) -> None:
        rec["plan"] = plan
        rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
        rec["credits"]["included"] = spec["credits"]
        rec["video_allowed"] = bool(spec["video"])

    return _apply(aid, _m)


# --- providers & keys (BYO) --------------------------------------------- #
def provider_for(account: Optional[dict], media: str) -> str:
    house = billing.DEFAULT_IMAGE_ENGINE if media == "image" else billing.DEFAULT_VIDEO_ENGINE
    if not account:
        return house
    return (account.get("providers") or {}).get(media) or house


def key_for(account: Optional[dict], provider: str) -> Optional[str]:
    if not account:
        return None
    return (account.get("keys") or {}).get((provider or "").lower()) or None


def video_allowed(account: Optional[dict]) -> bool:
    """Whether this account may generate video (the trial may not)."""
    if not account:
        return True
    return bool(account.get("video_allowed", True))


def hard_capped(account: Optional[dict]) -> bool:
    """Accounts that may NOT exceed their allowance (no overage billing) — the
    trial. Paid plans are unlimited and bill overage; the owner is unlimited."""
    return (account or {}).get("plan") == "trial"


def remaining_credits(account: Optional[dict]) -> Optional[int]:
    """Credits left (included + purchased − used), or None when unlimited."""
    c = (account or {}).get("credits") or {}
    inc = int(c.get("included", 0))
    if inc < 0:
        return None
    return max(0, inc + int(c.get("purchased", 0)) - int(c.get("used", 0)))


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
    out: dict = {}
    for provider, value in ((account or {}).get("keys") or {}).items():
        if not value:
            continue
        for env_name in PROVIDER_ENV.get((provider or "").lower(), []):
            out[env_name] = value
    return out


def set_provider(aid: str, media: str, engine: str) -> dict:
    return _apply(aid, lambda rec: rec.setdefault("providers", {}).__setitem__(media, (engine or "").lower()))


def set_key(aid: str, provider: str, key: str) -> dict:
    return _apply(aid, lambda rec: rec.setdefault("keys", {}).__setitem__((provider or "").lower(), key))


def delete_key(aid: str, provider: str) -> dict:
    return _apply(aid, lambda rec: (rec.get("keys") or {}).pop((provider or "").lower(), None))


# --- credit metering ----------------------------------------------------- #
def meter(aid: str, credits: int, note: str = "") -> dict:
    """Record consumed credits. Never blocks and never raises — consumption is
    unlimited; we only count it. Returns the account's usage."""
    def _m(rec: dict) -> None:
        c = rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
        c["used"] = int(c.get("used", 0)) + max(0, int(credits))

    try:
        _apply(aid, _m)
    except Exception:
        pass
    return usage(aid)


def topup(aid: str, credits: int) -> dict:
    """Add purchased credits (payment handled by the billing provider — Stripe —
    this records the credit once paid)."""
    def _m(rec: dict) -> None:
        c = rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
        c["purchased"] = int(c.get("purchased", 0)) + max(0, int(credits))

    _apply(aid, _m)
    return usage(aid)


def usage(aid: str) -> dict:
    """Credit + EUR usage for the dashboard meter."""
    rec = get_or_create(aid)
    c = rec.get("credits") or {}
    included = int(c.get("included", 0))
    purchased = int(c.get("purchased", 0))
    used = int(c.get("used", 0))
    unlimited = included < 0
    allowance = None if unlimited else included + purchased
    remaining = None if unlimited else max(0, allowance - used)
    over = 0 if unlimited else max(0, used - allowance)
    return {
        "account": rec["id"], "plan": rec.get("plan"),
        "included": included, "purchased": purchased, "used": used,
        "unlimited": unlimited, "allowance": allowance, "remaining": remaining,
        "over_allowance": over,
        "video_allowed": video_allowed(rec),
        "used_eur": billing.credits_to_eur(used, billed=True),          # retail value consumed
        "used_cost_eur": billing.credits_to_eur(used, billed=False),    # our raw cost
        "overage_eur": billing.topup_price_eur(over),                   # owed for overage at top-up rate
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
        "video_allowed": u["video_allowed"],
        "providers": {"image": provider_for(rec, "image"), "video": provider_for(rec, "video")},
        "keys_set": sorted((rec.get("keys") or {}).keys()),
        "credits": {"included": u["included"], "purchased": u["purchased"], "used": u["used"],
                    "unlimited": u["unlimited"], "remaining": u["remaining"],
                    "over_allowance": u["over_allowance"]},
        "used_eur": u["used_eur"], "overage_eur": u["overage_eur"],
    }
