"""Smarter scraper: discover sections from the sitemap so JS-rendered sites (whose nav
has no static links) still map every page. All fetches are mocked — fully offline."""
from __future__ import annotations

from adpilot.brand import intelligence as I


class FakeResp:
    def __init__(self, text, url, ok=True, status=200):
        self.text, self.url, self.ok, self.status_code = text, url, ok, status

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("http error")


SITE = "https://site.test"
SITEMAP = (
    "<?xml version='1.0'?><urlset>"
    "<url><loc>https://site.test/ai-engineering</loc></url>"
    "<url><loc>https://site.test/machine-learning</loc></url>"
    "<url><loc>https://site.test/web-development</loc></url>"
    "<url><loc>https://site.test/privacy-policy</loc></url>"   # skipped (legal)
    "<url><loc>https://site.test/login</loc></url>"            # skipped (account)
    "<url><loc>https://site.test/</loc></url>"                 # homepage, not a section
    "</urlset>"
)


def test_label_from_path():
    assert I._label_from_path("https://x/ai-engineering") == "Ai Engineering"
    assert I._label_from_path("https://x/solutions/web-development.html") == "Web Development"
    assert I._label_from_path("https://x/") == ""


def test_sitemap_sections_discovers_pages_and_skips_junk():
    def fetch(url, timeout=8):
        if url.endswith("/robots.txt"):
            return FakeResp("User-agent: *\nSitemap: https://site.test/sitemap.xml", url)
        if url.endswith("/sitemap.xml"):
            return FakeResp(SITEMAP, url)
        return FakeResp("", url, ok=False, status=404)

    secs = I.sitemap_sections(SITE, fetch=fetch)
    urls = {s["url"] for s in secs}
    assert "https://site.test/ai-engineering" in urls
    assert "https://site.test/machine-learning" in urls
    assert "https://site.test/web-development" in urls
    assert not any("privacy" in u for u in urls)      # legal page skipped
    assert not any("login" in u for u in urls)        # account page skipped
    assert "https://site.test" not in urls            # homepage is not a section
    labels = {s["label"] for s in secs}
    assert "Ai Engineering" in labels


def test_sitemap_index_is_followed_one_level():
    INDEX = ("<sitemapindex><sitemap><loc>https://site.test/sm-pages.xml</loc></sitemap></sitemapindex>")
    CHILD = ("<urlset><url><loc>https://site.test/services</loc></url></urlset>")

    def fetch(url, timeout=8):
        if url.endswith("/sitemap.xml"):
            return FakeResp(INDEX, url)
        if url.endswith("/sm-pages.xml"):
            return FakeResp(CHILD, url)
        return FakeResp("", url, ok=False, status=404)

    secs = I.sitemap_sections(SITE, fetch=fetch)
    assert any(s["url"].endswith("/services") for s in secs)


def test_build_brand_map_uses_sitemap_when_nav_is_empty(monkeypatch):
    from adpilot.models import BrandProfile

    HOME = "<html><body><div id='app'>JS-rendered app, no nav links</div></body></html>"

    def fake_get(url, timeout=12):
        u = url.rstrip("/")
        if u == SITE:
            return FakeResp(HOME, SITE)
        if u.endswith("/robots.txt"):
            return FakeResp("", url, ok=False, status=404)
        if u.endswith("/sitemap.xml"):
            return FakeResp(SITEMAP, url)
        if u.endswith("/sitemap_index.xml"):
            return FakeResp("", url, ok=False, status=404)
        return FakeResp("<html><h1>Section page</h1></html>", url)

    monkeypatch.setattr(I, "_get", fake_get)
    brand = BrandProfile(slug="demo", name="Demo", url=SITE)
    targets = I.build_brand_map(brand, depth="shallow")   # shallow: no LLM, label+URL only

    # Without the sitemap, a JS site yields only the brand-overview target. Now it maps
    # the real sections discovered from the sitemap.
    assert len(targets) >= 4                               # overview + >=3 sections
    labels = " ".join(str(t.get("label", "")) for t in targets)
    assert "Engineering" in labels or "Machine" in labels or "Development" in labels
