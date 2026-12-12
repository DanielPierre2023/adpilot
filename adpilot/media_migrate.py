"""Migrate legacy (unowned) media references to owned, tenant-checked media.

Background: media saved before ownership existed has no ``media_owner`` index
record. While ``ADPILOT_SERVE_LEGACY_MEDIA`` is on (default ``1``), such an id is
readable by any signed-in user (``gallery.can_access``). This migration binds every
legacy media id that a tenant's stored data refers to, to that tenant, so the
same stored reference is then served through the owner check (and publishing mints
an HMAC-signed, expiring URL for it as before, ``media_urls.sign``). Stored
references are not rewritten into signed URLs: a signed URL expires after at most
``media_urls.MAX_TTL`` (7 days), which would break every saved campaign.

    from adpilot import media_migrate
    media_migrate.run()              # scan every tenant, claim, write the status
    media_migrate.run(dry_run=True)  # count only, change nothing
    media_migrate.status()           # {"complete", "remaining", "claimed", ...}

Phases (each resumable; a re-run continues where an interrupted run stopped and a
finished run is a no-op):

1. **scan** — every tenant (``default`` plus every account, subscription and user's
   account) in sorted order: campaigns, ad sets, brands and the record collections
   in :data:`REF_COLLECTIONS` are walked for media references (``/gallery/<id>``,
   ``/video/file/<id>``, ``/m/<kind>/<id>`` and ``image_id``-style fields). Each
   referenced id without an owner is noted in ``legacy_media_refs`` (platform
   records, one per id, listing the referring tenants). The tenants done so far are
   kept in the progress record, so an interrupted scan resumes after the last one.
2. **claim** — each noted id referred to by exactly one tenant, whose bytes still
   exist, gets that tenant as its owner (``gallery.record_owner``), provided the
   reference comes from data the server wrote itself (:data:`TRUSTED_SOURCES`: the
   generated ad sets and campaigns, the tenant's media index). An id referred to only
   from records users write (posts, brands, creative docs, ...) is *unverified*: any
   signed-in user could read a legacy id and paste it into their own records, so it
   waits for the operator like a conflict (``run(accept_unverified=True)`` after a
   review, or ``assign``). An id referred to by two or more tenants is a *conflict*:
   it stays unowned and is listed for the operator (``assign(media_id, account)``
   resolves it). An id whose bytes are gone is *missing* and is dropped.
3. **status** — ``legacy_media_status`` (platform record ``status``):
   ``{"complete": true, "remaining": <conflicts + unverified>, "truncated": n, ...}``.
   ``GET /ops/readyz`` reports it, and ``gallery.legacy_media_served()`` stops serving
   unowned media once a complete run reports ``remaining == 0`` AND ``truncated == 0``
   (or when the flag is ``0``).

Known limit: each record collection is read newest-first up to the store's list
cap (1000 per tenant and collection); older rows beyond it are not scanned. A
collection that filled the page is counted in ``truncated`` (tenant, collection
pairs), and a scan with any truncation never switches legacy serving off by itself:
the operator decides (``ADPILOT_SERVE_LEGACY_MEDIA=0``). Collections outside
:data:`REF_COLLECTIONS` are not scanned either.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

_log = logging.getLogger("adpilot.media_migrate")

MIGRATIONS = "migrations"
PROGRESS_RID = "legacy_media_v1"
REFS = "legacy_media_refs"
CONFLICTS = "legacy_media_conflicts"
STATUS = "legacy_media_status"
STATUS_RID = "status"

# tenant record collections that can hold a media reference
REF_COLLECTIONS: tuple = (
    "posts", "creative_docs", "creative_doc_versions", "jobs", "approvals", "approval_comments",
    "review_links", "variant_copy", "creative_concepts", "video_renders", "video_meta",
    "creative_scores", "ad_campaigns", "brand_memory", "brand_memory_versions", "briefs",
    "brand_intel", "logo_assets", "radar_scans", "media",
)

# where a reference is trusted as proof of ownership: data the server writes from its
# own output (generated ad sets / campaigns, the media index), never user-written records
TRUSTED_SOURCES: frozenset = frozenset({"list_adsets", "list_campaigns", "media"})
LIST_CAP = 1000

_ID = r"([A-Za-z0-9_-]{8,128})"
_REF_RE = re.compile(r"/(gallery|video/file|m/image|m/video|m/jpeg)/" + _ID)
_ID_KEYS = {"image_id": "image", "imageId": "image", "video_id": "video", "videoId": "video",
            "media_id": "", "mediaId": ""}

_STATUS_TTL = 60.0
_status_cache: dict = {"at": 0.0, "value": None, "store": None}
_lock = threading.Lock()


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# reference extraction
# --------------------------------------------------------------------------- #
def references(value: Any) -> dict:
    """``{media_id: kind}`` for every media reference inside a JSON-like value; kind
    is ``"image"``, ``"video"`` or ``""`` (unknown)."""
    from .gallery import clean_id

    out: dict = {}

    def note(mid: Optional[str], kind: str) -> None:
        if mid and (mid not in out or not out[mid]):
            out[mid] = kind

    def walk(v: Any, key: str = "") -> None:
        if isinstance(v, dict):
            if v.get("type") in ("image", "video") and isinstance(v.get("id"), str):
                note(clean_id(v["id"]), v["type"])          # a bare media ref {"id", "type"}
            for k, x in v.items():
                walk(x, str(k))
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x, key)
        elif isinstance(v, str):
            for m in _REF_RE.finditer(v):
                route = m.group(1)
                note(clean_id(m.group(2)), "video" if route.endswith("video") or route == "video/file" else "image")
            if key in _ID_KEYS:
                note(clean_id(v), _ID_KEYS[key])

    walk(value)
    return out


def tenants() -> list[str]:
    """Every account id the platform knows about, plus the house workspace."""
    from .store.records import HOUSE, PLATFORM

    s = _store()
    ids = {HOUSE}
    for fn, key in (("list_accounts", "id"), ("list_subscriptions", "accountId"), ("list_users", "accountId")):
        try:
            for r in getattr(s, fn)() or []:
                v = str((r or {}).get(key) or "").strip().lower()
                if v:
                    ids.add(v)
        except Exception as e:
            _log.warning("tenant list %s failed: %s", fn, type(e).__name__)
    ids.discard(PLATFORM)
    return sorted(ids)


def _dump(obj: Any) -> Any:
    dump = getattr(obj, "model_dump", None)
    return dump(mode="json") if dump else obj


def _tenant_values(aid: str, truncated: Optional[list] = None) -> Iterable[tuple]:
    """``(source, value)`` for every stored value of the tenant that may hold a media
    reference. A record collection that filled the store's page is appended to
    ``truncated`` (its older rows were not read)."""
    s = _store()
    for fn in ("list_campaigns", "list_adsets", "list_brands"):
        try:
            for obj in getattr(s, fn)(account_id=aid) or []:
                yield fn, _dump(obj)
        except Exception as e:
            _log.warning("legacy media scan: %s(%s) failed: %s", fn, aid, type(e).__name__)
    for coll in REF_COLLECTIONS:
        try:
            rows = s.list_records(coll, aid, limit=LIST_CAP)
        except Exception as e:
            _log.warning("legacy media scan: %s(%s) failed: %s", coll, aid, type(e).__name__)
            if truncated is not None:
                truncated.append(coll)            # unread: as uncertain as a cut-off page
            continue
        if truncated is not None and len(rows or []) >= LIST_CAP:
            truncated.append(coll)
        for r in rows or []:
            if coll == "media" and r.get("id"):     # the tenant's own media index: a strong claim
                yield coll, {("video_id" if r.get("kind") == "video" else "image_id"): r["id"]}
            yield coll, r


def tenant_scan(aid: str) -> dict:
    """``{"refs": {media_id: {"kind", "trusted"}}, "truncated": [collection]}`` for one
    tenant. ``trusted``: at least one reference came from :data:`TRUSTED_SOURCES`."""
    out: dict = {}
    truncated: list = []
    for src, v in _tenant_values(aid, truncated):
        for mid, kind in references(v).items():
            cur = out.setdefault(mid, {"kind": "", "trusted": False})
            cur["kind"] = cur["kind"] or kind
            cur["trusted"] = cur["trusted"] or src in TRUSTED_SOURCES
    return {"refs": out, "truncated": truncated}


def tenant_references(aid: str) -> dict:
    """``{media_id: kind}`` for every media reference in the tenant's stored data."""
    return {mid: r["kind"] for mid, r in tenant_scan(aid)["refs"].items()}


