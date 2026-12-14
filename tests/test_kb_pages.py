"""The help center (/help) and the docs (/docs), both in five languages, state only what
the code does: plans from the billing catalog, networks from the connector registry,
permissions, statuses, API routes and MCP tools from the modules that enforce them,
and button names from the studio's own string tables."""
from __future__ import annotations

import asyncio
import copy
import inspect
import logging
import re
import shutil
import sys
from html import escape
from pathlib import Path

import pytest

from adpilot import auth, company, docs_page, help_center, kb, landing, public_site
from adpilot.help_center import de, el, en, fr, ro
from adpilot.payments import pricing_html

ROOT = Path(__file__).resolve().parent.parent
LANGS = company.LOCALES
sys.path.insert(0, str(ROOT / "tests"))
from test_i18n_register import INFORMAL  # noqa: E402

_INLINE_HANDLER = re.compile(r"\son[a-z]+\s*=|javascript:", re.IGNORECASE)


def _client():
    logging.disable(logging.CRITICAL)
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    return TestClient(app)


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _strings(obj, path=()):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, path + (k,))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            yield from _strings(v, path + (i,))


# --------------------------------------------------------------------------- #
# serving
# --------------------------------------------------------------------------- #
def test_help_is_served_in_every_language_with_hreflang_and_footer():
    c = _client()
    assert public_site.PAGES["/help"] == LANGS
    for lang in LANGS:
        r = c.get(f"/help?lang={lang}")
        assert r.status_code == 200
        assert r.headers["content-language"] == lang
        html = r.text
        assert f'<html lang="{lang}">' in html
        for code in LANGS:
            assert f'hreflang="{code}" href="' in html
        assert "ps-foot" in html and "<!--SITE_FOOTER-->" not in html     # the shared footer
        assert "<script" not in html.lower() and not _INLINE_HANDLER.search(html)
        assert "{{" not in html and "<!--H:" not in html
        assert "[[" not in html and "](/" not in html                     # all markup rendered
        assert re.search(r'<link rel="stylesheet" href="/static/kb\.css\?v=[0-9a-f]{16}">', html)
        assert escape(help_center.CONTENT[lang]["ui"]["title"]) in html


def test_docs_in_every_language_and_has_no_script():
    c = _client()
    for url, lang in [("/docs", "en")] + [(f"/docs?lang={code}", code) for code in LANGS]:
        r = c.get(url)
        assert r.status_code == 200 and r.headers["content-language"] == lang
        html = r.text
        assert f'<html lang="{lang}">' in html and "ps-foot" in html
        assert "<script" not in html.lower() and not _INLINE_HANDLER.search(html)
        assert "{{" not in html and "<!--D:" not in html
    assert c.get("/static/kb.css").status_code == 200


def test_sitemap_lists_help_and_docs_in_every_language():
    from adpilot.api import routes_seo

    xml = routes_seo.sitemap_xml("https://example.test")
    for lang in LANGS:
        assert f"<loc>https://example.test/help?lang={lang}</loc>" in xml
        assert f"<loc>https://example.test/docs?lang={lang}</loc>" in xml
        assert f'hreflang="{lang}" href="https://example.test/docs?lang={lang}"' in xml


# --------------------------------------------------------------------------- #
# facts come from the code
# --------------------------------------------------------------------------- #
def _patched_catalog(monkeypatch):
    real = pricing_html.catalog
    cat = copy.deepcopy(real())
    for p in cat["plans"]:
        if p["plan"] == "creator":
            p["credits"], p["publishes"] = 777, 66
    monkeypatch.setattr(pricing_html, "catalog", lambda *a, **k: cat)
    return cat


def test_plan_table_on_help_and_docs_is_the_catalog(monkeypatch):
    for lang in LANGS:
        table = pricing_html.compare_table(lang).replace('id="cmp-h"', 'id="kb-cmp-h"').replace(
            'aria-labelledby="cmp-h"', 'aria-labelledby="kb-cmp-h"')
        assert table in help_center.render(lang)
        assert pricing_html.weights_table(lang) in help_center.render(lang)
    assert pricing_html.weights_table("en") in docs_page.render()
    # change the catalog and the pages follow
    _patched_catalog(monkeypatch)
    assert ">777<" in help_center.render("de") and ">66<" in help_center.render("de")
    assert ">777<" in docs_page.render()


