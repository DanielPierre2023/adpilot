"""Studio guidance after the customer failure report: the Cartoon pack opens results and
recent stills in a lightbox and explains itself with a "How to use" card; Brand memory
shows an example and a hint under every field and parses competitor lines in every form
a client types (chips show what was understood); the Competitor radar, Markets and
Compliance tabs carry an intro card and an honest, actionable empty state; Ads & analytics
says where its data comes from and leads to Settings when no ad account is connected.

The extensions run in node against a tiny fake DOM (tests/studio_fake_dom.js or the stubs
of the sibling ext tests); the pure competitor parser is unit-tested through AP."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_agency_studio_ext import FAKE_DOM as AGENCY_DOM
from tests.test_i18n_greek_terms import LATIN
from tests.test_i18n_register import INFORMAL
from tests.test_intelligence_studio_ext import DOM as INTEL_DOM

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "adpilot" / "api" / "static" / "ext"
CARTOON = EXT / "37-cartoon.js"
CARTOON_CSS = ROOT / "adpilot" / "api" / "static" / "cartoon.css"
INTEL = EXT / "60-intelligence.js"
INTEL_CSS = EXT / "60-intelligence.css"
AGENCY = EXT / "40-agency.js"
LANGS = ["en", "ro", "el", "fr", "de"]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _node(code: str, tmp_path: Path, name: str = "run.js") -> dict:
    f = tmp_path / name
    f.write_text(code, encoding="utf-8")
    p = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert "fatal" not in out, out.get("fatal")
    return out


def _register_offenders(table: dict, lang: str) -> list:
    return [f"{k}: {v}" for k, v in table.items() if any(re.search(p, v) for p in INFORMAL[lang])]


# ------------------------------------------------------------------ Cartoon: lightbox + how-to
CARTOON_STUB = r"""
const path=require('path');
const {makeDom}=require(path.join(%(root)r,'tests/studio_fake_dom.js'));
const document=makeDom(); global.document=document;
document.getElementById=(id)=>document.querySelector('#'+id);
document.createElementNS=(ns,t)=>document.createElement(t);
const store={};
const rec={i18n:{},views:{},toasts:[],calls:[]};
const RUNS=[
  {id:'r1',status:'ready',style:'comic',prompt:'the mug tells a joke',credits:3,watermark:false,result:{url:'https://cdn.test/one.png'}},
  {id:'r2',status:'ready',style:'anime',prompt:'',credits:3,watermark:true,result:{url:'https://cdn.test/two.png'}},
  {id:'r3',status:'failed',style:'flat',credits:0,error:'engine busy'}];
const CAT={in_plan:true,available:true,credits:3,styles:['flat','comic','anime','clay','watercolour','pixel','toon3d','sticker','storybook'],
  aspects:['1:1','9:16'],trial:null,mascots:{in_plan:true,available:true,credits:5,poses:4,limit_per_brand:2,styles:['Fiction','Auto']}};
