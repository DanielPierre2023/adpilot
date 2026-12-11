"""Public API keys per account (REST ``/api/v1/*`` and the MCP server at ``/mcp``).

A key looks like ``adp_<kid>_<secret>`` (kid: 16 hex, secret: 32 random bytes,
url-safe). Only an HMAC-SHA256 of the full key is stored (keyed with a value derived
from the server's auth secret); the key itself is shown once, at creation.

Records:
* ``api_keys/<kid>`` (per account): {name, prefix, hash, scopes[], createdBy,
  createdAt, lastUsedAt, expiresAt, revoked, revokedAt}
* ``api_key_index/<kid>`` (platform): {tenant} — finds the account of a presented key.

A key acts for the member who created it, never beyond them: on every call its scopes
are intersected with that member's CURRENT permissions (and client access), and a key
whose creator left the account stops working. Plans: Business and up.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from typing import Optional

COLLECTION = "api_keys"
INDEX = "api_key_index"
PLATFORM = "__platform__"
API_PLANS = ("business", "agency", "agency_pro", "enterprise", "owner")
MAX_KEYS = 20
# scope -> the member permission it needs
SCOPES = {"read": "campaigns.view", "generate": "campaigns.manage", "approvals": "campaigns.manage",
          "publish": "campaigns.manage"}
_KEY_RE = re.compile(r"^adp_([a-f0-9]{16})_([A-Za-z0-9_-]{43})$")
_KID_RE = re.compile(r"^[a-f0-9]{16}$")
_TOUCH_EVERY_S = 300


class ApiKeyError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from .store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def _hkey() -> bytes:
    from .auth import _secret

    return hmac.new(_secret(), b"adpilot-api-key-v1", hashlib.sha256).digest()


def _hash(raw: str) -> str:
    return hmac.new(_hkey(), raw.encode("utf-8"), hashlib.sha256).hexdigest()


def enabled(account_id: Optional[str]) -> bool:
    from . import entitlements as ent

    return ent.plan_of(_aid(account_id)) in API_PLANS


def public(rec: dict) -> dict:
    return {"id": rec.get("id"), "name": rec.get("name"), "prefix": rec.get("prefix"),
            "scopes": rec.get("scopes") or [], "createdAt": rec.get("createdAt"),
            "lastUsedAt": rec.get("lastUsedAt"), "expiresAt": rec.get("expiresAt"),
            "revoked": bool(rec.get("revoked"))}


def list_keys(account_id: Optional[str]) -> list:
    rows = _store().list_records(COLLECTION, _aid(account_id), limit=200)
    return [public(r) for r in sorted(rows, key=lambda r: r.get("createdAt") or 0, reverse=True)]


def create(account_id: Optional[str], actor: dict, name: str, scopes, ttl_days: Optional[int] = None) -> dict:
    """Create a key; returns its public record plus ``key`` (shown once)."""
    from .auth import has_permission, is_platform_admin

    aid = _aid(account_id)
    if not enabled(aid):
        raise ApiKeyError("API access is part of the Business and Agency plans — upgrade", 402)
    if not actor or not actor.get("id") or actor.get("bootstrap"):
        raise ApiKeyError("sign in to create API keys", 401)
    scopes = sorted({str(s) for s in (scopes or [])})
    if not scopes or any(s not in SCOPES for s in scopes):
        raise ApiKeyError(f"choose scopes from: {', '.join(SCOPES)}")
    if not is_platform_admin(actor):
        lacking = [s for s in scopes if not has_permission(actor, SCOPES[s])]
        if lacking:
            raise ApiKeyError(f"you can't grant scopes you don't hold: {', '.join(lacking)}", 403)
    active = [k for k in list_keys(aid) if not k["revoked"]]
    if len(active) >= MAX_KEYS:
        raise ApiKeyError(f"at most {MAX_KEYS} active keys — revoke one first", 409)
    expires = None
    if ttl_days:
        try:
            expires = time.time() + max(1, min(730, int(ttl_days))) * 86400
        except (TypeError, ValueError):
            raise ApiKeyError("ttl_days must be a number")
    kid = secrets.token_hex(8)
    raw = f"adp_{kid}_{secrets.token_urlsafe(32)}"
    nm = re.sub(r"[\x00-\x1f\x7f]", "", str(name or "")).strip()[:80] or "API key"
    rec = {"name": nm, "prefix": f"adp_{kid}", "hash": _hash(raw), "scopes": scopes,
           "createdBy": str(actor["id"])[:64], "createdAt": time.time(), "lastUsedAt": None,
           "expiresAt": expires, "revoked": False}
    s = _store()
    saved = s.put_record(COLLECTION, kid, rec, aid)
    s.put_record(INDEX, kid, {"tenant": aid}, PLATFORM)
    from . import team

    team.audit(aid, actor, "apikey.create", target=kid, after=scopes, detail=nm)
    return {**public(saved), "key": raw}


def revoke(account_id: Optional[str], kid: str, actor: dict) -> bool:
    aid = _aid(account_id)
    if not isinstance(kid, str) or not _KID_RE.match(kid):
        return False
    s = _store()
    rec = s.get_record(COLLECTION, kid, aid)
    if not rec:
        return False
    rec = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    rec["revoked"], rec["revokedAt"] = True, time.time()
    s.put_record(COLLECTION, kid, rec, aid)
    from . import team

    team.audit(aid, actor, "apikey.revoke", target=kid)
    return True


def verify(raw: str) -> Optional[dict]:
    """The principal for a presented key, or None.

    ``{"account": aid, "key_id": kid, "scopes": [...], "user": <creator user record>}``
    with scopes already narrowed to what the creator holds today."""
    from .auth import has_permission, is_platform_admin
    from .users import get_user_by_id

    m = _KEY_RE.match(raw or "")
    if not m:
        return None
    kid = m.group(1)
    s = _store()
    idx = s.get_record(INDEX, kid, PLATFORM)
    if not idx or not idx.get("tenant"):
        return None
    aid = idx["tenant"]
    rec = s.get_record(COLLECTION, kid, aid)
    if not rec or rec.get("revoked") or not hmac.compare_digest(str(rec.get("hash") or ""), _hash(raw)):
        return None
    if rec.get("expiresAt") and float(rec["expiresAt"]) < time.time():
        return None
    if not enabled(aid):
        return None
    from .accounts import current_account_id

    user = get_user_by_id(rec.get("createdBy") or "")
    if not user or current_account_id(user) != aid:      # the creator left the account
        return None
    scopes = [sc for sc in rec.get("scopes") or [] if sc in SCOPES and
              (is_platform_admin(user) or has_permission(user, SCOPES[sc]))]
    if not scopes:
        return None
    if not rec.get("lastUsedAt") or time.time() - float(rec["lastUsedAt"]) > _TOUCH_EVERY_S:
        try:
            s.put_record(COLLECTION, kid, {**{k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")},
                                           "lastUsedAt": time.time()}, aid)
        except Exception:
            pass
    pub_user = {k: v for k, v in user.items() if k != "password"}
    return {"account": aid, "key_id": kid, "scopes": scopes, "user": pub_user}


def inactive_reason(account_id: Optional[str], kid: str, user: Optional[dict], scope: str) -> Optional[str]:
    """Why work queued with key ``kid`` must not run now, or None when the key is
    still good for ``scope``: not revoked or expired, the plan still includes the API,
    and its creator (``user``) still holds the scope's permission. Background jobs
    call this when they start, because a key can be revoked after it queued them."""
    from .auth import has_permission, is_platform_admin

    aid = _aid(account_id)
    if not isinstance(kid, str) or not _KID_RE.match(kid):
        return "the job was queued without an API key"
    try:
        rec = _store().get_record(COLLECTION, kid, aid)
    except Exception:
        return "the API key could not be checked"
    if not rec:
        return "the API key that queued this job no longer exists"
    if rec.get("revoked"):
        return "the API key that queued this job was revoked"
    if rec.get("expiresAt") and float(rec["expiresAt"]) < time.time():
        return "the API key that queued this job has expired"
    if not enabled(aid):
        return "API access is no longer part of this account's plan"
    if scope not in (rec.get("scopes") or []) or not user or \
            not (is_platform_admin(user) or has_permission(user, SCOPES.get(scope, ""))):
        return f"the API key no longer has the '{scope}' scope"
    return None


def bearer(authorization: Optional[str]) -> str:
    a = (authorization or "").strip()
    return a[7:].strip() if a[:7].lower() == "bearer " else ""
