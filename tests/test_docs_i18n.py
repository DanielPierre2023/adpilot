"""/docs in five languages (adpilot/docs_page/): every language module has exactly the
keys of en.C, every page renders completely (no leftover tokens, markers, facts or label
keys), the facts and code on the page are the same in every language, the language
switcher and <html lang> are right, and the help illustrations with text have a
per-language copy once a language is translated.

Translation coverage and the per-language pictures are enforced for the languages in
``docs_page.TRANSLATED`` (all five)."""
from __future__ import annotations

import copy
import json
import logging
import re
import shutil
import subprocess
from html import unescape
from pathlib import Path

import pytest

from adpilot import auth, company, docs_page, kb, public_site
from adpilot.docs_page import de, el, en, fr, ro
from adpilot.payments import pricing_html

ROOT = Path(__file__).resolve().parent.parent
LANGS = company.LOCALES
MODULES = {"ro": ro, "el": el, "fr": fr, "de": de}
HELP_JS = ROOT / "adpilot" / "api" / "static" / "ext" / "95-help.js"
HELP_DIR = ROOT / "adpilot" / "api" / "static" / "help"
FAKE_DOM = ROOT / "tests" / "studio_fake_dom.js"
_INLINE_HANDLER = re.compile(r"\son[a-z]+\s*=|javascript:", re.IGNORECASE)


def _client():
    logging.disable(logging.CRITICAL)
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    return TestClient(app)


def _strings(obj, path=()):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, path + (k,))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            yield from _strings(v, path + (i,))


