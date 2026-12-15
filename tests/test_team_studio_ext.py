"""The Campaign OS studio view (static/ext/46-team.js): registers against the extension API
with five complete string tables, builds DOM without innerHTML, talks to the /team routes
the backend serves, and its strings keep the studio register (Greek says μάρκα)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "adpilot" / "api" / "static" / "ext" / "46-team.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_team_extension_registers_with_all_languages(tmp_path):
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
    assert rec["views"] == [{"id": "team", "label": "tm.nav", "icon": "team", "order": 19}]
    assert rec["styles"] == 1
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    assert len(keys) >= 120
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))
        for k in keys:                                     # placeholders agree with English
            assert sorted(re.findall(r"\{\w+\}", d[k])) == sorted(re.findall(r"\{\w+\}", langs["en"][k])), (lang, k)
        assert all(str(v).strip() for v in d.values()), lang
        assert len(d["tm.days"].split(",")) == 7, lang
    # every key the script asks for exists, including the ones built from data
    from adpilot.campaign_os import benchmarks as B
    from adpilot.campaign_os import team

    used = {k for k in re.findall(r"T\('(tm\.[a-zA-Z.]+)'", src) if not k.endswith('.')} | {"tm.nav"}
    used |= {f"tm.role.{r}" for _, r in team.STEPS} | {f"tm.step.{k}" for k, _ in team.STEPS}
    used |= {f"tm.in.{i}" for i in team.INTENTS} | {f"tm.in.{i}.d" for i in team.INTENTS}
    used |= {f"tm.pil.{k}" for k, _ in B.PILLAR_SHARES} | {f"tm.arc.{a}" for a in B.HOOK_ARCHETYPES}
    used |= {f"tm.wk.{a}" for a in set(team.ARCS)} | {f"tm.st.{s}" for s in team.STATUSES}
    used |= {f"tm.o.{o}" for o in ("awareness", "traffic", "leads", "sales", "subscriptions", "engagement", "app_installs")}
    used |= {f"tm.f.{x}" for x in ("image", "video", "carousel", "story")}
    from adpilot.campaign_os import production

    used |= {f"tm.prod.is.{x}" for x in production.ITEM_STATUSES} | {f"tm.prod.engine.{x}" for x in production.ENGINES}
    used |= {f"tm.prod.tier.{x}" for x in production.TIERS} | {"tm.prod.approvedToast", "tm.prod.redoToast"}
    assert used <= keys, used - keys
    # the Greek table says μάρκα, never the English word
    el = " ".join(langs["el"].values()).lower()
    assert "brand" not in el and "social" not in el
    # the routes the backend serves
    for path in ("'/team/profile'", "'/team/run'", "'/team/plans'", "'/team/plans/' + enc(", "'/adopt'",
                 "'/production'", "'/production' + tail", "'/items/' + enc(", "'/approve'"):
        assert path in src, path
    assert "AP.safeUrl(url)" in src and "AP.safeUrl(img)" in src                 # produced media goes through the URL guard
    assert "window.switchView('ext-calendar')" in src          # adoption leads to the Calendar
    assert "{ method: 'PATCH', body: body, quiet: true }" in src  # edits go through PATCH /team/plans/{id}


def test_team_view_follows_the_glass_rules():
    src = SRC.read_text(encoding="utf-8")
    assert ".tm>.tm-sub{color:var(--ink)" in src                                 # text on the scene: full ink
    assert re.search(r"\.tm-card\{background:var\(--panel\);border:1px solid var\(--glass-b\)", src)
    assert not re.search(r"(?<![-\w])color:var\(--accent\)", src)             # accent is a fill, accent text is --accent2
    assert "@media (max-width:640px)" in src and ".tm{max-width:none}" in src
    assert "#fff" not in src and "#000" not in src                              # tokens only
