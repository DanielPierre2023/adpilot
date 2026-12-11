"""Local commercial calendar per market: public and gifting holidays that matter for
advertising (Valentine's, Mother's Day, Easter, national days, Black Friday, Christmas
...). Easter is computed (Western: Gregorian computus; Orthodox: Julian computus
shifted to the Gregorian calendar) for GR, CY, RO and BG. A planning aid: dates of
movable observances follow the common national rule and should be checked locally.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

ORTHODOX = {"GR", "CY", "RO", "BG"}
_ALL = None   # marker: every market

_FIXED: list[tuple[int, int, str, Optional[set]]] = [
    (1, 1, "New Year's Day", _ALL),
    (1, 6, "Epiphany / Three Kings", {"ES", "IT", "AT", "PL", "GR", "CY", "HR", "SK", "SE", "FI"}),
    (2, 14, "Valentine's Day", _ALL),
    (3, 1, "Mărțișor (spring tokens)", {"RO"}),
    (3, 8, "International Women's Day", {"RO", "BG", "IT", "PL", "HU", "LT", "LV", "HR", "SK", "CZ", "SI"}),
    (3, 17, "St Patrick's Day", {"IE"}),
    (5, 26, "Mother's Day", {"PL"}),
    (10, 31, "Halloween", {"GB", "IE"}),
    (12, 5, "Sinterklaas (gift evening)", {"NL"}),
    (12, 6, "St Nicholas Day", {"BE", "DE", "AT", "CZ", "SK", "PL", "HU", "LU", "RO"}),
    (12, 24, "Christmas Eve (gift giving)", {"DE", "AT", "CH", "DK", "SE", "NO", "FI", "CZ", "SK", "PL", "HU", "EE",
                                             "LV", "LT", "IS", "HR", "SI"}),
    (12, 25, "Christmas Day", _ALL),
    (12, 26, "Boxing Day / St Stephen's Day", {"GB", "IE"}),
    (12, 31, "New Year's Eve", _ALL),
]
_NATIONAL = {
    "AT": (10, 26), "BE": (7, 21), "BG": (3, 3), "HR": (5, 30), "CY": (10, 1), "CZ": (10, 28), "DK": (6, 5),
    "EE": (2, 24), "FI": (12, 6), "FR": (7, 14), "DE": (10, 3), "GR": (3, 25), "HU": (8, 20), "IT": (6, 2),
    "LV": (11, 18), "LT": (2, 16), "LU": (6, 23), "MT": (9, 21), "NL": (4, 27), "PL": (11, 11), "PT": (6, 10),
    "RO": (12, 1), "SI": (6, 25), "ES": (10, 12), "SE": (6, 6), "CH": (8, 1), "NO": (5, 17), "IS": (6, 17),
}
_NATIONAL_NAME = {"NL": "King's Day", "IE": "St Patrick's Day"}

_MOTHERS_2ND_SUN_MAY = {"DE", "AT", "IT", "NL", "BE", "DK", "FI", "GR", "HR", "CY", "CZ", "SK", "EE", "LV", "MT",
                        "CH", "IS"}
_MOTHERS_1ST_SUN_MAY = {"RO", "ES", "PT", "LT", "HU"}


def easter_western(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    lx = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * lx) // 451
    month = (h + lx - 7 * m + 114) // 31
    day = (h + lx - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def easter_orthodox(year: int) -> date:
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    julian = date(year, month, day)
    return julian + timedelta(days=13)          # Julian -> Gregorian offset for 1900-2099


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th (1-based; -1 = last) ``weekday`` (Mon=0) of the month."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _mothers_day(market: str, year: int, easter: date) -> Optional[date]:
    if market in _MOTHERS_2ND_SUN_MAY:
        return _nth_weekday(year, 5, 6, 2)
    if market in _MOTHERS_1ST_SUN_MAY:
        return _nth_weekday(year, 5, 6, 1)
    if market in ("GB", "IE"):
        return easter - timedelta(days=21)      # Mothering Sunday (4th Sunday of Lent)
    if market == "FR":
        d = _nth_weekday(year, 5, 6, -1)
        return d + timedelta(days=7) if d == easter + timedelta(days=49) else d   # moved if Pentecost
    if market == "SE":
        return _nth_weekday(year, 5, 6, -1)
    if market == "NO":
        return _nth_weekday(year, 2, 6, 2)
    if market == "LU":
        return _nth_weekday(year, 6, 6, 2)
    return None


def for_year(market: str, year: int) -> list[dict]:
    m = (market or "").upper()
    out: list[dict] = []
    for mo, d, name, where in _FIXED:
        if where is None or m in where:
            out.append({"date": date(year, mo, d), "name": name, "kind": "fixed"})
    if m in _NATIONAL:
        mo, d = _NATIONAL[m]
        out.append({"date": date(year, mo, d), "name": _NATIONAL_NAME.get(m, "National Day"), "kind": "national"})
    easter = easter_orthodox(year) if m in ORTHODOX else easter_western(year)
    out.append({"date": easter, "name": "Easter" + (" (Orthodox)" if m in ORTHODOX else ""), "kind": "movable"})
    out.append({"date": easter + timedelta(days=1), "name": "Easter Monday", "kind": "movable"})
    md = _mothers_day(m, year, easter)
    if md:
        out.append({"date": md, "name": "Mother's Day", "kind": "movable"})
    if m in ("SE", "FI"):
        d = date(year, 6, 19)
        out.append({"date": d + timedelta(days=(4 - d.weekday()) % 7), "name": "Midsummer Eve", "kind": "movable"})
    thanksgiving = _nth_weekday(year, 11, 3, 4)
    out.append({"date": thanksgiving + timedelta(days=1), "name": "Black Friday", "kind": "commercial"})
    out.append({"date": thanksgiving + timedelta(days=4), "name": "Cyber Monday", "kind": "commercial"})
    out.sort(key=lambda h: h["date"])
    return out


def upcoming(market: str, *, start: Optional[date] = None, days: int = 120) -> list[dict]:
    start = start or date.today()
    end = start + timedelta(days=max(1, min(400, int(days))))
    rows = for_year(market, start.year) + (for_year(market, end.year) if end.year != start.year else [])
    return [{**h, "date": h["date"].isoformat()} for h in rows if start <= h["date"] <= end]