# --------------------------------------------------------------------------- #
# status
# --------------------------------------------------------------------------- #
def status(*, cached: bool = False) -> Optional[dict]:
    """The last migration status record, or None if the migration never ran. With
    ``cached`` the value is reused for up to a minute (the media serve path)."""
    from .store.records import PLATFORM

    now = time.monotonic()
    s = _store()
    key = (type(s).__name__, str(getattr(s, "root", "") or getattr(s, "url", "")))
    if (cached and _status_cache["at"] and _status_cache["store"] == key
            and now - _status_cache["at"] < _STATUS_TTL):
        return _status_cache["value"]
    rec = s.get_record(STATUS, STATUS_RID, PLATFORM)
    with _lock:
        _status_cache.update(at=now, value=rec, store=key)
    return rec


def invalidate() -> None:
    with _lock:
        _status_cache.update(at=0.0, value=None, store=None)


def _write_status(rec: dict) -> dict:
    from .store.records import PLATFORM

    out = _store().put_record(STATUS, STATUS_RID, rec, PLATFORM)
    invalidate()
    return out


def report() -> dict:
    """What ``/ops/readyz`` shows: the remaining count and whether legacy media is served."""
    from . import gallery

    try:
        st = status()
    except Exception as e:
        return {"remaining": None, "complete": False, "serving": gallery.legacy_media_served(),
                "error": type(e).__name__}
    st = st or {}
    return {"remaining": st.get("remaining") if st.get("complete") else None,
            "complete": bool(st.get("complete")), "claimed": int(st.get("claimed") or 0),
            "conflicts": int(st.get("conflicts") or 0), "unverified": int(st.get("unverified") or 0),
            "missing": int(st.get("missing") or 0),
            "tenants": int(st.get("tenants") or 0), "finishedAt": st.get("finishedAt"),
            "truncated": st.get("truncated") if st.get("complete") else None,
            "serving": gallery.legacy_media_served()}


