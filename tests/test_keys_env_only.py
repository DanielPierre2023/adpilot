"""Provider keys and app secrets live in Cloudflare (Worker secrets → container env) and
Convex only — never in the settings store, never pasted into the admin console.

* ``POST /settings`` and ``POST /connections/facebook/config`` are retired (410) and point
  the operator at the Cloudflare dashboard; they never persist what was sent.
* :func:`adpilot.secrets.get_secret` ignores a store value for an :data:`ENV_ONLY` name
  (an older build may have saved one), while plain settings still come from the store.
* ``GET /settings`` only says whether each key is set and lists ignored legacy values.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def admin(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ADPILOT_STORE", "json")
    monkeypatch.setenv("ADPILOT_OPEN_SIGNUP", "1")
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY",
              "META_APP_ID", "META_APP_SECRET"):
        monkeypatch.delenv(k, raising=False)
    from adpilot import accounts, config as cfg, secrets, users
    from adpilot.publish import connections

    cfg._settings = cfg.Settings()
    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    secrets.invalidate_secrets_cache()
    from adpilot.api.app import app

    c = TestClient(app)
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    return c


def test_posting_keys_to_the_console_is_retired_and_stores_nothing(admin):
    from adpilot.store import get_store

    r = admin.post("/settings", json={"OPENAI_API_KEY": "sk-pasted"})
    assert r.status_code == 410
    assert "Variables and Secrets" in r.json()["detail"] and "sk-pasted" not in r.text
    assert not (get_store().list_settings() or {}).get("OPENAI_API_KEY")
    r = admin.post("/connections/facebook/config", json={"app_id": "1", "app_secret": "pasted"})
    assert r.status_code == 410 and "pasted" not in r.text
    assert not get_store().get_setting("__meta_app_secret__")


def test_settings_status_reports_env_keys_without_values(admin, monkeypatch):
    from adpilot import secrets

    g = admin.get("/settings").json()
    assert g["has_ai_key"] is False and g["legacy_stored"] == []
    assert set(g["keys"]) == {"OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY"}
    assert all(v["set"] is False for v in g["keys"].values())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-live-value")
    secrets.invalidate_secrets_cache()
    r = admin.get("/settings")
    g = r.json()
    assert g["has_ai_key"] is True and g["keys"]["ANTHROPIC_API_KEY"] == {
        "label": "Copy engine", "set": True, "source": "env"}
    assert "sk-ant-live-value" not in r.text and "Variables and Secrets" in g["where"]


def test_a_key_left_in_the_store_by_an_old_build_is_ignored_but_listed(admin):
    from adpilot import secrets
    from adpilot.store import get_store

    get_store().set_setting("OPENAI_API_KEY", "sk-old-stored")
    secrets.invalidate_secrets_cache()
    assert secrets.get_secret("OPENAI_API_KEY") == ""                 # env-only: the store does not count
    assert secrets.get_secret("OPENAI_API_KEY", "GEMINI_API_KEY") == ""
    r = admin.get("/settings")
    g = r.json()
    assert g["keys"]["OPENAI_API_KEY"]["set"] is False and g["legacy_stored"] == ["OPENAI_API_KEY"]
    assert "sk-old-stored" not in r.text


def test_plain_settings_still_come_from_the_store(admin):
    from adpilot import secrets
    from adpilot.store import get_store

    from adpilot.usage import CAP_KEY

    get_store().set_setting(CAP_KEY, "12.5")
    secrets.invalidate_secrets_cache()
    assert secrets.get_setting(CAP_KEY) == "12.5"
    assert secrets.get_secret(CAP_KEY) == "12.5"
    assert CAP_KEY not in secrets.ENV_ONLY


def test_env_only_covers_every_provider_key_the_app_reads():
    from adpilot import secrets
    from adpilot.providers import llm, router

    from adpilot.providers import video_router

    video = [getattr(c, "env_keys", ()) for c in vars(video_router).values() if isinstance(c, type)]
    for names in list(llm._ENV_KEY.values()) + list(router._KEYS.values()) + video:
        for n in names:
            assert n in secrets.ENV_ONLY, n
    for n in ("META_APP_ID", "META_APP_SECRET", "ADPILOT_META_AD_LIBRARY_TOKEN", "WAVESPEED_API_KEY",
              "STRIPE_SECRET_KEY", "ADPILOT_BACKEND_KEY"):
        assert n in secrets.ENV_ONLY


def test_the_admin_console_has_no_key_form():
    from pathlib import Path

    html = Path("adpilot/api/admin.html").read_text(encoding="utf-8")
    for needle in ("api('/settings'", 'api("/settings"', "facebook/config", "app_secret", "OPENAI_API_KEY"):
        assert needle not in html, needle
