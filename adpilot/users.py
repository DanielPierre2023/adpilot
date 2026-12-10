"""User records — platform admins and per-account members.

A user is one of two kinds:
  • Platform admin  — ``platformAdmin=True``; oversees every account; has no account.
  • Account user    — belongs to one account (``accountId``) with a ``role``
                      (owner | member) and a list of granted ``permissions``.

Records live in the dedicated ``users`` table on Convex (and the settings KV locally
/ in tests — see ``store.base``). The password hash is never returned to the browser
(see ``public()``).
"""
from __future__ import annotations

from typing import Optional


def _store():
    from .store import get_store

    return get_store()


def _norm(email: str) -> str:
    return (email or "").strip().lower()


def count_users() -> int:
    return len(_store().list_users())


def get_user(email: str) -> Optional[dict]:
    return _store().get_user_by_email(_norm(email))


def get_user_by_id(uid: str) -> Optional[dict]:
    return _store().get_user_by_id(uid)


def list_users(account_id: Optional[str] = None) -> list[dict]:
    return sorted(_store().list_users(account_id), key=lambda r: r.get("created_at", ""))


def save_user(rec: dict) -> dict:
    rec = dict(rec)
    rec["email"] = _norm(rec.get("email"))
    return _store().save_user(rec)


def set_role(email: str, role: str) -> Optional[dict]:
    rec = get_user(email)
    if not rec:
        return None
    rec = dict(rec)
    rec["role"] = role
    return save_user(rec)


def set_permissions(email: str, permissions: list) -> Optional[dict]:
    rec = get_user(email)
    if not rec:
        return None
    rec = dict(rec)
    rec["permissions"] = list(permissions or [])
    return save_user(rec)


def delete_user(email: str) -> None:
    _store().delete_user(_norm(email))


def invalidate() -> None:
    # No local cache any more — the store is the single source of truth.
    return None


def public(rec: Optional[dict]) -> Optional[dict]:
    """A user record safe to send to the browser (no password hash)."""
    if not rec:
        return None
    return {
        "id": rec.get("id"),
        "email": rec.get("email"),
        "name": rec.get("name"),
        "role": rec.get("role"),
        "platformAdmin": bool(rec.get("platformAdmin")),
        "accountId": rec.get("accountId"),
        "permissions": rec.get("permissions") or [],
        "created_at": rec.get("created_at"),
    }
