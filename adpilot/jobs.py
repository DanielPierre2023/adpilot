"""Background jobs — durable, tenant-scoped, retried with backoff.

Long work (video renders, bulk generation, brand mapping, publishing fan-out) runs as
a job instead of inside a request. Jobs are tenant records (collection ``jobs``, see
adpilot/store/records.py), so they work the same on the JSON store and on Convex,
and a job is only ever visible to the account that queued it.

Contract::

    from adpilot import jobs

    @jobs.register("video.render")
    def render(ctx: jobs.JobContext) -> dict:
        ctx.progress(10, "storyboard")
        ...                                   # ctx.payload, ctx.account_id, ctx.attempt
        return {"video_id": vid}              # JSON-serialisable result

    job = jobs.enqueue("video.render", {"brand": "acme"}, account_id,
                       idempotency_key="render:acme:42")      # same key -> same job
    jobs.get(job["id"], account_id)           # None for any other account

Runners:

* ``POST /jobs/run`` (adpilot/api/routes_jobs.py) — a cron calls it with the
  ``X-Cron-Secret`` header (= ``ADPILOT_CRON_SECRET``). Fails closed: no secret
  configured -> 503, wrong secret -> 401. Runs ``run_pending(limit, deadline)``.
* ``start_dev_runner()`` — an in-process daemon thread for local development,
  started by the app only when ``ADPILOT_JOBS_INPROCESS=1``.

Semantics:

* A handler runs with the job's account as the request context
  (``request_ctx.set_account``), so store calls inside it are tenant-scoped.
* Claiming is atomic across processes: a runner wins attempt N of a job only if its
  ``add_counter(job_claims, <id>, "aN", 1)`` returns 1 (one Convex mutation /
  file-locked write). Two runners never execute the same attempt.
* A handler exception retries with exponential backoff (30s, 60s, 120s ... capped at
  1h) until ``max_attempts`` (default 3); then ``status="failed"``. Raise
  :class:`PermanentError` to fail at once. Raise :class:`Reschedule` (``delay_s``)
  to run again later without counting an attempt (polling an external render). A job whose runner died (``running`` past
  its lease) is retried the same way.
* Status: ``queued`` -> ``running`` -> ``succeeded`` | ``failed`` (or back to
  ``queued`` for a retry). ``progress`` is ``{pct, message}``.
* ``error`` is text a person may read (the studio shows it after "Failed:"). A
  :class:`PermanentError` stores its own message; any other exception stores
  :data:`RETRY_MESSAGE` / :data:`FAILED_MESSAGE` and its type and text go to the
  server log only — never a Python class name or exception text in the record.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

_log = logging.getLogger("adpilot.jobs")

COLLECTION = "jobs"
CLAIMS = "job_claims"
KIND_RE_MAX = 64
DEFAULT_MAX_ATTEMPTS = 3
BACKOFF_BASE_S = 30.0
BACKOFF_MAX_S = 3600.0
LEASE_S = 15 * 60.0                  # a running job older than this is presumed dead
MAX_PAYLOAD_BYTES = 64 * 1024
STATUSES = ("queued", "running", "succeeded", "failed")
MAX_TICKS = 1000                     # Reschedule budget per job (~3 h at 10 s)

# What an unexpected handler exception leaves in the job record (the detail is logged).
FAILED_MESSAGE = "The job could not be completed. Please try again."
RETRY_MESSAGE = "The last attempt did not finish; the job will be tried again shortly."
# "TypeError: ...", "adpilot.x.FooError: ..." - the shape of a raw exception string
# (records written by an older release stored errors this way)
_RAW_EXC = re.compile(r"^\s*(?:[A-Za-z_]\w*\.)*([A-Za-z_]\w*(?:Error|Exception|Exit|Interrupt|Warning))\s*:\s*")

_HANDLERS: dict[str, Callable[["JobContext"], Any]] = {}


class PermanentError(Exception):
    """Raise from a handler to fail the job without retrying."""


class Reschedule(Exception):
    """Raise from a handler to run the job again after ``delay_s`` WITHOUT counting a
    failed attempt — for work that waits on something external (a provider render
    being polled). The job goes back to ``queued``; ``progress`` is kept. A job may
    reschedule itself at most :data:`MAX_TICKS` times, then it fails."""

    def __init__(self, delay_s: float = 10.0, message: str = ""):
        super().__init__(message or "waiting")
        self.delay_s = max(1.0, min(BACKOFF_MAX_S, float(delay_s)))


class JobError(ValueError):
    """Bad enqueue arguments (unknown kind, payload too large ...)."""


@dataclass
class JobContext:
    id: str
    kind: str
    account_id: str
    payload: dict
    attempt: int
    _progress: Callable[[int, str], None] = field(repr=False, default=lambda pct, msg: None)

    def progress(self, pct: int, message: str = "") -> None:
        """Record progress (0-100) and a short message; visible on GET /jobs/{id}."""
        self._progress(pct, message)


def register(kind: str):
    """Decorator: ``@register("kind")`` makes ``handler(ctx) -> result`` run jobs of
    that kind. Kinds are ``[a-z0-9_.:-]``; registering a kind twice replaces it."""
    k = _check_kind(kind)

    def deco(fn: Callable[[JobContext], Any]):
        _HANDLERS[k] = fn
        return fn

    return deco


def registered() -> list[str]:
    return sorted(_HANDLERS)


def _check_kind(kind: str) -> str:
    import re

    k = (kind or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.:-]{0,63}", k):
        raise JobError(f"bad job kind {kind!r}")
    return k


def _store():
    from .store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from .store.records import norm_account

    return norm_account(account_id)


def _now() -> float:
    return time.time()


def _public(rec: Optional[dict]) -> Optional[dict]:
    """The job as API clients see it (no payload: it may hold internal data)."""
    if not rec:
        return None
    return {k: rec.get(k) for k in ("id", "kind", "status", "progress", "result", "error", "attempts",
                                    "maxAttempts", "createdAt", "startedAt", "finishedAt", "runAfter")}


def public_error(raw: Any) -> Optional[str]:
    """A job error as a person may read it: an authored message is kept (without a
    ``PermanentError:`` prefix an older release wrote); a raw exception string
    (``TypeError: list indices ...``) becomes :data:`FAILED_MESSAGE`."""
    s = str(raw or "").strip()
    if not s:
        return None
    m = _RAW_EXC.match(s)
    if m and m.group(1) == "PermanentError":
        return public_error(s[m.end():]) or FAILED_MESSAGE
    if m:
        return FAILED_MESSAGE
    return s[:500]


def public(rec: Optional[dict]) -> Optional[dict]:
    out = _public(rec)
    if out and out.get("error"):
        out["error"] = public_error(out["error"])
    return out


def idempotent_job_id(kind: str, account_id: str, key: str) -> str:
    """Let a producer persist its job reference before a fast runner can claim it."""
    return "j" + hashlib.sha256(f"{_acct(account_id)}|{kind}|{key}".encode()).hexdigest()[:31]


def enqueue(kind: str, payload: Optional[dict], account_id: Optional[str], *,
            idempotency_key: Optional[str] = None, max_attempts: int = DEFAULT_MAX_ATTEMPTS,
            delay_s: float = 0.0) -> dict:
    """Queue a job for ``account_id`` (None = the house workspace). With an
    ``idempotency_key`` the same (account, kind, key) returns the existing job."""
    import json

    k = _check_kind(kind)
    if k not in _HANDLERS:
        raise JobError(f"no handler registered for {k!r}")
    payload = dict(payload or {})
    if len(json.dumps(payload, default=str)) > MAX_PAYLOAD_BYTES:
        raise JobError("job payload too large")
    aid = _acct(account_id)
    s = _store()
    if idempotency_key:
        jid = idempotent_job_id(k, aid, idempotency_key)
        prev = s.get_record(COLLECTION, jid, aid)
        if prev:
            return prev
    else:
        jid = "j" + secrets.token_hex(12)
    now = _now()
    return s.put_record(COLLECTION, jid, {
        "kind": k, "status": "queued", "payload": payload, "result": None, "error": None,
        "attempts": 0, "maxAttempts": max(1, min(10, int(max_attempts))),
        "runAfter": now + max(0.0, float(delay_s)), "progress": {"pct": 0, "message": ""},
        "createdAt": now, "startedAt": None, "finishedAt": None, "leaseUntil": None,
        "idempotencyKey": idempotency_key or None,
    }, aid)


def get(job_id: str, account_id: Optional[str]) -> Optional[dict]:
    """The job, if it belongs to ``account_id`` (else None)."""
    from .store.records import RecordError

    try:
        return _store().get_record(COLLECTION, job_id, _acct(account_id))
    except RecordError:
        return None


def _update(rec: dict, **changes) -> dict:
    rec = {**rec, **changes}
    return _store().put_record(COLLECTION, rec["id"], rec, rec["accountId"])


def _claim(rec: dict, attempt: int) -> bool:
    ticks = int(rec.get("ticks") or 0)
    fld = f"a{attempt}" + (f"t{ticks}" if ticks else "")     # each reschedule is a new claim
    try:
        v = _store().add_counter(CLAIMS, rec["id"], fld, 1, rec["accountId"])
    except Exception as e:
        _log.warning("job claim failed for %s: %s", rec.get("id"), e)
        return False
    return int(v) == 1


def _backoff(attempt: int) -> float:
    return min(BACKOFF_MAX_S, BACKOFF_BASE_S * (2 ** max(0, attempt - 1)))


def _due(now: float, limit: int) -> list[dict]:
    s = _store()
    rows = [r for r in s.list_all_records(COLLECTION, where={"status": "queued"}, limit=1000)
            if float(r.get("runAfter") or 0) <= now]
    stale = [r for r in s.list_all_records(COLLECTION, where={"status": "running"}, limit=1000)
             if float(r.get("leaseUntil") or 0) < now]
    for r in stale:                       # the runner died mid-job: count it as a failed attempt
        _finish_failure(r, "the job runner stopped before the job finished", permanent=False, now=now)
    rows += [r for r in (s.get_record(COLLECTION, x["id"], x["accountId"]) for x in stale)
             if r and r.get("status") == "queued" and float(r.get("runAfter") or 0) <= now]
    rows.sort(key=lambda r: (float(r.get("runAfter") or 0), float(r.get("createdAt") or 0)))
    return rows[:limit]


def _finish_failure(rec: dict, error: str, *, permanent: bool, now: float,
                    retry_error: Optional[str] = None) -> dict:
    """Fail the job (``error``) or, attempts left, queue a retry (``retry_error``, by
    default the same text)."""
    attempts = int(rec.get("attempts") or 0)
    if permanent or attempts >= int(rec.get("maxAttempts") or DEFAULT_MAX_ATTEMPTS):
        return _update(rec, status="failed", error=error[:500], finishedAt=now, leaseUntil=None)
    return _update(rec, status="queued", error=(retry_error or error)[:500], runAfter=now + _backoff(attempts),
                   leaseUntil=None)


def run_one(rec: dict) -> Optional[dict]:
    """Claim and run one queued job; returns the updated record, or None when
    another runner won the claim."""
    from . import request_ctx

    attempt = int(rec.get("attempts") or 0) + 1
    if not _claim(rec, attempt):
        return None
    now = _now()
    rec = _update(rec, status="running", attempts=attempt, startedAt=now, leaseUntil=now + LEASE_S,
                  error=None)
    handler = _HANDLERS.get(rec.get("kind") or "")
    if handler is None:
        return _finish_failure(rec, f"no handler registered for {rec.get('kind')!r}", permanent=True,
                               now=_now())

    def _progress(pct: int, message: str = "") -> None:
        nonlocal rec
        try:
            rec = _update(rec, progress={"pct": max(0, min(100, int(pct))), "message": str(message)[:200]},
                          leaseUntil=_now() + LEASE_S)
        except Exception as e:
            _log.warning("job progress write failed for %s: %s", rec["id"], e)

    ctx = JobContext(id=rec["id"], kind=rec["kind"], account_id=rec["accountId"],
                     payload=dict(rec.get("payload") or {}), attempt=attempt, _progress=_progress)
    tok = request_ctx._account.set(rec["accountId"])
    try:
        result = handler(ctx)
    except Reschedule as e:
        ticks = int(rec.get("ticks") or 0) + 1
        if ticks > MAX_TICKS:
            return _finish_failure(rec, "the job waited too long", permanent=True, now=_now())
        return _update(rec, status="queued", attempts=attempt - 1, ticks=ticks,
                       runAfter=_now() + e.delay_s, leaseUntil=None)
    except PermanentError as e:
        return _finish_failure(rec, public_error(str(e)) or FAILED_MESSAGE, permanent=True, now=_now())
    except Exception as e:
        # the detail is for the operator (server log), never for the job record / API
        _log.warning("job %s (%s) attempt %s failed: %s: %s", rec["id"], rec["kind"], attempt,
                     type(e).__name__, str(e)[:300])
        return _finish_failure(rec, FAILED_MESSAGE, permanent=False, now=_now(), retry_error=RETRY_MESSAGE)
    finally:
        request_ctx._account.reset(tok)
    return _update(rec, status="succeeded", result=result if result is not None else {},
                   progress={"pct": 100, "message": "done"}, finishedAt=_now(), leaseUntil=None)


def run_pending(limit: int = 10, deadline: Optional[float] = None) -> dict:
    """Run up to ``limit`` due jobs across all accounts, stopping before starting a
    new job once ``deadline`` (epoch seconds) has passed. Returns a summary."""
    limit = max(1, min(100, int(limit)))
    ran = succeeded = failed = retried = skipped = 0
    for rec in _due(_now(), limit):
        if deadline is not None and _now() >= deadline:
            break
        try:
            out = run_one(rec)
        except Exception as e:            # store failure mid-run: leave the job for the next run
            _log.error("job %s could not be run: %s", rec.get("id"), e)
            skipped += 1
            continue
        if out is None:
            skipped += 1
            continue
        ran += 1
        st = out.get("status")
        succeeded += st == "succeeded"
        failed += st == "failed"
        retried += st == "queued"
    return {"ran": ran, "succeeded": succeeded, "failed": failed, "retried": retried, "skipped": skipped}


# --------------------------------------------------------------------------- #
# In-process runner for development
# --------------------------------------------------------------------------- #
_runner: Optional[threading.Thread] = None
_stop = threading.Event()


def start_dev_runner(interval: float = 2.0) -> bool:
    """Start a daemon thread that calls run_pending every ``interval`` seconds.
    Only when ``ADPILOT_JOBS_INPROCESS=1``; idempotent. Returns True if running."""
    global _runner
    if os.environ.get("ADPILOT_JOBS_INPROCESS", "").strip() != "1":
        return False
    if _runner and _runner.is_alive():
        return True
    _stop.clear()

    def loop():
        while not _stop.wait(interval):
            try:
                run_pending(limit=5, deadline=_now() + max(1.0, interval * 5))
            except Exception as e:
                _log.error("dev job runner: %s", e)

    _runner = threading.Thread(target=loop, name="adpilot-jobs", daemon=True)
    _runner.start()
    return True


def stop_dev_runner() -> None:
    _stop.set()
