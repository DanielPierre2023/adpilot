"""Paid launches per tenant: preview -> explicit confirmation -> PAUSED campaigns.

1. ``preview(account, user, spec)`` checks the plan (``paid_networks``), the account's
   own ad-account connection, the spend caps and the payload (landing URL, countries,
   promoted object, currency), builds the exact payloads with the account's credentials
   (dry run, nothing sent) and stores a single-use launch intent (10 minutes) bound to
   the user. It returns a confirmation phrase such as ``LAUNCH 40.00 EUR/DAY``.
2. ``confirm(account, user, intent_id, phrase, password)`` re-authenticates the user
   (password), checks the typed phrase, consumes the intent atomically, re-checks plan
   and caps, records one publish per network (refunded if the network refuses) and
   creates the campaigns LIVE but **PAUSED** with the account's own credentials.
   Nothing spends until ``activate`` (password again, daily-total and monthly caps).

This replaces the global ``ADPILOT_LIVE_CONFIRM`` token for tenants (PUB-08, SEC1-16).

Launched campaigns are records ``ad_campaigns/<id>``::

    {platform, brand, clientId, objective, adAccountId, currency, dailyBudget,
     externalId, adsetIds[], ads[{adId, headline, primaryText, description, cta, imageId,
     link, status, source, createdAt}], status: paused|active|failed, landingUrl,
     countries, createdBy, createdAt, launchIntent, totals{}, lastSyncAt}
"""
from __future__ import annotations

import re
import secrets
import time
from typing import Optional

from ..models import AdCopy, AdVariant, Campaign, Objective, Platform

INTENTS = "ad_launch_intents"
CAMPAIGNS = "ad_campaigns"
INTENT_TTL = 600
MAX_ADS = 6
_ISO2 = re.compile(r"^[A-Z]{2}$")
_ACID = re.compile(r"^ac_[a-f0-9]{16}$")
REAUTH_MAX_FAILS = 5
REAUTH_LOCK_S = 300.0
_LOCKED: dict = {}        # user id -> locked until (after too many wrong passwords)


class LaunchError(Exception):
    def __init__(self, detail, status_code: int = 400):
        super().__init__(str(detail))
        self.detail = detail
        self.status_code = status_code


def _store():
    from ..store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def _clip(v, n: int) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(v or "")).strip()[:n]


def _safe_url(u) -> Optional[str]:
    from urllib.parse import urlparse

    s = str(u or "").strip()
    if not s:
        return None
    p = urlparse(s)
    if p.scheme != "https" or not p.hostname or "example.com" in p.hostname or len(s) > 2048:
        raise LaunchError("the landing URL must be a real https:// address")
    return s


# --------------------------------------------------------------------------- #
# Re-authentication
# --------------------------------------------------------------------------- #
def reauth(user: Optional[dict], password: str) -> None:
    """Raise LaunchError(401) unless ``password`` is the signed-in user's password."""
    from .. import ratelimit
    from ..auth import verify_password
    from ..users import get_user_by_id

    uid = str((user or {}).get("id") or "")
    if not uid or (user or {}).get("bootstrap"):
        raise LaunchError("sign in to confirm", 401)
    if _LOCKED.get(uid, 0) > time.time():
        raise LaunchError("too many wrong passwords — wait a few minutes", 429)
    rec = get_user_by_id(uid)
    if not rec or not password or not verify_password(str(password), rec.get("password") or ""):
        if not ratelimit.allow(f"reauth-fail:{uid}", REAUTH_MAX_FAILS, REAUTH_LOCK_S):
            _LOCKED[uid] = time.time() + REAUTH_LOCK_S
            raise LaunchError("too many wrong passwords — wait a few minutes", 429)
        raise LaunchError("that password is not right", 401)


