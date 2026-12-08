"""Platform connections.

The user connects a platform once through its official OAuth (Facebook Login,
LinkedIn, TikTok, X); AdPilot stores a scoped access token and the target (Page
id, Instagram Business id, LinkedIn org, ...) so it can post and schedule on
their behalf. The user never gives AdPilot their password — that's the whole
point of OAuth, and it's why the tool never types one.

Connections live in the same settings store as your API keys and users, keyed
``__conn__<platform>``. The access token is server-side only and never returned
to the browser (see ``public``). Multi-tenancy will scope the key by account;
today there is one workspace, so the platform alone is the key.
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
_cache: dict = {"at": 0.0, "by_platform": {}}


def _store():
    from ..store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(platform: str) -> str:
    return (platform or "").strip().lower()


def _key(platform: str) -> str:
    return CONN_PREFIX + _norm(platform)


def _load() -> dict:
    now = time.time()
    if now - _cache["at"] < _TTL and _cache["by_platform"]:
        return _cache["by_platform"]
    out: dict = {}
    try:
        for k, v in (_store().list_settings() or {}).items():
            if isinstance(k, str) and k.startswith(CONN_PREFIX):
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                    if isinstance(rec, dict) and rec.get("platform"):
                        out[_norm(rec["platform"])] = rec
                except Exception:
                    pass
    except Exception:
        out = {}
    _cache.update(at=now, by_platform=out)
    return out


def invalidate() -> None:
    _cache.update(at=0.0, by_platform={})


def list_connections() -> list[dict]:
    return list(_load().values())


def get_connection(platform: str) -> Optional[dict]:
    return _load().get(_norm(platform))


def save_connection(rec: dict) -> dict:
    rec = dict(rec)
    rec["platform"] = _norm(rec.get("platform"))
    rec.setdefault("connected_at", _now_iso())
    rec.setdefault("status", "connected" if rec.get("token") else "pending")
    _store().set_setting(_key(rec["platform"]), json.dumps(rec))
    invalidate()
    return rec


def delete_connection(platform: str) -> None:
    try:
        _store().delete_setting(_key(platform))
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
