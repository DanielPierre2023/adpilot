"""The Engagement view (static/ext/48-engage.js): registers against the extension API with
five complete string tables, builds DOM without innerHTML, talks to the scorecard and
comment-to-DM routes the backend serves, and keeps the studio register (Greek never says
brand/social)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "adpilot" / "api" / "static" / "ext" / "48-engage.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_engage_extension_registers_with_all_languages(tmp_path):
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
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);},locale:()=>'en'},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, safeUrl:(u)=>u, api:async()=>({}), on(){}, hint:()=>null, confirm:async()=>true,
  registerView:(v)=>{rec.views.push({id:v.id,label:v.label,icon:v.icon,order:v.order});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec["views"] == [{"id": "engage", "label": "eg.nav", "icon": "chart", "order": 22}]
    assert rec["styles"] == 1
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    assert len(keys) >= 150
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))
        for k in keys:                                     # placeholders agree with English
            assert sorted(re.findall(r"\{\w+\}", d[k])) == sorted(re.findall(r"\{\w+\}", langs["en"][k])), (lang, k)
        assert all(str(v).strip() for v in d.values()), lang
    # every key the script asks for exists, including the ones built from server data
    from adpilot.publish import comment_dm as dm
    from adpilot.score import scorecard as sc

    used = {k for k in re.findall(r"T\('(eg\.[a-zA-Z.+_]+)'", src) if not k.endswith('.')} | {"eg.nav"}
    used |= {f"eg.sc.tier.{t}" for t in ("excellent", "strong", "around", "below", "unscored")}
    used |= {f"eg.sc.size.{t}" for _, t in sc.SIZE_TIERS} | {"eg.sc.size.starting"}
    used |= {f"eg.sc.basis.{b.basis}" for b in sc.BENCH.values()}
    used |= {f"eg.sc.lever.{k}" for k in ("post_more", "lift_engagement", "add_network", "rebalance", "add_figures",
                                          "keep_going", "need_followers")}
    used |= {f"eg.sc.reason.{r}" for r in ("permission", "plan", "no_insights", "no_token", "error")}
    used |= {f"eg.sc.src.{s}" for s in ("api", "manual", "api+manual", "none")}
    used |= {f"eg.sc.based.{b}" for b in ("engagement_cadence_spread", "engagement_spread", "cadence_spread", "none")}
    used |= {f"eg.dm.o.{o}" for o in dm.OFFERS} | {f"eg.dm.lm.{m}" for m in dm.LINK_MODES}
    used |= {f"eg.dm.st.{s}" for s in ("active", "paused", "needs_permission", "needs_reconnect")}
    used |= {f"eg.dm.n.{c}" for c in dm.NOTE_CODES}
    assert used <= keys, used - keys
    # the Greek table never uses the English words the glossary forbids
    el = " ".join(langs["el"].values()).lower()
    assert "brand" not in el and "social" not in el and "domain" not in el
    # the routes the backend serves
    for path in ("'/publish/scorecard?brand='", "'/publish/scorecard/manual'", "'/publish/dm-flows?brand='",
                 "'/publish/dm-flows/preview'", "'/publish/dm-flows/' + enc(", "'/run'", "'/publish/posts?brand='", "'/brands'"):
        assert path in src, path
    # no env variable name reaches the browser
    assert "ADPILOT_" not in src and "META_DM_SCOPES" not in src


def test_engage_view_follows_the_glass_rules():
    src = SRC.read_text(encoding="utf-8")
    assert ".eg>.eg-sub{color:var(--ink)" in src                                 # text on the scene: full ink
    assert re.search(r"\.eg-card\{background:var\(--panel\);border:1px solid var\(--glass-b\)", src)
    assert not re.search(r"(?<![-\w])color:var\(--accent\)", src)             # accent is a fill, accent text is --accent2
    assert "@media (max-width:640px)" in src and ".eg{max-width:none}" in src