# --------------------------------------------------------------------------- #
# Spec validation
# --------------------------------------------------------------------------- #
def _variants(aid: str, brand: str, objective: Objective, platform: Platform, ads: list) -> list:
    from .. import gallery

    out = []
    for i, a in enumerate(ads):
        if not isinstance(a, dict):
            raise LaunchError("each ad needs a headline and primary text")
        head, text = _clip(a.get("headline"), 255), _clip(a.get("primary_text") or a.get("primaryText"), 2000)
        if not (head and text):
            raise LaunchError("each ad needs a headline and primary text")
        img = gallery.clean_id(a.get("image_id") or a.get("imageId") or "") or None
        if img and not gallery.can_access(img, aid):
            raise LaunchError("unknown image", 404)
        extra = {"image_id": img} if img else {}
        copy = AdCopy(platform=platform, headline=head, primary_text=text,
                      description=_clip(a.get("description"), 255) or None, cta=_clip(a.get("cta"), 40) or "Learn more",
                      extra=extra)
        out.append(AdVariant(id=f"{brand[:40]}-{platform.value}-{i + 1}", platform=platform,
                             objective=objective, ad_copy=copy))
    return out


def _spec(aid: str, spec: dict) -> dict:
    from ..config import load_brands

    brand = str(spec.get("brand") or "")
    brands = load_brands(account_id=aid)
    if brand not in brands:
        raise LaunchError(f"unknown brand '{_clip(brand, 60)}'", 404)
    try:
        objective = Objective(spec.get("objective") or "traffic")
    except ValueError:
        raise LaunchError("unknown objective")
    platforms = []
    for p in spec.get("platforms") or ["meta"]:
        try:
            pl = Platform(p)
        except ValueError:
            raise LaunchError(f"unknown network '{_clip(p, 20)}'")
        if pl not in platforms:
            platforms.append(pl)
    if not platforms or len(platforms) > 4:
        raise LaunchError("choose 1 to 4 networks")
    try:
        budget = round(float(spec.get("daily_budget")), 2)
    except (TypeError, ValueError):
        raise LaunchError("set a daily budget")
    if not (0 < budget <= 1_000_000):
        raise LaunchError("the daily budget must be above 0")
    countries = []
    for c in spec.get("countries") or []:
        c = str(c).strip().upper()
        if not _ISO2.match(c):
            raise LaunchError(f"'{_clip(c, 8)}' is not a 2-letter country code")
        if c not in countries:
            countries.append(c)
    if not countries or len(countries) > 50:
        raise LaunchError("choose 1 to 50 countries where the ads run")
    age_min, age_max = int(spec.get("age_min") or 18), int(spec.get("age_max") or 65)
    if not (13 <= age_min <= age_max <= 65):
        raise LaunchError("ages must be between 13 and 65")
    ads = spec.get("ads") or []
    if not isinstance(ads, list) or not (1 <= len(ads) <= MAX_ADS):
        raise LaunchError(f"send 1 to {MAX_ADS} ads (copy + image) to launch")
    b = brands[brand]
    landing = _safe_url(spec.get("landing_url") or b.default_landing_url or b.url)
    if not landing:
        raise LaunchError("set the landing URL")
    special = [s for s in (spec.get("special_ad_categories") or [])
               if s in ("HOUSING", "EMPLOYMENT", "FINANCIAL_PRODUCTS_SERVICES", "ISSUES_ELECTIONS_POLITICS")]
    opts = {"countries": countries, "age_min": age_min, "age_max": age_max, "special_ad_categories": special}
    for k in ("application_id", "object_store_url", "custom_event_type"):
        if spec.get(k):
            opts[k] = _clip(spec[k], 300)
    return {"brand": brand, "objective": objective, "platforms": platforms, "daily_budget": budget,
            "landing_url": landing, "options": opts, "ads": ads}


def _entitled(aid: str, platforms: list) -> None:
    from .. import entitlements as ent

    p = ent.plan(ent.plan_of(aid))
    blocked = [pl.value for pl in platforms if pl.value not in p["paid_networks"]]
    if blocked:
        raise LaunchError(f"paid launches on {', '.join(blocked)} aren't in the {p['name']} plan — upgrade", 402)


