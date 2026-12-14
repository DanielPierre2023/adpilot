"""Brand extraction on JS-rendered sites: the language cascade (hreflang -> sitemap ->
rendered switcher -> path probe) and the logo cascade (<img> hint -> rendered header ->
icons / manifest -> /logo.* probe -> favicon -> og:image) with its ``logo_source``.
No network: ``_get``, ``render_html`` and the Playwright fallback are monkeypatched."""
from __future__ import annotations

import json

import pytest
from bs4 import BeautifulSoup

from adpilot.brand import extractor as E

ORIGIN = "https://acme.test"

# (i) a plain multilingual site: hreflang + a logo-hinted <img> in the HTML itself
PLAIN = """<!doctype html><html lang="en"><head><title>Acme — Tools</title>
<link rel="alternate" hreflang="en" href="/"><link rel="alternate" hreflang="ro" href="/ro/">
<link rel="alternate" hreflang="de-DE" href="/de/"><link rel="icon" href="/favicon.ico">
<meta property="og:image" content="/og.png"></head>
<body><header><a href="/"><img class="site-logo" src="/img/acme-logo.png" alt="Acme"></a></header>
<main><h1>Tools for makers</h1><p>Acme builds the tools that workshops rely on every day of the year.</p></main>
</body></html>"""

