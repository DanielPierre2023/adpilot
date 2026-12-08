"""User records — Phase 3 multi-user.

Users (and their owner/editor/viewer roles) live in the same settings store your
API keys already use, which on this deployment is your Convex database. That's
the point of the choice you made: your users sit in your own Convex DB, with no
extra auth vendor and no extra bill — and it needs no Convex schema change, so it
ships with the normal commit.

Each user is one settings entry keyed ``__user__<email>`` whose value is the JSON
record {id, email, name, role, password (hash), created_at}. The password hash is
never returned to the browser (see ``public()``). A short in-process cache keeps a
burst of authenticated requests from hammering the store.
"""
from __future__ import annotations

import json
import time
from typing import Optional

USER_PREFIX = "__user__"
_TTL = 10.0
_cache: dict = {"at": 0.0, "by_email": {}, "list": []}


def _store():
    from .store import get_store

    return get_store()


def _norm(email: str) -> str:
    return (email or "").strip().lower()


def _key(email: str) -> str:
    return USER_PREFIX + _norm(email)


def _load() -> dict:
    """All users {email: record}, cached briefly."""
    now = time.time()
    if now - _cache["at"] < _TTL and _cache["by_email"]:
        return _cache["by_email"]
    by_email: dict = {}
    try:
        raw = _store().list_settings() or {}
        for k, v in raw.items():
            if isinstance(k, str) and k.startswith(USER_PREFIX):
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                    if isinstance(rec, dict) and rec.get("email"):
                        by_email[_norm(rec["email"])] = rec
                except Exception:
                    pass
    except Exception:
        by_email = {}
    _cache.update(at=now, by_email=by_email, list=list(by_email.values()))
    return by_email


def invalidate() -> None:
    _cache.update(at=0.0, by_email={}, list=[])


def count_users() -> int:
    return len(_load())


def get_user(email: str) -> Optional[dict]:
    return _load().get(_norm(email))


def get_user_by_id(uid: str) -> Optional[dict]:
    if not uid:
        return None
    for rec in _load().values():
        if rec.get("id") == uid:
            return rec
    return None


def list_users() -> list[dict]:
    return sorted(_load().values(), key=lambda r: r.get("created_at", ""))


def save_user(rec: dict) -> dict:
    rec = dict(rec)
    rec["email"] = _norm(rec["email"])
    _store().set_setting(_key(rec["email"]), json.dumps(rec))
    invalidate()
    return rec


def set_role(email: str, role: str) -> Optional[dict]:
    rec = get_user(email)
    if not rec:
        return None
    rec = dict(rec)
    rec["role"] = role
    return save_user(rec)


def delete_user(email: str) -> None:
    try:
        _store().delete_setting(_key(email))
    except Exception:
        pass
    invalidate()


def public(rec: Optional[dict]) -> Optional[dict]:
    """A user record safe to send to the browser (no password hash)."""
    if not rec:
        return None
    return {"id": rec.get("id"), "email": rec.get("email"), "name": rec.get("name"),
            "role": rec.get("role"), "created_at": rec.get("created_at")}