def phrase_for(budget: float, currency: str, n_networks: int) -> str:
    per = f"{budget:.2f} {currency.upper()}/DAY"
    return f"LAUNCH {per}" + (f" x{n_networks}" if n_networks > 1 else "")


# --------------------------------------------------------------------------- #
# Preview
# --------------------------------------------------------------------------- #
def preview(account_id: Optional[str], user: dict, spec: dict) -> dict:
    from ..platforms.registry import get_publisher
    from . import accounts, safety

    aid = _aid(account_id)
    s = _spec(aid, spec or {})
    _entitled(aid, s["platforms"])
    plans, problems, currency = [], [], None
    for pl in s["platforms"]:
        creds = accounts.publisher_credentials(aid, pl.value)
        if creds is None:
            problems.append(f"connect your {accounts.NETWORKS.get(pl.value, {}).get('display', pl.value)} "
                            "ad account and pick the ad account and Page")
            continue
        if pl is not Platform.meta:
            problems.append(f"{pl.value} live launches are not available yet")
            continue
        cur = str(creds.get("currency") or "EUR").upper()
        if currency and cur != currency:
            problems.append("all networks of one launch must bill in the same currency")
        currency = cur
        variants = _variants(aid, s["brand"], s["objective"], pl, s["ads"])
        camp = Campaign(id="preview", brand=s["brand"], platform=pl, objective=s["objective"],
                        daily_budget=s["daily_budget"], currency=cur, landing_url=s["landing_url"])
        pub = get_publisher(pl, dry_run=True, credentials=creds, options=s["options"])
        pub.spend_guard.max_daily_budget = float("inf")     # tenant caps apply instead (below)
        res = pub.create_campaign(camp, variants)
        payload = dict(res.payload)
        problems += [f"{pl.value}: missing {p}" for p in payload.get("problems") or []]
        plans.append({"platform": pl.value, "currency": cur, "daily_budget": s["daily_budget"],
                      "payload": _strip(payload)})
    if currency:
        try:
            safety.check_launch(aid, s["daily_budget"], currency)
        except safety.SafetyError as e:
            problems.append(e.detail)
    out = {"ready": not problems and bool(plans), "problems": problems, "plans": plans,
           "summary": {"brand": s["brand"], "objective": s["objective"].value,
                       "platforms": [p.value for p in s["platforms"]], "daily_budget": s["daily_budget"],
                       "currency": currency, "countries": s["options"]["countries"],
                       "landing_url": s["landing_url"], "ads": len(s["ads"]),
                       "max_month_estimate": round(s["daily_budget"] * len(s["platforms"]) * 30.4, 2),
                       "starts": "PAUSED"}}
    if out["ready"]:
        iid = "li_" + secrets.token_hex(12)
        phrase = phrase_for(s["daily_budget"], currency, len(s["platforms"]))
        _store().put_record(INTENTS, iid, {"userId": str(user.get("id") or ""), "spec": _jsonable(spec),
                                           "phrase": phrase, "currency": currency,
                                           "expiresAt": time.time() + INTENT_TTL, "status": "open"}, aid)
        out.update({"intent_id": iid, "phrase": phrase, "expires_in": INTENT_TTL})
    return out


def _strip(payload: dict) -> dict:
    p = {k: v for k, v in payload.items() if k != "problems"}
    p["creatives"] = [{k: v for k, v in c.items() if not k.startswith("_")} for c in payload.get("creatives") or []]
    return p


def _jsonable(spec: dict) -> dict:
    import json

    return json.loads(json.dumps(spec, default=str))


