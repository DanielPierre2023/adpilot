"""The studio's social-networks Settings panel (static/ext/30-networks.js), executed in
node against a recording window.AdPilot stub and a tiny DOM shim: i18n in all five
languages, rows built with textContent only, connect / choose-target / disconnect
calls, and the toast after returning from a network's consent screen."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static" / "ext" / "30-networks.js"

SHIM = r"""
const rec={i18n:{},panels:[],toasts:[],api:[],assigned:[],replaced:[],innerHTML:0};
function El(tag){this.tagName=tag;this.children=[];this.parentNode=null;this.style={};this.attrs={};
  this.className='';this._text='';this.handlers={};this.value='';this.selected=false;this.disabled=false;}
Object.defineProperty(El.prototype,'textContent',{get(){return this._text+this.children.map(c=>c.textContent).join('');},
  set(v){this._text=String(v);this.children.forEach(c=>c.parentNode=null);this.children=[];}});
Object.defineProperty(El.prototype,'innerHTML',{get(){return '';},set(v){rec.innerHTML++;}});
El.prototype.appendChild=function(c){c.parentNode=this;this.children.push(c);return c;};
El.prototype.removeChild=function(c){this.children=this.children.filter(x=>x!==c);c.parentNode=null;return c;};
El.prototype.setAttribute=function(k,v){this.attrs[k]=String(v);};
El.prototype.getAttribute=function(k){return this.attrs[k];};
El.prototype.addEventListener=function(ev,fn){(this.handlers[ev]=this.handlers[ev]||[]).push(fn);};
El.prototype.click=function(){(this.handlers.click||[]).forEach(f=>f({}));};
El.prototype.all=function(){let out=[];this.children.forEach(c=>{out.push(c);out=out.concat(c.all());});return out;};
El.prototype.querySelector=function(sel){const cls=sel.replace(/^\./,'');
  return this.all().find(e=>(' '+e.className+' ').indexOf(' '+cls+' ')>=0)||null;};
const head=new El('head');
global.document={createElement:(t)=>new El(t),head:head,getElementById:(id)=>head.all().find(e=>e.id===id)||null};
global.URLSearchParams=URLSearchParams;
global.console={error:(...a)=>{rec.err=a.map(String).join(' ');},log:()=>{}};
const RESP=__RESP__;
global.window={
  location:{search:'?connect=x&status=connected&tab=1',pathname:'/app',hash:'',assign:(u)=>rec.assigned.push(u)},
  history:{replaceState:(a,b,u)=>rec.replaced.push(u)},
  confirm:()=>true,
  AdPilot:{
    i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
    t:(k)=>(rec.i18n.en||{})[k]||k, toast:(m,bad)=>rec.toasts.push([m,!!bad]),
    registerSettingsPanel:(p)=>{rec.panels.push(p);return true;},
    api:(path,o)=>{o=o||{};rec.api.push([path,o.method||'GET',o.body||null]);
      const key=(o.method||'GET')+' '+path;
      return key in RESP?Promise.resolve(JSON.parse(JSON.stringify(RESP[key]))):Promise.reject(new Error('no route '+key));}
  }};
