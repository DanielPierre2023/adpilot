"""AdPilot Glass (stage 1): the two UI themes, the shell (top tabs, rail, account menu,
credits, bell) and the Settings > Appearance switch in studio.html.

Pure checks on the markup / CSS plus the small JS pieces run under node with the fake DOM
(tests/studio_fake_dom.js): the theme defaults to "day" (Daylight) and an invalid saved value
falls back to it, a saved "dusk" is kept, both token blocks exist, the account menu carries the required actions, the
rail / tab derivation keeps working for views extensions register, every new string is
in all five locale tables, and text on the glass panels stays >= 4.5:1 in both themes."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
FAKE = Path(__file__).resolve().parent / "studio_fake_dom.js"
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")

NEW_KEYS = ("a11y.tools", "a11y.primaryNav", "acct.title", "acct.menu", "acct.help", "acct.addBrand",
            "acct.credits", "acct.creditsLeft", "acct.bell", "acct.bellN.one", "acct.bellN.other",
            "theme.title", "theme.sub", "theme.dusk", "theme.duskSub", "theme.day", "theme.daySub")


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _html(), re.S))


def _css() -> str:
    return "\n".join(re.findall(r"<style>(.*?)</style>", _html(), re.S))


def _pick(name: str) -> str:
    s = _script()
    i = s.index(f"function {name}(")
    if s[max(0, i - 6):i] == "async ":
        i -= 6
    j = s.index("{", s.index(")", i))
    depth = 0
    for k in range(j, len(s)):
        depth += {"{": 1, "}": -1}.get(s[k], 0)
        if depth == 0:
            return s[i:k + 1]
    raise AssertionError(name)


def _const(name: str) -> str:
    m = re.search(rf"const {name}=[^;]*;", _script())
    assert m, name
    return m.group(0)


def _node(js: str):
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _block(css: str, head: str) -> str:
    i = css.index(head)
    return css[i:css.index("}", i)]


def _acct_menu() -> str:
    h = _html()
    i = h.index('id="acctMenu"')
    return h[i:h.index('<div class="main">', i)]


# ---- theme -------------------------------------------------------------------------------

@needs_node
def test_head_script_applies_the_saved_theme_before_first_paint_and_defaults_to_daylight():
    h = _html()
    head = h[:h.index("</head>")]
    scripts = re.findall(r"<script>(.*?)</script>", head, re.S)
    theme = [s for s in scripts if "adpilot.theme" in s]
    assert len(theme) == 1, "one inline theme script in <head>"
    # it runs before the stylesheet / inline styles, so the first paint has the right theme
    assert head.index(theme[0]) < head.index("<style>") and head.index(theme[0]) < head.index('rel="stylesheet"')
    assert '<html lang="en" data-theme="day">' in h                   # no-JS default
    cases = [["day"], ["dusk"], ["neon"], [None], ["DAY"], ["throw"]]
    js = r"""
const res=[];
for (const [v] of %s) {
  const attrs={};
  global.document={documentElement:{setAttribute:(k,x)=>{attrs[k]=x;}}};
  global.localStorage={getItem:k=>{ if(v==='throw') throw new Error('blocked'); return k==='adpilot.theme'?v:null; }};
  %s
  res.push(attrs['data-theme']);
}
console.log(JSON.stringify(res));""" % (json.dumps(cases), theme[0])
    # Daylight is the default; a user who explicitly chose Dusk keeps it
    assert _node(js) == ["day", "dusk", "day", "day", "day", "day"]


@needs_node
def test_set_theme_persists_syncs_both_switches_and_tells_extensions():
    js = _const("THEME_KEY").replace("const ", "var ").replace(";", ";\n") + "\n" + "\n".join(
        _pick(n) for n in ("normTheme", "getTheme", "syncThemeControls", "setTheme")) + r"""
const store={}; const attrs={}; const emitted=[]; let pill=0;
const radios=[['theme','dusk'],['theme','day'],['themeQuick','dusk'],['themeQuick','day']].map(([n,v])=>({name:n,value:v,checked:false}));
global.localStorage={getItem:k=>store[k]===undefined?null:store[k], setItem:(k,v)=>{store[k]=String(v);}};
global.document={documentElement:{setAttribute:(k,v)=>{attrs[k]=v;}, getAttribute:k=>attrs[k]===undefined?null:attrs[k]},
  querySelectorAll:()=>radios};
