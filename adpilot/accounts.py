"""Accounts & subscriptions — per-tenant billing.

Each account (tenant) is one subscriber's workspace. Its *identity* (name, owner)
lives in the ``accounts`` table; its *subscription* — plan, credit balance, chosen
engines and the account's OWN provider API keys — lives in the ``subscriptions``
table. One credit = one AI image; a 15s video = ``billing.VIDEO_CREDITS`` credits.
A new signup starts on the trial (3 image credits, video blocked); paid plans set
their allowance from ``billing.PLANS``.

The in-memory billing record keeps a familiar shape
``{id, plan, status, providers:{image,video,keys:{...}}, credits:{...}}`` so the
generation + billing paths in the API are unchanged; only persistence moved from the
settings KV to the dedicated subscription table. A platform admin has no account and
no subscription — they oversee everyone else's.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Optional

from . import billing

_log = logging.getLogger("adpilot.accounts")
DEFAULT_ACCOUNT = "default"
# Serialises read-modify-write on an account so concurrent requests can't lose an
# update (two /generate calls both reading used=10 and both writing 11). Process-local.
_LOCK = threading.RLock()


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def invalidate() -> None:
    # No in-process cache any more — the store (subscription table) is the single
    # source of truth. Kept as a no-op so callers/tests that reset caches still work.
    return None


def _norm(aid: Optional[str]) -> str:
    return (aid or "").strip().lower() or DEFAULT_ACCOUNT


def current_account_id(user: Optional[dict]) -> str:
    """The account behind a request = the user's tenant. A platform admin has no
    account (they oversee everyone); unauthenticated / bootstrap requests fall back
    to the default workspace so the public API and tests keep working."""
    return _norm((user or {}).get("accountId") or DEFAULT_ACCOUNT)


# --- tenant identity (the `accounts` table) --------------------------------- #
def create_tenant(account_id: str, name: str, owner_user_id: str) -> dict:
    rec = {"id": _norm(account_id), "name": (name or _norm(account_id)).strip(),
           "ownerUserId": owner_user_id, "created_at": _now_iso()}
    return _store().save_account(rec)


def get_tenant(account_id: str) -> Optional[dict]:
    return _store().get_account(_norm(account_id))


def list_tenants() -> list[dict]:
    return _store().list_accounts()


def tenant_name(account_id: str) -> str:
    t = get_tenant(account_id)
    return (t or {}).get("name") or _norm(account_id)


# --- subscription / billing record ------------------------------------------ #
def _video_allowed(plan: Optional[str]) -> bool:
    from . import entitlements

    return bool(entitlements.plan(plan)["video"])


def _blank(aid: str, plan: Optional[str] = None) -> dict:
    from . import entitlements

    is_default = _norm(aid) == DEFAULT_ACCOUNT
    plan = "owner" if is_default else entitlements.canonical_plan(plan or billing.DEFAULT_PLAN)
    spec = billing.PLANS[plan]
    return {
        "id": _norm(aid),
        "plan": plan,
        "status": "trial" if plan == "free" else "active",
        "providers": {},                       # {"image","video","keys":{...}}
        "credits": {"included": spec["credits"], "purchased": 0, "used": 0},  # included<0 => unlimited
        "created_at": _now_iso(),
    }


def _sub_to_record(sub: Optional[dict]) -> Optional[dict]:
    if not sub:
        return None
    from . import entitlements

    return {
        "id": _norm(sub.get("accountId")),
        "plan": entitlements.canonical_plan(sub.get("plan")),   # legacy names -> approved catalog
        "status": sub.get("status"),
        "providers": sub.get("providers") or {},
        "credits": sub.get("credits") or {"included": 0, "purchased": 0, "used": 0},
        "discountPct": sub.get("discountPct"),
        "adminHold": bool(sub.get("adminHold")),
        "pastDueSince": sub.get("pastDueSince"),
        "currentPeriodEnd": sub.get("currentPeriodEnd"),
        "created_at": sub.get("created_at"),
    }


def _record_to_sub(rec: dict) -> dict:
    return {
        "accountId": _norm(rec.get("id")),
        "plan": rec.get("plan") or billing.DEFAULT_PLAN,
        "status": rec.get("status") or "active",
        "credits": rec.get("credits") or {"included": 0, "purchased": 0, "used": 0},
        "providers": rec.get("providers") or {},
        "discountPct": rec.get("discountPct"),
        "adminHold": bool(rec.get("adminHold")),
        "pastDueSince": rec.get("pastDueSince"),
        "currentPeriodEnd": rec.get("currentPeriodEnd"),
        "created_at": rec.get("created_at") or _now_iso(),
        "updated_at": _now_iso(),
    }


class AccountStoreError(RuntimeError):
    """The subscription store could not be read or written. Never treated as "no
    account": callers must not create or overwrite a record on this error (the API
    answers 503)."""


class AccountInactive(Exception):
    """The account may not use paid / mutating features right now."""

    def __init__(self, detail: str, status_code: int = 402):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _read_account(aid: str) -> Optional[dict]:
    """The account's subscription record; None ONLY when it doesn't exist. A store
    failure raises AccountStoreError (it must never look like "not found", or a blank
    trial record would be written over the real one)."""
    try:
        sub = _store().get_subscription(_norm(aid))
    except Exception as e:
        raise AccountStoreError(f"subscription read failed for {_norm(aid)!r}: {type(e).__name__}") from e
    return _sub_to_record(sub)


def get_account(aid: str) -> Optional[dict]:
    return _read_account(aid)


def save_account(rec: dict) -> dict:
    rec = dict(rec)
    rec["id"] = _norm(rec.get("id"))
    rec.setdefault("created_at", _now_iso())
    rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
    rec.setdefault("providers", {})
    rec.setdefault("status", "active")
    try:
        _store().save_subscription(_record_to_sub(rec))
    except Exception as e:
        raise AccountStoreError(f"subscription write failed for {rec['id']!r}: {type(e).__name__}") from e
    return rec


def get_or_create(aid: str, **defaults) -> dict:
    rec = _read_account(aid)
    if rec:
        return rec
    return save_account(_blank(aid, plan=defaults.get("plan")))


def ensure_default() -> dict:
    """The house account — unlimited, video on, uses the house keys. Idempotent."""
    return get_or_create(DEFAULT_ACCOUNT)


def _apply(aid: str, mutate) -> dict:
    """Atomic read-modify-write of one subscription. Holds the process lock and reads
    straight from the store so concurrent mutations can't clobber one another."""
    with _LOCK:
        rec = _read_account(aid)          # raises AccountStoreError on a store failure
        if rec is None:
            rec = _blank(aid)             # genuinely new account
        mutate(rec)
        return save_account(rec)


