"""Studio UI (studio.html) structure checks: the five locale tables stay in sync,
every t()/tn() key the page uses exists, no inline event handlers, every dialog has
dialog semantics, the editor's font stacks cannot break out of a style attribute,
and the small pure helpers behave (run in node)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

STUDIO = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "studio.html"
LOCALES = ("en", "ro", "el", "fr", "de")
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _html(), re.S))


def _i18n_source() -> str:
    s = _script()
    start = s.index("const I18N={")
    end = s.index("\n};\n", start) + 3
    return s[start:end]


def _run_node(js: str) -> str:
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return out.stdout


@needs_node
def test_locale_tables_have_identical_keys_and_placeholders():
    js = _i18n_source() + r"""
const base = k => k.replace(/\.(one|few|other)$/, '');
const ph = s => (String(s).match(/\{\w+\}/g) || []).sort().join(',');
const res = {};
for (const L of Object.keys(I18N)) {
  const en = new Set(Object.keys(I18N.en).map(base)), ks = new Set(Object.keys(I18N[L]).map(base));
  res[L] = {
    missing: [...en].filter(k => !ks.has(k)),
    extra: [...ks].filter(k => !en.has(k)),
    noOther: Object.keys(I18N[L]).filter(k => /\.(one|few)$/.test(k) && !I18N[L][k.replace(/\.(one|few)$/, '.other')]),
    placeholders: Object.keys(I18N[L]).filter(k => I18N.en[k] !== undefined && ph(I18N.en[k]) !== ph(I18N[L][k])),
    empty: Object.keys(I18N[L]).filter(k => !String(I18N[L][k]).trim()),
  };
}
console.log(JSON.stringify(res));
"""
    res = json.loads(_run_node(js))
    assert sorted(res) == sorted(LOCALES)
    for loc, r in res.items():
        assert r == {"missing": [], "extra": [], "noOther": [], "placeholders": [], "empty": []}, loc


@needs_node
def test_every_static_key_used_by_the_page_exists_in_english():
    src = _html()
    keys = set(re.findall(r"""\bt\(\s*'([a-z][A-Za-z0-9_]*\.[A-Za-z0-9_.]+)'\s*[,)]""", src))
    keys |= set(re.findall(r'data-i18n(?:-ph|-aria|-title)?="([A-Za-z0-9_.]+)"', src))
    plural = set(re.findall(r"""\btn\(\s*'([a-z][A-Za-z0-9_]*\.[A-Za-z0-9_.]+)'""", src))
    js = _i18n_source() + "\nconsole.log(JSON.stringify(Object.keys(I18N.en)));"
    en = set(json.loads(_run_node(js)))
    assert len(keys) > 300
    assert sorted(k for k in keys if k not in en) == []
    assert sorted(k for k in plural if f"{k}.one" not in en or f"{k}.other" not in en) == []


def test_no_inline_event_handlers_or_eval():
    html = _html()
    assert re.findall(r"<[^>]+\son[a-z]+\s*=", html) == []
    assert re.findall(r"\bon[a-z]+=\\?[\"']", _script()) == []
    assert "eval(" not in _script() and "new Function(" not in _script()


def test_dialogs_have_dialog_semantics_and_a_name():
    html = _html()
    dialogs = re.findall(r'<div[^>]*role="(?:alert)?dialog"[^>]*>', html)
    assert len(dialogs) >= 7
    for tag in dialogs:
        # the account menu is the one non-modal popover (Esc / outside click close it)
        if 'id="acctMenu"' in tag:
            assert 'aria-modal="false"' in tag, tag
        else:
            assert 'aria-modal="true"' in tag, tag
        assert "aria-labelledby=" in tag or "aria-label=" in tag, tag
    for live in ('id="toasts"', 'id="liveStatus"', 'id="liveAlert"'):
        assert live in html


def test_editor_font_stacks_cannot_break_out_of_a_style_attribute():
    m = re.search(r"const ED_FONTS=\{(.*?)\};", _script())
    assert m and '\\"' not in m.group(1)
    for value in re.findall(r':"([^"]*)"', m.group(1)):
        assert '"' not in value and "<" not in value


def test_editor_fonts_match_the_renderer():
    html = _html()
    from adpilot.creative_doc import _FONT_FILES

    for name in set(_FONT_FILES.values()):
        assert f"url(/studio/fonts/{name})" in html


@needs_node
def test_date_and_plural_helpers():
    lines = _script().split("\n")

    def pick(name):
        i = next(n for n, ln in enumerate(lines) if ln.startswith(f"function {name}("))
        if lines[i].count("{") == lines[i].count("}"):
            return lines[i]
        j = next(n for n in range(i + 1, len(lines)) if lines[n] == "}")
        return "\n".join(lines[i:j + 1])

    js = "let LOCALE='en';\n" + _i18n_source() + "\n" + "\n".join(
        pick(n) for n in ("toDate", "fmtDate", "t", "tn", "tk", "fmtNum")) + r"""
const out = {
  secs: toDate(1765454400).getUTCFullYear(),
  ms: toDate(1765454400000).getUTCFullYear(),
  iso: toDate('2026-12-11T10:00:00Z').getUTCFullYear(),
  bad: fmtDate('nope'),
  one: tn('cost.credits', 1), many: tn('cost.credits', 3),
  vars: t('run.progress', {done: 2, total: 5}),
  known: tk('angle.', 'proof'), unknown: tk('angle.', 'zzz'),
};
LOCALE = 'ro'; out.ro_few = tn('cost.credits', 3); out.ro_other = tn('cost.credits', 25);
console.log(JSON.stringify(out));
"""
    o = json.loads(_run_node(js))
    assert o["secs"] == o["ms"] == 2025 and o["iso"] == 2026
    assert o["bad"] == ""
    assert o["one"] == "1 credit" and o["many"] == "3 credits"
    assert o["vars"].startswith("2 of 5")
    assert o["known"] == "Proof" and o["unknown"] == "zzz"
    assert o["ro_few"] == "3 credite" and o["ro_other"] == "25 de credite"   # Romanian plural classes


def _pick(name):
    lines = _script().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith(f"function {name}(") or ln.startswith(f"async function {name}("))
    if lines[i].count("{") == lines[i].count("}"):
        return lines[i]
    j = next(n for n in range(i + 1, len(lines)) if lines[n] == "}")
    return "\n".join(lines[i:j + 1])


@needs_node
def test_copy_csv_cells_cannot_start_a_spreadsheet_formula():
    js = _pick("csvCell") + r"""
console.log(JSON.stringify(['=HYPERLINK("x")', '+1+1', '-2+3', '@SUM(A1)', '\tx', 'Plain, text', '-5', '+40.5', 'Buy now'].map(csvCell)));
"""
    out = json.loads(_run_node(js))
    assert out[0] == "\"'=HYPERLINK(\"\"x\"\")\""
    assert out[1:5] == ["'+1+1", "'-2+3", "'@SUM(A1)", "'\tx"]
    assert out[5] == '"Plain, text"'
    assert out[6:] == ["-5", "+40.5", "Buy now"]          # plain numbers and text are unchanged


@needs_node
def test_parallel_batches_land_in_their_own_slots_when_one_returns_extra_variants():
    """Two platforms generate at once; the first returns one more variant than asked
    (its slots grow). The second batch must still fill its own slots, not shifted ones."""
    js = (_pick("putSlot") + "\n" + _pick("genBatch") + "\n" + _pick("retrySlot") + r"""
let SLOTS = [];
const t = k => k, errText = e => String(e), renderSlots = () => {}, progress = () => {}, _extEmit = () => {}, refreshCredits = () => {}, toast = () => {}, tagRun = () => {};
window = {__variants: []}; const currentCfg = () => null;
const waits = {};
function api(path, method, body) {
  return new Promise(res => { waits[body.platforms[0]] = res; });
}
(async () => {
  const cfg = {brand: 'b'}, run = {ctrl: {signal: null}, stopped: false, total: 4, done: 0, errors: 0};
  ['meta', 'meta', 'linkedin', 'linkedin'].forEach(p => SLOTS.push({state: 'pending', plat: p, cfg}));
  const a = genBatch(run, 'meta', cfg), b = genBatch(run, 'linkedin', cfg);
  waits.meta({variants: [{id: 'm1'}, {id: 'm2'}, {id: 'm3'}]}); await a;
  waits.linkedin({variants: [{id: 'l1'}, {id: 'l2'}]}); await b;
  const order = SLOTS.map(s => s.state + ':' + (s.v ? s.v.id : s.plat));
  // a retry that finishes after a new run replaced the slots must not write into them
  SLOTS[0] = {state: 'failed', plat: 'meta', cfg};
  const r = retrySlot(0);
  SLOTS = [{state: 'pending', plat: 'tiktok', cfg}];
  waits.meta({variants: [{id: 'late'}]}); await r;
  console.log(JSON.stringify({order, after: SLOTS.map(s => s.state + ':' + s.plat), total: run.total}));
})();
""")
    o = json.loads(_run_node(js))
    assert o["order"] == ["ready:m1", "ready:m2", "ready:m3", "ready:l1", "ready:l2"]
    assert o["total"] == 5
    assert o["after"] == ["pending:tiktok"]


@needs_node
def test_language_change_rerenders_the_active_extension_view_and_tells_extensions():
    """Regression: a language change re-rendered only the core views, so extension views
    and their floating prompts (billing's upgrade banner) stayed in the old language."""
    s = _script()
    assert "'locale:changed'" in s[s.index("const _EXT="):s.index("const _EXT=") + 200]
    js = "let LOCALE='en', currentUser={}, current=null, ED={open:false};\n" + r"""
const I18N={en:{},ro:{}}, log=[];
const _EXT={views:{billing:{render:el=>log.push('render:'+el)}},handlers:{'locale:changed':[l=>log.push('event:'+l)]}};
function _extCall(fn,a){ fn(a); }
function _extEmit(ev,d){ (_EXT.handlers[ev]||[]).forEach(fn=>_extCall(fn,d)); }
const $=id=>'#'+id; const document={getElementById:()=>null};
const localStorage={setItem(){}};
let ACTIVE='ext-billing'; function activeView(){ return ACTIVE; } var _acct=null;
['renderUserMenu','renderBrandMenu','renderObjectives','renderPlats','updateCost','setCrumb','renderBrand','renderSlots',
 'loadDashboard','renderKit','loadSettings','edRenderAll','applyI18n','layoutNav','relabelRun','retranslateToasts','renderCredits'].forEach(n=>{ globalThis[n]=()=>{}; });
""" + _pick("rerenderAll") + "\n" + _pick("setLocale") + r"""
setLocale('ro');
console.log(JSON.stringify(log));
"""
    assert json.loads(_run_node(js)) == ["render:#view-ext-billing", "event:ro"]


def _mobile_css() -> str:
    html = _html()
    i = html.index("@media (max-width:900px){")
    depth, j = 0, html.index("{", i)
    for k in range(j, len(html)):
        depth += {"{": 1, "}": -1}.get(html[k], 0)
        if depth == 0:
            return html[j:k]
    raise AssertionError("unterminated media block")


def test_phone_tab_bar_never_clips_labels_and_keeps_44px_targets():
    """Regression: at 390px the bottom bar scrolled sideways and ellipsised its labels
    ('mpetitor radar'). Now: first tabs + More, labels wrap, 44px touch targets."""
    css = _mobile_css()
    nav_rules = [r for r in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if ".nav" in r[0]]
    assert nav_rules
    for sel, body in nav_rules:
        assert "ellipsis" not in body and "nowrap" not in body and "overflow-x:auto" not in body, sel
    tab = next(body for sel, body in nav_rules if ".nav a" in sel and ".navmore" in sel and "min-height" in body)
    assert "min-height:44px" in tab and "min-width:44px" in tab
    assert any("white-space:normal" in body for _, body in nav_rules)
    assert re.search(r"\.nav a\.ovf[^{]*\{display:none", css)
    html = _html()
    assert 'id="navMore"' in html and 'data-act="openMore"' in html and 'id="moreNav"' in html


@needs_node
def test_layout_nav_moves_extra_views_into_more():
    fake = Path(__file__).resolve().parent / "studio_fake_dom.js"
    js = f"const {{makeDom}}=require({json.dumps(str(fake))});\n" + r"""
const document=makeDom(); global.document=document;
const P=Object.getPrototypeOf(document.createElement('a'));
P.removeAttribute=function(k){ delete this.attributes[k]; };
const _ms=P.matchesSimple; P.matchesSimple=function(x){ return x==='a[data-view]'?(this.tagName==='A'&&'view' in this.dataset):_ms.call(this,x); };
P.cloneNode=function(){ const c=document.createElement(this.tagName.toLowerCase()); c.className=this.className; return c; };
let MOBILE=true; const calls=[];
global.window={matchMedia:()=>({matches:MOBILE})};
const $=id=>document.querySelector('#'+id);
function closeDialog(id){ calls.push('close:'+id); }
function switchView(v){ calls.push('view:'+v); }
const nav=document.createElement('nav'); nav.className='nav'; document.body.appendChild(nav);
const views=['dashboard','studio','brandkit','ext-calendar','ext-billing','ext-radar','settings'];
views.forEach(v=>{ const a=document.createElement('a'); a.dataset.view=v; a.appendChild(document.createElement('svg'));
  const sp=document.createElement('span'); sp.textContent='L-'+v; a.appendChild(sp); nav.appendChild(a); });
const admin=document.createElement('a'); admin.setAttribute('id','navAdmin'); nav.appendChild(admin);
const more=document.createElement('button'); more.setAttribute('id','navMore'); more.hidden=true; nav.appendChild(more);
const list=document.createElement('nav'); list.setAttribute('id','moreNav'); list.hidden=true; document.body.appendChild(list);
let SHELL=0; function renderShell(){ SHELL++; }
""" + _pick("layoutNav").replace("function layoutNav", "const NAV_TABS=4;\nfunction layoutNav") + r"""
const snap=()=>({tabs:[...nav.querySelectorAll('a')].filter(a=>a.dataset.view&&!a.classList.contains('ovf')&&a.style.display!=='none').map(a=>a.dataset.view),
  moreHidden:more.hidden, moreOn:more.classList.contains('on'), moreCur:more.getAttribute('aria-current'),
  listed:list.querySelectorAll('a').map(a=>[a.getAttribute('href'),a.textContent,a.className]), listHidden:list.hidden});
const out={};
layoutNav(); out.phone=snap();
nav.querySelectorAll('a').filter(a=>a.dataset.view==='ext-radar')[0].classList.add('on');
layoutNav(); out.active=snap();
list.querySelectorAll('a')[1].click(); out.calls=calls.slice();
MOBILE=false; layoutNav(); out.desktop=snap();
MOBILE=true; nav.querySelectorAll('a').filter(a=>['ext-radar','settings'].indexOf(a.dataset.view)>=0).forEach(a=>{ a.style.display='none'; });
layoutNav(); out.five=snap(); out.shell=SHELL;
console.log(JSON.stringify(out));
"""
    out = json.loads(_run_node(js))
    p = out["phone"]
    assert p["tabs"] == ["dashboard", "studio", "brandkit", "ext-calendar"] and p["moreHidden"] is False
    assert [x[0] for x in p["listed"]] == ["#ext-billing", "#ext-radar", "#settings"]
    assert [x[1] for x in p["listed"]] == ["L-ext-billing", "L-ext-radar", "L-settings"] and p["listHidden"] is False
    a = out["active"]
    assert a["moreOn"] is True and a["moreCur"] == "page" and a["listed"][1][2] == "on"
    assert out["calls"] == ["close:moreModal", "view:ext-radar"]
    d = out["desktop"]
    assert len(d["tabs"]) == 7 and d["moreHidden"] is True and d["listHidden"] is True
    assert out["shell"] == 4                 # the top tabs / rail follow every layout pass
    f = out["five"]                         # five views fit: no More tab at all
    assert f["tabs"] == ["dashboard", "studio", "brandkit", "ext-calendar", "ext-billing"] and f["moreHidden"] is True


_FIT_CASES = [
    # text, w, h, size, min, lh, max_lines, auto_fit
    ("Acidity below 0.2% in every bottle", 600, 2 * 48 * 1.05 + 1, 48, 24, 1.05, 3, True),   # the 2-line headline
    ("Single-estate olive oil, traceable to the tree and pressed within four hours", 600, 160, 64, 20, 1.15, 3, True),
    ("Cold pressed", 300, 120, 48, 10, 1.15, 0, True),
    ("A very long headline that cannot possibly fit into this tiny little box at all", 200, 60, 48, 30, 1.2, 0, True),
    ("Supercalifragilisticexpialidocious offer", 260, 200, 40, 30, 1.15, 0, True),
    ("Too long for the box without auto fit", 200, 50, 40, 10, 1.15, 0, False),
    ("Two\nparagraphs  of   text", 400, 300, 40, 10, 1.15, 0, True),
    ("", 100, 100, 40, 10, 1.15, 0, True),
    # truncated with max_lines: the last kept line carries the export's ellipsis
    ("Fresh bread every morning from our wood-fired oven in the old town", 300, 400, 40, 36, 1.15, 2, True),
    ("Tiny box that will be cut", 90, 30, 20, 20, 1.0, 0, True),
    # CJK breaks between characters, never before closing punctuation (kinsoku)
    ("新鮮なパンを毎朝お届けします。今すぐ注文。", 200, 400, 30, 30, 1.15, 0, True),
    ("限定セール（本日のみ）、送料無料", 150, 90, 30, 12, 1.15, 0, True),
    ("Ελαιόλαδο με οξύτητα κάτω από 0,2% σε κάθε φιάλη", 320, 120, 40, 14, 1.15, 0, True),
    ("Size 48.5 rounds to even", 600, 200, 48.5, 10, 1.15, 0, True),
]


@needs_node
def test_editor_text_fit_matches_the_renderer_and_does_not_flag_a_fitting_headline(monkeypatch):
    """Regression: a 2-line headline was outlined as overflowing because the editor
    measured it with CSS line-height 1.2 and no auto-fit, while the export (line_height
    1.05, auto-fit) fits it. edFit runs the renderer's algorithm; with the same metrics
    it gives the renderer's size, lines and truncation -- ellipsis included (the preview
    used to cut a truncated line without the export's "…"), CJK break opportunities and
    Python's round-half-to-even font size."""
    from adpilot.render import text as T

    monkeypatch.setattr(T.Shaper, "measure", lambda self, s: len(s) * self.size * 0.55)
    want = []
    for text, w, h, size, mn, lh, ml, af in _FIT_CASES:
        f = T.fit(T.prepare(text, "inter", True).text, family="inter", bold=True, box_w=w, box_h=h, size=size, min_size=mn,
                  line_height=lh, max_lines=ml, auto_fit=af)
        want.append({"size": f.size, "lines": f.lines, "truncated": f.truncated, "overflow": f.overflow})
    helpers = ("edPyRound", "edBreakable", "edIgnorable", "edMark", "edTokens", "edEllipsize",
               "edFit", "edFitBox", "edCaseText", "edVAlign")
    js = "\n".join(_pick(n) for n in helpers) + f"""
const measure=(s,px)=>[...s].length*px*0.55;
const cases={json.dumps(_FIT_CASES, ensure_ascii=False)};
const got=cases.map(([text,w,h,size,min,lh,maxLines,autoFit])=>{{
  const f=edFit(text,{{w,h,size,min,lh,maxLines,autoFit}},measure);
  return {{size:f.size,lines:f.lines,truncated:f.truncated,overflow:f.overflow}};
}});
const cta=edFitBox({{type:'cta',w:0.5,h:0.1,font_size:40,min_font_size:20}},{{width:1000,height:1000}});
const txt=edFitBox({{type:'text',w:0.6,h:0.2,font_size:56}},{{width:1000,height:1000}});
const odd=edFitBox({{type:'text',w:0.1255,h:0.1,font_size:56}},{{width:1000,height:1000}});
console.log(JSON.stringify({{got,cta,txt,odd,up:edCaseText({{text:'Shop now',letter_case:'upper'}}),
  el:edCaseText({{text:'Κύπρος διακοπές',letter_case:'upper'}},'el'),
  va:['top','middle','bottom',undefined].map(edVAlign)}}));
"""
    out = json.loads(_run_node(js))
    for i, (g, w) in enumerate(zip(out["got"], want)):
        assert g == w, (i, _FIT_CASES[i][0], g, w)
    first = out["got"][0]
    assert first["size"] == 48 and len(first["lines"]) == 2 and not first["truncated"] and not first["overflow"]
    assert 2 * 48 * 1.2 > _FIT_CASES[0][2]          # what the old CSS check measured: a false overflow
    assert out["got"][3]["truncated"] is True and out["got"][3]["lines"][-1].endswith("…")
    assert out["got"][5]["overflow"] is True
    assert out["got"][8]["truncated"] is True and len(out["got"][8]["lines"]) == 2 and out["got"][8]["lines"][-1].endswith("…")
    assert len(out["got"][10]["lines"]) > 1 and not any(ln.startswith(("。", "、", "）")) for ln in out["got"][10]["lines"])
    assert out["got"][13]["size"] == 48                                   # round(48.5) == 48, as in Python
    assert out["cta"] == {"size": 40, "min": 20, "lh": 1.15, "maxLines": 1, "autoFit": True,
                          "w": 500 - 2 * 42, "h": 100 - 2 * 16, "padX": 42, "padY": 16}
    assert out["txt"]["w"] == 600 and out["txt"]["h"] == 200 and out["txt"]["min"] == 10
    assert out["odd"]["w"] == round(0.1255 * 1000)                        # whole pixels, like engine.render
    assert out["up"] == "SHOP NOW"
    assert out["el"] == T.apply_case("Κύπρος διακοπές", "upper", "el") == "ΚΥΠΡΟΣ ΔΙΑΚΟΠΕΣ"
    assert out["va"] == ["flex-start", "center", "flex-end", "flex-start"]


def _draw_top(valign, box_h, n_lines, size, lh):
    """Where text.draw_block puts the first line for a vertical alignment."""
    total = n_lines * size * lh
    return 0 if valign == "top" else ((box_h - total) / 2 if valign == "middle" else box_h - total)


def test_editor_preview_draws_the_export_lines_with_its_vertical_alignment():
    """Regression: the editor preview re-wrapped the raw text at the top of the box,
    ignoring the layer's valign (middle / bottom) and the export's ellipsis. It now draws
    the fitted lines unwrapped (white-space:pre) in a flex column aligned like draw_block."""
    s = _script()
    inner = _pick("edLayerInner")
    assert "edVAlign(l.valign)" in inner and "fit.lines.join" in inner
    css = _html()
    assert ".ed-txt.fitted{display:flex;flex-direction:column}" in css
    assert re.search(r"\.ed-txt \.ed-lines\{[^}]*white-space:pre[;}]", css)
    # inline editing edits the layer text, not the ellipsised preview lines
    inl = _pick("edInline")
    assert "tgt.textContent=l.text" in inl and inl.index("tgt.textContent=l.text") < inl.index("contenteditable")
    # flex-start / center / flex-end place a block exactly where draw_block does
    for va, css_va in (("top", "flex-start"), ("middle", "center"), ("bottom", "flex-end")):
        h, total = 300.0, 2 * 40 * 1.15
        flex_top = {"flex-start": 0, "center": (h - total) / 2, "flex-end": h - total}[css_va]
        assert flex_top == _draw_top(va, h, 2, 40, 1.15)
    assert "edCaseText(l,d.language)" in s