def _shape(obj):
    if isinstance(obj, dict):
        return {k: _shape(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_shape(v) for v in obj]
    return type(obj).__name__


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


def _without_code(html: str) -> str:
    return re.sub(r"<(code|pre)\b[^>]*>.*?</\1>", " ", html, flags=re.S)


@pytest.fixture(scope="module")
def pages() -> dict:
    return {lang: docs_page.render(lang) for lang in LANGS}


# --------------------------------------------------------------------------- #
# the language modules
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lang", sorted(MODULES))
def test_every_language_module_has_exactly_the_keys_of_english(lang):
    mod = MODULES[lang]
    assert _shape(mod.C) == _shape(en.C), lang                 # same keys, same list lengths, all strings
    assert docs_page.CONTENT[lang] is mod.C
    assert (mod.__doc__ or "").strip(), lang


@pytest.mark.parametrize("lang", sorted(MODULES))
def test_every_string_keeps_its_facts_labels_and_links(lang):
    ref = dict(_strings(en.C))
    for path, s in _strings(MODULES[lang].C):
        e = ref[path]
        assert sorted(re.findall(r"\{(\w+)\}", s)) == sorted(re.findall(r"\{(\w+)\}", e)), (lang, path)
        assert sorted(kb.labels_used(s)) == sorted(kb.labels_used(e)), (lang, path)
        assert sorted(re.findall(r"\]\((/[^)]*)\)", s)) == sorted(re.findall(r"\]\((/[^)]*)\)", e)), (lang, path)


def test_keyed_texts_cover_the_code():
    from adpilot.publish import scheduler

    assert set(en.C["perms"]) == set(auth.PERMISSIONS)
    assert set(en.C["statuses"]) == set(scheduler.STATUSES)
    assert set(en.C["api"]) == {fn for *_, fn in docs_page.API_ROUTES} | {fn for _, fn in docs_page.MCP_TOOLS}
    assert set(en.C["keys"]) == {m for m, _ in docs_page.KEY_ROUTES}
    assert set(en.C["roles"]) == set(docs_page.ROLE_KEYS) and set(docs_page.ROLE_KEYS) <= set(auth.ROLES)
    assert set(en.C["sections"]) == set(docs_page.SECTION_IDS)
    rows = kb.network_rows()
    assert {r["key"]: r["target"] for r in rows} == en.C["targets"]       # English is the connector's wording
    assert {f for _, f in kb.FORMATS} == set(en.C["formats"])
    # the public names other code and tests use are the English wording
    assert docs_page.PERM_SCOPE is en.C["perms"] and docs_page.STATUS_NOTE is en.C["statuses"]
    assert docs_page.API_PURPOSE is en.C["api"]
    assert [s for s, _, _ in docs_page.SECTIONS] == list(docs_page.SECTION_IDS)


def _is_prose(s: str) -> bool:
    words = re.sub(r"\[\[[^\]]+\]\]|\{\w+\}|\([^)]*\)", " ", s).split()
    return len([w for w in words if re.search(r"[^\W\d_]{2,}", w)]) >= 3


@pytest.mark.parametrize("lang", sorted(MODULES))
def test_translated_modules_really_are_translated(lang):
    if lang not in docs_page.TRANSLATED:
        pytest.skip(f"{lang}: not translated yet (docs_page.TRANSLATED)")
    ref = dict(_strings(en.C))
    prose = [(p, s) for p, s in _strings(MODULES[lang].C) if _is_prose(ref[p])]
    same = [p for p, s in prose if s.strip() == ref[p].strip()]
    assert len(prose) > 80
    assert len(same) <= 0.10 * len(prose), (lang, len(same), same[:10])


def test_translated_is_a_subset_of_the_languages():
    assert "en" in docs_page.TRANSLATED and set(docs_page.TRANSLATED) <= set(LANGS)


def test_every_language_is_translated_and_served():
    assert tuple(docs_page.TRANSLATED) == tuple(LANGS)
    assert tuple(public_site.PAGES["/docs"]) == tuple(LANGS)


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lang", LANGS)
def test_every_language_renders_completely(pages, lang):
    html = pages[lang]
    assert html.startswith("<!doctype html>")
    assert f'<html lang="{lang}">' in html
    assert "{{" not in html and "}}" not in html and "<!--D:" not in html
    assert "[[" not in html and "](/" not in html                        # labels and links rendered
    leftover = re.findall(r"\{[A-Za-z_]\w*\}", _without_code(html))
    assert not leftover, (lang, leftover)
    assert "<script" not in html.lower() and not _INLINE_HANDLER.search(html)
    for sid in docs_page.SECTION_IDS:
        assert f'<section class="kb-art" id="{sid}"' in html and f'href="#{sid}"' in html
    # the switcher: every language, the current one marked
    assert kb.lang_nav("/docs", lang) in html
    assert f'href="/docs?lang={lang}" hreflang="{lang}" lang="{lang}"' in html
    assert re.search(rf'hreflang="{lang}" lang="{lang}" title="[^"]+" aria-current="true"', html)
    assert html.count('aria-current="true"') == 1
    assert f'<a href="/help?lang={lang}">' in html                        # chrome links keep the language


@pytest.mark.parametrize("lang", LANGS)
def test_labels_are_in_the_page_language(pages, lang):
    html = pages[lang]
    for key in ("qc.go", "perm.members.manage", "bill.nav", "role.owner", "pub.status.posted"):
        assert escape_once(kb.label(lang, key)) in html, (lang, key)


def escape_once(s: str) -> str:
    from html import escape

    return escape(s, quote=False)


def test_facts_and_code_are_the_same_in_every_language(pages):
    def code(html):
        return sorted(re.findall(r"<code>(.*?)</code>", html))

    def hrefs(html):
        return sorted(re.sub(r"\?lang=[a-z]{2}", "", h) for h in re.findall(r'href="([^"]+)"', html))

    ref_code, ref_links = code(pages["en"]), hrefs(pages["en"])
    for m, p, _ in docs_page.API_ROUTES:
        assert f"{m} {p}" in ref_code
    for lang in LANGS:
        html = pages[lang]
        assert code(html) == ref_code, lang                        # routes, scopes, tools, permissions, env
        assert hrefs(html) == ref_links, lang
        assert html.count("<tr>") == pages["en"].count("<tr>"), lang
        # the plan numbers are the catalog's, in that language's number format
        table = pricing_html.compare_table(lang).replace('id="cmp-h"', 'id="kb-cmp-h"').replace(
            'aria-labelledby="cmp-h"', 'aria-labelledby="kb-cmp-h"')
        assert table in html and pricing_html.weights_table(lang) in html, lang
        fx = kb.facts(lang)
        txt = _text(html)
        for name in ("invite_days", "reset_min", "code_min", "max_keys", "api_rate", "retries", "session_days"):
            assert str(fx[name]) in txt, (lang, name)


def test_a_missing_key_falls_back_to_english(monkeypatch):
    c = copy.deepcopy(ro.C)
    c["sections"]["ads"]["p"] = []
    del c["ui"]["top"]
    c["sections"]["security"]["li"] = c["sections"]["security"]["li"][:2]      # wrong length: whole list
    c["sections"]["ads"]["title"] = "Reclame plătite"
    monkeypatch.setitem(docs_page.CONTENT, "ro", c)
    html = docs_page.render("ro")
    txt = _text(html)
    assert "Reclame plătite" in txt and "Paid campaigns can be launched on" in txt
    assert en.C["ui"]["top"] in txt
    assert _text(kb.render(en.C["sections"]["security"]["li"][5], "ro", kb.facts("ro"))).strip() in txt


def test_injected_text_is_escaped(monkeypatch):
    c = copy.deepcopy(fr.C)
    c["sections"]["overview"]["p"][0] = 'Hi <img src=x onerror="alert(1)"> & "q"'
    c["ui"]["description"] = 'a "quoted" <description>'
    c["perms"]["tokens.add"] = "<b>bold</b>"
    c["tables"]["roles"]["caption"] = '"><script>x</script>'
    monkeypatch.setitem(docs_page.CONTENT, "fr", c)
    html = docs_page.render("fr")
    assert "<img src=x" not in html and "&lt;img src=x onerror=" in html
    assert 'content="a &quot;quoted&quot; &lt;description&gt;"' in html
    assert "<b>bold</b>" not in html and "&lt;b&gt;bold&lt;/b&gt;" in html
    assert "<script>" not in html


def test_unknown_language_is_english():
    assert docs_page.render("xx") == docs_page.render("en")


# --------------------------------------------------------------------------- #
# serving
# --------------------------------------------------------------------------- #
def test_docs_follow_public_site_pages(monkeypatch):
    c = _client()
    assert public_site.PAGES["/docs"] == LANGS                # every language is served as written
    monkeypatch.setitem(public_site.PAGES, "/docs", ("en",))  # a language not listed gets English
    r = c.get("/docs?lang=ro")
    assert r.status_code == 200 and r.headers["content-language"] == "en"
    assert '<html lang="en">' in r.text and 'aria-current="true">EN</a>' in r.text
    monkeypatch.setitem(public_site.PAGES, "/docs", LANGS)
    for lang in LANGS:
        r = c.get(f"/docs?lang={lang}")
        assert r.status_code == 200 and r.headers["content-language"] == lang
        assert f'<html lang="{lang}">' in r.text
        assert f'aria-current="true">{lang.upper()}</a>' in r.text
        assert "ps-foot" in r.text and "<script" not in r.text.lower()
        for code in LANGS:
            assert f'<link rel="alternate" hreflang="{code}"' in r.text
    r = c.get("/docs", headers={"accept-language": "de-DE,de;q=0.9"})
    assert r.headers["content-language"] == "de" and '<html lang="de">' in r.text


# --------------------------------------------------------------------------- #
# help illustrations per language
# --------------------------------------------------------------------------- #
def _localized_pictures() -> list[str]:
    src = HELP_JS.read_text(encoding="utf-8")
    m = re.search(r"var PIC_LOCALIZED = \{([^}]*)\}", src)
    assert m, "PIC_LOCALIZED not found in 95-help.js"
    names = re.findall(r"'([a-z0-9-]+\.(?:svg|png))'\s*:\s*1", m.group(1))
    langs = re.findall(r"([a-z]{2})\s*:\s*1", re.search(r"var PIC_LANGS = \{([^}]*)\}", src).group(1))
    assert sorted(langs) == sorted(MODULES)
    return names


def test_localized_picture_list():
    names = _localized_pictures()
    assert names == ["fb-1-settings.png", "fb-2-login.svg", "fb-3-choose.svg", "fb-4-connected.svg", "ig-link.svg"]
    for lang in MODULES:
        assert (HELP_DIR / lang).is_dir(), lang


@pytest.mark.parametrize("lang", LANGS)
def test_localized_pictures_exist_for_translated_languages(lang):
    if lang not in docs_page.TRANSLATED:
        pytest.skip(f"{lang}: not translated yet (docs_page.TRANSLATED)")
    folder = HELP_DIR if lang == "en" else HELP_DIR / lang
    for n in _localized_pictures():
        assert (folder / n).is_file(), (lang, n)
        if n.endswith(".png"):                                    # same framing as the English screenshot
            assert _png_size(folder / n) == _png_size(HELP_DIR / n), (lang, n)


def _png_size(p: Path) -> tuple[int, int]:
    b = p.read_bytes()[:24]
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")


def test_localized_pictures_are_served_and_traversal_is_refused():
    from adpilot.api.routes_static import resolve_static

    c = _client()
    for lang in MODULES:
        for n in _localized_pictures():
            p = HELP_DIR / lang / n
            r = c.get(f"/static/help/{lang}/{n}")
            assert r.status_code == (200 if p.is_file() else 404), (lang, n)
            if p.is_file():
                assert r.headers["content-type"].startswith("image/svg+xml" if n.endswith(".svg") else "image/png")
                assert r.headers.get("x-content-type-options") == "nosniff"
        assert c.get(f"/static/help/{lang}/.gitkeep").status_code == 404
    for bad in ("help/de/../fb-1-settings.png", "help/../../app.py", "help/de/%2e%2e/x.png", "help//de/x.png",
                "help\\de\\fb-1-settings.png", "/etc/passwd"):
        assert resolve_static(bad) is None, bad


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

_HEAD = r"""
const {makeDom} = require(FAKE);
const document = makeDom(); global.document = document;
const rec = {err: null};
global.console = {error: (...a) => { rec.err = a.map(String).join(' '); }, log() {}};
const dict = {};
global.window = {AdPilot: {
  i18n: {add: (l, d) => { if (l === 'en') Object.assign(dict, d); }, locale: () => LOCALE},
  t: (k) => dict[k] || k, toast() {}, safeUrl: (u) => (/^\/static\/help\/[a-z0-9\/.-]+$/.test(u) ? u : ''),
  api: async (path) => (path === '/auth/me' ? {id: 'u0', role: 'owner', platformAdmin: true} : {}),
  registerView: (v) => { rec.render = v.render; return true; },
}};
"""
_TAIL = r"""
(async () => {
  const host = document.createElement('div');
  await rec.render(host);
  const imgs = host.querySelectorAll('img').map(i => i.src);
  process.stdout.write(JSON.stringify({err: rec.err, imgs}));
})();
"""


def _pics(tmp_path, locale) -> dict:
    f = tmp_path / "pics.js"
    f.write_text(_HEAD.replace("FAKE", json.dumps(str(FAKE_DOM))).replace("LOCALE", json.dumps(locale))
                 + HELP_JS.read_text(encoding="utf-8") + _TAIL)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize("locale", ["de", "ro", "el", "fr"])
def test_help_view_loads_the_localized_pictures(tmp_path, locale):
    r = _pics(tmp_path, locale)
    assert r["err"] is None
    localized = set(_localized_pictures())
    for src in r["imgs"]:
        name = src.rsplit("/", 1)[1]
        want = f"/static/help/{locale}/{name}" if name in localized else f"/static/help/{name}"
        assert src == want, (locale, src)
    assert f"/static/help/{locale}/fb-1-settings.png" in r["imgs"]
    assert "/static/help/op-cloudflare.svg" in r["imgs"]                # operator pictures stay English


@needs_node
@pytest.mark.parametrize("locale", ["en", "xx", None])
def test_help_view_uses_the_english_pictures_otherwise(tmp_path, locale):
    r = _pics(tmp_path, locale)
    assert r["err"] is None and r["imgs"]
    assert all(re.fullmatch(r"/static/help/[a-z0-9-]+\.(svg|png)", s) for s in r["imgs"]), r["imgs"]