def list_accounts() -> list[dict]:
    return [r for r in (_sub_to_record(s) for s in (_store().list_subscriptions() or [])) if r]


def set_plan(aid: str, plan: str, *, _from_entitlements: bool = False) -> dict:
    """Move an account to a plan. Goes through entitlements.change_plan, which resets
    the period's included credits / publishes / BYO cap to the plan's allowance
    (purchased credits are kept) and records it in the ledger. Old plan names
    (trial, starter, growth, pro, scale) map to the approved catalog."""
    from . import entitlements

    key = entitlements.canonical_plan(plan) if (plan or "").strip().lower() in billing.PLANS \
        or (plan or "").strip().lower() in entitlements.PLAN_ALIASES else None
    if not key:
        raise ValueError(f"unknown plan '{plan}'")
    if not _from_entitlements:
        get_or_create(aid)        # a store failure raises AccountStoreError before any write
        entitlements.change_plan(aid, key)
        return get_account(aid) or {}
    spec = billing.PLANS[key]

    def _m(rec: dict) -> None:
        rec["plan"] = key
        # Only move between the trial and active states. A canceled / past-due status
        # and the admin hold are separate decisions a plan change never clears.
        if (rec.get("status") or "active") in ("trial", "trialing", "active"):
            rec["status"] = "trial" if key == "free" else "active"
        rec.setdefault("credits", {"included": 0, "purchased": 0, "used": 0})
        rec["credits"]["included"] = spec["credits"]

    return _apply(aid, _m)


