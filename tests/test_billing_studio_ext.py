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


def _run(tmp_path, catalog, publishes=None, subscription=None, run=None, extra=None):
    summary = {
        "plan": "free", "plan_name": "Free", "status": "trial", "periodEnd": None,
        "subscription": subscription, "has_customer": True, "payments_configured": True,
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
    if publishes is not None:
        summary["meters"]["publishes"] = publishes
    summary.update(extra or {})
    fixtures = {"/plans": catalog, "/billing/summary": summary,
                "/auth/me": {"role": "owner", "permissions": []},
                "checkoutUrl": "https://checkout.stripe.com/c/pay/cs_test_1"}
    src = DOM_STUB.replace("__FIXTURES__", json.dumps(fixtures)) + EXT.read_text(encoding="utf-8") + (run or RUN)
    f = tmp_path / "billing_ext.js"
    f.write_text(src, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert "fatal" not in res, res.get("fatal")
    return res


def test_billing_view_renders_plans_meters_and_safe_links(tmp_path, catalog):
    res = _run(tmp_path, catalog)
    assert res["view"] == {"id": "billing", "label": "bill.nav", "icon": "card"}   # Glass: billing has its own card icon
    assert res["errors"] == []
    text = " | ".join(res["texts"])
    for s in ("Free", "Creator", "Business", "Agency", "Agency Pro", "Manage billing", "Verify your email",
              "Prices include 19% VAT (Cyprus)."):
        assert s in text, s
    assert res["trialBtns"] == 2                       # Business + Agency carry the 14-day trial
    # the invoice number is text, never markup; only the https invoice link is rendered
    assert "<img src=x onerror=alert(1)>" in res["texts"]
    mail = "mailto:contact@add-individual-solutions.com?subject=AdPilot%20Enterprise"
    assert sorted(res["links"]) == sorted(["https://invoice.stripe.com/i/acct_1/test", mail, "/withdraw?lang=en"])
    assert "Withdraw from contract here" in text           # Art. 11a: always reachable from Billing
    assert "Cancel subscription" not in text               # nothing to cancel without a subscription


def test_billing_view_checkout_portal_and_verify(tmp_path, catalog):
    res = _run(tmp_path, catalog)
    assert res["checkoutCall"][1] == {"method": "POST", "body": {"locale": "en", "plan": "creator", "interval": "year"}}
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
    used = set(re.findall(r"\bt\('(bill\.[a-z0-9.]+)'\)", src))
    counted = set(re.findall(r"tn\((?:[^()']*\?\s*)?'(bill\.[a-zA-Z0-9.]+)'(?:\s*:\s*'(bill\.[a-zA-Z0-9.]+)')?", src))
    counted = {k for pair in counted for k in pair if k}
    assert used and used <= set(en)
    # counted phrases carry their plural forms in every language
    assert {"bill.brandsN", "bill.seatsN", "bill.creditsMo", "bill.publishesMo", "bill.pack", "bill.trial"} <= counted
    for k in counted:
        assert {k + ".one", k + ".few", k + ".other"} <= set(en), k


def test_billing_view_review_fixes(tmp_path, catalog):
    """Free's credits are one-time but its publishes renew monthly (regression: the card
    said "3 publishes, one-time"); the interval toggle exposes its state; a 402 that
    isn't a plan limit doesn't show the upgrade prompt."""
    res = _run(tmp_path, catalog)
    assert "10 credits, one-time" in res["texts"] and "3 publishes / month" in res["texts"]
    assert not any("publishes, one-time" in x for x in res["texts"])
    assert res["pressed"] == ["Annual · save ~17%"]
    assert res["prompt0"] is None and res["prompt"]


LOCALE_RUN = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const lis=all(el).filter(e=>e.tagName==='LI').map(e=>e.textContent);
  nextFetch={status:402,headers:{get:k=>k==='X-AdPilot-Code'?'quota_exceeded':null}};
  await window.fetch('/generate',{method:'POST'});
  const ro=all(body).filter(e=>e.className==='bl-up').map(e=>e.textContent);
  LOC='en'; (rec.h['locale:changed']||[]).forEach(f=>f('en'));
  const en=all(body).filter(e=>e.className==='bl-up').map(e=>e.textContent);
  process.stdout.write(JSON.stringify({lis,ro,en,handlers:Object.keys(rec.h),errors:rec.errors}),()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""

LOCALE_STUB = r"""
let LOC='ro'; rec.h={};
window.AdPilot.i18n.locale=()=>LOC;
window.AdPilot.t=k=>(rec.i18n[LOC]||{})[k]||(rec.i18n.en||{})[k]||k;
window.AdPilot.on=(ev,fn)=>{(rec.h[ev]=rec.h[ev]||[]).push(fn);return ()=>{};};
"""


def _ro_form(n: int) -> str:
    if n == 1:
        return "one"
    return "few" if n == 0 or 1 <= n % 100 <= 19 else "other"


def test_billing_counts_use_plural_rules_and_the_prompt_follows_the_language(tmp_path, catalog):
    """Regression: Romanian showed '1 branduri · 1 locuri' (and '100 credite' for '100 de
    credite'); the upgrade prompt stayed in the old language after a language change."""
    summary = {"plan": "free", "status": "active", "payments_configured": True, "meters": {}, "invoices": []}
    fixtures = {"/plans": catalog, "/billing/summary": summary, "/auth/me": {"role": "owner", "permissions": []},
                "checkoutUrl": "https://checkout.stripe.com/c/pay/cs_test_1"}
    src = (DOM_STUB.replace("__FIXTURES__", json.dumps(fixtures)) + LOCALE_STUB
           + EXT.read_text(encoding="utf-8") + LOCALE_RUN)
    f = tmp_path / "billing_locale.js"
    f.write_text(src, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert "fatal" not in res, res.get("fatal")
    assert res["errors"] == [] and res["handlers"] == ["locale:changed"]
    brand = {"one": "{n} brand", "few": "{n} branduri", "other": "{n} de branduri"}
    seat = {"one": "{n} loc", "few": "{n} locuri", "other": "{n} de locuri"}
    shown = [p for p in catalog["plans"] if not p.get("custom") and (p.get("purchasable") or p["plan"] == "free")]
    assert shown
    for p in shown:
        want = (brand[_ro_form(p["brands"])].replace("{n}", str(p["brands"])) + " · "
                + seat[_ro_form(p["seats"])].replace("{n}", str(p["seats"])))
        assert want in res["lis"], (p["plan"], want, res["lis"])
    assert "1 branduri" not in " ".join(res["lis"]) and "1 locuri" not in " ".join(res["lis"])
    # the upgrade prompt is rebuilt in the new language, still exactly one
    assert len(res["ro"]) == 1 and "Vezi planurile" in res["ro"][0]
    assert len(res["en"]) == 1 and "See plans" in res["en"][0] and res["en"][0] != res["ro"][0]


def test_publishes_meter_counts_scheduled_posts(tmp_path, catalog):
    """Regression (e2e): 3 posts scheduled on the free plan read "0 of 3 · 3 left" although a
    4th post was refused; scheduled posts hold their publish until they go live."""
    res = _run(tmp_path, catalog, {"allowance": 3, "includedRemaining": 3, "remaining": 3,
                                   "scheduled": 3, "available": 0})
    assert "3 of 3 · 3 scheduled · 0 left" in res["texts"], [x for x in res["texts"] if " of " in x]
    res = _run(tmp_path, catalog, {"allowance": 3, "includedRemaining": 3, "remaining": 3})
    assert "0 of 3 · 3 left" in res["texts"]                # an older server: unchanged


def test_publishes_meter_shows_posts_scheduled_for_later_periods(tmp_path, catalog):
    """Posts going live in a later billing period count there: this period's meter
    shows them apart, so "1 scheduled · 2 left" is what this month can still use."""
    res = _run(tmp_path, catalog, {"allowance": 3, "includedRemaining": 3, "remaining": 3,
                                   "scheduled": 1, "available": 2, "scheduled_later": 3,
                                   "later": [{"scheduled": 3, "allowance": 3, "available": 0}]})
    assert "1 of 3 · 1 scheduled · 2 left · 3 more in later periods" in res["texts"], \
        [x for x in res["texts"] if " of " in x]


OVERAGE_RUN = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const texts=all(el).map(e=>e._t).filter(Boolean);
  const inputs=all(el).filter(e=>e.tagName==='INPUT');
  const cb=inputs.find(e=>e.type==='checkbox'); const cap=inputs.find(e=>e.type==='number');
  const save=all(el).find(e=>e.tagName==='BUTTON'&&e.textContent==='Save');
  const before={checked:cb?cb.checked:null,cap:cap?cap.value:null,disabled:save?save.disabled:null};
  // the 402 prompt mentions overage while it is offered but off
  nextFetch={status:402,headers:{get:k=>k==='X-AdPilot-Code'?'quota_exceeded':null}};
  await window.fetch('/generate',{method:'POST'});
  const prompt=all(body).find(e=>e.className==='bl-up');
  const p1=prompt?prompt.textContent:null;
  // an out-of-range cap is refused in the browser, nothing is sent
  cb.checked=true; cap.value='5'; save.click(); await tick();
  const badPut=rec.calls.filter(c=>c[0]==='/billing/overage'&&c[1].method==='PUT').length;
  cap.value='40'; save.click(); await tick(); await tick();
  const put=rec.calls.find(c=>c[0]==='/billing/overage'&&c[1].method==='PUT');
  nextFetch={status:402,headers:{get:k=>k==='X-AdPilot-Code'?'overage_cap_reached':null}};
  await new Promise(r=>setTimeout(r,3100));
  await window.fetch('/publish',{method:'POST'});
  const p2=(all(body).find(e=>e.className==='bl-up')||{}).textContent||null;
  process.stdout.write(JSON.stringify({texts,before,badPut,put,p1,p2,toasts:rec.toasts,errors:rec.errors}),
    ()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""


def _overage_run(tmp_path, catalog, overage, me=None):
    summary = {"plan": "business", "plan_name": "Business", "status": "active", "payments_configured": True,
               "meters": {}, "invoices": [], "overage": overage}
    saved = {**overage, "enabled": True, "cap_eur": 40}
    fixtures = {"/plans": catalog, "/billing/summary": summary, "/billing/overage": saved,
                "/auth/me": me or {"role": "owner", "permissions": []},
                "checkoutUrl": "https://checkout.stripe.com/c/pay/cs_test_1"}
    src = DOM_STUB.replace("__FIXTURES__", json.dumps(fixtures)) + EXT.read_text(encoding="utf-8") + OVERAGE_RUN
    f = tmp_path / "billing_overage.js"
    f.write_text(src, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert "fatal" not in res, res.get("fatal")
    return res


OVERAGE = {"offered": True, "eligible": True, "enabled": False, "cap_eur": None, "cap_min_eur": 10,
           "cap_max_eur": 1000, "prices_eur": {"credit": 0.15, "publish": 0.2},
           "usage": {"credits": 12, "publishes": 1, "cost_eur": 2.0, "reserved_eur": 2.0}, "currency": "EUR"}


def test_overage_panel_toggle_cap_usage_and_upgrade_prompt(tmp_path, catalog):
    res = _overage_run(tmp_path, catalog, OVERAGE)
    assert res["errors"] == []
    text = " | ".join(res["texts"])
    for s in ("Overage", "Allow overage", "Monthly spending cap (€)", "Overage this period",
              "€0.15 per extra credit · €0.20 per extra publish", "Between €10 and €1,000."):
        assert s in text, s
    assert "Credits 12 · Publishes 1 · €2" in text
    assert res["before"] == {"checked": False, "cap": "", "disabled": False}      # off by default
    assert res["badPut"] == 0 and any("between" in m[0] for m in res["toasts"])
    assert res["put"][1] == {"method": "PUT", "body": {"enabled": True, "cap_eur": 40}}
    assert ["Overage settings saved.", False] in res["toasts"]
    assert "turn on overage" in res["p1"]
    assert "overage cap is reached" in res["p2"]


def test_overage_panel_is_hidden_when_not_offered_and_read_only_without_rights(tmp_path, catalog):
    src = EXT.read_text(encoding="utf-8")
    assert "innerHTML" not in src
    res = _overage_run(tmp_path, catalog, {**OVERAGE, "enabled": True, "cap_eur": 50},
                       me={"role": "member", "permissions": ["tokens.add"]})
    assert res["before"]["checked"] is True and res["before"]["cap"] == "50" and res["before"]["disabled"] is True
    assert "€2 of €50" in " | ".join(res["texts"])


def test_enterprise_card_has_no_sso_claim_and_a_contact_link(tmp_path, catalog):
    assert catalog["contact_email"] == "contact@add-individual-solutions.com"
    res = _run(tmp_path, catalog)
    text = " | ".join(res["texts"])
    assert "SSO" not in text and "SSO" not in EXT.read_text(encoding="utf-8")
    assert "Custom price" in res["texts"] and "Custom price and limits, set by contract." in res["texts"]
    assert "Contact us" in res["texts"]
    assert any(u.startswith("mailto:contact@add-individual-solutions.com") for u in res["links"])


def test_enterprise_contact_link_is_skipped_for_a_malformed_address(tmp_path, catalog):
    res = _run(tmp_path, {**catalog, "contact_email": "x@y.zz?bcc=evil@example.com"})
    assert not any(u.startswith("mailto:") for u in res["links"])


RUN_CANCEL = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const btn=label=>all(el).filter(e=>e.tagName==='BUTTON'&&e.textContent===label);
  const texts=all(el).map(e=>e._t).filter(Boolean);
  const cancel=btn('Cancel subscription');
  if(cancel.length){cancel[0].click(); await tick(); await tick();}
  const portalCall=rec.calls.find(c=>c[0]==='/billing/portal')||null;
  process.stdout.write(JSON.stringify({texts,n:cancel.length,portalCall,assigned:rec.assigned,errors:rec.errors}),
    ()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""


def test_cancel_subscription_button_opens_the_cancel_flow(tmp_path, catalog):
    live = {"status": "active", "interval": "month", "cancelAtPeriodEnd": False, "currentPeriodEnd": 1800000000}
    res = _run(tmp_path, catalog, subscription=live, run=RUN_CANCEL)
    assert res["errors"] == [] and res["n"] == 1
    assert res["portalCall"][1] == {"method": "POST", "body": {"flow": "cancel"}}
    assert res["assigned"] == "https://billing.stripe.com/p/session/test_1"
    # already cancelled at period end: no second cancel button
    res = _run(tmp_path, catalog, subscription={**live, "cancelAtPeriodEnd": True}, run=RUN_CANCEL)
    assert res["n"] == 0 and res["portalCall"] is None


def test_studio_labels_match_the_legal_labels():
    """The withdrawal link uses the statutory label; the cancel button keeps the
    wording the confirmation emails point to."""
    from adpilot import company, legal_mail

    src = EXT.read_text(encoding="utf-8")
    for lang, label in company.WITHDRAW_LABEL.items():
        assert label.replace("'", "\\'") in src, lang
    for lang in ("en", "ro", "el", "fr", "de"):
        assert lang in legal_mail._T
    for label in ("Cancel subscription", "Anulează abonamentul", "Ακύρωση συνδρομής",
                  "Résilier l\\'abonnement", "Abonnement kündigen"):
        assert label in src


RUN_VAT = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const texts=()=>all(el).map(e=>e._t).filter(Boolean);
  const gross=texts();
  const cb=all(el).find(e=>e.tagName==='INPUT'&&e.type==='checkbox');
  cb.checked=true; (cb.listeners.change||[]).forEach(f=>f({}));
  await tick();
  const net=texts();
  process.stdout.write(JSON.stringify({gross,net,errors:rec.errors}),()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""


def test_billing_view_shows_vat_inclusive_prices_like_the_landing(tmp_path, catalog):
    """Consumers see the gross price for their country with the landing's own sentence;
    the business switch (the landing's label) shows net prices and the reverse-charge
    sentence. Regression: the Billing view showed only net prices."""
    res = _run(tmp_path, catalog, run=RUN_VAT)
    assert res["errors"] == []
    gross, net = " | ".join(res["gross"]), " | ".join(res["net"])
    assert "€34.51 " in res["gross"] and "incl. VAT" in res["gross"]          # Creator 29 x 1.19
    assert "Business customer: show prices excl. VAT" in res["gross"]
    assert "Prices include 19% VAT (Cyprus)." in gross and "calculated at checkout" in gross
    assert "€29 " in res["net"] and "excl. VAT" in res["net"] and "€34.51 " not in res["net"]
    assert "Prices exclude VAT. With a valid VAT ID" in net


def test_billing_view_falls_back_to_the_net_note_without_vat_data(tmp_path, catalog):
    old = {k: v for k, v in catalog.items() if k != "vat"}
    res = _run(tmp_path, old)
    assert "Prices exclude VAT; VAT is added at checkout for your country." in res["texts"]
    assert "€29 " in res["texts"]


RUN_TEXTS = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const v=rec.views[0]; const el=new El('div');
  v.render(el); await tick(); await tick();
  const texts=all(el).map(e=>e._t).filter(Boolean);
  process.stdout.write(JSON.stringify({texts,errors:rec.errors}),()=>process.exit(0));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}),()=>process.exit(0));});
"""


def test_trial_allowance_line_shows_only_while_the_trial_is_capped(tmp_path, catalog):
    sub = {"plan": "agency", "status": "trialing", "interval": "month", "cancel_at_period_end": False}
    res = _run(tmp_path, catalog, subscription=sub, run=RUN_TEXTS,
               extra={"plan": "agency", "plan_name": "Agency", "status": "trialing",
                      "trial": {"capped": True, "credits_cap": 150, "publishes_cap": 30,
                                "ends_at": "2027-01-15T00:00:00+00:00"}})
    assert "Trial allowance: 150 credits and 30 publishes until your first payment" in res["texts"]
    assert not res["errors"]
    res = _run(tmp_path, catalog, subscription=sub, run=RUN_TEXTS, extra={"trial": {"capped": False}})
    assert not any(x.startswith("Trial allowance") for x in res["texts"])
    res = _run(tmp_path, catalog, run=RUN_TEXTS)                        # an older server: no trial field
    assert not any(x.startswith("Trial allowance") for x in res["texts"])
