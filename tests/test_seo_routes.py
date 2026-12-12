"""/robots.txt and /sitemap.xml (adpilot/api/routes_seo.py)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from adpilot import public_site
from adpilot.api import routes_seo

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_robots_without_origin_names_no_sitemap(client, monkeypatch):
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    monkeypatch.delenv("ADPILOT_ALLOWED_ORIGINS", raising=False)
    r = client.get("/robots.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert r.text.startswith("User-agent: *\nAllow: /\n")
    for p in ("/app", "/admin", "/api/", "/auth/", "/m/", "/review"):
        assert f"Disallow: {p}\n" in r.text
    assert "Sitemap:" not in r.text
    assert client.get("/sitemap.xml").status_code == 404


def test_robots_and_sitemap_with_origin(client, monkeypatch):
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://adpilot.example")
    assert "Sitemap: https://adpilot.example/sitemap.xml\n" in client.get("/robots.txt").text
    r = client.get("/sitemap.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    root = ET.fromstring(r.content)
    urls = root.findall("s:url", NS)
    locs = [u.find("s:loc", NS).text for u in urls]
    expected = [f"https://adpilot.example{public_site.page_url(p, lang)}"
                for p in routes_seo.sitemap_paths() for lang in public_site.PAGES[p]]
    assert locs == expected and len(set(locs)) == len(locs)
    # the landing page in all five languages, first
    assert locs[:5] == [f"https://adpilot.example/?lang={c}" for c in public_site.LOCALES]
    # stub pages (noindex) stay out; every listed page answers 200
    for p in public_site.STUB_PATHS:
        assert not any(loc.startswith(f"https://adpilot.example{p}?") for loc in locs), p
    for p in routes_seo.sitemap_paths():
        assert client.get(public_site.page_url(p, public_site.PAGES[p][0])).status_code == 200, p
    # every <url> carries its alternates and an x-default
    for u in urls:
        alts = {a.get("hreflang"): a.get("href") for a in u.findall("x:link", NS)}
        assert "x-default" in alts and u.find("s:loc", NS).text in alts.values()


def test_sitemap_escapes_and_is_well_formed(monkeypatch):
    xml = routes_seo.sitemap_xml("https://a.example/?x=1&y=<2>")
    ET.fromstring(xml.encode())                      # parses: & and < are escaped
    assert "&amp;" in xml and "<2>" not in xml


def test_crawler_routes_are_public_and_cached(client):
    r = client.get("/robots.txt")
    assert r.headers["cache-control"] == "public, max-age=3600"