global.window={document,localStorage:{getItem:k=>(k in store?store[k]:null),setItem:(k,v)=>{store[k]=String(v);}},AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast:(m)=>rec.toasts.push(String(m)),
  safeUrl:(u)=>/^https:/.test(String(u||''))?String(u):'',
  api:async(p,o)=>{rec.calls.push(p); if(p==='/brands') return [{slug:'acme',name:'Acme'}];
    if(p.indexOf('/cartoon/runs')===0) return {runs:RUNS,catalog:CAT,mascots:[]}; return {};},
  registerView:(v)=>{rec.views[v.id]=v;return true;},
}};
const AdPilot=window.AdPilot, localStorage=window.localStorage;
const tick=()=>new Promise(r=>setTimeout(r,0));
"""

CARTOON_SCENARIO = r"""
(async()=>{
  const out={};
  const host=document.createElement('div'); document.body.appendChild(host);
  await rec.views.cartoon.render(host);
  for(let i=0;i<8;i++) await tick();
  const howto=host.querySelector('.ct-howto');
  out.howto=!!howto;
  out.steps=host.querySelectorAll('.ct-steps li').map(li=>li.textContent);
  out.cost=howto.querySelector('.ct-note').textContent;
  out.howtoBeforeTabs=host.querySelector('.ct').childNodes.indexOf(howto) < host.querySelector('.ct').childNodes.indexOf(host.querySelector('.ct-tabs'));
  const toggle=howto.querySelector('.ct-how-head button');
  out.toggleBefore=toggle.textContent; out.expandedBefore=toggle.getAttribute('aria-expanded');
  toggle.click();
  out.hiddenAfter=howto.querySelector('.ct-how-body').style.display; out.stored=('ct.howto' in store)?'stored':'none'; out.toggleAfter=toggle.textContent;
  // recent stills: the pictures are buttons, no new-tab links
  const thumbs=host.querySelectorAll('.ct-thumb-btn');
  out.thumbs=thumbs.length;
  out.blankLinks=host.querySelectorAll('a').filter(a=>a.getAttribute('target')==='_blank').length;
  thumbs[0].focus(); thumbs[0].click();
  let lb=document.querySelector('.ct-lb');
  out.role=lb.getAttribute('role'); out.modal=lb.getAttribute('aria-modal'); out.label=lb.getAttribute('aria-label');
  out.src1=lb.querySelector('img').src; out.caption1=lb.querySelector('.ct-lb-cap').textContent;
  out.count1=lb.querySelector('.ct-lb-bar').textContent;
  out.focusInside=lb.contains(document.activeElement)&&document.activeElement.tagName==='BUTTON';
  out.download1=lb.querySelector('a').getAttribute('download'); out.dlHref=lb.querySelector('a').href;
  document.body.dispatch('keydown',{key:'ArrowRight'});
  out.src2=lb.querySelector('img').src; out.caption2=lb.querySelector('.ct-lb-cap').textContent;
  document.body.dispatch('keydown',{key:'ArrowRight'});                 // wraps: the failed run has no picture
  out.src3=lb.querySelector('img').src;
  document.body.dispatch('keydown',{key:'ArrowLeft'});
  out.src4=lb.querySelector('img').src;
  document.body.dispatch('keydown',{key:'Escape'});
  out.closedByEsc=!document.querySelector('.ct-lb'); out.focusBack=document.activeElement===thumbs[0];
  // the backdrop closes, the box does not
  thumbs[1].click(); lb=document.querySelector('.ct-lb');
  lb.querySelector('.ct-lb-box').dispatch('click'); out.openAfterBoxClick=!!document.querySelector('.ct-lb');
  lb.dispatch('click'); out.closedByBackdrop=!document.querySelector('.ct-lb');
  // the Close button and the Open buttons
  const open=host.querySelectorAll('button').filter(b=>b.textContent==='Open');
  out.openButtons=open.length;
  open[0].click(); lb=document.querySelector('.ct-lb');
  lb.querySelectorAll('button').find(b=>b.textContent==='Close').click();
  out.closedByButton=!document.querySelector('.ct-lb');
  out.keysUsed=[...new Set([...%(src)r.matchAll(/T\('(ct\.(?:how|lb)\.[a-zA-Z0-9.]+)'/g)].map(m=>m[1]))].sort();
  out.i18n=rec.i18n;
  process.stdout.write(JSON.stringify(out));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}));});
