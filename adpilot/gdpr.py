"""GDPR: data export, account erasure and media retention.

Export (:func:`export_zip`)
---------------------------
A ZIP with ``data.json`` (workspace, subscription summary, users without password
hashes, consents, brands, campaigns, ad sets, and every tenant record collection
listed in :data:`EXPORT_COLLECTIONS` or registered with :func:`register_collection`)
plus ``media/<id>.png|mp4`` for the account's own media. Secrets never leave:
social tokens, BYO keys, MFA secrets and one-time tokens are excluded or reduced to
metadata. Bounded by ``MAX_MEDIA`` files / ``MAX_MEDIA_BYTES``; ``data.json`` says
when the media part was truncated.

Erasure (:func:`erase_account`)
-------------------------------
In this order, so a failure never leaves a paying subscription behind a deleted
account:

1. deletion hooks (:func:`register_deletion_hook`) — the Stripe subscription is
   cancelled here (``payments.stripe_billing.cancel_for_deleted_account`` when the
   billing module is installed). A hook failure aborts the erasure (409).
2. social connections (tokens) of the account;
3. media blobs (Convex file storage / local files) and their owner index;
4. every brand, campaign, ad set, record and counter of the tenant
   (``Store.purge_account``);
5. per-user platform data (consent, MFA, invites/tokens) and the users;
6. the subscription and the workspace.

An ``audit_log`` record (platform account) keeps the fact of the erasure: a hash of
the account id, who did it, when and how much was removed — no personal data.

Retention (:func:`run_retention`)
---------------------------------
Media older than ``ADPILOT_MEDIA_RETENTION_DAYS`` (default 0 = keep forever) is
deleted, and expired one-time auth tokens and OAuth states are pruned. Each
workspace's media is listed separately (lists are newest-first and capped at
1000). Known limit: in a workspace that holds more than 1000 media items newer
than an old one, that old item is not reached. Run daily
by the scheduler (``POST /ops/maintenance/run``) and also registered as the job
``ops.retention``.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import time
import zipfile
from datetime import datetime, timezone
from typing import Callable

_log = logging.getLogger("adpilot.gdpr")

MAX_MEDIA = 2000
MAX_MEDIA_BYTES = 1500 * 1024 * 1024
AUDIT = "audit_log"

# collection -> fields removed from the export (secrets / internal references)
EXPORT_COLLECTIONS: dict[str, tuple] = {
    "posts": (),
    "media": (),
    "creative_docs": (),
    "creative_doc_versions": (),
    "jobs": ("payload",),
    "ledger": (),
    "reservations": (),
    "invites": ("tokenRid",),
    "entitlements": (),
    "connections": ("token", "accessToken", "access_token", "refreshToken", "refresh_token", "pageToken",
                    "page_token", "userToken", "user_token", "secret", "codeVerifier"),
    "email_verification": ("hash", "salt"),
}
_DELETION_HOOKS: list[tuple[str, Callable[[str], None]]] = []


def register_collection(name: str, *, exclude: tuple = ()) -> None:
    """Tracks storing tenant data in a new records collection call this so the
    export includes it (minus ``exclude`` fields). Erasure covers every collection
    automatically (it purges by account)."""
    EXPORT_COLLECTIONS[name] = tuple(exclude)


def register_deletion_hook(name: str, fn: Callable[[str], None]) -> None:
    """``fn(account_id)`` runs before any data is erased; raising aborts the erasure."""
    _DELETION_HOOKS[:] = [h for h in _DELETION_HOOKS if h[0] != name] + [(name, fn)]


class GdprError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail, self.status_code = detail, status_code


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(aid: str) -> str:
    from .store.records import HOUSE, PLATFORM, norm_account

    a = norm_account(aid)
    if a in (HOUSE, PLATFORM):
        raise GdprError("the house workspace cannot be exported or erased this way", 400)
    return a


def _uid_rid(uid: str) -> str:
    import re

    return "u_" + re.sub(r"[^A-Za-z0-9_-]", "", str(uid or ""))[:100]


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #
def _strip(rec: dict, exclude: tuple) -> dict:
    out = {}
    for k, v in (rec or {}).items():
        if k in exclude:
            out[k] = "[withheld]" if v else v
            continue
        if isinstance(v, str) and v.startswith("v1:") and v.count(":") >= 2:
            out[k] = "[encrypted, withheld]"          # sealed secret (crypto.seal)
            continue
        out[k] = v
    return out


def export_data(account_id: str) -> dict:
    from . import accounts, consent, entitlements, users

    aid = _norm(account_id)
    s = _store()
    acct = accounts.get_account(aid)
    data: dict = {
        "format": "adpilot-export/1",
        "exportedAt": _now_iso(),
        "workspace": {"id": aid, "name": accounts.tenant_name(aid), "tenant": accounts.get_tenant(aid)},
        "subscription": accounts.public(acct) if acct else None,
        "users": [], "brands": [], "campaigns": [], "adsets": [], "records": {},
    }
    try:
        data["entitlements"] = entitlements.snapshot(aid)
    except Exception as e:
        data["entitlements"] = {"error": type(e).__name__}
    for u in users.list_users(aid):
        pu = users.public(u)
        try:
            pu["consent"] = consent.get(u["id"])
        except Exception:
            pu["consent"] = None
        data["users"].append(pu)
    data["brands"] = [b.model_dump(mode="json") for b in s.list_brands(account_id=aid)]
    data["campaigns"] = [c.model_dump(mode="json") for c in s.list_campaigns(account_id=aid)]
    data["adsets"] = [a.model_dump(mode="json") for a in s.list_adsets(account_id=aid)]
    for coll, exclude in sorted(EXPORT_COLLECTIONS.items()):
        try:
            rows = s.list_records(coll, aid, limit=1000)
        except Exception as e:
            data["records"][coll] = {"error": type(e).__name__}
            continue
        data["records"][coll] = [_strip(r, exclude) for r in rows]
    return data


# EU AI Act Art. 50(2): exports say what is AI-generated and how it is marked
AI_NOTE = ("AI-generated content: AdPilot makes ad copy, pictures and videos with generative AI. "
           "Ad variants carry a machine-readable \"provenance\" record in data.json that says whether "
           "the copy and the picture were generated (ai_generated, digitalSourceType from the IPTC "
           "vocabulary, generator, created). Generated pictures and videos carry the IPTC digital "
           "source type in embedded XMP metadata. Files you uploaded yourself are not marked.\n")


def export_zip(account_id: str) -> bytes:
    from . import gallery

    data = export_data(account_id)
    buf = io.BytesIO()
    total, n, truncated = 0, 0, False
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for m in data["records"].get("media") or []:
            if not isinstance(m, dict):
                continue
            mid = gallery.clean_id(m.get("id"))
            if not mid:
                continue
            if n >= MAX_MEDIA or total >= MAX_MEDIA_BYTES:
                truncated = True
                break
            video = m.get("kind") == "video"
            blob = gallery.load_video(mid) if video else gallery.load_image(mid)
            if not blob:
                continue
            z.writestr(f"media/{mid}.{'mp4' if video else 'png'}", blob, compress_type=zipfile.ZIP_STORED)
            total += len(blob)
            n += 1
        data["media"] = {"files": n, "bytes": total, "truncated": truncated}
        z.writestr("data.json", json.dumps(data, indent=2, ensure_ascii=False, default=str))
        z.writestr("README.txt", "AdPilot data export.\n\ndata.json  - your workspace data (JSON)\n"
                                 "media/     - images and videos generated in this workspace\n\n"
                                 "Secrets (social tokens, API keys, two-factor secrets) are not included.\n\n"
                                 + AI_NOTE)
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# erasure
# --------------------------------------------------------------------------- #
def _stripe_hook(aid: str) -> None:
    """Cancel the workspace's Stripe subscription before anything is erased. When
    the workspace is a Stripe customer but no cancel hook is installed, the erasure
    is refused (it would leave a paying subscription behind a deleted account)."""
    fn = None
    try:
        from .payments import stripe_billing as _sb

        fn = getattr(_sb, "cancel_for_deleted_account", None)
    except Exception:
        fn = None                                # billing module not installed
    if callable(fn):
        fn(aid)
        return
    try:
        sub = _store().get_subscription(aid) or {}
    except Exception as e:
        raise RuntimeError(f"subscription lookup failed: {type(e).__name__}") from None
    if sub.get("stripeCustomerId"):
        raise RuntimeError("this workspace has a Stripe customer but no subscription cancel hook is installed")


def _media_ids(aid: str) -> list[dict]:
    out, s = [], _store()
    try:
        out = s.list_records("media", aid, limit=1000)
    except Exception:
        pass
    return out


def erase_account(account_id: str, *, actor: str = "self") -> dict:
    """Erase one tenant and everything in it (see module docstring). Returns counts."""
    from . import gallery, users
    from .publish import connections
    from .store.records import PLATFORM

    aid = _norm(account_id)
    s = _store()
    report: dict = {"account": hashlib.sha256(aid.encode()).hexdigest()[:16]}
    for name, fn in [("stripe", _stripe_hook)] + list(_DELETION_HOOKS):
        try:
            fn(aid)
        except Exception as e:
            _log.error("erasure aborted: deletion hook %s failed: %s", name, type(e).__name__)
            # a billing failure keeps its own status (502: Stripe unreachable); else 409
            code = getattr(e, "status_code", None)
            raise GdprError(f"could not finish the {name} step — nothing was deleted; try again later",
                            code if isinstance(code, int) and 400 <= code < 600 else 409)
    # social connections (tokens)
    n = 0
    try:
        for c in connections.list_connections(aid):
            connections.delete_connection(c.get("platform") or c.get("network") or "", aid)
            n += 1
    except Exception as e:
        _log.warning("erasure: connections step: %s", type(e).__name__)
    report["connections"] = n
    # media blobs + owner index (the per-account index goes with the purge below)
    media = _media_ids(aid)
    durable, local = [], 0
    for m in media:
        mid = gallery.clean_id(m.get("id"))
        if not mid:
            continue
        if gallery.delete_local(mid):
            local += 1
        else:
            durable.append(mid)
        try:
            s.delete_record(gallery.OWNER_COLLECTION, mid, PLATFORM)
        except Exception:
            pass
    try:
        report["media_blobs"] = local + int(s.delete_media(durable) or 0)
    except Exception as e:
        _log.warning("erasure: media blobs: %s", type(e).__name__)
        report["media_blobs"] = local
    # tenant tables
    try:
        report["purged"] = s.purge_account(aid)
    except NotImplementedError:
        report["purged"] = _purge_fallback(aid)
    # users and their platform-scoped data
    removed = 0
    for u in users.list_users(aid):
        for coll in ("consents", "mfa"):
            try:
                s.delete_record(coll, _uid_rid(u.get("id")), PLATFORM)
            except Exception:
                pass
        users.delete_user(u.get("email"))
        removed += 1
    report["users"] = removed
    try:
        s.delete_subscription(aid)
    except Exception as e:
        _log.warning("erasure: subscription: %s", type(e).__name__)
    s.delete_account(aid)
    try:
        from . import accounts

        accounts.invalidate()
    except Exception:
        pass
    try:
        s.put_record(AUDIT, f"erase_{int(time.time())}_{report['account']}",
                     {"event": "account_erased", "account": report["account"], "actor": actor,
                      "at": _now_iso(), "report": report}, PLATFORM)
    except Exception:
        _log.error("erasure audit record failed for %s", report["account"])
    _log.info("account erased: %s", report)
    return report


def _purge_fallback(aid: str) -> dict:
    s = _store()
    out = {"brands": 0, "records": 0}
    for b in s.list_brands(account_id=aid):
        s.delete_brand(b.slug, account_id=aid)
        out["brands"] += 1
    for coll in list(EXPORT_COLLECTIONS):
        for r in s.list_records(coll, aid, limit=1000):
            s.delete_record(coll, r["id"], aid)
            out["records"] += 1
    return out


# --------------------------------------------------------------------------- #
# retention
# --------------------------------------------------------------------------- #
def retention_days() -> int:
    try:
        return max(0, int(os.environ.get("ADPILOT_MEDIA_RETENTION_DAYS", "0") or 0))
    except ValueError:
        return 0


def _retention_candidates(s, cutoff: float) -> list[dict]:
    """Media records older than ``cutoff``, oldest first. Record lists are
    newest-first and capped, so one platform-wide list would only ever see the most
    recent media and never reach the old ones; each workspace is listed on its own
    as well (known limit in the module docstring)."""
    rows: dict[tuple, dict] = {}

    def take(batch):
        for r in batch or []:
            if isinstance(r, dict) and float(r.get("updatedAt") or 0) < cutoff:
                rows[(r.get("accountId"), r.get("id"))] = r

    try:
        take(s.list_all_records("media", limit=1000))
    except Exception as e:
        _log.warning("retention: media listing failed: %s", type(e).__name__)
    try:
        from . import accounts
        from .store.records import HOUSE

        aids = {HOUSE} | {str(t.get("id") or "") for t in (accounts.list_tenants() or []) if isinstance(t, dict)}
    except Exception as e:
        aids = set()
        _log.warning("retention: workspace listing failed: %s", type(e).__name__)
    for aid in sorted(a for a in aids if a):
        try:
            take(s.list_records("media", aid, limit=1000))
        except Exception as e:
            _log.warning("retention: media listing failed for one workspace: %s", type(e).__name__)
    return sorted(rows.values(), key=lambda r: float(r.get("updatedAt") or 0))


def run_retention(limit: int = 500) -> dict:
    """Delete media past the retention period and prune expired auth tokens /
    OAuth states. Idempotent; bounded per run."""
    from . import gallery
    from .store.records import PLATFORM

    s = _store()
    out = {"media_deleted": 0, "tokens_pruned": 0, "states_pruned": 0}
    days = retention_days()
    if days:
        cutoff = time.time() - days * 86400
        old = _retention_candidates(s, cutoff)[:limit]
        durable = []
        for r in old:
            mid = gallery.clean_id(r.get("id"))
            if not mid:
                continue
            if not gallery.delete_local(mid):
                durable.append(mid)
            try:
                s.delete_record("media", r["id"], r.get("accountId"))
                s.delete_record(gallery.OWNER_COLLECTION, mid, PLATFORM)
            except Exception:
                pass
            out["media_deleted"] += 1
        try:
            s.delete_media(durable)
        except Exception as e:
            _log.warning("retention: blob delete failed: %s", type(e).__name__)
    now = time.time()
    try:
        for r in s.list_all_records("auth_tokens", limit=1000):
            if float(r.get("exp") or 0) < now - 3600:
                s.delete_record("auth_tokens", r["id"], r.get("accountId"))
                out["tokens_pruned"] += 1
    except Exception as e:
        _log.warning("retention: auth token prune failed: %s", type(e).__name__)
    try:
        from .publish import oauth_state

        out["states_pruned"] = int(oauth_state.purge_expired(limit) or 0)
    except Exception as e:
        _log.warning("retention: oauth state prune failed: %s", type(e).__name__)
    return out


try:  # also runnable through the job queue
    from . import jobs as _jobs

    @_jobs.register("ops.retention")
    def _retention_job(ctx):
        return run_retention()
except Exception:  # pragma: no cover
    pass
