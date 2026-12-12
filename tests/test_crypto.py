"""Encryption at rest (adpilot/crypto.py): AES-256-GCM seal/open, aad binding,
rotation, legacy plaintext passthrough, production refusal without a key."""
from __future__ import annotations

import base64
import os

import pytest

from adpilot import crypto


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("ADPILOT_ENCRYPTION_KEY", raising=False)
    monkeypatch.delenv("ADPILOT_ENCRYPTION_KEY_PREVIOUS", raising=False)
    monkeypatch.delenv("ADPILOT_AUTH_SECRET", raising=False)
    monkeypatch.setenv("ADPILOT_ENV", "test")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    crypto._reset()
    yield
    crypto._reset()


def _key():
    return base64.b64encode(os.urandom(32)).decode()


def test_roundtrip_and_format(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    tok = crypto.seal("sk-secret", "acme:byo:openai")
    assert tok.startswith("v1:") and "sk-secret" not in tok
    assert crypto.open(tok, "acme:byo:openai") == "sk-secret"
    assert crypto.seal("sk-secret", "x") != crypto.seal("sk-secret", "x")   # fresh nonce


def test_aad_binds_value_to_its_owner(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    tok = crypto.seal("sk-secret", "acme:byo:openai")
    with pytest.raises(crypto.CryptoError):
        crypto.open(tok, "globex:byo:openai")


def test_tamper_is_detected(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    tok = crypto.seal("hello")
    bad = tok[:-2] + ("A" if tok[-2] != "A" else "B") + tok[-1]
    with pytest.raises(crypto.CryptoError):
        crypto.open(bad)


def test_rotation_with_previous_key(monkeypatch):
    old = _key()
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", old)
    tok = crypto.seal("tok")
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    with pytest.raises(crypto.CryptoError):
        crypto.open(tok)
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY_PREVIOUS", old)
    assert crypto.open(tok) == "tok"


def test_reveal_passes_legacy_plaintext_through(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    assert crypto.reveal("plain-legacy-token") == "plain-legacy-token"
    assert crypto.reveal(None) is None and crypto.reveal("") == ""
    assert crypto.reveal(crypto.seal("x", "a"), "a") == "x"
    assert crypto.seal_if_plain("v") != "v"
    s = crypto.seal("v")
    assert crypto.seal_if_plain(s) == s


def test_bad_key_length_is_a_config_error(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", base64.b64encode(b"short").decode())
    with pytest.raises(crypto.CryptoConfigError):
        crypto.seal("x")


def test_production_without_any_key_refuses(monkeypatch):
    monkeypatch.setenv("ADPILOT_ENV", "production")
    with pytest.raises(crypto.CryptoConfigError):
        crypto.seal("x")


def test_derived_key_from_auth_secret_stays_readable_after_real_key(monkeypatch):
    monkeypatch.setenv("ADPILOT_AUTH_SECRET", "a" * 40)
    tok = crypto.seal("x")
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    assert crypto.open(tok) == "x"


def test_dev_fallback_key_file_is_private(monkeypatch, tmp_path):
    tok = crypto.seal("x")
    p = tmp_path / "data" / ".encryption_key"
    assert p.exists() and (p.stat().st_mode & 0o777) == 0o600
    crypto._reset()
    assert crypto.open(tok) == "x"            # persisted: survives a "restart"


def test_byo_keys_are_sealed_at_rest_and_legacy_values_migrate(monkeypatch):
    import json

    from adpilot import accounts
    from adpilot.store import get_store

    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", _key())
    accounts.get_or_create("acme")
    # a legacy plaintext key written before encryption existed
    accounts._apply("acme", lambda r: r.setdefault("providers", {}).setdefault("keys", {})
                    .__setitem__("google", "g-legacy"))
    assert accounts.key_for(accounts.get_account("acme"), "google") == "g-legacy"
    accounts.set_key("acme", "openai", "sk-live-123")
    raw = json.dumps(get_store().get_subscription("acme"))
    assert "sk-live-123" not in raw and "g-legacy" not in raw            # both sealed now
    acct = accounts.get_account("acme")
    assert accounts.key_for(acct, "openai") == "sk-live-123"
    assert accounts.key_for(acct, "google") == "g-legacy"
    assert accounts.env_key_overrides(acct)["OPENAI_API_KEY"] == "sk-live-123"
    # a sealed key copied into another account does not open there
    accounts.get_or_create("globex")
    stolen = acct["providers"]["keys"]["openai"]
    accounts._apply("globex", lambda r: r.setdefault("providers", {}).setdefault("keys", {})
                    .__setitem__("openai", stolen))
    assert accounts.key_for(accounts.get_account("globex"), "openai") is None