function positionTabPill(){ pill++; }
function _extEmit(ev,d){ emitted.push([ev,d]); }
const out={};
out.fresh=getTheme();
setTheme('dusk'); out.dusk={attr:attrs['data-theme'], saved:store['adpilot.theme'], checked:radios.filter(r=>r.checked).map(r=>r.name+':'+r.value)};
setTheme('<script>'); out.bad={attr:attrs['data-theme'], saved:store['adpilot.theme']};
store['adpilot.theme']='sepia'; out.invalid=getTheme();
out.emitted=emitted; out.pill=pill;
console.log(JSON.stringify(out));"""
    out = _node(js)
    assert out["fresh"] == "day" and out["invalid"] == "day"
    assert out["dusk"] == {"attr": "dusk", "saved": "dusk", "checked": ["theme:dusk", "themeQuick:dusk"]}
    assert out["bad"] == {"attr": "day", "saved": "day"}
    assert out["emitted"] == [["theme:changed", "dusk"], ["theme:changed", "day"]] and out["pill"] == 2
    s = _script()
    assert "'theme:changed'" in s[s.index("const _EXT="):s.index("const _EXT=") + 240]
    assert "theme:()=>normTheme(" in s and "CHG.setTheme=" in s


def test_both_theme_token_blocks_define_every_token():
    css = _css()
    tokens = ("--bg", "--panel", "--ink", "--muted", "--line", "--line2", "--side", "--side2", "--side-ink",
              "--side-muted", "--accent", "--accent2", "--accent-soft", "--accent-line", "--ok", "--ok-ink",
              "--ok-soft", "--bad", "--bad-solid", "--bad-soft", "--bad-line", "--warn-ink", "--warn-soft",
              "--warn-line", "--grid", "--shadow", "--glass", "--glass-b", "--filter", "--field", "--field-b",
              "--tile", "--wash", "--pop", "--pop-solid", "--solid", "--on-solid", "--work", "--work2",
              "--rail", "--focus", "--scrim")
    for head in (':root,[data-theme="dusk"]{', '[data-theme="day"]{'):
        block = _block(css, head)
        missing = [t for t in tokens if not re.search(re.escape(t) + r":", block)]
        assert not missing, (head, missing)
    assert "color-scheme:dark" in _block(css, ':root,[data-theme="dusk"]{')
    assert "color-scheme:light" in _block(css, '[data-theme="day"]{')


def test_glass_degrades_without_backdrop_filter_and_for_reduced_transparency_and_motion():
    css = _css()
    assert "@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px)))" in css
    assert "@media (prefers-reduced-transparency:reduce)" in css
    rt = css[css.index("@media (prefers-reduced-transparency:reduce)"):]
    assert "--filter:none" in rt[:900]
    assert "@media (prefers-reduced-motion:reduce)" in css


def test_the_scene_is_decorative_fixed_and_never_catches_clicks():
    h = _html()
    assert '<div class="scene" aria-hidden="true">' in h
    css = _css()
    scene = _block(css, ".scene{")
    assert "position:fixed" in scene and "pointer-events:none" in scene and "z-index:-1" in scene
    assert "44px" in _block(css, ".sc-grid{")


def _rgba(v: str):
    v = v.strip()
    if v.startswith("#"):
        x = v[1:]
        if len(x) == 3:
            x = "".join(c * 2 for c in x)
        return (int(x[0:2], 16), int(x[2:4], 16), int(x[4:6], 16), 1.0)
    m = re.match(r"rgba?\(([^)]*)\)", v)
    assert m, v
    p = [float(q) for q in m.group(1).split(",")]
    return (p[0], p[1], p[2], p[3] if len(p) > 3 else 1.0)


def _over(top, bottom):
    a = top[3]
    return tuple(top[i] * a + bottom[i] * (1 - a) for i in range(3)) + (1.0,)


def _lum(c):
    def ch(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def _ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_text_on_glass_panels_keeps_4_5_to_1_in_both_themes():
    css = _css()
    # what can sit behind a panel: the page base and the brightest parts of the drawn scene
    backdrops = {':root,[data-theme="dusk"]{': ("#1A2840", "#2C5878", "#3E6F8C", "#7A6248"),
                 '[data-theme="day"]{': ("#E8EDF4", "#FFFFFF", "#CFE7F0", "#F3E3CC")}
    for head, behind in backdrops.items():
        tok = dict(re.findall(r"(--[\w-]+):([^;]+);", _block(css, head)))
        for b in behind:
            panel = _over(_rgba(tok["--panel"]), _rgba(b))
            for name in ("--ink", "--muted", "--accent2", "--ok-ink", "--bad", "--warn-ink"):
                fg = _over(_rgba(tok[name]), panel)
                assert _ratio(fg, panel) >= 4.5, (head, b, name, round(_ratio(fg, panel), 2))
        white = (255, 255, 255, 1.0)
        assert _ratio(white, _rgba(tok["--accent"])) >= 4.5, head            # teal fills under white text
        assert _ratio(_rgba(tok["--on-solid"]), _rgba(tok["--solid"])) >= 4.5, head
        assert _ratio(white, _rgba(tok["--bad-solid"])) >= 4.5, head
    # the CTA gradient's lightest stop under white text
    assert _ratio((255, 255, 255, 1.0), _rgba("#0E7FA0")) >= 4.5
    assert "--cta:linear-gradient(135deg,#0E7FA0 0%,#0B6A82 100%)" in css


# ---- shell -------------------------------------------------------------------------------

def test_account_menu_has_every_required_action():
    m = _acct_menu()
    assert 'role="dialog"' in m and 'data-i18n-aria="acct.title"' in m
    for hook in ('data-act="acctGo" data-view="settings"', 'data-act="openBug"', 'data-act="logout"',
                 'id="uiLang" data-change="setLocale"', 'id="navAdmin"', 'id="acctHelp"',
                 'id="meName"', 'id="meRole"', 'id="meAv2"'):
        assert hook in m, hook
    for v in ("dusk", "day"):
        assert f'name="themeQuick" value="{v}" data-change="setTheme"' in m
    assert m.count("data-legal=") == 3 and 'class="legalrow"' in m
    # admin stays hidden until renderUserMenu shows it (platform admin only)
    assert re.search(r'<a id="navAdmin"[^>]*style="display:none"', m)
    assert "['navAdmin','moreAdmin'].forEach" in _pick("renderUserMenu")


def test_top_bar_keeps_the_brand_switcher_and_adds_tabs_credits_bell_and_avatar():
    h = _html()
    top = h[h.index('<header class="top">'):h.index("</header>")]
    assert re.search(r'id="topBrand" data-act="brandMenu"[^>]*aria-controls="brandMenu"', top)
    assert 'id="topBrandName"' in top and 'id="crumb"' in top
    assert re.search(r'class="rbtn float editor-up addbrand" data-act="openAdd"', top)
    assert 'id="tabBar"' in top and 'id="tabPill"' in top
    assert re.search(r'id="topCredits" data-act="goCredits" hidden', top)
    assert 'id="topBell" data-act="openBell"' in top and 'id="topBellN"' in top
    assert re.search(r'id="meBtn" data-act="acctMenu" aria-haspopup="dialog" aria-expanded="false" aria-controls="acctMenu"', top)
    # the brand switcher, nav, More sheet and #switcher survive for every hook that uses them
    for hook in ('id="switcher"', 'id="brandMenu"', 'id="navMore"', 'id="moreNav"', 'data-act="openMore"'):
        assert hook in h, hook
    s = _script()
    for act in ("ACT.acctMenu=", "ACT.acctGo=", "ACT.goCredits=", "ACT.openBell="):
        assert act in s, act


def test_settings_has_an_appearance_radio_group():
    h = _html()
    v = h[h.index('id="view-settings"'):]
    v = v[:v.index("</section>")]
    assert 'id="appearancePanel"' in v and 'role="radiogroup" aria-labelledby="themeTitle"' in v
    for t in ("dusk", "day"):
        assert f'<input type="radio" name="theme" value="{t}" data-change="setTheme">' in v
        assert f'data-i18n="theme.{t}"' in v


def test_register_view_inserts_into_the_nav_even_though_admin_moved_out():
    s = _script()
    assert "nav.insertBefore(a, after||(admin&&admin.parentNode===nav?admin:null)||$('navMore')||null);" in s
    assert "renderShell();" in _pick("layoutNav")


def _shell_js(body: str) -> str:
    return f"const {{makeDom}}=require({json.dumps(str(FAKE))});\n" + r"""
