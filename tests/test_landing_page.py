"""The public landing page (adpilot/landing.py + adpilot/api/landing.html).

Five complete languages; every number from code; canonical/hreflang/OG/JSON-LD;
strict CSP (no inline handlers, scripts only as same-origin files or nonce'd JSON-LD);
accessible structure; a page-weight budget; no unsubstantiated claims.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html import escape as html_escape
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adpilot import company, landing, public_site
from adpilot.payments import pricing_html as ph

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "adpilot" / "api" / "static"
TEMPLATE = ROOT / "adpilot" / "api" / "landing.html"
LANGS = ("en", "ro", "el", "fr", "de")
NODE = shutil.which("node")


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []            # (tag, attrs)
        self.scripts = []         # (attrs, body)
        self.headings = []        # (level, text)
        self.title = ""
        self._script = None
        self._h = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag == "script":
            self._script = [a, ""]
        if re.fullmatch(r"h[1-6]", tag):
            self._h = [int(tag[1]), ""]
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "script" and self._script:
            self.scripts.append(tuple(self._script))
            self._script = None
        if re.fullmatch(r"h[1-6]", tag) and self._h:
            self.headings.append((self._h[0], self._h[1].strip()))
            self._h = None
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._script is not None:
            self._script[1] += data
        if self._h is not None:
            self._h[1] += data
        if self._in_title:
            self.title += data

    def find(self, tag, **want):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in want.items())]


def _parse(html):
    p = _Page()
    p.feed(html)
    return p


def _visible_text(html: str) -> str:
    html = re.sub(r"<script\b.*?</script>", " ", html, flags=re.S)
    html = re.sub(r"<style\b.*?</style>", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


# ---------------------------------------------------------------- rendering ---- #
@pytest.mark.parametrize("lang", LANGS)
def test_page_renders_completely_in_each_language(client, lang):
    r = client.get(f"/?lang={lang}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["content-language"] == lang
    html = r.text
    assert f'<html lang="{lang}"' in html
    assert not re.search(r"\{\{|<!--L:|<!--SITE_FOOTER-->", html), "unfilled template marker"
    p = _parse(html)
    assert p.title.strip() == landing.text(lang, "title", landing.facts(lang))
    assert p.find("meta", name="description")[0]["content"] == landing.text(lang, "description", landing.facts(lang))
    # every section of the page is there
    for sid in ("main", "how", "features", "examples", "trust", "ai", "pricing", "faq", "pricing-app"):
        assert f'id="{sid}"' in html, sid
    assert html.count('class="ps-foot"') == 1                         # the shared footer, once
    assert html.count('<details class="qa">') == len(landing.FAQ_KEYS)


def test_titles_and_descriptions_differ_per_language():
    for key in ("title", "description", "hero_h"):
        vals = {landing.text(lang, key, landing.facts(lang)) for lang in LANGS}
        assert len(vals) == len(LANGS), key


def test_language_negotiation_and_canonical(client, monkeypatch):
    html = client.get("/", headers={"Accept-Language": "de-DE,de;q=0.9"}).text
    assert '<html lang="de"' in html
    assert '<link rel="canonical" href="/">' in html                   # negotiated: x-default URL
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://adpilot.example")
    html = client.get("/?lang=fr").text
    assert '<link rel="canonical" href="https://adpilot.example/?lang=fr">' in html
    for code in LANGS:
        assert f'<link rel="alternate" hreflang="{code}" href="https://adpilot.example/?lang={code}">' in html
    assert '<link rel="alternate" hreflang="x-default" href="https://adpilot.example/">' in html
    assert html.count('rel="canonical"') == 1
    p = _parse(html)
    assert p.find("meta", property="og:url")[0]["content"] == "https://adpilot.example/?lang=fr"
    assert p.find("meta", property="og:image")[0]["content"] == "https://adpilot.example/static/landing/og.png"
    assert p.find("meta", property="og:locale")[0]["content"] == "fr_FR"
    assert len(p.find("meta", property="og:locale:alternate")) == 4
    assert p.find("meta", name="twitter:card")[0]["content"] == "summary_large_image"


def test_public_site_lists_the_landing_page_in_all_languages():
    assert public_site.PAGES["/"] == company.LOCALES


def test_og_image_is_a_real_1200x630_png():
    from PIL import Image

    path = STATIC / "landing" / "og.png"
    with Image.open(path) as im:
        assert im.format == "PNG" and im.size == (1200, 630)
    assert path.stat().st_size < 100_000


# ---------------------------------------------------------------- JSON-LD ---- #
@pytest.mark.parametrize("lang", LANGS)
def test_json_ld_is_valid_and_carries_the_company_facts(client, lang):
    p = _parse(client.get(f"/?lang={lang}").text)
    blocks = [body for a, body in p.scripts if a.get("type") == "application/ld+json"]
    assert len(blocks) == 1
    data = json.loads(blocks[0])
    assert data["@context"] == "https://schema.org"
    graph = {node["@type"]: node for node in data["@graph"]}
    org = graph["Organization"]
    assert org["legalName"] == company.NAME == "ADD Individual Solutions Ltd"
    assert org["vatID"] == company.VAT_NO == "CY10439793M"
    assert "taxID" not in org                                            # the HE number is no tax id
    assert org["identifier"] == {"@type": "PropertyValue", "propertyID": "Registrar of Companies (Cyprus)",
                                 "value": "HE 439793"}
    assert org["email"] == company.EMAIL
    assert org["address"]["addressCountry"] == "CY"
    # the owner-provided registered office (company.py), never an invented one
    assert {k: v for k, v in org["address"].items() if k not in ("@type", "addressCountry")} == \
        company.office_parts() == {"streetAddress": "Sunset Valley", "postalCode": "7081", "addressLocality": "Pyla"}
    app = graph["SoftwareApplication"]
    assert app["publisher"] == {"@id": org["@id"]}
    assert app["offers"] == ph.offers() and all(o["priceCurrency"] == "EUR" for o in app["offers"])
    faq = graph["FAQPage"]
    assert len(faq["mainEntity"]) == len(landing.FAQ_KEYS) and faq["inLanguage"] == lang


def test_json_ld_cannot_break_out_of_its_script():
    out = landing._json_script({"x": "</script><script>alert(1)</script> & <!--"})
    assert out.count("<") == 2 and "</script><script>" not in out[:-9]
    assert json.loads(out[len('<script type="application/ld+json">'):-len("</script>")])["x"].startswith("</script>")


def test_registered_office_is_used_only_when_set(monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "1 Example Street, 1010 Nicosia, Cyprus")
    fx = landing.facts("en")
    html = landing.json_ld("en", fx, ph.catalog())
    # split into the PostalAddress parts, the country stays the ISO code
    assert '"streetAddress":"1 Example Street","postalCode":"1010","addressLocality":"Nicosia"' in html
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "Building 4, Some Street")
    assert company.office_parts() == {"streetAddress": "Building 4, Some Street"}   # nothing guessed
    monkeypatch.setattr(company, "REGISTERED_OFFICE", None)
    html = landing.json_ld("en", landing.facts("en"), ph.catalog())
    assert "streetAddress" not in html                                    # never invented


# ---------------------------------------------------------------- CSP / scripts ---- #
@pytest.mark.parametrize("lang", ("en", "el"))
def test_no_inline_handlers_and_only_external_or_json_scripts(client, lang):
    r = client.get(f"/?lang={lang}")
    html = r.text
    assert not re.search(r"<[^>]+\son[a-z]+\s*=", html, flags=re.I), "inline event handler"
    assert "javascript:" not in html.lower()
    p = _parse(html)
    srcs = []
    for attrs, body in p.scripts:
        assert attrs.get("nonce"), attrs                                   # page_response stamps every tag
        if attrs.get("type") == "application/ld+json":
            continue
        assert attrs.get("src", "").startswith("/static/") and not body.strip(), attrs
        srcs.append(attrs["src"])
    # versioned with the file's content hash (adpilot/assets.py)
    assert [s.split("?v=")[0] for s in srcs] == ["/static/landing.js", "/static/landing-pricing.js"]
    assert all(re.search(r"\?v=[0-9a-f]{16}$", s) for s in srcs), srcs
    csp = r.headers["content-security-policy"]
    assert "script-src-attr 'none'" in csp and "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    assert "style=" not in html                                          # no inline styles either


def test_template_has_no_inline_script_or_handlers():
    raw = TEMPLATE.read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", raw), "inline <script> in the template"
    assert not re.search(r"\son[a-z]+\s*=", raw, flags=re.I)


def test_landing_js_is_safe_and_parses(client):
    src = (STATIC / "landing.js").read_text(encoding="utf-8")
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "document.write"):
        assert bad not in code, bad
    assert client.get("/static/landing.js").headers["content-type"].startswith("text/javascript")
    if NODE:
        out = subprocess.run([NODE, "--check", str(STATIC / "landing.js")], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_menu_and_cookie_notice_behaviour_in_node():
    """Run landing.js against a tiny fake DOM: the menu toggles aria-expanded, the sheet
    and the label; Escape closes and returns focus; the cookie notice shows once and the
    dismissal is remembered in localStorage."""
    harness = r"""
