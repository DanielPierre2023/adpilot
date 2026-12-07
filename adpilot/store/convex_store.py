"""Convex-backed store.

Implements the :class:`Store` interface against a Convex deployment via the
official ``convex`` Python client, calling the functions in ``convex/ads.ts``.

Setup:
    pip install convex
    export ADPILOT_STORE=convex
    export CONVEX_URL="https://<your-deployment>.convex.cloud"
    # optional, for authenticated server-side writes:
    export CONVEX_AUTH_TOKEN="..."

The client is imported lazily so the package installs and runs without Convex
unless you actually select it.
"""
from __future__ import annotations

import os
from typing import Optional

from ..config import get_settings
from ..models import AdSet, BrandProfile, Campaign
from .base import Store


class ConvexStore(Store):
    def __init__(self, url: Optional[str] = None, auth_token: Optional[str] = None):
        try:
            from convex import ConvexClient
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Convex store needs the client: pip install convex") from e

        self.url = url or get_settings().convex_url or os.environ.get("CONVEX_URL", "")
        if not self.url:
            raise RuntimeError("CONVEX_URL is not set")
        self.client = ConvexClient(self.url)
        token = auth_token or os.environ.get("CONVEX_AUTH_TOKEN")
        if token:
            self.client.set_auth(token)

    @staticmethod
    def _brand_args(brand: Optional[str]) -> dict:
        return {} if brand is None else {"brand": brand}

    # -- campaigns ---------------------------------------------------------- #
    def save_campaign(self, campaign: Campaign) -> None:
        self.client.mutation("ads:saveCampaign", {"campaign": campaign.model_dump(mode="json")})

    def get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        row = self.client.query("ads:getCampaign", {"id": campaign_id})
        return Campaign.model_validate(row) if row else None

    def list_campaigns(self, brand: Optional[str] = None) -> list[Campaign]:
        rows = self.client.query("ads:listCampaigns", self._brand_args(brand)) or []
        return [Campaign.model_validate(r) for r in rows]

    # -- ad sets ------------------------------------------------------------ #
    def save_adset(self, adset: AdSet) -> str:
        return self.client.mutation("ads:saveAdset", {"adset": adset.model_dump(mode="json")})

    def list_adsets(self, brand: Optional[str] = None) -> list[AdSet]:
        rows = self.client.query("ads:listAdsets", self._brand_args(brand)) or []
        return [AdSet.model_validate(r) for r in rows]

    # -- brands ------------------------------------------------------------- #
    def save_brand(self, brand: BrandProfile) -> None:
        self.client.mutation("brands:saveBrand", {"brand": brand.model_dump(mode="json")})

    def get_brand(self, slug: str) -> Optional[BrandProfile]:
        row = self.client.query("brands:getBrand", {"slug": slug})
        return BrandProfile.model_validate(row) if row else None

    def list_brands(self) -> list[BrandProfile]:
        rows = self.client.query("brands:listBrands", {}) or []
        return [BrandProfile.model_validate(r) for r in rows]

    def delete_brand(self, slug: str) -> None:
        self.client.mutation("brands:deleteBrand", {"slug": slug})

    # -- settings (API keys etc.) ------------------------------------------- #
    def get_setting(self, key: str) -> Optional[str]:
        return self.client.query("settings:getSetting", {"key": key})

    def set_setting(self, key: str, value: str) -> None:
        self.client.mutation("settings:saveSetting", {"key": key, "value": value})

    def list_settings(self) -> dict:
        return self.client.query("settings:listSettings", {}) or {}

    def delete_setting(self, key: str) -> None:
        self.client.mutation("settings:deleteSetting", {"key": key})
