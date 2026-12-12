"""The agency studio extension (static/ext/40-agency.js): parses, keeps the five
languages in sync, never uses innerHTML / inline handlers / eval, and renders its
views and settings panels against stubbed API responses in node (a minimal fake DOM)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext" / "40-agency.js"

FAKE_DOM = r"""
const texts=[]; const errors=[];
function El(tag){ this.tagName=String(tag).toUpperCase(); this.children=[]; this.attrs={}; this.listeners={};
  this.style={}; this.parentNode=null; this._text=''; this.value=''; this.checked=false; this.selected=false;
  const self=this; this.classList={add(c){self.className=((self.className||'')+' '+c).trim();},
    contains(c){return (' '+(self.className||'')+' ').indexOf(' '+c+' ')>=0;}}; }
El.prototype.appendChild=function(c){ c.parentNode=this; this.children.push(c); return c; };
El.prototype.removeChild=function(c){ this.children=this.children.filter(x=>x!==c); c.parentNode=null; return c; };
Object.defineProperty(El.prototype,'firstChild',{get(){return this.children[0]||null;}});
El.prototype.remove=function(){ if(this.parentNode) this.parentNode.removeChild(this); };
El.prototype.setAttribute=function(k,v){ this.attrs[k]=String(v); if(k==='id') this.id=String(v); };
El.prototype.addEventListener=function(ev,fn){ (this.listeners[ev]=this.listeners[ev]||[]).push(fn); };
El.prototype.dispatchEvent=function(){ return true; };
El.prototype.querySelector=function(){ return null; };
Object.defineProperty(El.prototype,'textContent',{get(){return this._text;},set(v){this._text=String(v); texts.push(this._text);}});
Object.defineProperty(El.prototype,'innerHTML',{set(v){ errors.push('innerHTML used'); }});
const byId={};
global.document={head:new El('head'),createElement:t=>new El(t),createElementNS:(ns,t)=>new El(t),
  createTextNode:t=>{ texts.push(String(t)); const e=new El('#text'); e._text=String(t); return e; },
  getElementById:id=>byId[id]||null};
global.window={location:{origin:'https://app.test',hostname:'app.test',assign(){}}};
global.Event=function(n){this.type=n;};
global.navigator={clipboard:{writeText:()=>Promise.resolve()}};
"""


def _node():
    if not shutil.which("node"):
        pytest.skip("node not installed")


def test_extension_parses_and_follows_the_rules():
    _node()
    src = EXT.read_text(encoding="utf-8")
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    code = re.sub(r"//[^\n]*", "", src)
    assert ".innerHTML" not in code and "eval(" not in code and "new Function" not in code
    assert not re.search(r"""['"]on[a-z]+=""", code)            # no inline handler attributes


def test_extension_renders_views_and_panels(tmp_path):
    _node()
    api = {
        "/agency/clients": {"enabled": True, "clients": [{"id": "c_1", "name": "<b>Acme</b>", "brands": ["acme"],
                                                         "requireApproval": True}]},
        "/brands": [{"slug": "acme", "name": "Acme"}],
        "/approvals": {"approvals": [{"id": "ap_1", "title": "<img src=x>", "brand": "acme", "status": "pending",
                                      "version": 1, "items": 2, "createdAt": "2026-12-01T00:00:00Z"}]},
        "/ads/report": {"totals": {"EUR": {"spend": 12.5, "impressions": 1000, "clicks": 20, "conversions": 2,
                                           "revenue": 40}},
                        "series": [{"date": "2026-12-01", "currency": "EUR", "spend": 5, "clicks": 8},
                                   {"date": "2026-12-02", "currency": "EUR", "spend": 7.5, "clicks": 12}],
                        "creatives": [{"headline": "H", "status": "active", "currency": "EUR",
                                       "metrics": {"impressions": 1000, "ctr": 0.02, "spend": 12.5, "cpa": 6.25},
                                       "fatigue": ["ctr_decay"]}],
                        "campaigns": [{"id": "ac_0123456789abcdef", "brand": "acme", "objective": "traffic",
                                       "status": "paused", "currency": "EUR", "dailyBudget": 20, "totals": {}}]},
        "/ads/accounts": {"networks": [{"network": "meta", "display": "Meta Ads", "available": True, "in_plan": True,
                                        "connect": "/connect/meta_ads/start",
                                        "connection": {"ready": True, "adAccounts": [{"id": "act_1", "name": "A",
                                                                                      "currency": "EUR"}],
                                                       "pages": [{"id": "p", "name": "P"}], "pixels": [],
                                                       "selected": {"ad_account_id": "act_1", "page_id": "p"}}}]},
        "/ads/settings": {"currency": "EUR", "maxDailyPerLaunch": 50, "maxDailyTotal": 100, "maxMonthly": 1000,
                          "mode": "ask"},
        "/agency/whitelabel": {"enabled": True, "branding": {"name": "Agency", "accent": "#112233"}},
        "/agency/domains": {"domains": [{"hostname": "review.agency.test", "status": "pending",
                                         "verification": {"txt_name": "_cf.review", "txt_value": "abc"}}]},
        "/account/api-keys": {"enabled": True, "scopes": ["read", "generate"],
                              "keys": [{"id": "k", "name": "ci", "prefix": "adp_1", "scopes": ["read"]}]},
    }
    run = FAKE_DOM + "const API=" + json.dumps(api) + r""";
const rec={i18n:{},views:[],panels:[]};
global.console={error:(...a)=>errors.push(a.map(String).join(' ')),log(){}};
window.AdPilot={
  esc:s=>s, t:k=>(rec.i18n.en||{})[k]||k, toast:()=>{},
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}, locale:()=>'en'},
  api:(path)=>{ const k=path.split('?')[0]; return k in API ? Promise.resolve(API[k]) : Promise.reject(new Error('no '+path)); },
  registerView:v=>{rec.views.push(v);return true;},
  registerSettingsPanel:p=>{rec.panels.push(p);return true;},
  registerCardAction:()=>true,
};
""" + EXT.read_text(encoding="utf-8") + r"""
const hosts=[];
rec.views.forEach(v=>{ const host=new El('div'); hosts.push(host); v.render(host); });
rec.panels.forEach(p=>{ const wrap=new El('div'); wrap.id='ext-set-'+p.id; const host=new El('div'); wrap.appendChild(host); p.render(host); });
setTimeout(()=>{
  const langs=Object.keys(rec.i18n).sort();
  const keysets=langs.map(l=>Object.keys(rec.i18n[l]).sort().join(','));
  process.stdout.write(JSON.stringify({langs, same:keysets.every(k=>k===keysets[0]), n:keysets[0].split(',').length,
    views:rec.views.map(v=>v.id), panels:rec.panels.map(p=>p.id), errors,
    sawUnsafe:texts.some(t=>t.indexOf('<img src=x>')>=0), sawName:texts.some(t=>t.indexOf('<b>Acme</b>')>=0)}));
},50);
"""
    f = tmp_path / "run.js"
    f.write_text(run, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["errors"] == [], res["errors"]
    assert res["langs"] == ["de", "el", "en", "fr", "ro"] and res["same"] and res["n"] > 80
    assert res["views"] == ["ag-clients", "ag-ads"]
    assert res["panels"] == ["ag-adaccounts", "ag-whitelabel", "ag-apikeys"]
    # untrusted values are rendered as text nodes, never parsed as markup
    assert res["sawUnsafe"] and res["sawName"]
