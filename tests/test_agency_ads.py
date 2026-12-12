"""Per-tenant paid ads: Meta payloads (currency, promoted object, targeting), the
explicit launch flow (caps, typed phrase, password), PAUSED creation with the
account's own token, activation caps, insights + fatigue, the closed loop and the
legacy autopilot routes. Every Meta call is mocked (no network)."""
from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient

from adpilot.models import AdCopy, AdVariant, Campaign, Objective, Platform
from adpilot.platforms.base import SpendGuard
from adpilot.platforms.meta import MetaPublisher, to_minor

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
TOKEN = "tok-tenant-abc"


class _R:
    def __init__(self, data, status=200):
        self._d, self.status_code = data, status

    def json(self):
        return self._d


class FakeMeta:
    """Records every Graph call; answers like the Marketing API."""

    def __init__(self):
        self.posts, self.gets, self.n = [], [], 0
        self.daily, self.window = [], []

    def post(self, url, data=None, files=None, headers=None, timeout=None):
        self.n += 1
        self.posts.append({"url": url, "data": dict(data or {}), "headers": dict(headers or {})})
        if url.endswith("/adimages"):
            return _R({"images": {"img": {"hash": "hash1"}}})
        for suffix, prefix in (("/campaigns", "c"), ("/adsets", "as"), ("/adcreatives", "cr"), ("/ads", "ad")):
            if url.endswith(suffix):
                return _R({"id": f"{prefix}{self.n}"})
        return _R({"success": True})

    def get(self, url, params=None, headers=None, timeout=None):
        self.gets.append({"url": url, "params": dict(params or {}), "headers": dict(headers or {})})
        if url.endswith("/adspixels"):
            return _R({"data": [{"id": "px1", "name": "Main pixel"}]})
        if url.endswith("/insights"):
            return _R({"data": self.daily if (params or {}).get("time_increment") else self.window})
        return _R({"data": []})

    def path_posts(self, suffix):
        return [p for p in self.posts if p["url"].endswith(suffix)]


@pytest.fixture()
def fake(monkeypatch):
    import httpx

    f = FakeMeta()
    monkeypatch.setattr(httpx, "post", f.post)
    monkeypatch.setattr(httpx, "get", f.get)
    return f