# (ii) a Vite/React shell: nothing but a root div; the real header arrives by JS
SHELL = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="/favicon.png" type="image/png"><title>ADD Individual Solutions — Our Vision, Your Way</title>
<meta property="og:image" content="https://acme.test/og-cover.png">
<script type="module" crossorigin src="/assets/index-DLkDa-EP.js"></script>
<link rel="stylesheet" crossorigin href="/assets/index-DXsL7mEy.css"></head>
<body><div id="root"></div></body></html>"""

RENDERED = """<!doctype html><html lang="en"><head><title>ADD Individual Solutions</title></head><body>
<div id="root"><header class="top"><a href="/" class="brand"><img src="/assets/logo-Bq3x.svg" alt="ADD Individual Solutions"></a>
<nav><a href="/#services">Services</a><a href="/#about">About</a><a href="/german-customer-support">German-language customer support</a>
<a href="/#it">IT</a></nav>
<div class="lang-sw"><button class="on">EN</button><button>RO</button></div></header>
<main><h1>Our Vision, Your Way</h1><p>Premium AI engineering and web development, delivered from Cyprus and Romania.</p></main>
</div></body></html>"""

# (iii) a server-rendered site with a Romanian version only reachable at /ro
MONO_EN = """<!doctype html><html lang="en"><head><title>Vila Verde — Guesthouse</title>
<link rel="icon" href="/favicon.ico"></head><body><header><h1>Vila Verde</h1></header>
<main><p>A family guesthouse in the hills, with breakfast from our own garden and a view over the valley.
Rooms for two or four, bikes to borrow, and the trailhead a short walk from the gate.</p></main></body></html>"""
RO_PAGE = """<!doctype html><html lang="ro"><head><title>Vila Verde — Pensiune</title></head><body>
<main><p>O pensiune de familie pe deal, cu mic dejun din grădina noastră și o priveliște către vale.
Camere pentru două sau patru persoane, biciclete de împrumut și poteca este la câțiva pași de poartă.</p></main></body></html>"""

# (iv) a site with nothing but a favicon
ICON_ONLY = """<!doctype html><html lang="en"><head><title>Plain Co</title>
<link rel="shortcut icon" href="/favicon.ico"></head><body><main><h1>Plain Co</h1>
<p>We do plain things plainly, for people who like them plain.</p></main></body></html>"""


class _Resp:
    def __init__(self, text="", url=ORIGIN + "/", status=200, ctype="text/html; charset=utf-8", content=None):
        self.text, self.url, self.status_code = text, url, status
        self.ok = status < 400
        self.headers = {"content-type": ctype}
        self.content = content if content is not None else text.encode()

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("bad")


def _wire(monkeypatch, pages: dict, *, rendered=None, home=ORIGIN + "/"):
    """pages: path -> _Resp (or html string). Everything else is a 404. Records the URLs fetched."""
    calls: list[str] = []

    def fake_get(url, *a, **k):
        calls.append(url)
        if url.rstrip("/") == home.rstrip("/") and "/" in pages:
            return pages["/"] if isinstance(pages["/"], _Resp) else _Resp(pages["/"], url=home)
        for key, val in pages.items():
            if key != "/" and url == ORIGIN + key:
                return val if isinstance(val, _Resp) else _Resp(val, url=url)
        return _Resp("", url=url, status=404)

    monkeypatch.setattr(E, "_get", fake_get)
    monkeypatch.setattr(E, "_fetch_css", lambda *a, **k: "")
    if rendered == "boom":
        def _no(*a, **k):
            raise AssertionError("render must not run when the HTML already answers")
        monkeypatch.setattr(E, "render_html", _no)
    else:
        monkeypatch.setattr(E, "render_html", lambda url, timeout=40: rendered)
    monkeypatch.setattr(E, "_render_with_browser", lambda *a, **k: None)
    return calls


def _extract(monkeypatch, pages, **kw):
    calls = _wire(monkeypatch, pages, **kw)
    b = E.extract_brand(ORIGIN + "/", sample_image=False, use_llm=False)
    return b, calls


# --------------------------------------------------------------------------- #
# (i) plain multilingual site: hreflang and the HTML's own logo, no render, no probe
# --------------------------------------------------------------------------- #
def test_plain_site_hreflang_and_img_logo(monkeypatch):
    b, calls = _extract(monkeypatch, {"/": PLAIN}, rendered="boom")
    assert b.languages[0] == "en" and set(b.languages) == {"en", "ro", "de"}
    assert b.logo_url == ORIGIN + "/img/acme-logo.png"
    assert not [c for c in calls if "/ro" in c or "lang=" in c or "logo" in c]   # nothing to probe


def test_logo_source_is_passed_to_the_profile(monkeypatch):
    seen = {}
    real = E.BrandProfile

    def spy(**kw):
        seen.update(kw)
        return real(**kw)

    monkeypatch.setattr(E, "BrandProfile", spy)
    _extract(monkeypatch, {"/": PLAIN}, rendered="boom")
    assert seen["logo_source"] == "img" and seen["logo_url"] == ORIGIN + "/img/acme-logo.png"


# --------------------------------------------------------------------------- #
# (ii) SPA shell: rendered DOM carries the EN/RO switcher and the header logo
# --------------------------------------------------------------------------- #
def test_spa_shell_languages_and_logo_from_rendered_dom(monkeypatch):
    b, _ = _extract(monkeypatch, {"/": SHELL}, rendered=RENDERED)
    assert b.languages == ["en", "ro"]                       # "IT" nav entry is not Italian
    assert b.logo_url == ORIGIN + "/assets/logo-Bq3x.svg"


def test_spa_shell_logo_source_render(monkeypatch):
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    _extract(monkeypatch, {"/": SHELL}, rendered=RENDERED)
    assert seen["logo_source"] == "render"


def test_spa_shell_without_render_keeps_old_behaviour(monkeypatch):
    b, _ = _extract(monkeypatch, {"/": SHELL}, rendered=None)
    assert b.languages == ["en"]
    assert b.logo_url == ORIGIN + "/favicon.png"            # the shell's favicon, as before


def test_spa_shell_same_shell_on_every_path_is_not_a_language(monkeypatch):
    # static hosts answer /ro with the very same shell (200, lang="en"): not Romanian
    b, calls = _extract(monkeypatch, {"/": SHELL, "/ro": _Resp(SHELL, url=ORIGIN + "/ro")}, rendered=None)
    assert b.languages == ["en"]
    assert len([c for c in calls if "/ro" in c or "?lang=" in c or "/de" in c or "/fr" in c or "/el" in c]) <= 6


# --------------------------------------------------------------------------- #
# (iii) only the path probe reveals /ro
# --------------------------------------------------------------------------- #
def test_path_probe_finds_ro(monkeypatch):
    b, calls = _extract(monkeypatch, {"/": MONO_EN, "/ro": _Resp(RO_PAGE, url=ORIGIN + "/ro")}, rendered=None)
    assert b.languages == ["en", "ro"]
    probes = [c for c in calls if c != ORIGIN + "/" and "sitemap" not in c and "logo" not in c and "manifest" not in c]
    assert ORIGIN + "/ro" in probes and len(probes) <= 6


def test_path_probe_budget_and_rejections(monkeypatch):
    # a redirect back home, a soft 404 and an English page at /de are all rejected
    pages = {
        "/": MONO_EN,
        "/ro": _Resp(MONO_EN, url=ORIGIN + "/"),                                   # bounced home
        "/de": _Resp(MONO_EN.replace('lang="en"', ""), url=ORIGIN + "/de"),       # same english text
        "/fr": _Resp("<html lang='fr'><title>404 Not Found</title><body>Not found</body></html>", url=ORIGIN + "/fr"),
    }
    b, calls = _extract(monkeypatch, pages, rendered=None)
    assert b.languages == ["en"]
    probes = [c for c in calls if c != ORIGIN + "/" and "sitemap" not in c and "logo" not in c]
    assert len(probes) <= 6


def test_probe_accepts_different_language_text_without_lang_attr(monkeypatch):
    ro = RO_PAGE.replace('lang="ro"', "")
    b, _ = _extract(monkeypatch, {"/": MONO_EN, "/ro": _Resp(ro, url=ORIGIN + "/ro")}, rendered=None)
    assert b.languages == ["en", "ro"]


# --------------------------------------------------------------------------- #
# (iv) favicon only -> logo_source "icon"; the rest of the logo cascade
# --------------------------------------------------------------------------- #
def test_icon_only_site(monkeypatch):
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, calls = _extract(monkeypatch, {"/": ICON_ONLY}, rendered=None)
    assert b.logo_url == ORIGIN + "/favicon.ico" and seen["logo_source"] == "icon"
    logo_probes = [c for c in calls if "logo" in c]
    assert set(logo_probes) == {ORIGIN + "/logo.svg", ORIGIN + "/logo.png", ORIGIN + "/images/logo.svg",
                                ORIGIN + "/assets/logo.svg"}


def test_logo_probe_hit(monkeypatch):
    svg = _Resp("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 40'><path d='M0 0h120v40H0z' fill='#0e7490'/></svg>",
                url=ORIGIN + "/logo.svg", ctype="image/svg+xml")
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, _ = _extract(monkeypatch, {"/": ICON_ONLY, "/logo.svg": svg}, rendered=None)
    assert b.logo_url == ORIGIN + "/logo.svg" and seen["logo_source"] == "probe"


def test_logo_probe_rejects_html_answer(monkeypatch):
    # SPA hosts answer every path with the shell: a 200 text/html is not a logo
    pages = {"/": ICON_ONLY, "/logo.svg": _Resp(ICON_ONLY, url=ORIGIN + "/logo.svg")}
    b, _ = _extract(monkeypatch, pages, rendered=None)
    assert b.logo_url == ORIGIN + "/favicon.ico"


def test_large_icon_beats_probe_and_og(monkeypatch):
    html = ICON_ONLY.replace('<link rel="shortcut icon" href="/favicon.ico">',
                             '<link rel="icon" sizes="192x192" href="/icon-192.png"><meta property="og:image" content="/og.png">')
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, calls = _extract(monkeypatch, {"/": html}, rendered=None)
    assert b.logo_url == ORIGIN + "/icon-192.png" and seen["logo_source"] == "icon"
    assert not [c for c in calls if "logo" in c]


def test_manifest_largest_icon(monkeypatch):
    html = ICON_ONLY.replace('<link rel="shortcut icon" href="/favicon.ico">',
                             '<link rel="manifest" href="/site.webmanifest">')
    manifest = _Resp(json.dumps({"icons": [{"src": "/icons/i-64.png", "sizes": "64x64"},
                                           {"src": "/icons/i-512.png", "sizes": "512x512"},
                                           {"src": "/icons/i-192.png", "sizes": "192x192"}]}),
                     url=ORIGIN + "/site.webmanifest", ctype="application/manifest+json")
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, _ = _extract(monkeypatch, {"/": html, "/site.webmanifest": manifest}, rendered=None)
    assert b.logo_url == ORIGIN + "/icons/i-512.png" and seen["logo_source"] == "manifest"


def test_og_image_is_the_last_resort(monkeypatch):
    html = ICON_ONLY.replace('<link rel="shortcut icon" href="/favicon.ico">',
                             '<meta property="og:image" content="/og-cover.png">')
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, _ = _extract(monkeypatch, {"/": html}, rendered=None)
    assert b.logo_url == ORIGIN + "/og-cover.png" and seen["logo_source"] == "og"


def test_no_logo_at_all(monkeypatch):
    html = ICON_ONLY.replace('<link rel="shortcut icon" href="/favicon.ico">', "")
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, _ = _extract(monkeypatch, {"/": html}, rendered=None)
    assert b.logo_url is None and seen["logo_source"] is None


def test_header_image_without_logo_hint_in_the_html(monkeypatch):
    html = ICON_ONLY.replace("<main>", '<header><a href="/"><img src="/brand-mark.png" alt="Plain Co"></a></header><main>')
    seen = {}
    real = E.BrandProfile
    monkeypatch.setattr(E, "BrandProfile", lambda **kw: seen.update(kw) or real(**kw))
    b, _ = _extract(monkeypatch, {"/": html}, rendered=None)
    assert b.logo_url == ORIGIN + "/brand-mark.png" and seen["logo_source"] == "header"


def test_rendered_header_prefers_svg_png_and_skips_data_uris():
    dom = """<html><body><header><img src="data:image/svg+xml;base64,AAAA" alt="logo">
    <img src="/hero.jpg" alt="hero"><a href="/"><img src="/mark.png" alt="Co"></a><img src="/mark.svg" alt="Co"></header></body></html>"""
    assert E._logo_from_dom(BeautifulSoup(dom, "html.parser"), ORIGIN + "/") == ORIGIN + "/mark.svg"


# --------------------------------------------------------------------------- #
# switcher recognition on a DOM (unit level)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("text,strict,expected", [
    ("EN", True, ["en"]),
    ("RO", True, ["ro"]),
    ("Română", True, ["ro"]),
    ("English (EN)", True, ["en"]),
    ("Ελληνικά", True, ["el"]),
    ("GR", True, ["el"]),
    ("Deutsch | Français", True, ["de", "fr"]),
    ("Switch to Romanian", True, ["ro"]),
    ("Romanian flag", True, ["ro"]),
    ("German-language customer support", True, None),
    ("IT", True, None),                     # "IT services", not Italian, outside a switcher
    ("IT", False, ["it"]),                  # inside a language switcher it is Italian
    ("en", True, None),                     # a lowercase word outside a switcher is just a word
    ("en", False, ["en"]),
    ("Services", True, None),
    ("Contact us in English today", True, None),
])
def test_lang_tokens(text, strict, expected):
    assert E._lang_tokens(text, strict=strict) == expected


def test_langs_from_dom_select_and_lang_attrs():
    dom = """<html lang="fr"><body><select name="language"><option value="fr" selected>Français</option>
    <option value="el">Ελληνικά</option><option value="gr">Greek</option></select>
    <blockquote lang="de">Guten Tag</blockquote><link rel="alternate" hreflang="es" href="/es/"></body></html>"""
    out = E._langs_from_dom(dom, ORIGIN + "/")
    assert out[0] == "fr" and set(out) == {"fr", "el", "de", "es"}       # "gr" -> el, deduplicated


def test_langs_from_dom_path_prefixes_and_query():
    dom = """<html lang="en"><body><nav><a href="/ro/">Acasă</a><a href="/ro/servicii">Servicii</a>
    <a href="/it/">IT department</a><a href="/?lang=el">Ελληνικά</a><a href="https://other.test/de/">x</a></nav></body></html>"""
    out = E._langs_from_dom(dom, ORIGIN + "/")
    assert out[0] == "en" and "ro" in out and "el" in out
    assert "it" not in out and "de" not in out         # one /it/ link is not a section; other sites don't count


def test_langs_from_dom_flag_images():
    dom = """<html><body><div class="header-right"><a href="#" class="flag"><img alt="Română" src="/ro.svg"></a>
    <a href="#" class="flag"><img alt="English" src="/en.svg"></a></div></body></html>"""
    assert E._langs_from_dom(dom, ORIGIN + "/") == ["ro", "en"]


# --------------------------------------------------------------------------- #
# robustness: every stage swallows failures
# --------------------------------------------------------------------------- #
def test_never_raises_when_everything_breaks(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("down")

    def get(url, *a, **k):
        if url.rstrip("/") == ORIGIN:
            return _Resp(SHELL)
        raise RuntimeError("down")

    monkeypatch.setattr(E, "_get", get)
    monkeypatch.setattr(E, "_fetch_css", lambda *a, **k: "")
    monkeypatch.setattr(E, "render_html", boom)
    monkeypatch.setattr(E, "_render_with_browser", boom)
    b = E.extract_brand(ORIGIN + "/", sample_image=False, use_llm=False)
    assert b.languages == ["en"] and b.logo_url == ORIGIN + "/favicon.png"


def test_render_dom_uses_browser_only_for_shells(monkeypatch):
    monkeypatch.setattr(E, "render_html", lambda url, timeout=40: None)
    hits = []
    monkeypatch.setattr(E, "_render_with_browser", lambda url, **k: hits.append(url) or "<html></html>")
    assert E._render_dom(ORIGIN + "/", PLAIN) is None and hits == []
    assert E._render_dom(ORIGIN + "/", SHELL) == "<html></html>" and hits == [ORIGIN + "/"]


def test_detect_languages_old_signature_still_works(monkeypatch):
    monkeypatch.setattr(E, "_get", lambda *a, **k: _Resp("", status=404))
    html = '<html lang="ro"><link rel="alternate" hreflang="en" href="/en"></html>'
    assert E._detect_languages(BeautifulSoup(html, "html.parser"), html, ORIGIN, "ro") == ["ro", "en"]