def set_status(aid: str, status: str) -> dict:
    """Admin lever: block / unblock / cancel / renew a subscription.

    "blocked" sets the admin hold (a separate flag; the billing status is kept), and
    "active"/"trial" lift it. "past_due" stamps when it started, for the grace period."""
    status = (status or "").strip().lower()

    def _m(rec: dict) -> None:
        if status == "blocked":
            rec["adminHold"] = True
            return
        if status in ("active", "trial", "trialing"):
            rec["adminHold"] = False
        if status == "past_due":
            if rec.get("status") != "past_due" or not rec.get("pastDueSince"):
                rec["pastDueSince"] = _now_iso()
        else:
            rec["pastDueSince"] = None
        rec["status"] = status

    return _apply(aid, _m)


def set_admin_hold(aid: str, hold: bool) -> dict:
    return _apply(aid, lambda rec: rec.__setitem__("adminHold", bool(hold)))


BILLING_STATUSES = ("active", "trialing", "trial", "past_due", "canceled")


def set_billing_status(aid: str, status: str) -> dict:
    """The payment provider's view of the subscription (Stripe webhook). Unlike
    set_status it never touches the admin hold, and it is a no-op when nothing changes.
    "past_due" keeps the first pastDueSince so the grace period isn't restarted."""
    status = (status or "").strip().lower()
    if status not in BILLING_STATUSES:
        raise ValueError(f"unknown billing status {status!r}")

    def _m(rec: dict) -> None:
        if status == "past_due":
            if rec.get("status") != "past_due" or not rec.get("pastDueSince"):
                rec["pastDueSince"] = _now_iso()
        else:
            rec["pastDueSince"] = None
        rec["status"] = status

    cur = _read_account(aid)
    if cur and cur.get("status") == status and (status == "past_due") == bool(cur.get("pastDueSince")):
        return cur
    return _apply(aid, _m)


ACTIVE_STATUSES = ("active", "trialing", "trial")


def _grace_days() -> float:
    import os

    try:
        return max(0.0, float(os.environ.get("ADPILOT_PAST_DUE_GRACE_DAYS", "7")))
    except ValueError:
        return 7.0


def _parse_iso(v) -> Optional[float]:
    from datetime import datetime, timezone

    if not v:
        return None
    try:
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def assert_active(account: Optional[dict]) -> None:
    """Raise AccountInactive unless the account may use paid / mutating features:
    status active / trialing (trial), or past_due still inside the grace period
    (ADPILOT_PAST_DUE_GRACE_DAYS, default 7) — and no admin hold."""
    import time as _time

    if not account:
        raise AccountInactive("no subscription for this account", 402)
    if account.get("adminHold"):
        raise AccountInactive("this account is on hold — contact support", 403)
    status = (account.get("status") or "").strip().lower()
    if status in ACTIVE_STATUSES:
        return
    if status == "past_due":
        since = _parse_iso(account.get("pastDueSince"))
        if since is not None and _time.time() - since <= _grace_days() * 86400:
            return
        raise AccountInactive("payment is past due — update your billing details to continue", 402)
    raise AccountInactive(f"this subscription is {status or 'inactive'} — renew it to continue", 402)


def set_discount(aid: str, pct: int) -> dict:
    """Admin lever: apply a discount percentage (0–100) to an account."""
    pct = max(0, min(100, int(pct)))
    return _apply(aid, lambda rec: rec.__setitem__("discountPct", pct))


# --- providers & keys (BYO — stored under rec["providers"]) ----------------- #
def provider_for(account: Optional[dict], media: str) -> str:
    house = billing.DEFAULT_IMAGE_ENGINE if media == "image" else billing.DEFAULT_VIDEO_ENGINE
    if not account:
        return house
    return (account.get("providers") or {}).get(media) or house


