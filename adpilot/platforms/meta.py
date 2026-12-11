"""Meta (Facebook + Instagram) Marketing API adapter — the reference publisher.

Implements the full Graph API object chain:
    ad images  -> campaign -> ad set -> ad creatives -> ads

In dry-run it returns the exact payloads for every object without sending
anything. Live (``dry_run=False`` + confirmation token) it uploads creatives and
creates everything **PAUSED** so nothing spends until you review it in Ads
Manager.

Credentials (from env, see .env.example):
    META_ACCESS_TOKEN     - a long-lived system-user or user token with ads_management
    META_AD_ACCOUNT_ID    - like 'act_1234567890'
    META_PAGE_ID          - the Facebook Page the ads run from
    META_INSTAGRAM_ID     - (optional) linked IG account id

API version: adpilot.meta_graph.graph_version() (META_GRAPH_VERSION, default v27.0).
"""
from __future__ import annotations

from typing import Any

from ..meta_graph import graph_base, graph_version
from ..models import AdVariant, Campaign, Metrics, Objective, Platform
from .base import AdPublisher, PublishResult

_OBJECTIVE = {
    Objective.awareness: "OUTCOME_AWARENESS",
    Objective.traffic: "OUTCOME_TRAFFIC",
    Objective.leads: "OUTCOME_LEADS",
    Objective.sales: "OUTCOME_SALES",
    Objective.engagement: "OUTCOME_ENGAGEMENT",
    Objective.app_installs: "OUTCOME_APP_PROMOTION",
    Objective.subscriptions: "OUTCOME_LEADS",
}
_OPT_GOAL = {
    Objective.awareness: ("IMPRESSIONS", "IMPRESSIONS"),
    Objective.traffic: ("LINK_CLICKS", "LINK_CLICKS"),
    Objective.leads: ("LEAD_GENERATION", "IMPRESSIONS"),
    Objective.sales: ("OFFSITE_CONVERSIONS", "IMPRESSIONS"),
    Objective.engagement: ("POST_ENGAGEMENT", "IMPRESSIONS"),
    Objective.app_installs: ("APP_INSTALLS", "IMPRESSIONS"),
    Objective.subscriptions: ("LEAD_GENERATION", "IMPRESSIONS"),
}
_CTA = {
    "learn more": "LEARN_MORE", "shop now": "SHOP_NOW", "sign up": "SIGN_UP",
    "download": "DOWNLOAD", "subscribe": "SUBSCRIBE", "book now": "BOOK_TRAVEL",
    "contact us": "CONTACT_US", "apply now": "APPLY_NOW", "get offer": "GET_OFFER",
    "read now": "LEARN_MORE", "get quote": "GET_QUOTE", "request demo": "LEARN_MORE",
}


def _cta_type(cta: str) -> str:
    return _CTA.get((cta or "").lower(), "LEARN_MORE")


