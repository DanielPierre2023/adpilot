"""Meta (Facebook + Instagram) Marketing API adapter — the reference publisher.

Implements the full Graph API object chain:
    ad images  -> campaign -> ad set -> ad creatives -> ads

In dry-run it returns the exact payloads for every object without sending
anything. Live it uploads creatives and creates everything **PAUSED** so nothing
spends until it is reviewed and activated.

Credentials come from the TENANT's own ad-account connection (adpilot/ads/accounts.py)
or, for the house workspace / CLI only, from env (registry.load_credentials):
    access_token, ad_account_id ('act_...'), page_id, instagram_id (optional),
    pixel_id (sales / leads), application_id + object_store_url (app installs),
    currency (the ad account's currency, for minor units).

Launch options (``options=``): countries (ISO-2 list), age_min, age_max, locales,
special_ad_categories, custom_event_type.

Payload rules (audit PUB-10 / PUB-12):
* budgets are converted with the ad account currency's offset (Meta's currency table:
  offset 1 for CLP, COP, CRC, HUF, ISK, IDR, JPY, KRW, PYG, TWD, VND; else 100);
* ``promoted_object`` is attached per objective (page for awareness; pixel + event for
  sales / leads; application + store URL for app installs) and a missing one is an error;
* the campaign sets ``is_adset_budget_sharing_enabled=false`` (required from v24 when
  the budget is on the ad set);
* ``instagram_user_id`` (not the removed ``instagram_actor_id``);
* no ``example.com`` fallback: a live launch without a landing URL is refused;
* geo / age come from the launch (default: none -> refused live), never a hidden US default;
* budget updates go to the AD SETS (``campaign.adset_ids``), where the budget lives.

API version: adpilot.meta_graph.graph_version() (META_GRAPH_VERSION, default v27.0).
"""
from __future__ import annotations

import base64
from typing import Any, Optional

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
# objective -> (optimization_goal, billing_event, destination_type, promoted object kind)
_ADSET = {
    Objective.awareness: ("REACH", "IMPRESSIONS", None, "page"),
    Objective.traffic: ("LINK_CLICKS", "IMPRESSIONS", "WEBSITE", None),
    Objective.engagement: ("POST_ENGAGEMENT", "IMPRESSIONS", "ON_POST", None),
    Objective.leads: ("OFFSITE_CONVERSIONS", "IMPRESSIONS", "WEBSITE", "pixel"),
    Objective.subscriptions: ("OFFSITE_CONVERSIONS", "IMPRESSIONS", "WEBSITE", "pixel"),
    Objective.sales: ("OFFSITE_CONVERSIONS", "IMPRESSIONS", "WEBSITE", "pixel"),
    Objective.app_installs: ("APP_INSTALLS", "IMPRESSIONS", None, "app"),
}
_EVENT = {Objective.leads: "LEAD", Objective.subscriptions: "LEAD", Objective.sales: "PURCHASE"}
_CTA = {
    "learn more": "LEARN_MORE", "shop now": "SHOP_NOW", "sign up": "SIGN_UP",
    "download": "DOWNLOAD", "subscribe": "SUBSCRIBE", "book now": "BOOK_TRAVEL",
    "contact us": "CONTACT_US", "apply now": "APPLY_NOW", "get offer": "GET_OFFER",
    "read now": "LEARN_MORE", "get quote": "GET_QUOTE", "request demo": "LEARN_MORE",
}
# Meta Marketing API currency offsets (developers.facebook.com/.../marketing-api/currencies)
ZERO_DECIMAL = frozenset({"CLP", "COP", "CRC", "HUF", "ISK", "IDR", "JPY", "KRW", "PYG", "TWD", "VND"})
SUPPORTED_CURRENCIES = frozenset({
    "DZD", "ARS", "AUD", "BHD", "BDT", "BOB", "BGN", "BRL", "GBP", "CAD", "CLP", "CNY", "COP", "CRC", "HRK",
    "CZK", "DKK", "EGP", "EUR", "GTQ", "HNL", "HKD", "HUF", "ISK", "INR", "IDR", "ILS", "JPY", "JOD", "KES",
    "KRW", "LVL", "LTL", "MOP", "MYR", "MXN", "NZD", "NIO", "NGN", "NOK", "PKR", "PYG", "PEN", "PHP", "PLN",
    "QAR", "RON", "RUB", "SAR", "RSD", "SGD", "SKK", "ZAR", "SEK", "CHF", "TWD", "THB", "TRY", "AED", "UAH",
    "USD", "UYU", "VEF", "VND", "VES"})


