"""Skill jobs: the durable record of one run and the executor that drives it.

A job is a JSON file at ``<data_dir>/skills/jobs/<id>/job.json`` next to its workspace, so a
run survives a process restart (the runtime rebuilds the agent's context from the record) and
the studio can poll it. Statuses::

    queued -> running -> awaiting_input -> running -> done
                      \\-> failed            \\-> cancelled

``awaiting_input`` is the approval checkpoint the playbooks insist on (concept, script,
storyboards, casting): the agent asked a question, the job sleeps until ``reply`` is called.

Jobs run on a small thread pool. ``ADPILOT_SKILLS_SYNC=1`` runs them inline instead (tests, CLI).
Every record is tenant-scoped: reads and writes go through the owning account id.
"""
from __future__ import annotations

import json
import os
import re
import secrets as _secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from ..config import get_settings

STATUSES = ("queued", "running", "awaiting_input", "done", "failed", "cancelled")
ACTIVE = ("queued", "running", "awaiting_input")
_ID_RE = re.compile(r"^[0-9a-f]{24}$")
_SLUG_RE = re.compile(r"[^a-z0-9_-]+")
_lock = threading.RLock()
_executor: Optional[ThreadPoolExecutor] = None
_llm_configs: dict[str, Any] = {}          # job id -> request-supplied LLM configs (never persisted)
_cancel_flags: set[str] = set()


class JobError(ValueError):
    pass


