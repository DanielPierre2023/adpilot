"""The placements studio extension (ext/40-placements.js): parses, registers a card
action, ships all five UI languages with the same keys, and never writes HTML."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext" / "40-placements.js"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


@node
def test_extension_parses():
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


def test_extension_builds_dom_without_html_sinks():
    src = EXT.read_text(encoding="utf-8")
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                 "onclick=", "setAttribute('on"):
        assert sink not in src, sink
    # every URL put into the page goes through AP.safeUrl
    assert len(re.findall(r"\.src\s*=", src)) == len(re.findall(r"\.src\s*=\s*(?:AP\.safeUrl|u\b)", src))


@node
def test_extension_registers_with_all_languages(tmp_path):
    stub = r"""
const rec={i18n:{},actions:[]};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>k, toast:()=>{}, api:()=>Promise.reject(new Error('no network')), safeUrl:(u)=>u,
  registerCardAction:(a)=>{rec.actions.push(a);return true;},
}};
"""
    run = stub + EXT.read_text(encoding="utf-8") + r"""
const a=rec.actions[0];
const keys={}; Object.keys(rec.i18n).forEach(l=>keys[l]=Object.keys(rec.i18n[l]).sort());
process.stdout.write(JSON.stringify({id:a.id,label:a.label,fn:typeof a.onClick,keys}));
"""
    f = tmp_path / "run.js"
    f.write_text(run)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["id"] == "placements" and res["label"] == "xpl.action" and res["fn"] == "function"
    assert sorted(res["keys"]) == ["de", "el", "en", "fr", "ro"]
    en = res["keys"]["en"]
    assert "xpl.apply" in en and all(res["keys"][lang] == en for lang in res["keys"])