const vm = require('vm'), fs = require('fs');
function el(attrs) {
  return { attrs: Object.assign({}, attrs), hidden: false, textContent: '', listeners: {}, focused: false,
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
    fire(t, e) { (this.listeners[t] || []).forEach((f) => f(e || {})); },
    focus() { focusedEl = this; }, querySelector() { return null; } };
}
let focusedEl = null;
function run(store) {
  const btn = el({ 'aria-expanded': 'false', 'data-open': 'Menu', 'data-close': 'Close menu' });
  const label = el({}); label.textContent = 'Menu';
  btn.querySelector = (s) => (s === '.menu-t' ? label : null);
  const sheet = el({}); sheet.hidden = true;
  const link = el({}); link.closest = () => link;
  sheet.querySelector = (s) => (s === 'a' ? link : null);
  const cookie = el({}); cookie.hidden = true;
  const ok = el({});
  const docListeners = {};
  const classes = new Set();
  const document = {
    documentElement: { classList: { add: (c) => classes.add(c) } },
    getElementById: (id) => ({ 'menu-btn': btn, sheet: sheet, cookie: cookie, 'cookie-ok': ok }[id] || null),
    addEventListener: (t, f) => { (docListeners[t] = docListeners[t] || []).push(f); },
  };
  const localStorage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } };
  const window = { document, localStorage, matchMedia: () => ({ matches: false, addEventListener() {} }) };
  vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), { window, document });
  const r = { js: classes.has('js'), cookie_shown: !cookie.hidden };
  btn.fire('click');
  r.open = [btn.attrs['aria-expanded'], sheet.hidden, label.textContent, focusedEl === link];
  (docListeners.keydown || []).forEach((f) => f({ key: 'Escape' }));
  r.esc = [btn.attrs['aria-expanded'], sheet.hidden, label.textContent, focusedEl === btn];
  btn.fire('click'); sheet.fire('click', { target: link });
  r.linkclose = [btn.attrs['aria-expanded'], sheet.hidden];
  ok.fire('click');
  r.cookie_after = !cookie.hidden;
  return r;
}
const store = {};
const first = run(store), second = run(store);
process.stdout.write(JSON.stringify({ first, second, store }));
"""
    out = subprocess.run([NODE, "-e", harness, str(STATIC / "landing.js")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    first = res["first"]
    assert first["js"] and first["cookie_shown"]
    assert first["open"] == ["true", False, "Close menu", True]
    assert first["esc"] == ["false", True, "Menu", True]
    assert first["linkclose"] == ["false", True]
    assert first["cookie_after"] is False
    assert res["store"] == {"ap_cookie_ack": "1"}
    assert res["second"]["cookie_shown"] is False                         # remembered


# ---------------------------------------------------------------- accessibility ---- #
@pytest.mark.parametrize("lang", ("en", "de"))
def test_landmarks_headings_images_and_skip_link(client, lang):
    html = client.get(f"/?lang={lang}").text
    p = _parse(html)
    assert p.find("a", **{"class": "skip", "href": "#main"})
    assert p.find("main", id="main") and p.find("header") and p.find("footer")
    assert len(p.find("nav")) >= 2 and all(n.get("aria-label") or n.get("aria-labelledby") for n in p.find("nav"))
    levels = [lvl for lvl, _ in p.headings]
    assert levels.count(1) == 1 and levels[0] == 1
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, f"heading level jumps from h{a} to h{b}"
    assert all(text for _, text in p.headings)
    for img in p.find("img"):
        assert "alt" in img and img.get("width") and img.get("height"), img
        assert img["src"].startswith("/static/landing/") and img["src"].endswith(".webp")
    lazy = [i for i in p.find("img") if i.get("loading") == "lazy"]
    assert len(lazy) >= 3                                                # below-the-fold examples
    for img in p.find("img", loading="lazy"):
        assert img["alt"], "content images carry alt text"
    btn = p.find("button", id="menu-btn")[0]
    assert btn["aria-controls"] == "sheet" and btn["aria-expanded"] == "false"
    assert p.find("div", id="sheet")[0].get("hidden") is not None or 'id="sheet" hidden' in html
    status = p.find("p", id="pr-status")[0]
    assert status["aria-live"] == "polite" and status["role"] == "status"
    cookie = p.find("div", id="cookie")[0]
    assert cookie["role"] == "region" and cookie["aria-label"] == landing.text(lang, "cookie_label")
    assert f'href="/cookies?lang={lang}"' in html
    # tables: header cells with scope
    assert '<th scope="col">' in html and '<th scope="row">' in html


def test_images_exist_and_srcsets_resolve(client):
    html = client.get("/?lang=en").text
    urls = set(re.findall(r'(/static/landing/[A-Za-z0-9_.-]+)', html))
    assert urls
    for u in urls:
        assert (STATIC / u[len("/static/"):]).is_file(), u
        assert client.get(u).status_code == 200, u
    assert "data:image" not in html and "base64" not in html


def test_css_respects_reduced_motion_and_focus():
    css = (STATIC / "landing.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion:no-preference" in css.replace(" ", "")
    assert ":focus-visible" in css
    # animations only inside the no-preference block
    outside = re.sub(r"@media \(prefers-reduced-motion:no-preference\)\{.*?\n\}", "", css, flags=re.S)
    assert "animation:" not in outside
    assert "--accent" in css and "--side" in css and "44px 44px" in css
    for face in ("Archivo", "Space Mono", "Hanken Grotesk"):
        assert face in css


# ---------------------------------------------------------------- weight budget ---- #
def test_page_weight_budget_under_300kb(client):
    """HTML + CSS + JS + the images the page loads at 1x, fonts excluded."""
    total, parts = 0, {}
    for lang in LANGS:
        parts[f"html:{lang}"] = len(client.get(f"/?lang={lang}").content)
    heaviest = max(v for k, v in parts.items() if k.startswith("html:"))
    total += heaviest
    html = client.get("/?lang=el").text
    p = _parse(html)
    assets = [a["href"] for a in p.find("link", rel="stylesheet")] + [a["src"] for a, _ in p.scripts if a.get("src")]
    assets += [i["src"] for i in p.find("img")]
    for u in assets:
        n = len(client.get(u).content)
        parts[u] = n
        total += n
    assert total < 300_000, sorted(parts.items(), key=lambda kv: -kv[1])


# ---------------------------------------------------------------- content facts ---- #
def test_numbers_on_the_page_come_from_code(client):
    from adpilot import approvals, auth, entitlements as ent
    from adpilot.expand import locales
    from adpilot.publish.networks import NETWORKS

    html = client.get("/?lang=en").text
    text = _visible_text(html)
    w = ent.CREDIT_WEIGHTS["video"]
    assert f"motion graphic {w['motion']}, draft {w['draft']}, standard {w['standard']}" in text
    assert f"premium {w['premium']}, 4K {w['4k']} credits" in text
    live = sum(1 for _n, gated in landing.networks() if not gated)
    assert f"{live} networks" in text and live <= 1 + len(NETWORKS)
    assert f"{len(locales.LOCALES)} European markets" in text
    assert f"{len(locales.LANGUAGE_NAMES)} languages" in text
    assert f"grant {len(auth.PERMISSIONS)} permissions" in text or f"{len(auth.PERMISSIONS)} permissions" in text
    assert f"last {approvals.MIN_TTL_H} hour to {approvals.MAX_TTL_H // 24} days" in text
    assert "600,000 iterations" in text
    assert "Videos of 1 to 60 seconds" in text
    assert "Ireland, eu-west-1" in text and "Convex" in text


def test_network_list_matches_connectors_and_partner_gates(client, monkeypatch):
    from adpilot.publish.networks import NETWORKS

    monkeypatch.delenv("REDDIT_API_APPROVED", raising=False)
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", raising=False)
    nets = landing.networks()
    assert len(nets) == 1 + len(NETWORKS)
    assert {n for n, gated in nets if gated} == {"Reddit", "Snapchat"}
    # the number in the descriptions counts only what can be connected today
    assert landing.facts("en")["networks"] == len(nets) - 2
    html = landing.networks_block("de")
    assert html.count(landing.text("de", "partner_note")) == 2
    monkeypatch.setenv("REDDIT_API_APPROVED", "1")
    assert {n for n, gated in landing.networks() if gated} == {"Snapchat"}
    assert landing.facts("en")["networks"] == len(nets) - 1


@pytest.mark.parametrize("lang", LANGS)
def test_examples_are_fictitious_and_labelled(client, lang):
    html = client.get(f"/?lang={lang}").text
    assert landing.text(lang, "examples_label") in html
    domains = set(re.findall(r"\b([a-z0-9.-]+\.(?:com|net|org|eu|io|cy|ro|gr|fr|de))\b", _visible_text(html)))
    domains = {d for d in domains if not d.endswith("add-individual-solutions.com")}
    assert domains and all(d == "example.com" or d.endswith(".example.com") for d in domains), domains


BANNED = [r"\bSSO\b", r"~\s?90", r"\b90\s?s\b", r"\baudited\b", r"\bEU-based\b", r"\bunlimited\b",
          r"\bBenchmark", r"\bbest\b", r"\bfastest\b", r"#1\b", r"\bguarantee", r"\bcheapest\b"]


@pytest.mark.parametrize("lang", LANGS)
def test_no_unsubstantiated_claims(client, lang):
    text = _visible_text(client.get(f"/?lang={lang}").text)
    for pat in BANNED:
        assert not re.search(pat, text, flags=re.I), (lang, pat)
    for word in ("illimit", "unbegrenzt", "nelimitat", "απεριόριστ", "auditat", "geprüft"):
        assert word not in text.lower(), (lang, word)


def test_ai_transparency_is_accurate():
    for lang in LANGS:
        fx = landing.facts(lang)
        li1, li2, li3 = (landing.text(lang, k, fx) for k in ("ai_li1", "ai_li2", "ai_li3"))
        assert "IPTC" in li1 and "XMP" in li1
        assert all(n in li2 for n in ("TikTok", "YouTube", "Threads")) and "Instagram" not in li2
        assert "50" in li3                                                  # AI Act Art. 50(4)
    en = landing.text("en", "ai_li1")
    assert "video" not in en.lower()                                        # video files are not marked


def test_hosting_and_transfers_are_stated_accurately():
    for lang in LANGS:
        fx = landing.facts(lang)
        assert fx["host_provider"] == "Convex" and fx["host_region"] == "eu-west-1"
        assert "eu-west-1" in landing.text(lang, "t2_li2", fx)
    assert "United States" in landing.text("en", "t2_li3")


# ---------------------------------------------------------------- languages ---- #
SAME_AS_EN_OK = {"fmt_feed", "fmt_story", "ex1_name", "ex2_name", "ex3_name", "menu", "f7_h",
                 "cookie_ok", "cookie_more"}


def test_every_string_exists_in_every_language_with_the_same_placeholders():
    en = landing.STRINGS["en"]
    for lang in LANGS:
        s = landing.STRINGS[lang]
        assert set(s) == set(en), (lang, set(s) ^ set(en))
        for k in en:
            assert set(re.findall(r"\{(\w+)\}", s[k])) == set(re.findall(r"\{(\w+)\}", en[k])), (lang, k)
            assert s[k].strip(), (lang, k)
            if lang != "en" and s[k] == en[k]:
                assert k in SAME_AS_EN_OK, (lang, k, s[k])
        # every placeholder has a fact
        fx = landing.facts(lang)
        for k in s:
            landing.text(lang, k, fx)


def test_formal_register_in_german_greek_romanian_and_french():
    de = " ".join(landing.STRINGS["de"].values())
    assert re.search(r"\bSie\b", de) and not re.search(r"\b(du|dich|dein\w*|dir)\b", de, flags=re.I)
    el = " ".join(landing.STRINGS["el"].values())
    assert "σας" in el and not re.search(r"\bσου\b", el)
    ro = " ".join(landing.STRINGS["ro"].values())
    assert re.search(r"\b(dumneavoastră|vă|v-)", ro) and not re.search(r"\b(tu|ta|tău|tale)\b", ro)
    fr = " ".join(landing.STRINGS["fr"].values())
    # ("ton" is also the noun "tone": check the pronouns and possessives that are unambiguous)
    assert "vous" in fr and "votre" in fr and not re.search(r"\b(tu|toi|tes|ta)\b", fr)


@pytest.mark.parametrize("lang", ("ro", "el", "fr", "de"))
def test_studio_button_labels_match_the_studio(lang):
    """The hero names the studio's own buttons, in the visitor's language."""
    labels = {"ro": ("Creează campania", "Publică tot", "Anulează"),
              "el": ("Δημιουργία καμπάνιας", "Δημοσίευση όλων", "Αναίρεση"),
              "fr": ("Créer la campagne", "Tout publier", "Annuler"),
              "de": ("Kampagne erstellen", "Alle veröffentlichen", "Rückgängig")}[lang]
    page = landing.render(lang)
    studio = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    for label in labels:
        assert label in page and label in studio, label


def test_faq_covers_the_required_topics_and_links_withdrawal():
    assert landing.FAQ_KEYS == ("vat", "withdraw", "cancel", "credits", "byo", "export", "lang", "free")
    for lang in LANGS:
        html = landing.faq_block(lang, landing.facts(lang))
        assert f'href="/withdraw?lang={lang}"' in html
    fx = landing.facts("en")
    assert "14" in landing.text("en", "a_withdraw", fx)
    assert "paid plans" in landing.text("en", "a_byo", fx).lower()


def test_cookie_notice_lists_only_essential_storage():
    t = landing.text("en", "cookie_text")
    assert "No tracking" in t and "essential" in t
    for lang in LANGS:
        assert landing.text(lang, "cookie_text") != ""


def test_render_does_not_expand_tokens_inside_generated_blocks(monkeypatch):
    monkeypatch.setattr(landing, "networks_block", lambda lang: "{{title}}")
    out = landing.render("en", template="<!--L:networks--> {{title}}")
    assert out.startswith("{{title}} ") and out.endswith(landing.text("en", "title", landing.facts("en")))


@pytest.mark.parametrize("lang", LANGS)
def test_cancel_answer_names_the_studio_cancel_button(lang):
    """The FAQ points at the Billing "Cancel subscription" button by its studio label."""
    js = (ROOT / "adpilot" / "api" / "static" / "ext" / "40-billing.js").read_text(encoding="utf-8")
    labels = re.findall(r"'bill\.cancelSub':\s*'((?:[^'\\]|\\.)*)'", js)
    labels = [lab.replace("\\'", "'") for lab in labels]
    assert len(labels) == len(LANGS)
    label = dict(zip(("en", "ro", "el", "fr", "de"), labels))[lang]
    assert label in landing.STRINGS[lang]["a_cancel"]
    page = landing.render(lang)
    assert html_escape(label, quote=False) in page or html_escape(label) in page


def test_annual_save_badge_does_not_get_the_segment_button_style():
    """`.pr-seg span` also matched the nested .pr-save badge: a white boxed pill whose
    pale text on white failed WCAG 1.4.3 (1.4:1) when Annual was checked."""
    css = (STATIC / "landing.css").read_text(encoding="utf-8")
    assert ".pr-seg span{" not in css and ".pr-seg>span{" in css          # only the direct child is the button
    assert ".pr-seg input:checked+span{" in css                          # the adjacent sibling: the button
    rule = re.search(r"\.pr-save\{([^}]*)\}", css).group(1)
    assert "background:transparent" in rule
    # the badge sits inside the checked (dark --ink) button: its light text is on dark, never on white
    assert re.search(r"\.pr-seg input:checked\+span\{[^}]*background:var\(--ink\)", css)



@pytest.mark.parametrize("lang", LANGS)
def test_meta_descriptions_count_only_connectable_networks(client, lang, monkeypatch):
    monkeypatch.delenv("REDDIT_API_APPROVED", raising=False)
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", raising=False)
    from adpilot.publish.networks import NETWORKS

    html = client.get(f"/?lang={lang}").text
    desc = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
    live = 1 + len(NETWORKS) - 2
    word = {"en": "networks", "ro": "rețele", "el": "δίκτυα", "fr": "réseaux", "de": "Netzwerken"}[lang]
    assert f"{live} {word}" in desc and f"{1 + len(NETWORKS)} {word}" not in desc


@pytest.mark.parametrize("lang", LANGS)
def test_team_roles_are_the_invitable_ones(lang):
    """Only member and viewer can be invited (auth_lifecycle.INVITE_ROLES); one owner."""
    from adpilot.auth_lifecycle import INVITE_ROLES

    t = landing.text(lang, "f9_p", landing.facts(lang))
    for r in INVITE_ROLES:
        assert landing.ROLE_NAMES[lang][r] in t
    owner_as_invite = {"en": "as owner", "ro": "ca proprietar", "el": "ως κάτοχο", "fr": "comme propriétaire",
                       "de": "als Inhaber"}[lang]
    assert owner_as_invite not in t


@pytest.mark.parametrize("lang", LANGS)
def test_schedule_time_zone_is_the_brands_not_the_audiences(lang):
    t = landing.text(lang, "s3_text", landing.facts(lang)).lower()
    for wrong in ("audience", "publicului", "του κοινού", "votre audience", "publikums"):
        assert wrong not in t


@pytest.mark.parametrize("lang", LANGS)
def test_country_options_use_the_same_percent_format_as_the_status(lang):
    from decimal import Decimal

    html = ph.controls(lang, "CY", "incl", "month", ph.catalog())
    label = ph.pct_label(Decimal("19"), lang)
    assert f"({label})</option>" in html
    assert label in ph.t(lang, "incl", rate=ph.rate_label(Decimal("19"), lang), country="x").replace(" %", "\u00a0%")
