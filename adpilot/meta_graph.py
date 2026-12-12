"""The one Meta Graph / Marketing API version AdPilot calls.

Every Meta URL (Page posting, Facebook Login, the Marketing API) is built from
:func:`graph_version`. Override with ``META_GRAPH_VERSION`` (``META_API_VERSION``
is still read as a legacy alias). Meta retires versions on a schedule; Marketing
API versions retire sooner than Graph API versions, so the warning below uses the
earlier of the two dates.

Sources (checked 2026-12-11): developers.facebook.com Graph API "Versions" page
and the Marketing API v25.0 / v27.0 changelogs. v27.0 was released 2026-11-04.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import date
from typing import Optional

DEFAULT_GRAPH_VERSION = "v27.0"

# version -> date after which Meta stops serving it (None = not announced yet)
GRAPH_API_SUNSET: dict[str, Optional[date]] = {
    "v20.0": date(2026, 9, 24),
    "v21.0": date(2027, 1, 21),
    "v22.0": date(2027, 5, 20),
    "v23.0": date(2027, 10, 8),
    "v24.0": date(2028, 2, 18),
    "v25.0": date(2028, 7, 29),
    "v26.0": None,
    "v27.0": None,
}
MARKETING_API_SUNSET: dict[str, Optional[date]] = {
    "v20.0": date(2025, 5, 6),
    "v21.0": date(2025, 9, 9),
    "v22.0": date(2026, 2, 19),
    "v23.0": date(2026, 6, 9),
    "v24.0": date(2026, 10, 6),
    "v25.0": date(2027, 2, 23),
    "v26.0": None,
    "v27.0": None,
}
WARN_DAYS = 90

_VERSION_RE = re.compile(r"^v\d{1,3}\.0$")
_log = logging.getLogger("adpilot.meta")


def graph_version() -> str:
    """The configured version, or the default when unset or malformed (the value is
    interpolated into URLs, so only ``vNN.0`` is accepted)."""
    raw = (os.environ.get("META_GRAPH_VERSION") or os.environ.get("META_API_VERSION") or "").strip()
    return raw if _VERSION_RE.match(raw) else DEFAULT_GRAPH_VERSION


def graph_base(version: Optional[str] = None) -> str:
    return f"https://graph.facebook.com/{version or graph_version()}"


def dialog_base(version: Optional[str] = None) -> str:
    return f"https://www.facebook.com/{version or graph_version()}"


def sunset(version: Optional[str] = None) -> Optional[date]:
    """The earliest announced retirement date for ``version`` (Graph or Marketing)."""
    v = version or graph_version()
    dates = [d for d in (GRAPH_API_SUNSET.get(v), MARKETING_API_SUNSET.get(v)) if d]
    return min(dates) if dates else None


def graph_version_warning(today: Optional[date] = None, version: Optional[str] = None) -> Optional[str]:
    """A message when the pinned version is retired or retires within WARN_DAYS."""
    v = version or graph_version()
    end = sunset(v)
    if end is None:
        return None
    today = today or date.today()
    days = (end - today).days
    if days < 0:
        return f"Meta API {v} was retired on {end.isoformat()}; set META_GRAPH_VERSION to a current version."
    if days <= WARN_DAYS:
        return f"Meta API {v} retires on {end.isoformat()} ({days} days); move META_GRAPH_VERSION to a newer version."
    return None


def log_version_warning() -> Optional[str]:
    msg = graph_version_warning()
    if msg:
        _log.warning(msg)
    return msg
