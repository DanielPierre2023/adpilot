"""Self-hosted fonts: no page loads Google Fonts, the CSP allows only same-origin fonts,
and the Machine typefaces are served from /static/fonts with their licences."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "adpilot" / "api"
PAGES = ["studio.html", "landing.html", "admin.html", "help.html", "docs.html"]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_STORE", "json")
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    from adpilot.api.app import app

    return TestClient(app)


@pytest.mark.parametrize("page", PAGES)
def test_pages_use_self_hosted_fonts(page):
    html = (API / page).read_text(encoding="utf-8")
    assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html
    assert '<link rel="stylesheet" href="/static/fonts/fonts.css">' in html


def test_csp_allows_only_same_origin_fonts_and_styles(client):
    csp = client.get("/health").headers["content-security-policy"]
    assert "font-src 'self';" in csp
    assert "googleapis" not in csp and "gstatic" not in csp


def test_font_files_are_served_with_licences(client):
    css = client.get("/static/fonts/fonts.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    urls = re.findall(r"url\((/static/fonts/[^)]+\.woff2)\)", css.text)
    assert len(urls) == 8
    for fam in ("'Archivo'", "'Hanken Grotesk'", "'Space Mono'"):
        assert fam in css.text
    for u in set(urls):
        r = client.get(u)
        assert r.status_code == 200, u
        assert r.headers["content-type"] == "font/woff2"
        assert r.content[:4] == b"wOF2"
    for lic in ("OFL-Archivo.txt", "OFL-HankenGrotesk.txt", "OFL-SpaceMono.txt"):
        r = client.get("/static/fonts/licenses/" + lic)
        assert r.status_code == 200 and "SIL Open Font License" in r.text
