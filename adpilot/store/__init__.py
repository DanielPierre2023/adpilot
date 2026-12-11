"""Persistence layer. `get_store()` picks the backend from settings (json | convex)."""
from __future__ import annotations

from typing import Optional

from ..config import Settings, get_settings
from .base import Store
from .jsonstore import JSONStore
from .records import PLATFORM, InsufficientBalance, RecordError

__all__ = ["Store", "JSONStore", "get_store", "PLATFORM", "InsufficientBalance", "RecordError"]


def get_store(settings: Optional[Settings] = None) -> Store:
    settings = settings or get_settings()
    backend = (settings.store_backend or "json").lower()
    if backend == "convex":
        from .convex_store import ConvexStore

        return ConvexStore()
    return JSONStore()
