"""Platform connections: the accounts (Facebook Pages, Instagram professional
accounts, LinkedIn organisations ...) a workspace may post as.

The user connects a network once through its official OAuth; AdPilot stores a
scoped access token and the target (Page id, IG user id, org urn ...). The user
never gives AdPilot a password.

Storage: tenant-scoped records, collection ``connections``, stored under the owning
account. A workspace can hold MANY connections per network (every Page the user
granted, each linked Instagram account): the record id (the connection id, ``cid``)
is ``"<platform>:<target>"`` (characters outside ``[A-Za-z0-9_.:-]`` replaced).
Records written by older versions use the bare platform as id and keep working.

Fields: platform, token, refresh_token (both sealed with AES-256-GCM, aad
``"<account>:conn:<platform>"``; only decrypted at the point of use), target, name,
kind (page | ig_business | ...), username, parent (the Page cid an IG account rides
on), status (connected | expiring | needs_reconnect | pending), status_reason,
connected_at, expires_at, data_access_expires_at, scopes, missing_scopes,
checked_at, brands (brand slugs this account posts for; empty = every brand),
meta_user_id (for Meta's deauthorize / data-deletion callbacks).

The account is the explicit ``account_id`` argument, else the request's account
(``request_ctx``), else the house workspace ``"default"``. Connections stored by
older versions in the settings KV (``__conn__<account>::<platform>`` and the
pre-tenant ``__conn__<platform>``) are migrated into records the first time an
account's connections are read.

``public()`` never includes a token.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Optional

COLLECTION = "connections"
CONN_PREFIX = "__conn__"          # legacy settings-KV prefix (migration only)
# platforms we can connect; "instagram" posts through the linked Meta Page token
PLATFORMS = ("meta", "instagram", "linkedin", "tiktok", "x")
STATUSES = ("connected", "expiring", "needs_reconnect", "pending")
_SECRET_FIELDS = ("token", "refresh_token")
_TTL = 10.0
_SEP = "::"
_cache: dict = {}   # scope -> {"at": float, "rows": [SEALED records]}
_RID_BAD = re.compile(r"[^A-Za-z0-9_.:-]")


def _store():
    from ..store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(platform: str) -> str:
    return (platform or "").strip().lower()


def scope(account_id: Optional[str] = None) -> str:
    """The account a call acts for: the explicit one, else the request's account,
    else the default workspace (same rule as the content store)."""
    if account_id is None:
        from ..request_ctx import get_account

        account_id = get_account()
    return (account_id or "").strip().lower() or "default"


def connection_id(platform: str, target: Optional[str] = None) -> str:
    """The record id for (platform, target): ``"meta:12345"``, or the bare platform."""
    p = _norm(platform)
    t = _RID_BAD.sub("_", str(target or "").strip())
    return f"{p}:{t}"[:128] if t else p


def _aad(account: str, platform: str) -> str:
    return f"{account}:conn:{_norm(platform)}"


def _seal_rec(rec: dict, account: str) -> dict:
    from .. import crypto

    out = dict(rec)
    for f in _SECRET_FIELDS:
        if out.get(f):
            out[f] = crypto.seal_if_plain(out[f], _aad(account, out.get("platform", "")))
    return out


def _open_rec(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    from .. import crypto

    out = dict(rec)
    acct = out.get("accountId") or "default"
    for f in _SECRET_FIELDS:
        if out.get(f):
            try:
                out[f] = crypto.reveal(out[f], _aad(acct, out.get("platform", "")))
            except crypto.CryptoError:
                out[f] = None           # unreadable (key rotated away): treat as disconnected
    return out


def _migrate_legacy(sc: str) -> None:
    """Move this account's settings-KV connections into records (once per account)."""
    s = _store()
    try:
        if s.get_record("migrations", "connections_v1", sc):
            return
    except Exception:
        return
    keys = [(f"{CONN_PREFIX}{sc}{_SEP}{p}", p) for p in PLATFORMS]
    if sc == "default":
        keys += [(f"{CONN_PREFIX}{p}", p) for p in PLATFORMS]
    for key, plat in keys:
        try:
            raw = s.get_setting(key)
        except Exception:
            continue
        if not raw:
            continue
        try:
            rec = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            rec = None
        if isinstance(rec, dict) and rec.get("platform") and not s.get_record(COLLECTION, plat, sc):
            rec = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
            rec["platform"] = _norm(rec["platform"])
            s.put_record(COLLECTION, rec["platform"], _seal_rec(rec, sc), sc)
        try:
            s.delete_setting(key)
        except Exception:
            pass
    s.put_record("migrations", "connections_v1", {"at": _now_iso()}, sc)


def _rows(account_id: Optional[str] = None) -> list[dict]:
    sc = scope(account_id)
    now = time.time()
    hit = _cache.get(sc)
    if hit and now - hit["at"] < _TTL:
        return hit["rows"]
    try:
        _migrate_legacy(sc)
        rows = [r for r in _store().list_records(COLLECTION, sc, limit=500) if r.get("platform")]
    except Exception:
        rows = []
    rows.sort(key=lambda r: (str(r.get("connected_at") or ""), str(r.get("id") or "")))   # oldest first
    _cache[sc] = {"at": now, "rows": rows}
    return rows


def invalidate() -> None:
    _cache.clear()


def list_connections(account_id: Optional[str] = None, platform: Optional[str] = None) -> list[dict]:
    """This account's connections (oldest first), tokens decrypted (server-side only)."""
    p = _norm(platform) if platform else None
    return [_open_rec(r) for r in _rows(account_id) if not p or _norm(r.get("platform")) == p]


