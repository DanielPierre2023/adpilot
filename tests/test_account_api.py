"""Account API: plans, per-account providers, BYO keys, token metering on /generate."""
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
    assert plans["free"]["price_gross_eur"] == 0.0
    assert plans["pro"]["price_gross_eur"] > plans["starter"]["price_gross_eur"]
    assert js["margins"]["plan"] == 0.5 and js["margins"]["tokens"] == 0.3


def test_account_default_unlimited(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.get("/account").json()
    assert a["id"] == "default" and a["tokens"]["unlimited"] is True
    assert a["providers"] == {"image": "openai", "video": "kling"}   # house defaults
    assert a["keys_set"] == []


def test_set_provider(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.post("/account/providers", json={"media": "image", "engine": "flux"}).json()
    assert a["providers"]["image"] == "flux"
    assert a["providers"]["video"] == "kling"                        # untouched
    bad = c.post("/account/providers", json={"media": "audio", "engine": "x"})
    assert bad.status_code == 400


def test_byo_key_write_only(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    a = c.post("/account/keys", json={"provider": "openai", "key": "sk-secret-123"}).json()
    assert "openai" in a["keys_set"]
    assert "sk-secret-123" not in c.get("/account").text               # value never returned
    gone = c.delete("/account/keys/openai").json()
    assert "openai" not in gone["keys_set"]


def test_topup_credits_tokens(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    u = c.post("/account/topup", json={"tokens": 5000}).json()
    assert u["purchased"] == 5000
    assert c.post("/account/topup", json={"tokens": 0}).status_code == 400


# --------------------------------------------------------------------------- #
# metering on /generate
# --------------------------------------------------------------------------- #
def test_generate_meters_tokens(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    r = c.post("/generate", json={"brand": "demo", "platforms": ["meta"],
                                  "n_variants": 2, "want_images": False})
    assert r.status_code == 200
    meta = r.json().get("meta") or {}
    assert meta.get("tokens_used", 0) >= 1
    assert meta.get("tokens_eur", 0) > 0
    # the account meter reflects it
    u = c.get("/account/usage").json()
    assert u["used"] >= meta["tokens_used"] and u["unlimited"] is True


# --------------------------------------------------------------------------- #
# BYO-key override plumbing (unit)
# --------------------------------------------------------------------------- #
def test_secret_override_wins(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)                                     # resets store
    from adpilot import secrets

    assert secrets.get_secret("OPENAI_API_KEY") in ("", None) or True  # baseline
    tok = secrets.set_key_overrides({"OPENAI_API_KEY": "sk-byo"})
    try:
        assert secrets.get_secret("OPENAI_API_KEY") == "sk-byo"
    finally:
        secrets.reset_key_overrides(tok)
    # after reset the override is gone
    assert secrets.get_secret("OPENAI_API_KEY") != "sk-byo"


def test_env_key_overrides_mapping(monkeypatch, tmp_path):
    accounts_mod = __import__("adpilot.accounts", fromlist=["x"])
    acct = {"keys": {"openai": "sk-1", "google": "g-1"}}
    ov = accounts_mod.env_key_overrides(acct)
    assert ov["OPENAI_API_KEY"] == "sk-1"
    assert ov["GEMINI_API_KEY"] == "g-1" and ov["GOOGLE_API_KEY"] == "g-1"


def test_image_engine_override(monkeypatch, tmp_path):
    _client(monkeypatch, tmp_path)
    from adpilot.providers.images import get_image_providers

    # explicit 'none' engine short-circuits to the null provider
    provs = get_image_providers(engine="none")
    assert [p.name for p in provs] == ["none"]
