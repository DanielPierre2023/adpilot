"""Studio extension hook: /static serving (safe paths, MIME, cache), the
/app/extensions.js bundle, the window.AdPilot surface in studio.html, and the sample
extension executed in node against a recording AdPilot stub."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

STUDIO = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "studio.html"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_static_serves_known_types_with_cache_headers(client):
    r = client.get("/static/ext/10-copy-caption.js")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/javascript")
    # unversioned: revalidate (no-cache + ETag); the current ?v= is immutable (adpilot/assets.py)
    assert r.headers["cache-control"] == "no-cache" and r.headers["etag"]
    assert r.headers["x-content-type-options"] == "nosniff"
    from adpilot import assets

    rv = client.get("/static/ext/10-copy-caption.js?v=" + assets.version("ext/10-copy-caption.js"))
    assert rv.headers["cache-control"] == "public, max-age=31536000, immutable"
    r2 = client.get("/static/ext/10-copy-caption.js", headers={"If-None-Match": r.headers["etag"]})
    assert r2.status_code == 304


@pytest.mark.parametrize("bad", [
    "../app.py", "ext/../../app.py", "..%2Fapp.py", "%2e%2e/app.py", "ext/%2e%2e/%2e%2e/app.py",
    ".hidden.js", "ext/.x.js", "ext\\10-copy-caption.js", "nope.js", "ext/10-copy-caption.py",
    "/etc/passwd", "%00.js",
])
def test_static_rejects_unsafe_paths(client, bad):
    assert client.get("/static/" + bad).status_code == 404


def test_static_resolver_never_leaves_the_directory():
    from adpilot.api.routes_static import resolve_static

    for rel in ("../app.py", "ext/../../deps.py", "/etc/passwd", "a//b.js", "", "ext/", "x\x00.js"):
        assert resolve_static(rel) is None
    assert resolve_static("ext/10-copy-caption.js") is not None


def test_extensions_bundle_concatenates_in_name_order(client, tmp_path, monkeypatch):
    from adpilot.api import routes_static as rs

    d = tmp_path / "ext"
    d.mkdir()
    (d / "20-b.js").write_text("window.__order.push('b');")
    (d / "10-a.js").write_text("window.__order.push('a');")
    (d / "15-broken.js").write_text("throw new Error('boom');")
    (d / "notes.txt").write_text("ignored")
    (d / ".hidden.js").write_text("window.__order.push('hidden');")
    monkeypatch.setattr(rs, "EXT_DIR", d)
    r = client.get("/app/extensions.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")
    assert r.headers["cache-control"] == "no-cache" and r.headers["etag"]
    body = r.text
    assert body.index("ext/10-a.js") < body.index("ext/15-broken.js") < body.index("ext/20-b.js")
    assert "hidden" not in body and "ignored" not in body
    if shutil.which("node"):
        js = "global.window={__order:[]}; global.console={error(){}};\n" + body + \
             "\nprocess.stdout.write(JSON.stringify(window.__order));"
        f = tmp_path / "b.js"
        f.write_text(js)
        out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
        assert json.loads(out.stdout) == ["a", "b"]          # a broken extension can't stop the next one


def test_studio_exposes_the_extension_api_and_loads_the_bundle_last():
    html = STUDIO.read_text(encoding="utf-8")
    core_end = html.index("boot();\n</script>")
    assert html.index('<script src="/app/extensions.js"></script>') > core_end
    for name in ("api:", "esc:", "t:", "toast:", "i18n:", "registerView:", "registerCardAction:",
                 "registerSettingsPanel:", "on:", "emit:", "saveCreative:"):
        assert name in html, name
    for ev in ("brand:changed", "adset:generated", "creative:updated"):
        assert ev in html
    assert "_extEmit('brand:changed'" in html and "_extEmit('adset:generated'" in html


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_studio_inline_script_parses(tmp_path):
    html = STUDIO.read_text(encoding="utf-8")
    js = "\n;\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    f = tmp_path / "studio.js"
    f.write_text(js)
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_sample_extension_registers_against_the_api(client, tmp_path):
    bundle = client.get("/app/extensions.js").text
    stub = r"""
const rec={i18n:{},actions:[],toasts:[]};
Object.defineProperty(globalThis,'navigator',{configurable:true,
  value:{clipboard:{writeText:(t)=>{rec.copied=t;return Promise.resolve();}}}});
global.console={error:(...a)=>{rec.err=a.map(String).join(' ');}};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast:(m)=>rec.toasts.push(m),
  registerCardAction:(a)=>{rec.actions.push(a);return true;},
}};
"""
    run = stub + bundle + r"""
const a=rec.actions[0];
a.onClick({ad_copy:{headline:'H',primary_text:'P',extra:{link:'https://x.test',hashtags:['#a','#b']}}});
setTimeout(()=>{process.stdout.write(JSON.stringify({langs:Object.keys(rec.i18n).sort(),id:a.id,label:a.label,
  copied:rec.copied,toasts:rec.toasts,err:rec.err||null,keys:Object.keys(rec.i18n.en)}));},0);
"""
    f = tmp_path / "run.js"
    f.write_text(run)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["err"] is None
    assert res["langs"] == ["de", "el", "en", "fr", "ro"]            # i18n kept in sync for all 5
    assert res["id"] == "copy-caption" and res["label"] == "ext.copyCaption"
    assert res["copied"] == "H\n\nP\n\nhttps://x.test\n\n#a #b" and res["toasts"] == ["Caption copied"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_video_editor_extension_registers_with_all_languages(tmp_path):
    src = (STUDIO.parent / "static" / "ext" / "30-video.js").read_text(encoding="utf-8")
    assert ".innerHTML" not in src and "eval(" not in src and "new Function" not in src
    stub = r"""
const rec={i18n:{},views:[],links:[],actions:[]};
global.console={error:(...a)=>{rec.err=a.map(String).join(' ');}};
function el(tag){return {tag,children:[],style:{},attrs:{},classList:{add(){},remove(){}},
  setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);return c;},
  addEventListener(){},querySelector(){return null;}};}
global.document={readyState:'complete',head:el('head'),getElementById:()=>null,
  createElement:el,createTextNode:(t)=>({text:t}),addEventListener(){},querySelector:()=>null};
document.head.appendChild=(c)=>{rec.links.push(c.rel+' '+c.href);return c;};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, safeUrl:(u)=>u, api:async()=>({}),
  registerView:(v)=>{rec.views.push({id:v.id,label:v.label,icon:v.icon});return true;},
  registerCardAction:(a)=>{rec.actions.push({id:a.id,label:a.label,fn:typeof a.onClick});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec.get("err") is None
    assert rec["views"] == [{"id": "video", "label": "vx.nav", "icon": "video"}]
    assert rec["actions"] == [{"id": "animate", "label": "vx.animate", "fn": "function"}]   # "Animate" on every card
    assert rec["links"] == ["stylesheet /static/video-editor.css"]
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))          # i18n table in sync
    # every vx.* key the script uses is defined
    used = {k for k in re.findall(r"T\('(vx\.[a-zA-Z.]+)'", src) if not k.endswith('.')} | {"vx.nav"}
    used |= {f"vx.st.{s}" for s in ("rendering", "ready", "failed", "queued")}
    used |= {f"vx.src.{s}" for s in ("generated", "image", "color")}
    used |= {f"vx.pos.{s}" for s in ("top", "center", "bottom")}
    assert used <= keys, used - keys


def test_video_editor_stylesheet_is_served(client):
    r = client.get("/static/video-editor.css")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/css")
    assert "--accent" in r.text and "@media" in r.text
