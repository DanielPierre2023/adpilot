"""Multi-language detection in the brand extractor (hreflang + sitemap)."""
from __future__ import annotations

from bs4 import BeautifulSoup

from adpilot.brand import extractor as E


class _Resp:
    def __init__(self, text, ok=True):
        self.text, self.ok = text, ok

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("bad")


def test_detect_from_html_hreflang(monkeypatch):
    monkeypatch.setattr(E, "_get", lambda *a, **k: _Resp("", ok=False))  # no sitemap
    html = ('<html lang="ro"><head>'
            '<link rel="alternate" hreflang="en" href="/en">'
            '<link rel="alternate" hreflang="de-DE" href="/de">'
            '<link rel="alternate" hreflang="x-default" href="/">'
            '</head><body><a hreflang="fr" href="/fr">FR</a></body></html>')
    langs = E._detect_languages(BeautifulSoup(html, "html.parser"), html, "https://x.com", "ro")
    assert langs[0] == "ro"                 # primary first
    assert set(langs) == {"ro", "en", "de", "fr"}   # x-default dropped, de-DE -> de


def test_detect_from_sitemap(monkeypatch):
    sitemap = ('<urlset><url><loc>https://x.com/</loc>'
               '<xhtml:link rel="alternate" hreflang="el" href="https://x.com/el"/>'
               '<xhtml:link rel="alternate" hreflang="ar" href="https://x.com/ar"/>'
               '</url></urlset>')

    def fake_get(url, **k):
        return _Resp(sitemap) if "sitemap" in url else _Resp("")

    monkeypatch.setattr(E, "_get", fake_get)
    html = '<html lang="en"></html>'
    langs = E._detect_languages(BeautifulSoup(html, "html.parser"), html, "https://x.com", "en")
    assert {"en", "el", "ar"} <= set(langs)


def test_norm_lang():
    assert E._norm_lang("gr") == "el"
    assert E._norm_lang("el-GR") == "el"
    assert E._norm_lang("EN") == "en"
    assert E._norm_lang("x-default") is None
    assert E._norm_lang("zz") is None


def test_never_empty(monkeypatch):
    monkeypatch.setattr(E, "_get", lambda *a, **k: _Resp("", ok=False))
    out = E._detect_languages(BeautifulSoup("<html></html>", "html.parser"), "", "https://z.com", "")
    assert out == ["en"]
