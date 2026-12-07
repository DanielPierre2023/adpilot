"""LinkedIn Ads adapter (reference).

LinkedIn's Marketing API uses URN-based resources and a versioned REST surface
(``api.linkedin.com/rest``) with an ``LinkedIn-Version`` header. This adapter
builds the campaign + creative payloads (Sponsored Content, single image) for
inspection in dry-run; the live create is sketched against the documented
endpoints and marked reference because LinkedIn requires a registered developer
app, an ad account URN and asset registration for images.

Credentials (env): LINKEDIN_ACCESS_TOKEN, LINKEDIN_AD_ACCOUNT_ID, LINKEDIN_ORG_URN
"""
from __future__ import annotations

from ..models import AdVariant, Campaign, Objective, Platform
from .base import AdPublisher, PublishResult

_OBJECTIVE = {
    Objective.awareness: "BRAND_AWARENESS",
    Objective.traffic: "WEBSITE_VISIT",
    Objective.leads: "LEAD_GENERATION",
    Objective.sales: "WEBSITE_CONVERSION",
    Objective.engagement: "ENGAGEMENT",
    Objective.app_installs: "WEBSITE_VISIT",
    Objective.subscriptions: "LEAD_GENERATION",
}


class LinkedInPublisher(AdPublisher):
    platform = Platform.linkedin
    required_credentials = ("access_token", "ad_account_id", "org_urn")

    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict:
        acct = self.credentials.get("ad_account_id", "<AD_ACCOUNT_ID>")
        org = self.credentials.get("org_urn", "urn:li:organization:<ID>")
        campaign_obj = {
            "account": f"urn:li:sponsoredAccount:{acct}",
            "name": f"[AdPilot] {campaign.brand} · {campaign.objective.value}",
            "type": "SPONSORED_UPDATES",
            "objectiveType": _OBJECTIVE[campaign.objective],
            "costType": "CPC",
            "dailyBudget": {"amount": str(round(campaign.daily_budget, 2)), "currencyCode": campaign.currency},
            "status": "PAUSED",
        }
        creatives = [{
            "type": "SPONSORED_STATUS_UPDATE",
            "status": "PAUSED",
            "text": v.ad_copy.primary_text,
            "headline": v.ad_copy.headline,
            "landingPage": campaign.landing_url or "https://example.com",
            "cta": v.ad_copy.cta,
            "author": org,
            "_local_image": next((c.image_path for c in v.creatives if c.image_path), None),
        } for v in variants]
        return {"campaign": campaign_obj, "creatives": creatives}

    def _send_create(self, campaign, variants, payload) -> PublishResult:
        raise NotImplementedError(
            "LinkedIn live create requires a registered Marketing Developer app, "
            "an ad account URN, and image asset registration via /rest/images. "
            "The dry-run payload matches /rest/adCampaigns + /rest/creatives bodies. "
            "See README > LinkedIn Ads."
        )
