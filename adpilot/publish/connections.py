"""Platform connections.

The user connects a platform once through its official OAuth (Facebook Login,
LinkedIn, TikTok, X); AdPilot stores a scoped access token and the target (Page
id, Instagram Business id, LinkedIn org, ...) so it can post and schedule on
their behalf. The user never gives AdPilot their password.

Storage: tenant-scoped records, collection ``connections``, rid = platform, stored
under the owning account (``Store.put_record``). The access token (and refresh
token, if any) is sealed with AES-256-GCM (``crypto.seal``, aad
``"<account>:conn:<platform>"``) and only decrypted by :func:`get_connection` at the
point of use. ``public()`` never includes it.

The account is the explicit ``account_id`` argument, else the request's account
(``request_ctx``), else the house workspace ``"default"``. Connections stored by
older versions in the settings KV (``__conn__<account>::<platform>`` and the
pre-tenant ``__conn__<platform>`` of the default workspace) are migrated into
records — tokens sealed — the first time an account's connections are read.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Optional

COLLECTION = "connections"
CONN_PREFIX = "__conn__"          # legacy settings-KV prefix (migration only)
# platforms we can connect; "instagram" posts through the linked Meta connection
PLATFORMS = ("meta", "instagram", "linkedin", "tiktok", "x")
_SECRET_FIELDS = ("token", "refresh_token")
_TTL = 10.0
_SEP = "::"
_cache: dict = {}   # scope -> {"at": float, "by_platform": {platform: SEALED record}}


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


def _load(account_id: Optional[str] = None) -> dict:
    sc = scope(account_id)
    now = time.time()
    hit = _cache.get(sc)
    if hit and now - hit["at"] < _TTL:
        return hit["by_platform"]
    out: dict = {}
    try:
        _migrate_legacy(sc)
        for rec in _store().list_records(COLLECTION, sc, limit=100):
            if rec.get("platform"):
                out[_norm(rec["platform"])] = rec
    except Exception:
        out = {}
    _cache[sc] = {"at": now, "by_platform": out}
    return out


def invalidate() -> None:
    _cache.clear()


def list_connections(account_id: Optional[str] = None) -> list[dict]:
    """This account's connections, tokens decrypted (server-side use only)."""
    return [_open_rec(r) for r in _load(account_id).values()]


def get_connection(platform: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The account's connection for ``platform`` with its token decrypted, or None."""
    return _open_rec(_load(account_id).get(_norm(platform)))


def save_connection(rec: dict, account_id: Optional[str] = None) -> dict:
    rec = dict(rec)
    rec["platform"] = _norm(rec.get("platform"))
    if not rec["platform"]:
        raise ValueError("platform is required")
    sc = scope(account_id)
    rec.setdefault("connected_at", _now_iso())
    rec.setdefault("status", "connected" if rec.get("token") else "pending")
    stored = _store().put_record(COLLECTION, rec["platform"], _seal_rec(rec, sc), sc)
    invalidate()
    return _open_rec(stored)  # type: ignore[return-value]


def delete_connection(platform: str, account_id: Optional[str] = None) -> None:
    sc = scope(account_id)
    try:
        _store().delete_record(COLLECTION, _norm(platform), sc)
    except Exception:
        pass
    invalidate()


def public(rec: Optional[dict]) -> Optional[dict]:
    """A connection record safe for the browser — the token is never included."""
    if not rec:
        return None
    return {
        "platform": rec.get("platform"),
        "status": rec.get("status"),
        "target": rec.get("target"),
        "name": rec.get("name"),
        "connected": bool(rec.get("token")),
        "connected_at": rec.get("connected_at"),
    }
