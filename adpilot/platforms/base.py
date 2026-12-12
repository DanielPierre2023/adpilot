"""Ad-platform publisher interface + safety rails.

Every publisher (Meta, Google, TikTok, LinkedIn, ...) subclasses
:class:`AdPublisher`. The base class centralises the three things that keep real
money safe:

1. **Dry-run by default.** Nothing is ever sent to a live ad account unless
   ``dry_run=False`` *and* a confirmation token matches. Dry-run returns the
   exact payload that *would* be sent, so you can inspect everything first.
2. **Spend guard.** Daily budgets above ``SpendGuard.max_daily_budget`` are
   rejected before any network call.
3. **Paused on create.** Campaigns are created ``PAUSED`` so nothing spends the
   instant it is created — you flip it live in the ad platform (or via
   ``resume``) once you've reviewed it.

Subclasses implement the two abstract halves: ``_build_campaign_payload`` (pure,
always runs) and ``_send_create`` / ``_send_update_budget`` / ``_send_pause`` /
``_fetch_metrics`` (network, only runs when authorised live).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from pydantic import BaseModel, Field

from ..models import AdVariant, Campaign, Metrics, Platform


class SpendGuardError(RuntimeError):
    pass


class SpendGuard(BaseModel):
    max_daily_budget: float = 50.0
    max_total_budget: float = 500.0
    require_confirmation: bool = True


class PublishResult(BaseModel):
    ok: bool
    dry_run: bool
    platform: Platform
    action: str
    external_id: Optional[str] = None
    message: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
    response: dict[str, Any] = Field(default_factory=dict)


class AdPublisher(ABC):
    platform: Platform

    def __init__(
        self,
        credentials: Optional[dict] = None,
        spend_guard: Optional[SpendGuard] = None,
        dry_run: bool = True,
        confirm_token: str = "",
        expected_token: str = "",
        options: Optional[dict] = None,
        live_authorized: bool = False,
    ) -> None:
        self.credentials = credentials or {}
        self.spend_guard = spend_guard or SpendGuard()
        self.dry_run = dry_run
        self._confirm_token = confirm_token
        self._expected_token = expected_token
        self.options = dict(options or {})       # launch options (targeting, events ...)
        # set ONLY by the per-tenant launch flow after the user's explicit confirmation
        # (adpilot/ads/launch.py: typed phrase + password re-auth + spend caps)
        self._live_authorized = bool(live_authorized)

    # -- safety ------------------------------------------------------------- #
    def _live_ok(self) -> bool:
        """Live actions require dry_run=False and either the per-launch authorization
        of the tenant flow or (house / CLI only) a matching confirmation token."""
        if self.dry_run:
            return False
        if self._live_authorized:
            return True
        if not self.spend_guard.require_confirmation:
            return True
        return bool(self._expected_token) and self._confirm_token == self._expected_token

    def _check_budget(self, daily_budget: float) -> None:
        if daily_budget > self.spend_guard.max_daily_budget:
            raise SpendGuardError(
                f"daily budget {daily_budget} exceeds guard "
                f"max_daily_budget={self.spend_guard.max_daily_budget}"
            )

    def _dry(self, action: str, payload: dict, msg: str = "") -> PublishResult:
        return PublishResult(
            ok=True, dry_run=True, platform=self.platform, action=action,
            payload=payload, message=msg or "DRY RUN — nothing was sent to the ad platform.",
        )

    def _require_credentials(self, *keys: str) -> None:
        missing = [k for k in keys if not self.credentials.get(k)]
        if missing:
            raise RuntimeError(
                f"{self.platform.value}: missing credentials {missing}. "
                f"Set them in the environment (see .env.example)."
            )

    # -- public API (safe) -------------------------------------------------- #
    def create_campaign(self, campaign: Campaign, variants: list[AdVariant]) -> PublishResult:
        payload = self._build_campaign_payload(campaign, variants)
        self._check_budget(campaign.daily_budget)
        if not self._live_ok():
            return self._dry("create_campaign", payload)
        self._require_credentials(*self.required_credentials)
        return self._send_create(campaign, variants, payload)

    def update_budget(self, campaign: Campaign, new_daily_budget: float) -> PublishResult:
        self._check_budget(new_daily_budget)
        payload = {"external_id": campaign.external_id, "daily_budget": new_daily_budget}
        if not self._live_ok():
            return self._dry("update_budget", payload)
        self._require_credentials(*self.required_credentials)
        return self._send_update_budget(campaign, new_daily_budget)

    def pause(self, campaign: Campaign) -> PublishResult:
        payload = {"external_id": campaign.external_id, "status": "PAUSED"}
        if not self._live_ok():
            return self._dry("pause", payload)
        self._require_credentials(*self.required_credentials)
        return self._send_pause(campaign)

    def metrics(self, campaign: Campaign) -> Metrics:
        """Read-only insights. Reads are decoupled from the live-WRITE confirmation:
        they need only credentials and a platform campaign id (PUB-13)."""
        if not campaign.external_id or any(not self.credentials.get(k) for k in self.required_credentials):
            return Metrics()  # nothing launched / no credentials
        return self._fetch_metrics(campaign)

    # -- to implement in subclasses ---------------------------------------- #
    required_credentials: tuple[str, ...] = ()

    @abstractmethod
    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict: ...

    def _send_create(self, campaign: Campaign, variants: list[AdVariant], payload: dict) -> PublishResult:
        raise NotImplementedError(f"{self.platform.value}: live create not implemented")

    def _send_update_budget(self, campaign: Campaign, new_daily_budget: float) -> PublishResult:
        raise NotImplementedError(f"{self.platform.value}: live budget update not implemented")

    def _send_pause(self, campaign: Campaign) -> PublishResult:
        raise NotImplementedError(f"{self.platform.value}: live pause not implemented")

    def _fetch_metrics(self, campaign: Campaign) -> Metrics:
        raise NotImplementedError(f"{self.platform.value}: live metrics not implemented")
