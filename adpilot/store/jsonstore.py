"""Default JSON-file store — zero-infrastructure persistence.

Good enough for local runs, demos and small production loads. Swap for a real DB
by implementing :class:`~adpilot.store.base.Store` (see its docstring).
"""
from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from ..config import get_settings
from ..models import AdSet, BrandProfile, Campaign, slugify
from .base import Store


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


def get_store() -> Store:
    """Return the configured store. Today: JSON. Point this at your DB store."""
    return JSONStore()
