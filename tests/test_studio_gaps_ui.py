"""Studio UI regressions (run in node against the real studio.html code):

* "Publish all" / "More options" wait while a generation is still running (they used to
  publish only the variants that happened to be finished);
* open toasts follow a language change (red error toasts stayed in the old language);
* the sign-in card no longer moves focus away from a field the user is already typing in.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
FAKE = Path(__file__).resolve().parent / "studio_fake_dom.js"
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")


def _script() -> str:
    html = STUDIO.read_text(encoding="utf-8")
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S))


def _i18n() -> str:
    s = _script()
    start = s.index("const I18N={")
    return s[start:s.index("\n};\n", start) + 3]


def _pick(name: str) -> str:
    lines = _script().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith(f"function {name}(") or ln.startswith(f"async function {name}("))
    if lines[i].count("{") == lines[i].count("}"):
        return lines[i]
    j = next(n for n in range(i + 1, len(lines)) if lines[n] == "}")
    return "\n".join(lines[i:j + 1])


def _pick_act(name: str) -> str:
    lines = _script().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith(f"ACT.{name}="))
    j = next(n for n in range(i, len(lines)) if lines[n] == "};")
    return "\n".join(lines[i:j + 1])


def _run(js: str) -> dict:
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


_DOM = f"const {{makeDom}}=require({json.dumps(str(FAKE))});\n" + r"""
const document=makeDom(); global.document=document;
const P0=Object.getPrototypeOf(document.createElement('a'));
P0.removeAttribute=function(k){ delete this.attributes[k]; };
Object.defineProperty(P0,'children',{get(){ return this.childNodes.filter(c=>c.tagName!=='#text'); }});
P0.remove=function(){ if(this.parentNode) this.parentNode.removeChild(this); };
const $=id=>document.querySelector('#'+id);
const mk=(tag,id,parent)=>{ const e=document.createElement(tag); e.setAttribute('id',id); (parent||document.body).appendChild(e); return e; };
"""


@needs_node
def test_publish_all_waits_until_generation_has_finished():
    js = _DOM + _i18n() + "let LOCALE='en';\n" + _pick("t") + "\n" + r"""
const ACT={}; let RUN=null, SLOTS=[], current={slug:'acme'}; const toasts=[], published=[];
function toast(m,bad){ toasts.push(String(m)); }
function renderCard(v){ return ''; } function slotHtml(){ return ''; } function applyTargetInfo(){}
function fmtNum(n){ return String(n); } function tn(k,n){ return k+':'+n; }
['results','rTitle','rSub'].forEach(id=>mk('div',id));
['dlAllBtn','pubAllBtn','pubMoreBtn'].forEach(id=>{ const b=mk('button',id); b.className='btn hide'; });
window={AdPilotPublish:{publishAll:o=>published.push(o.variants.length),open:o=>published.push('sheet:'+o.variants.length)}};
""" + "\n".join(_pick(n) for n in ("genBusy", "pubGate", "renderSlots")) + "\n" + _pick_act("publishAll") + "\n" + _pick_act("publishMore") + r"""
const btn=$('pubAllBtn'), more=$('pubMoreBtn');
const snap=()=>({hidden:btn.classList.contains('hide'),dis:btn.getAttribute('aria-disabled'),title:btn.getAttribute('title'),
  label:btn.getAttribute('aria-label'),moreDis:more.getAttribute('aria-disabled')});
