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
