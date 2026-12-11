"""Platform connections.

The user connects a platform once through its official OAuth (Facebook Login,
LinkedIn, TikTok, X); AdPilot stores a scoped access token and the target (Page
id, Instagram Business id, LinkedIn org, ...) so it can post and schedule on
their behalf. The user never gives AdPilot their password — that's the whole
point of OAuth, and it's why the tool never types one.

Connections live in the settings store keyed ``__conn__<account>::<platform>``:
each account (tenant) has its own connections, resolved from the request's
account (``request_ctx``) unless one is passed explicitly. Legacy keys
``__conn__<platform>`` (from before tenant scoping) belong to the default
workspace. The access token is server-side only and never returned to the
browser (see ``public``).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Optional

CONN_PREFIX = "__conn__"
# platforms we can connect; "instagram" posts through the linked Meta connection
PLATFORMS = ("meta", "instagram", "linkedin", "tiktok", "x")
_TTL = 10.0
_SEP = "::"
_cache: dict = {}   # scope -> {"at": float, "by_platform": dict}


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


def _key(platform: str, account_id: Optional[str] = None) -> str:
    return f"{CONN_PREFIX}{scope(account_id)}{_SEP}{_norm(platform)}"


def _split(key: str) -> tuple[str, str]:
    rest = key[len(CONN_PREFIX):]
    if _SEP in rest:
        sc, plat = rest.rsplit(_SEP, 1)
        return sc, plat
    return "default", rest          # legacy, pre-tenant key


def _load(account_id: Optional[str] = None) -> dict:
    sc = scope(account_id)
    now = time.time()
    hit = _cache.get(sc)
    if hit and now - hit["at"] < _TTL:
        return hit["by_platform"]
    out: dict = {}
    legacy: dict = {}
    try:
        for k, v in (_store().list_settings() or {}).items():
            if not (isinstance(k, str) and k.startswith(CONN_PREFIX)):
                continue
            key_scope, _plat = _split(k)
            if key_scope != sc:
                continue
            try:
                rec = json.loads(v) if isinstance(v, str) else v
                if isinstance(rec, dict) and rec.get("platform"):
                    (out if _SEP in k[len(CONN_PREFIX):] else legacy)[_norm(rec["platform"])] = rec
            except Exception:
                pass
    except Exception:
        out, legacy = {}, {}
    merged = {**legacy, **out}      # a scoped record wins over a legacy one
    _cache[sc] = {"at": now, "by_platform": merged}
    return merged


def invalidate() -> None:
    _cache.clear()


def list_connections(account_id: Optional[str] = None) -> list[dict]:
    return list(_load(account_id).values())


def get_connection(platform: str, account_id: Optional[str] = None) -> Optional[dict]:
    return _load(account_id).get(_norm(platform))


def save_connection(rec: dict, account_id: Optional[str] = None) -> dict:
    rec = dict(rec)
    rec["platform"] = _norm(rec.get("platform"))
    rec["accountId"] = scope(account_id)
    rec.setdefault("connected_at", _now_iso())
    rec.setdefault("status", "connected" if rec.get("token") else "pending")
    _store().set_setting(_key(rec["platform"], rec["accountId"]), json.dumps(rec))
    invalidate()
    return rec


def delete_connection(platform: str, account_id: Optional[str] = None) -> None:
    sc = scope(account_id)
    keys = [_key(platform, sc)]
    if sc == "default":
        keys.append(CONN_PREFIX + _norm(platform))   # legacy key of the default workspace
    for k in keys:
        try:
            _store().delete_setting(k)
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
