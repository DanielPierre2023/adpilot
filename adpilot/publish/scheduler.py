"""The post queue: scheduled and published posts, and the runner that sends them.

A post is a tenant-scoped record (collection ``posts``) under the account that
queued it. One post = one destination (a connection). Fields::

    id, accountId, group_id, brand, platform, connection_id, target, target_name,
    caption, link, media [{type, media_id|url, alt, width, height, duration, bytes}],
    format (post|carousel|reel|story), options (flat network settings),
    scheduled_for (UTC ISO-8601, tz-aware),
    timezone (IANA, for display), status, attempts, max_attempts, next_attempt_at,
    claims, lease_until, native, native_failed, remote_id, permalink, error,
    error_kind, result, created_at, posted_at, idempotency_key, publish_taken, pub_hold

Status machine::

    scheduled ─┬─(due)──────────────► publishing ──► posted
    pending ───┘                          │  ├────► scheduled_remote (Facebook holds it)
    retrying ◄── transient / rate ────────┤  ├────► processing (IG container; resumes)
                                          │  ├────► needs_reconnect (token revoked/expired)
                                          └──┴────► failed (permanent, or out of retries)

* **Claim.** A runner owns a post only if ``add_counter(post_claims, id, c<n>, 1)``
  returns 1, where ``n`` = the record's ``claims`` + 1 (one Convex mutation /
  file-locked write) — two overlapping runs never send the same post. A post stuck
  in ``publishing`` past its lease (the runner died mid-call) is NOT re-sent (the
  network may already have it): it becomes ``failed`` with ``interrupted`` so the
  user checks and retries.
* **Retries.** Transient and rate-limit errors retry with backoff 60 s x 2^(n-1)
  (capped at 1 h, at least any ``retry_after``) up to ``max_attempts`` (5); then the
  post is dead-lettered (``failed``, ``dead_letter``). Auth errors stop at
  ``needs_reconnect``. Instagram containers still processing are polled again a
  minute later without using an attempt. A container created before a failed
  attempt is kept (``ig_container``) so the retry re-checks it instead of posting
  twice; one reported EXPIRED or ERROR is dropped.
* **Times.** ``scheduled_for`` must be timezone-aware; it is stored in UTC. A
  time that cannot be parsed is never treated as due — the post fails instead.
* **Facebook native scheduling.** A Facebook post scheduled 12 minutes to 29 days
  ahead is handed to Facebook at once (``published=false`` +
  ``scheduled_publish_time``) and becomes ``scheduled_remote``. If the handoff is
  refused the post falls back to publish-at-due. A time in the past is never sent.
* **Quota.** A post is created holding one publish (``pub_hold``, reserved
  atomically by ``entitlements.hold_publishes`` when it is scheduled). Every attempt
  still consumes one publish from the post's OWN account
  (``entitlements.record_publish``, hard cap for every plan, BYO included); a
  failed attempt gives it back. The hold is given back when the post leaves the
  queue for good (live, handed to Facebook, failed, cancelled or deleted:
  ``save_post`` / ``delete_post``), once. A natively scheduled post keeps its
  publish; it is refunded if the post is cancelled before it goes live. A post whose
  hold is in a later billing period than the live balance (handed to Facebook a
  month early) counts there (``entitlements.consume_hold``) instead of drawing this
  period's balance.
* **Fairness.** ``process_due`` takes due posts round-robin per account, at most
  ``per_account`` each per run, and stops starting new posts after ``deadline``.

Posts stored by older versions as settings entries ``__post__<id>`` are moved into
records once per process.
"""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

_log = logging.getLogger("adpilot.publish.scheduler")

COLLECTION = "posts"
CLAIMS = "post_claims"
POST_PREFIX = "__post__"          # legacy settings-KV prefix (migration only)
QUEUED = ("pending", "scheduled", "retrying", "processing")
DONE = ("posted", "scheduled_remote")
HELD = "awaiting_approval"        # agency: waits for the client's sign-off (never due)
STATUSES = QUEUED + ("publishing",) + DONE + ("failed", "needs_reconnect", HELD, "canceled")
MAX_ATTEMPTS = 5
BACKOFF_BASE_S = 60.0
BACKOFF_MAX_S = 3600.0
PROCESSING_POLL_S = 60.0
LEASE_S = 10 * 60.0
PAST_GRACE_S = 120.0              # "now" from a slow client is still now
NATIVE_MIN_S = 12 * 60            # Facebook needs >= 10 min; keep a margin
NATIVE_MAX_S = 29 * 24 * 3600     # Facebook allows <= 30 days
_migrated: set = set()
_mig_lock = threading.Lock()


