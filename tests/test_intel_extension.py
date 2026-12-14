"""The engine-intel studio extension: parses, keeps all five i18n tables in sync,
registers its view/panel through window.AdPilot, and escapes what it renders."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext" / "40-intel.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

_STUB = r"""
const rec={i18n:{},views:[],panels:[],handlers:{},err:null};
function mk(tag){const e={tag,children:[],style:{},className:'',textContent:'',_html:'',
  appendChild(c){this.children.push(c);return c;},addEventListener(){},setAttribute(){},focus(){},
  set innerHTML(v){this._html=v;}, get innerHTML(){return this._html;}};return e;}
global.document={createElement:mk,head:mk('head')};
global.console={error:(...a)=>{rec.err=a.map(String).join(' ');}};
global.window={AdPilot:{
  esc:(s)=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
  safeUrl:(u)=>/^https?:/.test(String(u||''))||String(u||'').startsWith('/')?String(u):'',
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast:()=>{},
  on:(ev,fn)=>{rec.handlers[ev]=fn;return ()=>{};},
  registerView:(v)=>{rec.views.push(v);return true;},
  registerSettingsPanel:(p)=>{rec.panels.push(p);return true;},
  api:async(path)=>{ if(path==='/auth/me') return {platformAdmin:true};
    if(path==='/intel/router') return {routes:{draft:['fal<img>']},configured:{'fal<img>':false}};
    if(path==='/intel/llm-usage') return {calls:2,tokens_in:10,tokens_out:5,usd:0.01,usd_byo:0};
    throw new Error('nope'); },
}};
"""


def _run(tmp_path, tail: str) -> dict:
    f = tmp_path / "run.js"
    f.write_text(_STUB + "\n(function(){\n" + EXT.read_text(encoding="utf-8") + "\n})();\n" + tail)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_extension_parses():
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


def test_registers_and_i18n_in_sync(tmp_path):
    res = _run(tmp_path, r"""
setTimeout(()=>{process.stdout.write(JSON.stringify({err:rec.err,views:rec.views.map(v=>v.id),
  panels:rec.panels.map(p=>p.id),label:rec.views[0].label,
  keys:Object.fromEntries(Object.entries(rec.i18n).map(([l,d])=>[l,Object.keys(d).sort()])),
  on:Object.keys(rec.handlers)}));},0);
""")
    assert res["err"] is None
    assert res["views"] == ["site-intel"] and res["panels"] == ["intel-engines"]
    assert res["label"] == "intel.view" and res["on"] == ["brand:changed"]
    keys = res["keys"]
    assert sorted(keys) == ["de", "el", "en", "fr", "ro"]
    for lang in keys:
        assert keys[lang] == keys["en"], lang


def test_settings_panel_escapes_provider_names(tmp_path):
    res = _run(tmp_path, r"""
const host=document.createElement('div');
rec.panels[0].render(host).then(()=>{
  const tbl=host.children[1]; const html=tbl.children.map(r=>r.innerHTML).join('');
  process.stdout.write(JSON.stringify({note:host.children[0].textContent, html, usage:host.children[2].textContent}));
});
""")
    assert "<img>" not in res["html"] and "fal&lt;img&gt;" in res["html"]
    assert "only the platform admin" in res["note"]
    assert "2 calls" in res["usage"]
    assert "<b>Drafts</b>" in res["html"]          # a task's label, not its internal id


def test_settings_panel_renders_nothing_for_tenants(tmp_path):
    """The engines panel is an operator surface: a workspace owner, editor or viewer
    (no platformAdmin on /auth/me) gets an empty host — no engine ids, no key status,
    no cost line — even when the API would answer."""
    res = _run(tmp_path, r"""
window.AdPilot.api=async(path)=>{ if(path==='/auth/me') return {platformAdmin:false, role:'owner'};
  if(path==='/intel/router') return {routes:{typography:['i4','i1'],draft:['i9<b>']}};
  if(path==='/intel/llm-usage') return {calls:2,tokens_in:10,tokens_out:5};
  throw new Error('nope'); };
const host=document.createElement('div');
rec.panels[0].render(host).then(()=>{
  process.stdout.write(JSON.stringify({n:host.children.length}));
});
""")
    assert res["n"] == 0


def test_settings_panel_renders_nothing_when_identity_is_unknown(tmp_path):
    res = _run(tmp_path, r"""
window.AdPilot.api=async(path)=>{ if(path==='/auth/me') throw new Error('401');
  return {routes:{draft:['i1']}}; };
const host=document.createElement('div');
rec.panels[0].render(host).then(()=>{ process.stdout.write(JSON.stringify({n:host.children.length})); });
""")
    assert res["n"] == 0


def test_every_routing_task_has_a_label(tmp_path):
    from adpilot.providers.router import TASKS

    res = _run(tmp_path, r"""
setTimeout(()=>{process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(rec.i18n)
  .map(([l,d])=>[l,Object.keys(d).filter(k=>k.startsWith('intel.task.'))]))));},0);
""")
    for lang, keys in res.items():
        assert sorted(keys) == sorted(f"intel.task.{t}" for t in TASKS), lang


def test_no_eval_or_inline_handlers():
    src = EXT.read_text(encoding="utf-8")
    assert not re.search(r"\beval\s*\(|new Function|\bon[a-z]+\s*=\s*['\"]", src)
    # every innerHTML assignment is built from AP.esc()
    for m in re.finditer(r"innerHTML\s*=\s*([^;]+);", src):
        assert "AP.esc(" in m.group(1), m.group(0)


def test_grids_and_form_fit_a_phone_screen():
    """Grid column floors are clamped to the container (min(Npx,100%)) so the view
    does not overflow at 390px; form labels and inputs may shrink."""
    src = EXT.read_text(encoding="utf-8")
    assert not re.search(r"minmax\(\s*\d+px", src), "fixed-pixel minmax floor overflows narrow screens"
    assert "minmax(min(" in src
    assert ".ix-form label{min-width:0}" in src