"""


def test_cartoon_lightbox_and_how_to_card(tmp_path):
    src = CARTOON.read_text(encoding="utf-8")
    code = CARTOON_STUB % {"root": str(ROOT)} + src + CARTOON_SCENARIO % {"src": src}
    out = _node(code, tmp_path)
    # the how-to card: four steps, the catalog's credit weights (never a price), collapsible and remembered
    assert out["howto"] and out["howtoBeforeTabs"]
    assert len(out["steps"]) == 4 and out["steps"][0].startswith("Choose the brand")
    assert out["cost"] == "A still reserves 3 credits; a mascot is drawn once for 5 credits."
    assert out["toggleBefore"] == "Hide steps" and out["expandedBefore"] == "true"
    assert out["hiddenAfter"] == "none" and out["toggleAfter"] == "Show steps"
    assert out["stored"] == "none"        # the state stays in memory: no browser storage key to disclose
    # recent stills open in the lightbox, not in a new tab
    assert out["thumbs"] == 2 and out["blankLinks"] == 0 and out["openButtons"] == 2
    assert out["role"] == "dialog" and out["modal"] == "true" and out["label"] == "Still preview"
    assert out["src1"] == "https://cdn.test/one.png" and "Comic book" in out["caption1"] and "the mug tells a joke" in out["caption1"]
    assert "3 credits" in out["caption1"] and "1 of 2" in out["count1"] and out["focusInside"]
    assert out["download1"] == "cartoon-r1.png" and out["dlHref"] == "https://cdn.test/one.png"
    # arrows walk the stills that have a picture and wrap around; the caption follows
    assert out["src2"] == "https://cdn.test/two.png" and "Anime" in out["caption2"] and "Watermarked" in out["caption2"]
    assert out["src3"] == "https://cdn.test/one.png" and out["src4"] == "https://cdn.test/two.png"
    # Esc, the backdrop and the Close button close it; focus returns to the opener
    assert out["closedByEsc"] and out["focusBack"]
    assert out["openAfterBoxClick"] and out["closedByBackdrop"] and out["closedByButton"]
    # every new string exists in the five languages, with the same placeholders
    for k in out["keysUsed"]:
        for lang in LANGS:
            assert k in out["i18n"][lang], (lang, k)
            assert sorted(re.findall(r"\{\w+\}", out["i18n"][lang][k])) == sorted(re.findall(r"\{\w+\}", out["i18n"]["en"][k])), (lang, k)
    assert {"ct.how.title", "ct.how.cost", "ct.lb.prev", "ct.lb.next", "ct.lb.close"} <= set(out["keysUsed"])
    for lang in LANGS:                                                     # the steps are built as 'ct.how.' + k
        assert {"ct.how.s1", "ct.how.s2", "ct.how.s3", "ct.how.s4"} <= set(out["i18n"][lang]), lang


def test_cartoon_lightbox_styles_fit_a_phone_and_use_theme_tokens():
    css = CARTOON_CSS.read_text(encoding="utf-8")
    assert ".ct-lb{position:fixed;inset:0" in css and "var(--scrim)" in css
    assert "width:min(920px,100%)" in css and ".ct-lb-box img{display:block;max-width:100%" in css
    assert ".ct-thumb-btn{" in css and "cursor:zoom-in" in css and ".ct-steps{" in css
    assert "@media (max-width:480px){.ct-lb{padding:0}" in css
    # no fixed width wider than the viewport in the new rules
    for w in re.findall(r"(?<![-\w])width:(\d+)px", css):
        assert int(w) <= 390, w
    src = CARTOON.read_text(encoding="utf-8")
    assert "target: '_blank'" not in src                                   # stills open in the lightbox
    assert "role: 'dialog', 'aria-modal': 'true'" in src and "ArrowLeft" in src and "ArrowRight" in src


# ------------------------------------------------------------------ Brand memory: the competitor parser
PARSER_STUB = r"""
const path=require('path');
const {makeDom}=require(path.join(%(root)r,'tests/studio_fake_dom.js'));
const document=makeDom(); global.document=document; document.getElementById=()=>null;
const AP={i18n:{add(){}}, t:k=>k, on(){return ()=>{};}, registerView(){return true;}, registerCardAction(){return true;}, api:async()=>({}), toast(){}, safeUrl:u=>u};
global.window={AdPilot:AP,document};
"""


def test_competitor_lines_parse_in_every_form_a_client_types(tmp_path):
    cases = [
        "Acme | acme.com | 123456789", "Acme | acme.com", "acme.com", "https://www.acme.com/", "Acme, acme.com",
        "HTTP://Shop.Globex.co.uk/products?x=1", "J.Crew | jcrew.com", "   ", "Initech", "www.initech.com | 42",
        "Acme Inc., acme.com, 777", "|  |", "https://user@m.example.org:8443/x",
    ]
    code = PARSER_STUB % {"root": str(ROOT)} + INTEL.read_text(encoding="utf-8") + r"""
