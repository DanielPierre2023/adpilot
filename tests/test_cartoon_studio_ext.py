"""The Cartoon studio view (static/ext/37-cartoon.js): registers against the extension API
with five complete string tables, builds DOM without innerHTML, names every style and
status the backend has, and its stylesheet is served."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_video_pipeline import env  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "adpilot" / "api" / "static" / "ext" / "37-cartoon.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_cartoon_extension_registers_with_all_languages(tmp_path):
    src = SRC.read_text(encoding="utf-8")
    assert ".innerHTML" not in src and "eval(" not in src and "new Function" not in src
    stub = """
const rec={views:[],i18n:{},links:[]};
function el(tag){return {tag,children:[],style:{},attrs:{},dataset:{},classList:{add(){},remove(){}},
  setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);return c;},
  addEventListener(){},querySelector(){return null;},querySelectorAll(){return [];}};}
global.document={readyState:'complete',head:el('head'),body:el('body'),documentElement:{lang:'en'},getElementById:()=>null,
  createElement:el,createElementNS:(ns,t)=>el(t),createTextNode:(t)=>({text:t}),addEventListener(){},querySelector:()=>null};
document.head.appendChild=(c)=>{rec.links.push(c.rel+' '+c.href);return c;};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, safeUrl:(u)=>u, api:async()=>({}),
  registerView:(v)=>{rec.views.push({id:v.id,label:v.label,icon:v.icon,order:v.order});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec["views"] == [{"id": "cartoon", "label": "ct.nav", "icon": "cartoon", "order": 28}]
    assert rec["links"] == ["stylesheet /static/cartoon.css"]
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))
        for k in keys:                                     # placeholders agree with English
            assert sorted(re.findall(r"\{\w+\}", d[k])) == sorted(re.findall(r"\{\w+\}", langs["en"][k])), (lang, k)
        assert all(str(v).strip() for v in d.values()), lang
    used = {k for k in re.findall(r"T\('(ct\.[a-zA-Z.]+)'", src) if not k.endswith('.')} | {"ct.nav"}
    from adpilot.video import cartoon

    used |= {f"ct.style.{s}" for s in cartoon.STYLES} | {f"ct.m.look.{s}" for s in cartoon.MASCOT_STYLES}
    used |= {f"ct.st.{s}" for s in ("queued", "running", "ready", "failed")} | {"ct.tab.still", "ct.tab.mascots"}
    assert used <= keys, used - keys
    # the studio's style list is the backend's
    m = re.search(r"var STYLES = \[([^\]]+)\]", src)
    assert m and [x.strip(" '") for x in m.group(1).split(",")] == list(cartoon.STYLES)
    # the Greek table says "μάρκα", never the English word
    assert "brand" not in " ".join(langs["el"].values()).lower()
    assert "'/cartoon/stills'" in src and "'/mascots/cast'" in src and "cartoon_trial" in src


def test_cartoon_stylesheet_is_served_and_the_bundle_registers_the_view(env):
    r = env["cust"].get("/static/cartoon.css")
    assert r.status_code == 200 and "text/css" in r.headers["content-type"] and ".ct-result" in r.text
    drop = r.text[r.text.index(".ct-drop{"):r.text.index("}", r.text.index(".ct-drop{"))]
    assert "display:flex" in drop and "flex-direction:column" in drop and "min-height:" in drop
    assert "@media (max-width:480px)" in r.text and ".ct-chip.on" in r.text and ".ct-pose.on" in r.text
    b = env["cust"].get("/app/extensions.js")
    assert b.status_code == 200 and "AP.registerView({ id: 'cartoon'" in b.text
