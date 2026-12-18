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


def in_window(t: datetime, tz: Optional[str], offset_s: int = 0,
              days: Optional[tuple] = None, hours: Optional[tuple] = None) -> datetime:
    """``t`` if it falls inside the local posting window, else the next window
    opening (shifted by ``offset_s``: a destination's stagger).

    The window is ``WINDOW_START``-``WINDOW_END`` on every day unless ``hours`` (local
    ``(from, to)``) and ``days`` (weekdays, Monday = 0) narrow it to a network's best
    window (``best_times.py``); a day outside ``days`` is skipped."""
    z = _zone(tz)
    local = t.astimezone(z)
    shift = timedelta(seconds=max(0, int(offset_s)))
    sh, eh = hours or (WINDOW_START, WINDOW_END)
    allowed = set(days) if days else None
    day = local.date()
    for _ in range(9):                        # at most a week ahead: some weekday is allowed
        if allowed is None or day.weekday() in allowed:
            start = datetime.combine(day, dtime(sh), tzinfo=z) + shift
            end = datetime.combine(day, dtime(eh), tzinfo=z)
            if day != local.date() or local < start:
                return start.astimezone(timezone.utc)
            if local < end:
                return t.astimezone(timezone.utc)
        day = day + timedelta(days=1)
    return t.astimezone(timezone.utc)


def next_free(after: datetime, busy: Iterable[datetime], tz: Optional[str],
              spacing_s: int = SPACING_S, offset_s: int = 0, window: Optional[tuple] = None) -> datetime:
    """The earliest in-window time >= ``after`` that is at least ``spacing_s`` away
    from every time in ``busy`` (a new day starts at the window opening + ``offset_s``).
    ``window`` = ``(days, from_hour, to_hour)`` narrows the window to a network's best one."""
    taken = sorted(b.astimezone(timezone.utc) for b in busy)
    gap = timedelta(seconds=spacing_s)
    days, hours = (window[0], (window[1], window[2])) if window else (None, None)
    t = in_window(after, tz, offset_s, days, hours)
    for _ in range(10000):                    # bounded: each step moves strictly forward
        clash = next((b for b in taken if abs((b - t).total_seconds()) < spacing_s), None)
        if clash is None:
            return t
        t = in_window(clash + gap, tz, offset_s, days, hours)
    return t


def plan(counts: list[tuple[str, int]], busy: dict, tz: Optional[str], *,
         now: Optional[datetime] = None, spacing_s: int = SPACING_S,
         stagger_s: int = STAGGER_S, windows: Optional[dict] = None) -> dict:
    """Times for ``counts`` = ``[(destination_id, n_posts), ...]``.

    ``busy`` maps a destination id to the times already taken on it. ``windows`` maps a
    destination id to its network's best window ``(days, from_hour, to_hour)``
    (``best_times.plan_windows``): that destination's posts then land inside it, on
    the audience's clock; destinations without one keep the general window. Returns
    ``{destination_id: [aware UTC datetime, ...]}`` (n per destination, ascending)."""
    base = first_slot(now)
    out: dict = {}
    for k, (dest, n) in enumerate(counts):
        taken = list(busy.get(dest) or [])
        off = (stagger_s * k) % max(1, spacing_s)      # stays inside one spacing interval
        t = base + timedelta(seconds=off)
        times = []
        win = (windows or {}).get(dest)
        for _ in range(max(0, int(n))):
            t = next_free(t, taken, tz, spacing_s, off, win)
            times.append(t)
            taken.append(t)
            t = t + timedelta(seconds=spacing_s)
        out[dest] = times
    return out