class MetaPayloadError(ValueError):
    """The launch is missing something Meta requires (safe to show)."""


def currency_offset(currency: Optional[str]) -> int:
    return 1 if (currency or "").upper() in ZERO_DECIMAL else 100


def to_minor(amount: float, currency: Optional[str]) -> int:
    """Budget in the ad account currency's API units (Meta's offset table)."""
    return int(round(float(amount) * currency_offset(currency)))


def from_minor(units, currency: Optional[str]) -> float:
    return float(units or 0) / currency_offset(currency)


def _cta_type(cta: str) -> str:
    return _CTA.get((cta or "").lower(), "LEARN_MORE")


def variant_image_id(v: AdVariant) -> Optional[str]:
    extra = getattr(v.ad_copy, "extra", None) or {}
    return extra.get("image_id") or None


class MetaPublisher(AdPublisher):
    platform = Platform.meta
    required_credentials = ("access_token", "ad_account_id", "page_id")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.version = graph_version()
        self.base = graph_base(self.version)

    # -- helpers ------------------------------------------------------------ #
    def _opt(self, key: str, default=None):
        if key in (self.options or {}):
            return self.options[key]
        return self.credentials.get(key, default)

    def _currency(self, campaign: Campaign) -> str:
        return str(self.credentials.get("currency") or campaign.currency or "EUR").upper()

    def _promoted_object(self, campaign: Campaign, page_id: str) -> tuple[Optional[dict], list]:
        kind = _ADSET[campaign.objective][3]
        missing: list = []
        if kind == "page":
            return {"page_id": page_id}, missing
        if kind == "pixel":
            pixel = self._opt("pixel_id")
            if not pixel:
                missing.append("pixel_id (connect a Meta pixel for sales / lead campaigns)")
                pixel = "<PIXEL_ID>"
            event = str(self._opt("custom_event_type") or _EVENT[campaign.objective]).upper()
            return {"pixel_id": str(pixel), "custom_event_type": event}, missing
        if kind == "app":
            app_id, store = self._opt("application_id"), self._opt("object_store_url")
            if not (app_id and store):
                missing.append("application_id and object_store_url (the app to promote)")
            return {"application_id": str(app_id or "<APP_ID>"), "object_store_url": str(store or "<STORE_URL>")}, missing
        return None, missing

    # -- payload (pure) ----------------------------------------------------- #
    def _build_campaign_payload(self, campaign: Campaign, variants: list[AdVariant]) -> dict:
        acct = self.credentials.get("ad_account_id", "act_<AD_ACCOUNT_ID>")
        page_id = self.credentials.get("page_id", "<PAGE_ID>")
        ig_id = self.credentials.get("instagram_id") or self.credentials.get("instagram_user_id")
        currency = self._currency(campaign)
        opt_goal, billing, destination, _ = _ADSET[campaign.objective]
        problems: list = []
        if currency not in SUPPORTED_CURRENCIES:
            problems.append(f"currency {currency} is not supported by Meta")

        campaign_obj = {
            "name": f"[AdPilot] {campaign.brand} · {campaign.objective.value}",
            "objective": _OBJECTIVE[campaign.objective],
            "status": "PAUSED",
            "special_ad_categories": list(self._opt("special_ad_categories") or []),
            "is_adset_budget_sharing_enabled": False,   # budget lives on the ad set (v24+ requires this)
        }
        countries = [str(c).upper() for c in (self._opt("countries") or []) if str(c).strip()]
        if not countries:
            problems.append("countries (where the ads run)")
        age_min = int(self._opt("age_min") or 18)
        age_max = int(self._opt("age_max") or 65)
        targeting: dict = {"geo_locations": {"countries": countries}, "age_min": age_min, "age_max": age_max}
        locales = [int(x) for x in (self._opt("locales") or []) if str(x).isdigit()]
        if locales:
            targeting["locales"] = locales
        adset_obj: dict = {
            "name": f"[AdPilot] {campaign.brand} · adset",
            "daily_budget": to_minor(campaign.daily_budget, currency),   # ad account currency API units
            "billing_event": billing,
            "optimization_goal": opt_goal,
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "targeting": targeting,
            "status": "PAUSED",
        }
        if destination:
            adset_obj["destination_type"] = destination
        promoted, missing = self._promoted_object(campaign, page_id)
        problems += missing
        if promoted:
            adset_obj["promoted_object"] = promoted

        link = campaign.landing_url or None
        if not link:
            problems.append("landing_url (where the ad sends people)")
        creatives, ads = [], []
        for v in variants:
            link_data: dict = {
                "message": v.ad_copy.primary_text,
                "link": link,
                "name": v.ad_copy.headline,
                "description": v.ad_copy.description or "",
                "call_to_action": {"type": _cta_type(v.ad_copy.cta), "value": {"link": link}},
                # image_hash filled after upload in live mode
            }
            spec: dict = {"page_id": page_id, "link_data": link_data}
            if ig_id:
                spec["instagram_user_id"] = ig_id  # replaced instagram_actor_id from v22.0
            creatives.append({
                "name": f"[AdPilot] creative {v.id}",
                "object_story_spec": spec,
                "_local_image": next((c.image_path for c in v.creatives if c.image_path), None),
                "_image_id": variant_image_id(v),
            })
            ads.append({"name": f"[AdPilot] ad {v.id}", "status": "PAUSED"})

        return {"account": acct, "currency": currency, "campaign": campaign_obj, "adset": adset_obj,
                "creatives": creatives, "ads": ads, "problems": problems}

    # -- live (network) ----------------------------------------------------- #
    def _api(self, path: str, data: dict, files: dict | None = None) -> dict:
        import httpx

        token = self.credentials["access_token"]
        url = f"{self.base}/{path}"
        # token in the Authorization header, not the body/URL (keeps it out of logs)
        headers = {"Authorization": f"Bearer {token}"}
        r = httpx.post(url, data=data, files=files, headers=headers, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"Meta API {r.status_code}: {_safe_error(r)}")
        return r.json()

    def _get(self, path: str, params: dict) -> dict:
        import httpx

        token = self.credentials["access_token"]
        r = httpx.get(f"{self.base}/{path}", params=params, headers={"Authorization": f"Bearer {token}"},
                      timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"Meta API {r.status_code}: {_safe_error(r)}")
        return r.json()

    def _upload_image(self, acct: str, path: Optional[str] = None, image_id: Optional[str] = None) -> str | None:
        """Upload the creative image (a gallery image the account owns, or a local
        file) as base64 ``bytes``; returns the image hash."""
        data: Optional[bytes] = None
        if image_id:
            from .. import gallery

            data = gallery.load_image(image_id)
        elif path:
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
            except OSError:
                data = None
        if not data:
            return None
        res = self._api(f"{acct}/adimages", data={"bytes": base64.b64encode(data).decode("ascii")})
        images = res.get("images", {})
        first = next(iter(images.values()), {}) if images else {}
        return first.get("hash")

    def _send_create(self, campaign: Campaign, variants: list[AdVariant], payload: dict) -> PublishResult:
        if payload.get("problems"):
            raise RuntimeError("Meta launch incomplete: missing " + "; ".join(payload["problems"]))
        acct = self.credentials["ad_account_id"]
        # 1) campaign
        camp_body = dict(payload["campaign"])
        camp_body["special_ad_categories"] = _json(camp_body["special_ad_categories"])
        camp_body["is_adset_budget_sharing_enabled"] = "false"
        camp = self._api(f"{acct}/campaigns", camp_body)
        camp_id = camp["id"]
        # 2) ad set
        adset_body = {**payload["adset"], "campaign_id": camp_id}
        adset_body["targeting"] = _json(adset_body["targeting"])
        if "promoted_object" in adset_body:
            adset_body["promoted_object"] = _json(adset_body["promoted_object"])
        adset = self._api(f"{acct}/adsets", adset_body)
        adset_id = adset["id"]
        # 3) creatives + ads
        created_ads = []
        for cspec, ad in zip(payload["creatives"], payload["ads"]):
            cspec = dict(cspec)
            img, img_id = cspec.pop("_local_image", None), cspec.pop("_image_id", None)
            spec = {**cspec["object_story_spec"], "link_data": dict(cspec["object_story_spec"]["link_data"])}
            h = self._upload_image(acct, img, img_id) if (img or img_id) else None
            if h:
                spec["link_data"]["image_hash"] = h
            cspec["object_story_spec"] = _json(spec)
            creative = self._api(f"{acct}/adcreatives", cspec)
            ad_body = {**ad, "adset_id": adset_id, "creative": _json({"creative_id": creative["id"]})}
            created = self._api(f"{acct}/ads", ad_body)
            created_ads.append(created.get("id"))
        return PublishResult(
            ok=True, dry_run=False, platform=self.platform, action="create_campaign",
            external_id=camp_id, message=f"Created PAUSED campaign {camp_id} with {len(created_ads)} ads.",
            payload=payload, response={"campaign_id": camp_id, "adset_id": adset_id, "adset_ids": [adset_id],
                                       "ad_ids": created_ads},
        )

    def _send_update_budget(self, campaign: Campaign, new_daily_budget: float) -> PublishResult:
        """The budget lives on the ad set(s): update each one (never the campaign id)."""
        if not campaign.adset_ids:
            raise RuntimeError("this campaign has no stored ad set ids; re-sync it before changing budgets")
        cur = self._currency(campaign)
        out = {}
        for asid in campaign.adset_ids:
            out[asid] = self._api(asid, {"daily_budget": to_minor(new_daily_budget, cur)})
        return PublishResult(ok=True, dry_run=False, platform=self.platform, action="update_budget",
                             external_id=campaign.external_id, response={"adsets": out})

    def _send_pause(self, campaign: Campaign) -> PublishResult:
        res = self._api(campaign.external_id, {"status": "PAUSED"})
        return PublishResult(ok=True, dry_run=False, platform=self.platform, action="pause",
                             external_id=campaign.external_id, response=res)

    def set_status(self, object_id: str, status: str) -> dict:
        """Set ACTIVE / PAUSED on a campaign, ad set or ad (live callers only)."""
        if status not in ("ACTIVE", "PAUSED"):
            raise ValueError("status must be ACTIVE or PAUSED")
        self._require_credentials(*self.required_credentials)
        return self._api(object_id, {"status": status})

    def create_ad(self, adset_id: str, name: str, primary_text: str, headline: str, link: str,
                  cta: str = "Learn more", image_id: Optional[str] = None, status: str = "PAUSED") -> str:
        """Add one ad (new creative) to an existing ad set; used by the closed loop."""
        self._require_credentials(*self.required_credentials)
        if not link:
            raise RuntimeError("an ad needs a landing URL")
        acct = self.credentials["ad_account_id"]
        spec: dict = {"page_id": self.credentials["page_id"],
                      "link_data": {"message": primary_text, "link": link, "name": headline,
                                    "call_to_action": {"type": _cta_type(cta), "value": {"link": link}}}}
        ig = self.credentials.get("instagram_id") or self.credentials.get("instagram_user_id")
        if ig:
            spec["instagram_user_id"] = ig
        h = self._upload_image(acct, None, image_id) if image_id else None
        if h:
            spec["link_data"]["image_hash"] = h
        creative = self._api(f"{acct}/adcreatives", {"name": f"[AdPilot] {name}", "object_story_spec": _json(spec)})
        ad = self._api(f"{acct}/ads", {"name": f"[AdPilot] {name}", "adset_id": adset_id, "status": status,
                                       "creative": _json({"creative_id": creative["id"]})})
        return str(ad.get("id"))

    def _fetch_metrics(self, campaign: Campaign) -> Metrics:
        rows = self._get(f"{campaign.external_id}/insights",
                         {"fields": "impressions,clicks,spend,actions,action_values", "date_preset": "maximum"}
                         ).get("data", [])
        if not rows:
            return Metrics()
        d = rows[0]
        conversions, revenue = _conversions(d)
        return Metrics(
            impressions=int(float(d.get("impressions", 0))),
            clicks=int(float(d.get("clicks", 0))),
            spend=float(d.get("spend", 0)),
            conversions=int(conversions),
            revenue=revenue,
        )

    def ad_insights(self, campaign_external_id: str, date_preset: str = "last_7d", daily: bool = True) -> list[dict]:
        """Ad-level rows for the closed loop (read scope ads_read): one row per ad and
        day (``daily``), or one row per ad over the whole window (for frequency, which
        is not additive across days)."""
        self._require_credentials("access_token")
        out: list = []
        params = {"level": "ad", "date_preset": date_preset, "limit": 500,
                  "fields": "ad_id,ad_name,adset_id,impressions,reach,frequency,clicks,ctr,spend,actions,"
                            "action_values,date_start"}
        if daily:
            params["time_increment"] = 1
        page = self._get(f"{campaign_external_id}/insights", params)
        for _ in range(10):                       # bounded pagination
            for d in page.get("data") or []:
                conv, rev = _conversions(d)
                out.append({"ad_id": str(d.get("ad_id") or ""), "adset_id": str(d.get("adset_id") or ""),
                            "date": str(d.get("date_start") or "")[:10],
                            "impressions": int(float(d.get("impressions") or 0)),
                            "reach": int(float(d.get("reach") or 0)),
                            "frequency": float(d.get("frequency") or 0),
                            "clicks": int(float(d.get("clicks") or 0)),
                            "spend": float(d.get("spend") or 0), "conversions": conv, "revenue": rev})
            after = ((page.get("paging") or {}).get("cursors") or {}).get("after")
            if not after or not (page.get("paging") or {}).get("next"):
                break
            page = self._get(f"{campaign_external_id}/insights", {**params, "after": after})
        return out
    def spend_this_month(self, campaign_external_id: str) -> float:
        """Campaign spend this month INCLUDING today (``date_preset=this_month``;
        ``last_7d`` excludes today). Read scope ads_read."""
        self._require_credentials("access_token")
        rows = self._get(f"{campaign_external_id}/insights",
                         {"fields": "spend", "date_preset": "this_month"}).get("data") or []
        return round(sum(float(r.get("spend") or 0) for r in rows), 2)


def _conversions(d: dict) -> tuple:
    conversions = 0.0
    revenue = 0.0
    for a in d.get("actions", []) or []:
        if a.get("action_type") in ("purchase", "lead", "complete_registration", "subscribe"):
            conversions += float(a.get("value", 0))
    for a in d.get("action_values", []) or []:
        if a.get("action_type") == "purchase":
            revenue += float(a.get("value", 0))
    return conversions, revenue


def _safe_error(r) -> str:
    """A short error message from Meta (never echoes the request or a token)."""
    try:
        err = (r.json() or {}).get("error") or {}
        msg = str(err.get("error_user_msg") or err.get("message") or "")[:300]
        code = err.get("code")
        return f"{msg} (code {code})" if code else msg or "request refused"
    except Exception:
        return "request refused"


def _json(obj: Any) -> str:
    import json

    return json.dumps(obj)
