"""Platform-wide resources are platform-admin only; tenants can't reach them, and the
house configuration is never writable during the pre-bootstrap window."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit._hits.clear()
    from adpilot.api.app import app

    return app


def _three(app):
    admin, acme, globex = TestClient(app), TestClient(app), TestClient(app)
    for c, email in ((admin, "admin@x.com"), (acme, "a@acme.com"), (globex, "b@globex.com")):
        assert c.post("/auth/signup", json={"email": email, "password": "password1"}).status_code == 200
    return admin, acme, globex


ADMIN_GETS = ["/auth/users", "/settings", "/usage", "/costs", "/providers",
              "/connections/facebook/config", "/diag"]
ADMIN_POSTS = [("/settings", {"OPENAI_API_KEY": "sk-attacker"}), ("/usage/cap", {"cap": 999999}),
               ("/connections/facebook/config", {"app_id": "1", "app_secret": "x"})]


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_tenant_owner_cannot_read_platform_resources(monkeypatch, tmp_path, path):
    app = _fresh(monkeypatch, tmp_path)
    admin, acme, _ = _three(app)
    assert acme.get(path).status_code == 403
    if path != "/diag":                       # /diag does a live store probe; covered elsewhere
        assert admin.get(path).status_code == 200


@pytest.mark.parametrize("path,body", ADMIN_POSTS)
def test_tenant_owner_cannot_write_platform_config(monkeypatch, tmp_path, path, body):
    app = _fresh(monkeypatch, tmp_path)
    _, acme, _ = _three(app)
    assert acme.post(path, json=body).status_code == 403
    from adpilot.store import get_store

    assert get_store().get_setting("OPENAI_API_KEY") in (None, "")


@pytest.mark.parametrize("path,body", ADMIN_POSTS)
def test_platform_config_not_writable_before_bootstrap(monkeypatch, tmp_path, path, body):
    app = _fresh(monkeypatch, tmp_path)
    anon = TestClient(app)                    # zero users: bootstrap-open, but not for these
    assert anon.post(path, json=body).status_code == 401
    assert anon.get("/settings").status_code == 401


def test_tenant_cannot_list_or_change_other_users(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, acme, globex = _three(app)
    users = admin.get("/auth/users").json()["users"]
    by_email = {u["email"]: u for u in users}
    gid = by_email["b@globex.com"]["id"]
    aid = by_email["admin@x.com"]["id"]
    assert acme.get("/auth/users").status_code == 403
    assert acme.post(f"/auth/users/{gid}/role", json={"role": "viewer"}).status_code == 403
    assert acme.delete(f"/auth/users/{gid}").status_code == 403
    assert acme.delete(f"/auth/users/{aid}").status_code == 403
    assert globex.get("/auth/me").status_code == 200          # globex untouched


def test_last_owner_rule_is_per_account(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, _, _ = _three(app)
    users = {u["email"]: u for u in admin.get("/auth/users").json()["users"]}
    acme_owner = users["a@acme.com"]["id"]
    # other accounts have owners, but acme has only one: it can't be demoted or removed
    r = admin.post(f"/auth/users/{acme_owner}/role", json={"role": "viewer"})
    assert r.status_code == 400 and "last owner" in r.json()["detail"]
    r = admin.delete(f"/auth/users/{acme_owner}")
    assert r.status_code == 400 and "last owner" in r.json()["detail"]


def test_customer_signup_is_not_told_the_user_count(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _three(app)
    cfg = TestClient(app).get("/auth/config").json()
    assert "user_count" not in cfg and cfg["needs_setup"] is False


def test_studio_has_no_house_key_or_meta_app_form():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "adpilot" / "api" / "studio.html").read_text()
    assert "saveSettings(" not in html and "testKeys(" not in html
    assert "fbSaveApp(" not in html and "fb_app_secret" not in html
    assert "api('/settings'" not in html and "api('/usage')" not in html


def test_cost_and_margin_internals_are_admin_only(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, acme, _ = _three(app)
    cust = acme.get("/plans").json()
    assert "margins" not in cust and "credit_cost_eur" not in cust
    assert all("margin_at_full_use" not in p for p in cust["plans"])
    assert "used_cost_eur" not in acme.get("/account/usage").json()
    own = admin.get("/plans").json()
    assert own["margins"]["plan_min"] == 0.5 and own["margins"]["credits"] == 0.7
    assert "credit_cost_eur" in own
