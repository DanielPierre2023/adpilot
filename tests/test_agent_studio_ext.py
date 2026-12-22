"""The Agent side panel (static/ext/49-agent.js): registers through AdPilot.registerSidePanel
with five complete string tables (identical keys), builds DOM without innerHTML, loads its
versioned stylesheet, and its stylesheet follows the Machine design system."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "adpilot" / "api" / "static" / "ext" / "49-agent.js"
CSS = ROOT / "adpilot" / "api" / "static" / "ext" / "49-agent.css"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_agent_panel_registers_with_all_languages(tmp_path):
    src = SRC.read_text(encoding="utf-8")
    assert ".innerHTML" not in src and "eval(" not in src and "new Function" not in src
    stub = """
const rec={panels:[],i18n:{},styles:[],events:[]};
function el(tag){return {tag,children:[],style:{},attrs:{},dataset:{},classList:{add(){},remove(){},toggle(){}},
  setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);return c;},removeChild(){},
  addEventListener(){},querySelector(){return null;},querySelectorAll(){return [];}, get firstChild(){return null;}};}
global.document={readyState:'complete',head:el('head'),body:el('body'),documentElement:{lang:'en'},getElementById:()=>null,
  createElement:el,createTextNode:(t)=>({text:t}),addEventListener(){},querySelector:()=>null};
document.head.appendChild=(c)=>{rec.styles.push(c.href);return c;};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);},locale:()=>'en'},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, api:async()=>({}), on(ev){rec.events.push(ev);}, hint:()=>null, examples:()=>null,
  cssHref:(p)=>p+'?v=abc',
  registerSidePanel:(p)=>{rec.panels.push({id:p.id,label:p.label,icon:p.icon,order:p.order,render:typeof p.render});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec["panels"] == [{"id": "agent", "label": "ag2.nav", "icon": "spark", "order": 90, "render": "function"}]
    assert rec["styles"] == ["/static/ext/49-agent.css?v=abc"]
    assert set(rec["i18n"]) == {"en", "ro", "el", "fr", "de"}
    keys = set(rec["i18n"]["en"])
    for lang, table in rec["i18n"].items():
        assert set(table) == keys, lang
        assert all(str(v).strip() for v in table.values()), lang
    assert {"ag2.nav", "ag2.ask", "ag2.ask.h", "ag2.ctx", "ag2.ctx.h", "ag2.empty"} <= keys
    assert set(rec["events"]) == {"view:changed", "brand:changed", "selection:changed", "locale:changed"}
    assert CSS.exists()


def test_agent_panel_follows_the_machine_design_system():
    css = CSS.read_text(encoding="utf-8")
    assert "var(--fm)" in css and "var(--fb)" in css                         # Space Mono labels, Hanken body
    assert not re.search(r"(?<![-\w])color:var\(--accent\)", css)             # accent is a fill, accent text is --accent2
    assert "@media (max-width:900px)" in css                                  # phone width
    assert ".ag2-composer{flex:none" in css and ".ag2-thread{flex:1 1 0" in css and "overflow-y:auto" in css   # the thread scrolls, the composer stays at the bottom
    src = SRC.read_text(encoding="utf-8")
    assert "AP.examples(" in src and "hint(key + '.h'" in src                  # every field gets a hint
