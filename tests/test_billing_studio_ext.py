"""The studio Billing extension (adpilot/api/static/ext/40-billing.js) run in node
against a minimal DOM stub and a recording window.AdPilot: plan cards from the real
/plans catalog, the monthly/annual toggle, checkout and portal redirects (https only),
invoice links (https only), email verification, the 402 upgrade prompt, i18n in all
five languages, and no innerHTML / eval in the source."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext" / "40-billing.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

DOM_STUB = r"""
const rec={i18n:{},calls:[],toasts:[],views:[],assigned:null,errors:[]};
function El(tag){this.tagName=String(tag).toUpperCase();this.children=[];this.parent=null;this.style={};
  this.attrs={};this.listeners={};this._t='';this.className='';this.disabled=false;}
El.prototype.appendChild=function(c){c.parent=this;this.children.push(c);return c;};
El.prototype.remove=function(){if(this.parent){this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null;}};
Object.defineProperty(El.prototype,'textContent',{get(){return this._t+this.children.map(c=>c.textContent).join('');},
  set(v){this._t=String(v);this.children=[];}});
El.prototype.setAttribute=function(k,v){this.attrs[k]=String(v);};
El.prototype.addEventListener=function(e,f){(this.listeners[e]=this.listeners[e]||[]).push(f);};
El.prototype.click=function(){(this.listeners.click||[]).forEach(f=>f({preventDefault(){}}));};
El.prototype.focus=function(){};
function all(el,out){out=out||[];out.push(el);el.children.forEach(c=>all(c,out));return out;}
const body=new El('body'), head=new El('head');
global.document={createElement:t=>new El(t),body,head,querySelector:()=>null,getElementById:()=>null};
global.location={search:'',hash:'',origin:'https://app.test',pathname:'/app',assign:u=>{rec.assigned=u;}};
global.history={replaceState(){}};
global.console={error:(...a)=>rec.errors.push(a.map(String).join(' ')),log(){}};
let nextFetch={status:200,headers:{get:()=>null}};
global.window={location:global.location,fetch:()=>Promise.resolve(nextFetch)};
function safeUrl(u){const s=String(u==null?'':u).trim();if(!s)return '';
  try{const p=new URL(s,location.origin);if(p.protocol==='http:'||p.protocol==='https:')return p.href;}catch(_){}return '';}
