"""Rate limiting and login throttling, shared across container instances.

Two backends, chosen by ``ADPILOT_RATELIMIT_BACKEND`` (``store`` | ``memory``):

* ``store`` (the default in production): counters live in the data store
  (collection ``ratelimit`` / ``auth_throttle`` under the platform account), so a
  limit holds across every container instance and survives a scale-to-zero. Keys
  are SHA-256 hashed — no email or IP address is written to the store.
* ``memory`` (the default in development and tests): an in-process sliding window.

Both fail OPEN: an internal error never blocks real traffic (it is logged).

``allow(key, limit, window=60)`` — a fixed-window counter (store) / sliding window
(memory). True while the caller is within ``limit`` hits per ``window`` seconds.

Login throttling (:func:`login_wait`, :func:`login_failed`, :func:`login_succeeded`)
is built so that nobody can lock a known user out:

* Failures are counted per **(email, client IP)** pair. After ``FREE_FAILURES`` wrong
  passwords from one address, that address must wait 2, 4, 8 … seconds (capped at
  15 minutes) between attempts on that email. The real user, signing in from their
  own address, is unaffected by an attacker elsewhere.
* Failures are also counted per **IP** (all emails): past ``IP_FREE_FAILURES`` in an
  hour the address is slowed the same way (credential stuffing from one host).
* A **distributed** attack on one email (many IPs) is detected per email and
  logged / counted as a metric, but never blocks the account.
* A successful sign-in clears that pair's failures. Counters decay after an hour.
"""
from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from typing import Optional

_log = logging.getLogger("adpilot.ratelimit")

_WINDOW = 60.0
_lock = threading.Lock()
_hits: dict[str, list[float]] = {}
_mem_counters: dict[tuple[str, str], dict] = {}

RL_COLLECTION = "ratelimit"
THROTTLE_COLLECTION = "auth_throttle"

FREE_FAILURES = 3            # per (email, ip) before delays start
MAX_DELAY_S = 15 * 60
IP_FREE_FAILURES = 30        # per ip (all emails) per hour before delays start
IP_MAX_DELAY_S = 60 * 60
EMAIL_ALERT_FAILURES = 50    # per email (all ips) per hour → security warning
DECAY_S = 3600


def reset() -> None:
    """Clear in-process state (tests)."""
    with _lock:
        _hits.clear()
        _mem_counters.clear()


def backend() -> str:
    v = (os.environ.get("ADPILOT_RATELIMIT_BACKEND") or "").strip().lower()
    if v in ("store", "memory"):
        return v
    try:
        from .auth import is_production

        return "store" if is_production() else "memory"
    except Exception:
        return "memory"


def _h(key: str) -> str:
    return hashlib.sha256(("adpilot-rl:" + key).encode("utf-8")).hexdigest()[:40]


# --------------------------------------------------------------------------- #
# counters: memory or store
# --------------------------------------------------------------------------- #
def _store():
    from .store import get_store

    return get_store()


def _get(coll: str, rid: str) -> dict:
    if backend() == "memory":
        with _lock:
            return dict(_mem_counters.get((coll, rid), {}))
    from .store.records import PLATFORM

    return _store().get_counters(coll, rid, PLATFORM) or {}


def _set(coll: str, rid: str, field: str, value: float) -> None:
    if backend() == "memory":
        with _lock:
            _mem_counters.setdefault((coll, rid), {})[field] = value
        return
    from .store.records import PLATFORM

    _store().set_counter(coll, rid, field, value, PLATFORM)


def _add(coll: str, rid: str, field: str, delta: float) -> float:
    if backend() == "memory":
        with _lock:
            d = _mem_counters.setdefault((coll, rid), {})
            d[field] = d.get(field, 0) + delta
            return d[field]
    from .store.records import PLATFORM

    return float(_store().add_counter(coll, rid, field, delta, PLATFORM))


# --------------------------------------------------------------------------- #
# generic limiter
# --------------------------------------------------------------------------- #
def _allow_memory(key: str, limit: int, window: float) -> bool:
    now = time.time()
    with _lock:
        arr = [t for t in _hits.get(key, ()) if now - t < window]
        arr.append(now)
        _hits[key] = arr
        if len(_hits) > 20000:                      # opportunistic cleanup
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > window]:
                _hits.pop(k, None)
        return len(arr) <= limit


