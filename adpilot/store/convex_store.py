"""Convex-backed store via the Convex HTTP API (no websocket client).

The official ``convex`` Python client keeps a persistent websocket ("channel").
That transport fails in constrained environments (some containers / proxies),
surfacing as ``channel closed`` and a 500 on every store call. This store talks
to Convex over its plain HTTP API instead — ``POST {CONVEX_URL}/api/query`` and
``/api/mutation`` with a JSON body — which is a normal HTTPS request and works
anywhere outbound HTTPS works.

Setup:
    export ADPILOT_STORE=convex
    export CONVEX_URL="https://<deployment>.convex.cloud"
    # optional, only for functions that require auth:
    export CONVEX_AUTH_TOKEN="..."
"""
from __future__ import annotations

import os
from typing import Any, Optional

import httpx

from ..config import get_settings
from ..models import AdSet, BrandProfile, Campaign
from .base import Store


class ConvexError(RuntimeError):
    """A Convex call returned an error (surfaces the message instead of hiding it)."""


class ConvexStore(Store):
    def __init__(self, url: Optional[str] = None, auth_token: Optional[str] = None):
        self.url = (url or get_settings().convex_url or os.environ.get("CONVEX_URL", "")).rstrip("/")
        if not self.url:
            raise RuntimeError("CONVEX_URL is not set")
        self.auth = auth_token or os.environ.get("CONVEX_AUTH_TOKEN", "")
        # Shared backend key sent with EVERY function call; the Convex functions
        # verify it against their ADPILOT_BACKEND_KEY env var (see CONVEX_SECURITY.md).
        # Env-only on purpose: reading it from the store would be circular.
        self.backend_key = os.environ.get("ADPILOT_BACKEND_KEY", "")
        self._client = httpx.Client(timeout=30.0)

    # -- HTTP plumbing ------------------------------------------------------ #
    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.auth:
            h["Authorization"] = f"Convex {self.auth}"
        return h

    def _call(self, kind: str, path: str, args: dict) -> Any:
        """kind = 'query' | 'mutation'. Returns the function's value or raises ConvexError."""
        call_args = dict(args or {})
        if self.backend_key:
            call_args["auth"] = self.backend_key   # authenticate to the Convex functions
        try:
            r = self._client.post(
                f"{self.url}/api/{kind}",
                json={"path": path, "args": call_args, "format": "json"},
                headers=self._headers(),
            )
        except Exception as e:  # network/DNS/TLS
            raise ConvexError(f"{path}: HTTP transport error: {type(e).__name__}: {str(e)[:200]}")
        try:
            data = r.json()
        except Exception:
            raise ConvexError(f"{path}: HTTP {r.status_code}: {r.text[:200]}")
        if isinstance(data, dict) and data.get("status") == "success":
            return data.get("value")
        msg = data.get("errorMessage") if isinstance(data, dict) else str(data)[:200]
        raise ConvexError(f"{path}: {msg}")

    def _query(self, path: str, args: Optional[dict] = None) -> Any:
        return self._call("query", path, args or {})

    def _mutation(self, path: str, args: Optional[dict] = None) -> Any:
        return self._call("mutation", path, args or {})

    @staticmethod
    def _brand_args(brand: Optional[str]) -> dict:
        return {} if brand is None else {"brand": brand}

    # -- campaigns ---------------------------------------------------------- #
    def save_campaign(self, campaign: Campaign) -> None:
        self._mutation("ads:saveCampaign", {"campaign": campaign.model_dump(mode="json")})

    def get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        row = self._query("ads:getCampaign", {"id": campaign_id})
        return Campaign.model_validate(row) if row else None

    def list_campaigns(self, brand: Optional[str] = None) -> list[Campaign]:
        rows = self._query("ads:listCampaigns", self._brand_args(brand)) or []
        return [Campaign.model_validate(r) for r in rows]

    # -- ad sets ------------------------------------------------------------ #
    def save_adset(self, adset: AdSet) -> str:
        return self._mutation("ads:saveAdset", {"adset": adset.model_dump(mode="json")})

    def list_adsets(self, brand: Optional[str] = None) -> list[AdSet]:
        rows = self._query("ads:listAdsets", self._brand_args(brand)) or []
        return [AdSet.model_validate(r) for r in rows]

    # -- brands ------------------------------------------------------------- #
    def save_brand(self, brand: BrandProfile) -> None:
        self._mutation("brands:saveBrand", {"brand": brand.model_dump(mode="json")})

    def get_brand(self, slug: str) -> Optional[BrandProfile]:
        row = self._query("brands:getBrand", {"slug": slug})
        return BrandProfile.model_validate(row) if row else None

    def list_brands(self) -> list[BrandProfile]:
        rows = self._query("brands:listBrands", {}) or []
        return [BrandProfile.model_validate(r) for r in rows]

    def delete_brand(self, slug: str) -> None:
        self._mutation("brands:deleteBrand", {"slug": slug})

    # -- settings (API keys etc.) ------------------------------------------- #
    def get_setting(self, key: str) -> Optional[str]:
        return self._query("settings:getSetting", {"key": key})

    def set_setting(self, key: str, value: str) -> None:
        self._mutation("settings:saveSetting", {"key": key, "value": value})

    def list_settings(self) -> dict:
        return self._query("settings:listSettings", {}) or {}

    def delete_setting(self, key: str) -> None:
        self._mutation("settings:deleteSetting", {"key": key})