const FIX=__FIXTURES__;
window.AdPilot={
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);},locale:()=>'en'},
  t:k=>(rec.i18n.en||{})[k]||k, toast:(m,bad)=>rec.toasts.push([m,!!bad]), safeUrl:safeUrl,
  api:async(path,opts)=>{rec.calls.push([path,opts||{}]);
    if(path==='/billing/checkout')return {url:FIX.checkoutUrl};
    if(path==='/billing/portal')return {url:'https://billing.stripe.com/p/session/test_1'};
    if(path in FIX)return FIX[path]; return {};},
  registerView:v=>{rec.views.push(v);return true;},
};
"""

RUN = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const texts=all(el).map(e=>e._t).filter(Boolean);
  const links=all(el).filter(e=>e.tagName==='A').map(e=>e.href);
  const btn=label=>all(el).filter(e=>e.tagName==='BUTTON'&&e.textContent===label);
  const chip=all(el).find(e=>e.className.indexOf('chip')===0&&e.textContent.indexOf('Annual')===0);
  chip.click(); await tick();
  const choose=btn('Choose')[0]; choose.click(); await tick(); await tick();
  const checkoutCall=rec.calls.find(c=>c[0]==='/billing/checkout');
  const assigned1=rec.assigned;
  const manage=btn('Manage billing')[0]; rec.assigned=null; manage.click(); await tick(); await tick();
  const assigned2=rec.assigned;
  // a non-https checkout URL is refused
  FIX.checkoutUrl='javascript:alert(1)'; rec.assigned=null;
  btn('Choose')[0].click(); await tick(); await tick();
  const assigned3=rec.assigned;
  // email verification
  const inp=all(el).find(e=>e.tagName==='INPUT'); inp.value='12a3456';
  btn('Confirm')[0].click(); await tick();
  const confirmCall=rec.calls.find(c=>c[0]==='/account/email/verify/confirm');
  // a 402 that isn't a plan limit (payments not set up) shows no upsell
  nextFetch={status:402,headers:{get:k=>k==='X-AdPilot-Code'?'payments_not_configured':null}};
  await window.fetch('/account/plan',{method:'POST'});
  const prompt0=all(body).find(e=>e.className==='bl-up')||null;
  // 402 from any API call shows the upgrade prompt
  nextFetch={status:402,headers:{get:k=>k==='X-AdPilot-Code'?'quota_exceeded':null}};
  await window.fetch('/generate',{method:'POST'});
  const prompt=all(body).find(e=>e.className==='bl-up');
  process.stdout.write(JSON.stringify({texts,links,checkoutCall,assigned1,assigned2,assigned3,confirmCall,
    prompt:prompt?prompt.textContent:null,prompt0:prompt0?prompt0.textContent:null,
    pressed:all(el).filter(e=>e.attrs['aria-pressed']==='true').map(e=>e.textContent),langs:Object.keys(rec.i18n).sort(),
    keys:Object.fromEntries(Object.entries(rec.i18n).map(([l,d])=>[l,Object.keys(d).sort()])),
    view:{id:v.id,label:v.label,icon:v.icon},errors:rec.errors,
    trialBtns:btn('Start 14-day trial').length}),()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""


@pytest.fixture()
def catalog(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_dummy")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app).get("/plans").json()


def _run(tmp_path, catalog):
    summary = {
        "plan": "free", "plan_name": "Free", "status": "trial", "periodEnd": None,
        "subscription": None, "has_customer": True, "payments_configured": True,
        "trial_available": True, "trial_days": 14,
        "email": {"required": True, "verified": False},
        "meters": {"credits": {"allowance": 10, "includedRemaining": 4, "purchasedRemaining": 0, "remaining": 4},
                   "publishes": {"allowance": 3, "includedRemaining": 3, "remaining": 3},
                   "byo": {"allowed": False}, "brands": {"used": 1, "limit": 1}, "seats": {"used": 1, "limit": 1}},
        "invoices": [
            {"id": "in_1", "number": "<img src=x onerror=alert(1)>", "status": "paid", "total": 3480,
             "created": 1765000000, "hosted_invoice_url": "https://invoice.stripe.com/i/acct_1/test",
             "invoice_pdf": "javascript:alert(1)"},
        ],
    }
    fixtures = {"/plans": catalog, "/billing/summary": summary,
                "/auth/me": {"role": "owner", "permissions": []},
                "checkoutUrl": "https://checkout.stripe.com/c/pay/cs_test_1"}
    src = DOM_STUB.replace("__FIXTURES__", json.dumps(fixtures)) + EXT.read_text(encoding="utf-8") + RUN
    f = tmp_path / "billing_ext.js"
    f.write_text(src, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert "fatal" not in res, res.get("fatal")
    return res


def test_billing_view_renders_plans_meters_and_safe_links(tmp_path, catalog):
    res = _run(tmp_path, catalog)
    assert res["view"] == {"id": "billing", "label": "bill.nav", "icon": "chart"}
    assert res["errors"] == []
    text = " | ".join(res["texts"])
    for s in ("Free", "Creator", "Business", "Agency", "Agency Pro", "Manage billing", "Verify your email",
              "Prices exclude VAT"):
        assert s in text, s
    assert res["trialBtns"] == 2                       # Business + Agency carry the 14-day trial
    # the invoice number is text, never markup; only the https invoice link is rendered
    assert "<img src=x onerror=alert(1)>" in res["texts"]
    assert res["links"] == ["https://invoice.stripe.com/i/acct_1/test"]


def test_billing_view_checkout_portal_and_verify(tmp_path, catalog):
    res = _run(tmp_path, catalog)
    assert res["checkoutCall"][1] == {"method": "POST", "body": {"plan": "creator", "interval": "year"}}
    assert res["assigned1"] == "https://checkout.stripe.com/c/pay/cs_test_1"
    assert res["assigned2"] == "https://billing.stripe.com/p/session/test_1"
    assert res["assigned3"] is None                    # a non-https redirect target is refused
    assert res["confirmCall"][1] == {"method": "POST", "body": {"code": "123456"}}
    assert res["prompt"] and "allowance" in res["prompt"] and "See plans" in res["prompt"]


def test_billing_view_i18n_in_sync_and_csp_friendly(tmp_path, catalog):
    res = _run(tmp_path, catalog)
    assert res["langs"] == ["de", "el", "en", "fr", "ro"]
    en = res["keys"]["en"]
    for lang in ("ro", "el", "fr", "de"):
        assert res["keys"][lang] == en, lang
    src = EXT.read_text(encoding="utf-8")
    assert "innerHTML" not in src and "eval(" not in src and "new Function" not in src
    assert not re.search(r"\bon[a-z]+\s*=\s*['\"]", src)          # no inline handler attributes
    used = set(re.findall(r"\bt\('(bill\.[a-z0-9.]+)'\)", src)) | set(re.findall(r"tn\('(bill\.[a-z0-9.]+)'", src))
    assert used and used <= set(en)


def test_billing_view_review_fixes(tmp_path, catalog):
    """Free's publishes are one-time like its credits; the interval toggle exposes its
    state; a 402 that isn't a plan limit doesn't show the upgrade prompt."""
    res = _run(tmp_path, catalog)
    assert "3 publishes, one-time" in res["texts"]
    assert res["pressed"] == ["Annual · save ~17%"]
    assert res["prompt0"] is None and res["prompt"]