def _allow_store(key: str, limit: int, window: float) -> bool:
    """Fixed window. Each key uses three rotating counter rows (bounded storage);
    a row is re-armed when its window index changes. A reset racing an increment
    at a window boundary can lose a hit or two — acceptable for a rate limit."""
    idx = int(time.time() // max(1.0, window))
    rid = f"{_h(key)}.{idx % 3}"
    cur = _get(RL_COLLECTION, rid)
    if int(cur.get("w", -1)) != idx:
        _set(RL_COLLECTION, rid, "n", 0)
        _set(RL_COLLECTION, rid, "w", idx)
    n = _add(RL_COLLECTION, rid, "n", 1)
    return n <= limit


def allow(key: str, limit: int, window: float = _WINDOW) -> bool:
    """Record a hit for `key`; return True if still within `limit` per `window`
    seconds, False if the limit is exceeded. Fails open."""
    try:
        if backend() == "store":
            return _allow_store(key, limit, window)
        return _allow_memory(key, limit, window)
    except Exception as e:
        _log.warning("rate limiter unavailable (%s); allowing", type(e).__name__)
        try:
            return _allow_memory(key, limit, window)
        except Exception:
            return True


# --------------------------------------------------------------------------- #
# login throttling
# --------------------------------------------------------------------------- #
def _norm_email(email: str) -> str:
    return (email or "").strip().lower()


def _state(rid: str) -> tuple[int, float]:
    c = _get(THROTTLE_COLLECTION, rid)
    n, last = int(c.get("n", 0) or 0), float(c.get("last", 0) or 0)
    if n and time.time() - last > DECAY_S:
        return 0, last
    return n, last


def _delay(n: int, free: int, cap: int) -> int:
    if n < free:
        return 0
    return int(min(2 ** (n - free + 1), cap))


def login_wait(email: str, ip: str) -> int:
    """Seconds the caller must wait before another sign-in attempt on ``email``
    from ``ip`` (0 = go ahead). Fails open."""
    try:
        now = time.time()
        waits = []
        n, last = _state(_h(f"pair:{_norm_email(email)}|{ip}"))
        d = _delay(n, FREE_FAILURES, MAX_DELAY_S)
        if d:
            waits.append(last + d - now)
        n, last = _state(_h(f"ip:{ip}"))
        d = _delay(n, IP_FREE_FAILURES, IP_MAX_DELAY_S)
        if d:
            waits.append(last + d - now)
        w = max(waits) if waits else 0
        return int(w) + 1 if w > 0 else 0
    except Exception as e:
        _log.warning("login throttle unavailable (%s); allowing", type(e).__name__)
        return 0


def _bump(rid: str) -> int:
    n, _ = _state(rid)
    if n == 0:
        _set(THROTTLE_COLLECTION, rid, "n", 0)
    v = int(_add(THROTTLE_COLLECTION, rid, "n", 1))
    _set(THROTTLE_COLLECTION, rid, "last", time.time())
    return v


def login_failed(email: str, ip: str) -> None:
    try:
        e = _norm_email(email)
        _bump(_h(f"pair:{e}|{ip}"))
        _bump(_h(f"ip:{ip}"))
        n = _bump(_h(f"email:{e}"))
        if n == EMAIL_ALERT_FAILURES or (n > EMAIL_ALERT_FAILURES and n % 50 == 0):
            _log.warning("many failed sign-ins for one account from several addresses (%s in the last hour)", n)
            try:
                from .observability import metrics

                metrics.incr("auth_distributed_attack")
            except Exception:
                pass
    except Exception as e:
        _log.warning("login throttle write failed (%s)", type(e).__name__)


def login_succeeded(email: str, ip: str) -> None:
    try:
        _set(THROTTLE_COLLECTION, _h(f"pair:{_norm_email(email)}|{ip}"), "n", 0)
    except Exception as e:
        _log.warning("login throttle reset failed (%s)", type(e).__name__)
