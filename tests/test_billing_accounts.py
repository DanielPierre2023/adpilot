"""Token economics + per-account providers/keys/metering."""
from __future__ import annotations

import math

from adpilot import billing


# --------------------------------------------------------------------------- #
# billing (pure)
# --------------------------------------------------------------------------- #
def test_tokens_round_up_and_floor_at_zero():
    assert billing.to_tokens(0) == 0
    assert billing.to_tokens(0.0001) == 1          # any non-zero cost is >= 1 token
    assert billing.to_tokens(0.10) == 10           # €0.10 / €0.01


def test_billed_eur_adds_margin_raw_does_not():
    # 1000 tokens cost us €10; billed adds the 30% gross margin -> 10/0.7
    assert billing.tokens_to_eur(1000, billed=False) == 10.0
    assert billing.tokens_to_eur(1000, billed=True) == round(10.0 / 0.7, 4)
    assert billing.tokens_to_eur(1000, billed=True) > billing.tokens_to_eur(1000, billed=False)


def test_op_tokens_image_default_engine():
    # gpt-image-2 medium: $0.07 * 0.92 = €0.0644 -> ceil(/0.01) = 7
    assert billing.op_tokens("image", engine="openai", quality="medium") == 7


def test_op_tokens_video_scales_with_seconds():
    t15 = billing.op_tokens("video", engine="kling", seconds=15)
    t30 = billing.op_tokens("video", engine="kling", seconds=30)
    assert t15 == math.ceil(0.112 * 0.92 * 15 / 0.01)      # 155
    assert t30 > t15


def test_unknown_engine_falls_back():
    assert billing.cost_eur_image("mystery") == billing.cost_eur_image("openai")
    assert billing.cost_eur_video("mystery", 10) == billing.cost_eur_video("kling", 10)


def test_plan_price_hits_margin_after_vat():
    p = billing.plan_price_eur(15_000)               # cost €150
    assert p["cost_eur"] == 150.0
    assert p["net_eur"] == 300.0                     # 150 / (1 - 0.50)
    assert p["gross_eur"] == round(300.0 * 1.19, 2)  # + 19% VAT


def test_plans_catalogue_free_is_free():
    plans = {p["plan"]: p for p in billing.plans()}
    assert plans["free"]["price_gross_eur"] == 0.0
    assert plans["pro"]["price_gross_eur"] > plans["starter"]["price_gross_eur"]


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


def test_default_account_is_unlimited(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    d = accounts.ensure_default()
    assert d["tokens"]["included"] < 0
    u = accounts.usage(accounts.DEFAULT_ACCOUNT)
    assert u["unlimited"] is True and u["remaining"] is None


def test_new_account_gets_plan_allowance(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="starter")
    u = accounts.usage("acme")
    assert u["included"] == billing.PLAN_TOKENS["starter"]
    assert u["remaining"] == billing.PLAN_TOKENS["starter"]


def test_provider_override_and_house_default(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="pro")
    assert accounts.provider_for(accounts.get_account("acme"), "image") == "openai"   # house
    accounts.set_provider("acme", "image", "flux")
    assert accounts.provider_for(accounts.get_account("acme"), "image") == "flux"
    assert accounts.provider_for(accounts.get_account("acme"), "video") == "kling"    # untouched


def test_byo_key_stored_and_hidden(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.set_key("acme", "openai", "sk-secret")
    assert accounts.key_for(accounts.get_account("acme"), "openai") == "sk-secret"
    pub = accounts.public(accounts.get_account("acme"))
    assert "openai" in pub["keys_set"]
    assert "sk-secret" not in __import__("json").dumps(pub)        # value never leaks
    accounts.delete_key("acme", "openai")
    assert accounts.key_for(accounts.get_account("acme"), "openai") is None


def test_meter_counts_and_flags_overage(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="free")                   # 500 included
    accounts.meter("acme", 300)
    u = accounts.usage("acme")
    assert u["used"] == 300 and u["remaining"] == 200 and u["over_allowance"] == 0
    accounts.meter("acme", 400)                                   # now 700 > 500
    u = accounts.usage("acme")
    assert u["used"] == 700 and u["remaining"] == 0 and u["over_allowance"] == 200
    assert u["used_eur"] == billing.tokens_to_eur(700, billed=True)


def test_meter_never_blocks_unlimited(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.meter(accounts.DEFAULT_ACCOUNT, 999999)
    u = accounts.usage(accounts.DEFAULT_ACCOUNT)
    assert u["unlimited"] is True and u["used"] == 999999 and u["remaining"] is None


def test_topup_increases_allowance(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="free")                   # 500
    accounts.topup("acme", 10_000)
    u = accounts.usage("acme")
    assert u["purchased"] == 10_000 and u["allowance"] == 10_500


def test_current_account_id_defaults(monkeypatch, tmp_path):
    accounts = _accounts(monkeypatch, tmp_path)
    assert accounts.current_account_id(None) == "default"
    assert accounts.current_account_id({"account_id": "Acme"}) == "acme"
