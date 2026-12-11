"""Regression tests for the brand-map heuristics: intent rules, action-link
ranking, same-site checks, homepage detection, sitemap crawl budgets, link
analysis refusal, and colour / trust-signal extraction. Fully offline."""
from __future__ import annotations

import time

import pytest
from bs4 import BeautifulSoup

from adpilot.brand import extractor as E
from adpilot.brand import intelligence as I
from adpilot.brand import urls as U
from adpilot.models import BrandProfile


class FakeResp:
    def __init__(self, text, url, ok=True, status=200):
        self.text, self.url, self.ok, self.status_code = text, url, ok, status


# --------------------------------------------------------------------- intents
@pytest.mark.parametrize("label", ["Workshops", "Our planet", "Remember us", "Industry solutions"])
def test_intent_rules_need_word_starts(label):
    obj, _ = I._intent_for(label)
    assert obj not in ("sales", "subscriptions", "donations"), (label, obj)


@pytest.mark.parametrize("label,expected", [
    ("Shop the collection", "sales"),
    ("Our products", "sales"),
    ("Donate today", "donations"),
    ("Subscribe to the newsletter", "subscriptions"),
])
def test_intent_rules_still_match_real_words(label, expected):
    assert I._intent_for(label)[0] == expected


# ------------------------------------------------------------------- same site
@pytest.mark.parametrize("a,b,ok", [
    ("https://example.com/x", "https://www.example.com", True),
    ("https://shop.example.com/x", "https://example.com", True),
    ("https://wexample.com/x", "https://example.com", False),
    ("https://example.com.evil.net/x", "https://example.com", False),
    ("https://a.co.uk/x", "https://b.co.uk", False),
    ("https://shop.acme.co.uk/x", "https://acme.co.uk", True),
    ("https://a.myshopify.com", "https://b.myshopify.com", False),
])
def test_same_site(a, b, ok):
    assert U.same_site(a, b) is ok


@pytest.mark.parametrize("url,home", [
    ("https://x.com/", True), ("https://x.com/index.html", True), ("https://x.com/en", True),
    ("https://x.com/en-gb/", True), ("https://x.com/pricing", False), ("https://x.com/en/pricing", False),
])
def test_is_homepage(url, home):
    assert U.is_homepage(url) is home


def test_http_url_rejects_other_schemes_and_credentials():
    assert U.http_url("javascript:alert(1)") is None
    assert U.http_url("ftp://x.com/a") is None
    assert U.http_url("https://user:pw@x.com/") is None
    assert U.http_url("https://x.com/" + "a" * 3000) is None
    assert U.http_url("/p", base="https://x.com/a/") == "https://x.com/p"


# ----------------------------------------------------------------- action link
def test_action_link_ignores_nav_and_prefers_buttons():
    html = """
    <html><body>
      <header><a href="/signup">Sign up</a></header>
      <nav><a href="/industry-solutions">Industry solutions</a></nav>
      <main>
        <p><a href="/">Get started</a></p>
        <a href="/about">Read about us</a>
        <section><a class="btn btn-primary" href="/book-a-demo">Book a demo</a></section>
      </main>
      <footer><a href="/subscribe">Subscribe</a></footer>
    </body></html>"""
    soup = BeautifulSoup(html, "html.parser")
    assert I._action_link(soup, "https://acme.test/product") == "https://acme.test/book-a-demo"


def test_action_link_does_not_treat_industry_as_try():
    soup = BeautifulSoup('<main><a href="/industry">Industry</a></main>', "html.parser")
    assert I._action_link(soup, "https://acme.test/") is None


def test_action_link_refuses_off_site():
    soup = BeautifulSoup('<main><a class="btn" href="https://wacme.test/buy">Buy now</a></main>',
                         "html.parser")
    assert I._action_link(soup, "https://acme.test/") is None


# -------------------------------------------------------------------- sitemaps
def test_sitemap_robots_entries_are_capped_and_same_site():
    fetched = []

    def fetch(url, timeout=8):
        fetched.append(url)
        if url.endswith("/robots.txt"):
            lines = ["Sitemap: https://other.test/sitemap.xml"] + [
                f"Sitemap: https://site.test/s{i}.xml" for i in range(10)]
            return FakeResp("\n".join(lines), url)
        return FakeResp("<urlset><url><loc>https://site.test/page-a</loc></url></urlset>", url)

    out = I.sitemap_sections("https://site.test", fetch=fetch)
    assert all("other.test" not in u for u in fetched)
    assert len(fetched) <= I.MAX_SITEMAP_FETCHES
    assert [s["url"] for s in out] == ["https://site.test/page-a"]