def safe_to_stop_serving(st: Optional[dict]) -> bool:
    """Whether a status lets the server stop serving unowned media by itself: a
    complete run with nothing remaining whose scan read every row (``truncated`` 0;
    a status written before truncation was recorded does not qualify)."""
    st = st or {}
    return bool(st.get("complete")) and int(st.get("remaining") or 0) == 0 \
        and "truncated" in st and int(st.get("truncated") or 0) == 0


# --------------------------------------------------------------------------- #
# the run
# --------------------------------------------------------------------------- #
def _bytes_kind(mid: str, kind: str) -> tuple[Optional[str], int]:
    """(kind, size) when the media's bytes still exist, else (None, 0)."""
    from . import gallery

    order = [kind] if kind in ("image", "video") else ["image", "video"]
    for k in order:
        data = gallery.load_video(mid) if k == "video" else gallery.load_image(mid)
        if data:
            return k, len(data)
    return None, 0


def _scan(*, dry_run: bool, max_tenants: Optional[int]) -> dict:
    """Phase 1. Returns ``{"tenants", "scanned", "pending": {id: {accounts, kind}} (dry run)}``."""
    from . import gallery
    from .store.records import PLATFORM

    s = _store()
    prog = (None if dry_run else s.get_record(MIGRATIONS, PROGRESS_RID, PLATFORM)) or {}
    done = set(prog.get("tenantsDone") or [])
    cut = set(prog.get("truncated") or [])
    pending: dict = {}
    all_tenants = tenants()
    scanned = 0
    for aid in all_tenants:
        if aid in done:
            continue
        if max_tenants is not None and scanned >= max_tenants:
            break
        sc = tenant_scan(aid)
        for mid, ref in sc["refs"].items():
            kind, trusted = ref.get("kind") or "", bool(ref.get("trusted"))
            try:
                if gallery.owner_lookup(mid)[0]:
                    continue                                  # owned already (or no longer legacy)
            except gallery.OwnerLookupError:
                raise RuntimeError("the store is unavailable; nothing was changed for this tenant") from None
            if dry_run:
                p = pending.setdefault(mid, {"accounts": [], "trusted": [], "kind": ""})
                if aid not in p["accounts"]:
                    p["accounts"].append(aid)
                if trusted and aid not in p["trusted"]:
                    p["trusted"].append(aid)
                p["kind"] = p["kind"] or kind
                continue
            cur = s.get_record(REFS, mid, PLATFORM) or {}
            accts = sorted(set(cur.get("accounts") or []) | {aid})
            tr = sorted(set(cur.get("trusted") or []) | ({aid} if trusted else set()))
            s.put_record(REFS, mid, {"accounts": accts, "trusted": tr, "kind": cur.get("kind") or kind}, PLATFORM)
        cut |= {f"{aid}:{c}" for c in sc["truncated"]}
        scanned += 1
        done.add(aid)
        if not dry_run:
            s.put_record(MIGRATIONS, PROGRESS_RID, {**{k: v for k, v in prog.items() if k not in
                         ("id", "accountId", "updatedAt")}, "tenantsDone": sorted(done),
                         "truncated": sorted(cut), "startedAt": prog.get("startedAt") or _now_iso()}, PLATFORM)
    return {"tenants": len(all_tenants), "scanned": scanned, "done": len(done & set(all_tenants)),
            "finished_scan": not (set(all_tenants) - done), "pending": pending, "truncated": sorted(cut)}


