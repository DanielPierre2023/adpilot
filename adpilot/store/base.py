"""Storage interface — the single seam for persistence.

AdPilot never talks to a database directly; it talks to a :class:`Store`. The
default :class:`~adpilot.store.jsonstore.JSONStore` writes JSON files so the whole
system runs with zero infrastructure. To use your own database (Postgres,
Prisma/Planetscale, Supabase, Mongo, ...), implement this small interface against
it and pass it in — nothing else in the codebase changes.

That is exactly how you mount AdPilot inside the cyprus-lifestyle backend: write a
``PrismaStore`` / ``SupabaseStore`` and hand it to the API and autopilot.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from ..models import AdSet, BrandProfile, Campaign, Metrics


class Store(ABC):
    # -- campaigns ---------------------------------------------------------- #
    @abstractmethod
    def save_campaign(self, campaign: Campaign) -> None: ...

    @abstractmethod
    def get_campaign(self, campaign_id: str) -> Optional[Campaign]: ...

    @abstractmethod
    def list_campaigns(self, brand: Optional[str] = None) -> list[Campaign]: ...

    # -- ad sets (generated creatives+copy) -------------------------------- #
    @abstractmethod
    def save_adset(self, adset: AdSet) -> str: ...

    @abstractmethod
    def list_adsets(self, brand: Optional[str] = None) -> list[AdSet]: ...

    # -- brands (dynamic, runtime-editable) -------------------------------- #
    # Default no-op implementations so a custom store that only cares about
    # campaigns/ad sets still works; list_brands() returning [] makes the
    # yaml+store merge in config.load_brands() a safe no-op.
    def save_brand(self, brand: BrandProfile) -> None:
        raise NotImplementedError("this store does not support dynamic brands")

    def get_brand(self, slug: str) -> Optional[BrandProfile]:
        return None

    def list_brands(self) -> list[BrandProfile]:
        return []

    def delete_brand(self, slug: str) -> None:
        raise NotImplementedError("this store does not support dynamic brands")

    # -- settings / secrets (API keys etc., set from the admin UI) ---------- #
    # Default no-ops so a custom store still works; JSONStore/ConvexStore persist.
    def get_setting(self, key: str) -> Optional[str]:
        return None

    def set_setting(self, key: str, value: str) -> None:
        raise NotImplementedError("this store does not support settings")

    def list_settings(self) -> dict:
        return {}

    def delete_setting(self, key: str) -> None:
        pass

    # -- metrics ----------------------------------------------------------- #
    def record_metrics(self, campaign_id: str, metrics: Metrics) -> None:
        camp = self.get_campaign(campaign_id)
        if camp:
            camp.metrics = metrics
            self.save_campaign(camp)