const out={};
// a run is under way: one variant is ready, two are still pending
RUN={}; SLOTS=[{state:'ready',v:{id:1}},{state:'pending'},{state:'pending'}]; renderSlots();
out.running=snap(); ACT.publishAll(); ACT.publishMore(); out.pubRunning=published.slice(); out.toastRunning=toasts.slice();
// a retry of one card (no run) is still pending
RUN=null; SLOTS=[{state:'ready',v:{id:1}},{state:'pending',retry:true}]; renderSlots(); out.retry=snap();
// the run finished with every variant
SLOTS=[{state:'ready',v:{id:1}},{state:'ready',v:{id:2}},{state:'ready',v:{id:3}}]; renderSlots();
out.done=snap(); ACT.publishAll(); out.pubDone=published.slice();
// a run that failed but left one variant
published.length=0; SLOTS=[{state:'ready',v:{id:1}},{state:'failed'},{state:'stopped'}]; renderSlots();
out.failed=snap(); ACT.publishAll(); ACT.publishMore(); out.pubFailed=published.slice();
out.wait=t('res.publishWait');
console.log(JSON.stringify(out));
"""
    o = _run(js)
    r = o["running"]
    assert r["hidden"] is False and r["dis"] == "true" and r["moreDis"] == "true"
    assert r["title"] == o["wait"] and r["label"] == "Publish all — " + o["wait"]
    assert o["pubRunning"] == [] and o["toastRunning"] == [o["wait"], o["wait"]]
    assert o["retry"]["dis"] == "true"
    d = o["done"]
    assert d["dis"] is None and d["title"] is None and d["label"] is None and d["moreDis"] is None
    assert o["pubDone"] == [3]
    assert o["failed"]["dis"] is None and o["pubFailed"] == [1, "sheet:1"]


def test_publish_all_gate_is_wired_into_the_run_lifecycle():
    s = _script()
    assert "pubGate();" in _pick("renderSlots") and "pubGate();" in _pick("beginRun")
    assert "renderSlots();" in _pick("endRun")
    # the click delegate ignores an aria-disabled control
    assert "el.getAttribute('aria-disabled')!=='true'" in s
    html = STUDIO.read_text(encoding="utf-8")
    assert '.btn[aria-disabled="true"]' in html


@needs_node
def test_open_toasts_are_retranslated_on_a_language_change():
    js = _DOM + _i18n() + "let LOCALE='en';\n" + "\n".join(_pick(n) for n in (
        "t", "hasCodeMsg", "codeMsg", "errMsg", "errText", "toastSrc", "i18nKeyOf", "toastText", "toast",
        "retranslateToasts")) + r"""
function announce(){}
const host=mk('div','toasts');
const out={};
// an api() error: message built in English from its code, detail kept
const e=new Error(codeMsg('unknown_brand','brand not found')); e.status=404; e.code='unknown_brand'; e.detail='brand not found';
toast(e,true);
toast(t('err.noBrand'),true);
toast(()=>t('kit.badColor',{role:t('kit.role.primary')}),true);
const texts=()=>host.children.map(c=>c.querySelector('span').textContent);
out.en=texts(); out.code=host.children[0].dataset.code;
out.enDismiss=host.children[0].querySelector('button').getAttribute('aria-label');
for(const L of ['ro','el','fr','de']){
  LOCALE=L; retranslateToasts();
  out[L]=texts(); out[L+'Dismiss']=host.children[0].querySelector('button').getAttribute('aria-label');
  out[L+'Want']=[codeMsg('unknown_brand','brand not found'),t('err.noBrand'),t('kit.badColor',{role:t('kit.role.primary')})];
  out[L+'WantDismiss']=t('common.dismiss');
}
// a string that is no UI key is left as it is; at most three toasts stay open
toast('Plain text from somewhere',true); LOCALE='en'; retranslateToasts();
out.plain=texts(); out.count=host.children.length;
console.log(JSON.stringify(out));
"""
    o = _run(js)
    assert o["count"] == 3 and o["plain"][-1] == "Plain text from somewhere"
    assert o["code"] == "unknown_brand"
    assert o["en"][1] == "Add a brand first."
    for L in ("ro", "el", "fr", "de"):
        assert o[L] == o[L + "Want"], L
        assert o[L][0] != o["en"][0] and o[L][1] != o["en"][1], L     # really re-translated
        assert o[L + "Dismiss"] == o[L + "WantDismiss"]


def test_set_locale_retranslates_toasts_and_errors_keep_their_code():
    s = _script()
    assert "retranslateToasts();" in _pick("setLocale")
    assert "toast(errText(e),true)" not in s                    # errors reach toast() with their code
    assert "if(!opts.quiet) toast(err,true,true);" in s          # extension api() errors too, raw


@needs_node
def test_the_sign_in_card_does_not_steal_focus_from_a_field_the_user_is_typing_in():
    """Regression: showAuth() focused the email field 50 ms after opening the card, even when
    the user had already clicked into the name or password field, so the rest of their
    typing (often the password) landed in the email field."""
    js = _DOM + _pick("showAuth") + r"""
