"""Publisher registry: platform -> configured :class:`AdPublisher`.

Loads per-platform credentials from the environment and wires in the spend guard,
dry-run flag and live-confirmation token from settings. Never stores secrets;
just reads them at call time.
"""
from __future__ import annotations

import os
from typing import Optional

from ..config import Settings, get_settings
from ..models import Platform
from .base import AdPublisher, SpendGuard
from .google import GooglePublisher
from .linkedin import LinkedInPublisher
from .meta import MetaPublisher
from .tiktok import TikTokPublisher

_PUBLISHERS: dict[Platform, type[AdPublisher]] = {
    Platform.meta: MetaPublisher,
    Platform.google: GooglePublisher,
    Platform.tiktok: TikTokPublisher,
    Platform.linkedin: LinkedInPublisher,
}

# env var names per platform credential key
_CRED_ENV: dict[Platform, dict[str, str]] = {
    Platform.meta: {
        "access_token": "META_ACCESS_TOKEN", "ad_account_id": "META_AD_ACCOUNT_ID",
        "page_id": "META_PAGE_ID", "instagram_id": "META_INSTAGRAM_ID",
    },
    Platform.google: {
        "developer_token": "GOOGLE_ADS_DEVELOPER_TOKEN", "client_id": "GOOGLE_ADS_CLIENT_ID",
        "client_secret": "GOOGLE_ADS_CLIENT_SECRET", "refresh_token": "GOOGLE_ADS_REFRESH_TOKEN",
        "customer_id": "GOOGLE_ADS_CUSTOMER_ID",
    },
    Platform.tiktok: {
        "access_token": "TIKTOK_ACCESS_TOKEN", "advertiser_id": "TIKTOK_ADVERTISER_ID",
    },
    Platform.linkedin: {
        "access_token": "LINKEDIN_ACCESS_TOKEN", "ad_account_id": "LINKEDIN_AD_ACCOUNT_ID",
        "org_urn": "LINKEDIN_ORG_URN",
    },
}


def supported_platforms() -> list[Platform]:
    return list(_PUBLISHERS)


def load_credentials(platform: Platform) -> dict:
    mapping = _CRED_ENV.get(platform, {})
    creds = {key: os.environ.get(env, "") for key, env in mapping.items()}
    return {k: v for k, v in creds.items() if v}


def get_publisher(
    platform: Platform,
    *,
    dry_run: bool = True,
    confirm_token: str = "",
    spend_guard: Optional[SpendGuard] = None,
    credentials: Optional[dict] = None,
    settings: Optional[Settings] = None,
    options: Optional[dict] = None,
    live_authorized: bool = False,
) -> AdPublisher:
    """A configured publisher. ``credentials`` should be the TENANT's own ad account
    (adpilot/ads/accounts.py::publisher_credentials); env credentials are only loaded
    when none are passed (house workspace / CLI)."""
    settings = settings or get_settings()
    if platform not in _PUBLISHERS:
        raise NotImplementedError(
            f"No publisher for {platform.value}. Supported: "
            f"{', '.join(p.value for p in _PUBLISHERS)}."
        )
    guard = spend_guard or SpendGuard(
        max_daily_budget=settings.max_daily_budget,
        max_total_budget=settings.max_total_budget,
    )
    creds = credentials if credentials is not None else load_credentials(platform)
    return _PUBLISHERS[platform](
        credentials=creds,
        spend_guard=guard,
        dry_run=dry_run,
        confirm_token=confirm_token,
        expected_token=settings.live_confirmation_token,
        options=options,
        live_authorized=live_authorized,
    )
