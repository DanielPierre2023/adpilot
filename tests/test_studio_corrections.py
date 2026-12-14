"""Studio corrections: the Dashboard plan tile shows the plan's name, the first-run
checklist counts any connected network, each network appears once in Settings, the
studio links the legal pages in the UI language, the brand kit carries the opt-in
AI label, and the ZIP download says machine-readably what is AI-generated."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
PUBLISH = ROOT / "adpilot" / "api" / "static" / "ext" / "40-publish.js"
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _html(), re.S))


def _pick(name: str) -> str:
    lines = _script().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith(f"function {name}("))
    if lines[i].count("{") == lines[i].count("}"):
        return lines[i]
    j = next(n for n in range(i + 1, len(lines)) if lines[n] == "}")
    return "\n".join(lines[i:j + 1])


def _const(name: str) -> str:
    return next(ln for ln in _script().split("\n") if ln.startswith(f"const {name}="))


def _node(js: str):
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_dashboard_plan_tile_shows_the_display_name_not_the_raw_id():
    js = "const t=k=>({'dash.planFree':'Gratuit'})[k]||k;\n" + _pick("planLabel") + """
console.log(JSON.stringify([planLabel({plan:'agency_pro',plan_name:'Agency Pro'}), planLabel({plan:'free',plan_name:'Free'}),
  planLabel({plan:'trial'}), planLabel({plan:'business_x'}), planLabel(null)]));"""
    assert _node(js) == ["Agency Pro", "Gratuit", "Gratuit", "business x", "—"]


@needs_node
def test_first_run_checklist_counts_any_connected_network():
    """Regression: step 3 read GET /connections, which knows only five networks, so a
    Pinterest-, YouTube- or Reddit-only workspace never ticked it."""
    js = _pick("anyConnected") + """
console.log(JSON.stringify([anyConnected({connections:[{platform:'pinterest',connected:true}]}),
  anyConnected({connections:[{platform:'reddit',connected:false}]}), anyConnected({}), anyConnected(null)]));"""
    assert _node(js) == [True, False, False, False]
    # fetched with the other dashboard cards (in parallel), read by the checklist
    assert "api('/publish/connections','GET',undefined,{quiet:true}).then(anyConnected" in _script()


def test_each_network_appears_once_in_settings():
    html = _html()
    assert 'id="legacyConn"' not in html and "loadConnections" not in html and "connBody" not in html
    assert "data-act=\"fbConnect\"" not in html
    src = PUBLISH.read_text(encoding="utf-8")
    # the advanced token form moved into "Publishing connections"; the endpoints it uses stay
    assert "function tokenForm(host)" in src and "'/connections/' + encodeURIComponent(d[0])" in src
    from adpilot.api.app import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert {"/connections/{platform}", "/connections/facebook/oauth/start", "/connections/facebook/callback"} <= paths
    # the return from the older Facebook login still ends in a toast
    assert "new URLSearchParams(location.search).get('fb')" in _script()


@needs_node
def test_legal_links_follow_the_ui_language():
    js = "let LOCALE='de';\n" + _const("LEGAL_PATHS") + "\n" + _pick("legalHref") + """
const a=[legalHref('terms'),legalHref('privacy'),legalHref('legal')]; LOCALE='xx'; a.push(legalHref('terms'), legalHref('nope'));
console.log(JSON.stringify(a));"""
    assert _node(js) == ["/terms?lang=de", "/privacy?lang=de", "/legal?lang=de", "/terms", "/legal"]
    html = _html()
    for path, key in (("/terms", "legal.terms"), ("/privacy", "legal.privacy"), ("/legal", "legal.notice")):
        # once in the account menu (avatar, every width) and once in the More sheet (phones)
        assert html.count(f'<a href="{path}" data-legal=') == 2
        assert html.count(f'data-i18n="{key}"') == 2
    assert ".acct .legalrow" in html or ".legalrow{" in html
    acct = html[html.index('id="acctMenu"'):]
    acct = acct[:acct.index('<div class="main">')]
    assert acct.count('data-legal=') == 3 and 'class="legalrow"' in acct and 'rel="noopener"' in html


def test_brand_kit_has_the_opt_in_ai_label_and_saves_it():
    s = _script()
    assert 'id="k_ailabel"${b.ai_label?\' checked\':\'\'}' in s
    assert "ai_label:!!($('k_ailabel')&&$('k_ailabel').checked),ai_label_text:g('k_ailabelText').slice(0,60)" in s
    assert "esc(t('kit.aiLabelHint'))" in s


@needs_node
def test_zip_download_marks_what_is_ai_generated():
    js = _const("ZIP_AI_NOTE") + "\n" + _pick("zipProvenance") + """
