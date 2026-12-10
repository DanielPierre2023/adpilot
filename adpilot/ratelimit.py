"""A tiny in-process sliding-window rate limiter.

Used to blunt brute-force on login and signup spam. In-process: the window is
per worker process, so with several workers the effective limit is per-worker.
That's a deliberate, honest baseline — for a hard global limit put a shared store
(Redis) or an edge rule (Cloudflare) in front. It fails OPEN (never blocks real
traffic because of an internal error).
"""
from __future__ import annotations

import threading
import time

_WINDOW = 60.0
_lock = threading.Lock()
_hits: dict[str, list[float]] = {}


def reset() -> None:
    """Clear all rate-limit state (used by tests so one test's sign-ups don't
    exhaust another's budget)."""
    with _lock:
        _hits.clear()


def allow(key: str, limit: int, window: float = _WINDOW) -> bool:
    """Record a hit for `key`; return True if still within `limit` per `window`
    seconds, False if the limit is exceeded."""
    try:
        now = time.time()
        with _lock:
            arr = [t for t in _hits.get(key, ()) if now - t < window]
            arr.append(now)
            _hits[key] = arr
            if len(_hits) > 20000:                      # opportunistic cleanup
                for k in [k for k, v in _hits.items() if not v or now - v[-1] > window]:
                    _hits.pop(k, None)
            return len(arr) <= limit
    except Exception:
        return True                                     # fail open