def test_sitemap_child_off_site_is_not_followed():
    fetched = []

    def fetch(url, timeout=8):
        fetched.append(url)
        if url.endswith("/sitemap.xml"):
            return FakeResp("<sitemapindex><sitemap><loc>https://evil.test/c.xml</loc></sitemap>"
                            "</sitemapindex>", url)
        return FakeResp("", url, ok=False, status=404)

    I.sitemap_sections("https://site.test", fetch=fetch)
    assert "https://evil.test/c.xml" not in fetched


def test_sitemap_respects_deadline():
    calls = []

    def fetch(url, timeout=8):
        calls.append(url)
        return FakeResp("", url)

    I.sitemap_sections("https://site.test", fetch=fetch, deadline=time.monotonic() - 1)
    assert calls == []


# ---------------------------------------------------------------- analyze link
def test_analyze_link_refuses_non_http():
    with pytest.raises(ValueError):
        I.analyze_link(BrandProfile(slug="a", name="A", url="https://a.test"), "javascript:alert(1)")


def test_analyze_link_refuses_unreadable_page(monkeypatch):
    monkeypatch.setattr(I, "_get", lambda url, timeout=12: FakeResp("", url, ok=False, status=404))
    with pytest.raises(ValueError):
        I.analyze_link(BrandProfile(slug="a", name="A", url="https://a.test"), "https://a.test/x")


# --------------------------------------------------------- colours and trust
@pytest.mark.parametrize("tok,hexv", [
    ("rgb(255, 0, 0)", "#ff0000"),
    ("rgba(0 128 255 / 50%)", "#0080ff"),
    ("hsl(120 100% 25%)", "#008000"),
    ("hsla(240,100%,50%,.5)", "#0000ff"),
    ("oklch(62.8% 0.2577 29.23)", "#ff0000"),
    ("#abc", "#aabbcc"),
    ("#11223344", "#112233"),
])
def test_color_to_hex(tok, hexv):
    assert E.color_to_hex(tok) == hexv


@pytest.mark.parametrize("tok", ["red", "var(--x)", "rgb(a,b)", "linear-gradient(red, blue)", ""])
def test_color_to_hex_rejects(tok):
    assert E.color_to_hex(tok) is None


def test_candidate_colors_resolve_css_variables():
    soup = BeautifulSoup("<html></html>", "html.parser")
    w = E._candidate_colors(":root{--brand-primary: hsl(200 80% 40%)} .btn{background: var(--brand-primary)}",
                            soup)
    assert max(w, key=w.get) == E.color_to_hex("hsl(200 80% 40%)")


def test_trust_signals_from_header_and_footer():
    soup = BeautifulSoup(
        "<header><p>Free shipping over 50 EUR</p></header><main><p>Hello</p></main>"
        "<footer><li>30-day money-back guarantee</li><li>About</li></footer>", "html.parser")
    sig = E.trust_signals(soup)
    assert "Free shipping over 50 EUR" in sig and "30-day money-back guarantee" in sig
    assert "About" not in sig


def test_get_gives_up_within_deadline(monkeypatch):
    calls = []

    class R:
        status_code = 429

    def fake_safe_get(url, **kw):
        calls.append(kw.get("deadline"))
        return R()

    monkeypatch.setattr(E, "safe_get", fake_safe_get)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    E._get("https://a.test", tries=10)
    assert len(calls) <= 3


def test_css_variable_expansion_is_bounded():
    """Nested var() references must not let a small stylesheet expand into
    gigabytes (each level multiplies the size)."""
    import time

    from adpilot.brand.extractor import _resolve_vars

    decl = ":root{--a:" + "var(--b)" * 10 + ";--b:" + "var(--c)" * 10 + ";--c:" + "x" * 80 + "}"
    blob = decl + ".k{color:" + "var(--a)" * 2000 + "}"
    t = time.monotonic()
    decls, out = _resolve_vars(blob)
    assert len(out) <= 4 * len(blob) + 200_000
    assert time.monotonic() - t < 2.0
    # ordinary use still resolves
    d2, o2 = _resolve_vars(":root{--brand:#ff0000}.b{color:var(--brand)}")
    assert "color:#ff0000" in o2 and d2["--brand"] == "#ff0000"