def _claim_one(mid: str, rec: dict, counts: dict, *, dry_run: bool, accept_unverified: bool = False) -> None:
    from . import gallery
    from .store.records import PLATFORM

    accts = sorted(set(rec.get("accounts") or []))
    if gallery.owner_lookup(mid)[0]:
        counts["already"] += 1
    elif len(accts) != 1:
        counts["conflicts"] += 1
        if not dry_run:
            _store().put_record(CONFLICTS, mid, {"accounts": accts, "kind": rec.get("kind") or "",
                                                 "reason": "shared"}, PLATFORM)
    elif accts[0] not in (rec.get("trusted") or []) and not accept_unverified:
        # only user-written records refer to it: anyone could have pasted the id there
        counts["unverified"] += 1
        if not dry_run:
            _store().put_record(CONFLICTS, mid, {"accounts": accts, "kind": rec.get("kind") or "",
                                                 "reason": "unverified"}, PLATFORM)
    else:
        kind, size = _bytes_kind(mid, rec.get("kind") or "")
        if kind is None:
            counts["missing"] += 1
        else:
            counts["claimed"] += 1
            if not dry_run:
                gallery.record_owner(mid, kind, accts[0], size)
                if not gallery.owner_lookup(mid)[0]:
                    raise RuntimeError("could not record the media owner; the run stopped and can be resumed")
    if not dry_run:
        _store().delete_record(REFS, mid, PLATFORM)


def _open_conflict_counts() -> tuple[int, int]:
    """(open, of which unverified): conflicts still unowned (an operator may have
    resolved some with :func:`assign` or an ``accept_unverified`` run)."""
    from . import gallery
    from .store.records import PLATFORM

    n = unv = 0
    for r in _store().list_records(CONFLICTS, PLATFORM, limit=1000) or []:
        if not gallery.owner_lookup(r["id"])[0]:
            n += 1
            unv += r.get("reason") == "unverified"
    return n, unv


def _open_conflicts() -> int:
    return _open_conflict_counts()[0]


