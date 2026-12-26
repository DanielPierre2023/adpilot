"""One private photo per scheduled tick and read-only coverage verification."""
from __future__ import annotations

import logging
import os
import time

from . import framing

_log = logging.getLogger(__name__)
_next_check = 0.0  # Per-process optimization only. Convex owns the lease and cursor.
_COUNTS = ("current", "pending", "neutral", "blocked", "unverified")


def _store():
    from ..store import get_store
    from ..store.convex_store import ConvexStore

    store = get_store()
    return store if isinstance(store, ConvexStore) else None


def coverage() -> dict:
    """Scan saved bindings, not claim counts. No media or cursor leaves this function.

    Only the authenticated operator route requests this scan. Bound the total
    work even for large installations. A partial scan can never report success.
    """
    deadline = time.monotonic() + 5
    try:
        store = _store()
        if not store or not store.backend_key:
            return {"status": "unavailable"}
        cursor = None
        seen = set()
        counts = dict.fromkeys(_COUNTS, 0)
        with store._client as client:
            client.timeout = 1.5
            for _ in range(64):
                if time.monotonic() >= deadline:
                    break
                page = store._query("framing:coverage", {"cursor": cursor})
                for field in _COUNTS:
                    n = page[field]
                    if type(n) not in (int, float) or not 0 <= n <= 1_000_000 or int(n) != n:
                        raise ValueError("Invalid coverage count")
                    counts[field] += int(n)
                if page["neutral"] > page["current"]:
                    raise ValueError("Invalid neutral count")
                cursor = page["cursor"]
                if cursor is None:
                    if counts["blocked"]:
                        state = "blocked"
                    elif counts["pending"]:
                        state = "pending"
                    else:
                        state = "complete" if counts["current"] else "empty"
                    return {"status": state, **counts}
                if not isinstance(cursor, str) or not cursor or cursor in seen:
                    raise ValueError("Invalid coverage cursor")
                seen.add(cursor)
        return {"status": "partial"}
    except Exception as exc:
        _log.warning("Framing coverage unavailable (%s)", type(exc).__name__)
        return {"status": "unavailable"}


def schedule(background, result, started):
    """Run after the response. Reserve an occasional tick even on a busy queue."""
    busy = result.get("ran") or result.get("skipped")
    if not busy or int(started // 60) % 10 == 0:
        background.add_task(_after_jobs)


def _after_jobs():
    # Start a fresh bounded window after higher-priority job processing.
    # Concurrent workers still share a single Convex lease.
    run_idle(time.time() + 25)


def _read(store, image_id, deadline):
    # Only the configured internal blob service, no URLs from avatar records,
    # no redirects or legacy fallbacks, and no caching or temporary files.
    data = bytearray()
    headers = {"x-adpilot-key": store.backend_key}
    with store._client.stream("GET", store._site_url() + "/getImage", params={"id": image_id},
                              headers=headers, follow_redirects=False) as response:
        if response.status_code != 200:
            return None
        for chunk in response.iter_bytes(chunk_size=65536):
            if time.time() >= deadline or len(data) + len(chunk) > framing._MAX_BYTES:
                return None
            data.extend(chunk)
    return bytes(data) or None


def _tick(store, deadline):
    global _next_check
    claim = store._mutation("framing:claim") or {}
    wait = claim.get("wait") or 0
    if wait > 0:
        _next_check = time.monotonic() + min(wait, 86400)
    ticket = claim.get("ticket")
    if not ticket:
        return
    result = None
    # Reserve 3s for a model slot, 12s for inference and 3s to commit.
    cutoff = deadline - 18
    image_id = ticket["imageId"]
    if time.time() < cutoff:
        photo = _read(store, image_id, cutoff)
        if photo and time.time() < cutoff:
            candidate = framing.profile(image_id, photo)
            if framing.current(candidate, image_id):
                result = {"version": framing.VERSION, "imageId": image_id, "mode": candidate["mode"]}
    if time.time() < deadline - 2:
        store._mutation("framing:finish", {"ticket": ticket, "result": result})


def run_idle(deadline: float) -> None:
    """Best effort. An expired lease recovers even if the worker itself dies."""
    # The staging Worker uses production authentication against its own store.
    if (os.getenv("ADPILOT_ENV") != "production" or not os.getenv("ADPILOT_BACKEND_KEY", "").strip()
            or time.monotonic() < _next_check or time.time() > deadline - 22):
        return
    try:
        if not framing.available():
            return
        store = _store()
        if store and store.backend_key:
            # get_store() supplies a fresh ConvexStore. Bound every network
            # operation for this worker without changing normal user requests.
            with store._client as client:
                client.timeout = 1.5
                _tick(store, deadline)
    except Exception as exc:
        _log.warning("Framing backfill deferred (%s)", type(exc).__name__)