const out={exposed:typeof AP.parseCompetitorLines==='function'};
out.all=AP.parseCompetitorLines(%s.join('\n'));
out.one=%s.map(l=>AP.parseCompetitorLines(l));
process.stdout.write(JSON.stringify(out));
""" % (json.dumps(cases), json.dumps(cases))
    out = _node(code, tmp_path)
    assert out["exposed"]
    one = out["one"]
    assert one[0] == [{"name": "Acme", "domain": "acme.com", "page_id": "123456789"}]
    assert one[1] == [{"name": "Acme", "domain": "acme.com", "page_id": ""}]
    assert one[2] == [{"name": "Acme", "domain": "acme.com", "page_id": ""}]              # name derived from the domain
    assert one[3] == [{"name": "Acme", "domain": "acme.com", "page_id": ""}]              # scheme, www and path stripped
    assert one[4] == [{"name": "Acme", "domain": "acme.com", "page_id": ""}]              # comma works too
    assert one[5] == [{"name": "Globex", "domain": "shop.globex.co.uk", "page_id": ""}]   # generic label skipped for the name
    assert one[6] == [{"name": "J.Crew", "domain": "jcrew.com", "page_id": ""}]           # a dotted name stays the name
    assert one[7] == [] and one[11] == []                                                 # blank lines vanish
    assert one[8] == [{"name": "Initech", "domain": "", "page_id": ""}]
    assert one[9] == [{"name": "Initech", "domain": "initech.com", "page_id": "42"}]
    assert one[10] == [{"name": "Acme Inc.", "domain": "acme.com", "page_id": "777"}]
    assert one[12] == [{"name": "Example", "domain": "m.example.org", "page_id": ""}]     # credentials and port dropped
    assert len(out["all"]) == 11 and all(set(c) == {"name", "domain", "page_id"} for c in out["all"])
    assert all(c["name"] for c in out["all"])                                            # the backend needs a name


# ------------------------------------------------------------------ Intelligence views: hints, chips, empty states
INTEL_SCENARIO = r"""
(async()=>{
  const AP=window.AdPilot, out={};
  AP.emit('brand:changed',{slug:'acme',name:'Acme'});
  const links=root=>root.els().filter(e=>e.tagName==='A').map(a=>a.attrs.href);
  const render=async(id)=>{const el=new El('div'); rec.views[id].render(el); for(let i=0;i<6;i++) await tick(); return el;};

  // Brand memory: an example and a hint under every field, chips for the competitors
  let mem=await render('ip-memory');
  const areas=mem.els().filter(e=>e.tagName==='TEXTAREA'||e.tagName==='INPUT'&&e.attrs.type==='text');
  out.placeholders=areas.map(e=>e.attrs.placeholder||'');
  out.hints=mem.els().filter(e=>e.className==='ip-hint').length;
  out.chips0=mem.querySelector('.ip-chips').textContent;
  const comps=areas.find(e=>(e.attrs.placeholder||'').indexOf('acme.com')>=0);
  comps.value='https://www.initech.com/\nHooli\n';
  (comps.listeners.input||[]).forEach(f=>f({target:comps}));
  out.chips1=mem.querySelector('.ip-chips').els().filter(e=>e.className.indexOf('ip-chip')===0).map(e=>[e.className,e.textContent]);
  byText(mem,'common.save').click(); for(let i=0;i<4;i++) await tick();
  out.put=(rec.calls.filter(c=>c.m==='PUT').pop()||{}).body;

  // Radar: intro card; empty states that say why
  RESP['GET /memory/acme']=Object.assign({},MEM,{competitors:[]});
  RESP['GET /radar/acme']={ad_library:false,gaps:{},scan:null};
  let radar=await render('ip-radar');
  out.r0={text:radar.textContent,links:links(radar)};
  RESP['GET /memory/acme']=Object.assign({},MEM,{competitors:[{name:'Globex',domain:'globex.test',page_id:''}]});
  RESP['GET /radar/acme']={ad_library:false,gaps:{},scan:{errors:['globex.test: not a public site'],ads:[],clusters:[],scanned_at:1765000000}};
  radar=await render('ip-radar');
  out.r1={text:radar.textContent,links:links(radar)};
  RESP['GET /memory/acme']=Object.assign({},MEM,{competitors:[{name:'Globex',domain:'',page_id:''}]});
  RESP['GET /radar/acme']={ad_library:false,gaps:{},scan:{errors:[],ads:[],clusters:[],scanned_at:1765000000}};
  radar=await render('ip-radar');
  out.r2={text:radar.textContent,links:links(radar)};
  RESP['GET /memory/acme']=Object.assign({},MEM,{competitors:[{name:'Globex',domain:'globex.test',page_id:'5'}]});
  RESP['GET /radar/acme']={ad_library:true,gaps:{},scan:{errors:['Ad Library rate limit reached; try again later'],ads:[],clusters:[],scanned_at:1765000000}};
  radar=await render('ip-radar');
  out.r3={text:radar.textContent,links:links(radar)};

  // Markets and Compliance: intro cards and actionable empty states
  const mk=await render('ip-markets');
  out.mk={text:mk.textContent,links:links(mk)};
  const comp=await render('ip-compliance');
  out.comp={text:comp.textContent,links:links(comp)};
  out.errors=rec.errors;
  out.i18n=rec.i18n;
  process.stdout.write(JSON.stringify(out));
})().catch(e=>{process.stdout.write(JSON.stringify({fatal:String(e&&e.stack||e)}));});
"""


def test_intelligence_views_explain_themselves_and_their_empty_states(tmp_path):
    out = _node(INTEL_DOM + INTEL.read_text(encoding="utf-8") + INTEL_SCENARIO, tmp_path)
    assert out["errors"] == []
    # every memory field has an example; a hint under each one and under the tone / regulated groups
    assert all(out["placeholders"]), out["placeholders"]
    assert any("Acme | acme.com | 123456789" in p for p in out["placeholders"])
    assert out["hints"] == 11            # voice, tone, claims, disclaimers, banned, competitors, products, style, markets, regulated + the chips' lead-in
    assert out["chips0"].startswith("Understood as:") and "Globex · globex.test · Page 123" in out["chips0"]
    assert out["chips1"] == [["ip-chip ok", "Initech · initech.com"], ["ip-chip warn", "Hooli · no website — the radar cannot read it"]]
    assert out["put"]["competitors"] == [{"name": "Initech", "domain": "initech.com", "page_id": ""},
                                         {"name": "Hooli", "domain": "", "page_id": ""}]
    # radar: the intro and the reason behind an empty panel
    r0, r1, r2, r3 = out["r0"], out["r1"], out["r2"], out["r3"]
    for r in (r0, r1, r2, r3):
        assert "What the radar does" in r["text"] and "Meta Ad Library" in r["text"]
    assert "Nothing to scan yet" in r0["text"] and "#ext-ip-memory" in r0["links"]
    assert "globex.test could not be read: not a public website" in r1["text"] and "Last scan" in r1["text"] and "0 items" in r1["text"]
    assert "No scan yet." not in r1["text"] and "not a public site" not in r1["text"]
    assert "listed without a website" in r2["text"] and "#ext-ip-memory" in r2["links"]
    assert "could not be queried this time: Ad Library rate limit reached" in r3["text"]
    assert "#ext-ip-memory" not in r3["links"]                                      # competitors are fine: no detour
    # markets and compliance
    assert "What this tab does" in out["mk"]["text"] and "never converted" in out["mk"]["text"]
    assert "No variants yet" in out["mk"]["text"] and "#studio" in out["mk"]["links"]
    assert "The pre-publish gate" in out["comp"]["text"] and "Brand memory" in out["comp"]["text"]
    assert "Paste a text and press Check copy" in out["comp"]["text"] and "#ext-ip-memory" in out["comp"]["links"]
    # the new ip.* keys are in all five languages with matching placeholders
    new = [k for k in out["i18n"]["en"] if re.match(r"ip\.(m\.\w+\.(ph|hint)|m\.comp\.|r\.(intro|why|toMemory|last)|x\.(intro|empty|toStudio)|k\.(intro|toMemory|empty))", k)]
    assert len(new) >= 40
    for lang in LANGS:
        for k in new:
            assert k in out["i18n"][lang], (lang, k)
            assert sorted(re.findall(r"\{\w+\}", out["i18n"][lang][k])) == sorted(re.findall(r"\{\w+\}", out["i18n"]["en"][k])), (lang, k)


def test_intelligence_css_has_hints_chips_and_link_buttons():
    css = INTEL_CSS.read_text(encoding="utf-8")
    assert ".ip-hint{display:block" in css and ".ip-chips{display:flex;flex-wrap:wrap" in css
    assert "a.ip-btn{text-decoration:none}" in css and ".ip-intro p{" in css
    src = INTEL.read_text(encoding="utf-8")
    assert "if (!Object.isFrozen(AP)) AP.parseCompetitorLines = parseCompetitorLines;" in src
    assert "not a public site$" in src                                         # the site reader's error is translated


# ------------------------------------------------------------------ Ads & analytics: where the data comes from
def _ads_run(tmp_path: Path, accounts: dict, report: dict, name: str) -> dict:
    api = {"/ads/accounts": accounts, "/ads/report": report, "/brands": [{"slug": "acme", "name": "Acme"}],
           "/agency/clients": {"enabled": False, "clients": []}, "/approvals": {"approvals": []}}
    code = AGENCY_DOM + "const API=" + json.dumps(api) + r""";