def _keys(account: Optional[dict]) -> dict:
    """The account's stored BYO keys as {provider: stored value}. Values are SEALED
    (adpilot/crypto.py, aad "<account>:byo:<provider>"); use key_for() for plaintext."""
    return ((account or {}).get("providers") or {}).get("keys") or {}


def _byo_aad(aid: Optional[str], provider: str) -> str:
    return f"{_norm(aid)}:byo:{(provider or '').lower()}"


def _reveal_key(account: Optional[dict], provider: str, value) -> Optional[str]:
    """Plaintext of a stored BYO key. Legacy plaintext values pass through (they are
    re-sealed on the next save); a value that fails to open is treated as absent
    and logged (never returned as ciphertext)."""
    from . import crypto

    try:
        return crypto.reveal(value, _byo_aad((account or {}).get("id"), provider)) or None
    except crypto.CryptoError:
        _log.error("BYO key for %s/%s could not be decrypted (key rotated?)",
                   (account or {}).get("id"), provider)
        return None


# The only vendors a customer may bring a key for: OpenAI and Gemini ("google") for
# pictures, ElevenLabs for voice-over, fal.ai for video. Keys stored under any other
# name (runway, kling, seedance, flux, veo, ... from before this list) are inert: never
# read for generation and never exported as env overrides.
BYO_PROVIDERS = frozenset({"openai", "google", "elevenlabs", "fal"})


def key_for(account: Optional[dict], provider: str) -> Optional[str]:
    if not account:
        return None
    p = (provider or "").lower()
    if p not in BYO_PROVIDERS:
        return None
    return _reveal_key(account, p, _keys(account).get(p))


def video_allowed(account: Optional[dict]) -> bool:
    """Whether this account may generate video (the trial may not)."""
    if not account:
        return True
    if (account or {}).get("status") in ("blocked", "canceled") or (account or {}).get("adminHold"):
        return False
    return _video_allowed((account or {}).get("plan"))


def hard_capped(account: Optional[dict]) -> bool:
    """Every metered plan is hard-capped (no overage): generation stops at the
    balance until the customer tops up or upgrades. Only unlimited plans aren't."""
    return remaining_credits(account) is not None


def remaining_credits(account: Optional[dict]) -> Optional[int]:
    """Credits left this period (included + purchased), or None when unlimited."""
    from . import entitlements

    if not account:
        return None
    return entitlements.snapshot(account.get("id"))["credits"]["remaining"]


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
    "runway": ["RUNWAY_API_KEY", "RUNWAYML_API_SECRET"],
    "veo": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "fal": ["FAL_KEY"],                      # Kling 3.0 / Seedance 2.0 run through fal.ai
    "elevenlabs": ["ELEVENLABS_API_KEY"],    # voice-over (TTS)
}


def env_key_overrides(account: Optional[dict]) -> dict:
    out: dict = {}
    for provider, stored in _keys(account).items():
        if (provider or "").lower() not in BYO_PROVIDERS:
            continue                                  # a legacy key of a vendor no longer offered
        value = _reveal_key(account, provider, stored) if stored else None
        if not value:
            continue
        for env_name in PROVIDER_ENV.get((provider or "").lower(), []):
            out[env_name] = value
    return out


def set_provider(aid: str, media: str, engine: str) -> dict:
    def _m(rec: dict) -> None:
        rec.setdefault("providers", {})[media] = (engine or "").lower()

    return _apply(aid, _m)


def set_key(aid: str, provider: str, key: str) -> dict:
    """Store an account's own provider key, sealed with AES-256-GCM (crypto.seal);
    the plaintext never reaches the subscription record."""
    from . import crypto

    p = (provider or "").lower()
    sealed = crypto.seal(key, _byo_aad(aid, p))

    def _m(rec: dict) -> None:
        keys = rec.setdefault("providers", {}).setdefault("keys", {})
        keys[p] = sealed
        # opportunistically migrate any legacy plaintext keys of this account
        for other, val in list(keys.items()):
            if other != p and val and not crypto.is_sealed(val):
                keys[other] = crypto.seal(val, _byo_aad(aid, other))

    return _apply(aid, _m)


