"""TikTok Ads adapter (reference).

TikTok's Business API is a token-header REST API, so this adapter implements the
real create chain (campaign -> ad group -> ad) against
``business-api.tiktok.com/open_api/v1.3``. Video ads require an uploaded video_id;
this reference uploads is left as a documented TODO because it needs the
video bytes + a poster image. Everything is created with budget-safe defaults and
the campaign paused.

Credentials (env): TIKTOK_ACCESS_TOKEN, TIKTOK_ADVERTISER_ID
"""
from __future__ import annotations

from ..models import AdVariant, Campaign, Objective, Platform
from .base import AdPublisher, PublishResult

_OBJECTIVE = {
    Objective.awareness: "REACH",
    Objective.traffic: "TRAFFIC",
    Objective.leads: "LEAD_GENERATION",
    Objective.sales: "CONVERSIONS",
    Objective.engagement: "ENGAGEMENT",
    Objective.app_installs: "APP_PROMOTION",
    Objective.subscriptions: "LEAD_GENERATION",
}
_BASE = "https://business-api.tiktok.com/open_api/v1.3"


class TikTokPublisher(AdPublisher):
    platform = Platform.tiktok
    required_credentials = ("access_token", "advertiser_id")

    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict:
        adv = self.credentials.get("advertiser_id", "<ADVERTISER_ID>")
        campaign_obj = {
            "advertiser_id": adv,
            "campaign_name": f"[AdPilot] {campaign.brand} · {campaign.objective.value}",
            "objective_type": _OBJECTIVE[campaign.objective],
            "budget_mode": "BUDGET_MODE_DAY",
            "budget": round(campaign.daily_budget, 2),
            "operation_status": "DISABLE",  # paused
        }
        adgroup_obj = {
            "advertiser_id": adv,
            "adgroup_name": f"[AdPilot] {campaign.brand} adgroup",
            "placement_type": "PLACEMENT_TYPE_AUTOMATIC",
            "budget_mode": "BUDGET_MODE_DAY",
            "budget": round(campaign.daily_budget, 2),
            "schedule_type": "SCHEDULE_FROM_NOW",
            "optimization_goal": "CLICK",
            "billing_event": "CPC",
            "operation_status": "DISABLE",
        }
        ads = [{
            "ad_name": f"[AdPilot] ad {v.id}",
            "ad_text": v.ad_copy.primary_text,
            "call_to_action": (v.ad_copy.cta or "LEARN_MORE").upper().replace(" ", "_"),
            "landing_page_url": campaign.landing_url or "https://example.com",
            "operation_status": "DISABLE",
            "_local_video": next((c.video_path for c in v.creatives if c.video_path), None),
            "_local_image": next((c.image_path for c in v.creatives if c.image_path), None),
        } for v in variants]
        return {"campaign": campaign_obj, "adgroup": adgroup_obj, "ads": ads}

    def _headers(self) -> dict:
        return {"Access-Token": self.credentials["access_token"], "Content-Type": "application/json"}

    def _post(self, path: str, body: dict) -> dict:
        import httpx

        r = httpx.post(f"{_BASE}{path}", headers=self._headers(), json=body, timeout=60)
        data = r.json()
        if data.get("code") not in (0, None):
            raise RuntimeError(f"TikTok API error {data.get('code')}: {data.get('message')}")
        return data.get("data", data)

    def _send_create(self, campaign, variants, payload) -> PublishResult:
        camp = self._post("/campaign/create/", payload["campaign"])
        camp_id = camp.get("campaign_id")
        ag_body = {**payload["adgroup"], "campaign_id": camp_id}
        adgroup = self._post("/adgroup/create/", ag_body)
        # NOTE: /ad/create/ needs a creative with an uploaded video_id/image_id.
        # Upload via /file/video/ad/upload/ and /file/image/ad/upload/ first.
        return PublishResult(
            ok=True, dry_run=False, platform=self.platform, action="create_campaign",
            external_id=camp_id, payload=payload,
            response={"campaign_id": camp_id, "adgroup_id": adgroup.get("adgroup_id")},
            message="Created PAUSED campaign + ad group. Upload video/image and call /ad/create/ to attach ads.",
        )