def _primary(rows: list[dict], platform: str) -> Optional[dict]:
    mine = [r for r in rows if _norm(r.get("platform")) == platform]
    if not mine:
        return None
    for r in mine:
        if r.get("id") == platform:            # a record written by the legacy single-slot API
            return r
    for r in mine:
        if r.get("primary"):
            return r
    return mine[0]


def get_connection(platform: str, account_id: Optional[str] = None,
                   target: Optional[str] = None) -> Optional[dict]:
    """The account's connection for ``platform`` (a specific ``target``, else the
    primary one) with its token decrypted, or None."""
    p = _norm(platform)
    rows = _rows(account_id)
    if target:
        for r in rows:
            if _norm(r.get("platform")) == p and str(r.get("target")) == str(target):
                return _open_rec(r)
        return None
    return _open_rec(_primary(rows, p))


def get_by_id(cid: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The connection with record id ``cid`` in this account (token decrypted), or None."""
    from ..store.records import RecordError

    try:
        rec = _store().get_record(COLLECTION, str(cid or ""), scope(account_id))
    except (RecordError, Exception):
        return None
    return _open_rec(rec) if rec and rec.get("platform") else None


def save_connection(rec: dict, account_id: Optional[str] = None, *, cid: Optional[str] = None) -> dict:
    """Create or replace a connection. The record id is ``cid`` when given, else
    ``connection_id(platform, target)``. Unspecified bookkeeping fields (brands,
    connected_at) of an existing record are kept."""
    rec = dict(rec)
    rec["platform"] = _norm(rec.get("platform"))
    if not rec["platform"]:
        raise ValueError("platform is required")
    sc = scope(account_id)
    rid = cid or connection_id(rec["platform"], rec.get("target"))
    try:
        prev = _store().get_record(COLLECTION, rid, sc) or {}
    except Exception:
        prev = {}
    for keep in ("brands", "connected_at", "primary"):
        if keep not in rec and keep in prev:
            rec[keep] = prev[keep]
    rec = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    rec.setdefault("connected_at", _now_iso())
    rec.setdefault("brands", [])
    if "status" not in rec or not rec["status"]:
        rec["status"] = "connected" if rec.get("token") else "pending"
    stored = _store().put_record(COLLECTION, rid, _seal_rec(rec, sc), sc)
    invalidate()
    return _open_rec(stored)  # type: ignore[return-value]


def update_connection(cid: str, changes: dict, account_id: Optional[str] = None) -> Optional[dict]:
    """Merge non-secret ``changes`` into a stored connection (tokens untouched)."""
    sc = scope(account_id)
    try:
        cur = _store().get_record(COLLECTION, cid, sc)
    except Exception:
        cur = None
    if not cur:
        return None
    safe = {k: v for k, v in (changes or {}).items()
            if k not in _SECRET_FIELDS and k not in ("id", "accountId", "updatedAt", "platform")}
    stored = _store().put_record(COLLECTION, cid, {**cur, **safe}, sc)
    invalidate()
    return _open_rec(stored)


def set_primary(cid: str, account_id: Optional[str] = None) -> Optional[dict]:
    """Make ``cid`` the primary connection of its network in this account (the one
    ``get_connection(platform)`` returns); every other one of that network loses
    the flag."""
    cur = get_by_id(cid, account_id)
    if not cur:
        return None
    for other in list_connections(account_id, cur.get("platform")):
        if other.get("id") != cid and other.get("primary"):
            update_connection(other["id"], {"primary": False}, account_id)
    return update_connection(cid, {"primary": True}, account_id)


def mark_status(cid: str, status: str, reason: str = "", account_id: Optional[str] = None) -> None:
    """Record a connection's health (e.g. ``needs_reconnect`` after Meta error 190)."""
    if status not in STATUSES:
        raise ValueError(f"bad status {status!r}")
    try:
        update_connection(cid, {"status": status, "status_reason": (reason or "")[:300],
                                "checked_at": _now_iso()}, account_id)
    except Exception:
        pass


def delete_by_id(cid: str, account_id: Optional[str] = None) -> bool:
    try:
        ok = bool(_store().delete_record(COLLECTION, cid, scope(account_id)))
    except Exception:
        ok = False
    invalidate()
    return ok


def delete_connection(platform: str, account_id: Optional[str] = None) -> None:
    """Forget EVERY connection of ``platform`` in this account."""
    sc = scope(account_id)
    p = _norm(platform)
    for r in list(_rows(sc)):
        if _norm(r.get("platform")) == p:
            try:
                _store().delete_record(COLLECTION, r["id"], sc)
            except Exception:
                pass
    invalidate()


def for_brand(brand: Optional[str], account_id: Optional[str] = None) -> list[dict]:
    """Connections usable for ``brand``: those mapped to it or to every brand."""
    out = []
    for r in list_connections(account_id):
        brands = r.get("brands") or []
        if not brand or not brands or brand in brands:
            out.append(r)
    return out


def public(rec: Optional[dict]) -> Optional[dict]:
    """A connection record safe for the browser — tokens are never included."""
    if not rec:
        return None
    return {
        "id": rec.get("id") or connection_id(rec.get("platform", ""), rec.get("target")),
        "platform": rec.get("platform"),
        "status": rec.get("status"),
        "status_reason": rec.get("status_reason") or None,
        "target": rec.get("target"),
        "name": rec.get("name"),
        "username": rec.get("username"),
        "kind": rec.get("kind"),
        "parent": rec.get("parent"),
        "brands": list(rec.get("brands") or []),
        "primary": bool(rec.get("primary")),
        "connected": bool(rec.get("token")),
        "connected_at": rec.get("connected_at"),
        "expires_at": rec.get("expires_at"),
        "data_access_expires_at": rec.get("data_access_expires_at"),
        "missing_scopes": list(rec.get("missing_scopes") or []),
        "checked_at": rec.get("checked_at"),
    }
