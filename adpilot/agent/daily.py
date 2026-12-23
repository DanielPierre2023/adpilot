"""The Agent's daily card on the Dashboard (phase 4): "today I would do this".

Steps are deterministic and free, read from cached data only (never a network call):
the first-run guide, the radar's last scan, the calendar, the scorecard and the credit
balance, in that priority, capped at three. On plans with ``agent_daily`` (Business and
up) the council adds a two-sentence note in the brand's language, written once per brand
per day on the fast model (``costs.DAILY_CAPS``) and cached in the store; a failed note
keeps the steps. Done ticks, the dismissal and the refresh count live in the day's record,
so nothing new is kept in the browser.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from .. import entitlements as ent
from .. import specialists
from ..llm_tasks import clean, fence
from .costs import DAILY_CAPS, DAILY_REFRESHES_PER_DAY, estimate_tokens

_log = logging.getLogger("adpilot.agent.daily")

COLL = "agent_daily"
MAX_STEPS = 3
RADAR_STALE_DAYS = 14
WEEK_DAYS = 7
CREDITS_LOW_SHARE = 0.10
LIMIT_CODE = "agent_daily_limit"

# code -> (the view that does it, the panel skill the "Ask" button chooses, or None)
STEPS: dict[str, tuple[str, Optional[str]]] = {
    "kit": ("brandkit", None),
    "campaign": ("studio", "copy"),
    "connect": ("settings", None),
    "radar_scan": ("ip-radar", "competitors"),
    "radar_stale": ("ip-radar", "competitors"),
    "schedule_empty": ("calendar", "market"),
    "score_weak": ("engage", "analysis"),
    "score_cadence": ("engage", "analysis"),
    "credits_low": ("billing", None),
}
OPS = ("refresh", "done", "undo", "dismiss")


class DailyLimit(Exception):
    """The brand's card was refreshed ``DAILY_REFRESHES_PER_DAY`` times today."""


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    note: str = Field(min_length=1, max_length=400)


def _store():
    from ..store import get_store

    return get_store()


def _acct(aid: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(aid)


def _rid(brand: str, day: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.:-]", "_", f"{brand}:{day}")[:160]


def today_key(now: Optional[float] = None) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(now if now is not None else time.time()))


def _step(code: str, **args) -> dict:
    view, skill = STEPS[code]
    return {"code": code, "view": view, "skill": skill, "args": args}


# --------------------------------------------------------------------------- #
# the signals (each one fails on its own: a broken reader never blanks the card)
# --------------------------------------------------------------------------- #
def _first_run(aid: str, brand_obj) -> list[dict]:
    out = []
    try:
        if not list(getattr(brand_obj, "colors", None) or []) or not getattr(brand_obj, "logo_url", None):
            out.append(_step("kit"))
    except Exception:
        pass
    slug = str(getattr(brand_obj, "slug", "") or "")
    try:
        if not _store().list_campaigns(slug, account_id=aid):
            out.append(_step("campaign"))
    except Exception:
        pass
    try:
        from ..publish import connections
        live = [c for c in connections.for_brand(slug, aid) if (connections.public(c) or {}).get("connected")]
        if not live:
            out.append(_step("connect"))
    except Exception:
        pass
    return out


def _radar(aid: str, slug: str, now: float) -> list[dict]:
    try:
        from ..radar import service
        sc = service.last_scan(aid, slug)
    except Exception:
        return []
    if not sc:
        return [_step("radar_scan")]
    try:
        age = (now - float(sc.get("scanned_at") or 0)) / 86400
    except (TypeError, ValueError):
        return []
    return [_step("radar_stale", days=int(age))] if age > RADAR_STALE_DAYS else []


def _calendar(aid: str, slug: str, now: float) -> list[dict]:
    try:
        from ..publish import scheduler
        start = datetime.fromtimestamp(now, tz=timezone.utc)
        rows = scheduler.list_posts(slug, account_id=aid, limit=50, start=start.isoformat(),
                                    end=(start + timedelta(days=WEEK_DAYS)).isoformat())
        queued = [p for p in rows if p.get("status") in scheduler.QUEUED]
    except Exception:
        return []
    return [] if queued else [_step("schedule_empty", days=WEEK_DAYS)]


