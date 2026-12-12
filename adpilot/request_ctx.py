"""Per-request tenant context.

The API's auth guard records which account the current request belongs to here, so the
store and ``config.load_brands`` can scope content to that tenant without every endpoint
having to thread an ``account_id`` argument through. It's a plain ``contextvar``: each
request runs in its own context, so values never leak between requests, and code with no
request in flight (CLI, tests, autopilot) simply sees ``None`` → the default workspace.
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

_account: ContextVar[Optional[str]] = ContextVar("adpilot_account", default=None)


def set_account(account_id: Optional[str]) -> None:
    _account.set(account_id or None)


def get_account() -> Optional[str]:
    try:
        return _account.get()
    except Exception:
        return None


def trust_xff() -> bool:
    """``ADPILOT_TRUST_XFF=1``: the app runs behind a proxy (other than Cloudflare) that
    appends the caller's address to ``X-Forwarded-For``. Off by default, because a
    client can put anything in that header when nothing in front of the app rewrites it."""
    import os

    return os.environ.get("ADPILOT_TRUST_XFF", "").strip().lower() in ("1", "true", "yes", "on")


def client_ip(headers, peer: Optional[str]) -> str:
    """The caller's IP for rate limits and logs.

    1. ``CF-Connecting-IP`` — set by Cloudflare's edge, which overwrites any value the
       client sent (production runs behind the Cloudflare Worker);
    2. with ``ADPILOT_TRUST_XFF=1`` only: the LAST ``X-Forwarded-For`` entry, the one the
       trusted proxy appended (earlier entries come from the client and are ignored);
    3. otherwise the socket peer.
    """
    cf = (headers.get("cf-connecting-ip") or "").strip()
    if cf:
        return cf[:64]
    if trust_xff():
        hops = [h.strip() for h in (headers.get("x-forwarded-for") or "").split(",") if h.strip()]
        if hops:
            return hops[-1][:64]
    return (peer or "").strip()[:64] or "unknown"
