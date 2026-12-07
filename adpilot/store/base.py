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

from ..models import AdSet, Campaign, Metrics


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

    # -- metrics ----------------------------------------------------------- #
    def record_metrics(self, campaign_id: str, metrics: Metrics) -> None:
        camp = self.get_campaign(campaign_id)
        if camp:
            camp.metrics = metrics
            self.save_campaign(camp)
