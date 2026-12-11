"""Regression tests for studio-facing API fixes:

* a new customer tenant does not inherit the operator's seed brands (empty studio,
  onboarding shows);
* reopened campaigns never expose real image-engine names;
* /generate sends image URLs, not a second inline base64 copy of every image.
"""
from __future__ import annotations

from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY",
              "REPLICATE_API_TOKEN", "FAL_KEY"):
        monkeypatch.delenv(k, raising=False)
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


def _signup(app, email):
    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": email, "password": "password1", "name": "N"})
    assert r.status_code == 200, r.text
    return c, r.json()


def test_new_tenant_starts_without_the_seed_brands(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, _ = _signup(app, "admin@x.com")           # first user: the operator (house workspace)
    acme, me = _signup(app, "a@acme.com")
    assert me["accountId"] not in (None, "", "default")
    assert acme.get("/brands").json() == []
    seed = {b["slug"] for b in admin.get("/brands").json()}
    assert seed, "the house workspace keeps the brands.yaml seed"
    for slug in seed:
        assert acme.get("/brands/" + slug).status_code == 404
    # the tenant's own brand is visible to it, and only to it
    r = acme.post("/brands", json={"name": "Acme Coffee", "url": "https://acme.example"})
    assert r.status_code == 200, r.text
    assert [b["slug"] for b in acme.get("/brands").json()] == ["acme-coffee"]
    assert "acme-coffee" not in {b["slug"] for b in admin.get("/brands").json()}


def test_reopened_campaign_hides_real_engine_names(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _signup(app, "admin@x.com")
    acme, me = _signup(app, "a@acme.com")
    from adpilot.models import AdCopy, AdSet, AdVariant, Objective, Platform
    from adpilot.store import get_store

    c = AdCopy(platform=Platform.meta, headline="H", primary_text="P", cta="Learn more",
               extra={"image_source": "openai", "image_url": "/gallery/abc12345", "image": "data:image/png;base64,AAAA"})
    a = AdSet(brand="acme-coffee", objective=Objective.traffic,
              variants=[AdVariant(id="v1", platform=Platform.meta, objective=Objective.traffic, ad_copy=c)])
    get_store().save_adset(a, account_id=me["accountId"])
    r = acme.get("/history/creatives", params={"brand": "acme-coffee"})
    assert r.status_code == 200
    x = r.json()["variants"][0]["ad_copy"]["extra"]
    assert x["image_source"] == "i1"
    assert "openai" not in r.text and "google" not in r.text
    assert "image" not in x and x["image_url"] == "/gallery/abc12345"


def test_generate_returns_image_urls_not_inline_base64(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _signup(app, "admin@x.com")
    acme, _ = _signup(app, "a@acme.com")
    assert acme.post("/brands", json={"name": "Acme Coffee", "url": "https://acme.example"}).status_code == 200
    r = acme.post("/generate", json={"brand": "acme-coffee", "platforms": ["meta"], "n_variants": 2,
                                     "want_images": True})
    assert r.status_code == 200, r.text
    vs = r.json()["variants"]
    assert len(vs) == 2
    for v in vs:
        x = v["ad_copy"]["extra"]
        assert x.get("image_url", "").startswith("/gallery/")
        assert "image" not in x
    assert "data:image" not in r.text
    # the stored image is served to its owner
    assert acme.get(vs[0]["ad_copy"]["extra"]["image_url"]).status_code == 200
