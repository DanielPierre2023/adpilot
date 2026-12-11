"""Keep short-lived social tokens fresh at the point of use.

X access tokens live 2 hours, Google (YouTube, Business Profile) 1 hour, TikTok
24 hours, Pinterest 30 days, Threads and LinkedIn 60 days. A post scheduled for next
week therefore needs a refresh right before it goes out:

    conn = ensure_fresh(conn, account_id)     # before publishers call connector.publish

``ensure_fresh`` refreshes when the connection's ``expires_at`` is within the
connector's ``refresh_margin_s`` (or already past), writes the new tokens back to the
SAME connection record (sealed, via ``connections._seal_rec``), and returns the updated
connection. Several runners may race: a per-connection lock (an atomic
``set_counter(only_if_absent=True)`` on ``conn_refresh_locks``, bucketed per two
minutes so a crashed holder never blocks for long) lets one refresh while the others
wait briefly and re-read. X rotates refresh tokens, so a double refresh would revoke
the connection; the lock prevents that.

When the network refuses the refresh (revoked / expired grant) the connection is
marked ``needs_reconnect`` and returned unchanged: the publish then fails with an
``auth`` error that tells the user to reconnect. Nothing here logs a token.
"""
from __future__ import annotations

import logging
import secrets
import time
from typing import Optional

from ..base import NotSupported, TokenSet

_log = logging.getLogger("adpilot.publish.networks.tokens")
LOCKS = "conn_refresh_locks"
COLLECTION = "connections"
_LOCK_BUCKET_S = 120


def _store():
    from ...store import get_store

    return get_store()


def _acct(conn: dict, account_id: Optional[str]) -> str:
    return (account_id or conn.get("accountId") or "default").strip().lower() or "default"


def needs_refresh(conn: dict, margin_s: float, now: Optional[float] = None) -> bool:
    exp = conn.get("expires_at")
    try:
        exp = float(exp) if exp not in (None, "") else None
    except (TypeError, ValueError):
        exp = None
    if exp is None:
        return False
    return exp - (time.time() if now is None else now) <= margin_s


def _lock(rid: str, account: str) -> bool:
    mine = float(secrets.randbelow(2**40) + 1)
    try:
        got = _store().set_counter(LOCKS, rid, "holder", mine, account, only_if_absent=True)
    except Exception as e:                      # store down: refresh without the lock
        _log.warning("refresh lock unavailable (%s)", type(e).__name__)
        return True
    return float(got or 0) == mine


def _write(conn: dict, account: str, changes: dict) -> dict:
    from .. import connections

    rid = conn.get("id") or conn.get("platform")
    rec = {k: v for k, v in conn.items() if k not in ("id", "accountId", "updatedAt")}
    rec.update(changes)
    rec = {k: v for k, v in rec.items() if v is not None}
    stored = _store().put_record(COLLECTION, rid, connections._seal_rec(rec, account), account)
    connections.invalidate()
    return connections._open_rec(stored) or {**conn, **changes}


def _reread(conn: dict, account: str) -> Optional[dict]:
    from .. import connections

    try:
        rec = _store().get_record(COLLECTION, conn.get("id") or conn.get("platform"), account)
    except Exception:
        return None
    return connections._open_rec(rec) if rec else None


def ensure_fresh(conn: Optional[dict], account_id: Optional[str] = None, *,
                 now: Optional[float] = None) -> Optional[dict]:
    """The connection with a usable access token (refreshed when near expiry)."""
    from .. import base

    if not conn or not conn.get("token"):
        return conn
    c = base.get(conn.get("platform") or "")
    margin = float(getattr(c, "refresh_margin_s", 0) or 0)
    if c is None or not needs_refresh(conn, margin, now):
        return conn
    account = _acct(conn, account_id)
    rid = f"{(conn.get('id') or conn.get('platform'))}:{int((now or time.time()) // _LOCK_BUCKET_S)}"[:128]
    if not _lock(rid, account):
        from . import _common

        for _ in range(5):                      # another runner is refreshing: wait for it
            _common.sleep(1.0)
            fresh = _reread(conn, account)
            if fresh and fresh.get("token") and not needs_refresh(fresh, margin, None):
                return fresh
        return conn
    tok = TokenSet(access_token=conn["token"], refresh_token=conn.get("refresh_token"),
                   expires_at=conn.get("expires_at"), scopes=tuple(conn.get("scopes") or ()),
                   extra={"refresh_expires_at": conn.get("refresh_expires_at")}
                   if conn.get("refresh_expires_at") else {})
    try:
        new = c.refresh(tok)
    except NotSupported:
        return conn
    except Exception as e:
        kind = getattr(e, "kind", "")
        if kind in ("auth", "permission", "permanent"):
            # a runner outside our lock window may have refreshed first (X rotates the
            # refresh token, so ours was just revoked by that refresh): use its result
            fresh = _reread(conn, account)
            if fresh and fresh.get("token") and fresh.get("refresh_token") != conn.get("refresh_token"):
                return fresh
            _log.warning("%s token refresh refused (%s); marking needs_reconnect", c.name, kind)
            try:
                return _write(conn, account, {"status": "needs_reconnect",
                                              "status_reason": f"{c.display} sign-in expired; reconnect"})
            except Exception:
                return conn
        _log.warning("%s token refresh failed (%s); will retry", c.name, type(e).__name__)
        return conn
    changes = {"token": new.access_token, "refresh_token": new.refresh_token or conn.get("refresh_token"),
               "expires_at": new.expires_at, "status": "connected", "status_reason": None,
               "refreshed_at": time.time()}
    if (new.extra or {}).get("refresh_expires_at"):
        changes["refresh_expires_at"] = new.extra["refresh_expires_at"]
    try:
        return _write(conn, account, changes)
    except Exception as e:
        _log.error("%s refreshed token could not be saved (%s)", c.name, type(e).__name__)
        return {**conn, **{k: v for k, v in changes.items() if v is not None}}
