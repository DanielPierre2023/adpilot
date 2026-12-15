"""Storage interface — the single seam for persistence.

AdPilot never talks to a database directly; it talks to a :class:`Store`. The
default :class:`~adpilot.store.jsonstore.JSONStore` writes JSON files so the whole
system runs with zero infrastructure. To use your own database (Postgres,
Prisma/Planetscale, Supabase, Mongo, ...), implement this small interface against
it and pass it in — nothing else in the codebase changes.

That is exactly how you mount AdPilot inside the cyprus-lifestyle backend: write a
``PrismaStore`` / ``SupabaseStore`` and hand it to the API and autopilot.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Optional

from ..models import AdSet, BrandProfile, Campaign, Metrics
from .records import PLATFORM, InsufficientBalance, KVRecordsMixin, RecordError  # noqa: F401

# Key prefixes for the KV-backed default implementations of the identity tables.
# ConvexStore overrides these to use real `users` / `accounts` / `subscriptions`
# tables; the JSON store (local/dev/tests) uses this settings-KV fallback.
_USER_PREFIX = "__user__"
_ACCT_PREFIX = "__acct__"
_SUB_PREFIX = "__sub__"


class Store(KVRecordsMixin, ABC):
    # Generic tenant-scoped records + atomic counters (put_record, get_record,
    # list_records, delete_record, list_all_records, add_counter, set_counter,
    # get_counters, draw_down): see adpilot/store/records.py for the contract. The
    # mixin's default is built on the settings KV; JSONStore/ConvexStore override it.
    # Tenant isolation: every content method takes an ``account_id``. Content is
    # stored and read within one account, so one subscriber can never see another's
    # brands, campaigns or ad sets. ``account_id=None`` means the default workspace
    # (unauthenticated / bootstrap / the house account).
    # -- campaigns ---------------------------------------------------------- #
    @abstractmethod
    def save_campaign(self, campaign: Campaign, account_id: Optional[str] = None) -> None: ...

    @abstractmethod
    def get_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> Optional[Campaign]: ...

    @abstractmethod
    def list_campaigns(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[Campaign]: ...

    # -- ad sets (generated creatives+copy) -------------------------------- #
    @abstractmethod
    def save_adset(self, adset: AdSet, account_id: Optional[str] = None) -> str: ...

    @abstractmethod
    def list_adsets(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[AdSet]: ...

    def delete_adset(self, brand: str, created_at: str, account_id: Optional[str] = None) -> bool:
        """Delete the account's ad set of ``brand`` saved at ``created_at`` (the ISO time
        ``list_adsets`` lists it with). True when a row went. Stores override this."""
        return False

    def delete_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> bool:
        """Delete one of the account's campaign records. True when it existed."""
        return False

    # -- brands (dynamic, runtime-editable) -------------------------------- #
    # Default no-op implementations so a custom store that only cares about
    # campaigns/ad sets still works; list_brands() returning [] makes the
    # yaml+store merge in config.load_brands() a safe no-op.
    def save_brand(self, brand: BrandProfile, account_id: Optional[str] = None) -> None:
        raise NotImplementedError("this store does not support dynamic brands")

    def get_brand(self, slug: str, account_id: Optional[str] = None) -> Optional[BrandProfile]:
        return None

    def list_brands(self, account_id: Optional[str] = None) -> list[BrandProfile]:
        return []

    def delete_brand(self, slug: str, account_id: Optional[str] = None) -> None:
        raise NotImplementedError("this store does not support dynamic brands")

    # -- settings / secrets (API keys etc., set from the admin UI) ---------- #
    # Default no-ops so a custom store still works; JSONStore/ConvexStore persist.
    def get_setting(self, key: str) -> Optional[str]:
        return None

    def set_setting(self, key: str, value: str) -> None:
        raise NotImplementedError("this store does not support settings")

    def list_settings(self) -> dict:
        return {}

    def delete_setting(self, key: str) -> None:
        pass

    # -- identity: users / accounts / subscriptions ------------------------ #
    # Default KV-backed implementations (settings store, prefixed keys) so the JSON
    # store and tests work with no extra code. ConvexStore overrides these to use the
    # real `users` / `accounts` / `subscriptions` tables.
    def _kv_save(self, prefix: str, key: str, rec: dict) -> dict:
        self.set_setting(prefix + str(key), json.dumps(rec))
        return rec

    def _kv_get(self, prefix: str, key: str) -> Optional[dict]:
        v = self.get_setting(prefix + str(key))
        if not v:
            return None
        try:
            r = json.loads(v) if isinstance(v, str) else v
            return r if isinstance(r, dict) else None
        except Exception:
            return None

    def _kv_list(self, prefix: str) -> list[dict]:
        out: list[dict] = []
        for k, v in (self.list_settings() or {}).items():
            if isinstance(k, str) and k.startswith(prefix):
                try:
                    r = json.loads(v) if isinstance(v, str) else v
                    if isinstance(r, dict):
                        out.append(r)
                except Exception:
                    pass
        return out

    # users ---------------------------------------------------------------- #
    def save_user(self, rec: dict) -> dict:
        rec = dict(rec)
        rec["email"] = (rec.get("email") or "").strip().lower()
        return self._kv_save(_USER_PREFIX, rec["email"], rec)

    def get_user_by_email(self, email: str) -> Optional[dict]:
        return self._kv_get(_USER_PREFIX, (email or "").strip().lower())

    def get_user_by_id(self, uid: str) -> Optional[dict]:
        if not uid:
            return None
        for r in self._kv_list(_USER_PREFIX):
            if r.get("id") == uid:
                return r
        return None

    def has_any_user(self) -> bool:
        return bool(self._kv_list(_USER_PREFIX))

    def list_users(self, account_id: Optional[str] = None) -> list[dict]:
        us = self._kv_list(_USER_PREFIX)
        if account_id is not None:
            us = [u for u in us if u.get("accountId") == account_id]
        return us

    def delete_user(self, email: str) -> None:
        self.delete_setting(_USER_PREFIX + (email or "").strip().lower())

    # accounts (tenants) --------------------------------------------------- #
    def save_account(self, rec: dict) -> dict:
        rec = dict(rec)
        return self._kv_save(_ACCT_PREFIX, rec["id"], rec)

    def get_account(self, account_id: str) -> Optional[dict]:
        return self._kv_get(_ACCT_PREFIX, account_id)

    def list_accounts(self) -> list[dict]:
        return self._kv_list(_ACCT_PREFIX)

    def delete_account(self, account_id: str) -> None:
        self.delete_setting(_ACCT_PREFIX + str(account_id))

    # subscriptions -------------------------------------------------------- #
    def save_subscription(self, rec: dict) -> dict:
        rec = dict(rec)
        return self._kv_save(_SUB_PREFIX, rec["accountId"], rec)

    def get_subscription(self, account_id: str) -> Optional[dict]:
        return self._kv_get(_SUB_PREFIX, account_id)

    def list_subscriptions(self) -> list[dict]:
        return self._kv_list(_SUB_PREFIX)

    def delete_subscription(self, account_id: str) -> None:
        self.delete_setting(_SUB_PREFIX + str(account_id))

    # -- operator readiness ------------------------------------------------ #
    def health(self) -> dict:
        """Readiness probe: can this store actually be read right now? Sanitized —
        never returns secrets. Overridden by ConvexStore for a real round-trip."""
        try:
            self.get_setting("__healthcheck__")
            return {"backend": "json", "ready": True, "status": "ok"}
        except Exception as e:
            return {"backend": "json", "ready": False, "status": "error",
                    "detail": type(e).__name__}

    # -- GDPR erasure (adpilot/gdpr.py) ------------------------------------ #
    def purge_account(self, account_id: str) -> dict:
        """Delete every brand, campaign, ad set, record and counter of one tenant.
        Returns ``{table: rows_deleted}``. Never touches another account, the house
        workspace ("default") or platform-global data. Stores override this."""
        raise NotImplementedError("this store cannot purge an account")

    def delete_media(self, media_ids: list) -> int:
        """Delete durable media blobs by id (best effort). Returns how many went."""
        return 0

    # -- metrics ----------------------------------------------------------- #
    def record_metrics(self, campaign_id: str, metrics: Metrics) -> None:
        camp = self.get_campaign(campaign_id)
        if camp:
            camp.metrics = metrics
            self.save_campaign(camp)