const document=makeDom(); global.document=document;
const P=Object.getPrototypeOf(document.createElement('a'));
P.removeAttribute=function(k){ delete this.attributes[k]; };
const _ms=P.matchesSimple;
P.matchesSimple=function(x){ if(x==='a[data-view]') return this.tagName==='A'&&'view' in this.dataset; return _ms.call(this,x); };
P.cloneNode=function(){ const c=document.createElement(this.tagName.toLowerCase()); c.className=this.className; return c; };
const $=id=>document.querySelector('#'+id);
const _EXT={views:{help:{id:'help'}}};
let ACTIVE='dashboard'; function activeView(){ return ACTIVE; }
let BELL=0, PILL=0; function renderBell(){ BELL++; } function positionTabPill(){ PILL++; }
const nav=document.createElement('nav'); nav.className='nav'; document.body.appendChild(nav);
const bar=document.createElement('nav'); bar.setAttribute('id','tabBar'); document.body.appendChild(bar);
const help=document.createElement('button'); help.setAttribute('id','acctHelp'); help.hidden=true; document.body.appendChild(help);
function link(v,order){ const a=document.createElement('a'); a.dataset.view=v; a.dataset.order=String(order);
  a.appendChild(document.createElement('svg')); const sp=document.createElement('span'); sp.textContent='L-'+v;
  sp.setAttribute('data-i18n','k.'+v); a.appendChild(sp); return a; }