def test_free_and_trial_facts_follow_the_catalog():
    cat = pricing_html.catalog()
    free = next(p for p in cat["plans"] if p["plan"] == "free")
    txt = _text(help_center.render("en"))
    assert f"The Free plan includes {free['publishes']} publishes a month" in txt
    assert f"the {free['credits']} credits are given once" in txt
    if cat["trial_days"] and cat["trial_plans"]:
        assert f"{cat['trial_days']}-day trial" in txt


def test_network_list_is_the_registry_with_partner_approval():
    from adpilot.publish import base
    from adpilot.publish.networks import NETWORKS

    rows = kb.network_rows()
    assert [r["key"] for r in rows] == ["meta", *NETWORKS]
    for lang in LANGS:
        html = help_center.render(lang)
        note = escape(help_center.CONTENT[lang]["ui"]["partner_note"])
        for r in rows:
            assert f"<li>{r['name']}" in html
            gated = f"<li>{r['name']} <span class=\"kb-gate\">({note})</span></li>" in html
            assert gated == r["gated"], (lang, r["key"])
    docs = docs_page.render()
    for n in NETWORKS:
        c = base.get(n)
        assert c.display if hasattr(c, "display") else True
        for scope in c.scopes:
            assert scope in docs
        if c.approval_env:
            assert c.approval_env in docs
    assert {r["key"] for r in rows if r["approval_env"]} == {"reddit", "snapchat"}


def test_partner_note_disappears_once_the_network_is_approved(monkeypatch):
    monkeypatch.setenv("REDDIT_API_APPROVED", "1")
    rows = {r["key"]: r for r in kb.network_rows()}
    assert rows["reddit"]["gated"] is False
    assert "<li>Reddit</li>" in help_center.render("en")


def test_ai_label_networks_are_the_connectors_that_set_the_label():
    names = set()
    for f in (ROOT / "adpilot" / "publish" / "networks").glob("*.py"):
        if f.stem.startswith("_"):
            continue
        if "self.ai_generated(" in f.read_text(encoding="utf-8"):
            names.add(f.stem)
    assert names == set(kb.AI_LABEL_NETWORKS)
    for lang in LANGS:
        fx = landing.facts(lang)
        li2 = landing.text(lang, "ai_li2", fx)
        help_ai = _text(help_center.article("ai", lang, kb.facts(lang)))
        for n in kb.AI_LABEL_NETWORKS:
            assert kb.network_name(n) in li2 and kb.network_name(n) in help_ai


def test_permissions_statuses_and_roles_come_from_the_code():
    from adpilot.publish import scheduler

    assert set(docs_page.PERM_SCOPE) == set(auth.PERMISSIONS)
    assert set(docs_page.STATUS_NOTE) == set(scheduler.STATUSES)
    docs = docs_page.render()
    for p in auth.PERMISSIONS:
        assert f"<code>{p}</code>" in docs
    for s in scheduler.STATUSES:
        assert f"<code>{s}</code>" in docs
    for lang in LANGS:
        html = help_center.render(lang)
        for p in auth.PERMISSIONS:
            assert kb.label(lang, "perm." + p) in html
        for s in scheduler.STATUSES:
            assert kb.label(lang, "pub.status." + s) in html


