"""Default JSON-file store — zero-infrastructure persistence.

Good enough for local runs, demos and small production loads. Swap for a real DB
by implementing :class:`~adpilot.store.base.Store` (see its docstring).
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from ..config import get_settings
from ..models import AdSet, BrandProfile, Campaign, slugify
from . import records as _rec
from .base import Store

try:  # POSIX advisory file lock: makes counter read-modify-write atomic across processes
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows dev boxes: the process lock still applies
    _fcntl = None

_RLOCK = threading.RLock()


class JSONStore(Store):
    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = Path(root or get_settings().data_dir)
        self.campaigns_dir = self.root / "campaigns"
        self.adsets_dir = self.root / "adsets"
        self.brands_dir = self.root / "brands"
        self.campaigns_dir.mkdir(parents=True, exist_ok=True)
        self.adsets_dir.mkdir(parents=True, exist_ok=True)
        self.brands_dir.mkdir(parents=True, exist_ok=True)

    def _child(self, directory: Path, name: str) -> Path:
        """A file path strictly inside `directory`. Rejects any name (slug / id /
        brand) that would escape it — defense-in-depth against path traversal, so
        the store can never read or write outside its own folders."""
        p = (directory / name).resolve()
        if directory.resolve() != p.parent:
            raise ValueError(f"unsafe store path: {name!r}")
        return p

    @staticmethod
    def _norm_aid(account_id: Optional[str]) -> str:
        if account_id is None:   # fall back to the current request's tenant
            from .. import request_ctx
            account_id = request_ctx.get_account()
        a = (account_id or "default").strip().lower() or "default"
        if "/" in a or "\\" in a or a in (".", ".."):   # path-safe account segment
            a = "default"
        return a

    def _acct_dir(self, base: Path, account_id: Optional[str]) -> Path:
        """A per-account subfolder of `base` (so one tenant's files never mix with
        another's). Created on demand; the segment is sanitised against traversal."""
        d = base / self._norm_aid(account_id)
        d.mkdir(parents=True, exist_ok=True)
        return d

    # -- campaigns ---------------------------------------------------------- #
    def save_campaign(self, campaign: Campaign, account_id: Optional[str] = None) -> None:
        path = self._child(self._acct_dir(self.campaigns_dir, account_id), f"{campaign.id}.json")
        path.write_text(campaign.model_dump_json(indent=2), encoding="utf-8")

    def get_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> Optional[Campaign]:
        path = self._child(self._acct_dir(self.campaigns_dir, account_id), f"{campaign_id}.json")
        if not path.exists():
            return None
        return Campaign.model_validate_json(path.read_text(encoding="utf-8"))

    def list_campaigns(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[Campaign]:
        out = []
        for p in sorted(self._acct_dir(self.campaigns_dir, account_id).glob("*.json")):
            c = Campaign.model_validate_json(p.read_text(encoding="utf-8"))
            if brand is None or c.brand == brand:
                out.append(c)
        return out

    # -- ad sets ------------------------------------------------------------ #
    def save_adset(self, adset: AdSet, account_id: Optional[str] = None) -> str:
        aid = uuid.uuid4().hex[:12]
        path = self._child(self._acct_dir(self.adsets_dir, account_id),
                           f"{slugify(adset.brand or 'brand')}_{aid}.json")
        path.write_text(adset.model_dump_json(indent=2), encoding="utf-8")
        return aid

    def list_adsets(self, brand: Optional[str] = None, account_id: Optional[str] = None) -> list[AdSet]:
        out = []
        for p in sorted(self._acct_dir(self.adsets_dir, account_id).glob("*.json")):
            a = AdSet.model_validate_json(p.read_text(encoding="utf-8"))
            if brand is None or a.brand == brand:
                out.append(a)
        return out

    def delete_adset(self, brand: str, created_at: str, account_id: Optional[str] = None) -> bool:
        went = False
        for p in sorted(self._acct_dir(self.adsets_dir, account_id).glob("*.json")):
            a = AdSet.model_validate_json(p.read_text(encoding="utf-8"))
            if a.brand == brand and (a.created_at.isoformat() if a.created_at else "") == created_at:
                p.unlink()
                went = True
        return went

    def delete_campaign(self, campaign_id: str, account_id: Optional[str] = None) -> bool:
        path = self._child(self._acct_dir(self.campaigns_dir, account_id), f"{campaign_id}.json")
        if not path.exists():
            return False
        path.unlink()
        return True

    # -- brands ------------------------------------------------------------- #
    def save_brand(self, brand: BrandProfile, account_id: Optional[str] = None) -> None:
        path = self._child(self._acct_dir(self.brands_dir, account_id), f"{slugify(brand.slug)}.json")
        path.write_text(brand.model_dump_json(indent=2), encoding="utf-8")

    def get_brand(self, slug: str, account_id: Optional[str] = None) -> Optional[BrandProfile]:
        path = self._child(self._acct_dir(self.brands_dir, account_id), f"{slugify(slug)}.json")
        if not path.exists():
            return None
        return BrandProfile.model_validate_json(path.read_text(encoding="utf-8"))

    def list_brands(self, account_id: Optional[str] = None) -> list[BrandProfile]:
        out = []
        for p in sorted(self._acct_dir(self.brands_dir, account_id).glob("*.json")):
            out.append(BrandProfile.model_validate_json(p.read_text(encoding="utf-8")))
        return out

    def delete_brand(self, slug: str, account_id: Optional[str] = None) -> None:
        path = self._child(self._acct_dir(self.brands_dir, account_id), f"{slugify(slug)}.json")
        if path.exists():
            path.unlink()

    # -- settings ----------------------------------------------------------- #
    def _settings_path(self) -> Path:
        return self.root / "settings.json"

    def _load_settings(self) -> dict:
        p = self._settings_path()
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _write_settings(self, data: dict) -> None:
        """Write the settings file atomically (temp file + os.replace). A concurrent
        reader therefore always sees a complete file — the old one or the new one,
        never a half-written/truncated one. This is what keeps a settings read-
        modify-write (e.g. credit metering) from losing keys or resetting a counter
        under load; the write itself is still serialised by the caller's lock."""
        p = self._settings_path()
        text = json.dumps(data, indent=2)
        fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, p)                 # atomic rename on POSIX & Windows
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def get_setting(self, key: str) -> Optional[str]:
        return self._load_settings().get(key)

    def set_setting(self, key: str, value: str) -> None:
        data = self._load_settings()
        data[key] = value
        self._write_settings(data)

    def list_settings(self) -> dict:
        return self._load_settings()

    def delete_setting(self, key: str) -> None:
        data = self._load_settings()
        if key in data:
            data.pop(key, None)
            self._write_settings(data)

    # -- generic tenant-scoped records + atomic counters ------------------- #
    # Layout: <root>/records/<account>/<collection>/<rid>.json and
    #         <root>/counters/<account>/<collection>/<rid>.json ({field: number}).
    # Names are validated by records.py (no slashes / dots-only), and _child()
    # re-checks every path stays inside its folder.
    @contextmanager
    def _locked(self):
        """Process lock + exclusive fcntl lock on <root>/.records.lock, so a counter
        read-modify-write is atomic across threads AND processes sharing the dir."""
        with _RLOCK:
            if _fcntl is None:
                yield
                return
            self.root.mkdir(parents=True, exist_ok=True)
            with open(self.root / ".records.lock", "a+") as fh:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)

    def _rec_dir(self, kind: str, account: str, collection: str, create: bool = True) -> Path:
        base = self.root / kind
        d = self._child(base, account) / collection
        if create:
            d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _write_json_atomic(path: Path, data) -> None:
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".rec-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    @staticmethod
    def _read_json(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None


    def _control_state(self, aid):
        path = self._child(self._rec_dir("records", _rec.norm_account(aid), "tool_control"), "ledger.json")
        # Never interpret a damaged ledger as an unused budget.
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not isinstance(state, dict):
            raise ValueError("invalid tool ledger")
        return path, state

    def control_read(self, aid, rid):
        return self._control_state(aid)[1].get(_rec.check_rid(rid), {})

    def control_commit(self, aid, rows, expires=None):
        import time

        if not 1 <= len(rows) <= 6 or len({r["rid"] for r in rows}) != len(rows):
            raise ValueError("invalid control transaction")
        with self._locked():
            path, state = self._control_state(aid)
            if expires is not None and time.time() >= expires:
                return False
            for row in rows:
                rid = _rec.check_rid(row["rid"])
                if state.get(rid, {}).get("seq", 0) != row["expected"]:
                    return False
                if "value" in row:
                    state[rid] = _rec.stamp({**row["value"], "seq": row["expected"] + 1},
                                            rid, _rec.norm_account(aid))
            self._write_json_atomic(path, state)
            return True

    def set_twin_framing(self, account_id, tid, look_id, result):
        """Like framing:annotate, never recreate or reorder a twin after a slow analysis."""
        from ..twin import framing

        aid, tid = _rec.norm_account(account_id), _rec.check_rid(tid)
        mid = result["imageId"]
        if not framing.current(result, mid) or aid in (_rec.PLATFORM, _rec.HOUSE_CAST):
            return False
        with self._locked():
            rec = self.get_record("twins", tid, aid)
            owner = self.get_record("media_owner", mid, _rec.PLATFORM) or {}
            if (not rec or rec.get("status") != "ready" or not (rec.get("consent") or {}).get("verifiedAt")
                    or owner.get("owner") != aid or owner.get("kind") != "image"):
                return False
            source = rec if look_id is None else next(
                (lk for lk in rec.get("looks", []) if lk.get("id") == look_id), None)
            if (not source or source.get("status", "ready") != "ready"
                    or source.get("portraitId" if look_id is None else "imageId") != mid):
                return False
            source["framing"] = {k: result[k] for k in ("imageId", "mode", "version")}
            path = self._child(self._rec_dir("records", aid, "twins"), f"{tid}.json")
            self._write_json_atomic(path, rec)
            return True

    def put_record(self, collection, rid, data, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        rec = _rec.stamp(data, r, a)
        path = self._child(self._rec_dir("records", a, c), f"{r}.json")
        with self._locked():
            self._write_json_atomic(path, rec)
        return rec

    def get_record(self, collection, rid, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        d = self.root / "records" / a / c
        if not d.is_dir():
            return None
        path = self._child(d, f"{r}.json")
        rec = self._read_json(path) if path.is_file() else None
        return rec if isinstance(rec, dict) else None

    def _scan(self, collection: str, accounts: list[str]) -> list[dict]:
        out = []
        for a in accounts:
            d = self.root / "records" / a / collection
            if not d.is_dir():
                continue
            for p in d.glob("*.json"):
                rec = self._read_json(p)
                if isinstance(rec, dict):
                    out.append(rec)
        return out

    def list_records(self, collection, account_id, where=None, limit=_rec.DEFAULT_LIMIT):
        a, c = _rec.norm_account(account_id), _rec.check_collection(collection)
        rows = [r for r in self._scan(c, [a]) if _rec.matches(r, where)]
        return _rec.newest_first(rows)[: _rec.clamp_limit(limit)]

    def list_all_records(self, collection, where=None, limit=_rec.DEFAULT_LIMIT):
        c = _rec.check_collection(collection)
        base = self.root / "records"
        accts = [p.name for p in base.iterdir() if p.is_dir()] if base.is_dir() else []
        rows = [r for r in self._scan(c, accts) if _rec.matches(r, where)]
        return _rec.newest_first(rows)[: _rec.clamp_limit(limit)]

    def delete_record(self, collection, rid, account_id):
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        d = self.root / "records" / a / c
        if not d.is_dir():
            return False
        path = self._child(d, f"{r}.json")
        with self._locked():
            if not path.is_file():
                return False
            path.unlink()
        return True

    def _ctr_path(self, collection, rid, account_id) -> Path:
        a, c, r = _rec.norm_account(account_id), _rec.check_collection(collection), _rec.check_rid(rid)
        return self._child(self._rec_dir("counters", a, c), f"{r}.json")

    def _ctr_rw(self, collection, rid, account_id, fn):
        path = self._ctr_path(collection, rid, account_id)
        with self._locked():
            cur = (self._read_json(path) if path.is_file() else None) or {}
            out = fn(cur)               # raises InsufficientBalance before any write
            self._write_json_atomic(path, cur)
            return out

    def get_counters(self, collection, rid, account_id):
        path = self._ctr_path(collection, rid, account_id)
        cur = self._read_json(path) if path.is_file() else None
        return cur if isinstance(cur, dict) else {}


    # -- GDPR erasure -------------------------------------------------------- #
    def purge_account(self, account_id: str) -> dict:
        import shutil

        a = _rec.norm_account(account_id)
        if a in (_rec.HOUSE, _rec.PLATFORM):
            raise ValueError("refusing to purge the house workspace or platform data")
        out = {}
        with self._locked():
            for name, base in (("brands", self.brands_dir), ("adCampaigns", self.campaigns_dir),
                               ("adSets", self.adsets_dir), ("records", self.root / "records"),
                               ("counters", self.root / "counters")):
                d = base / a
                n = 0
                if d.is_dir() and d.resolve().parent == base.resolve():
                    n = sum(1 for p in d.rglob("*") if p.is_file())
                    shutil.rmtree(d)
                out[name] = n
        return out

    def delete_media(self, media_ids: list) -> int:
        return 0      # local media files are removed by gallery.delete_local

def get_store() -> Store:
    """Return the configured store. Today: JSON. Point this at your DB store."""
    return JSONStore()