[['dashboard',0],['studio',1],['brandkit',2],['ext-calendar',20],['ext-product',25],['ext-video',30],
 ['ext-ag-clients',60],['ext-ip-radar',61],['ext-billing',80],['settings',90],['ext-help',95]].forEach(([v,o])=>nav.appendChild(link(v,o)));
""" + _const("PRIMARY_VIEWS") + "\n" + _const("RAIL_BREAKS") + "\n" + _pick("railGroup") + "\nlet _tabSig=null;\n" \
        + _pick("renderShell") + "\n" + r"""
const cls=c=>nav.querySelectorAll('a').filter(a=>a.classList.contains(c)).map(a=>a.dataset.view);
const tabs=()=>bar.querySelectorAll('.tab').map(t=>[t.dataset.view,t.textContent,t.childNodes[1]&&t.childNodes[1].getAttribute('data-i18n'),
  t.classList.contains('on'),t.getAttribute('aria-current'),t.getAttribute('href')]);
""" + body


@needs_node
def test_render_shell_splits_primary_tabs_from_rail_groups_and_follows_new_views():
    out = _node(_shell_js(r"""
const out={};
renderShell(); out.first={prim:cls('prim'), grp:cls('grp'), tabs:tabs(), help:help.hidden, bell:BELL};
const before=bar.querySelectorAll('.tab')[0];
ACTIVE='ext-calendar'; renderShell(); out.cal=tabs(); out.reused=bar.querySelectorAll('.tab')[0]===before;
// an extension registers a view later (registerView inserts by order, then layoutNav -> renderShell)
const nx=link('ext-new',40); nav.insertBefore=nav.insertBefore||function(n,ref){ const i=this.childNodes.indexOf(ref); n.parentNode=this; this.childNodes.splice(i<0?this.childNodes.length:i,0,n); };
nav.insertBefore(nx, nav.querySelectorAll('a')[6]);
nav.querySelectorAll('a').filter(a=>a.dataset.view==='ext-billing')[0].style.display='none';  // a view the plan hides
renderShell(); out.later={prim:cls('prim'), grp:cls('grp'), tabs:tabs().map(t=>t[0])};
console.log(JSON.stringify(out));"""))
    f = out["first"]
    assert f["prim"] == ["dashboard", "studio", "brandkit", "ext-calendar", "ext-billing"]
    assert f["grp"] == ["ext-ag-clients", "settings"]          # make < 50 | grow 50-79 | account 80+
    assert [t[0] for t in f["tabs"]] == ["dashboard", "studio", "ext-calendar", "brandkit", "ext-billing"]
    assert f["tabs"][0] == ["dashboard", "L-dashboard", "k.dashboard", True, "page", "#dashboard"]
    assert all(t[3] is False for t in f["tabs"][1:])
    assert f["help"] is False and f["bell"] == 1
    assert [t[0] for t in out["cal"] if t[3]] == ["ext-calendar"] and out["reused"] is True
    later = out["later"]
    assert "ext-new" not in later["prim"] and "ext-new" not in later["grp"]
    assert later["tabs"] == ["dashboard", "studio", "ext-calendar", "brandkit"]


def test_rail_and_tabs_have_accessible_names_and_tooltips():
    h = _html()
    assert '<aside class="side" data-i18n-aria="a11y.tools"' in h
    assert '<nav class="tabbar" id="tabBar" data-i18n-aria="a11y.primaryNav"' in h
    assert '<div class="railtip" id="railTip" aria-hidden="true">' in h
    css = _css()
    desk = css[css.index("@media (min-width:901px){\n    .side{position:fixed"):]
    desk = desk[:desk.index("\n  }\n")]
    assert ".nav a>span{position:absolute;width:1px" in desk     # the label stays the accessible name
    assert ".nav a.prim{display:none}" in desk


def test_phone_keeps_the_bottom_tab_bar_and_a_compact_top_bar():
    css = _css()
    i = css.index("@media (max-width:900px){")
    phone = css[i:css.index("@media (prefers-reduced-motion", i)]
    assert ".top .tabbar,.top .addbrand,.topmore{display:none!important}" in phone
    # the approved phone top bar keeps a compact credits pill (ring + number, no visible word;
    # the word is visually hidden so the name stays "1,234 credits")
    assert ".top .credits" not in phone and ".credits .t{position:absolute;width:1px" in phone
    assert ".credits .t{display:none}" not in phone
    assert ".side{position:fixed;left:0;right:0;bottom:0" in phone
    assert ".nav a.ovf{display:none!important}" in phone


def test_editors_keep_solid_work_surfaces():
    css = _css()
    assert re.search(r"\.ed\{[^}]*--panel:var\(--work\)", css) or "--work" in _block(css, ".ed-right{")
    static = ROOT / "adpilot" / "api" / "static"
    # the work surfaces themselves (editor, video tiles, product photo + outputs) are solid;
    # the list and form chrome around them is glass like the rest of the studio
    for f, root in (("video-editor.css", ".vx-ed,.vx-item,.vx-foot{"), ("product-studio.css", ".px-drop,.px-out,.px-runs{")):
        block = _block((static / f).read_text(), root)
        assert "--panel:var(--work)" in block and "--field:var(--work2)" in block, f
    vx = (static / "video-editor.css").read_text()
    assert "--work" not in _block(vx, ".vx{")                       # chrome stays glass
    assert "backdrop-filter:none" in _block(vx, ".vx-ed .vx-card{")  # no glass inside the editor
    assert "background:#000" in _block(vx, ".vx-prev video{")       # the preview letterbox is neutral


def test_studio_script_declares_each_function_once():
    # a second declaration silently replaces the first (refreshCredits once did)
    names = re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(", _script())
    assert [n for n, c in Counter(names).items() if c > 1] == []


@needs_node
def test_new_strings_exist_in_all_five_locale_tables():
    s = _script()
    src = s[s.index("const I18N={"):s.index("\n};\n", s.index("const I18N={")) + 3]
    tables = _node(src + "\nconsole.log(JSON.stringify(I18N));")
    for lang in ("en", "ro", "el", "fr", "de"):
        missing = [k for k in NEW_KEYS if not str(tables[lang].get(k, "")).strip()]
        assert not missing, (lang, missing)
    assert tables["ro"].get("acct.bellN.few")                    # Romanian plural form
    for lang in ("ro", "el", "fr", "de"):                        # translated, not copied
        same = [k for k in NEW_KEYS if k not in ("acct.menu",) and tables[lang][k] == tables["en"][k]]
        assert not same, (lang, same)
