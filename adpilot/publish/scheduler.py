"""Scheduled & published posts.

A post is one settings entry ``__post__<id>`` with {id, accountId, brand, platform,
caption, link, image, scheduled_for, status, created_at, posted_at, result}. Status
moves scheduled|pending -> posted|failed. Reads are scoped to the request's account
(a post without ``accountId`` belongs to the default workspace); only the scheduler
runner (``due_posts``) sees every account, and it publishes each post with its own
account's connection.

Facebook can schedule natively; Instagram, LinkedIn, TikTok and X cannot, so
AdPilot runs its own scheduler: a background runner (a cron hitting
``/publish/run-due``) calls ``process_due`` every minute, which publishes every
post whose time has come. ``process_due`` takes the publisher as a callable so it
stays testable without any network.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from typing import Callable, Optional

POST_PREFIX = "__post__"


def _store():
    from ..store import get_store

    return get_store()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).isoformat(timespec="seconds")


def _key(pid: str) -> str:
    return POST_PREFIX + pid


def _parse(sf: str) -> Optional[datetime]:
    try:
        dt = datetime.fromisoformat(sf.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _scope(account_id: Optional[str] = None) -> str:
    from .connections import scope

    return scope(account_id)


def _owner(rec: dict) -> str:
    return (rec.get("accountId") or "").strip().lower() or "default"


def list_posts(brand: Optional[str] = None, status: Optional[str] = None, *,
               account_id: Optional[str] = None, all_accounts: bool = False) -> list[dict]:
    sc = None if all_accounts else _scope(account_id)
    out: list[dict] = []
    try:
        for k, v in (_store().list_settings() or {}).items():
            if isinstance(k, str) and k.startswith(POST_PREFIX):
                try:
                    rec = json.loads(v) if isinstance(v, str) else v
                    if not isinstance(rec, dict):
                        continue
                    if sc is not None and _owner(rec) != sc:
                        continue
                    if brand and rec.get("brand") != brand:
                        continue
                    if status and rec.get("status") != status:
                        continue
                    out.append(rec)
                except Exception:
                    pass
    except Exception:
        pass
    return sorted(out, key=lambda r: r.get("scheduled_for") or r.get("created_at") or "", reverse=True)


def get_post(pid: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The post, if it belongs to the caller's account (else None)."""
    try:
        v = _store().get_setting(_key(pid))
        rec = json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None
    if not isinstance(rec, dict) or _owner(rec) != _scope(account_id):
        return None
    return rec


def save_post(rec: dict) -> dict:
    rec = dict(rec)
    rec.setdefault("id", secrets.token_hex(8))
    rec.setdefault("created_at", _iso())
    if not rec.get("accountId"):
        rec["accountId"] = _scope()
    _store().set_setting(_key(rec["id"]), json.dumps(rec))
    return rec


def delete_post(pid: str, account_id: Optional[str] = None) -> bool:
    if get_post(pid, account_id) is None:
        return False
    try:
        _store().delete_setting(_key(pid))
    except Exception:
        return False
    return True


def enqueue(brand: str, platform: str, caption: str, *, link: Optional[str] = None,
            image: Optional[str] = None, scheduled_for: Optional[str] = None) -> dict:
    """Queue a post: scheduled when `scheduled_for` is given, else immediate."""
    return save_post({
        "brand": brand, "platform": (platform or "").lower(), "caption": caption,
        "link": link, "image": image, "scheduled_for": scheduled_for,
        "status": "scheduled" if scheduled_for else "pending",
    })


def due_posts(now: Optional[datetime] = None) -> list[dict]:
    now = now or _now()
    out = []
    for r in list_posts(all_accounts=True):
        if r.get("status") not in ("scheduled", "pending"):
            continue
        sf = r.get("scheduled_for")
        if not sf:                      # immediate
            out.append(r)
            continue
        dt = _parse(sf)
        if dt is None or dt <= now:
            out.append(r)
    return out


def process_due(now: Optional[datetime] = None,
                publisher: Optional[Callable[[dict], dict]] = None) -> dict:
    """Publish every due post. `publisher(rec) -> {ok, ...}` is injected by the
    API (wired to the platform publishers). Returns a summary."""
    posted = failed = 0
    for r in due_posts(now):
        try:
            res = publisher(r) if publisher else {"ok": False, "error": "no publisher"}
        except Exception as e:
            res = {"ok": False, "error": str(e)[:200]}
        r = dict(r)
        r["result"] = res
        r["status"] = "posted" if res.get("ok") else "failed"
        r["posted_at"] = _iso()
        save_post(r)
        if res.get("ok"):
            posted += 1
        else:
            failed += 1
    return {"processed": posted + failed, "posted": posted, "failed": failed}