# --------------------------------------------------------------------------- #
# Confirm (live, PAUSED)
# --------------------------------------------------------------------------- #
def confirm(account_id: Optional[str], user: dict, intent_id: str, phrase: str, password: str) -> dict:
    from .. import clients, entitlements as ent
    from ..platforms.registry import get_publisher
    from . import accounts, safety

    aid = _aid(account_id)
    if not isinstance(intent_id, str) or not re.fullmatch(r"li_[a-f0-9]{24}", intent_id):
        raise LaunchError("unknown launch", 404)
    s_ = _store()
    intent = s_.get_record(INTENTS, intent_id, aid)
    if not intent or intent.get("userId") != str(user.get("id") or ""):
        raise LaunchError("unknown launch", 404)
    if intent.get("status") != "open" or float(intent.get("expiresAt") or 0) < time.time():
        raise LaunchError("this launch expired — preview it again", 410)
    reauth(user, password)
    if (phrase or "").strip().upper() != intent["phrase"]:
        raise LaunchError(f"type exactly: {intent['phrase']}", 400)
    # single use, atomically (a concurrent second confirm sees uses > 1)
    if s_.add_counter(INTENTS, intent_id, "uses", 1, aid) > 1:
        raise LaunchError("this launch was already confirmed", 409)
    s_.put_record(INTENTS, intent_id, {**{k: v for k, v in intent.items() if k not in ("id", "accountId", "updatedAt")},
                                       "status": "used", "usedAt": time.time()}, aid)
    spec = _spec(aid, intent["spec"])
    _entitled(aid, spec["platforms"])
    results = []
    client = clients.client_for_brand(aid, spec["brand"]) or {}
    for pl in spec["platforms"]:
        creds = accounts.publisher_credentials(aid, pl.value)
        if creds is None or pl is not Platform.meta:
            results.append({"platform": pl.value, "ok": False, "error": "ad account not connected"})
            continue
        cur = str(creds.get("currency") or "EUR").upper()
        safety.check_launch(aid, spec["daily_budget"], cur)
        try:
            taken = ent.record_publish(aid, 1, ref=f"adlaunch:{intent_id}:{pl.value}")
        except ent.EntitlementError as e:
            results.append({"platform": pl.value, "ok": False, "error": e.detail})
            continue
        variants = _variants(aid, spec["brand"], spec["objective"], pl, spec["ads"])
        camp = Campaign(id=secrets.token_hex(6), brand=spec["brand"], platform=pl, objective=spec["objective"],
                        daily_budget=spec["daily_budget"], currency=cur, landing_url=spec["landing_url"])
        pub = get_publisher(pl, dry_run=False, credentials=creds, options=spec["options"], live_authorized=True)
        pub.spend_guard.max_daily_budget = float("inf")      # the tenant caps were checked above
        try:
            res = pub.create_campaign(camp, variants)
        except Exception as e:
            ent.refund_publish(aid, taken, ref=f"adlaunch:{intent_id}:{pl.value}")
            results.append({"platform": pl.value, "ok": False, "error": _clip(e, 300)})
            continue
        if res.dry_run or not res.ok:
            ent.refund_publish(aid, taken, ref=f"adlaunch:{intent_id}:{pl.value}")
            results.append({"platform": pl.value, "ok": False, "error": res.message})
            continue
        ad_ids = list((res.response or {}).get("ad_ids") or [])
        now = time.time()
        rec = {"platform": pl.value, "brand": spec["brand"], "clientId": client.get("id", ""),
               "objective": spec["objective"].value, "adAccountId": creds.get("ad_account_id"),
               "currency": cur, "dailyBudget": spec["daily_budget"], "externalId": res.external_id,
               "adsetIds": list((res.response or {}).get("adset_ids") or []),
               "ads": [{"adId": str(ad_ids[i]) if i < len(ad_ids) and ad_ids[i] else "",
                        "headline": v.ad_copy.headline, "primaryText": v.ad_copy.primary_text,
                        "description": v.ad_copy.description or "", "cta": v.ad_copy.cta,
                        "imageId": (v.ad_copy.extra or {}).get("image_id") or "", "link": spec["landing_url"],
                        "status": "paused", "source": "launch", "createdAt": now}
                       for i, v in enumerate(variants)],
               "status": "paused", "landingUrl": spec["landing_url"], "countries": spec["options"]["countries"],
               "createdBy": str(user.get("id") or ""), "createdAt": now, "launchIntent": intent_id,
               "totals": {}, "lastSyncAt": None}
        cid = "ac_" + secrets.token_hex(8)
        saved = s_.put_record(CAMPAIGNS, cid, rec, aid)
        results.append({"platform": pl.value, "ok": True, "campaign": public(saved)})
    if any(r.get("ok") for r in results):
        from . import insights

        insights.schedule(aid)
    return {"results": results}


