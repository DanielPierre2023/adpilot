"""Credit economics + per-account plan/providers/keys/metering."""
from __future__ import annotations

from adpilot import billing


# --------------------------------------------------------------------------- #
# billing (pure)
# --------------------------------------------------------------------------- #
def test_op_credits():
    assert billing.op_credits("image", n=3) == 3            # 1 credit / image
    assert billing.op_credits("video", n=1) == 50           # a 15s video = 50 credits
    assert billing.op_credits("video", n=2) == 100
    assert billing.op_credits("copy") == 0                  # copy bundled/free


def test_credits_to_eur_adds_credit_margin():
    # 100 credits cost us 100*0.046 = €4.60; retail adds the 70% margin -> /0.30
    assert billing.credits_to_eur(100, billed=False) == round(100 * 0.046, 4)
    assert billing.credits_to_eur(100, billed=True) == round(4.6 / 0.30, 4)
    assert billing.topup_price_eur(1000) == round(1000 * 0.046 / 0.30, 2)


def test_every_plan_holds_at_least_50pct_margin():
    for key in ("starter", "growth", "pro", "scale"):
        assert billing.plan_margin(key) >= 0.50, (key, billing.plan_margin(key))
    # the lean Starter is the fattest margin, Pro/Scale sit near the 50% floor
    assert billing.plan_margin("starter") > billing.plan_margin("pro")


def test_plans_catalogue_shape():
    plans = {p["plan"]: p for p in billing.plans()}
    assert set(plans) == {"trial", "starter", "growth", "pro", "scale"}
    assert plans["trial"]["price_gross_eur"] == 0.0 and plans["trial"]["video"] is False
    assert plans["starter"]["images"] == 100 and plans["starter"]["videos"] == 2
    assert plans["pro"]["images"] == 1000 and plans["pro"]["videos"] == 20   # 1000 / 50
    assert plans["scale"]["brands"] == -1                                    # unlimited
    assert plans["starter"]["price_gross_eur"] == round(19.0 * 1.19, 2)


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
    accounts.get_or_create("acme")                           # no plan -> trial
    u = accounts.usage("acme")
    assert u["plan"] == "trial" and u["included"] == 3 and u["video_allowed"] is False


def test_set_plan_sets_allowance_and_video(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme")
    accounts.set_plan("acme", "pro")
    u = accounts.usage("acme")
    assert u["included"] == 1000 and u["video_allowed"] is True
    accounts.set_plan("acme", "trial")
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


def test_meter_counts_and_overage_eur(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="starter")           # 100 credits
    accounts.meter("acme", 60)
    u = accounts.usage("acme")
    assert u["used"] == 60 and u["remaining"] == 40 and u["over_allowance"] == 0
    accounts.meter("acme", 60)                                # 120 > 100
    u = accounts.usage("acme")
    assert u["used"] == 120 and u["over_allowance"] == 20
    assert u["overage_eur"] == billing.topup_price_eur(20)


def test_meter_never_blocks_unlimited(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.meter(accounts.DEFAULT_ACCOUNT, 999999)
    u = accounts.usage(accounts.DEFAULT_ACCOUNT)
    assert u["unlimited"] is True and u["used"] == 999999 and u["remaining"] is None


def test_topup_increases_allowance(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="starter")           # 100
    accounts.topup("acme", 500)
    u = accounts.usage("acme")
    assert u["purchased"] == 500 and u["allowance"] == 600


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


def test_trial_hard_capped_paid_unlimited(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("t")                              # trial: 3, hard-capped
    assert accounts.hard_capped(accounts.get_account("t")) is True
    assert accounts.remaining_credits(accounts.get_account("t")) == 3
    accounts.meter("t", 2)
    assert accounts.remaining_credits(accounts.get_account("t")) == 1
    accounts.set_plan("t", "starter")                        # paid: not hard-capped
    assert accounts.hard_capped(accounts.get_account("t")) is False
    # owner / unlimited -> no cap
    assert accounts.remaining_credits(accounts.ensure_default()) is None
