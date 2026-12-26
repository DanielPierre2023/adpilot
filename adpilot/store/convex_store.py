"""Convex-backed store via the Convex HTTP API (no websocket client).

The official ``convex`` Python client keeps a persistent websocket ("channel").
That transport fails in constrained environments (some containers / proxies),
surfacing as ``channel closed`` and a 500 on every store call. This store talks
to Convex over its plain HTTP API instead — ``POST {CONVEX_URL}/api/query`` and
``/api/mutation`` with a JSON body — which is a normal HTTPS request and works
anywhere outbound HTTPS works.

Setup:
    export ADPILOT_STORE=convex
    export CONVEX_URL="https://<deployment>.convex.cloud"
    # optional, only for functions that require auth:
    export CONVEX_AUTH_TOKEN="..."
"""
from __future__ import annotations

import os
from typing import Any, Optional

import httpx

from ..config import get_settings
from ..models import AdSet, BrandProfile, Campaign
from . import records as _rec
from .base import Store


import logging as _logging

_log = _logging.getLogger("adpilot.store")


class ConvexError(RuntimeError):
    """A Convex call failed. ``kind`` classifies it for operator diagnostics so an
    outage is actionable at a glance:
      unreachable       — DNS / TLS / connection failed (wrong CONVEX_URL or network)
      unauthorized      — Convex rejected the backend key (ADPILOT_BACKEND_KEY mismatch)
      misconfigured     — the Convex deployment enforces a key but none is set there
      function_missing  — the function isn't deployed to this deployment
      error             — anything else
    """

    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.kind = kind


def _control_numbers(value):
    """Restore safe whole numbers in Convex control documents before strict validation.

    Convex stores JS numbers as doubles. Its HTTP JSON can encode a version
    or a nested design margin as 1.0, unlike the local JSON backend.
    Keep booleans, strings, fractions and unsafe magnitudes unchanged.
    """
    if type(value) is float and value.is_integer() and abs(value) < 2**53:
        return int(value)
    if isinstance(value, dict):
        return {key: _control_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_control_numbers(item) for item in value]
    return value


