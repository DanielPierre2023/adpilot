"""Tenant-scoped records and atomic counters — the generic persistence contract.

Every new feature stores its data through these few methods on :class:`Store`
instead of inventing a settings-KV prefix. A *record* lives in a named
*collection*, has an id (``rid``) unique within (account, collection), and belongs
to exactly one account. A *counter* is a numeric field on (account, collection,
rid) that is changed atomically.

    store.put_record(collection, rid, data, account_id)          -> dict
    store.get_record(collection, rid, account_id)                -> dict | None
    store.list_records(collection, account_id, where=None, limit=200) -> list[dict]
    store.delete_record(collection, rid, account_id)             -> bool
    store.list_all_records(collection, where=None, limit=200)    -> list[dict]   # platform-internal
    store.add_counter(collection, rid, field, delta, account_id, floor=None) -> number
    store.set_counter(collection, rid, field, value, account_id, only_if_absent=False) -> number
    store.get_counters(collection, rid, account_id)              -> dict[field, number]
    store.draw_down(collection, rid, fields, amount, account_id) -> dict[field, taken]

Rules (enforced by :func:`norm_account`, :func:`check_collection`, :func:`check_rid`):

* ``account_id`` is REQUIRED and explicit. It is never taken from the request
  context here — the caller decides whose data it is. ``None`` means the house
  workspace (``"default"``). Platform-global collections (e.g. ``stripe_events``)
  use :data:`PLATFORM` (``"__platform__"``).
* Collection names are ``[a-z][a-z0-9_]{0,47}``; record ids are
  ``[A-Za-z0-9_.:-]{1,128}`` (no slashes, so they are safe as file names).
* A returned record is ``{**data, "id": rid, "accountId": account, "updatedAt": epoch_s}``;
  those three keys are reserved and overwritten on write.
* ``where`` is an equality filter on top-level fields; ``limit`` is capped at
  :data:`MAX_LIMIT`. Lists are newest-first (``updatedAt`` descending).
* ``add_counter`` raises :class:`InsufficientBalance` when the result would fall
  below ``floor`` (and changes nothing). ``draw_down`` takes ``amount`` from the
  fields in order (each floored at 0) and raises :class:`InsufficientBalance` if
  their sum is short. Both are atomic: a Convex mutation is a serializable
  transaction; the JSON store holds a process lock plus an ``fcntl`` file lock.

``list_all_records`` crosses accounts. It exists for platform-internal runners
(job queue, post scheduler, admin console) and must never be fed from a tenant
request without an explicit platform-admin check.
"""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Iterable, Optional

PLATFORM = "__platform__"
HOUSE = "default"
# the platform's shared presenter cast: records and portraits every tenant may *view*
# (never write). A reserved owner, not an account anyone can sign in to.
HOUSE_CAST = "housecast"
DEFAULT_LIMIT = 200
MAX_LIMIT = 1000
RESERVED = ("id", "accountId", "updatedAt")

_COLL_RE = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
_RID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_ACCT_RE = re.compile(r"^[a-z0-9_-]{1,64}$")
_FIELD_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")


class InsufficientBalance(Exception):
    """A counter change would take the value below its floor. Nothing was changed."""

    def __init__(self, message: str = "insufficient balance", *, available: Any = None):
        super().__init__(message)
        self.available = available


class RecordError(ValueError):
    """An invalid collection / record id / account / field name."""


def norm_account(account_id: Optional[str]) -> str:
    """The explicit account a record belongs to. ``None`` / empty → house workspace."""
    a = (account_id or "").strip().lower() or HOUSE
    if a == PLATFORM:
        return a
    if not _ACCT_RE.match(a):
        raise RecordError(f"invalid account id {account_id!r}")
    return a


def check_collection(collection: str) -> str:
    if not isinstance(collection, str) or not _COLL_RE.match(collection):
        raise RecordError(f"invalid collection name {collection!r}")
    return collection


def check_rid(rid: str) -> str:
    if not isinstance(rid, str) or not _RID_RE.match(rid) or rid in (".", ".."):
        raise RecordError(f"invalid record id {rid!r}")
    return rid


def check_field(field: str) -> str:
    if not isinstance(field, str) or not _FIELD_RE.match(field):
        raise RecordError(f"invalid counter field {field!r}")
    return field


def clamp_limit(limit: Optional[int]) -> int:
    try:
        n = int(limit) if limit is not None else DEFAULT_LIMIT
    except (TypeError, ValueError):
        n = DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, n))


def stamp(data: dict, rid: str, account: str) -> dict:
    out = {k: v for k, v in dict(data or {}).items() if k not in RESERVED}
    out["id"] = rid
    out["accountId"] = account
    out["updatedAt"] = time.time()
    return out


def matches(rec: dict, where: Optional[dict]) -> bool:
    if not where:
        return True
    return all(rec.get(k) == v for k, v in where.items())