def test_rest_routes_scopes_and_mcp_tools_match_the_code():
    from adpilot import apikeys
    from adpilot.api import routes_api

    routes = {(m, r.path) for r in routes_api.router.routes for m in getattr(r, "methods", ()) or ()
              if r.path.startswith("/api/v1/")}
    assert routes == {(m, p) for m, p, _ in docs_page.API_ROUTES}
    keys = {(m, r.path) for r in routes_api.router.routes for m in getattr(r, "methods", ()) or ()
            if r.path.startswith("/account/api-keys")}
    assert keys == set(docs_page.KEY_ROUTES)
    for _, _, fn in docs_page.API_ROUTES:
        assert docs_page.scope_of(fn) in apikeys.SCOPES, fn
    assert {docs_page.scope_of(fn) for _, _, fn in docs_page.API_ROUTES} == set(apikeys.SCOPES)
    pytest.importorskip("mcp")
    tools = asyncio.run(routes_api.mcp_server().list_tools())
    assert sorted(t.name for t in tools) == sorted(t for t, _ in docs_page.MCP_TOOLS)
    docs = docs_page.render()
    for m, p, fn in docs_page.API_ROUTES:
        assert f"<code>{m} {p}</code>" in docs
    for t, _ in docs_page.MCP_TOOLS:
        assert f"<code>{t}</code>" in docs
    assert f"{routes_api.KEY_RATE} requests per minute" in _text(docs)


def test_overage_text_follows_the_public_offer(monkeypatch):
    from adpilot import billing_overage

    monkeypatch.setattr(billing_overage, "public_offer", lambda: {
        "available": False, "credit_price_eur": None, "publish_price_eur": None,
        "cap_min_eur": 10, "cap_max_eur": 1000})
    off = _text(help_center.render("en"))
    assert "Overage is not offered at the moment" in off and "turns on Allow overage" not in off
    assert "Overage is not offered at the moment" in _text(docs_page.render())
    monkeypatch.setattr(billing_overage, "public_offer", lambda: {
        "available": True, "credit_price_eur": 0.2, "publish_price_eur": 0.3,
        "cap_min_eur": 10, "cap_max_eur": 1000})
    on = _text(help_center.render("en"))
    assert "Overage is not offered" not in on and "Allow overage" in on and "It is off until you turn it on" in on
    assert "Overage is offered" in _text(docs_page.render())
    for lang in LANGS:                                     # every language has both forms
        art = help_center.CONTENT[lang]["articles"]["overage"]
        assert art["intro_on"] and art["intro_off"] and art["steps_on"]


def test_security_and_account_facts():
    from adpilot import email_verify, mfa

    src = inspect.getsource(email_verify)
    assert "randbelow(1_000_000):06d" in src and kb.facts("en")["code_digits"] == 6
    fx = kb.facts("en")
    assert fx["mfa_digits"] == mfa.DIGITS and fx["recovery"] == mfa.RECOVERY_CODES
    txt = _text(help_center.render("en"))
    assert f"{fx['code_digits']}-digit code" in txt and f"valid for {fx['code_min']} minutes" in txt
    assert pricing_html.fmt_int(auth._PBKDF2_ITERS, "en") in txt


def test_storage_list_is_on_help_and_docs():
    from adpilot import legal_pages

    for lang in LANGS:
        assert legal_pages.storage_table(lang) in help_center.render(lang)
    assert legal_pages.storage_table("en") in docs_page.render()


# --------------------------------------------------------------------------- #
# no false claims
# --------------------------------------------------------------------------- #
def test_no_false_claims():
    pages = [_text(docs_page.render())] + [_text(help_center.render(lang)) for lang in LANGS]
    banned = ("Create a Meta app", "create a Meta app", "start as viewers", "New sign-ups start",
              "no spend cap", "never billed for overage", "unlimited")
    for t in pages:
        for b in banned:
            assert b not in t, b
    docs = pages[0]
    assert "only user who can open /admin" in docs
    assert "Every later sign-up creates a new, separate workspace with the new user as its owner" in docs
    assert "they never create a developer app" in docs
    en_help = pages[1]
    assert "Every new account gets its own private workspace on the Free plan, with you as its owner" in en_help


def test_studio_plan_note_is_accurate_about_overage():
    html = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    assert "never billed for overage" not in html
    assert "nie Zusatzkosten" not in html and "jamais facturé en plus" not in html
    # the dashboard shows the plan's display name (plan_name), never the raw id
    assert "${esc(planLabel(acct))}" in html and "acct.plan_name" in html
    assert "text-transform:capitalize\">${esc(((acct&&acct.plan)" not in html


