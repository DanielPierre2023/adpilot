"""Google Ads adapter (reference).

Google Ads has no simple REST-with-a-token flow — production use goes through the
official ``google-ads`` client with a developer token + OAuth2. So this adapter
builds the complete object graph (budget -> campaign -> ad group -> Responsive
Search Ad) as inspectable dicts in dry-run, and the live path raises a clear
pointer to the client library rather than pretending a naive call will work.

Credentials (env):
    GOOGLE_ADS_DEVELOPER_TOKEN, GOOGLE_ADS_CLIENT_ID, GOOGLE_ADS_CLIENT_SECRET,
    GOOGLE_ADS_REFRESH_TOKEN, GOOGLE_ADS_CUSTOMER_ID
"""
from __future__ import annotations

from ..models import AdVariant, Campaign, Objective, Platform
from .base import AdPublisher, PublishResult

_CHANNEL = {
    Objective.awareness: "DISPLAY",
    Objective.traffic: "SEARCH",
    Objective.leads: "SEARCH",
    Objective.sales: "PERFORMANCE_MAX",
    Objective.engagement: "DISPLAY",
    Objective.app_installs: "MULTI_CHANNEL",
    Objective.subscriptions: "SEARCH",
}


class GooglePublisher(AdPublisher):
    platform = Platform.google
    required_credentials = ("developer_token", "client_id", "client_secret", "refresh_token", "customer_id")

    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict:
        budget = {
            "name": f"[AdPilot] {campaign.brand} budget",
            "amount_micros": int(round(campaign.daily_budget * 1_000_000)),
            "delivery_method": "STANDARD",
        }
        camp = {
            "name": f"[AdPilot] {campaign.brand} · {campaign.objective.value}",
            "advertising_channel_type": _CHANNEL[campaign.objective],
            "status": "PAUSED",
            "campaign_budget": "<budget_resource_name>",
        }
        ad_group = {"name": f"[AdPilot] {campaign.brand} ad group", "status": "PAUSED", "cpc_bid_micros": 1_000_000}
        rsas = []
        for v in variants:
            heads = v.ad_copy.extra.get("headlines") or [v.ad_copy.headline]
            descs = v.ad_copy.extra.get("descriptions") or [v.ad_copy.primary_text]
            rsas.append({
                "type": "RESPONSIVE_SEARCH_AD",
                "final_urls": [campaign.landing_url or "https://example.com"],
                "responsive_search_ad": {
                    "headlines": [{"text": h} for h in heads[:15]],
                    "descriptions": [{"text": d} for d in descs[:4]],
                },
                "status": "PAUSED",
            })
        return {"customer_id": self.credentials.get("customer_id", "<CUSTOMER_ID>"),
                "campaign_budget": budget, "campaign": camp, "ad_group": ad_group, "ads": rsas}

    def _send_create(self, campaign, variants, payload) -> PublishResult:
        raise NotImplementedError(
            "Google Ads live create requires the official `google-ads` client "
            "(developer token + OAuth2). The dry-run payload maps 1:1 to "
            "GoogleAdsService mutate operations — feed `payload` into the client. "
            "See README > Google Ads."
        )