class ScheduleError(ValueError):
    """An invalid scheduled time (naive, unparseable, in the past, too far ahead)."""


def _store():
    from ..store import get_store

    return get_store()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).isoformat(timespec="seconds")


def _parse(sf) -> Optional[datetime]:
    """A stored time as aware UTC. Legacy naive values are read as UTC; anything
    unparseable is None (and is never treated as due)."""
    if not sf or not isinstance(sf, str):
        return None
    try:
        dt = datetime.fromisoformat(sf.strip().replace("Z", "+00:00"))
    except Exception:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def parse_schedule(value: Optional[str], *, now: Optional[datetime] = None,
                   max_days: int = 365) -> Optional[str]:
    """Validate a client ``scheduled_for``: ISO-8601 WITH an offset, not in the past
    (beyond a short grace), at most ``max_days`` ahead. Returns UTC ISO or None
    (= publish now). Raises :class:`ScheduleError`."""
    if value is None or str(value).strip() == "":
        return None
    s = str(value).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        raise ScheduleError("scheduled_for must be an ISO-8601 date-time like 2027-01-31T09:00:00+02:00")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ScheduleError("scheduled_for needs a timezone offset (e.g. +02:00 or Z)")
    now = now or _now()
    dt = dt.astimezone(timezone.utc)
    if dt < now - timedelta(seconds=PAST_GRACE_S):
        raise ScheduleError("that time is in the past")
    if dt > now + timedelta(days=max_days):
        raise ScheduleError(f"posts can be scheduled at most {max_days} days ahead")
    if dt <= now + timedelta(seconds=PAST_GRACE_S):
        return None                                    # effectively "now"
    return dt.isoformat(timespec="seconds")


def check_timezone(tz: Optional[str]) -> Optional[str]:
    if not tz:
        return None
    try:
        from zoneinfo import ZoneInfo

        ZoneInfo(str(tz))
    except Exception:
        raise ScheduleError("unknown timezone")
    return str(tz)


def _scope(account_id: Optional[str] = None) -> str:
    from .connections import scope

    return scope(account_id)


def _owner(rec: dict) -> str:
    return (rec.get("accountId") or "").strip().lower() or "default"


def migrate_legacy() -> int:
    """Move settings-KV posts into records (once per process). Returns how many."""
    s = _store()
    ident = (type(s).__name__, str(getattr(s, "root", "") or getattr(s, "url", "")))
    if ident in _migrated:
        return 0
    with _mig_lock:
        if ident in _migrated:
            return 0
        n = 0
        try:
            for k, v in (s.list_settings() or {}).items():
                if not (isinstance(k, str) and k.startswith(POST_PREFIX)):
                    continue
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                except Exception:
                    rec = None
                if isinstance(rec, dict) and rec.get("id"):
                    owner = _owner(rec)
                    if not s.get_record(COLLECTION, str(rec["id"]), owner):
                        s.put_record(COLLECTION, str(rec["id"]), rec, owner)
                        n += 1
                s.delete_setting(k)
        except Exception:
            return n
        _migrated.add(ident)
        return n


def _when(r: dict) -> str:
    return str(r.get("scheduled_for") or r.get("posted_at") or r.get("created_at") or "")


def list_posts(brand: Optional[str] = None, status: Optional[str] = None, *,
               account_id: Optional[str] = None, all_accounts: bool = False,
               limit: int = 500, start: Optional[str] = None, end: Optional[str] = None) -> list[dict]:
    """Posts newest first. ``start``/``end`` (ISO) bound the post's calendar time
    (scheduled_for, else posted_at, else created_at)."""
    migrate_legacy()
    where: dict = {}
    if brand:
        where["brand"] = brand
    if status:
        where["status"] = status
    try:
        if all_accounts:
            rows = _store().list_all_records(COLLECTION, where=where or None, limit=limit)
        else:
            rows = _store().list_records(COLLECTION, _scope(account_id), where=where or None, limit=limit)
    except Exception:
        rows = []
    lo, hi = _parse(start) if start else None, _parse(end) if end else None
    if lo or hi:
        keep = []
        for r in rows:
            t = _parse(_when(r))
            if t is None or (lo and t < lo) or (hi and t >= hi):
                continue
            keep.append(r)
        rows = keep
    return sorted(rows, key=_when, reverse=True)