class MetaPublisher(AdPublisher):
    platform = Platform.meta
    required_credentials = ("access_token", "ad_account_id", "page_id")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.version = graph_version()
        self.base = graph_base(self.version)

    # -- payload (pure) ----------------------------------------------------- #
    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict:
        acct = self.credentials.get("ad_account_id", "act_<AD_ACCOUNT_ID>")
        page_id = self.credentials.get("page_id", "<PAGE_ID>")
        ig_id = self.credentials.get("instagram_id")
        opt_goal, billing = _OPT_GOAL[campaign.objective]

        campaign_obj = {
            "name": f"[AdPilot] {campaign.brand} · {campaign.objective.value}",
            "objective": _OBJECTIVE[campaign.objective],
            "status": "PAUSED",
            "special_ad_categories": [],
        }
        adset_obj = {
            "name": f"[AdPilot] {campaign.brand} · adset",
            "daily_budget": int(round(campaign.daily_budget * 100)),  # minor units
            "billing_event": billing,
            "optimization_goal": opt_goal,
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "targeting": {
                "geo_locations": {"countries": self.credentials.get("countries", ["US"])},
                "age_min": 18,
                "age_max": 65,
            },
            "status": "PAUSED",
        }
        creatives = []
        ads = []
        for v in variants:
            link = campaign.landing_url or "https://example.com"
            story = {
                "page_id": page_id,
                "link_data": {
                    "message": v.ad_copy.primary_text,
                    "link": link,
                    "name": v.ad_copy.headline,
                    "description": v.ad_copy.description or "",
                    "call_to_action": {"type": _cta_type(v.ad_copy.cta), "value": {"link": link}},
                    # image_hash filled after upload in live mode
                },
            }
            spec = {"page_id": page_id}
            if ig_id:
                spec["instagram_user_id"] = ig_id  # replaced instagram_actor_id from v22.0
            creatives.append({
                "name": f"[AdPilot] creative {v.id}",
                "object_story_spec": {**spec, **story},
                "_local_image": next((c.image_path for c in v.creatives if c.image_path), None),
            })
            ads.append({"name": f"[AdPilot] ad {v.id}", "status": "PAUSED"})

        return {"account": acct, "campaign": campaign_obj, "adset": adset_obj,
                "creatives": creatives, "ads": ads}

    # -- live (network) ----------------------------------------------------- #
    def _api(self, path: str, data: dict, files: dict | None = None) -> dict:
        import httpx

        token = self.credentials["access_token"]
        url = f"{self.base}/{path}"
        # token in the Authorization header, not the body/URL (keeps it out of logs)
        headers = {"Authorization": f"Bearer {token}"}
        r = httpx.post(url, data=data, files=files, headers=headers, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"Meta API {r.status_code}: {r.text[:400]}")
        return r.json()

    def _upload_image(self, acct: str, path: str) -> str | None:
        try:
            with open(path, "rb") as fh:
                res = self._api(f"{acct}/adimages", data={}, files={"filename": fh})
            images = res.get("images", {})
            first = next(iter(images.values()))
            return first.get("hash")
        except Exception:
            return None

    def _send_create(self, campaign: Campaign, variants: list[AdVariant], payload: dict) -> PublishResult:
        acct = self.credentials["ad_account_id"]
        # 1) campaign
        camp = self._api(f"{acct}/campaigns", payload["campaign"])
        camp_id = camp["id"]
        # 2) ad set
        adset_body = {**payload["adset"], "campaign_id": camp_id}
        adset_body["targeting"] = _json(adset_body["targeting"])
        adset = self._api(f"{acct}/adsets", adset_body)
        adset_id = adset["id"]
        # 3) creatives + ads
        created_ads = []
        for cspec, ad in zip(payload["creatives"], payload["ads"]):
            img = cspec.pop("_local_image", None)
            if img:
                h = self._upload_image(acct, img)
                if h:
                    cspec["object_story_spec"]["link_data"]["image_hash"] = h
            cspec["object_story_spec"] = _json(cspec["object_story_spec"])
            creative = self._api(f"{acct}/adcreatives", cspec)
            ad_body = {**ad, "adset_id": adset_id, "creative": _json({"creative_id": creative["id"]})}
            created = self._api(f"{acct}/ads", ad_body)
            created_ads.append(created.get("id"))
        return PublishResult(
            ok=True, dry_run=False, platform=self.platform, action="create_campaign",
            external_id=camp_id, message=f"Created PAUSED campaign {camp_id} with {len(created_ads)} ads.",
            payload=payload, response={"campaign_id": camp_id, "adset_id": adset_id, "ad_ids": created_ads},
        )

    def _send_update_budget(self, campaign: Campaign, new_daily_budget: float) -> PublishResult:
        res = self._api(campaign.external_id, {"daily_budget": int(round(new_daily_budget * 100))})
        return PublishResult(ok=True, dry_run=False, platform=self.platform, action="update_budget",
                             external_id=campaign.external_id, response=res)

    def _send_pause(self, campaign: Campaign) -> PublishResult:
        res = self._api(campaign.external_id, {"status": "PAUSED"})
        return PublishResult(ok=True, dry_run=False, platform=self.platform, action="pause",
                             external_id=campaign.external_id, response=res)

    def _fetch_metrics(self, campaign: Campaign) -> Metrics:
        import httpx

        token = self.credentials["access_token"]
        url = f"{self.base}/{campaign.external_id}/insights"
        params = {"fields": "impressions,clicks,spend,actions,action_values"}
        r = httpx.get(url, params=params, headers={"Authorization": f"Bearer {token}"}, timeout=60)
        r.raise_for_status()
        rows = r.json().get("data", [])
        if not rows:
            return Metrics()
        d = rows[0]
        conversions = 0.0
        revenue = 0.0
        for a in d.get("actions", []):
            if a.get("action_type") in ("purchase", "lead", "complete_registration", "subscribe"):
                conversions += float(a.get("value", 0))
        for a in d.get("action_values", []):
            if a.get("action_type") == "purchase":
                revenue += float(a.get("value", 0))
        return Metrics(
            impressions=int(float(d.get("impressions", 0))),
            clicks=int(float(d.get("clicks", 0))),
            spend=float(d.get("spend", 0)),
            conversions=int(conversions),
            revenue=revenue,
        )


def _json(obj: Any) -> str:
    import json

    return json.dumps(obj)
