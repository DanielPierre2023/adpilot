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


# --- bootstrap state ----------------------------------------------------------
# The app is "bootstrap-open" (first signup becomes the platform admin) only while
# no user has ever existed. Once a user exists the state is cached for the life of
# the process (per store), and a marker is written to the store so that an emptied
# users table later does not re-open the API.
_BOOTSTRAP_MARKER = "__bootstrap_complete__"
_BOOTSTRAPPED: set = set()


def _store_key(store) -> Optional[tuple]:
    """Identity of the backing data (not the Python object — a store is built per
    call). None when the store has no stable identity: then nothing is cached."""
    key = getattr(store, "cache_key", None)
    if callable(key):
        return key()
    where = getattr(store, "root", None) or getattr(store, "url", None)
    return (type(store).__name__, str(where)) if where else None


def _reset_bootstrap_cache() -> None:
    _BOOTSTRAPPED.clear()


def _store_has_any_user(store) -> bool:
    fn = getattr(store, "has_any_user", None)
    return bool(fn()) if callable(fn) else bool(store.list_users())


def bootstrap_state() -> str:
    """'open'   — no user has ever been created (first-run setup);
    'active'  — users exist (the normal state; cached after the first check);
    'sealed'  — setup was completed once but the users table is now empty.
    Store errors propagate (callers answer 503)."""
    store = _store()
    key = _store_key(store)
    if key is not None and key in _BOOTSTRAPPED:
        return "active"
    if _store_has_any_user(store):
        if key is not None:
            _BOOTSTRAPPED.add(key)
        _mark_bootstrap_complete(store)
        return "active"
    return "sealed" if store.get_setting(_BOOTSTRAP_MARKER) else "open"


def has_any_user() -> bool:
    """True once setup has completed (see :func:`bootstrap_state`)."""
    return bootstrap_state() != "open"


def _mark_bootstrap_complete(store) -> None:
    try:
        if not store.get_setting(_BOOTSTRAP_MARKER):
            store.set_setting(_BOOTSTRAP_MARKER, "1")
    except Exception:  # the cache still holds; the marker is retried on the next cold start
        pass


def get_user(email: str) -> Optional[dict]:
    return _store().get_user_by_email(_norm(email))


def get_user_by_id(uid: str) -> Optional[dict]:
    return _store().get_user_by_id(uid)


def list_users(account_id: Optional[str] = None) -> list[dict]:
    return sorted(_store().list_users(account_id), key=lambda r: r.get("created_at", ""))


def save_user(rec: dict) -> dict:
    rec = dict(rec)
    rec["email"] = _norm(rec.get("email"))
    store = _store()
    out = store.save_user(rec)
    key = _store_key(store)
    if key is not None:
        _BOOTSTRAPPED.add(key)
    _mark_bootstrap_complete(store)
    return out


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
    # Records are read from the store each time; only the bootstrap flag is cached.
    _reset_bootstrap_cache()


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