def newest_first(rows: Iterable[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: float(r.get("updatedAt") or 0), reverse=True)


def apply_add(cur: dict, field: str, delta: float, floor: Optional[float]) -> float:
    """Pure counter arithmetic shared by the stores (mutates ``cur``)."""
    new = (cur.get(field) or 0) + delta
    if floor is not None and new < floor:
        raise InsufficientBalance(f"insufficient balance in {field}", available=cur.get(field) or 0)
    cur[field] = new
    return new


def apply_draw_down(cur: dict, fields: list[str], amount: float) -> dict:
    """Take ``amount`` from ``fields`` in order, each floored at 0 (mutates ``cur``)."""
    if amount < 0:
        raise RecordError("draw_down amount must be >= 0")
    avail = sum(max(0, cur.get(f) or 0) for f in fields)
    if avail < amount:
        raise InsufficientBalance("insufficient balance", available=avail)
    taken: dict = {}
    left = amount
    for f in fields:
        have = max(0, cur.get(f) or 0)
        t = min(have, left)
        if t:
            cur[f] = (cur.get(f) or 0) - t
        taken[f] = t
        left -= t
    return taken


# --------------------------------------------------------------------------- #
# Default implementation on top of the settings KV — for custom stores that only
# implement get/set/list/delete_setting. Process-locked (not cross-process atomic);
# JSONStore and ConvexStore override every method with a real implementation.
# --------------------------------------------------------------------------- #
_KV_LOCK = threading.RLock()
_REC = "__rec__"
_CTR = "__ctr__"


class KVRecordsMixin:
    def _rk(self, collection: str, rid: str, account: str) -> str:
        return f"{_REC}{account}::{collection}::{rid}"

    def _ck(self, collection: str, rid: str, account: str) -> str:
        return f"{_CTR}{account}::{collection}::{rid}"

    def put_record(self, collection: str, rid: str, data: dict, account_id: Optional[str]) -> dict:
        a, c, r = norm_account(account_id), check_collection(collection), check_rid(rid)
        rec = stamp(data, r, a)
        self.set_setting(self._rk(c, r, a), json.dumps(rec))  # type: ignore[attr-defined]
        return rec

    def get_record(self, collection: str, rid: str, account_id: Optional[str]) -> Optional[dict]:
        a, c, r = norm_account(account_id), check_collection(collection), check_rid(rid)
        v = self.get_setting(self._rk(c, r, a))  # type: ignore[attr-defined]
        try:
            rec = json.loads(v) if isinstance(v, str) else v
        except Exception:
            return None
        return rec if isinstance(rec, dict) else None

    def _kv_scan(self, collection: str, account: Optional[str]) -> list[dict]:
        pre = f"{_REC}{account}::{collection}::" if account else _REC
        out = []
        for k, v in (self.list_settings() or {}).items():  # type: ignore[attr-defined]
            if not (isinstance(k, str) and k.startswith(pre)):
                continue
            if account is None and not k.split("::")[1:2] == [collection]:
                continue
            try:
                rec = json.loads(v) if isinstance(v, str) else v
            except Exception:
                continue
            if isinstance(rec, dict):
                out.append(rec)
        return out

    def list_records(self, collection: str, account_id: Optional[str], where: Optional[dict] = None,
                     limit: Optional[int] = DEFAULT_LIMIT) -> list[dict]:
        a, c = norm_account(account_id), check_collection(collection)
        rows = [r for r in self._kv_scan(c, a) if matches(r, where)]
        return newest_first(rows)[: clamp_limit(limit)]

    def list_all_records(self, collection: str, where: Optional[dict] = None,
                         limit: Optional[int] = DEFAULT_LIMIT) -> list[dict]:
        c = check_collection(collection)
        rows = [r for r in self._kv_scan(c, None) if matches(r, where)]
        return newest_first(rows)[: clamp_limit(limit)]

    def delete_record(self, collection: str, rid: str, account_id: Optional[str]) -> bool:
        a, c, r = norm_account(account_id), check_collection(collection), check_rid(rid)
        key = self._rk(c, r, a)
        if self.get_setting(key) is None:  # type: ignore[attr-defined]
            return False
        self.delete_setting(key)  # type: ignore[attr-defined]
        return True

    def _ctr_rw(self, collection, rid, account_id, fn):
        a, c, r = norm_account(account_id), check_collection(collection), check_rid(rid)
        key = self._ck(c, r, a)
        with _KV_LOCK:
            raw = self.get_setting(key)  # type: ignore[attr-defined]
            try:
                cur = json.loads(raw) if raw else {}
            except Exception:
                cur = {}
            out = fn(cur)
            self.set_setting(key, json.dumps(cur))  # type: ignore[attr-defined]
            return out

    def get_counters(self, collection: str, rid: str, account_id: Optional[str]) -> dict:
        a, c, r = norm_account(account_id), check_collection(collection), check_rid(rid)
        raw = self.get_setting(self._ck(c, r, a))  # type: ignore[attr-defined]
        try:
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def add_counter(self, collection: str, rid: str, field: str, delta: float,
                    account_id: Optional[str], floor: Optional[float] = None) -> float:
        check_field(field)
        return self._ctr_rw(collection, rid, account_id, lambda cur: apply_add(cur, field, delta, floor))

    def set_counter(self, collection: str, rid: str, field: str, value: float,
                    account_id: Optional[str], only_if_absent: bool = False) -> float:
        check_field(field)

        def _set(cur):
            if only_if_absent and field in cur:
                return cur[field]
            cur[field] = value
            return value
        return self._ctr_rw(collection, rid, account_id, _set)

    def draw_down(self, collection: str, rid: str, fields: list[str], amount: float,
                  account_id: Optional[str]) -> dict:
        for f in fields:
            check_field(f)
        return self._ctr_rw(collection, rid, account_id, lambda cur: apply_draw_down(cur, list(fields), amount))