# --------------------------------------------------------------------------- #
# the language modules and the markup
# --------------------------------------------------------------------------- #
def _shape(obj):
    if isinstance(obj, dict):
        return {k: _shape(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_shape(v) for v in obj]
    return type(obj).__name__


def test_every_language_has_the_same_structure_facts_labels_and_links():
    ref = dict(_strings(en.C))
    for mod in (ro, el, fr, de):
        assert _shape(mod.C) == _shape(en.C), mod.__name__
        for path, s in _strings(mod.C):
            e = ref[path]
            assert sorted(re.findall(r"\{(\w+)\}", s)) == sorted(re.findall(r"\{(\w+)\}", e)), (mod.__name__, path)
            assert sorted(kb.labels_used(s)) == sorted(kb.labels_used(e)), (mod.__name__, path)
            assert sorted(re.findall(r"\]\((/[^)]*)\)", s)) == sorted(re.findall(r"\]\((/[^)]*)\)", e)), path
    assert set(help_center.ARTICLES) == set(en.C["articles"])


def test_help_is_in_the_formal_register():
    for lang in ("el", "de", "fr"):
        for path, s in _strings(help_center.CONTENT[lang]):
            t = re.sub(r"\[\[[^\]]+\]\]", "X", s)
            for pat in INFORMAL[lang]:
                assert not re.search(pat, t), (lang, path, re.search(pat, t).group(0))
    informal_ro = r"(?<!\w)(?:tu|tău|ta|tale|poți|vrei|apasă|ești|ai uitat)(?!\w)"
    for path, s in _strings(help_center.CONTENT["ro"]):
        t = re.sub(r"\[\[[^\]]+\]\]", "X", s)
        assert not re.search(informal_ro, t), (path, s)


def test_labels_module_matches_the_studio_string_tables():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    sys.path.insert(0, str(ROOT / "scripts"))
    import sync_help_labels

    built = sync_help_labels.build()
    assert (ROOT / "adpilot" / "help_center" / "labels.py").read_text(encoding="utf-8") == built, \
        "run python scripts/sync_help_labels.py"


def test_every_quoted_label_exists_in_every_language():
    from adpilot.help_center.labels import LABELS

    used = set()
    for c in help_center.CONTENT.values():
        for _, s in _strings(c):
            used.update(kb.labels_used(s))
    for c in docs_page.CONTENT.values():
        for _, s in _strings(c):
            used.update(kb.labels_used(s))
    used.update(kb.labels_used(inspect.getsource(docs_page)))
    for lang in LANGS:
        assert used <= set(LABELS[lang]), (lang, used - set(LABELS[lang]))
    assert LABELS["de"]["qc.go"] in help_center.render("de")


def test_markup_escapes_text_and_only_links_site_paths():
    out = kb.render("<script>alert(1)</script> [[qc.go]] [x](https://evil.test) [y](javascript:alert(1)) "
                    "[ok](/privacy) {v}", "fr", {"v": "<b>"})
    assert "<script" not in out and "&lt;script&gt;" in out and "&lt;b&gt;" in out
    assert "https://evil.test" not in out.replace("[x](https://evil.test)", "")  # left as plain text
    assert 'href="https://' not in out and 'href="javascript' not in out
    assert '<a href="/privacy?lang=fr">ok</a>' in out
    assert f'<b class="kb-ui">{kb.label("fr", "qc.go")}</b>' in out
    with pytest.raises(KeyError):
        kb.label("en", "no.such.label")


def test_injected_text_is_escaped_on_the_page(monkeypatch):
    c = copy.deepcopy(en.C)
    c["articles"]["first"]["intro"] = 'Hi <img src=x onerror="alert(1)"> & "quotes"'
    c["ui"]["description"] = 'a "quoted" <description>'
    monkeypatch.setitem(help_center.CONTENT, "en", c)
    html = help_center.render("en")
    assert "<img src=x" not in html and "&lt;img src=x onerror=" in html
    assert 'content="a &quot;quoted&quot; &lt;description&gt;"' in html


def test_templates_load_local_fonts_and_have_no_inline_script():
    for name in ("help.html", "docs.html"):
        html = (ROOT / "adpilot" / "api" / name).read_text(encoding="utf-8")
        assert '<link rel="stylesheet" href="/static/fonts/fonts.css">' in html
        assert "<script" not in html.lower() and "fonts.googleapis" not in html
        assert "<!--SITE_FOOTER-->" in html


def test_css_is_the_machine_design_system_and_phone_safe():
    css = (ROOT / "adpilot" / "api" / "static" / "kb.css").read_text(encoding="utf-8")
    for token in ("var(--side)", "var(--accent)", "var(--ps-fd)", "var(--ps-fm)", "max-width:30rem"):
        assert token in css
    assert "#" not in re.sub(r"/\*.*?\*/", "", css, flags=re.S).replace("#fff", "")   # tokens, no stray hex


def test_billing_vat_note_matches_the_studio_default():
    """The studio's Billing view shows VAT-inclusive prices by default (40-billing.js),
    with the same business box as the pricing page; help and docs must say so."""
    js = Path("adpilot/api/static/ext/40-billing.js").read_text(encoding="utf-8")
    assert "var state = { interval: 'month', tax: 'incl' };" in js
    c = _client()
    for lang in LANGS:
        page = help_center.CONTENT[lang]
        note = " ".join(s for _p, s in _strings(page["articles"]["vat"]["notes"]))
        assert "{biz_toggle}" in note, lang
        t = _text(c.get(f"/help?lang={lang}").text)
        assert t.count(pricing_html.t(lang, "business")) >= 2, lang
    d = _text(c.get("/docs").text)
    assert "shows net prices" not in d and "prices including the VAT of the detected country by default" in d


def test_kb_call_to_action_uses_the_darker_accent():
    """White 12.8px bold text on --accent was 4.48:1 (WCAG 1.4.3 needs 4.5:1)."""
    css = Path("adpilot/api/static/kb.css").read_text(encoding="utf-8")
    rule = re.search(r"\.kb-nav a\.kb-cta\{([^}]*)\}", css).group(1)
    assert "background:var(--ps-accent2)" in rule and "var(--accent)" not in rule


def test_docs_code_sample_and_tables_are_keyboard_scrollable():
    html = _client().get("/docs").text
    assert '<pre tabindex="0"><code>curl' in html
    assert "<pre>" not in html
    for w in re.findall(r'<div class="(?:kb-tw|ps-tablewrap)"[^>]*>', html):
        assert 'tabindex="0"' in w and 'role="region"' in w


def test_docs_language_switcher_links_the_docs_in_every_language():
    """/docs exists in all five languages: its footer's links stay on /docs."""
    html = _client().get("/docs?lang=fr").text
    foot = html.split('class="ps-langs"', 1)[1].split("</nav>", 1)[0]
    for code in LANGS:
        assert f'href="/docs?lang={code}" hreflang="{code}" lang="{code}"' in foot
    assert 'href="/help?lang=' not in foot


def test_english_only_page_switcher_leads_to_the_localized_guide(monkeypatch):
    """A page written only in English (here /docs patched back to English) sends its
    RO/EL/FR/DE footer links to the localized counterpart (/help) instead of serving
    English under a hreflang hint that says otherwise."""
    monkeypatch.setitem(public_site.PAGES, "/docs", ("en",))
    html = _client().get("/docs").text
    foot = html.split('class="ps-langs"', 1)[1].split("</nav>", 1)[0]
    for code in ("ro", "el", "fr", "de"):
        assert f'href="/help?lang={code}" hreflang="{code}" lang="{code}"' in foot
        assert f'href="/docs?lang={code}"' not in foot
    assert 'href="/docs?lang=en" hreflang="en" lang="en"' in foot
    # a fully localized page keeps its own links
    help_foot = _client().get("/help?lang=de").text.split('class="ps-langs"', 1)[1].split("</nav>", 1)[0]
    assert 'href="/help?lang=el" hreflang="el" lang="el"' in help_foot
