"""Studio extension 60-intelligence.js: served assets, CSP-friendly source, i18n parity
for all five languages, and a run in node against a recording AdPilot stub with a tiny
fake DOM (assigning innerHTML throws) — score badge on generated cards, the fix panel,
one-click copy fixes, approval feedback and the four views."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext"
JS = EXT / "60-intelligence.js"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_assets_are_served_and_bundled(client):
    css = client.get("/static/ext/60-intelligence.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    # tone sliders: teal accent, a centre tick, a compact width and a value line per row
    assert ".ip-tone input[type=range]" in css.text and "accent-color:var(--accent)" in css.text
    assert ".ip-tones{max-width:560px}" in css.text and ".ip-tone .ip-tone-v" in css.text
    js = client.get("/static/ext/60-intelligence.js")
    assert js.status_code == 200 and js.headers["content-type"].startswith("text/javascript")
    bundle = client.get("/app/extensions.js").text
    assert "registerView({ id: 'ip-memory'" in bundle and ".ip-badge{" not in bundle     # css stays out of the JS bundle


def test_source_is_csp_friendly_and_never_writes_html():
    src = JS.read_text()
    assert not re.search(r"\.(inner|outer)HTML\b|insertAdjacentHTML\s*\(", src)
    assert not re.search(r"\beval\s*\(|new\s+Function\s*\(|document\.write", src)
    assert not re.search(r"""setAttribute\(\s*['"]on""", src) and not re.search(r"\.on[a-z]+\s*=", src)
    assert "target: '_blank', rel: 'noopener noreferrer'" in src        # external links can't reach window.opener


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_node_check():
    r = subprocess.run(["node", "--check", str(JS)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


DOM = r"""
const rec={i18n:{},views:{},actions:{},toasts:[],calls:[],errors:[],handlers:{}};
global.console={error:(...a)=>{rec.errors.push(a.map(String).join(' '));},log:()=>{}};
class Txt{constructor(t){this.text=String(t);this.parentNode=null;} get textContent(){return this.text;}}
class El{
  constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.attrs={};this.listeners={};
    this.className='';this.style={};this.dataset={};this._t='';this.parentNode=null;this.value='';this.checked=false;this.disabled=false;}
  set innerHTML(v){throw new Error('innerHTML used');}
  get innerHTML(){throw new Error('innerHTML used');}
  appendChild(c){if(c.parentNode)c.parentNode.removeChild(c);c.parentNode=this;this.children.push(c);return c;}
  removeChild(c){this.children=this.children.filter(x=>x!==c);c.parentNode=null;return c;}
  remove(){if(this.parentNode)this.parentNode.removeChild(this);}
  get firstChild(){return this.children[0]||null;}
  setAttribute(k,v){this.attrs[k]=String(v);if(k==='id')this.id=String(v);}
  getAttribute(k){return this.attrs[k];}
  addEventListener(e,f){(this.listeners[e]=this.listeners[e]||[]).push(f);}
  click(){(this.listeners.click||[]).forEach(f=>f({target:this}));}
  get textContent(){return this._t+this.children.map(c=>c.textContent).join('');}
  set textContent(v){this.children=[];this._t=String(v);}
  els(){const out=[];const walk=e=>{e.children.forEach(c=>{if(c instanceof El){out.push(c);walk(c);}});};walk(this);return out;}
  querySelector(sel){const cls=sel.replace(/^\./,'');return this.els().find(e=>e.className.split(' ').includes(cls))||null;}
}
const head=new El('head'), body=new El('body'), docListeners={};
global.document={head,body,createElement:t=>new El(t),createTextNode:t=>new Txt(t),
  addEventListener:(e,f)=>{(docListeners[e]=docListeners[e]||[]).push(f);},
  getElementById:id=>[head,body].concat(head.els(),body.els()).find(e=>e.id===id)||null,
  querySelectorAll:sel=>sel==='#results .card'?(global.__cards||[]):[]};
function card(){const c=new El('div');c.className='card';const w=new El('div');w.className='imgwrap';c.appendChild(w);
  const hl=new El('div');hl.className='hl';c.appendChild(hl);const pt=new El('div');pt.className='pt';c.appendChild(pt);return c;}
const SCORE={score:62,grade:'fair',mode:'copy',breakdown:{hook:{score:40},offer:{score:70},cta:{score:90}},
  issues:[{component:'hook',severity:'high',message:'<img src=x onerror=alert(1)>'}],
  fixes:[{id:'copy:shorten',kind:'shorten_copy',label:'Use the shorter copy',copy:{headline:'Short & sharp'}}]};
const MEM={version:3,voice:'Warm',tone:{formal:20,playful:70,bold:50,emotional:50,modern:80},
  approved_claims:[{text:'Vegan',evidence:'Catalog 42',product:'Bag',market:'DE',valid_until:'2030-06-30'}],disclaimers:[{text:'T&Cs apply',markets:['DE','AT']}],banned_words:['cheap'],
  competitors:[{name:'Globex',domain:'globex.test',page_id:'123'}],product_refs:[{name:'Bag',notes:'tote',asset_id:'img_1'}],
  style_refs:[{note:'Pastel'}],markets:['DE'],regulated_categories:['finance'],
  winning_patterns:[{kind:'angle',value:'proof',lift:1.4}],avoid_patterns:[{kind:'cta',value:'buy now'}],learning:true};
const RESP={
  'POST /score/variant':SCORE,'POST /memory/acme/feedback':{ok:true},'GET /memory/acme':MEM,
  'GET /memory/acme/versions':{versions:[{version:3},{version:2,updatedBy:'a@x.test'}]},
  'PUT /memory/acme?expected_version=3':MEM,
  'GET /radar/acme':{ad_library:false,gaps:{angle:[{value:'proof',competitors:2,brand:0,status:'they_own'}],summary:{open_angles:['price']}},
    scan:{errors:[],clusters:[{label:'Proof ads',angle:'proof',ads:[0],insight:'They lead with reviews'}],
      ads:[{id:'9',page_name:'Globex',titles:['<b>T</b>'],bodies:['Body'],snapshot_url:'javascript:alert(1)',angle:'proof',hook:'question',offer:'none',source:'meta_ad_library'}]}},
  'POST /radar/acme/beat':{brief_id:'br_0123456789abcdef',brief:'Counter: lead with price',counter:{}},
  'GET /expand/markets':{markets:[{market:'DE',name:'Germany',language_name:'German',example_price:'1.234,50 €'}]},
  'GET /shield/status':{c2pa:{enabled:false},markets:['DE'],categories:['health','finance']},
  'GET /shield/flags':{networks:[{network:'tiktok',api_flag:true,metadata_label:false}]},
};
global.window={__variants:[],AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast:(m)=>rec.toasts.push(String(m)),
  safeUrl:(u,kind)=>/^https?:/i.test(String(u||''))||(kind==='img'&&/^data:image\//.test(String(u||'')))?String(u):'',
  api:async(path,o)=>{o=o||{};const m=(o.method||'GET').toUpperCase();rec.calls.push({m,path,body:o.body});
    const r=RESP[m+' '+path];if(r===undefined){const e=new Error('no stub '+m+' '+path);e.status=404;throw e;}return JSON.parse(JSON.stringify(r));},
  on:(ev,fn)=>{(rec.handlers[ev]=rec.handlers[ev]||[]).push(fn);return ()=>{};},
  emit:(ev,d)=>{(rec.handlers[ev]||[]).forEach(f=>f(d));},
  registerView:(v)=>{rec.views[v.id]=v;return true;},
  registerCardAction:(a)=>{rec.actions[a.id]=a;return true;},
}};
const tick=()=>new Promise(r=>setTimeout(r,0));
const find=(root,pred)=>root.els().find(pred);
const byText=(root,t)=>find(root,e=>e.tagName==='BUTTON'&&e.textContent===t);
"""

SCENARIO = r"""
(async()=>{
  const AP=window.AdPilot, out={};
  out.views=Object.keys(rec.views).filter(k=>k.startsWith('ip-')).sort();
  out.action=!!rec.actions['ip-score'];
  out.css=!!document.getElementById('ip-css');
  const keys=l=>Object.keys(rec.i18n[l]||{}).filter(k=>k.startsWith('ip.')).sort().join('|');
  out.langs=['en','ro','el','fr','de'].map(keys);

  AP.emit('brand:changed',{slug:'acme',name:'Acme'});
  const v={platform:'meta',ad_copy:{headline:'Long headline',primary_text:'P',cta:'Shop',
    extra:{image:'data:image/png;base64,'+'A'.repeat(5000),image_id:'img_1',angle:'proof',language:'de'}}};
  global.__cards=[card()]; window.__variants=[v];
  AP.emit('adset:generated',{brand:'acme',variants:[v]});
  for(let i=0;i<5;i++) await tick();
  const sc=rec.calls.find(c=>c.path==='/score/variant');
  out.scoreBody=sc&&sc.body;
  const badge=global.__cards[0].querySelector('.ip-badge');
  out.badge=badge&&{cls:badge.className,text:badge.textContent};

  badge.click();
  const drawer=document.getElementById('ip-drawer');
  out.drawerText=drawer&&drawer.textContent;
  byText(drawer,'Apply').click();
  for(let i=0;i<5;i++) await tick();
  out.hl=global.__cards[0].querySelector('.hl').textContent;
  out.variantHeadline=v.ad_copy.headline;
  out.rescored=rec.calls.filter(c=>c.path==='/score/variant').length;

  const d2=document.getElementById('ip-drawer');
  byText(d2,'Approve').click();
  for(let i=0;i<3;i++) await tick();
  const fb=rec.calls.find(c=>c.path==='/memory/acme/feedback');
  out.feedback=fb&&fb.body;

  const mem=new El('div'); rec.views['ip-memory'].render(mem);
  for(let i=0;i<6;i++) await tick();
  byText(mem,'common.save').click();
  for(let i=0;i<4;i++) await tick();
  const put=rec.calls.find(c=>c.m==='PUT');
  out.put=put&&put.body;

  const radar=new El('div'); rec.views['ip-radar'].render(radar);
  for(let i=0;i<6;i++) await tick();
  out.radarText=radar.textContent;
  out.radarLinks=radar.els().filter(e=>e.tagName==='A').length;
  byText(radar,'Beat this ad').click();
  for(let i=0;i<4;i++) await tick();
  out.beatBody=(rec.calls.find(c=>c.path==='/radar/acme/beat')||{}).body;
  out.radarAfter=radar.textContent.includes('Counter: lead with price');

  const mk=new El('div'); rec.views['ip-markets'].render(mk);
  for(let i=0;i<4;i++) await tick();
  out.marketsText=mk.textContent;
  const comp=new El('div'); rec.views['ip-compliance'].render(comp);
  for(let i=0;i<4;i++) await tick();
  out.compText=comp.textContent;
  out.errors=rec.errors;
  process.stdout.write(JSON.stringify(out));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}));});
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_extension_runs_against_the_api_stub(tmp_path):
    f = tmp_path / "run.js"
    f.write_text(DOM + JS.read_text() + SCENARIO)
    p = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert "fatal" not in out, out.get("fatal")
    assert out["errors"] == []
    assert out["views"] == ["ip-compliance", "ip-markets", "ip-memory", "ip-radar"] and out["action"] and out["css"]
    assert out["langs"][0] and len(set(out["langs"])) == 1                     # same ip.* keys in EN/RO/EL/FR/DE

    body = out["scoreBody"]
    assert body["brand"] == "acme" and body["language"] == "de"
    assert body["variant"]["ad_copy"]["extra"] == {"image_id": "img_1", "angle": "proof", "language": "de"}
    assert "base64" not in json.dumps(body)                                    # inline image bytes never re-uploaded
    assert out["badge"]["cls"] == "ip-badge fair" and "62" in out["badge"]["text"]

    assert "<img src=x onerror=alert(1)>" in out["drawerText"]                 # rendered as text, not markup
    assert out["hl"] == "Short & sharp" and out["variantHeadline"] == "Short & sharp"
    assert out["rescored"] == 2
    assert out["feedback"]["verdict"] == "approved" and out["feedback"]["variant"]["ad_copy"]["headline"] == "Short & sharp"

    put = out["put"]
    assert put["approved_claims"] == [dict(text="Vegan", evidence="Catalog 42", product="Bag", market="DE", valid_until="2030-06-30")]
    assert put["disclaimers"] == [{"text": "T&Cs apply", "markets": ["DE", "AT"]}]
    assert put["competitors"] == [{"name": "Globex", "domain": "globex.test", "page_id": "123"}]
    assert put["product_refs"] == [{"name": "Bag", "notes": "tote", "asset_id": "img_1"}]
    assert put["tone"]["modern"] == 80 and put["banned_words"] == ["cheap"] and put["regulated_categories"] == ["finance"]
    assert put["winning_patterns"][0]["value"] == "proof" and put["learning"] is True

    assert "<b>T</b>" in out["radarText"] and "Meta Ad Library is not connected" in out["radarText"]
    assert out["radarLinks"] == 0                                              # javascript: snapshot URL dropped
    assert out["beatBody"] == {"ad_id": "9"} and out["radarAfter"]
    assert "DE" in out["marketsText"]
    assert "tiktok" in out["compText"] and "XMP marking only" in out["compText"]
