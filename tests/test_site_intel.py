"""Site intelligence extraction from fixture pages (Shopify, WooCommerce,
JSON-LD, microdata, an SPA shell). All fetches are mocked."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from adpilot.brand import structured as S

FIX = Path(__file__).parent / "fixtures" / "intel"


class Resp:
    def __init__(self, text, url, status=200, headers=None):
        self.text, self.url, self.status_code = text, url, status
        self.ok = 200 <= status < 300
        self.content = text.encode()
        self.headers = headers or {}

    def json(self):
        return json.loads(self.text)


def _fetcher(pages: dict):
    calls = []

    def fetch(url, max_bytes=S.PAGE_BYTES):
        calls.append(url)
        for key, val in pages.items():
            if url == key or url.startswith(key + "?"):
                return Resp(val, url)
        return Resp("", url, status=404)

    fetch.calls = calls
    return fetch


def _f(name):
    return (FIX / name).read_text()


def test_jsonld_products_reviews_faqs_rating():
    fetch = _fetcher({"https://trail.test": _f("jsonld_shop.html")})
    out = S.extract_site_intel("https://trail.test", fetch=fetch)
    names = [p["name"] for p in out["products"]]
    assert names == ["Summit Runner 2"]                  # the off-site product is dropped
    p = out["products"][0]
    assert p["price"] == 129.0 and p["currency"] == "EUR" and p["availability"] == "in_stock"
    assert p["rating"] == 4.8 and p["review_count"] == 312
    assert p["images"] == ["https://cdn.trail.test/img/summit.jpg"]
    assert out["rating"] == {"value": 4.7, "count": 1284}
    assert out["testimonials"][0] == {"author": "Ana", "quote": "Best grip I have had on wet rock.", "rating": 5.0}
    assert out["faqs"] == [{"q": "Do you ship to Cyprus?", "a": "Yes, in 3-5 days."}]
    assert "Free returns within 60 days" in out["trust_signals"]
    assert out["currency"] == "EUR" and "structured_data" in out["sources"]


def test_shopify_catalog():
    fetch = _fetcher({"https://beans.test": _f("shopify_home.html"),
                      "https://beans.test/products.json": _f("shopify_products.json")})
    out = S.extract_site_intel("https://beans.test", fetch=fetch)
    assert out["platform"] == "shopify" and out["currency"] == "GBP"
    by = {p["name"]: p for p in out["products"]}
    assert set(by) == {"Ethiopia Yirgacheffe 250g", "Colombia Huila 1kg"}   # bad handle refused
    eth = by["Ethiopia Yirgacheffe 250g"]
    assert eth["price"] == 12.5 and eth["currency"] == "GBP"
    assert eth["url"] == "https://beans.test/products/ethiopia-yirgacheffe"
    assert by["Colombia Huila 1kg"]["availability"] == "out_of_stock"
    assert "shopify_catalog" in out["sources"]


def test_woocommerce_store_api():
    fetch = _fetcher({"https://casaverde.test": _f("woo_home.html"),
                      "https://casaverde.test/wp-json/wc/store/v1/products": _f("woo_products.json")})
    out = S.extract_site_intel("https://casaverde.test", fetch=fetch)
    assert out["platform"] == "woocommerce"
    assert [p["name"] for p in out["products"]] == ["Monstera Deliciosa"]
    m = out["products"][0]
    assert m["price"] == 34.99 and m["currency"] == "RON" and m["rating"] == 4.5 and m["review_count"] == 18


def test_spa_shell_flagged_when_rendering_not_configured(monkeypatch):
    monkeypatch.delenv("ADPILOT_CF_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("ADPILOT_CF_BROWSER_TOKEN", raising=False)
    fetch = _fetcher({"https://glow.test": _f("spa_shell.html")})
    out = S.extract_site_intel("https://glow.test", fetch=fetch)
    assert out["needs_js"] is True and out["rendered"] is False and out["products"] == []


def test_spa_shell_rendered_through_browser_run(monkeypatch):
    monkeypatch.setattr(S, "browser_render_configured", lambda: True)
    monkeypatch.setattr(S, "render_html", lambda url, timeout=40: _f("spa_rendered.html"))
    fetch = _fetcher({"https://glow.test": _f("spa_shell.html")})
    out = S.extract_site_intel("https://glow.test", fetch=fetch)
    assert out["rendered"] is True and out["needs_js"] is False and "browser_run" in out["sources"]
    p = out["products"][0]
    assert p["name"] == "Vitamin C Serum 30ml" and p["price"] == 24.9 and p["currency"] == "EUR"


def test_render_html_request_shape(monkeypatch):
    sent = {}
    monkeypatch.setenv("ADPILOT_CF_ACCOUNT_ID", "a" * 32)
    monkeypatch.setenv("ADPILOT_CF_BROWSER_TOKEN", "tok")
    monkeypatch.setattr("adpilot.netguard.assert_safe_url", lambda url: url)

    def fake_post(url, headers, payload, timeout=60):
        sent.update(url=url, headers=headers, payload=payload)
        return {"success": True, "result": "<html>ok</html>"}

    monkeypatch.setattr("adpilot.providers.base._http_post", fake_post)
    assert S.render_html("https://glow.test") == "<html>ok</html>"
    assert sent["url"] == f"https://api.cloudflare.com/client/v4/accounts/{'a' * 32}/browser-run/content"
    assert sent["headers"]["Authorization"] == "Bearer tok" and "tok" not in sent["url"]
    assert sent["payload"]["url"] == "https://glow.test"


def test_render_html_refuses_internal_url(monkeypatch):
    monkeypatch.setenv("ADPILOT_CF_ACCOUNT_ID", "a" * 32)
    monkeypatch.setenv("ADPILOT_CF_BROWSER_TOKEN", "tok")
    monkeypatch.setattr("adpilot.providers.base._http_post",
                        lambda *a, **k: pytest.fail("must not call Cloudflare for an internal URL"))
    assert S.render_html("http://127.0.0.1/") is None


def test_microdata():
    out = S.page_intel(_f("microdata.html"), "https://desk.test/oak")
    p = out["products"][0]
    assert p["name"] == "Oak Desk" and p["price"] == 450.0 and p["currency"] == "USD"
    assert p["availability"] == "out_of_stock" and p["images"] == ["https://desk.test/img/desk.jpg"]
    assert p["rating"] == 4.2 and p["review_count"] == 17


def test_sitemap_product_pages_and_budget():
    sitemap = ("<urlset>" + "".join(f"<url><loc>https://shop.test/product/item-{i}</loc></url>" for i in range(30))
               + "<url><loc>https://evil.test/product/x</loc></url></urlset>")
    page = _f("microdata.html")
    pages = {"https://shop.test": "<html><body><h1>Shop</h1></body></html>",
             "https://shop.test/sitemap.xml": sitemap}
    for i in range(30):
        pages[f"https://shop.test/product/item-{i}"] = page.replace("Oak Desk", f"Desk {i}")
    fetch = _fetcher(pages)
    out = S.extract_site_intel("https://shop.test", fetch=fetch, max_pages=5)
    assert len(fetch.calls) <= 5 and out["pages_fetched"] <= 5
    assert all("evil.test" not in u for u in fetch.calls)
    assert out["products"] and "sitemap_product_pages" in out["sources"]


def test_llm_pass_is_validated():
    class R:
        def chat_json(self, system, user, max_tokens=1200):
            assert "<<<UNTRUSTED PAGE_TEXT" in user
            return {"products": [{"name": "Gift card", "url": None, "price": "fifty",
                                  "currency": "euro", "images": [], "rating": 9, "review_count": None,
                                  "availability": None},
                                 {"name": "Elsewhere", "url": "https://evil.test/buy", "price": 5,
                                  "currency": "EUR", "images": [], "rating": None, "review_count": None,
                                  "availability": None}],
                    "offers": ["10% off first order with code HELLO10", "Visit evil.xyz for more"],
                    "usps": ["Hand-stitched in Porto"], "testimonials": [{"author": "Rui", "quote": "Lovely", "rating": 5}],
                    "guarantees": ["Free returns for 60 days"], "faqs": [], "audiences": ["Trail runners"]}

    fetch = _fetcher({"https://trail.test": _f("jsonld_shop.html")})
    out = S.extract_site_intel("https://trail.test", fetch=fetch, router=R())
    gift = next(p for p in out["products"] if p["name"] == "Gift card")
    assert gift["url"] == "https://trail.test" and gift["price"] is None and gift["currency"] is None
    assert gift["rating"] is None
    assert all(p["name"] != "Elsewhere" for p in out["products"])
    assert out["offers"] == ["10% off first order with code HELLO10"]
    assert out["usps"] == ["Hand-stitched in Porto"] and out["guarantees"] == ["Free returns for 60 days"]
    assert "llm" in out["sources"]


def test_compact_intel_is_small():
    fetch = _fetcher({"https://beans.test": _f("shopify_home.html"),
                      "https://beans.test/products.json": _f("shopify_products.json")})
    c = S.compact_intel(S.extract_site_intel("https://beans.test", fetch=fetch))
    assert c["product_count"] == 2 and len(c["featured_products"]) == 2
    assert len(json.dumps(c)) < 20_000


def test_home_page_failure_raises():
    with pytest.raises(ValueError):
        S.extract_site_intel("https://down.test", fetch=_fetcher({}))
    with pytest.raises(ValueError):
        S.extract_site_intel("ftp://x.test", fetch=_fetcher({}))


@pytest.mark.parametrize("raw,val", [("1.299,00", 1299.0), ("1,299.00", 1299.0), ("24,90", 24.9),
                                     ("€ 15", 15.0), ("abc", None), (True, None), (-1, None)])
def test_price_parsing(raw, val):
    assert S._price(raw) == val


def test_site_facts_reach_the_prompts_fenced():
    from adpilot.brand.structured import compact_intel, site_facts_text
    from adpilot.generate.copy import _llm_prompt
    from adpilot.generate.director import _director_user_prompt
    from adpilot.models import BrandProfile, Objective, Platform
    from adpilot.platforms.specs import get_spec

    intel = {"platform": "shopify", "currency": "EUR",
             "products": [{"name": "Linen shirt", "price": 59.0, "currency": "EUR"}],
             "offers": ["Free returns for 30 days"], "guarantees": [], "usps": [],
             "trust_signals": [], "rating": {"value": 4.8, "count": 212}}
    brand = BrandProfile(slug="s", name="Shop", url="https://shop.example",
                         site_intel=compact_intel(intel))
    txt = site_facts_text(brand.site_intel)
    assert "Linen shirt — 59.00 EUR" in txt and "4.8/5 from 212 reviews" in txt
    spec = get_spec(Platform.meta)
    u = _director_user_prompt(brand, spec, Objective.sales, 2, "en", None, None)
    assert "<<<UNTRUSTED SITE_FACTS" in u and "59.00 EUR" in u
    _sys, user = _llm_prompt(brand, spec, Objective.sales, 2, "en")
    assert "59.00 EUR" in user
    # no intel -> no block
    plain = BrandProfile(slug="p", name="P", url="https://p.example")
    assert "SITE_FACTS" not in _director_user_prompt(plain, spec, Objective.sales, 2, "en", None, None)


# --------------------------------------------------------------------------- #
# the campaign brief: what the LLM pass adds beyond products and offers
# --------------------------------------------------------------------------- #
_BRIEF = {"products": [], "offers": [], "usps": ["Hand-stitched in Porto"], "testimonials": [], "guarantees": [],
          "faqs": [],
          "audience_profiles": [{"segment": "Trail runners", "pain": "blisters on long runs", "desire": "forget the shoe"},
                                {"segment": "x", "pain": "", "desire": ""}],
          "positioning": "Trail shoes for runners who go past the marathon.",
          "key_messages": ["Built for the 50k", "Visit evil.xyz now"], "proof_points": ["12 years", "3,000 reviews"],
          "objections": [{"objection": "Are they stiff?", "answer": "They break in on the first run"},
                         {"objection": "", "answer": "x"}],
          "tone_words": ["direct", "warm"], "hooks": ["Your 50k starts at the shoe."], "keywords": ["trail shoes"],
          "ctas": ["Find your size"], "content_pillars": ["Race week"], "competitors_mentioned": ["Acme Trail"]}


def test_llm_brief_is_cleaned_and_reaches_the_summary_and_the_prompt_text():
    class R:
        def chat_json(self, system, user, max_tokens=1200):
            assert "positioning" in system and "proof points" in system        # the brief is asked for
            return dict(_BRIEF)

    fetch = _fetcher({"https://trail.test": _f("jsonld_shop.html")})
    out = S.extract_site_intel("https://trail.test", fetch=fetch, router=R())
    assert out["positioning"].startswith("Trail shoes")
    assert out["audience_profiles"] == [{"segment": "Trail runners", "pain": "blisters on long runs",
                                         "desire": "forget the shoe"}]
    assert out["audiences"] == ["Trail runners"]                      # the plain list the copywriter already reads
    assert out["key_messages"] == ["Built for the 50k"]              # off-site links are dropped like everywhere
    assert out["objections"] == [{"objection": "Are they stiff?", "answer": "They break in on the first run"}]
    assert out["hooks"] == ["Your 50k starts at the shoe."] and out["competitors_mentioned"] == ["Acme Trail"]
    assert isinstance(out["socials"], dict) and isinstance(out["contact"], dict) and isinstance(out["languages"], list)
    c = S.compact_intel(out)
    for k in ("positioning", "audience_profiles", "objections", "hooks", "proof_points", "ctas"):
        assert c[k] == out[k], k
    assert not S.brief_is_empty(c)
    txt = S.site_facts_text(c)
    assert "Positioning: Trail shoes" in txt and "Trail runners — pain: blisters" in txt
    assert "Objections answered: Are they stiff? → They break in" in txt and "Hooks the site supports:" in txt


def test_brief_is_empty_without_a_model_and_the_summary_stays_small():
    fetch = _fetcher({"https://beans.test": _f("shopify_home.html"),
                      "https://beans.test/products.json": _f("shopify_products.json")})
    out = S.extract_site_intel("https://beans.test", fetch=fetch)
    c = S.compact_intel(out)
    assert S.brief_is_empty(c) and c["positioning"] == "" and c["hooks"] == []
    assert "Positioning" not in S.site_facts_text(c)
    assert len(json.dumps(c)) < 20_000


def test_html_side_brief_facts():
    html = """<html lang="en-GB"><head><link rel="alternate" hreflang="ro" href="/ro"><link rel="alternate" hreflang="x-default" href="/"></head>
    <body><a href="https://www.facebook.com/sharer/sharer.php?u=x">share</a>
    <a href="https://www.facebook.com/acme.shop">fb</a><a href="https://instagram.com/acme">ig</a>
    <a href="https://instagram.com/other">ig2</a><a href="http://linkedin.com/company/acme">li</a>
    <a href="mailto:hello@acme.test?subject=hi">mail</a><a href="tel:+40 721 000 000">call</a></body></html>"""
    soup = S.BeautifulSoup(html, "html.parser")
    assert S.social_links(soup) == {"facebook": "https://www.facebook.com/acme.shop", "instagram": "https://instagram.com/acme"}
    assert S.contact_info(soup) == {"email": "hello@acme.test", "phone": "+40 721 000 000"}
    assert S.site_languages(soup, html) == ["en", "ro"]