const rec={ai_generated:true,digitalSourceType:'compositeSynthetic',text:{ai_generated:false},media:{ai_generated:true}};
console.log(JSON.stringify([zipProvenance({provenance:rec}), zipProvenance({source:'llm',image_source:'branded'}),
  zipProvenance({source:'offline',image_source:'openai'}), zipProvenance({source:'offline',image_source:'upload'}), ZIP_AI_NOTE]));"""
    a, b, c, d, note = _node(js)
    assert a == {"copy": "no", "image": "yes", "dst": "compositeSynthetic", "record": {
        "ai_generated": True, "digitalSourceType": "compositeSynthetic", "text": {"ai_generated": False},
        "media": {"ai_generated": True}}}
    assert (b["copy"], b["image"], b["dst"]) == ("yes", "no", "trainedAlgorithmicMedia")
    assert (c["copy"], c["image"], c["dst"]) == ("no", "yes", "compositeSynthetic")
    assert (d["copy"], d["image"], d["dst"]) == ("no", "no", "") and d["record"]["ai_generated"] is False
    assert "AI-generated content" in note and "digitalsourcetype" in note
    s = _script()
    assert "'ai_generated_copy','ai_generated_image','digital_source_type'" in s
    assert "name:'provenance.json'" in s


def _css_rule(css: str, selector: str) -> str:
    m = re.search(r"(?:^|[}\s])" + re.escape(selector) + r"\{([^}]*)\}", css)
    return m.group(1) if m else ""


def test_scrolling_tables_do_not_widen_the_phone_layout():
    """Regression (browser end-to-end pass, 390 px phone emulation): the team table in
    Settings scrolls inside ``.tablewrap`` (overflow-x:auto), but its "Remove" column
    header is ``.sr-only`` (position:absolute). The wrapper was not positioned, so that
    absolutely positioned text escaped the scroller's clip, sat at the table's far right
    (~1100 px) and widened the page: a phone zoomed the whole Settings view out to a
    third. The scroller must be the containing block of what it scrolls."""
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", _html(), re.S))
    assert "position:absolute" in _css_rule(css, ".sr-only")
    wrap = _css_rule(css, ".tablewrap")
    assert "overflow-x:auto" in wrap and "position:relative" in wrap
    # every table rendered with screen-reader-only text sits in such a wrapper
    for m in re.finditer(r'<table class="memtab"', _html()):
        before = _html()[max(0, m.start() - 40):m.start()]
        assert 'class="tablewrap"' in before, before


def test_first_run_checklist_makes_no_unverifiable_claim():
    """The checklist said "Most people finish in under five minutes" (and the same in
    every language): a statistic nothing in AdPilot measures. Product text states
    facts only (Unfair Commercial Practices Directive 2005/29/EC, Art. 6)."""
    html = _html()
    for phrase in ("Most people finish", "under five minutes", "Majoritatea termină", "πέντε λεπτά",
                   "La plupart des gens", "fünf Minuten"):
        assert phrase not in html, phrase
    for lang_text in ("Four steps to your first published ads.", "Patru pași până la primele reclame publicate.",
                      "Τέσσερα βήματα μέχρι τις πρώτες δημοσιευμένες διαφημίσεις σας.",
                      "Quatre étapes jusqu’à vos premières annonces publiées.",
                      "Vier Schritte bis zu Ihren ersten veröffentlichten Anzeigen."):
        assert f"'ob.sub':'{lang_text}'" in html, lang_text