class ConvexStore(Store):
    def __init__(self, url: Optional[str] = None, auth_token: Optional[str] = None):
        self.url = (url or get_settings().convex_url or os.environ.get("CONVEX_URL", "")).rstrip("/")
        if not self.url:
            raise RuntimeError("CONVEX_URL is not set")
        self.auth = auth_token or os.environ.get("CONVEX_AUTH_TOKEN", "")
        # Shared backend key sent with EVERY function call; the Convex functions
        # verify it against their ADPILOT_BACKEND_KEY env var (see CONVEX_SECURITY.md).
        # Env-only on purpose: reading it from the store would be circular.
        self.backend_key = os.environ.get("ADPILOT_BACKEND_KEY", "")
        # Bounded timeouts: a slow Convex must not pin a worker thread for long.
        self._client = httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0))
        # Fail-fast signal: a Convex deployment URL is "<name>.convex.cloud" (one label
        # before convex.cloud). An extra label (e.g. a region segment) will not resolve
        # and every call will fail — log it loudly at construction so it's obvious in the
        # container logs, not a silent string of 500s.
        _host = self.url.split("://", 1)[-1].split("/", 1)[0]
        if _host.endswith(".convex.cloud") and _host.count(".") != 2:
            _log.warning("CONVEX_URL host %r is non-standard — Convex deployment URLs are "
                         "<name>.convex.cloud. If it does not resolve, every store call fails.", _host)

    # -- HTTP plumbing ------------------------------------------------------ #
    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.auth:
            h["Authorization"] = f"Convex {self.auth}"
        return h

    def _call(self, kind: str, path: str, args: dict) -> Any:
        """kind = 'query' | 'mutation'. Returns the function's value or raises ConvexError."""
        call_args = dict(args or {})
        if self.backend_key:
            call_args["auth"] = self.backend_key   # authenticate to the Convex functions
        try:
            r = self._client.post(
                f"{self.url}/api/{kind}",
                json={"path": path, "args": call_args, "format": "json"},
                headers=self._headers(),
            )
        except Exception as e:  # network/DNS/TLS — the URL or egress is wrong
            raise ConvexError(f"{path}: transport error: {type(e).__name__}: {str(e)[:200]}",
                              kind="unreachable")
        try:
            data = r.json()
        except Exception:
            raise ConvexError(f"{path}: HTTP {r.status_code}: {r.text[:200]}",
                              kind="unreachable" if r.status_code >= 500 else "error")
        if isinstance(data, dict) and data.get("status") == "success":
            return data.get("value")
        msg = data.get("errorMessage") if isinstance(data, dict) else str(data)[:200]
        raise ConvexError(f"{path}: {msg}", kind=self._classify(msg))

    @staticmethod
    def _classify(msg: Optional[str]) -> str:
        """Map a Convex error message to an operator-actionable cause."""
        m = (msg or "").lower()
        if "unauthorized" in m or "bad backend key" in m:
            return "unauthorized"
        if "misconfigured" in m or "backend_key is not set" in m:
            return "misconfigured"
        if "could not find" in m or "not found" in m or "no function named" in m:
            return "function_missing"
        return "error"

    def health(self) -> dict:
        """Operator readiness check. Does a real Convex round-trip and classifies any
        failure. Sanitized — never returns the URL, the key, or stored values."""
        out = {"backend": "convex", "ready": False,
               "url_configured": bool(self.url),
               "backend_key_configured": bool(self.backend_key)}
        if not self.backend_key:
            # The Convex functions fail closed without the shared key, and running
            # against an open store would be worse: never report ready without it.
            out.update(status="misconfigured",
                       message="ADPILOT_BACKEND_KEY is not set on the backend")
            return out
        try:
            self._query("settings:getSetting", {"key": "__healthcheck__"})
            out.update(ready=True, status="ok")
        except ConvexError as e:
            # include the raw message (no secrets — Convex errors are about functions, not
            # keys) so an operator sees the exact cause on /readyz without digging into logs
            out.update(status=getattr(e, "kind", "error"), message=str(e)[:300])
        except Exception as e:
            out.update(status="unreachable", detail=type(e).__name__, message=str(e)[:300])
        return out

    def _query(self, path: str, args: Optional[dict] = None) -> Any:
        return self._call("query", path, args or {})

    def _mutation(self, path: str, args: Optional[dict] = None) -> Any:
        return self._call("mutation", path, args or {})

    # -- durable image storage (Convex file storage via convex/http.ts) ----- #
    def _site_url(self) -> str:
        """Deployment's HTTP Actions base URL (``.convex.site``), where ``convex/http.ts``
        is served. Taken from ``CONVEX_SITE_URL`` if set, else derived from the cloud URL."""
        site = os.environ.get("CONVEX_SITE_URL", "").strip().rstrip("/")
        if site:
            return site
        return self.url.replace(".convex.cloud", ".convex.site")

    def save_image(self, data: bytes) -> Optional[str]:
        """Store image bytes durably in Convex file storage. Returns a storage id, or None
        on any failure (the caller then falls back to local disk). Never raises."""
        site = self._site_url()
        if not site or not data:
            return None
        headers = {"Content-Type": "image/png"}
        if self.backend_key:
            headers["x-adpilot-key"] = self.backend_key
        try:
            r = self._client.post(f"{site}/storeImage", content=data, headers=headers,
                                  timeout=httpx.Timeout(30.0, connect=5.0))
            if r.status_code != 200:
                return None
            if not r.headers.get("content-type", "").startswith("application/json"):
                return None
            return (r.json() or {}).get("id") or None
        except Exception:
            return None

    def get_image(self, image_id: str) -> Optional[bytes]:
        """Fetch image bytes from Convex file storage by storage id. None if missing or
        invalid (so a legacy disk id simply falls through). Never raises."""
        site = self._site_url()
        if not site or not image_id:
            return None
        headers = {}
        if self.backend_key:
            headers["x-adpilot-key"] = self.backend_key
        try:
            r = self._client.get(f"{site}/getImage", params={"id": image_id}, headers=headers,
                                 timeout=httpx.Timeout(30.0, connect=5.0))
            if r.status_code != 200:
                return None
            return r.content or None
        except Exception:
            return None

    @staticmethod
    def _aid(account_id: Optional[str]) -> str:
        if account_id is None:   # fall back to the current request's tenant
            from .. import request_ctx
            account_id = request_ctx.get_account()
        return (account_id or "default").strip().lower() or "default"

    # -- campaigns (tenant-scoped by accountId) ----------------------------- #
    def save_campaign(self, campaign: Campaign, account_id: Optional[str] = None) -> None:
        self._mutation("ads:saveCampaign",
                       {"campaign": campaign.model_dump(mode="json"), "accountId": self._aid(account_id)})

    def get_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> Optional[Campaign]:
        row = self._query("ads:getCampaign", {"id": campaign_id, "accountId": self._aid(account_id)})
        return Campaign.model_validate(row) if row else None

    def list_campaigns(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[Campaign]:
        args: dict = {"accountId": self._aid(account_id)}
        if brand is not None:
            args["brand"] = brand
        rows = self._query("ads:listCampaigns", args) or []
        return [Campaign.model_validate(r) for r in rows]

    # -- ad sets ------------------------------------------------------------ #
    def save_adset(self, adset: AdSet, account_id: Optional[str] = None) -> str:
        return self._mutation("ads:saveAdset",
                              {"adset": adset.model_dump(mode="json"), "accountId": self._aid(account_id)})

    def list_adsets(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[AdSet]:
        args: dict = {"accountId": self._aid(account_id)}
        if brand is not None:
            args["brand"] = brand
        rows = self._query("ads:listAdsets", args) or []
        return [AdSet.model_validate(r) for r in rows]

    def delete_adset(self, brand: str, created_at: str, account_id: Optional[str] = None) -> bool:
        n = self._mutation("ads:deleteAdset", {"brand": brand, "createdAt": created_at,
                                                "accountId": self._aid(account_id)})
        return bool(n)

    def delete_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> bool:
        return bool(self._mutation("ads:deleteCampaign", {"id": campaign_id, "accountId": self._aid(account_id)}))

    # -- brands ------------------------------------------------------------- #
    def save_brand(self, brand: BrandProfile, account_id: Optional[str] = None) -> None:
        self._mutation("brands:saveBrand",
                       {"brand": brand.model_dump(mode="json"), "accountId": self._aid(account_id)})

    def get_brand(self, slug: str, account_id: Optional[str] = None) -> Optional[BrandProfile]:
        row = self._query("brands:getBrand", {"slug": slug, "accountId": self._aid(account_id)})
        return BrandProfile.model_validate(row) if row else None

    def list_brands(self, account_id: Optional[str] = None) -> list[BrandProfile]:
        rows = self._query("brands:listBrands", {"accountId": self._aid(account_id)}) or []
        return [BrandProfile.model_validate(r) for r in rows]

    def delete_brand(self, slug: str, account_id: Optional[str] = None) -> None:
        self._mutation("brands:deleteBrand", {"slug": slug, "accountId": self._aid(account_id)})

    # -- settings (API keys etc.) ------------------------------------------- #
    def get_setting(self, key: str) -> Optional[str]:
        return self._query("settings:getSetting", {"key": key})

    def set_setting(self, key: str, value: str) -> None:
        self._mutation("settings:saveSetting", {"key": key, "value": value})

    def list_settings(self) -> dict:
        return self._query("settings:listSettings", {}) or {}

    def delete_setting(self, key: str) -> None:
        self._mutation("settings:deleteSetting", {"key": key})

    # -- users (dedicated `users` table) ----------------------------------- #
    @staticmethod
    def _user_from_row(row: Optional[dict]) -> Optional[dict]:
        if not row:
            return None
        return {
            "id": row.get("userId"),
            "email": row.get("email"),
            "name": row.get("name"),
            "role": row.get("accountRole"),
            "platformAdmin": bool(row.get("platformAdmin")),
            "accountId": row.get("accountId"),
            "permissions": row.get("permissions") or [],
            "password": row.get("passwordHash"),
            "created_at": row.get("createdAt"),
        }

    def save_user(self, rec: dict) -> dict:
        rec = dict(rec)
        email = (rec.get("email") or "").strip().lower()
        args: dict = {
            "userId": rec["id"],
            "email": email,
            "name": rec.get("name") or "",
            "passwordHash": rec.get("password") or "",
            "platformAdmin": bool(rec.get("platformAdmin")),
            "createdAt": rec.get("created_at") or "",
        }
        if rec.get("accountId") is not None:
            args["accountId"] = rec["accountId"]
        if rec.get("role") is not None:
            args["accountRole"] = rec["role"]
        if rec.get("permissions") is not None:
            args["permissions"] = rec["permissions"]
        self._mutation("users:saveUser", args)
        rec["email"] = email
        return rec

    def get_user_by_email(self, email: str) -> Optional[dict]:
        return self._user_from_row(
            self._query("users:getUserByEmail", {"email": (email or "").strip().lower()}))

    def get_user_by_id(self, uid: str) -> Optional[dict]:
        return self._user_from_row(self._query("users:getUserById", {"userId": uid}))

    def cache_key(self) -> tuple:
        return ("convex", self.url)

    def has_any_user(self) -> bool:
        """One indexed read (users:hasAnyUser) instead of listing every user; falls
        back to listUsers while the Convex functions are older than this backend."""
        try:
            return bool(self._query("users:hasAnyUser", {}))
        except ConvexError as e:
            if getattr(e, "kind", "") != "function_missing":
                raise
        return bool(self.list_users())

    def list_users(self, account_id: Optional[str] = None) -> list[dict]:
        args = {} if account_id is None else {"accountId": account_id}
        rows = self._query("users:listUsers", args) or []
        return [self._user_from_row(r) for r in rows if r]

    def delete_user(self, email: str) -> None:
        self._mutation("users:deleteUser", {"email": (email or "").strip().lower()})

    # -- accounts (dedicated `accounts` table) ----------------------------- #
    @staticmethod
    def _acct_from_row(row: Optional[dict]) -> Optional[dict]:
        if not row:
            return None
        return {
            "id": row.get("accountId"),
            "name": row.get("name"),
            "ownerUserId": row.get("ownerUserId"),
            "created_at": row.get("createdAt"),
        }

    def save_account(self, rec: dict) -> dict:
        rec = dict(rec)
        self._mutation("accounts:saveAccount", {
            "accountId": rec["id"],
            "name": rec.get("name") or "",
            "ownerUserId": rec.get("ownerUserId") or "",
            "createdAt": rec.get("created_at") or "",
        })
        return rec

    def get_account(self, account_id: str) -> Optional[dict]:
        return self._acct_from_row(self._query("accounts:getAccount", {"accountId": account_id}))

    def list_accounts(self) -> list[dict]:
        return [self._acct_from_row(r) for r in (self._query("accounts:listAccounts", {}) or []) if r]

    def delete_account(self, account_id: str) -> None:
        self._mutation("accounts:deleteAccount", {"accountId": account_id})

    # -- subscriptions (dedicated `subscriptions` table) ------------------- #
    @staticmethod
    def _sub_from_row(row: Optional[dict]) -> Optional[dict]:
        if not row:
            return None
        return {
            "accountId": row.get("accountId"),
            "plan": row.get("plan"),
            "status": row.get("status"),
            "credits": row.get("credits") or {},
            "providers": row.get("providers") or {},
            "stripeCustomerId": row.get("stripeCustomerId"),
            "currentPeriodEnd": row.get("currentPeriodEnd"),
            "discountPct": row.get("discountPct"),
            "adminHold": bool(row.get("adminHold")),
            "pastDueSince": row.get("pastDueSince"),
            "created_at": row.get("createdAt"),
            "updated_at": row.get("updatedAt"),
        }

    def save_subscription(self, rec: dict) -> dict:
        rec = dict(rec)
        args: dict = {
            "accountId": rec["accountId"],
            "plan": rec.get("plan") or "trial",
            "status": rec.get("status") or "trial",
            "credits": rec.get("credits") or {},
            "adminHold": bool(rec.get("adminHold")),   # always sent: patch must be able to clear it
            "createdAt": rec.get("created_at") or "",
        }
        for k_py, k_cx in (("providers", "providers"), ("stripeCustomerId", "stripeCustomerId"),
                           ("currentPeriodEnd", "currentPeriodEnd"), ("discountPct", "discountPct"),
                           ("pastDueSince", "pastDueSince"),
                           ("updated_at", "updatedAt")):
            if rec.get(k_py) is not None:
                args[k_cx] = rec[k_py]
        self._mutation("subscriptions:saveSubscription", args)
        return rec

    def get_subscription(self, account_id: str) -> Optional[dict]:
        return self._sub_from_row(self._query("subscriptions:getSubscription", {"accountId": account_id}))

    def list_subscriptions(self) -> list[dict]:
        return [self._sub_from_row(r) for r in (self._query("subscriptions:listSubscriptions", {}) or []) if r]

    def delete_subscription(self, account_id: str) -> None:
        self._mutation("subscriptions:deleteSubscription", {"accountId": account_id})

    # -- generic tenant-scoped records + atomic counters (convex/records.ts) -- #
    # Names are validated here (records.py) AND in the Convex functions. Counter
    # changes are single Convex mutations (serializable transactions).
    @staticmethod
    def _insufficient(e: "ConvexError") -> bool:
        return "insufficient balance" in str(e).lower()


    def control_read(self, aid, rid):
        return _control_numbers(self.get_record("tool_control", rid, aid) or {})

    def control_commit(self, aid, rows, expires=None):
        args = {"accountId": _rec.norm_account(aid), "rows": rows}
        if expires is not None:
            args["expires"] = expires
        return self._mutation("records:commitControl", args) is True

    def set_twin_framing(self, account_id, tid, look_id, result):
        return self._mutation("framing:annotate", {
            "accountId": _rec.norm_account(account_id), "rid": _rec.check_rid(tid),
            "lookId": look_id, "result": result,
        }) is True

    def put_record(self, collection, rid, data, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        rec = _rec.stamp(data, r, a)
        self._mutation("records:putRecord", {"accountId": a, "collection": c, "rid": r,
                                              "data": rec, "updatedAt": rec["updatedAt"]})
        return rec

    def get_record(self, collection, rid, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        row = self._query("records:getRecord", {"accountId": a, "collection": c, "rid": r})
        return row if isinstance(row, dict) else None

    def list_records(self, collection, account_id, where=None, limit=_rec.DEFAULT_LIMIT):
        a, c = _rec.norm_account(account_id), _rec.check_collection(collection)
        args: dict = {"accountId": a, "collection": c, "limit": _rec.clamp_limit(limit)}
        if where:
            args["where"] = where
        return [r for r in (self._query("records:listRecords", args) or []) if isinstance(r, dict)]

    def list_all_records(self, collection, where=None, limit=_rec.DEFAULT_LIMIT):
        c = _rec.check_collection(collection)
        args: dict = {"collection": c, "limit": _rec.clamp_limit(limit)}
        if where:
            args["where"] = where
        return [r for r in (self._query("records:listAllRecords", args) or []) if isinstance(r, dict)]

    def delete_record(self, collection, rid, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        return bool(self._mutation("records:deleteRecord", {"accountId": a, "collection": c, "rid": r}))

    def _ckey(self, collection, rid, account_id) -> dict:
        return {"accountId": _rec.norm_account(account_id), "collection": _rec.check_collection(collection),
                "rid": _rec.check_rid(rid)}

    def get_counters(self, collection, rid, account_id):
        v = self._query("records:getCounters", self._ckey(collection, rid, account_id))
        return v if isinstance(v, dict) else {}

    def add_counter(self, collection, rid, field, delta, account_id, floor=None):
        import time as _t

        args = {**self._ckey(collection, rid, account_id), "field": _rec.check_field(field),
                "delta": delta, "now": _t.time()}
        if floor is not None:
            args["floor"] = floor
        try:
            return self._mutation("records:addCounter", args)
        except ConvexError as e:
            if self._insufficient(e):
                raise _rec.InsufficientBalance(str(e)) from None
            raise

    def set_counter(self, collection, rid, field, value, account_id, only_if_absent=False):
        import time as _t

        return self._mutation("records:setCounter", {
            **self._ckey(collection, rid, account_id), "field": _rec.check_field(field),
            "value": value, "onlyIfAbsent": bool(only_if_absent), "now": _t.time()})

    def draw_down(self, collection, rid, fields, amount, account_id):
        import time as _t

        args = {**self._ckey(collection, rid, account_id),
                "fields": [_rec.check_field(f) for f in fields], "amount": amount, "now": _t.time()}
        try:
            return self._mutation("records:drawDown", args) or {}
        except ConvexError as e:
            if self._insufficient(e):
                raise _rec.InsufficientBalance(str(e)) from None
            raise


    # -- GDPR erasure (convex/gdpr.ts) ---------------------------------------- #
    def purge_account(self, account_id: str) -> dict:
        a = _rec.norm_account(account_id)
        if a in (_rec.HOUSE, _rec.PLATFORM):
            raise ValueError("refusing to purge the house workspace or platform data")
        out = {}
        for table in ("brands", "adCampaigns", "adSets", "records", "counters"):
            total = 0
            for _ in range(10000):          # 200 rows per mutation; stops at 0
                n = int(self._mutation("gdpr:purgeAccount", {"accountId": a, "table": table, "limit": 200}) or 0)
                total += n
                if n == 0:
                    break
            out[table] = total
        return out

    def delete_media(self, media_ids: list) -> int:
        ids = [str(i) for i in (media_ids or []) if i]
        done = 0
        for i in range(0, len(ids), 200):
            done += int(self._mutation("gdpr:deleteMedia", {"ids": ids[i:i + 200]}) or 0)
        return done