def run(*, dry_run: bool = False, max_tenants: Optional[int] = None, restart: bool = False,
        accept_unverified: bool = False) -> dict:
    """Run (or resume) the migration. ``max_tenants`` bounds one call's scan (the
    next call resumes); ``restart`` forgets the scan progress and rescans every
    tenant (idempotent: owned ids are skipped). ``accept_unverified`` (an operator
    decision after reviewing :func:`conflicts`): also give an id referred to by one
    tenant only from user-written records to that tenant. Returns the summary; when
    the scan has covered every tenant and the claim phase finished, the status is
    written."""
    from .store.records import PLATFORM

    s = _store()
    if restart and not dry_run:
        s.delete_record(MIGRATIONS, PROGRESS_RID, PLATFORM)
    sc = _scan(dry_run=dry_run, max_tenants=max_tenants)
    counts = {"claimed": 0, "conflicts": 0, "unverified": 0, "missing": 0, "already": 0}
    if dry_run:
        for mid, rec in sorted(sc["pending"].items()):
            _claim_one(mid, rec, counts, dry_run=True, accept_unverified=accept_unverified)
        remaining = counts["claimed"] + counts["conflicts"] + counts["unverified"]
        return {"dry_run": True, "tenants": sc["tenants"], "scanned": sc["scanned"], **counts,
                "remaining": remaining, "truncated": len(sc["truncated"])}
    if not sc["finished_scan"]:
        return {"dry_run": False, "complete": False, "tenants": sc["tenants"], "scanned": sc["scanned"],
                "done": sc["done"], "note": "scan not finished; run again to resume"}
    while True:                                   # claim phase, in batches (each claimed ref is deleted)
        batch = s.list_records(REFS, PLATFORM, limit=1000) or []
        if not batch:
            break
        for r in batch:
            _claim_one(r["id"], r, counts, dry_run=False, accept_unverified=accept_unverified)
    remaining, unverified = _open_conflict_counts()
    prev = s.get_record(STATUS, STATUS_RID, PLATFORM) or {}
    st = {"complete": True, "remaining": remaining, "conflicts": remaining - unverified, "unverified": unverified,
          "claimed": int(prev.get("claimed") or 0) + counts["claimed"] if prev.get("complete") else counts["claimed"],
          "missing": counts["missing"], "tenants": sc["tenants"], "truncated": len(sc["truncated"]),
          "truncatedSample": sc["truncated"][:20], "finishedAt": _now_iso()}
    _write_status(st)
    s.delete_record(MIGRATIONS, PROGRESS_RID, PLATFORM)   # the next run is a fresh (idempotent) rescan
    _log.info("legacy media migration: claimed=%s conflicts=%s unverified=%s missing=%s tenants=%s truncated=%s",
              counts["claimed"], remaining - unverified, unverified, counts["missing"], sc["tenants"],
              len(sc["truncated"]))
    return {"dry_run": False, **st, "this_run": counts}


def conflicts() -> list[dict]:
    from . import gallery
    from .store.records import PLATFORM

    return [{"media_id": r["id"], "accounts": r.get("accounts") or [], "kind": r.get("kind") or "",
             "reason": r.get("reason") or "shared"}
            for r in (_store().list_records(CONFLICTS, PLATFORM, limit=1000) or [])
            if not gallery.owner_lookup(r["id"])[0]]


def assign(media_id: str, account_id: str) -> dict:
    """Operator resolution of a conflict: make ``account_id`` the owner of ``media_id``.
    Refuses an id that is already owned. Updates the status's remaining count."""
    from . import gallery
    from .store.records import PLATFORM, norm_account

    mid = gallery.clean_id(media_id)
    if not mid:
        raise ValueError("invalid media id")
    aid = norm_account(account_id)
    found, owner = gallery.owner_lookup(mid)
    if found:
        raise ValueError(f"media is already owned by {owner}")
    rec = _store().get_record(CONFLICTS, mid, PLATFORM) or {}
    kind, size = _bytes_kind(mid, rec.get("kind") or "")
    if kind is None:
        raise ValueError("media bytes not found")
    gallery.record_owner(mid, kind, aid, size)
    _store().delete_record(CONFLICTS, mid, PLATFORM)
    st = status() or {}
    if st.get("complete"):
        left, unv = _open_conflict_counts()
        _write_status({**{k: v for k, v in st.items() if k not in ("id", "accountId", "updatedAt")},
                       "remaining": left, "conflicts": left - unv, "unverified": unv})
    return {"media_id": mid, "owner": aid}

