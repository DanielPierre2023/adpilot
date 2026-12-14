"""Account API: plans, per-account providers, BYO keys, credit metering, trial guard."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def _brand(c):
    c.post("/brands", json={"name": "Demo", "slug": "demo",
                            "url": "https://demo.example", "languages": ["en"]})


# --------------------------------------------------------------------------- #
# plans + account
# --------------------------------------------------------------------------- #
def test_plans_endpoint(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    js = c.get("/plans").json()
    plans = {p["plan"]: p for p in js["plans"]}
    assert plans["free"]["price_net_eur"] == 0.0 and plans["free"]["video"] is False
    # gross is a display estimate for the visitor's country (consumers see VAT-inclusive
    # totals); checkout still sends net prices and Stripe Tax computes the final VAT
    assert plans["creator"]["price_gross_eur"] == round(plans["creator"]["price_net_eur"] * 1.19, 2)
    assert js["vat"]["country"] == "CY" and js["vat"]["rate"] == "19"   # display text, as on the landing
    assert plans["free"]["credits"] == 10 and plans["free"]["publishes"] == 3
    assert plans["creator"]["credits"] == 150 and plans["agency"]["publishes"] == 400
    assert "owner" not in plans
    assert "margins" not in js and "credit_cost_eur" not in js     # internal: admin only
    assert all("margin_at_full_use" not in p for p in js["plans"])
    assert js["video_credits"] == 59              # a standard 15s video


def test_account_default_owner_unlimited(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.get("/account").json()
    assert a["id"] == "default" and a["credits"]["unlimited"] is True
    assert a["video_allowed"] is True
    assert a["providers"] == {"image": "i1", "video": "v1"}   # engine ids are aliased for the browser
    assert a["keys_set"] == []
    assert a["plan_name"] == "Owner"                           # the plan's display name, not its id


def test_account_shows_the_plan_display_name(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    cust = TestClient(c.app)
    cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    a = cust.get("/account").json()
    assert a["plan"] == "free" and a["plan_name"] == "Free"


def test_set_provider(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.post("/account/providers", json={"media": "image", "engine": "i3"}).json()
    assert a["providers"]["image"] == "i3" and a["providers"]["video"] == "v1"
    assert c.post("/account/providers", json={"media": "audio", "engine": "x"}).status_code == 400


def test_set_plan_requires_checkout(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    for plan in ("pro", "owner", "enterprise"):
        r = c.post("/account/plan", json={"plan": plan})
        assert r.status_code == 402 and r.json()["checkout"] is True and "url" not in r.json()
    assert c.get("/account").json()["plan"] == "owner"        # unchanged
    from adpilot import accounts

    a = accounts.public(accounts.set_plan("default", "pro"))   # the server-side lever still works
    assert a["plan"] == "agency" and a["credits"]["remaining"] == 1400     # "pro" is the old name


def test_byo_key_write_only(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.post("/account/keys", json={"provider": "i1", "key": "sk-secret-123"}).json()
    assert "i1" in a["keys_set"]
    assert "sk-secret-123" not in c.get("/account").text
    assert "i1" not in c.delete("/account/keys/i1").json()["keys_set"]


def test_byo_keys_are_limited_to_the_allowed_vendors(monkeypatch, tmp_path):
    """Customers bring keys for four vendors only: OpenAI / Gemini (pictures), ElevenLabs
    (voice) and fal.ai (video). Every other engine name — the house video aggregator
    included — is refused with a stable code; removing a legacy key still works."""
    c = _client(monkeypatch, tmp_path)
    for p in ("i1", "i2", "openai", "google", "elevenlabs", "fal"):
        r = c.post("/account/keys", json={"provider": p, "key": "k-" + p})
        assert r.status_code == 200, (p, r.text)
    keys = set(c.get("/account").json()["keys_set"])
    assert {"i1", "i2", "elevenlabs", "fal"} <= keys
    for p in ("i3", "flux", "v1", "kling", "seedance", "v4", "runway", "v5", "wavespeed", "anthropic", "evil"):
        r = c.post("/account/keys", json={"provider": p, "key": "k"})
        assert r.status_code == 400 and r.json()["code"] == "byo_provider_not_allowed", (p, r.text)
        assert r.headers["X-AdPilot-Code"] == "byo_provider_not_allowed"
    assert set(c.get("/account").json()["keys_set"]) == keys
    assert c.delete("/account/keys/v1").status_code == 200           # legacy clean-up stays possible
    assert "fal" not in c.delete("/account/keys/fal").json()["keys_set"]


def test_account_reports_own_key_savings(monkeypatch, tmp_path):
    """The Settings usage panel reads credits used / left, own-key generations (credit
    equivalents) and their EUR value from GET /account."""
    c = _client(monkeypatch, tmp_path)
    a = c.get("/account").json()
    assert set(a["credits"]) >= {"used", "remaining", "unlimited"} and set(a["byo"]) >= {"allowed", "used", "remaining"}
    assert a["byo_saved_eur"] == 0.0 and "periodEnd" in a
    from adpilot import billing
    from adpilot import entitlements as ent
    from adpilot.api.app import app  # noqa: F401  (store already configured by _client)

    res = ent.reserve("default", "image", 3, byo=True, meta={"route": "test"}) if ent.plan(ent.plan_of("default"))["byo"] else None
    if res is not None:
        ent.commit(res, used_units=3, ref="test")
        a = c.get("/account").json()
        assert a["byo"]["used"] == 9 and a["byo_saved_eur"] == billing.credits_to_eur(9)   # 3 pictures x 3 credits


def test_topup_requires_checkout(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/account/topup", json={"credits": 500})
    assert r.status_code == 402 and r.json()["checkout"] is True
    from adpilot import accounts

    assert accounts.usage("default")["purchased"] == 0
    assert accounts.topup("default", 500)["purchased"] == 500   # server-side lever


# --------------------------------------------------------------------------- #
# metering + trial guard
# --------------------------------------------------------------------------- #
def test_generate_meters_credits(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    r = c.post("/generate", json={"brand": "demo", "platforms": ["meta"],
                                  "n_variants": 2, "want_images": False})
    assert r.status_code == 200
    # no AI images were made (want_images False) -> 0 credits charged (copy is free)
    meta = r.json().get("meta") or {}
    assert meta.get("credits_used") == 0
    assert "account_usage" in meta


def test_video_blocked_on_trial(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    from adpilot import accounts

    accounts.set_plan("default", "trial")                     # force the workspace onto trial
    r = c.post("/video", json={"brand": "demo", "platform": "meta", "duration": 15})
    assert r.status_code == 402 and "free plan" in r.json()["detail"].lower()
    assert r.headers["X-AdPilot-Code"] == "not_in_plan"
    # back on a paid plan, video works
    accounts.set_plan("default", "starter")
    assert c.post("/video", json={"brand": "demo", "platform": "meta", "duration": 15}).status_code == 202


# --------------------------------------------------------------------------- #
# BYO-key override plumbing (unit)
# --------------------------------------------------------------------------- #
def test_secret_override_wins(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)
    from adpilot import secrets

    tok = secrets.set_key_overrides({"OPENAI_API_KEY": "sk-byo"})
    try:
        assert secrets.get_secret("OPENAI_API_KEY") == "sk-byo"
    finally:
        secrets.reset_key_overrides(tok)
    assert secrets.get_secret("OPENAI_API_KEY") != "sk-byo"


def test_image_engine_override(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)
    from adpilot.providers.images import get_image_providers

    assert [p.name for p in get_image_providers(engine="none")] == ["none"]