def delete_key(aid: str, provider: str) -> dict:
    def _m(rec: dict) -> None:
        ((rec.get("providers") or {}).get("keys") or {}).pop((provider or "").lower(), None)

    return _apply(aid, _m)


# --- credit metering (delegates to entitlements.py) -------------------------- #
def meter(aid: str, credits: int, note: str = "") -> dict:
    """Legacy metering: count consumed credits without gating. New code reserves
    before the work (entitlements.reserve / commit / release). Never raises."""
    from . import entitlements

    try:
        entitlements.consume_unchecked(aid, credits, note=note)
    except Exception as e:  # keep the generation result, but make the miss visible
        _log.error("credit metering failed for %s (%s credits, %s): %s", aid, credits, note, e)
    try:
        return usage(aid)
    except (AccountStoreError, entitlements.EntitlementError):
        return {}


def topup(aid: str, credits: int, *, kind: str = "purchase", ref: str = "", actor: str = "",
          note: str = "") -> dict:
    """Add purchased credits (Stripe add-on once paid) or, with kind="goodwill", an
    admin grant. Recorded in the ledger either way."""
    from . import entitlements

    get_or_create(aid)            # a store failure raises AccountStoreError before any write
    entitlements.grant(aid, "credits", max(0, int(credits)), kind=kind, ref=ref, actor=actor, note=note)
    return usage(aid)


def usage(aid: str) -> dict:
    """Credit + publish usage for the dashboard meter (from entitlements)."""
    from . import entitlements

    rec = get_or_create(aid)
    snap = entitlements.snapshot(aid)
    cr = snap["credits"]
    unlimited = cr["unlimited"]
    remaining = cr["remaining"]
    used = cr["used"]
    return {
        "account": rec["id"], "plan": snap["plan"], "status": rec.get("status"),
        "included": cr["allowance"], "purchased": cr["purchasedRemaining"], "used": used,
        "included_remaining": cr["includedRemaining"],
        "unlimited": unlimited, "allowance": None if unlimited else remaining + used,
        "remaining": remaining,
        "over_allowance": 0,                       # hard cap: no overage is ever accrued
        "video_allowed": video_allowed(rec),
        "used_eur": billing.credits_to_eur(used, billed=True),          # retail value consumed
        "overage_eur": 0.0,
        "publishes": snap["publishes"], "byo": snap["byo"],
        # own-key generations are counted in credit equivalents: what they would have cost
        "byo_saved_eur": billing.credits_to_eur(int((snap["byo"] or {}).get("used") or 0), billed=True),
        "periodStart": snap["periodStart"], "periodEnd": snap["periodEnd"],
        "providers": {"image": provider_for(rec, "image"), "video": provider_for(rec, "video")},
        "keys_set": sorted(_keys(rec).keys()),
    }


def public(rec: Optional[dict]) -> Optional[dict]:
    """Account view safe for the browser — key VALUES are never included, only which
    providers have one."""
    if not rec:
        return None
    from . import entitlements

    u = usage(rec["id"])
    return {
        "id": rec["id"], "name": tenant_name(rec["id"]), "plan": rec.get("plan"),
        "plan_name": entitlements.plan(rec.get("plan"))["name"] if rec.get("plan") else None,
        "status": rec.get("status"),
        "on_hold": bool(rec.get("adminHold")),
        "video_allowed": u["video_allowed"],
        "providers": {"image": provider_for(rec, "image"), "video": provider_for(rec, "video")},
        "keys_set": sorted(_keys(rec).keys()),
        "credits": {"included": u["included"], "purchased": u["purchased"], "used": u["used"],
                    "unlimited": u["unlimited"], "remaining": u["remaining"],
                    "over_allowance": u["over_allowance"]},
        "publishes": u["publishes"], "byo": u["byo"], "byo_saved_eur": u["byo_saved_eur"],
        "periodStart": u["periodStart"], "periodEnd": u["periodEnd"],
        "used_eur": u["used_eur"], "overage_eur": u["overage_eur"],
    }