const rec={i18n:{},views:[],panels:[]};
global.console={error:(...a)=>errors.push(a.map(String).join(' ')),log(){}};
window.AdPilot={
  esc:s=>s, t:k=>(rec.i18n.en||{})[k]||k, toast:()=>{},
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}, locale:()=>'en'},
  api:(path)=>{ const k=path.split('?')[0]; return k in API ? Promise.resolve(API[k]) : Promise.reject(new Error('no '+path)); },
  registerView:v=>{rec.views.push(v);return true;}, registerSettingsPanel:p=>{rec.panels.push(p);return true;}, registerCardAction:()=>true,
};
""" + AGENCY.read_text(encoding="utf-8") + r"""
const host=new El('div'); rec.views.find(v=>v.id==='ag-ads').render(host);
setTimeout(()=>{
  const all=[]; (function walk(e){ e.children.forEach(c=>{ all.push(c); walk(c); }); })(host);
  const text=e=>{ const parts=[]; (function w(x){ if(x._text) parts.push(x._text); x.children.forEach(w); })(e); return parts.join(' '); };
  const intro=host.children[0];
  const links=all.filter(e=>e.tagName==='A').map(a=>({href:a.attrs.href,text:text(a)}));
  const intel={en:rec.i18n.en};
  process.stdout.write(JSON.stringify({errors, introText:text(intro), paras:intro.children.filter(c=>c.tagName==='P').length, links,
    order:host.children.map(c=>text(c.children[0])), i18n:rec.i18n}));
},60);
"""
    return _node(code, tmp_path, name)


def test_ads_view_says_where_the_data_comes_from_and_leads_to_settings(tmp_path):
    nothing = _ads_run(tmp_path, {"networks": [{"network": "meta", "display": "Meta Ads", "available": True, "in_plan": True,
                                                "connect": "/connect/meta_ads/start", "connection": None}]},
                       {"totals": {}, "series": [], "creatives": [], "campaigns": []}, "nothing.js")
    assert nothing["errors"] == []
    assert nothing["order"][0] == "Where the data comes from" and nothing["order"][1] == "Ads & analytics"
    t = nothing["introText"]
    assert "Settings → Ad accounts & spend caps" in t and "several times a day" in t and "hourly while a campaign is active" in t
    assert "7-day frequency" in t and "click-through rate" in t and "cost per conversion" in t        # the real fatigue reasons
    assert "Ask mode" in t and "Autopilot" in t and "created paused" in t
    assert nothing["paras"] >= 5
    assert {"href": "#settings", "text": "Connect an ad account"} in nothing["links"]
    assert "ADPILOT_" not in t and "daily" not in t.lower().replace("daily budget", "")   # no env names, no invented cadence

    connected = _ads_run(tmp_path, {"networks": [{"network": "meta", "display": "Meta Ads", "available": True, "in_plan": True,
                                                  "connection": {"ready": True}}]},
                         {"totals": {}, "series": [], "creatives": [], "campaigns": []}, "connected.js")
    assert connected["errors"] == []
    assert not [l for l in connected["links"] if l["href"] == "#settings"]
    assert "Connected — figures appear after the first campaign" in connected["introText"]

    # the intro strings exist in all five languages, same keys, and keep each language's register
    keys = sorted(k for k in connected["i18n"]["en"] if k.startswith("ag.adsIntro."))
    assert len(keys) == 8
    for lang in LANGS:
        assert sorted(k for k in connected["i18n"][lang] if k.startswith("ag.adsIntro.")) == keys, lang
    for lang in ("ro", "el", "fr", "de"):
        table = {k: connected["i18n"][lang][k] for k in keys}
        assert not _register_offenders(table, lang), (lang, _register_offenders(table, lang))
    greek = " ".join(connected["i18n"]["el"][k] for k in keys)
    assert not LATIN.search(greek)
    for lang in LANGS:
        for k in keys:
            assert "ADPILOT_" not in connected["i18n"][lang][k] and "$" not in connected["i18n"][lang][k]


def test_ads_intro_is_the_only_change_to_the_agency_file_outside_the_shared_table():
    src = AGENCY.read_text(encoding="utf-8")
    body = src[src.index("function renderAds(host)"):src.index("function drawReport(")]
    assert "'ag.adsIntro.title'" in body and body.count("'ag.adsIntro.connect':") == 5
    assert "behavior: 'smooth'" not in src and "href: '#settings'" in body
    assert "ext-set-ag-adaccounts" in body                                      # scrolls to the ad-accounts panel
