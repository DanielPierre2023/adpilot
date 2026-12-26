"""The Twin Studio view (static/ext/47-twin.js): registers against the extension API with
five complete string tables, builds DOM without innerHTML, talks to the /twins routes the
backend serves, and keeps the studio register (Greek never says brand/social)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "adpilot" / "api" / "static" / "ext" / "47-twin.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_twin_extension_registers_with_all_languages(tmp_path):
    src = SRC.read_text(encoding="utf-8")
    assert ".innerHTML" not in src and "eval(" not in src and "new Function" not in src
    stub = """
const rec={views:[],i18n:{},styles:0};
function el(tag){return {tag,children:[],style:{},attrs:{},dataset:{},classList:{add(){},remove(){}},
  setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);return c;},
  addEventListener(){},querySelector(){return null;},querySelectorAll(){return [];}};}
global.document={readyState:'complete',head:el('head'),body:el('body'),documentElement:{lang:'en'},getElementById:()=>null,
  createElement:el,createElementNS:(ns,t)=>el(t),createTextNode:(t)=>({text:t}),addEventListener(){},querySelector:()=>null};
document.head.appendChild=(c)=>{rec.styles++;return c;};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, safeUrl:(u)=>u, api:async()=>({}), on(){},
  registerView:(v)=>{rec.views.push({id:v.id,label:v.label,icon:v.icon,order:v.order});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec["views"] == [{"id": "twin", "label": "tw.nav", "icon": "twin", "order": 20}]
    assert rec["styles"] == 1
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    assert len(keys) >= 100
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))
        for k in keys:                                     # placeholders agree with English
            assert sorted(re.findall(r"\{\w+\}", d[k])) == sorted(re.findall(r"\{\w+\}", langs["en"][k])), (lang, k)
        assert all(str(v).strip() for v in d.values()), lang
    # every key the script asks for exists, including the ones built from data
    from adpilot import twin
    from adpilot.twin import scripts as ts
    from adpilot.video import captions

    used = {k for k in re.findall(r"T\('(tw\.[a-zA-Z.]+)'", src) if not k.endswith('.')} | {"tw.nav"}
    used |= {f"tw.st.{s}" for s in twin.STATUSES} | {f"tw.sst.{s}" for s in ts.STATUSES}
    used |= {f"tw.rung.{r}" for r in ts.RUNGS} | {f"tw.l.{l}" for l in twin.LANGS}
    used |= {f"tw.cap.{c}" for c in captions.STYLES} | {"tw.cap.off"}
    assert used <= keys, used - keys
    # the Greek table never uses the English words the glossary forbids
    el = " ".join(langs["el"].values()).lower()
    assert "brand" not in el and "social" not in el and "domain" not in el and "κατανομ" not in el
    # the routes the backend serves, and the uploads it accepts
    for path in ("'/twins'", "'/twins/scripts'", "'/twins/scripts/' + enc(", "'/consent'", "'/looks'", "'/voice'",
                 "'/render'", "'/translate'", "'/media/upload'", "'/media/upload-video'", "'/jobs/' + enc("):
        assert path in src, path
    # no provider or model name reaches the browser
    low = src.lower()
    for v in ("wavespeed", "heygen", "minimax", "elevenlabs", "openai", "infinitetalk", "omni-human"):
        assert v not in low, v


def test_twin_view_follows_the_glass_rules():
    src = SRC.read_text(encoding="utf-8")
    assert ".tw>.tw-sub{color:var(--ink)" in src                                 # text on the scene: full ink
    assert re.search(r"\.tw-card\{background:var\(--panel\);border:1px solid var\(--glass-b\)", src)
    assert not re.search(r"(?<![-\w])color:var\(--accent\)", src)             # accent is a fill, accent text is --accent2
    assert "@media (max-width:640px)" in src and ".tw{max-width:none}" in src
    assert "#fff" not in src and "#000" not in src                              # tokens only


def test_twin_view_is_bundled_with_its_rail_icon():
    html = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    assert re.search(r"^\s+twin:'<", html, re.M)                                # _EXT_ICONS.twin
    from adpilot.api import routes_static

    bundle = routes_static.extensions_bundle()[0].decode("utf-8")
    assert "AP.registerView({ id: 'twin'" in bundle


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_ro_editor_matches_narration_keys_and_credits(tmp_path):
    """Use the production JS helpers without a network or a provider."""
    from adpilot.twin import scripts

    src = SRC.read_text(encoding="utf-8")
    helpers = src[src.index("  function sceneSeconds("):src.index("  function drawScript(")]
    lines = ["Micro 3.", "micro trei.", "Ştiri la pupitru", "Știri la pupitru", "micro.ro",
             "Micro 3-lea", "Micro 3,5", "Micro 3/4", "Micro 30", "Mă plimb prin MICRO 3."]
    scenes = [{"text": t} for t in lines[:4]]
    rec = dict(language="ro", rung="standard", scenes=scenes)
    estimate = scripts.estimate(rec, {})
    credits = {"avatar_per_block": {"standard": estimate["per_block"]},
               "speech_per_1k": {"economy": estimate["speech_per_1k"]}}
    program = ("var S = {cat: {credits: " + json.dumps(credits) + "}};\n"
               + helpers + "\nconst lines = " + json.dumps(lines) + ";\n"
               + "const rec = " + json.dumps(rec) + ";\n"
               + """const spoken = lines.map(t=>roSpeech(t));
const ro = localEstimate(rec);
rec.language = 'en';
const en = localEstimate(rec);
rec.language = 'ro';
rec.scenes[0].current = true;
const mixed = localEstimate(rec);
console.log(JSON.stringify({spoken, ro, en, mixed}));
""")
    path = tmp_path / "estimate.js"
    path.write_text(program, encoding="utf-8")
    result = json.loads(subprocess.check_output(["node", str(path)], text=True, timeout=15))
    assert result["spoken"] == [scripts.spoken_text(rec, {"text": t}) for t in lines]
    assert result["ro"]["credits"] == estimate["credits"]
    assert result["en"]["credits"] == scripts.estimate(dict(rec, language="en"), {})["credits"]
    assert result["mixed"]["credits"] == scripts.estimate(dict(rec, scenes=scenes[1:]), {})["credits"]
