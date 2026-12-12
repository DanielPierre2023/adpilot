"""Smart default times for "Publish all": the next free slots, spaced per destination.

The rule (also in ARCHITECTURE.md, section 8):

* **Window.** Posts go out between ``WINDOW_START`` (09:00) and ``WINDOW_END``
  (21:00) in the posting time zone. The audience's zone matters more than the
  operator's, so it is the brand's saved zone (the one last chosen for it in the
  publish sheet) when the brand has one, else the zone the request names (the
  studio sends the browser's), else UTC; the request's zone is never saved as the
  brand's. A slot that would fall outside the window moves to 09:00 the next day.
  The window is wall-clock time, so daylight-saving changes are handled.
* **Spacing.** At most one post per destination (a connected Page / account) per
  ``SPACING_S`` (2 hours). Posts already queued, held for approval, handed to
  Facebook or published on that destination count too, so a second batch never lands
  on top of the first.
* **Stagger.** Destination *k* (in the order given) starts ``STAGGER_S`` x *k*
  (15 minutes, modulo the spacing) after the first one, also at each day's window
  opening, so the networks don't all fire the same minute.
* **Lead time.** The first slot is at least ``LEAD_S`` (15 minutes) ahead, rounded up
  to the next quarter hour: long enough to Undo, and inside Facebook's native
  scheduling range (more than 10 minutes ahead).

Everything here is pure (no store, no clock unless ``now`` is omitted) so it is
unit-tested directly.
"""
from __future__ import annotations

from datetime import datetime, time as dtime, timedelta, timezone
from typing import Iterable, Optional

WINDOW_START = 9          # local hour, inclusive
WINDOW_END = 21           # local hour, exclusive (the last slot starts before 21:00)
SPACING_S = 2 * 3600
STAGGER_S = 15 * 60
LEAD_S = 15 * 60
QUARTER_S = 15 * 60


def _zone(tz: Optional[str]):
    from zoneinfo import ZoneInfo

    try:
        return ZoneInfo(tz or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def first_slot(now: Optional[datetime] = None) -> datetime:
    """``now`` + the lead time, rounded up to the next quarter hour (UTC, aware)."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    t = now + timedelta(seconds=LEAD_S)
    epoch = int(t.timestamp())
    up = -(-epoch // QUARTER_S) * QUARTER_S
    return datetime.fromtimestamp(up, timezone.utc)


def in_window(t: datetime, tz: Optional[str], offset_s: int = 0) -> datetime:
    """``t`` if it falls inside the local posting window, else the next window
    opening (shifted by ``offset_s``: a destination's stagger)."""
    z = _zone(tz)
    local = t.astimezone(z)
    shift = timedelta(seconds=max(0, int(offset_s)))
    start = datetime.combine(local.date(), dtime(WINDOW_START), tzinfo=z) + shift
    end = datetime.combine(local.date(), dtime(WINDOW_END), tzinfo=z)
    if local < start:
        return start.astimezone(timezone.utc)
    if local >= end:
        nxt = datetime.combine(local.date() + timedelta(days=1), dtime(WINDOW_START), tzinfo=z) + shift
        return nxt.astimezone(timezone.utc)
    return t.astimezone(timezone.utc)


def next_free(after: datetime, busy: Iterable[datetime], tz: Optional[str],
              spacing_s: int = SPACING_S, offset_s: int = 0) -> datetime:
    """The earliest in-window time >= ``after`` that is at least ``spacing_s`` away
    from every time in ``busy`` (a new day starts at the window opening + ``offset_s``)."""
    taken = sorted(b.astimezone(timezone.utc) for b in busy)
    gap = timedelta(seconds=spacing_s)
    t = in_window(after, tz, offset_s)
    for _ in range(10000):                    # bounded: each step moves strictly forward
        clash = next((b for b in taken if abs((b - t).total_seconds()) < spacing_s), None)
        if clash is None:
            return t
        t = in_window(clash + gap, tz, offset_s)
    return t


def plan(counts: list[tuple[str, int]], busy: dict, tz: Optional[str], *,
         now: Optional[datetime] = None, spacing_s: int = SPACING_S,
         stagger_s: int = STAGGER_S) -> dict:
    """Times for ``counts`` = ``[(destination_id, n_posts), ...]``.

    ``busy`` maps a destination id to the times already taken on it. Returns
    ``{destination_id: [aware UTC datetime, ...]}`` (n per destination, ascending)."""
    base = first_slot(now)
    out: dict = {}
    for k, (dest, n) in enumerate(counts):
        taken = list(busy.get(dest) or [])
        off = (stagger_s * k) % max(1, spacing_s)      # stays inside one spacing interval
        t = base + timedelta(seconds=off)
        times = []
        for _ in range(max(0, int(n))):
            t = next_free(t, taken, tz, spacing_s, off)
            times.append(t)
            taken.append(t)
            t = t + timedelta(seconds=spacing_s)
        out[dest] = times
    return out
