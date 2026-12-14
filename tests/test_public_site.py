"""adpilot/public_site.py + routes_public.py: the public URL scheme, server-side
language selection (?lang= / Accept-Language), canonical + hreflang links, and the
shared footer (company facts, legal links, withdrawal function, language switcher)
on every public page."""
from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

from adpilot import company, public_site

PUBLIC_PAGES = ["/", "/docs", "/help", "/legal", "/terms", "/privacy", "/cookies", "/accessibility",
                "/withdraw", "/report"]
ORIGIN = "https://adpilot.daniel-dobos.workers.dev"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang = None
        self.links: list[dict] = []
        self.anchors: list[dict] = []
        self.footers = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.html_lang = a.get("lang")
        elif tag == "link":
            self.links.append(a)
        elif tag == "a":
            self.anchors.append(a)
        elif tag == "footer" and "ps-foot" in (a.get("class") or ""):
            self.footers += 1


def _parse(html: str) -> _Links:
    p = _Links()
    p.feed(html)
    return p


def _alternates(p: _Links) -> dict:
    return {lk["hreflang"]: lk["href"] for lk in p.links if lk.get("rel") == "alternate"}


def _canonical(p: _Links) -> str:
    return [lk["href"] for lk in p.links if lk.get("rel") == "canonical"][0]


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_every_public_page_has_exactly_one_shared_footer(client, path):
    r = client.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    p = _parse(r.text)
    assert p.footers == 1, path
    hrefs = [a.get("href") for a in p.anchors]
    for target in ("/terms", "/privacy", "/legal", "/cookies", "/accessibility", "/report", "/withdraw"):
        assert f"{target}?lang=en" in hrefs, (path, target)
    # company block: name, legal form, registration and VAT numbers, office, email
    for fact in (company.NAME, company.REGISTRATION_NO, company.VAT_NO, company.EMAIL,
                 "Private company limited by shares", "Registered office:</span> Sunset Valley, 7081 Pyla, Cyprus"):
        assert fact in r.text, (path, fact)
    assert "Withdraw from contract here</a>" in r.text
    assert "<!--SITE_FOOTER-->" not in r.text
    # the landing page also prices in the visitor's country (adpilot/landing.py)
    assert r.headers["vary"] == ("Accept-Language, X-Visitor-Country" if path == "/" else "Accept-Language")
    assert "/static/public-site.css" in r.text


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_hreflang_alternates_and_canonical(client, path):
    p = _parse(client.get(path + "?lang=en").text)
    alts = _alternates(p)
    assert alts["x-default"] == ORIGIN + path
    assert alts["en"] == ORIGIN + path + "?lang=en"
    for code, href in alts.items():
        assert code == "x-default" or code in public_site.PAGES[path]
    assert set(alts) == set(public_site.PAGES[path]) | {"x-default"}
    assert _canonical(p) == ORIGIN + path + "?lang=en"
    # the negotiated (bare) URL is the x-default and canonical to itself
    assert _canonical(_parse(client.get(path).text)) == ORIGIN + path


@pytest.mark.parametrize("lang", company.LOCALES)
def test_fully_localized_pages_render_in_each_language(client, lang):
    for path in ("/legal", "/withdraw", "/report", "/cookies", "/accessibility"):
        r = client.get(f"{path}?lang={lang}")
        p = _parse(r.text)
        assert p.html_lang == lang and r.headers["content-language"] == lang
        assert _canonical(p) == f"{ORIGIN}{path}?lang={lang}"
        assert set(_alternates(p)) == set(company.LOCALES) | {"x-default"}
        assert escape(public_site.TITLES[path][lang]) in r.text
        assert company.WITHDRAW_LABEL[lang] in r.text
        assert company.REGISTERED_OFFICE in r.text


def test_accept_language_picks_the_default_language(client):
    r = client.get("/legal", headers={"accept-language": "fr-CH, fr;q=0.9, en;q=0.8, de;q=0.7"})
    assert _parse(r.text).html_lang == "fr" and "Mentions légales" in r.text
    r = client.get("/legal", headers={"accept-language": "de;q=0.5, el;q=0.9"})
    assert _parse(r.text).html_lang == "el"
    r = client.get("/legal", headers={"accept-language": "ja, zh;q=0.9"})
    assert _parse(r.text).html_lang == "en"
    # ?lang wins over Accept-Language
    r = client.get("/legal?lang=ro", headers={"accept-language": "de"})
    assert _parse(r.text).html_lang == "ro"


def test_an_invalid_lang_parameter_falls_back_and_is_never_reflected(client):
    r = client.get('/legal?lang="><script>alert(1)</script>', headers={"accept-language": "de"})
    assert r.status_code == 200 and _parse(r.text).html_lang == "de"
    assert "<script>alert(1)" not in r.text and "alert(1)" not in r.text
    assert _canonical(_parse(r.text)) == ORIGIN + "/legal"


def test_docs_is_served_in_the_requested_language(client):
    r = client.get("/docs?lang=de")
    p = _parse(r.text)
    assert p.html_lang == "de" and r.headers["content-language"] == "de"
    assert set(_alternates(p)) == set(company.LOCALES) | {"x-default"}
    assert _canonical(p) == ORIGIN + "/docs?lang=de"