class JobNotFound(LookupError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(aid: Optional[str]) -> str:
    return _SLUG_RE.sub("-", (aid or "default").strip().lower())[:64] or "default"


def jobs_dir() -> Path:
    return Path(get_settings().data_dir) / "skills" / "jobs"


def brand_dir(account: str, brand_slug: Optional[str]) -> Path:
    """The brand's persistent ``company/`` folder for this tenant."""
    slug = _SLUG_RE.sub("-", (brand_slug or "_no-brand").strip().lower())[:80] or "_no-brand"
    return Path(get_settings().data_dir) / "skills" / "brands" / _norm(account) / slug / "company"


def job_root(job_id: str) -> Path:
    if not _ID_RE.match(job_id or ""):
        raise JobNotFound("no such job")
    return jobs_dir() / job_id


def _path(job_id: str) -> Path:
    return job_root(job_id) / "job.json"


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #
def create(*, account: str, skill: str, brief: str, brand_slug: Optional[str] = None,
           inputs: Optional[dict] = None, dry_run: bool = False, auto_approve: bool = False,
           max_credits: int = 100, max_steps: int = 60, language: Optional[str] = None,
           user_id: Optional[str] = None, llm_configs: Optional[list] = None) -> dict:
    job_id = _secrets.token_hex(12)
    rec = {
        "id": job_id, "account": _norm(account), "user_id": user_id, "skill": skill,
        "brand": brand_slug, "brief": (brief or "").strip(), "inputs": dict(inputs or {}),
        "language": language,
        "mode": {"dry_run": bool(dry_run), "auto_approve": bool(auto_approve),
                 "max_credits": int(max_credits), "max_steps": int(max_steps)},
        "status": "queued", "step": 0, "credits_used": 0, "auto_approvals": 0,
        "loaded_skills": [skill], "transcript": [], "pending_question": None,
        "result": None, "error": None, "assets": [],
        "created_at": _now(), "updated_at": _now(), "finished_at": None,
    }
    root = job_root(job_id)
    root.mkdir(parents=True, exist_ok=False)
    save(rec)
    if llm_configs:
        _llm_configs[job_id] = llm_configs
    return rec


def save(rec: dict) -> dict:
    rec["updated_at"] = _now()
    p = _path(rec["id"])
    tmp = p.with_suffix(".json.tmp")
    with _lock:
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    return rec


def load(job_id: str) -> dict:
    p = _path(job_id)
    if not p.is_file():
        raise JobNotFound("no such job")
    with _lock:
        return json.loads(p.read_text(encoding="utf-8"))


def get(job_id: str, account: Optional[str]) -> dict:
    """A job, only if it belongs to ``account``."""
    rec = load(job_id)
    if rec.get("account") != _norm(account):
        raise JobNotFound("no such job")
    return rec


def list_jobs(account: Optional[str], *, limit: int = 50, brand: Optional[str] = None) -> list[dict]:
    aid = _norm(account)
    out = []
    d = jobs_dir()
    if not d.is_dir():
        return out
    for p in d.glob("*/job.json"):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if rec.get("account") != aid:
            continue
        if brand and rec.get("brand") != brand:
            continue
        out.append(rec)
    out.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return [public(r, with_transcript=False) for r in out[:limit]]


def public(rec: dict, *, with_transcript: bool = True) -> dict:
    """The browser view of a job: everything the owner may see, nothing from other tenants
    (a record is already tenant-scoped; this just trims the heavy transcript on lists)."""
    out = {k: v for k, v in rec.items() if k not in ("transcript", "user_id")}
    out["asset_urls"] = [f"/skills/jobs/{rec['id']}/files/{a}" for a in (rec.get("assets") or [])
                         if isinstance(a, str) and not a.startswith(("http://", "https://"))]
    out["asset_urls"] += [a for a in (rec.get("assets") or []) if isinstance(a, str) and a.startswith(("http://", "https://"))]
    if with_transcript:
        out["transcript"] = [e for e in (rec.get("transcript") or []) if e.get("role") != "system"]
    return out


# --------------------------------------------------------------------------- #
# Control
# --------------------------------------------------------------------------- #
def reply(job_id: str, account: Optional[str], answer: str) -> dict:
    rec = get(job_id, account)
    if rec.get("status") != "awaiting_input":
        raise JobError(f"job is {rec.get('status')}, not waiting for an answer")
    answer = (answer or "").strip()
    if not answer:
        raise JobError("answer is required")
    rec["transcript"].append({"role": "user", "kind": "reply", "content": answer[:20_000], "at": _now()})
    rec["pending_question"] = None
    rec["status"] = "queued"
    save(rec)
    submit(rec["id"])
    return rec


def cancel(job_id: str, account: Optional[str]) -> dict:
    rec = get(job_id, account)
    if rec.get("status") not in ACTIVE:
        return rec
    _cancel_flags.add(job_id)
    if rec.get("status") != "running":           # a sleeping job is cancelled right here
        rec["status"] = "cancelled"
        rec["finished_at"] = _now()
        rec["pending_question"] = None
        save(rec)
    return rec


def cancel_requested(job_id: str) -> bool:
    return job_id in _cancel_flags


def clear_cancel(job_id: str) -> None:
    _cancel_flags.discard(job_id)


def take_llm_configs(job_id: str):
    return _llm_configs.get(job_id)


def forget(job_id: str) -> None:
    _llm_configs.pop(job_id, None)
    _cancel_flags.discard(job_id)


# --------------------------------------------------------------------------- #
# Executor
# --------------------------------------------------------------------------- #
def _sync() -> bool:
    return (os.environ.get("ADPILOT_SKILLS_SYNC", "") or "").lower() in ("1", "true", "on", "yes")


def _pool() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        with _lock:
            if _executor is None:
                _executor = ThreadPoolExecutor(max_workers=int(os.environ.get("ADPILOT_SKILLS_WORKERS", "2") or 2),
                                               thread_name_prefix="skill-job")
    return _executor


def _run(job_id: str) -> None:
    from .runtime import run_job

    try:
        run_job(job_id)
    except Exception as e:  # the runtime handles its own failures; this is the last net
        try:
            rec = load(job_id)
            if rec.get("status") in ACTIVE:
                rec["status"] = "failed"
                rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
                rec["finished_at"] = _now()
                save(rec)
        except Exception:
            pass


def submit(job_id: str) -> None:
    """Run the job (now, inline, when ADPILOT_SKILLS_SYNC is set; else on the pool)."""
    if _sync():
        _run(job_id)
    else:
        _pool().submit(_run, job_id)


def wait(job_id: str, timeout: float = 30.0) -> dict:
    """Block until the job leaves ``running``/``queued`` (tests and CLI)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        rec = load(job_id)
        if rec.get("status") not in ("queued", "running"):
            return rec
        time.sleep(0.05)
    return load(job_id)
