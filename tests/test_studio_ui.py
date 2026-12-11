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
const t = k => k, errText = e => String(e), renderSlots = () => {}, progress = () => {}, _extEmit = () => {}, refreshCredits = () => {}, toast = () => {};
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
let ACTIVE='ext-billing'; function activeView(){ return ACTIVE; }
['renderUserMenu','renderBrandMenu','renderObjectives','renderPlats','updateCost','setCrumb','renderBrand','renderSlots',
 'loadDashboard','renderKit','loadSettings','edRenderAll','applyI18n'].forEach(n=>{ globalThis[n]=()=>{}; });
""" + _pick("rerenderAll") + "\n" + _pick("setLocale") + r"""
setLocale('ro');
console.log(JSON.stringify(log));
"""
    assert json.loads(_run_node(js)) == ["render:#view-ext-billing", "event:ro"]