def test_english_only_pages_keep_html_lang_en_with_a_localized_footer(client, monkeypatch):
    monkeypatch.setitem(public_site.PAGES, "/docs", ("en",))   # a page written only in English
    r = client.get("/docs?lang=de")
    p = _parse(r.text)
    assert p.html_lang == "en" and r.headers["content-language"] == "en"
    assert '<footer class="ps-foot" id="site-footer" lang="de">' in r.text
    assert "Vertrag widerrufen" in r.text and "Impressum" in r.text
    # no hreflang alternate for a language the body is not written in
    assert set(_alternates(p)) == {"en", "x-default"}
    assert _canonical(p) == ORIGIN + "/docs?lang=en"           # the English body's own URL


def test_language_switcher_links_the_same_page_in_every_language(client):
    html = client.get("/withdraw?lang=el").text
    for code, name in public_site.LANG_NAMES.items():
        assert f'<a href="/withdraw?lang={code}" hreflang="{code}" lang="{code}"' in html
        assert f">{name}</a>" in html
    assert 'lang="el" aria-current="true">Ελληνικά</a>' in html


def test_withdraw_link_is_the_official_label_per_locale(client):
    for lang, label in company.WITHDRAW_LABEL.items():
        html = client.get(f"/?lang={lang}").text
        assert f'<a class="ps-withdraw" href="/withdraw?lang={lang}">{label}</a>' in html


def test_registered_office_renders_when_set(client, monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "1 Example Street, 1000 Nicosia, Cyprus")
    html = client.get("/legal?lang=en").text
    assert "1 Example Street, 1000 Nicosia, Cyprus" in html and "to be published" not in html


def test_footer_values_are_escaped(monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "<img src=x onerror=alert(1)>")
    html = public_site.footer("/", "en")
    assert "<img" not in html and "&lt;img src=x" in html


def test_without_a_public_origin_links_are_root_relative(monkeypatch):
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    monkeypatch.delenv("ADPILOT_ALLOWED_ORIGINS", raising=False)
    tags = public_site.head_tags("/legal", "de", True)
    assert '<link rel="canonical" href="/legal?lang=de">' in tags
    assert 'hreflang="x-default" href="/legal"' in tags


def test_stub_pages_are_noindex_until_filled(client):
    for path in public_site.STUB_PATHS:
        assert 'name="robots" content="noindex,follow"' in client.get(path).text, path
    assert "noindex" not in client.get("/legal").text


def test_withdraw_and_report_are_forms_that_also_name_the_email_channel(client):
    w = client.get("/withdraw?lang=en").text
    assert 'action="/withdraw?lang=en"' in w and f'mailto:{company.EMAIL}' in w
    assert ">Confirm withdrawal</button>" in w and "noindex" not in w
    rep = client.get("/report?lang=de").text
    assert 'action="/report?lang=de"' in rep and ">Meldung senden</button>" in rep and "noindex" not in rep


@pytest.mark.parametrize("header,expected", [
    ("de-DE,de;q=0.9,en;q=0.8", "de"), ("en-GB", "en"), ("el", "el"), ("*", None), ("", None),
    (None, None), ("xx, ro;q=0.1", "ro"), ("fr;q=0", None), ("de;q=abc, ro", "ro"),
    ("a" * 600, None), ("EN-us", "en"),
])
def test_parse_accept_language(header, expected):
    assert public_site.parse_accept_language(header) == expected


def test_translation_tables_are_complete():
    keys = set(public_site.T["en"])
    for lang in company.LOCALES:
        assert set(public_site.T[lang]) == keys, lang
        assert all(public_site.T[lang][k] for k in keys), lang
        for path in public_site.TITLES:
            assert public_site.TITLES[path][lang], (path, lang)
    for path in public_site.PAGES:
        assert "en" in public_site.PAGES[path]
    assert set(public_site.LEGAL_PATHS) <= set(public_site.PAGES)


def test_formal_register_in_greek_and_german():
    # Greek and German address the visitor formally (εσείς / Sie)
    el = " ".join(public_site.T["el"].values())
    de = " ".join(public_site.T["de"].values())
    assert "μπορείτε" in el and not re.search(r"\bμπορείς\b", el)
    assert re.search(r"\bSie\b", de) and not re.search(r"\b(du|dich|dein)\b", de, re.IGNORECASE)


def test_public_site_css_works_at_phone_width():
    from pathlib import Path

    css = (Path(public_site.__file__).parent / "api" / "static" / "public-site.css").read_text(encoding="utf-8")
    assert "@media (max-width:30rem)" in css                         # 390 px phones: one column
    assert "--accent" in css and "--side" in css and "44px 44px" in css
    assert "Archivo" in css and "Space Mono" in css and "Hanken Grotesk" in css


def test_landing_page_uses_the_shared_footer_only(client):
    html = client.get("/").text
    assert 'class="foot wrap"' not in html and html.count("<footer") == 1