"""

RESP = {
    "GET /networks": {"networks": [
        {"name": "x", "display": "X", "glyph": "X", "brand_color": "#000000", "configured": True,
         "target_label": "Profile", "connection": None},
        {"name": "pinterest", "display": "Pinterest <b>", "glyph": "P", "brand_color": "red;background:url(x)",
         "configured": True, "target_label": "Board",
         "connection": {"connected": True, "name": "<img src=x onerror=alert(1)>", "target": "1",
                        "status": "connected"}},
        {"name": "threads", "display": "Threads", "glyph": "@", "configured": True,
         "connection": {"connected": True, "status": "needs_reconnect", "target": "9"}},
        {"name": "youtube", "display": "YouTube", "glyph": "YT", "configured": False, "connection": None},
        {"name": "Bad Name", "display": "evil", "configured": True, "connection": None},
    ]},
    "GET /connect/x/start": {"url": "https://x.com/i/oauth2/authorize?state=s"},
    "GET /networks/pinterest/targets": {"target_label": "Board", "targets": [
        {"id": "1", "name": "Old board", "selected": True}, {"id": "2", "name": "Spring", "selected": False}]},
    "POST /networks/pinterest/target": {"ok": True},
    "DELETE /networks/pinterest/connections": {"ok": True},
}

RUN = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
const press=(row,label)=>row.all().find(b=>b.tagName==='button'&&b.textContent===label).click();
(async()=>{
  const p=rec.panels[0]; const host=new El('div');
  p.render(host); await tick(); await tick();
  const rows=host.all().filter(e=>e.className==='net-row');
  const by={}; rows.forEach(r=>by[r.attrs['data-network']]=r);
  const buttons=(r)=>r.all().filter(e=>e.tagName==='button').map(b=>b.textContent);
  const out={langs:Object.keys(rec.i18n).sort(),keys:{},panel:{id:p.id,title:p.title},
    rows:rows.map(r=>r.attrs['data-network']),
    xButtons:buttons(by.x),pinButtons:buttons(by.pinterest),thButtons:buttons(by.threads),ytButtons:buttons(by.youtube),
    pinName:by.pinterest.querySelector('.net-name').textContent,pinState:by.pinterest.querySelector('.net-state').textContent,
    xColor:by.x.querySelector('.net-badge').style.background||null,
    pinColor:by.pinterest.querySelector('.net-badge').style.background||null,
    css:!!document.getElementById('net-ext-css')};
  Object.keys(rec.i18n).forEach(l=>out.keys[l]=Object.keys(rec.i18n[l]).sort().join(','));
  press(by.x,'Connect'); await tick(); await tick();
  press(by.pinterest,'Change'); await tick(); await tick();
  const sel=by.pinterest.all().find(e=>e.tagName==='select');
  out.options=sel.children.map(o=>[o.value,o.textContent,o.selected]);
  sel.value='2';
  press(by.pinterest,'Use this'); await tick(); await tick();
  press(by.pinterest,'Disconnect'); await tick(); await tick();
  out.api=rec.api; out.assigned=rec.assigned; out.toasts=rec.toasts; out.replaced=rec.replaced;
  out.innerHTML=rec.innerHTML; out.err=rec.err||null;
  process.stdout.write(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_extension_parses():
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


def test_extension_has_no_inline_handlers_or_html_sinks():
    src = EXT.read_text(encoding="utf-8")
    assert "innerHTML" not in src and "eval(" not in src and "new Function" not in src
    assert not re.search(r"""\son[a-z]+\s*=\s*['"]""", src)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_panel_renders_rows_and_drives_the_network_routes(tmp_path):
    js = SHIM.replace("__RESP__", json.dumps(RESP)) + EXT.read_text(encoding="utf-8") + RUN
    f = tmp_path / "run.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["err"] is None and res["innerHTML"] == 0
    assert res["langs"] == ["de", "el", "en", "fr", "ro"]
    assert len(set(res["keys"].values())) == 1                       # same keys in every language
    assert res["panel"] == {"id": "networks", "title": "net.title"} and res["css"] is True
    assert res["rows"] == ["x", "pinterest", "threads", "youtube"]   # a malformed name is skipped
    assert res["xButtons"] == ["Connect"]
    assert res["pinButtons"] == ["Change", "Disconnect"]
    assert res["thButtons"] == ["Reconnect", "Disconnect"]
    assert res["ytButtons"] == []                                    # platform app not configured
    assert res["pinName"] == "Pinterest <b>"                         # text, never markup
    assert res["pinState"] == "Posting as <img src=x onerror=alert(1)>"
    assert res["xColor"] == "#000000" and res["pinColor"] is None    # only a plain hex colour is applied
    assert res["assigned"] == ["https://x.com/i/oauth2/authorize?state=s"]
    assert res["options"] == [["1", "Old board", True], ["2", "Spring", False]]
    calls = [c[:2] for c in res["api"]]
    assert ["/connect/x/start", "GET"] in calls and ["/networks/pinterest/targets", "GET"] in calls
    assert ["/networks/pinterest/target", "POST", {"id": "2"}] in res["api"]
    assert ["/networks/pinterest/connections", "DELETE", None] in res["api"]
    assert res["toasts"][0] == ["Connected", False]                  # return from the consent screen
    assert ["Saved", False] in res["toasts"] and ["Disconnected", False] in res["toasts"]
    assert res["replaced"] == ["/app?tab=1"]                         # connect/status stripped, rest kept


VIEW_ONLY = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const p=rec.panels[0]; const host=new El('div');
  p.render(host); await tick(); await tick();
  const buttons=host.all().filter(e=>e.tagName==='button').map(b=>b.textContent);
  const notes=host.all().filter(e=>e.className==='net-intro').map(e=>e.textContent);
  const rows=host.all().filter(e=>e.className==='net-row').map(r=>r.attrs['data-network']);
  process.stdout.write(JSON.stringify({buttons:buttons,notes:notes,rows:rows,owner:(rec.i18n.en||{})['net.ownerOnly']}));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_panel_shows_state_only_to_non_owners(tmp_path):
    """The connect / change / disconnect routes are owner-only; an editor or viewer
    sees each network's state and a note instead of buttons that would answer 403."""
    resp = dict(RESP)
    resp["GET /networks"] = {**RESP["GET /networks"], "can_manage": False}
    js = SHIM.replace("__RESP__", json.dumps(resp)) + EXT.read_text(encoding="utf-8") + VIEW_ONLY
    f = tmp_path / "run.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["buttons"] == [] and res["rows"] == ["x", "pinterest", "threads", "youtube"]
    assert res["owner"] in res["notes"]


APPROVAL = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const p=rec.panels[0]; const host=new El('div');
  p.render(host); await tick(); await tick();
  const by={}; host.all().filter(e=>e.className==='net-row').forEach(r=>by[r.attrs['data-network']]=r);
  const row=(n)=>({buttons:by[n].all().filter(e=>e.tagName==='button').map(b=>b.textContent),
    state:by[n].querySelector('.net-state').textContent,
    color:by[n].querySelector('.net-badge').style.color||null});
  process.stdout.write(JSON.stringify({snapchat:row('snapchat'),reddit:row('reddit'),other:row('other'),
    x:row('x'),langs:Object.keys(rec.i18n).sort(),
    notes:Object.keys(rec.i18n).sort().map(l=>rec.i18n[l]['net.approval.snapchat']||null),
    innerHTML:rec.innerHTML}));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_partner_gated_networks_show_the_approval_note_instead_of_connect(tmp_path):
    """Snapchat / Reddit before the network approved the platform app: the row says
    "Needs Snap partner approval" (in every language) and offers no Connect button; a
    light brand colour (Snapchat yellow) gets dark badge text."""
    resp = dict(RESP)
    resp["GET /networks"] = {"networks": [
        {"name": "snapchat", "display": "Snapchat", "glyph": "S", "brand_color": "#FFFC00", "configured": True,
         "availability": "approval_required", "connection": None},
        {"name": "reddit", "display": "Reddit", "glyph": "r/", "brand_color": "#FF4500", "configured": True,
         "availability": "approval_required", "connection": None},
        {"name": "other", "display": "Other", "glyph": "O", "brand_color": "#FFF", "configured": True,
         "availability": "approval_required", "connection": None},
        {"name": "x", "display": "X", "glyph": "X", "brand_color": "#000000", "configured": True,
         "availability": "available", "connection": None},
    ]}
    js = SHIM.replace("__RESP__", json.dumps(resp)) + EXT.read_text(encoding="utf-8") + APPROVAL
    f = tmp_path / "run.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["snapchat"] == {"buttons": [], "state": "Needs Snap partner approval", "color": "#0F172A"}
    assert res["reddit"]["buttons"] == [] and res["reddit"]["state"] == "Needs Reddit API approval"
    assert res["reddit"]["color"] is None                            # white text, on a darkened Reddit orange
    assert res["other"]["state"] == "Needs partner approval from the network" and res["other"]["color"]
    assert res["x"]["buttons"] == ["Connect"] and res["x"]["color"] is None
    assert all(res["notes"]) and len(set(res["notes"])) == 5         # translated in all five languages
    assert res["innerHTML"] == 0


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_an_existing_connection_can_be_disconnected_while_approval_is_withdrawn(tmp_path):
    """Regression: once the approval flag was off, a Reddit / Snapchat row showed only
    the approval note and no Disconnect, so the stored tokens could not be removed."""
    resp = dict(RESP)
    resp["GET /networks"] = {"networks": [
        {"name": "reddit", "display": "Reddit", "glyph": "r/", "brand_color": "#FF4500", "configured": True,
         "availability": "approval_required",
         "connection": {"connected": True, "status": "connected", "name": "u/acme", "target": "u_acme"}},
        {"name": "snapchat", "display": "Snapchat", "glyph": "S", "configured": True,
         "availability": "approval_required", "connection": None},
    ]}
    resp["DELETE /networks/reddit/connections"] = {"ok": True}
    run = APPROVAL.replace("process.stdout.write(JSON.stringify({snapchat:row('snapchat'),reddit:row('reddit'),other:row('other'),\n    x:row('x'),",
                           "const before={reddit:row('reddit'),snapchat:row('snapchat')};\n"
                           "  by.reddit.all().find(b=>b.tagName==='button'&&b.textContent==='Disconnect').click();\n"
                           "  await tick(); await tick();\n"
                           "  process.stdout.write(JSON.stringify({before:before,api:rec.api,toasts:rec.toasts,")
    assert run != APPROVAL
    js = SHIM.replace("__RESP__", json.dumps(resp)) + EXT.read_text(encoding="utf-8") + run
    f = tmp_path / "run.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["before"]["reddit"]["buttons"] == ["Disconnect"]               # no Connect / Change
    assert res["before"]["reddit"]["state"] == "Needs Reddit API approval"
    assert res["before"]["snapchat"]["buttons"] == []                         # not connected: note only
    assert ["/networks/reddit/connections", "DELETE", None] in res["api"]
    assert ["Disconnected", False] in res["toasts"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_every_network_badge_reaches_aa_contrast(tmp_path):
    """Audit: white "r/" on Reddit orange was 3.46:1 (YouTube red 4.0, Facebook blue 4.2).
    A dark brand fill is darkened (same hue) until white text reaches 4.5:1; a light one
    keeps its fill and gets dark text; a fill that already passes is left exactly as is."""
    colours = {"x": "#000000", "reddit": "#FF4500", "youtube": "#FF0000", "facebook": "#1877F2",
               "snapchat": "#FFFC00", "linkedin": "#0A66C2", "pinterest": "#E60023", "google": "#1A73E8",
               "instagram": "#C13584", "short": "#F40"}
    resp = dict(RESP)
    resp["GET /networks"] = {"networks": [
        {"name": n, "display": n, "glyph": n[:2], "brand_color": c, "configured": True, "connection": None}
        for n, c in colours.items()]}
    run = r"""
const tick=()=>new Promise(r=>setTimeout(r,0));
(async()=>{
  const p=rec.panels[0]; const host=new El('div');
  p.render(host); await tick(); await tick();
  const out={};
  host.all().filter(e=>e.className==='net-row').forEach(r=>{const b=r.querySelector('.net-badge');
    out[r.attrs['data-network']]={bg:b.style.background||null,fg:b.style.color||'#fff'};});
  process.stdout.write(JSON.stringify(out));
})();
"""
    js = SHIM.replace("__RESP__", json.dumps(resp)) + EXT.read_text(encoding="utf-8") + run
    f = tmp_path / "run.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)

    def lum(h):
        h = h.lstrip("#")
        h = "".join(ch * 2 for ch in h) if len(h) == 3 else h

        def ch(v):
            v /= 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)

    for name, c in colours.items():
        got = res[name]
        a, b = lum(got["bg"]), lum("#0F172A" if got["fg"] == "#0F172A" else "#ffffff")
        ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
        assert ratio >= 4.5, (name, got, round(ratio, 2))
    for keep in ("x", "linkedin", "pinterest", "google", "instagram", "snapchat"):
        assert res[keep]["bg"] == colours[keep], keep                   # already readable: untouched
    assert res["snapchat"]["fg"] == "#0F172A"
    r = tuple(int(res["reddit"]["bg"][i:i + 2], 16) for i in (1, 3, 5))
    assert r[0] > r[1] > r[2] == 0 and res["reddit"]["bg"] != "#FF4500"  # still Reddit's orange hue, darker