def _scorecard(aid: str, slug: str) -> list[dict]:
    try:
        from ..score import scorecard
        from .context import scorecard_rows
        rows = scorecard_rows(aid, slug)
        if not rows:
            return []
        card = scorecard.score_card(rows)
    except Exception:
        return []
    out: list[dict] = []
    weakest, worst = None, 1.0
    for r in card.get("networks") or []:
        if not isinstance(r, dict) or not r.get("scored", True) or r.get("rate") is None:
            continue
        avg = float((r.get("bench") or {}).get("avg") or 0)
        if avg > 0 and float(r["rate"]) < avg and float(r["rate"]) / avg < worst:
            weakest, worst = r, float(r["rate"]) / avg
    if weakest is not None:
        out.append(_step("score_weak", platform=str(weakest.get("platform") or ""), rate=weakest.get("rate"),
                         avg=(weakest.get("bench") or {}).get("avg")))
    for r in card.get("networks") or []:
        if not isinstance(r, dict) or r.get("posts_per_week") is None:
            continue
        cad = list(r.get("cadence") or [])
        if cad and float(r["posts_per_week"]) < float(cad[0]):
            out.append(_step("score_cadence", platform=str(r.get("platform") or ""), ppw=r["posts_per_week"],
                             want=cad[0]))
            break
    return out


def _credits(aid: str, plan: str) -> list[dict]:
    try:
        if plan == "free":
            return []
        c = ent.snapshot(aid)["credits"]
        allowance, remaining = c.get("allowance"), c.get("remaining")
        if c.get("unlimited") or not allowance or remaining is None:
            return []
        if float(remaining) < float(allowance) * CREDITS_LOW_SHARE:
            return [_step("credits_low", left=int(remaining))]
    except Exception:
        return []
    return []


def signals(aid: str, brand_obj, *, plan: str, now: Optional[float] = None) -> list[dict]:
    """At most ``MAX_STEPS`` steps, in priority: first-run, radar, calendar, scorecard, credits."""
    now = time.time() if now is None else now
    slug = str(getattr(brand_obj, "slug", "") or "")
    steps = (_first_run(aid, brand_obj) + _radar(aid, slug, now) + _calendar(aid, slug, now)
             + _scorecard(aid, slug) + _credits(aid, plan))
    return steps[:MAX_STEPS]


# --------------------------------------------------------------------------- #
# the council's note (Business and up; a house cost on the fast model)
# --------------------------------------------------------------------------- #
NOTE_TASK = ("Today's card on the Dashboard lists the steps below for this brand. Write the note that goes "
             "above them: two short sentences, in the brand's language, on why these steps today, from the "
             "facts only (no figures the facts do not state, no vendor or model names). "
             "Reply with JSON only: {\"note\": \"...\"}.")


def _facts(aid: str, brand_obj, steps: list[dict]) -> str:
    from .context import Context, build

    ctx = Context(view="dashboard", brand=str(getattr(brand_obj, "slug", "") or ""))
    listing = "\n".join(f"- {s['code']}" + (" " + ", ".join(f"{k}={v}" for k, v in (s.get("args") or {}).items())
                                            if s.get("args") else "") for s in steps)
    head = fence("STEPS", listing, 600)
    budget = DAILY_CAPS["prompt"] - estimate_tokens(head) - estimate_tokens(NOTE_TASK) - 16
    return head + "\n\n" + build(ctx, aid, brand_obj, cap_tokens=max(200, budget))


def write_note(router, aid: str, brand_obj, steps: list[dict]) -> str:
    """The note, or "" when the model does not answer (the card keeps its steps)."""
    if router is None or not steps:
        return ""
    from .engine import ask

    language = str((getattr(brand_obj, "languages", None) or ["en"])[0] or "en")
    system = specialists.council("strategy", "social", language=language, task=NOTE_TASK)
    got = ask(router, system, _facts(aid, brand_obj, steps), Note, max_tokens=DAILY_CAPS["out"], fast=True)
    return clean(got.note, 400).strip() if got is not None else ""


# --------------------------------------------------------------------------- #
# the day's record
# --------------------------------------------------------------------------- #
def get(aid: Optional[str], brand: str, day: Optional[str] = None) -> Optional[dict]:
    return _store().get_record(COLL, _rid(brand, day or today_key()), _acct(aid))


def _put(aid: Optional[str], rec: dict) -> dict:
    return _store().put_record(COLL, _rid(rec["brand"], rec["date"]), rec, _acct(aid))


