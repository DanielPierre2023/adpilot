"""Bug reports — users flag problems; the platform admin triages them in the console.

A report is a tenant-scoped record (collection ``bugs``, rid = report id) stored
under the reporter's account:
``{id, accountId, title, detail, area, severity, status, reporter_email,
reporter_name, created_at, updated_at}``. Only the platform admin console lists
them across accounts (``list_bugs`` uses ``Store.list_all_records``). Reports
written by older versions as settings entries ``__bug__<id>`` are moved into
records once per process on first listing.

severity: low | medium | high      status: open | in_progress | resolved | closed
"""
from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime, timezone
from typing import Optional

COLLECTION = "bugs"
BUG_PREFIX = "__bug__"            # legacy settings-KV prefix (migration only)
SEVERITIES = ("low", "medium", "high")
STATUSES = ("open", "in_progress", "resolved", "closed")
OPEN_STATUSES = ("open", "in_progress")
_migrated: set = set()
_mig_lock = threading.Lock()


def _store():
    from .store import get_store

    return get_store()


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _migrate_legacy() -> None:
    s = _store()
    ident = (type(s).__name__, str(getattr(s, "root", "") or getattr(s, "url", "")))
    if ident in _migrated:
        return
    with _mig_lock:
        if ident in _migrated:
            return
        try:
            for k, v in (s.list_settings() or {}).items():
                if not (isinstance(k, str) and k.startswith(BUG_PREFIX)):
                    continue
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                except Exception:
                    rec = None
                if isinstance(rec, dict) and rec.get("id"):
                    s.put_record(COLLECTION, str(rec["id"]), rec, rec.get("accountId") or "default")
                s.delete_setting(k)
        except Exception:
            return
        _migrated.add(ident)


def report(title: str, detail: str = "", *, area: str = "", severity: str = "medium",
           reporter_email: str = "", reporter_name: str = "",
           account_id: Optional[str] = None) -> dict:
    rec = {
        "id": secrets.token_hex(6),
        "title": (title or "").strip()[:200] or "Untitled report",
        "detail": (detail or "").strip()[:4000],
        "area": (area or "").strip()[:60],
        "severity": severity if severity in SEVERITIES else "medium",
        "status": "open",
        "reporter_email": reporter_email, "reporter_name": reporter_name,
        "created_at": _iso(), "updated_at": _iso(),
    }
    return _store().put_record(COLLECTION, rec["id"], rec, account_id)


def list_bugs(status: Optional[str] = None, limit: int = 500) -> list[dict]:
    """Every account's reports (platform admin console only)."""
    _migrate_legacy()
    try:
        out = _store().list_all_records(COLLECTION, where={"status": status} if status else None, limit=limit)
    except Exception:
        out = []
    return sorted(out, key=lambda r: r.get("created_at", ""), reverse=True)


def get_bug(bid: str) -> Optional[dict]:
    try:
        rows = _store().list_all_records(COLLECTION, where={"id": bid}, limit=1)
    except Exception:
        return None
    return rows[0] if rows else None


def set_status(bid: str, status: str) -> Optional[dict]:
    if status not in STATUSES:
        raise ValueError(f"unknown status '{status}' (use: {', '.join(STATUSES)})")
    rec = get_bug(bid)
    if not rec:
        return None
    rec["status"] = status
    rec["updated_at"] = _iso()
    return _store().put_record(COLLECTION, bid, rec, rec.get("accountId"))


def counts() -> dict:
    bugs = list_bugs()
    by_status = {s: 0 for s in STATUSES}
    by_sev = {s: 0 for s in SEVERITIES}
    for b in bugs:
        st = b.get("status", "open")
        sv = b.get("severity", "medium")
        by_status[st] = by_status.get(st, 0) + 1
        by_sev[sv] = by_sev.get(sv, 0) + 1
    return {"total": len(bugs),
            "open": sum(by_status.get(s, 0) for s in OPEN_STATUSES),
            "by_status": by_status, "by_severity": by_sev}