@pytest.fixture()
def env(monkeypatch, tmp_path, fake):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("META_ACCESS_TOKEN", "META_AD_ACCOUNT_ID", "META_PAGE_ID", "ADPILOT_LIVE_CONFIRM"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit.reset()
    from adpilot.api.app import app

    admin, owner = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = owner.post("/auth/signup", json={"email": "o@agency.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "agency"}).status_code == 200
    r = owner.post("/brands", json={"slug": "acme", "name": "Acme", "url": "https://acme.example.com"})
    assert r.status_code == 200, r.text
    return app, admin, owner, aid


def _connect(aid, currency="EUR"):
    from adpilot.ads import accounts

    accounts.save(aid, "meta", access_token=TOKEN,
                  assets={"adAccounts": [{"id": "act_123", "name": "Acme ads", "currency": currency, "status": 1}],
                          "pages": [{"id": "pg1", "name": "Acme", "instagram_id": "ig1"}], "pixels": []})
    accounts.select(aid, "meta", {"ad_account_id": "act_123", "page_id": "pg1"})


def _image(owner):
    r = owner.post("/media/upload", json={"image": "data:image/png;base64," + base64.b64encode(PNG).decode()})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _spec(img, **kw):
    spec = {"brand": "acme", "platforms": ["meta"], "objective": "traffic", "daily_budget": 20,
            "countries": ["RO", "DE"], "landing_url": "https://shop.acme.test/sale",
            "ads": [{"headline": "Run further", "primary_text": "New trail shoes.", "cta": "Shop now",
                     "image_id": img}]}
    spec.update(kw)
    return spec


def _variant(i=1, image_id=None):
    return AdVariant(id=f"v{i}", platform=Platform.meta, objective=Objective.traffic,
                     ad_copy=AdCopy(platform=Platform.meta, headline=f"H{i}", primary_text=f"T{i}",
                                    extra={"image_id": image_id} if image_id else {}))


# --------------------------------------------------------------------------- #
# Payloads (PUB-10 / PUB-12)
# --------------------------------------------------------------------------- #
def test_meta_payload_currency_promoted_object_and_targeting():
    creds = {"access_token": "x", "ad_account_id": "act_1", "page_id": "pg", "instagram_id": "ig",
             "pixel_id": "px", "currency": "JPY"}
    pub = MetaPublisher(credentials=creds, options={"countries": ["jp"], "age_min": 21}, dry_run=True,
                        spend_guard=SpendGuard(max_daily_budget=1e9))
    camp = Campaign(id="c", brand="b", platform=Platform.meta, objective=Objective.sales, daily_budget=3000,
                    landing_url="https://shop.test/x")
    p = pub.create_campaign(camp, [_variant()]).payload
    assert p["currency"] == "JPY" and p["adset"]["daily_budget"] == 3000          # offset 1
    assert p["adset"]["promoted_object"] == {"pixel_id": "px", "custom_event_type": "PURCHASE"}
    assert p["adset"]["optimization_goal"] == "OFFSITE_CONVERSIONS"
    assert p["adset"]["targeting"]["geo_locations"] == {"countries": ["JP"]}
    assert p["adset"]["targeting"]["age_min"] == 21
    assert p["campaign"]["is_adset_budget_sharing_enabled"] is False
    assert p["campaign"]["status"] == "PAUSED" and p["adset"]["status"] == "PAUSED"
    spec = p["creatives"][0]["object_story_spec"]
    assert spec["instagram_user_id"] == "ig" and "instagram_actor_id" not in spec
    assert p["problems"] == []
    assert to_minor(20, "EUR") == 2000 and to_minor(20, "KRW") == 20

    # nothing defaulted: no countries, no landing URL, no pixel -> listed problems, no example.com
    bare = MetaPublisher(credentials={"access_token": "x", "ad_account_id": "act_1", "page_id": "pg"}, dry_run=True)
    camp2 = Campaign(id="c", brand="b", platform=Platform.meta, objective=Objective.leads, daily_budget=10)
    p2 = bare.create_campaign(camp2, [_variant()]).payload
    joined = " ".join(p2["problems"])
    assert "countries" in joined and "landing_url" in joined and "pixel_id" in joined
    assert "example.com" not in str(p2) and p2["adset"]["targeting"]["geo_locations"]["countries"] == []
    # awareness promotes the Page; traffic sends to the website
    aw = MetaPublisher(credentials=creds, options={"countries": ["RO"]}).create_campaign(
        Campaign(id="c", brand="b", platform=Platform.meta, objective=Objective.awareness, daily_budget=5,
                 landing_url="https://x.test"), [_variant()]).payload
    assert aw["adset"]["promoted_object"] == {"page_id": "pg"} and aw["adset"]["optimization_goal"] == "REACH"


def test_meta_live_create_uploads_image_and_returns_adset_ids(env, fake):
    app, admin, owner, aid = env
    img = _image(owner)
    creds = {"access_token": TOKEN, "ad_account_id": "act_9", "page_id": "pg", "currency": "EUR"}
    pub = MetaPublisher(credentials=creds, options={"countries": ["RO"]}, dry_run=False, live_authorized=True,
                        spend_guard=SpendGuard(max_daily_budget=1000))
    camp = Campaign(id="c", brand="acme", platform=Platform.meta, objective=Objective.traffic, daily_budget=20,
                    landing_url="https://shop.acme.test")
    res = pub.create_campaign(camp, [_variant(1, img), _variant(2)])
    assert res.ok and not res.dry_run
    assert res.response["adset_ids"] and len(res.response["ad_ids"]) == 2
    up = fake.path_posts("/adimages")
    from adpilot import gallery

    assert len(up) == 1 and base64.b64decode(up[0]["data"]["bytes"]) == gallery.load_image(img)
    assert all(p["headers"]["Authorization"] == f"Bearer {TOKEN}" for p in fake.posts)
    assert all(TOKEN not in p["url"] and TOKEN not in str(p["data"]) for p in fake.posts)
    assert fake.path_posts("/campaigns")[0]["data"]["status"] == "PAUSED"
    assert fake.path_posts("/adsets")[0]["data"]["daily_budget"] == 2000
    # budgets are updated on the AD SET, never the campaign id
    camp.external_id, camp.adset_ids = res.external_id, res.response["adset_ids"]
    fake.posts.clear()
    pub.update_budget(camp, 30)
    assert [p["url"].rsplit("/", 1)[1] for p in fake.posts] == camp.adset_ids
    assert fake.posts[0]["data"]["daily_budget"] == 3000


# --------------------------------------------------------------------------- #
# The explicit launch flow (PUB-08, SEC1-16)
# --------------------------------------------------------------------------- #
def test_launch_preview_confirm_creates_paused_campaign_with_tenant_token(env, fake):
    app, admin, owner, aid = env
    img = _image(owner)
    # not connected, no caps -> not ready, no intent
    r = owner.post("/ads/launch/preview", json=_spec(img))
    assert r.status_code == 200 and r.json()["ready"] is False and "intent_id" not in r.json()
    _connect(aid)
    assert owner.get("/ads/accounts").json()["networks"][0]["connection"]["ready"] is True
    assert TOKEN not in owner.get("/ads/accounts").text
    r = owner.post("/ads/launch/preview", json=_spec(img))
    assert r.json()["ready"] is False and any("caps" in p for p in r.json()["problems"])
    assert owner.put("/ads/settings", json={"currency": "EUR", "maxDailyPerLaunch": 50, "maxDailyTotal": 60,
                                            "maxMonthly": 1000}).status_code == 200
    assert owner.post("/ads/launch/preview", json=_spec(img, daily_budget=80)).json()["ready"] is False   # > cap
    assert owner.post("/ads/launch/preview", json=_spec(img, landing_url="http://x.test")).status_code == 400
    assert owner.post("/ads/launch/preview", json=_spec(img, countries=[])).status_code == 400
    pv = owner.post("/ads/launch/preview", json=_spec(img)).json()
    assert pv["ready"] is True and pv["phrase"] == "LAUNCH 20.00 EUR/DAY" and pv["summary"]["starts"] == "PAUSED"
    assert pv["plans"][0]["payload"]["adset"]["daily_budget"] == 2000
    assert fake.posts == []                                         # preview sends nothing
    body = {"intent_id": pv["intent_id"], "phrase": pv["phrase"], "password": "wrong-pass"}
    assert owner.post("/ads/launch/confirm", json=body).status_code == 401
    assert owner.post("/ads/launch/confirm", json={**body, "password": "password1", "phrase": "LAUNCH"}).status_code == 400
    assert fake.posts == []
    r = owner.post("/ads/launch/confirm", json={**body, "password": "password1"})
    assert r.status_code == 200, r.text
    res = r.json()["results"][0]
    assert res["ok"] is True and res["campaign"]["status"] == "paused"
    assert fake.path_posts("/campaigns")[0]["url"].endswith("act_123/campaigns")
    assert all(p["headers"]["Authorization"] == f"Bearer {TOKEN}" for p in fake.posts)
    # single use
    again = owner.post("/ads/launch/confirm", json={**body, "password": "password1"})
    assert again.status_code in (409, 410)
    cid = res["campaign"]["id"]
    assert owner.get(f"/ads/campaigns/{cid}").json()["externalId"].startswith("c")
    # an insights sync job is queued for the account
    from adpilot import jobs

    assert any(j.get("kind") == "ads.insights.sync" for j in __import__("adpilot.store", fromlist=["get_store"])
               .get_store().list_records(jobs.COLLECTION, aid, limit=50))

    # activation needs the password and respects the daily total cap
    fake.posts.clear()
    assert owner.post(f"/ads/campaigns/{cid}/activate", json={}).status_code == 401
    r = owner.post(f"/ads/campaigns/{cid}/activate", json={"password": "password1"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active"
    assert {p["data"]["status"] for p in fake.posts} == {"ACTIVE"} and len(fake.posts) >= 3
    pv2 = owner.post("/ads/launch/preview", json=_spec(img, daily_budget=45)).json()
    c2 = owner.post("/ads/launch/confirm", json={"intent_id": pv2["intent_id"], "phrase": pv2["phrase"],
                                                 "password": "password1"}).json()["results"][0]["campaign"]["id"]
    r = owner.post(f"/ads/campaigns/{c2}/activate", json={"password": "password1"})
    assert r.status_code == 409 and "daily cap" in r.json()["detail"]
    assert owner.post(f"/ads/campaigns/{cid}/pause").json()["status"] == "paused"

    # another tenant sees none of it
    other = TestClient(app)
    other.post("/auth/signup", json={"email": "z@other.com", "password": "password1"})
    assert other.get(f"/ads/campaigns/{cid}").status_code == 404
    assert other.get("/ads/campaigns").json()["campaigns"] == []
    assert other.post(f"/ads/campaigns/{cid}/pause").status_code in (403, 404)


def test_launch_gates_plan_permission_and_currency(env, fake):
    app, admin, owner, aid = env
    img = _image(owner)
    _connect(aid, currency="JPY")
    owner.put("/ads/settings", json={"currency": "EUR", "maxDailyPerLaunch": 50, "maxDailyTotal": 60,
                                     "maxMonthly": 1000})
    pv = owner.post("/ads/launch/preview", json=_spec(img)).json()
    assert pv["ready"] is False and any("JPY" in p for p in pv["problems"])     # caps currency mismatch
    owner.put("/ads/settings", json={"currency": "JPY", "maxDailyPerLaunch": 5000, "maxDailyTotal": 9000,
                                     "maxMonthly": 90000})
    pv = owner.post("/ads/launch/preview", json=_spec(img, daily_budget=3000)).json()
    assert pv["ready"] and pv["plans"][0]["payload"]["adset"]["daily_budget"] == 3000
    # a member without ads.spend can't launch
    owner.post("/account/members", json={"email": "m@agency.com", "password": "memberpass1",
                                         "permissions": ["campaigns.manage", "campaigns.view"]})
    mem = TestClient(app)
    mem.post("/auth/login", json={"email": "m@agency.com", "password": "memberpass1"})
    assert mem.post("/ads/launch/preview", json=_spec(img)).status_code == 403
    assert mem.put("/ads/settings", json={"maxMonthly": 1}).status_code == 403
    # nor confirm a launch (the intent is also bound to the user who previewed it)
    assert mem.post("/ads/launch/confirm", json={"intent_id": pv["intent_id"], "phrase": pv["phrase"],
                                                 "password": "memberpass1"}).status_code == 403
    # free plan: no paid networks
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "free"}).status_code == 200
    assert owner.post("/ads/launch/preview", json=_spec(img)).status_code == 402
    # auto mode: Agency plans + password
    assert owner.put("/ads/settings", json={"mode": "auto", "password": "password1"}).status_code == 402
    admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "agency"})
    assert owner.put("/ads/settings", json={"mode": "auto"}).status_code == 401
    r = owner.put("/ads/settings", json={"mode": "auto", "password": "password1"})
    assert r.status_code == 200 and r.json()["mode"] == "auto" and r.json()["autoConsentAt"]


def test_legacy_autopilot_routes_refuse_live_mode(env):
    app, admin, owner, aid = env
    r = owner.post("/autopilot/launch", json={"brand": "acme", "dry_run": False, "confirm_token": "x",
                                              "want_images": False})
    assert r.status_code == 400 and "/ads/launch" in r.json()["detail"]
    assert owner.post("/autopilot/optimize", json={"brand": "acme", "dry_run": False}).status_code == 400


# --------------------------------------------------------------------------- #
# Autopilot without Chromium (ENG-19) and dry-run apply (PUB-12)
# --------------------------------------------------------------------------- #
def test_autopilot_launch_without_renderer_and_dry_run_apply(env, monkeypatch):
    from adpilot.autopilot import orchestrator
    from adpilot.store import get_store

    app, admin, owner, aid = env
    monkeypatch.setattr(orchestrator, "renderer_available", lambda: False)

    class Boom:
        def __init__(self, *a, **k):
            raise AssertionError("the renderer must not start without Chromium")

    monkeypatch.setattr(orchestrator, "CreativeRenderer", Boom)
    r = owner.post("/autopilot/launch", json={"brand": "acme", "platforms": ["meta"]})   # want_images default
    assert r.status_code == 200, r.text
    camps = get_store().list_campaigns("acme", account_id=aid)
    assert camps and all(c.status.value == "draft" for c in camps)
    ap = orchestrator.Autopilot(dry_run=True, account_id=aid)
    ap.simulate_metrics("acme", seed=3)
    before = {c.id: c.daily_budget for c in get_store().list_campaigns("acme", account_id=aid)}
    ap.optimize("acme", apply=True)
    after = {c.id: c.daily_budget for c in get_store().list_campaigns("acme", account_id=aid)}
    assert before == after                      # dry-run apply never changes stored budgets
    # a tenant without a connection never falls back to the operator's env credentials
    monkeypatch.setenv("META_ACCESS_TOKEN", "operator-token")
    assert ap._credentials(Platform.meta) == {}


# --------------------------------------------------------------------------- #
# Insights, fatigue and the closed loop
# --------------------------------------------------------------------------- #
def test_fatigue_detection_rules():
    from adpilot.ads.insights import detect

    th = {"frequency": 3.5, "ctrDrop": 0.3, "cpaRise": 0.4}
    days = [{"date": f"2026-12-0{i}", "impressions": 1000, "clicks": 30, "spend": 10, "conversions": 2}
            for i in range(1, 5)]
    days += [{"date": f"2026-12-0{i}", "impressions": 1000, "clicks": 10, "spend": 10, "conversions": 1}
             for i in range(5, 8)]
    assert detect(days, 2.0, th) == ["ctr_decay", "cpa_rise"]
    assert detect(days[:3], 4.0, th) == ["frequency"]
    assert detect([dict(d, clicks=30, conversions=2) for d in days], 1.0, th) == []


def _launch_live(owner, aid, fake, budget=20):
    _connect(aid)
    owner.put("/ads/settings", json={"currency": "EUR", "maxDailyPerLaunch": 50, "maxDailyTotal": 60,
                                     "maxMonthly": 1000})
    img = _image(owner)
    spec = _spec(img, daily_budget=budget)
    spec["ads"].append({"headline": "Second", "primary_text": "Another angle.", "image_id": img})
    pv = owner.post("/ads/launch/preview", json=spec).json()
    r = owner.post("/ads/launch/confirm", json={"intent_id": pv["intent_id"], "phrase": pv["phrase"],
                                                "password": "password1"})
    camp = r.json()["results"][0]["campaign"]
    owner.post(f"/ads/campaigns/{camp['id']}/activate", json={"password": "password1"})
    return camp


def _insights(fake, ad_a, ad_b):
    fake.daily = []
    for i in range(1, 8):
        recent = i >= 5
        fake.daily.append({"ad_id": ad_a, "adset_id": "as", "date_start": f"2026-12-0{i}", "impressions": "2000",
                           "reach": "900", "frequency": "1.2", "clicks": "20" if recent else "60", "spend": "8.5",
                           "actions": [{"action_type": "purchase", "value": "1"}],
                           "action_values": [{"action_type": "purchase", "value": "40"}]})
        fake.daily.append({"ad_id": ad_b, "adset_id": "as", "date_start": f"2026-12-0{i}", "impressions": "2000",
                           "reach": "1500", "frequency": "1.1", "clicks": "70", "spend": "8.5", "actions": []})
    fake.window = [{"ad_id": ad_a, "frequency": "2.1"}, {"ad_id": ad_b, "frequency": "1.4"}]


def test_insights_fatigue_ask_mode_queues_variants_and_approval_swaps(env, fake):
    from adpilot.ads import insights

    app, admin, owner, aid = env
    camp = _launch_live(owner, aid, fake)
    ad_a, ad_b = camp["ads"][0]["adId"], camp["ads"][1]["adId"]
    _insights(fake, ad_a, ad_b)
    owner.put("/ads/settings", json={"mode": "ask"})
    out = insights.sync_account(aid)
    assert out["synced"] == 1 and out["fatigued"] == 1 and not out["errors"], out
    rec = owner.get(f"/ads/campaigns/{camp['id']}").json()
    a = next(x for x in rec["ads"] if x["adId"] == ad_a)
    assert a["fatigue"] == ["ctr_decay"] and a["metrics"]["impressions"] == 14000
    assert all(g["headers"]["Authorization"] == f"Bearer {TOKEN}" for g in fake.gets if "insights" in g["url"])
    rep = owner.get("/ads/report").json()
    assert rep["creatives"][0]["adId"] == ad_b                 # best CTR first
    assert len([s for s in rep["series"] if s["currency"] == "EUR"]) == 7
    assert rep["totals"]["EUR"]["spend"] == round(8.5 * 14, 2)
    # an approval request with fresh variants (source loop) and the winner's image
    aps = owner.get("/approvals").json()
    aps = aps.get("approvals", aps) if isinstance(aps, dict) else aps
    loop_ap = next(x for x in aps if x.get("source") == "loop")
    from adpilot import approvals

    full = approvals.get(aid, loop_ap["id"])
    assert full["items"][0]["kind"] == "variant" and full["items"][0].get("imageId")
    assert full["items"][0]["data"] == {"campaignId": camp["id"], "adId": ad_a}
    assert owner.get(f"/approvals/{loop_ap['id']}").status_code == 200
    # synced again: the same ad isn't queued twice
    insights.sync_account(aid)
    aps2 = owner.get("/approvals").json()
    aps2 = aps2.get("approvals", aps2) if isinstance(aps2, dict) else aps2
    assert len([x for x in aps2 if x.get("source") == "loop"]) == 1
    # approving swaps: a new ACTIVE ad in the ad set, the fatigued ad paused
    fake.posts.clear()
    r = owner.post(f"/approvals/{loop_ap['id']}/decision", json={"decision": "approve"})
    assert r.status_code == 200, r.text
    assert fake.path_posts("/ads")[0]["data"]["status"] == "ACTIVE"
    assert any(p["url"].endswith("/" + ad_a) and p["data"]["status"] == "PAUSED" for p in fake.posts)
    rec = owner.get(f"/ads/campaigns/{camp['id']}").json()
    assert next(x for x in rec["ads"] if x["adId"] == ad_a)["status"] == "replaced"
    assert any(x["source"] == "loop" for x in rec["ads"])


def test_auto_mode_swaps_and_monthly_cap_pauses(env, fake):
    from adpilot.ads import insights

    app, admin, owner, aid = env
    camp = _launch_live(owner, aid, fake)
    ad_a, ad_b = camp["ads"][0]["adId"], camp["ads"][1]["adId"]
    _insights(fake, ad_a, ad_b)
    assert owner.put("/ads/settings", json={"mode": "auto", "password": "password1"}).status_code == 200
    fake.posts.clear()
    insights.sync_account(aid)
    assert fake.path_posts("/ads"), "auto mode adds the fresh variant"
    rec = owner.get(f"/ads/campaigns/{camp['id']}").json()
    assert next(x for x in rec["ads"] if x["adId"] == ad_a)["status"] == "replaced"
    # monthly cap reached -> active campaigns are paused
    from datetime import datetime, timezone

    month = datetime.now(timezone.utc).strftime("%Y-%m")
    for f in fake.daily:
        f["date_start"] = f"{month}-{f['date_start'][-2:]}"
    owner.put("/ads/settings", json={"maxMonthly": 10})
    fake.posts.clear()
    out = insights.sync_account(aid)
    assert out["paused_for_cap"] == [camp["id"]]
    assert owner.get(f"/ads/campaigns/{camp['id']}").json()["status"] == "paused"
    assert owner.post(f"/ads/campaigns/{camp['id']}/activate", json={"password": "password1"}).status_code == 409


def test_meta_ads_connector_stores_sealed_token_and_preselects(env, fake, monkeypatch):
    from adpilot.ads import accounts
    from adpilot.publish.base import TokenSet

    app, admin, owner, aid = env
    real_get = fake.get

    def get(url, params=None, headers=None, timeout=None):
        if url.endswith("/me/adaccounts"):
            return _R({"data": [{"id": "act_77", "name": "Shop", "currency": "RON", "account_status": 1}]})
        if url.endswith("/me/accounts"):
            return _R({"data": [{"id": "pg7", "name": "Shop page", "instagram_business_account": {"id": "ig7"}}]})
        return real_get(url, params=params, headers=headers, timeout=timeout)

    import httpx

    monkeypatch.setattr(httpx, "get", get)
    out = accounts.META_ADS.connect(aid, TokenSet(access_token=TOKEN, scopes=accounts.META_ADS.scopes))
    assert out == {"meta_ads": {"ad_accounts": 1, "pages": 1}}
    rec = accounts.get(aid, "meta")
    assert TOKEN not in str(rec["token"]) and accounts.token(aid, "meta") == TOKEN
    creds = accounts.publisher_credentials(aid, "meta")
    assert creds["ad_account_id"] == "act_77" and creds["page_id"] == "pg7" and creds["currency"] == "RON"
    assert creds["instagram_id"] == "ig7"
    view = owner.get("/ads/accounts").json()["networks"][0]
    assert view["connect"] == "/connect/meta_ads/start" and view["connection"]["pixels"][0]["id"] == "px1"
    assert TOKEN not in owner.get("/ads/accounts").text
    # picks are validated against the fetched lists
    assert owner.put("/ads/accounts/meta", json={"page_id": "not-mine"}).status_code == 400
    assert owner.put("/ads/accounts/meta", json={"pixel_id": "px1"}).json()["selected"]["pixel_id"] == "px1"
    # another account has no connection
    assert accounts.publisher_credentials("someone-else", "meta") is None
    assert owner.delete("/ads/accounts/meta").json() == {"disconnected": True}
    assert accounts.publisher_credentials(aid, "meta") is None


def test_autopilot_launch_when_browser_is_missing(env, monkeypatch):
    """Playwright installed but Chromium absent: launch still returns the copy plan."""
    from adpilot.autopilot import orchestrator

    app, admin, owner, aid = env
    monkeypatch.setattr(orchestrator, "renderer_available", lambda: True)

    class NoBrowser:
        def __enter__(self):
            raise RuntimeError("Executable doesn't exist")

    monkeypatch.setattr(orchestrator, "CreativeRenderer", NoBrowser)
    r = owner.post("/autopilot/launch", json={"brand": "acme", "platforms": ["meta"]})
    assert r.status_code == 200, r.text
    assert r.json()["campaigns"][0]["platform"] == "meta"


def test_insights_job_reschedules_only_while_campaigns_exist(env, fake):
    from adpilot import jobs
    from adpilot.ads import insights
    from adpilot.store import get_store

    app, admin, owner, aid = env
    job = insights.schedule(aid, delay_s=0)
    jobs.run_pending(limit=5)
    assert get_store().get_record(jobs.COLLECTION, job["id"], aid)["status"] == "succeeded"
    queued = [j for j in get_store().list_records(jobs.COLLECTION, aid, limit=50) if j.get("status") == "queued"]
    assert queued == []                                     # no campaigns: the chain stops
    camp = _launch_live(owner, aid, fake)
    _insights(fake, camp["ads"][0]["adId"], camp["ads"][1]["adId"])
    rec = get_store().list_records(jobs.COLLECTION, aid, limit=50)
    pending = [j for j in rec if j.get("kind") == insights.JOB and j.get("status") == "queued"]
    assert len(pending) == 1                                # the launch queued the next sync
