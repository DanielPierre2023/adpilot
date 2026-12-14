"""Site intelligence / Product Lock / router API: account scoping, billing, storage.

No network: the site reader and the image router are replaced with fakes."""
from __future__ import annotations

import base64
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _png(color=(200, 30, 30), size=(64, 64)) -> bytes:
    img = Image.new("RGBA", size, (255, 255, 255, 0))
    for x in range(16, 48):
        for y in range(8, 56):
            img.putpixel((x, y), color + (255,))
    b = io.BytesIO()
    img.save(b, format="PNG")
    return b.getvalue()


_INTEL = {
    "url": "https://shop.example", "platform": "shopify", "currency": "USD",
    "products": [{"name": "Mug", "url": "https://shop.example/products/mug", "price": 24.0,
                  "currency": "USD", "images": ["https://shop.example/mug.jpg"]}],
    "offers": ["Free shipping over $50"], "usps": ["Hand made"], "testimonials": [],
    "guarantees": ["30-day returns"], "faqs": [], "audiences": [], "trust_signals": [],
    "rating": None, "needs_js": False, "rendered": False, "sources": ["shopify_json"],
    "pages_fetched": 2, "elapsed_s": 0.1,
}


@pytest.fixture
def tenants(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example")
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "FAL_KEY", "FAL_API_KEY",
              "IDEOGRAM_API_KEY", "RECRAFT_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg
    from adpilot import ratelimit

    ratelimit.reset()
    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    def signup(email):
        c = TestClient(app, base_url="https://testserver")
        r = c.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200, r.text
        return c

    signup("admin@x.com")
    acme, globex = signup("a@acme.com"), signup("b@globex.com")
    r = acme.post("/brands", json={"name": "Shop", "slug": "shop", "url": "https://shop.example",
                                   "languages": ["en"]})
    assert r.status_code == 200, r.text
    return acme, globex


def test_build_and_read_intel(tenants, monkeypatch):
    acme, globex = tenants
    import adpilot.brand.structured as S

    seen = {}

    def fake(url, **kw):
        seen["url"] = url
        return dict(_INTEL)

    monkeypatch.setattr(S, "extract_site_intel", fake)
    r = acme.post("/brands/shop/intel", json={"max_pages": 3})
    assert r.status_code == 200, r.text
    body = r.json()
    assert seen["url"] == "https://shop.example"
    assert body["products"] == 1 and body["intel"]["platform"] == "shopify"
    assert body["suggested_currency"] == "USD"
    got = acme.get("/brands/shop/intel").json()
    assert got["full"]["products"][0]["name"] == "Mug"
    assert got["intel"]["featured_products"][0]["price"] == 24.0
    # the summary is on the brand record too
    assert acme.get("/brands/shop").json()["site_intel"]["platform"] == "shopify"
    # another account cannot read or rebuild it
    assert globex.get("/brands/shop/intel").status_code == 404
    assert globex.post("/brands/shop/intel", json={}).status_code == 404


def test_intel_bad_site_is_400(tenants, monkeypatch):
    acme, _ = tenants
    import adpilot.brand.structured as S

    def boom(url, **kw):
        raise ValueError("the site answered HTTP 503")

    monkeypatch.setattr(S, "extract_site_intel", boom)
    r = acme.post("/brands/shop/intel", json={})
    assert r.status_code == 400 and "503" in r.json()["detail"]
    assert acme.get("/brands/shop/intel").status_code == 404


def test_intel_rate_limited(tenants, monkeypatch):
    acme, _ = tenants
    import adpilot.brand.structured as S

    monkeypatch.setenv("ADPILOT_RATE_SCRAPE_PER_MIN", "2")
    monkeypatch.setattr(S, "extract_site_intel", lambda url, **kw: dict(_INTEL))
    codes = [acme.post("/brands/shop/intel", json={}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_intel_request_bounds(tenants):
    acme, _ = tenants
    assert acme.post("/brands/shop/intel", json={"max_pages": 500}).status_code == 422
    assert acme.get("/brands/..%2Fetc/intel").status_code == 404


def test_homepage_setting(tenants):
    acme, globex = tenants
    r = acme.put("/brands/shop/intel/settings", json={"homepage_is_action_page": True})
    assert r.status_code == 200 and r.json()["homepage_is_action_page"] is True
    assert acme.get("/brands/shop").json()["homepage_is_action_page"] is True
    assert globex.put("/brands/shop/intel/settings",
                      json={"homepage_is_action_page": True}).status_code == 404


def _upload(c) -> str:
    r = c.post("/media/upload", json={"image": "data:image/png;base64," + base64.b64encode(_png()).decode()})
    assert r.status_code == 200, r.text
    return r.json()["id"] if "id" in r.json() else r.json()["image_id"]


def test_product_lock_without_providers_is_free(tenants):
    acme, globex = tenants
    iid = _upload(acme)
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "on a marble counter",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "composite" and body["credits_units"] == 0
    assert "studio_background" in body["flags"] and "original_product_pixels" in body["flags"]
    assert acme.get(body["url"]).status_code == 200
    # another account's gallery image cannot be used
    assert globex.post("/intel/product-lock", json={"image_id": iid, "scene": "x y z"}).status_code == 404


def test_product_lock_charges_only_for_ai_images(tenants, monkeypatch):
    acme, _ = tenants
    from adpilot import entitlements as ent
    from adpilot.providers import router as R

    scene = io.BytesIO()
    Image.new("RGB", (512, 640), (230, 230, 220)).save(scene, format="PNG")
    calls = {"reserve": [], "commit": [], "release": []}
    real_reserve, real_commit, real_release = ent.reserve, ent.commit, ent.release
    monkeypatch.setattr(R, "available", lambda task, need_reference=False: ["fal"])
    monkeypatch.setattr(R, "run", lambda task, prompt, w, h, **kw: R.RouteResult(
        image=scene.getvalue(), provider="fal", usd=0.03, attempts=[{"provider": "fal", "ok": True}]))

    def rsv(*a, **kw):
        calls["reserve"].append((a, kw))
        return real_reserve(*a, **kw)

    def cmt(res, used_units=None, **kw):
        calls["commit"].append(used_units)
        return real_commit(res, used_units=used_units, **kw)

    monkeypatch.setattr(ent, "reserve", rsv)
    monkeypatch.setattr(ent, "commit", cmt)
    iid = _upload(acme)
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen", "quality": "high",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    assert r.json()["credits_units"] == 1 and r.json()["engine"] == "i3"
    assert "provider" not in r.json() and "usd" not in r.json()        # no vendor name, no house price
    (args, kw), = calls["reserve"]
    assert args[1] == "image" and args[2] == 1 and kw["quality"] == "premium" and kw["byo"] is False
    assert calls["commit"] == [1]


def test_product_lock_rejects_private_urls(tenants):
    acme, _ = tenants
    r = acme.post("/intel/product-lock", json={"product_url": "http://169.254.169.254/latest",
                                              "scene": "a table"})
    assert r.status_code == 400
    r = acme.post("/intel/product-lock", json={"product_url": "file:///etc/passwd", "scene": "a table"})
    assert r.status_code == 422
    assert acme.post("/intel/product-lock", json={"scene": "a table"}).status_code == 400


def test_router_info_and_usage(tenants, monkeypatch):
    import json as _json

    from adpilot.api.app import app

    acme, _ = tenants
    monkeypatch.setenv("FAL_KEY", "house-fal-key")
    d = acme.get("/intel/router").json()
    assert set(d["routes"]) >= {"draft", "photoreal", "typography", "vector", "edit"}
    # a tenant sees neutral engine ids only: no house provider names, key status or prices
    assert d["routes"]["photoreal"] == ["i1", "i2", "i3"]
    assert "configured" not in d and "costs" not in d
    assert d["estimates"]["photoreal"]["medium"] == {"task": "photoreal", "quality": "medium",
                                                     "credit_tier": "standard", "engine": "i3"}
    raw = _json.dumps(d).lower()
    for name in ("openai", "gemini", "fal", "ideogram", "recraft", "usd", "house-fal-key"):
        assert name not in raw, name
    # the operator sees the providers and which have a key (never the key itself)
    admin = TestClient(app, base_url="https://testserver")
    assert admin.post("/auth/login", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    a = admin.get("/intel/router").json()
    assert a["configured"]["fal"] is True and a["configured"]["openai"] is False
    assert a["routes"]["photoreal"] == ["openai", "gemini", "fal"] and "usd" in a["estimates"]["draft"]["low"]
    assert "house-fal-key" not in _json.dumps(a)
    u = acme.get("/intel/llm-usage?month=2026-12").json()
    assert u["month"] == "2026-12" and u["calls"] == 0
    assert acme.get("/intel/llm-usage?month=../x").status_code == 400


def test_intel_routes_need_sign_in(tenants):
    from adpilot.api.app import app

    anon = TestClient(app, base_url="https://testserver")
    assert anon.get("/intel/router").status_code == 401
    assert anon.post("/intel/product-lock", json={"scene": "abc"}).status_code == 401


# --------------------------------------------------------------------------- #
# review regressions: Product Lock respects the house spend ceilings and books spend
# --------------------------------------------------------------------------- #
def _fake_ai(monkeypatch, calls):
    from adpilot.providers import router as R

    scene = io.BytesIO()
    Image.new("RGB", (512, 640), (230, 230, 220)).save(scene, format="PNG")
    monkeypatch.setattr(R, "available", lambda task, need_reference=False: ["fal"])

    def run(task, prompt, w, h, **kw):
        calls.append(task)
        return R.RouteResult(image=scene.getvalue(), provider="fal", usd=0.03,
                             attempts=[{"provider": "fal", "ok": True}])

    monkeypatch.setattr(R, "run", run)


@pytest.mark.parametrize("env", ["ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"])
def test_product_lock_respects_spend_ceilings(tenants, monkeypatch, env):
    acme, _ = tenants
    calls: list = []
    _fake_ai(monkeypatch, calls)
    monkeypatch.setenv(env, "0")
    iid = _upload(acme)
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    body = r.json()
    assert calls == [] and body["credits_units"] == 0
    assert "studio_background" in body["flags"] and "spend_cap_reached" in body["flags"]


def test_product_lock_books_house_spend(tenants, monkeypatch):
    acme, _ = tenants
    from adpilot import entitlements as ent
    from adpilot.api import routes_intel

    calls: list = []
    _fake_ai(monkeypatch, calls)
    booked = {"house": [], "platform": []}
    monkeypatch.setattr(ent, "record_house_spend", lambda aid, usd: booked["house"].append(usd))
    monkeypatch.setattr(routes_intel, "_add_platform_usage", lambda usd, n: booked["platform"].append((usd, n)))
    iid = _upload(acme)
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    assert calls == ["photoreal"] and r.json()["credits_units"] == 1
    assert booked["house"] == [0.03] and booked["platform"] == [(0.03, 1)]


def test_product_lock_free_path_never_calls_paid_cutout(tenants, monkeypatch):
    """No AI image reserved (no image provider): the paid background-removal
    provider must not run on the house key either."""
    acme, _ = tenants
    from adpilot.generate import product_lock as PL

    used = []
    monkeypatch.setattr(PL, "default_remover", lambda: (lambda b: used.append(1) or b))
    opaque = io.BytesIO()
    Image.open(io.BytesIO(_png())).convert("RGB").save(opaque, format="PNG")   # no alpha: needs a cut-out
    r = acme.post("/media/upload", json={"image": "data:image/png;base64,"
                                         + base64.b64encode(opaque.getvalue()).decode()})
    assert r.status_code == 200, r.text
    iid = r.json().get("id") or r.json().get("image_id")
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    assert used == [] and r.json()["credits_units"] == 0


def test_readding_a_brand_keeps_its_site_intel_and_homepage_option(tenants, monkeypatch):
    acme, _ = tenants
    import adpilot.brand.structured as S

    monkeypatch.setattr(S, "extract_site_intel", lambda url, **kw: dict(_INTEL))
    assert acme.post("/brands/shop/intel", json={}).status_code == 200
    assert acme.put("/brands/shop/intel/settings", json={"homepage_is_action_page": True}).status_code == 200
    r = acme.post("/brands", json={"name": "Shop", "slug": "shop", "url": "https://shop.example"})
    assert r.status_code == 200, r.text
    b = acme.get("/brands/shop").json()
    assert b["site_intel"]["platform"] == "shopify" and b["homepage_is_action_page"] is True


def test_brand_create_with_extract_is_rate_limited(tenants, monkeypatch):
    acme, _ = tenants
    import adpilot.brand.extractor as X
    from adpilot.models import BrandProfile

    monkeypatch.setenv("ADPILOT_RATE_SCRAPE_PER_MIN", "1")
    monkeypatch.setattr(X, "extract_brand", lambda url, **kw: BrandProfile(slug="shop", name="Shop", url=url))
    codes = [acme.post("/brands", json={"url": "https://shop.example", "extract": True, "slug": "shop"}).status_code
             for _ in range(2)]
    assert codes == [200, 429]


def test_intel_works_for_long_brand_slugs(tenants):
    acme, _ = tenants
    name = "The Very Long Named Artisan Coffee Roastery And Bakery Of Old Town Limassol"
    assert acme.delete("/brands/shop").status_code == 200     # the free plan holds one brand
    r = acme.post("/brands", json={"name": name, "url": "https://shop.example"})
    assert r.status_code == 200, r.text
    slug = r.json()["slug"]
    assert len(slug) > 64
    assert acme.put(f"/brands/{slug}/intel/settings", json={"homepage_is_action_page": True}).status_code == 200


def test_product_lock_marks_ai_scenes_and_not_the_free_composite(tenants, monkeypatch):
    """EU AI Act Art. 50(2): a Product Lock image whose scene was generated is
    marked compositeSynthetic; the free path (studio background, no AI) is not."""
    acme, _ = tenants
    from adpilot.shield.provenance import digital_source_type

    iid = _upload(acme)
    free = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen",
                                                 "width": 512, "height": 640}).json()
    assert free["credits_units"] == 0
    assert digital_source_type(acme.get(free["url"]).content) is None

    _fake_ai(monkeypatch, [])
    r = acme.post("/intel/product-lock", json={"image_id": iid, "scene": "kitchen",
                                              "width": 512, "height": 640})
    assert r.status_code == 200, r.text
    assert r.json()["credits_units"] == 1
    assert digital_source_type(acme.get(r.json()["url"]).content) == "compositeSynthetic"