def today(aid: str, brand_obj, *, plan: str, router=None, refresh: bool = False,
          now: Optional[float] = None) -> dict:
    """The brand's card for today: read from the store, or built on the first read.
    ``refresh`` rebuilds it (at most ``DAILY_REFRESHES_PER_DAY`` a day; ``DailyLimit``)."""
    now = time.time() if now is None else now
    slug = str(getattr(brand_obj, "slug", "") or "")
    day = today_key(now)
    rec = get(aid, slug, day)
    if rec and not refresh:
        return _recheck(aid, brand_obj, rec, plan=plan, router=router, now=now)
    refreshes = int((rec or {}).get("refreshes") or 0)
    if refresh:
        if refreshes >= DAILY_REFRESHES_PER_DAY:
            raise DailyLimit(f"the card was refreshed {DAILY_REFRESHES_PER_DAY} times today")
        refreshes += 1
    noted = bool(ent.feature(plan, "agent_daily"))
    steps = signals(aid, brand_obj, plan=plan, now=now)
    note = ""
    if noted and steps:
        try:
            note = write_note(router, aid, brand_obj, steps)
        except Exception as e:                      # never without the steps
            _log.warning("daily note failed: %s", type(e).__name__)
            note = ""
    codes = {s["code"] for s in steps}
    done = [c for c in ((rec or {}).get("done") or []) if c in codes]
    out = {"brand": slug, "date": day, "built_at": now, "steps": steps, "note": note, "noted": noted,
           "refreshes": refreshes, "done": done, "dismissed": False}
    return _put(aid, out)


def _recheck(aid: str, brand_obj, rec: dict, *, plan: str, router, now: float) -> dict:
    """A read of today's card re-reads the signals, which are free: a step whose cause
    is gone (the account connected a network, a scan ran, a post was scheduled) leaves
    the card at once instead of at the next refresh or tomorrow. When the step set
    changed, the note is rewritten where the plan has it (the router permitting), or
    dropped rather than left describing steps that are no longer there."""
    steps = signals(aid, brand_obj, plan=plan, now=now)
    old = [s["code"] for s in rec.get("steps") or []]
    if [s["code"] for s in steps] == old:
        return rec
    noted = bool(ent.feature(plan, "agent_daily"))
    note = ""
    if noted and steps and router is not None:
        try:
            note = write_note(router, aid, brand_obj, steps)
        except Exception as e:
            _log.warning("daily note failed: %s", type(e).__name__)
            note = ""
    codes = {s["code"] for s in steps}
    rec = dict(rec)
    rec.update({"steps": steps, "note": note, "noted": noted, "built_at": now,
                "done": [c for c in (rec.get("done") or []) if c in codes]})
    return _put(aid, rec)


def mark(aid: str, brand: str, code: str, done: bool, *, now: Optional[float] = None) -> Optional[dict]:
    rec = get(aid, brand, today_key(now))
    if not rec:
        return None
    codes = {s["code"] for s in rec.get("steps") or []}
    if code not in codes:
        raise ValueError("unknown step")
    cur = [c for c in (rec.get("done") or []) if c in codes and c != code]
    if done:
        cur.append(code)
    rec["done"] = cur
    return _put(aid, rec)


def dismiss(aid: str, brand: str, *, now: Optional[float] = None) -> Optional[dict]:
    rec = get(aid, brand, today_key(now))
    if not rec:
        return None
    rec["dismissed"] = True
    return _put(aid, rec)


def public(rec: dict, plan: Optional[str] = None) -> dict:
    """The tenant-facing shape: no store bookkeeping, plus what the card may still do.
    ``noted`` follows the plan as it is now, not as it was when the card was built, so an
    account that upgrades during the day sees the refresh button at once."""
    keep = ("brand", "date", "built_at", "steps", "note", "noted", "done", "dismissed")
    out: dict[str, Any] = {k: rec.get(k) for k in keep}
    if plan:
        out["noted"] = bool(ent.feature(plan, "agent_daily"))
    out["refresh_left"] = max(0, DAILY_REFRESHES_PER_DAY - int(rec.get("refreshes") or 0))
    return out


__all__ = ["COLL", "STEPS", "OPS", "LIMIT_CODE", "MAX_STEPS", "DailyLimit", "Note", "signals", "write_note",
           "today", "today_key", "get", "mark", "dismiss", "public"]