def get_post(pid: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The post, if it belongs to the caller's account (else None)."""
    try:
        return _store().get_record(COLLECTION, pid, _scope(account_id))
    except Exception:
        return None


def _release_hold(rec: dict) -> None:
    from .. import entitlements as _ent

    _ent.release_hold(_owner(rec), str(rec.get("id") or ""), rec.get("pub_hold"))


def save_post(rec: dict) -> dict:
    """Store a post. A post leaving the queue for good (live, handed to Facebook,
    failed, cancelled) gives back the publish it held (``pub_hold``) in the same step."""
    rec = dict(rec)
    rec.setdefault("id", "p" + secrets.token_hex(10))
    rec.setdefault("created_at", _iso())
    if not rec.get("accountId"):
        rec["accountId"] = _scope()
    hold = rec.get("pub_hold")
    if hold and rec.get("status") not in HOLDING:
        rec["pub_hold"] = None
    clean = {k: v for k, v in rec.items() if not k.startswith("_")}
    out = _store().put_record(COLLECTION, str(rec["id"]), clean, _owner(rec))
    if hold and rec.get("status") not in HOLDING:
        _release_hold({**rec, "pub_hold": hold})
    return out


def delete_post(pid: str, account_id: Optional[str] = None) -> bool:
    """Delete a post; the publish it held is given back."""
    acct = _scope(account_id)
    try:
        rec = _store().get_record(COLLECTION, pid, acct)
        ok = bool(_store().delete_record(COLLECTION, pid, acct))
    except Exception:
        return False
    if ok and rec and rec.get("pub_hold"):
        _release_hold(rec)
    return ok


# Posts that will draw a publish when they go live and have not drawn one yet. A
# post in ``publishing`` has already drawn its publish (record_publish runs before
# the network call) and a ``scheduled_remote`` one keeps it, so neither counts here.
COMMITTED = QUEUED + (HELD,)
# Statuses in which a post keeps its publish hold (``pub_hold``). ``publishing`` keeps
# it too: a failed attempt that retries goes back to the queue still holding it.
HOLDING = COMMITTED + ("publishing",)


def committed_publishes(account_id: Optional[str] = None) -> int:
    """How many of the account's posts are queued or held but not yet published:
    the publishes they will consume are reserved against the plan's allowance
    (``entitlements.check_publish(..., committed=)``)."""
    n = 0
    for st in COMMITTED:
        try:
            rows = _store().list_records(COLLECTION, _scope(account_id), where={"status": st}, limit=1000)
        except Exception:
            rows = []
        n += len(rows)
    return n


def committed_by_window(account_id: Optional[str] = None) -> dict:
    """Queued or held posts per billing window they go live in:
    ``{window_key: {"n": posts, "unheld": posts without a publish hold}}``. A post
    created before holds existed is placed by its scheduled time."""
    from .. import entitlements as _ent

    rows: list = []
    for st in COMMITTED:
        try:
            rows += _store().list_records(COLLECTION, _scope(account_id), where={"status": st}, limit=1000)
        except Exception:
            pass
    loose = [r for r in rows if not (r.get("pub_hold") or {}).get("w")]
    keys = {id(r): w["key"] for r, w in zip(loose, _ent.publish_windows(
        _scope(account_id), [r.get("scheduled_for") for r in loose]))} if loose else {}
    out: dict = {}
    for r in rows:
        k = (r.get("pub_hold") or {}).get("w") or keys.get(id(r))
        slot = out.setdefault(k, {"n": 0, "unheld": 0})
        slot["n"] += 1
        if id(r) in keys:
            slot["unheld"] += 1
    return out


def rekey_holds(account_id: Optional[str] = None) -> int:
    """Move each post's publish hold to the billing window its go-live time falls in
    now (``entitlements.rekey_holds`` calls this after the period's dates changed).

    Queued and held posts move their ``pub_hold``; a post already handed to Facebook
    (or live) whose publish was counted in a later window (``publish_taken.hold``)
    moves too, unless it goes live before the current window (an old period's post
    stays counted where it was). The hold keeps its token, so a cancel racing this
    still gives it back once. Returns how many moved."""
    from .. import entitlements as _ent

    acct = _scope(account_id)
    rows: list = []
    for st in HOLDING + DONE:
        try:
            rows += _store().list_records(COLLECTION, acct, where={"status": st}, limit=1000)
        except Exception as e:
            _log.warning("rekey: posts in %s could not be listed: %s", st, type(e).__name__)
    cands = []
    for r in rows:
        if r.get("status") in HOLDING:
            hold, field = r.get("pub_hold"), "pub_hold"
        else:
            taken = r.get("publish_taken")
            hold, field = (taken.get("hold") if isinstance(taken, dict) else None), "publish_taken"
        if isinstance(hold, dict) and hold.get("w") and _parse(r.get("scheduled_for")) is not None:
            cands.append((r, field, hold))
    if not cands:
        return 0
    cur_start = _ent.publish_window(acct)["start"]
    wins = _ent.publish_windows(acct, [r.get("scheduled_for") for r, _f, _h in cands])
    moved = 0
    for (r, field, hold), w in zip(cands, wins):
        if w["key"] == hold["w"]:
            continue
        if field == "publish_taken" and _parse(r.get("scheduled_for")) < cur_start:
            continue
        new_hold = {**hold, "w": w["key"]}
        val = new_hold if field == "pub_hold" else {**r["publish_taken"], "hold": new_hold}
        try:
            _ent.move_hold(acct, hold["w"], w["key"])
        except Exception as e:
            _log.warning("rekey: hold of post %s not moved: %s", r.get("id"), type(e).__name__)
            continue
        try:
            clean = {k: v for k, v in r.items() if k not in ("id", "accountId", "updatedAt")}
            _store().put_record(COLLECTION, str(r["id"]), {**clean, field: val}, _owner(r))
        except Exception as e:                    # put it back where the post says it is
            _log.warning("rekey: post %s not updated: %s", r.get("id"), type(e).__name__)
            try:
                _ent.move_hold(acct, w["key"], hold["w"])
            except Exception:
                pass
            continue
        moved += 1
    return moved


def post_id_for(account_id: str, idempotency_key: str, destination: str) -> str:
    """A deterministic id: the same request key + destination yields the same post."""
    h = hashlib.sha256(f"{account_id}|{idempotency_key}|{destination}".encode()).hexdigest()
    return "p" + h[:24]


def enqueue(brand: str, platform: str, caption: str, *, link: Optional[str] = None,
            image: Optional[str] = None, scheduled_for: Optional[str] = None,
            media: Optional[list] = None, fmt: str = "post", connection_id: Optional[str] = None,
            target: Optional[str] = None, target_name: Optional[str] = None,
            timezone_name: Optional[str] = None, group_id: Optional[str] = None,
            idempotency_key: Optional[str] = None, account_id: Optional[str] = None,
            created_by: Optional[str] = None, options: Optional[dict] = None,
            pub_hold: Optional[dict] = None, held: bool = False) -> dict:
    """Queue one post. ``scheduled_for`` must be timezone-aware (``ScheduleError``
    otherwise); ``None`` = publish now. With ``idempotency_key`` an existing post for
    the same key + destination is returned unchanged. ``options`` holds flat,
    network-specific settings (e.g. TikTok ``privacy_level``), already validated by
    ``publishers.clean_options``; they reach the connector as ``PostPayload.extra``.
    ``pub_hold`` is the post's share of an ``entitlements.hold_publishes`` grant: it
    is given back when the post leaves the queue without going live. A post returned
    unchanged for an idempotent repeat keeps its own hold (the caller gives the new
    one back). ``held=True`` creates it already ``awaiting_approval`` (agency: the
    client signs off first), so no runner ever sees it queued."""
    acct = _scope(account_id)
    sf = None
    if scheduled_for:
        dt = _parse(scheduled_for) if isinstance(scheduled_for, str) else None
        if dt is None or "T" not in str(scheduled_for):
            raise ScheduleError("scheduled_for must be an ISO-8601 date-time")
        try:
            aware = datetime.fromisoformat(str(scheduled_for).replace("Z", "+00:00")).tzinfo is not None
        except Exception:
            aware = False
        if not aware:
            raise ScheduleError("scheduled_for needs a timezone offset (e.g. +02:00 or Z)")
        sf = dt.isoformat(timespec="seconds")
    rec: dict = {
        "accountId": acct, "brand": brand, "platform": (platform or "").lower(), "caption": caption,
        "link": link, "image": image, "media": list(media or []), "format": fmt or "post",
        "connection_id": connection_id, "target": target, "target_name": target_name,
        "scheduled_for": sf, "timezone": timezone_name, "group_id": group_id,
        "status": HELD if held else ("scheduled" if sf else "pending"), "attempts": 0, "max_attempts": MAX_ATTEMPTS,
        "claims": 0, "next_attempt_at": 0, "created_by": created_by,
        "idempotency_key": idempotency_key, "pub_hold": pub_hold,
    }
    if options:
        rec["options"] = dict(options)
    if idempotency_key:
        rec["id"] = post_id_for(acct, idempotency_key, connection_id or rec["platform"])
        prev = get_post(rec["id"], acct)
        if prev:
            return prev
    return save_post(rec)


# --------------------------------------------------------------------------- #
# Due selection
# --------------------------------------------------------------------------- #
def native_enabled() -> bool:
    import os

    return os.environ.get("ADPILOT_FB_NATIVE_SCHEDULE", "1").strip().lower() not in ("0", "false", "no")


def wants_native(rec: dict, now: Optional[datetime] = None) -> bool:
    """True when this Facebook post should be handed to Facebook's own scheduler now."""
    if rec.get("platform") not in ("meta", "facebook") or rec.get("status") != "scheduled":
        return False
    if rec.get("native_failed") or not native_enabled():
        return False
    dt = _parse(rec.get("scheduled_for"))
    if dt is None:
        return False
    ahead = (dt - (now or _now())).total_seconds()
    return NATIVE_MIN_S <= ahead <= NATIVE_MAX_S


def is_due(rec: dict, now: Optional[datetime] = None) -> bool:
    now = now or _now()
    if rec.get("status") not in QUEUED:
        return False
    if float(rec.get("next_attempt_at") or 0) > now.timestamp():
        return False
    sf = rec.get("scheduled_for")
    if not sf:
        return True
    dt = _parse(sf)
    if dt is None:
        return True            # surfaced by process_due as an invalid-time failure, never sent
    return dt <= now or wants_native(rec, now)


def due_posts(now: Optional[datetime] = None) -> list[dict]:
    now = now or _now()
    rows: list[dict] = []
    for st in QUEUED:
        rows += list_posts(status=st, all_accounts=True, limit=1000)
    due = [r for r in rows if is_due(r, now)]
    due.sort(key=lambda r: (float(r.get("next_attempt_at") or 0), _when(r)))
    return due


def _stale(now: datetime) -> list[dict]:
    return [r for r in list_posts(status="publishing", all_accounts=True, limit=1000)
            if float(r.get("lease_until") or 0) < now.timestamp()]


def _round_robin(rows: list[dict], per_account: int) -> list[dict]:
    by: dict = {}
    for r in rows:
        by.setdefault(_owner(r), []).append(r)
    out, i = [], 0
    while True:
        added = False
        for acct in sorted(by):
            lst = by[acct]
            if i < len(lst) and i < per_account:
                out.append(lst[i])
                added = True
        if not added:
            return out
        i += 1


# --------------------------------------------------------------------------- #
# Running one post
# --------------------------------------------------------------------------- #
def _backoff(attempt: int, retry_after: float = 0.0) -> float:
    return max(float(retry_after or 0), min(BACKOFF_MAX_S, BACKOFF_BASE_S * (2 ** max(0, attempt - 1))))


def _claim(rec: dict) -> Optional[dict]:
    n = int(rec.get("claims") or 0) + 1
    try:
        v = _store().add_counter(CLAIMS, str(rec["id"]), f"c{n}", 1, _owner(rec))
    except Exception as e:
        _log.warning("post claim failed for %s: %s", rec.get("id"), type(e).__name__)
        return None
    if int(v) != 1:
        return None
    cur = get_post(str(rec["id"]), _owner(rec))
    if not cur or cur.get("status") not in QUEUED or int(cur.get("claims") or 0) >= n:
        return None
    return cur


def take_for_cancel(rec: dict) -> Optional[dict]:
    """Take a queued post away from the runner before cancelling it: the same claim
    ``process_post`` makes, so a runner that read the post at the same moment loses it
    (and one that already owns it wins here: None, the post is on its way). Returns
    the current record when the caller may delete it."""
    return _claim(rec)


def _finish(rec: dict, **changes) -> dict:
    return save_post({**rec, **changes, "lease_until": None})


def process_post(rec: dict, publisher: Optional[Callable[[dict], dict]] = None, *,
                 now: Optional[datetime] = None, poll_budget_s: Optional[float] = None) -> Optional[dict]:
    """Claim and send one post. Returns the updated record, or None when another
    runner owns it (or it is no longer queued)."""
    from .. import entitlements as _ent

    now = now or _now()
    if publisher is None:
        from .publishers import publish_post as publisher  # type: ignore[no-redef]
    cur = _claim(rec)
    if cur is None:
        return None
    acct = _owner(cur)
    pid = str(cur["id"])
    if cur.get("scheduled_for") and _parse(cur.get("scheduled_for")) is None:
        return _finish(cur, claims=int(cur.get("claims") or 0) + 1, status="failed", error_kind="permanent",
                       error="the scheduled time could not be read; edit the post and set a new time")
    native = wants_native(cur, now)
    polling = cur.get("status") == "processing"
    attempt = int(cur.get("attempts") or 0) + (0 if polling else 1)
    cur = save_post({**cur, "claims": int(cur.get("claims") or 0) + 1, "status": "publishing",
                     "attempts": attempt, "lease_until": now.timestamp() + LEASE_S})
    ref = f"post:{pid}:{cur['claims']}"
    hold = cur.get("pub_hold")
    in_window = False
    try:
        _ent.require_active(acct)
        if hold and _ent.hold_is_later(acct, hold, when=cur.get("scheduled_for")):
            # due in a later billing period (handed to Facebook early, or the renewal
            # has not reset the balance yet): it counts there, not against this period
            taken, in_window = _ent.consume_hold(acct, pid, hold), True
        else:
            taken = _ent.record_publish(acct, 1, ref=ref, live_at=cur.get("scheduled_for") if native else None)
    except _ent.QuotaExceeded as e:
        return _finish(cur, status="failed", error=e.detail, error_kind="quota",
                       result={"ok": False, "error": e.detail, "code": e.code})
    except _ent.AccountNotActive as e:
        return _finish(cur, status="failed", error=e.detail, error_kind="account_inactive",
                       result={"ok": False, "error": e.detail, "code": e.code})
    except Exception as e:                          # billing / account store down: retry soon
        _log.warning("publish meter unavailable for post %s: %s", pid, type(e).__name__)
        return _finish(cur, status="retrying", attempts=max(0, attempt - (0 if polling else 1)),
                       next_attempt_at=now.timestamp() + BACKOFF_BASE_S, error="billing store unavailable",
                       error_kind="transient")
    call = dict(cur)
    if native:
        call["_native"] = True
    if poll_budget_s is not None:
        call["poll_budget_s"] = poll_budget_s
    try:
        res = publisher(call) or {}
    except Exception as e:
        _log.warning("publisher raised for post %s: %s", pid, type(e).__name__)
        res = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:150]}", "error_kind": "transient"}
    ok = bool(res.get("ok"))
    if ok and in_window:                # the hold stays counted in its own period
        cur = {**cur, "pub_hold": None}
        _ent.log_window_publish(acct, hold, ref=ref)
    if not ok and not in_window:
        try:
            _ent.refund_publish(acct, taken, ref=ref)
        except Exception as e:
            _log.error("publish refund failed for post %s: %s", pid, type(e).__name__)
    result = {k: v for k, v in res.items() if k in ("ok", "remote_id", "permalink", "scheduled", "error",
                                                       "error_kind", "needs_connect", "platform", "code",
                                                       "subcode", "note", "raw")}
    base = {"result": result, "error": None if ok else (res.get("error") or "publish failed")}
    if ok and res.get("scheduled"):
        return _finish(cur, **base, status="scheduled_remote", native=True, remote_id=res.get("remote_id"),
                       permalink=res.get("permalink"), publish_taken=taken, error_kind=None)
    if ok:
        return _finish(cur, **base, status="posted", remote_id=res.get("remote_id"),
                       publish_taken=taken if in_window else cur.get("publish_taken"),
                       permalink=res.get("permalink"), posted_at=_iso(), error_kind=None,
                       ig_container=None, ig_children=None)
    kind = res.get("error_kind") or ("auth" if res.get("needs_connect") else "transient")
    if native:          # Facebook refused the handoff: publish at the due time instead
        if kind in ("auth", "permission"):
            return _finish(cur, **base, status="needs_reconnect", error_kind=kind)
        return _finish(cur, **base, status="scheduled", native_failed=True, error_kind=kind,
                       attempts=max(0, attempt - 1))
    if kind == "pending":
        return _finish(cur, **base, status="processing", error_kind=kind,
                       ig_container=res.get("ig_container"), ig_children=res.get("ig_children"),
                       next_attempt_at=now.timestamp() + PROCESSING_POLL_S)
    # An Instagram container created before the failure is kept so the next attempt
    # checks it (and finds it PUBLISHED if Meta did publish) instead of creating a
    # duplicate; a container the network reported as expired or errored is dropped.
    ig = {"ig_container": res.get("ig_container"), "ig_children": res.get("ig_children")}
    if kind in ("auth", "permission"):
        return _finish(cur, **base, **ig, status="needs_reconnect", error_kind=kind)
    if kind in ("transient", "rate") and attempt < int(cur.get("max_attempts") or MAX_ATTEMPTS):
        return _finish(cur, **base, **ig, status="retrying", error_kind=kind,
                       next_attempt_at=now.timestamp() + _backoff(attempt, res.get("retry_after") or 0))
    return _finish(cur, **base, **ig, status="failed", error_kind=kind,
                   dead_letter=kind in ("transient", "rate"))


