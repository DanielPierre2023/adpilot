"""Shared test fixtures: keep module-level caches from leaking across tests.

Each test points ADPILOT_DATA_DIR at its own tmp dir, but several modules cache
records in-process with a short TTL (users, accounts, connections). Without a
reset, a test that creates users can make a later test see a non-empty store
(e.g. the app stops being "bootstrap-open" and starts requiring auth). This
autouse fixture clears those caches around every test, so order never matters.
"""
import importlib
import os

import pytest

# Metrics are flushed explicitly in tests (no background writer racing tmp stores).
os.environ.setdefault("ADPILOT_METRICS_FLUSH", "0")

_CACHED = [
    ("adpilot.users", "invalidate"),
    ("adpilot.accounts", "invalidate"),
    ("adpilot.publish.connections", "invalidate"),
    ("adpilot.ratelimit", "reset"),     # one test's sign-ups must not exhaust another's budget
    ("adpilot.auth", "_reset_session_cache"),
]


def _reset_caches():
    for mod, fn in _CACHED:
        try:
            getattr(importlib.import_module(mod), fn)()
        except Exception:
            pass


@pytest.fixture(autouse=True)
def _isolate_caches():
    _reset_caches()
    yield
    _reset_caches()
