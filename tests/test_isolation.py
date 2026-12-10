"""Tenant isolation: one account can never see or fetch another account's brands.
Also exercises that the per-request account context reaches the (sync) endpoints."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return app


def test_brands_isolated_per_account(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin = TestClient(app)
    acme = TestClient(app)
    globex = TestClient(app)

    # platform admin first, then two separate customer account owners
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1", "name": "Admin"}).status_code == 200
    assert acme.post("/auth/signup", json={"email": "a@acme.com", "password": "password1", "name": "Acme"}).status_code == 200
    assert globex.post("/auth/signup", json={"email": "b@globex.com", "password": "password1", "name": "Globex"}).status_code == 200

    # each owner creates a brand in their own account
    assert acme.post("/brands", json={"slug": "acme-brand", "name": "Acme Co"}).status_code == 200
    assert globex.post("/brands", json={"slug": "globex-brand", "name": "Globex Co"}).status_code == 200

    acme_slugs = {x["slug"] for x in acme.get("/brands").json()}
    globex_slugs = {x["slug"] for x in globex.get("/brands").json()}

    # NOTHING PASSES: each sees its own, never the other's
    assert "acme-brand" in acme_slugs and "globex-brand" not in acme_slugs
    assert "globex-brand" in globex_slugs and "acme-brand" not in globex_slugs

    # a direct fetch of the other account's brand is a 404, not a read
    assert acme.get("/brands/globex-brand").status_code == 404
    assert globex.get("/brands/acme-brand").status_code == 404

    # deleting in one account doesn't touch the other
    assert acme.delete("/brands/acme-brand").status_code == 200
    assert "globex-brand" in {x["slug"] for x in globex.get("/brands").json()}