def process_due(now: Optional[datetime] = None,
                publisher: Optional[Callable[[dict], dict]] = None, *,
                limit: int = 50, per_account: int = 10, deadline: Optional[float] = None) -> dict:
    """Send due posts across accounts (round-robin, ``per_account`` each, at most
    ``limit``), then report. ``deadline`` (epoch s) stops starting new posts."""
    now = now or _now()
    summary = {"processed": 0, "posted": 0, "failed": 0, "scheduled_remote": 0, "retrying": 0,
               "processing": 0, "needs_reconnect": 0, "interrupted": 0, "skipped": 0}
    for r in _stale(now):
        _finish(r, status="failed", error_kind="interrupted", interrupted=True,
                error="publishing was interrupted; check the network before retrying")
        summary["interrupted"] += 1
    for r in _round_robin(due_posts(now), max(1, per_account))[:max(1, limit)]:
        if deadline is not None and time.time() >= deadline:
            break
        try:
            out = process_post(r, publisher, now=now)
        except Exception as e:            # store failure: leave it for the next run
            _log.error("post %s could not be processed: %s", r.get("id"), type(e).__name__)
            summary["skipped"] += 1
            continue
        if out is None:
            summary["skipped"] += 1
            continue
        summary["processed"] += 1
        st = out.get("status")
        if st in summary:
            summary[st] += 1
    return summary


def reset_for_retry(rec: dict, pub_hold: Optional[dict] = None) -> dict:
    """Put a failed / needs-reconnect post back in the queue (fresh attempts).
    ``pub_hold``: the publish reserved for it again (a retrying post keeps its own)."""
    dt = _parse(rec.get("scheduled_for"))
    future = dt is not None and dt > _now()
    hold = pub_hold or rec.get("pub_hold")
    return save_post({**rec, "status": "scheduled" if future else "pending", "attempts": 0, "pub_hold": hold,
                      "next_attempt_at": 0, "error": None, "error_kind": None, "dead_letter": None,
                      "interrupted": None, "native_failed": False if future else rec.get("native_failed")})
