"""Scheduled & published posts.

A post is a tenant-scoped record (collection ``posts``, rid = post id) stored under
the account that queued it: {id, accountId, brand, platform, caption, link, image,
scheduled_for, status, created_at, posted_at, result}. Status moves
scheduled|pending -> posted|failed. Reads/deletes are scoped to the caller's account
(explicit ``account_id``, else the request's, else ``"default"``); only the
scheduler runner (``due_posts``) lists every account, and it publishes each post
with its OWN account's connection (``publishers.publish_post`` resolves the
connection by ``post["accountId"]``).

Facebook can schedule natively; Instagram, LinkedIn, TikTok and X cannot, so
AdPilot runs its own scheduler: a background runner (a cron hitting
``/publish/run-due``) calls ``process_due`` every minute, which publishes every
post whose time has come. ``process_due`` takes the publisher as a callable so it
stays testable without any network.

Posts stored by older versions as settings entries ``__post__<id>`` are moved into
records (under their ``accountId``, else ``"default"``) once per process, the first
time the runner or a listing runs.
"""
from __future__ import annotations

import json
import logging
import secrets
import threading
from datetime import datetime, timezone
from typing import Callable, Optional

_log = logging.getLogger("adpilot.publish.scheduler")

COLLECTION = "posts"
POST_PREFIX = "__post__"          # legacy settings-KV prefix (migration only)
_migrated: set = set()          # store identities already migrated in this process
_mig_lock = threading.Lock()


def _store():
    from ..store import get_store

    return get_store()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).isoformat(timespec="seconds")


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


def list_posts(brand: Optional[str] = None, status: Optional[str] = None, *,
               account_id: Optional[str] = None, all_accounts: bool = False,
               limit: int = 500) -> list[dict]:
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
    return sorted(rows, key=lambda r: r.get("scheduled_for") or r.get("created_at") or "", reverse=True)


def get_post(pid: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The post, if it belongs to the caller's account (else None)."""
    try:
        return _store().get_record(COLLECTION, pid, _scope(account_id))
    except Exception:
        return None


def save_post(rec: dict) -> dict:
    rec = dict(rec)
    rec.setdefault("id", secrets.token_hex(8))
    rec.setdefault("created_at", _iso())
    if not rec.get("accountId"):
        rec["accountId"] = _scope()
    return _store().put_record(COLLECTION, str(rec["id"]), rec, _owner(rec))


def delete_post(pid: str, account_id: Optional[str] = None) -> bool:
    try:
        return bool(_store().delete_record(COLLECTION, pid, _scope(account_id)))
    except Exception:
        return False


def enqueue(brand: str, platform: str, caption: str, *, link: Optional[str] = None,
            image: Optional[str] = None, scheduled_for: Optional[str] = None,
            extra: Optional[dict] = None) -> dict:
    """Queue a post: scheduled when `scheduled_for` is given, else immediate.
    ``extra`` adds the optional ``video``, ``media`` (carousel), ``format`` and
    ``options`` (network-specific settings, e.g. TikTok privacy) fields."""
    rec = {
        "brand": brand, "platform": (platform or "").lower(), "caption": caption,
        "link": link, "image": image, "scheduled_for": scheduled_for,
        "status": "scheduled" if scheduled_for else "pending",
    }
    for k in ("video", "media", "format", "options"):
        if extra and extra.get(k) not in (None, "", [], {}):
            rec[k] = extra[k]
    return save_post(rec)


MAX_ATTEMPTS = 4                 # a post failing with a retryable error is tried this often


def _retry_later(r: dict, res: dict) -> Optional[dict]:
    """The post re-scheduled for another attempt when ``res`` says the failure is
    temporary (rate limit, outage, media still processing), else None."""
    from datetime import timedelta

    attempts = int(r.get("attempts") or 0) + 1
    if not res.get("retry") or attempts >= MAX_ATTEMPTS:
        return None
    try:
        wait = int(res.get("retry_after") or 0)
    except (TypeError, ValueError):
        wait = 0
    wait = max(wait, 120 * (4 ** (attempts - 1)))          # 2 min, 8 min, 32 min
    wait = min(wait, 6 * 3600)
    r = dict(r)
    r.setdefault("first_scheduled_for", r.get("scheduled_for"))
    r.update(attempts=attempts, status="scheduled", last_error=str(res.get("error") or "")[:200],
             scheduled_for=_iso(_now() + timedelta(seconds=wait)))
    return r


def due_posts(now: Optional[datetime] = None) -> list[dict]:
    now = now or _now()
    out = []
    queued = list_posts(status="pending", all_accounts=True) + \
        list_posts(status="scheduled", all_accounts=True)
    for r in queued:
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
    from .. import entitlements as _ent

    posted = failed = 0
    for r in due_posts(now):
        # The publish meter (hard cap for every plan, BYO included): consume one
        # publish from the post's OWN account before it goes out; give it back if
        # the network rejects the post.
        taken = None
        try:
            taken = _ent.record_publish(r.get("accountId"), 1, ref=f"post:{r.get('id')}")
        except _ent.QuotaExceeded as e:
            res = {"ok": False, "error": e.detail, "code": e.code}
        except _ent.EntitlementError as e:      # billing store down: try again next run
            _log.warning("publish meter unavailable for post %s: %s", r.get("id"), e)
            continue
        if taken is not None:
            try:
                res = publisher(r) if publisher else {"ok": False, "error": "no publisher"}
            except Exception as e:
                res = {"ok": False, "error": str(e)[:200]}
            if not res.get("ok"):
                try:
                    _ent.refund_publish(r.get("accountId"), taken, ref=f"post:{r.get('id')}")
                except Exception as e:
                    _log.error("publish refund failed for post %s: %s", r.get("id"), e)
        again = None if res.get("ok") or taken is None else _retry_later(r, res)
        if again is not None:
            save_post(again)
            failed += 1
            continue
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
