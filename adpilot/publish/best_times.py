"""Best posting windows per network, on the AUDIENCE's clock, and the maths that turns
them into a concrete next slot.

A window is a set of weekdays (Monday = 0) and a local hour range in the posting time
zone (the brand's saved zone, else the browser's). The figures are PRIORS from a
published 2026 engagement study (IQFluence, about 1M posts; the same dataset Northpost's
free planner ships), cross-checked against Sprout Social 2026 where the two agree on the
day. They are what to use until an account's own four weeks of results say otherwise;
``campaign_os/benchmarks.py`` carries the same caveat for the campaign planner.

Everything here is pure (no store, no clock unless ``now`` is omitted), so it is unit
tested directly; ``slots.plan`` takes the windows to space a batch inside them.
"""
from __future__ import annotations

from datetime import datetime, time as dtime, timedelta, timezone
from typing import Optional

from . import slots as _slots

CHECKED = "2026-12-18"
SOURCE = "IQFluence 2026 engagement study"

# network (the connection's platform key) -> days (Mon=0), local hours [from, to), why
WINDOWS: dict[str, dict] = {
    "meta": {"days": (1, 2, 3), "hours": (9, 11),
             "why": "Facebook Pages: Tuesday to Thursday, 9 to 11 am; midweek beats Monday and the weekend."},
    "instagram": {"days": (1, 2, 3), "hours": (11, 18),
                  "why": "Instagram feed: Tuesday to Thursday, 11 am to 6 pm. For Reels, post 30 to 60 minutes "
                         "before the audience peaks."},
    "tiktok": {"days": (1, 2, 3), "hours": (16, 20),
               "why": "TikTok: Tuesday to Thursday, 4 to 8 pm; Tuesday is the single strongest day."},
    "youtube": {"days": (2, 3), "hours": (15, 18),
                "why": "YouTube: Wednesday and Thursday, 3 to 6 pm; Friday runs earlier, weekends late morning."},
    "x": {"days": (1, 2), "hours": (9, 15),
          "why": "X: Tuesday and Wednesday, 9 am to 3 pm; weekdays generally."},
    "linkedin": {"days": (1, 2, 3), "hours": (9, 11),
                 "why": "LinkedIn: Tuesday to Thursday, 9 to 11 am; Tuesday 10 to 11 is tightest."},
    "pinterest": {"days": (0, 1, 2, 3, 4, 5, 6), "hours": (20, 23),
                  "why": "Pinterest: evenings across the week, peaking 8 to 11 pm."},
    "snapchat": {"days": (0, 1, 2, 3, 4), "hours": (20, 23),
                 "why": "Snapchat: weekday evenings 8 to 11 pm, plus a 7 to 9 am commute slot."},
    "threads": {"days": (1, 2, 3), "hours": (11, 18),
                "why": "Threads follows the Instagram feed: Tuesday to Thursday, 11 am to 6 pm."},
    "reddit": {"days": (0, 1, 2), "hours": (9, 12),
               "why": "Reddit: weekday mornings, when the day's threads are forming."},
}
_ALIASES = {"facebook": "meta", "google": "youtube"}


def window_for(network: str) -> Optional[dict]:
    """The window of a network (``days``, ``hours``, ``why``), or None when no study
    covers it (the general posting window of ``slots`` applies then)."""
    net = _ALIASES.get((network or "").lower(), (network or "").lower())
    return WINDOWS.get(net)


def describe(network: str) -> Optional[dict]:
    """The window as the API returns it: ``days`` (Mon=0 list), ``from``/``to`` (local
    hours), ``why`` and the source. None when the network has no window."""
    w = window_for(network)
    if not w:
        return None
    return {"days": list(w["days"]), "from": w["hours"][0], "to": w["hours"][1],
            "why": w["why"], "source": SOURCE, "checked": CHECKED}


def public_windows() -> dict:
    return {k: describe(k) for k in WINDOWS}


def next_window(network: str, tz: Optional[str], now: Optional[datetime] = None,
                lead_s: int = _slots.LEAD_S) -> Optional[dict]:
    """The window open right now (with at least ``lead_s`` left in it) or the next one
    to open: ``{"start", "end"}`` as aware UTC datetimes and ``"open"``. None when the
    network has no window."""
    w = window_for(network)
    if not w:
        return None
    z = _slots._zone(tz)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    local = now.astimezone(z)
    # The unrounded lead can fit while the actual quarter-hour slot lands at closing.
    earliest = (_slots.first_slot(now) if lead_s == _slots.LEAD_S
                else now + timedelta(seconds=lead_s))
    sh, eh = w["hours"]
    for ahead in range(0, 8):
        day = local.date() + timedelta(days=ahead)
        if day.weekday() not in w["days"]:
            continue
        start = datetime.combine(day, dtime(sh), tzinfo=z)
        end = datetime.combine(day, dtime(eh), tzinfo=z)
        if ahead == 0 and earliest >= end:
            continue                       # today's window is over (or about to be)
        return {"start": start.astimezone(timezone.utc), "end": end.astimezone(timezone.utc),
                "open": ahead == 0 and local >= start}
    return None


def best_slot(network: str, tz: Optional[str], now: Optional[datetime] = None) -> datetime:
    """The first time to post: inside the window that is open now (``now`` + the lead,
    rounded up to the quarter hour), else when the next window opens. Without a window
    for the network, the general first slot."""
    first = _slots.first_slot(now)
    w = next_window(network, tz, now)
    if not w:
        return first
    return first if w["open"] else max(first, w["start"])


def plan_windows(networks: dict) -> dict:
    """``{destination_id: network}`` -> the ``windows`` argument of ``slots.plan``
    (destinations whose network has no window are left out: the general window applies)."""
    out: dict = {}
    for dest, net in networks.items():
        w = window_for(net)
        if w:
            out[dest] = (tuple(w["days"]), w["hours"][0], w["hours"][1])
    return out
