"""Bug reports — users flag problems; the owner triages them in the admin console.

One report is a settings entry ``__bug__<id>`` with
``{id, title, detail, area, severity, status, reporter_email, reporter_name,
created_at, updated_at}`` — the same store pattern as posts and accounts.

severity: low | medium | high      status: open | in_progress | resolved | closed
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from typing import Optional

BUG_PREFIX = "__bug__"
SEVERITIES = ("low", "medium", "high")
STATUSES = ("open", "in_progress", "resolved", "closed")
OPEN_STATUSES = ("open", "in_progress")


def _store():
    from .store import get_store

    return get_store()


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _key(bid: str) -> str:
    return BUG_PREFIX + bid


def report(title: str, detail: str = "", *, area: str = "", severity: str = "medium",
           reporter_email: str = "", reporter_name: str = "") -> dict:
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
    _store().set_setting(_key(rec["id"]), json.dumps(rec))
    return rec


def list_bugs(status: Optional[str] = None) -> list[dict]:
    out: list[dict] = []
    try:
        for k, v in (_store().list_settings() or {}).items():
            if isinstance(k, str) and k.startswith(BUG_PREFIX):
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                    if isinstance(rec, dict):
                        if status and rec.get("status") != status:
                            continue
                        out.append(rec)
                except Exception:
                    pass
    except Exception:
        pass
    return sorted(out, key=lambda r: r.get("created_at", ""), reverse=True)


def get_bug(bid: str) -> Optional[dict]:
    try:
        v = _store().get_setting(_key(bid))
        return json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None


def set_status(bid: str, status: str) -> Optional[dict]:
    if status not in STATUSES:
        raise ValueError(f"unknown status '{status}' (use: {', '.join(STATUSES)})")
    rec = get_bug(bid)
    if not rec:
        return None
    rec["status"] = status
    rec["updated_at"] = _iso()
    _store().set_setting(_key(bid), json.dumps(rec))
    return rec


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
