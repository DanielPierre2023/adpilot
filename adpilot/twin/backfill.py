"""One private, unmetered photo on an idle, authenticated cron tick."""
from __future__ import annotations

import logging
import os
import time

from . import framing

_log = logging.getLogger(__name__)
_next_check = 0.0  # Per-process optimization only. Convex owns the lease and cursor.


def _store():
    from ..store import get_store
    from ..store.convex_store import ConvexStore

    store = get_store()
    return store if isinstance(store, ConvexStore) else None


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
