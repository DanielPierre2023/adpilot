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
    assert "if(!opts.quiet) toast(err,true);" in s               # extension api() errors too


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
