"""Credit economics + per-account plan/providers/keys/metering."""
from __future__ import annotations

from adpilot import billing


# --------------------------------------------------------------------------- #
# billing (pure)
# --------------------------------------------------------------------------- #
def test_op_credits():
    assert billing.op_credits("image", n=3) == 9            # a standard image = 3 credits (margin review, Dec 2026)
    assert billing.op_credits("video", n=1) == 59           # a standard 15s video = 59 credits
    assert billing.op_credits("video", n=2) == 118
    assert billing.op_credits("copy") == 0                  # copy bundled/free


def test_credits_to_eur_adds_credit_margin():
    # 100 credits cost us 100*0.046 = €4.60; retail adds the 70% margin -> /0.30
    assert billing.credits_to_eur(100, billed=False) == round(100 * 0.046, 4)
    assert billing.credits_to_eur(100, billed=True) == round(4.6 / 0.30, 4)
    assert billing.topup_price_eur(1000) == round(1000 * 0.046 / 0.30, 2)


def test_every_plan_holds_at_least_50pct_margin():
    for key in ("creator", "business", "agency", "agency_pro"):
        assert billing.plan_margin(key) >= 0.50, (key, billing.plan_margin(key))
    assert billing.plan_margin("creator") > billing.plan_margin("agency_pro")
    assert billing.plan_margin("starter") == billing.plan_margin("creator")   # old names alias


def test_plans_catalogue_shape():
    plans = {p["plan"]: p for p in billing.plans()}
    assert set(plans) == {"free", "creator", "business", "agency", "agency_pro", "enterprise"}
    assert plans["free"]["price_net_eur"] == 0.0 and plans["free"]["video"] is False
    assert all("price_gross_eur" not in p for p in plans.values())   # Stripe Tax computes VAT
    assert plans["free"]["credits"] == 10 and plans["free"]["credits_one_time"] is True
    assert plans["creator"]["images"] == 50 and plans["creator"]["videos"] == 2       # 150 // 3, 150 // 59
    assert plans["agency"]["credits"] == 1400 and plans["agency"]["byo_gen_cap"] == 4000
    assert plans["business"]["paid_networks"] == ["meta", "google", "tiktok", "linkedin"]
    assert plans["creator"]["price_net_eur"] == 29.0 and plans["creator"]["price_annual_month_eur"] == 24.0
    assert plans["enterprise"]["custom"] is True and plans["enterprise"]["purchasable"] is False


# --------------------------------------------------------------------------- #
# accounts (store-backed)
# --------------------------------------------------------------------------- #
def _accounts(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts

    accounts.invalidate()
    return accounts


def test_default_account_owner_unlimited_video(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    d = accounts.ensure_default()
    assert d["plan"] == "owner" and d["credits"]["included"] < 0
    u = accounts.usage(accounts.DEFAULT_ACCOUNT)
    assert u["unlimited"] is True and u["remaining"] is None and u["video_allowed"] is True


def test_new_account_starts_on_trial_no_video(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                           # no plan -> free
    u = accounts.usage("acme")
    assert u["plan"] == "free" and u["included"] == 10 and u["video_allowed"] is False


def test_set_plan_sets_allowance_and_video(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme")
    accounts.set_plan("acme", "agency")
    u = accounts.usage("acme")
    assert u["included"] == 1400 and u["video_allowed"] is True
    accounts.set_plan("acme", "free")
    assert accounts.usage("acme")["video_allowed"] is False


def test_provider_override_and_house_default(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="pro")
    assert accounts.provider_for(accounts.get_account("acme"), "image") == "openai"
    accounts.set_provider("acme", "image", "flux")
    assert accounts.provider_for(accounts.get_account("acme"), "image") == "flux"
    assert accounts.provider_for(accounts.get_account("acme"), "video") == "kling"


def test_byo_key_stored_and_hidden(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.set_key("acme", "openai", "sk-secret")
    assert accounts.key_for(accounts.get_account("acme"), "openai") == "sk-secret"
    pub = accounts.public(accounts.get_account("acme"))
    assert "openai" in pub["keys_set"] and "sk-secret" not in __import__("json").dumps(pub)
    accounts.delete_key("acme", "openai")
    assert accounts.key_for(accounts.get_account("acme"), "openai") is None


def test_meter_counts_and_never_accrues_overage(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")           # 150 credits
    accounts.meter("acme", 100)
    u = accounts.usage("acme")
    assert u["used"] == 100 and u["remaining"] == 50 and u["over_allowance"] == 0
    accounts.meter("acme", 100)                               # legacy meter: takes what is left
    u = accounts.usage("acme")
    assert u["used"] == 200 and u["remaining"] == 0           # hard cap: no overage, no bill
    assert u["over_allowance"] == 0 and u["overage_eur"] == 0.0


def test_meter_never_blocks_unlimited(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.meter(accounts.DEFAULT_ACCOUNT, 999999)
    u = accounts.usage(accounts.DEFAULT_ACCOUNT)
    assert u["unlimited"] is True and u["used"] == 999999 and u["remaining"] is None


def test_topup_increases_allowance(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")           # 150
    accounts.topup("acme", 500)
    u = accounts.usage("acme")
    assert u["purchased"] == 500 and u["remaining"] == 650


def test_video_allowed_helper(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("t1")                             # trial
    accounts.get_or_create("p1", plan="growth")
    assert accounts.video_allowed(accounts.get_account("t1")) is False
    assert accounts.video_allowed(accounts.get_account("p1")) is True


def test_env_key_overrides_mapping(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    ov = accounts.env_key_overrides({"providers": {"keys": {"openai": "sk-1", "google": "g-1"}}})
    assert ov["OPENAI_API_KEY"] == "sk-1"
    assert ov["GEMINI_API_KEY"] == "g-1" and ov["GOOGLE_API_KEY"] == "g-1"


def test_every_customer_plan_is_hard_capped(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("t")                              # free: 10, hard-capped
    assert accounts.hard_capped(accounts.get_account("t")) is True
    assert accounts.remaining_credits(accounts.get_account("t")) == 10
    accounts.meter("t", 2)
    assert accounts.remaining_credits(accounts.get_account("t")) == 8
    accounts.set_plan("t", "creator")                        # paid plans are hard-capped too
    assert accounts.hard_capped(accounts.get_account("t")) is True
    assert accounts.remaining_credits(accounts.get_account("t")) == 150
    # owner / unlimited -> no cap
    assert accounts.remaining_credits(accounts.ensure_default()) is None