let _authCfg=null, authMode='', timers=[];
const setTimeout=(fn)=>timers.push(fn);
async function api(){ return {open_signup:true,needs_setup:true}; }
function renderAuth(){}
const wrap=mk('div','authWrap'); const email=mk('input','auth_email',wrap); const pw=mk('input','auth_pw',wrap);
const outside=mk('input','search');
(async()=>{
  const out={};
  await showAuth(); timers.splice(0).forEach(f=>f()); out.fresh=document.activeElement&&document.activeElement.getAttribute('id');
  await showAuth(); pw.focus(); timers.splice(0).forEach(f=>f()); out.typing=document.activeElement.getAttribute('id');
  await showAuth(); outside.focus(); timers.splice(0).forEach(f=>f()); out.outside=document.activeElement.getAttribute('id');
  out.mode=authMode; out.wrapOn=wrap.classList.contains('on');
  console.log(JSON.stringify(out));
})();
"""
    o = _run(js)
    assert o["fresh"] == "auth_email", "an untouched card still focuses the email field"
    assert o["typing"] == "auth_pw", "focus stays where the user is typing"
    assert o["outside"] == "auth_email"
    assert o["mode"] == "setup" and o["wrapOn"]


def _block(start: str, end: str) -> str:
    """The script lines from the one starting with ``start`` to the next one equal to ``end``."""
    lines = _script().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith(start))
    j = next(n for n in range(i + 1, len(lines)) if lines[n] == end)
    return "\n".join(lines[i:j + 1])


@needs_node
def test_extension_api_errors_keep_the_servers_detail():
    """Regression: AdPilot.api (every extension's request) toasted its error through
    errText, so a 502 / 409 without a translated code showed a generic sentence
    ("Something went wrong on our side") instead of the server's detail."""
    api = _block("  api:async function(path,opts){", "  },")
    js = _DOM + _i18n() + "let LOCALE='en';\n" + "\n".join(_pick(n) for n in (
        "t", "hasCodeMsg", "codeMsg", "errMsg", "errText", "respErr", "toastSrc", "i18nKeyOf", "toastText", "toast")) + r"""
function announce(){}
const host=mk('div','toasts');
const RESP={};
global.fetch=async (path)=>{ const r=RESP[path]; return {ok:false,status:r[0],headers:{get:()=>r[2]||''},text:async()=>JSON.stringify(r[1])}; };
const AP={""" + api.strip().rstrip(",") + r"""};
RESP['/networks/snapchat/targets']=[502,{detail:'Snapchat refused: the Snapchat account must be Owner or Admin of this Public Profile'}];
RESP['/networks/reddit/targets']=[409,{detail:'Reddit connection expired or was revoked; reconnect Reddit'}];
RESP['/brands/x']=[404,{detail:'brand not found',code:'unknown_brand'}];
RESP['/quiet']=[500,{detail:'nope'}];
(async()=>{
  const codes=[];
  for(const p of ['/networks/snapchat/targets','/networks/reddit/targets','/brands/x']){
    try{ await AP.api(p); }catch(e){ codes.push(e.status); }
  }
  try{ await AP.api('/quiet',{quiet:true}); }catch(e){ codes.push(e.status); }
  const texts=host.children.map(c=>c.querySelector('span').textContent);
  console.log(JSON.stringify({texts:texts,codes:codes,unknown:codeMsg('unknown_brand','brand not found'),
    server:t('err.server'),conflict:t('err.conflict')}));
})();
"""
    o = _run(js)
    assert o["codes"] == [502, 409, 404, 500]
    assert o["texts"] == ["Snapchat refused: the Snapchat account must be Owner or Admin of this Public Profile",
                          "Reddit connection expired or was revoked; reconnect Reddit", o["unknown"]]
    assert o["server"] not in o["texts"] and o["conflict"] not in o["texts"]


@needs_node
def test_a_tap_on_a_gated_publish_button_says_why():
    """Regression: the click delegate skipped every aria-disabled control, so a tap on
    "Publish all" during a run did nothing and said nothing (no hover on a phone)."""
    delegate = _block("document.addEventListener('click',ev=>{", "});")
    js = r"""
const handlers={}; const document={addEventListener:(t,fn)=>{handlers[t]=fn;}};
const $=()=>null; const _EXT={actions:{}}; function closeDialog(){} function closeBrandMenu(){} function _extCall(){}
const ACT={}, called=[];
ACT.publishAll=()=>called.push('publishAll'); ACT.other=()=>called.push('other');
function btn(act,attrs){ return {tagName:'BUTTON',disabled:false,dataset:{act:act},
  getAttribute:k=>(k in attrs?attrs[k]:null),hasAttribute:k=>k in attrs}; }
function click(el){ handlers.click({target:{closest:s=>s==='[data-act]'?el:null,classList:{contains:()=>false}}}); }
""" + delegate + r"""
click(btn('publishAll',{'aria-disabled':'true','data-gated':''}));   // gated: its handler explains
click(btn('other',{'aria-disabled':'true'}));                         // plain aria-disabled: ignored
click(btn('other',{}));
console.log(JSON.stringify({called:called}));
"""
    o = _run(js)
    assert o["called"] == ["publishAll", "other"]
    html = STUDIO.read_text(encoding="utf-8")
    for bid in ("pubAllBtn", "pubMoreBtn"):
        tag = re.search(r'<button[^>]*id="' + bid + r'"[^>]*>', html).group(0)
        assert "data-gated" in tag, bid


@needs_node
def test_the_run_panel_follows_a_language_change():
    """The progress panel ("Reading your site", "9 ads ready", "Stopped") stayed in the
    language the run started in after the user switched language."""
    assert "relabelRun()" in _pick("rerenderAll")
    js = _DOM + _i18n() + "let LOCALE='en';\n" + "\n".join(_pick(n) for n in ("t", "tn", "fmtNum")) + "\n" + r"""
const ACT={}; let RUN=null, SLOTS=[], current=null;
function esc(s){ return String(s); } function announce(){} function pubGate(){} function renderSlots(){}
function refreshCredits(){} function toast(){}
function readyCount(){ return SLOTS.filter(s=>s.state==='ready').length; }
global.AbortController=class{ abort(){} };
['run','runTitle','runNote','runTime','results','rTitle'].forEach(id=>mk('div',id));
['runCancel','qcBtn','genBtn'].forEach(id=>mk('button',id));
const bar=mk('div','runBar'); bar.appendChild(document.createElement('span'));
const ul=mk('ul','runStages');
Object.defineProperty(ul,'innerHTML',{set(h){ ul.childNodes=[];
  h.replace(/<li data-s="(\w+)">([^<]*)<\/li>/g,(m,s,txt)=>{ const li=document.createElement('li'); li.dataset.s=s; li.textContent=txt; ul.appendChild(li); }); }});
document.querySelectorAll=sel=>sel.indexOf('#runStages')===0?ul.childNodes.filter(li=>li.matchesSimple(sel.split(' ')[1].split('.')[0])&&(sel.indexOf('.')<0||li.classList.contains(sel.split('.').pop()))):[];
document.querySelector=sel=>sel[0]==='#'&&sel.indexOf(' ')<0?document.body.querySelector(sel):(document.querySelectorAll(sel)[0]||null);
""" + "\n".join(_pick(n) for n in ("runTitleText", "relabelRun", "beginRun", "stage", "progress", "endRun")) + "\n" + _pick_act("cancelRun") + r"""
const stages=()=>ul.childNodes.map(li=>li.textContent);
const out={};
// a finished run
let run=beginRun(['read','plan','write']); stage(run,'write');
SLOTS=[{state:'ready'},{state:'ready'}]; run.total=2; endRun(run,true);
out.en=[stages(), $('runTitle').textContent];
LOCALE='el'; relabelRun();
out.el=[stages(), $('runTitle').textContent];
// a stopped run keeps its note translated too
LOCALE='en'; run=beginRun(['read','write']); SLOTS=[{state:'pending'}]; ACT.cancelRun();
out.stoppedEn=[$('runTitle').textContent, $('runNote').textContent, SLOTS[0].why];
LOCALE='de'; relabelRun();
out.stoppedDe=[$('runTitle').textContent, $('runNote').textContent];
clearInterval(run.timer);
process.stdout.write(JSON.stringify(out));
"""
    res = _run(js)
    en_stages, en_title = res["en"]
    el_stages, el_title = res["el"]
    assert en_stages[0] != el_stages[0] and en_title != el_title
    assert not any(s.isascii() for s in el_stages), el_stages
    assert any("Ͱ" <= ch <= "Ͽ" for ch in el_title), el_title
    assert res["stoppedEn"][2] == ""          # the slot label comes from the live table
    assert res["stoppedDe"][0] == "Gestoppt"
    assert res["stoppedDe"][1] != res["stoppedEn"][1] and res["stoppedDe"][1]


@needs_node
def test_every_grantable_permission_has_a_label_in_all_five_languages():
    """The Team panel showed raw keys ("perm.keys.manage", "perm.ads.spend",
    "perm.clients.manage") next to the agency permissions' checkboxes."""
    from adpilot.auth import PERMISSIONS

    table = _run(_i18n() + "\nprocess.stdout.write(JSON.stringify(I18N));")
    for lang in ("en", "ro", "el", "fr", "de"):
        missing = [p for p in PERMISSIONS if not table[lang].get("perm." + p)]
        assert missing == [], (lang, missing)


@needs_node
def test_a_validation_error_is_shown_as_a_sentence_in_the_ui_language_not_raw_json():
    """A FastAPI 422 (a list of field errors) was toasted as raw JSON, in English only."""
    js = _i18n() + "let LOCALE='en';\n" + "\n".join(_pick(n) for n in ("t", "hasCodeMsg", "codeMsg", "errMsg", "respErr", "api")) + r"""
const body = JSON.stringify({detail: [
  {type: 'too_short', loc: ['body', 'variants'], msg: 'List should have at least 1 item after validation, not 0'},
  {type: 'string_too_long', loc: ['body', 'caption'], msg: 'String should have at most 2200 characters'}]});
global.fetch = async () => ({ok: false, status: 422, headers: {get: () => null}, text: async () => body});
(async () => {
  let e; try { await api('/publish/all', 'POST', {variants: []}); } catch (x) { e = x; }
  const out = {en: e.message, code: e.code};
  LOCALE = 'de'; out.de = errMsg(e);
  process.stdout.write(JSON.stringify(out));
})();
"""
    assert "respErr(r,raw,data)" in _script().split("api:async function(path,opts){", 1)[1].split("i18n:Object.freeze", 1)[0]
    res = _run(js)
    assert res["code"] == "invalid_request"
    for lang in ("en", "de"):
        assert "{" not in res[lang] and "too_short" not in res[lang], res[lang]
        assert "variants" in res[lang] and "caption" in res[lang], res[lang]
    assert res["en"] != res["de"]