# --------------------------------------------------------------------------- #
# Campaign records + status changes
# --------------------------------------------------------------------------- #
def public(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    keep = ("id", "platform", "brand", "clientId", "objective", "currency", "dailyBudget", "externalId",
            "status", "landingUrl", "countries", "createdAt", "totals", "lastSyncAt", "fatigue")
    out = {k: rec.get(k) for k in keep}
    out["ads"] = [{k: a.get(k) for k in ("adId", "headline", "primaryText", "cta", "imageId", "status", "source",
                                          "metrics", "fatigue")} for a in rec.get("ads") or []]
    return out


def get_campaign(account_id: Optional[str], cid: str) -> Optional[dict]:
    if not isinstance(cid, str) or not _ACID.match(cid):
        return None
    return _store().get_record(CAMPAIGNS, cid, _aid(account_id))


def list_campaigns(account_id: Optional[str], brands: Optional[set] = None) -> list:
    rows = _store().list_records(CAMPAIGNS, _aid(account_id), limit=500)
    if brands is not None:
        rows = [r for r in rows if r.get("brand") in brands]
    return sorted(rows, key=lambda r: r.get("createdAt") or 0, reverse=True)


def save_campaign(account_id: Optional[str], rec: dict) -> dict:
    return _store().put_record(CAMPAIGNS, rec["id"], {k: v for k, v in rec.items()
                                                      if k not in ("id", "accountId", "updatedAt")},
                               _aid(account_id))


def live_publisher(account_id: Optional[str], rec: dict):
    from ..platforms.registry import get_publisher
    from . import accounts

    creds = accounts.publisher_credentials(account_id, rec.get("platform") or "")
    if creds is None:
        raise LaunchError("reconnect the ad account", 409)
    if creds.get("ad_account_id") != rec.get("adAccountId"):
        raise LaunchError("this campaign belongs to a different ad account than the one selected", 409)
    return get_publisher(Platform(rec["platform"]), dry_run=False, credentials=creds, live_authorized=True)


def set_status(account_id: Optional[str], user: dict, cid: str, status: str, password: str = "") -> dict:
    """``active`` needs the password and passes the daily-total and monthly caps;
    ``paused`` is always allowed."""
    from . import safety

    aid = _aid(account_id)
    rec = get_campaign(aid, cid)
    if not rec:
        raise LaunchError("unknown campaign", 404)
    if status not in ("active", "paused"):
        raise LaunchError("status must be active or paused")
    pub = live_publisher(aid, rec)
    if status == "active":
        reauth(user, password)
        others = sum(float(r.get("dailyBudget") or 0) for r in list_campaigns(aid)
                     if r.get("status") == "active" and r["id"] != cid and r.get("currency") == rec.get("currency"))
        safety.check_activation(aid, float(rec.get("dailyBudget") or 0), rec.get("currency") or "", others)
        objs = [a["adId"] for a in rec.get("ads") or [] if a.get("adId") and a.get("status") != "replaced"]
        objs += list(rec.get("adsetIds") or []) + [rec["externalId"]]
        for oid in objs:
            pub.set_status(oid, "ACTIVE")
        for a in rec.get("ads") or []:
            if a.get("status") == "paused":
                a["status"] = "active"
    else:
        pub.set_status(rec["externalId"], "PAUSED")
    rec = dict(rec)
    rec["status"] = status
    return save_campaign(aid, rec)
