"""Studio feedback round (CEO, Windows): Daylight is the default theme, the desktop rail
expands into a labelled side panel and collapses back to icons, form controls stay
readable even with an unstyled or stale extension sheet, and the video editor's save bar
sits inside its column instead of over the scenes.

Source checks on studio.html / the extension bundles, plus the small JS pieces run under
node (no browser). The browser side (labels visible, no overlap, persistence across a
reload, the overlay on narrow desktops) is tests/e2e/test_glass_layout.py."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "adpilot" / "api"
STUDIO = API / "studio.html"
EXT = API / "static" / "ext"
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")
LOCALES = ("en", "ro", "el", "fr", "de")


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _html(), re.S))


def _css() -> str:
    return "\n".join(re.findall(r"<style>(.*?)</style>", _html(), re.S))


def _pick(name: str) -> str:
    s = _script()
    i = s.index(f"function {name}(")
    j = s.index("{", s.index(")", i))
    depth = 0
    for k in range(j, len(s)):
        depth += {"{": 1, "}": -1}.get(s[k], 0)
        if depth == 0:
            return s[i:k + 1]
    raise AssertionError(name)


def _node(js: str):
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _locale_tables() -> dict[str, str]:
    """Each locale's string table (the I18N object literal, one block per language)."""
    s = _script()
    body = s[s.index("const I18N={"):]
    out = {}
    for loc in LOCALES:
        m = re.search(rf"\n\s*{loc}:\{{", body)
        assert m, loc
        nxt = [n.start() for n in (re.compile(rf"\n\s*{o}:\{{").search(body, m.end()) for o in LOCALES) if n]
        out[loc] = body[m.end():min(nxt) if nxt else len(body)]
    return out


def _media(css: str, query: str) -> str:
    """The body of every @media block with exactly this query, concatenated."""
    out, i = [], 0
    head = "@media " + query + "{"
    while True:
        i = css.find(head, i)
        if i < 0:
            return "\n".join(out)
        j, depth = i + len(head), 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        out.append(css[i + len(head):j - 1])
        i = j


# ---- Daylight is the default ----------------------------------------------------------

def test_daylight_is_the_default_everywhere_and_listed_first():
    h, s = _html(), _script()
    assert '<html lang="en" data-theme="day">' in h
    assert "THEMES=['day','dusk']" in s and "return THEMES.indexOf(v)>=0?v:'day';" in s
    assert "theme:()=>normTheme(" in s
    # both switches list Daylight first (the default is the first choice)
    for name in ("themeQuick", "theme"):
        vals = re.findall(rf'name="{name}" value="(\w+)"', h)
        assert vals == ["day", "dusk"], (name, vals)
    # "the default" moved from the Dusk description to the Daylight one, in every language
    tables = _locale_tables()
    marks = {"en": "default", "ro": "Implicit", "el": "προεπιλογή", "fr": "défaut", "de": "Standard"}
    for loc, t in tables.items():
        dusk = re.search(r"'theme\.duskSub':'([^']*)'", t).group(1)
        day = re.search(r"'theme\.daySub':'([^']*)'", t).group(1)
        assert marks[loc] in day and marks[loc] not in dusk, (loc, dusk, day)


# ---- the expandable rail ----------------------------------------------------------------

def test_rail_toggle_is_a_real_button_wired_to_the_nav():
    h = _html()
    m = re.search(r'<button type="button" class="railtog" id="railTog"[^>]*>', h)
    assert m, "rail toggle button"
    tag = m.group(0)
    assert 'aria-expanded="false"' in tag and 'aria-controls="railNav"' in tag
    assert 'aria-label="Expand menu"' in tag and 'title="Expand menu"' in tag and 'data-act="toggleRail"' in tag
    assert '<nav class="nav" id="railNav"' in h
    # it sits inside the rail, before the links
    side = h[h.index('<aside class="side"'):h.index("</aside>")]
    assert side.index('id="railTog"') < side.index('id="railNav"')
    assert 'id="railScrim"' in h


def test_rail_labels_are_translated_in_every_language():
    tables = _locale_tables()
    seen = set()
    for loc, t in tables.items():
        ex = re.search(r"'rail\.expand':'([^']+)'", t)
        co = re.search(r"'rail\.collapse':'([^']+)'", t)
        assert ex and co, loc
        assert ex.group(1) != co.group(1)
        seen.add(ex.group(1))
    assert len(seen) == 5                                  # really translated, not copied


@needs_node
def test_head_script_restores_an_open_rail_only_on_wide_desktops():
    h = _html()
    head = h[:h.index("</head>")]
    script = [x for x in re.findall(r"<script>(.*?)</script>", head, re.S) if "adpilot.theme" in x][0]
    assert "adpilot.rail" in script
    cases = [["open", True], ["open", False], ["closed", True], [None, True], ["OPEN", True], ["throw", True]]
    js = r"""
const res=[];
for (const [v, wide] of %s) {
  const attrs={};
  global.document={documentElement:{setAttribute:(k,x)=>{attrs[k]=x;}}};
  global.window={matchMedia:q=>({matches: q==='(min-width:1280px)' ? wide : false})};
  global.localStorage={getItem:k=>{ if(v==='throw') throw new Error('blocked'); return k==='adpilot.rail'?v:null; }};
  %s
  res.push([attrs['data-theme'], attrs['data-rail']||null]);
}
console.log(JSON.stringify(res));""" % (json.dumps(cases), script)
    assert _node(js) == [["day", "open"], ["day", None], ["day", None], ["day", None], ["day", None], ["day", None]]


@needs_node
def test_toggle_flips_aria_saves_on_wide_screens_and_overlay_closes_without_saving():
    s = _script()
    pieces = "\n".join(_pick(n) for n in ("railMq", "railWide", "railDesk", "railOpen", "railOverlay",
                                          "railSaved", "setRail", "syncRail", "closeRailOverlay"))
    js = r"""
const RAIL_KEY='adpilot.rail';
const store={}, attrs={}, btn={attrs:{}, setAttribute(k,v){this.attrs[k]=String(v);}, focus(){focused=true;}};
let focused=false, width=1440, tips=0;
global.window={matchMedia:q=>({matches: Number(q.match(/\d+/)[0]) <= width})};
global.localStorage={getItem:k=>store[k]===undefined?null:store[k], setItem:(k,v)=>{store[k]=String(v);}};
global.document={documentElement:{setAttribute:(k,v)=>{attrs[k]=v;}, removeAttribute:k=>{delete attrs[k];},
  getAttribute:k=>attrs[k]===undefined?null:attrs[k]}, getElementById:id=>id==='railTog'?btn:null};
const $=id=>document.getElementById(id);
const L={'rail.expand':'Expand menu','rail.collapse':'Collapse menu'};
function t(k){ return L[k]; }
function hideRailTip(){ tips++; }
%s
const ACT={};
%s
const out={};
syncRail(); out.start=[btn.attrs['aria-expanded'], btn.attrs['aria-label'], btn.attrs.title];
ACT.toggleRail(); out.open=[attrs['data-rail'], store['adpilot.rail'], btn.attrs['aria-expanded'], btn.attrs['aria-label']];
ACT.toggleRail(); out.closed=[attrs['data-rail']||null, store['adpilot.rail'], btn.attrs['aria-expanded'], btn.attrs.title];
width=1200; store['adpilot.rail']='closed';
ACT.toggleRail(); out.overlay=[attrs['data-rail'], store['adpilot.rail'], railOverlay()];
out.esc=[closeRailOverlay(true), attrs['data-rail']||null, focused, store['adpilot.rail']];
out.again=closeRailOverlay(false);
out.tips=tips;
console.log(JSON.stringify(out));""" % (pieces, re.search(r"ACT\.toggleRail=[^\n]*", s).group(0))
    out = _node(js)
    assert out["start"] == ["false", "Expand menu", "Expand menu"]
    assert out["open"] == ["open", "open", "true", "Collapse menu"]
    assert out["closed"] == [None, "closed", "false", "Expand menu"]
    assert out["overlay"] == ["open", "closed", True]      # narrow desktop: opened, not saved
    assert out["esc"] == [True, None, True, "closed"]      # Esc closes it and returns focus to the toggle
    assert out["again"] is False and out["tips"] >= 4


def test_rail_closes_on_navigation_and_is_relabelled_with_the_language():
    s = _script()
    sv = _pick("switchView")
    assert "closeRailOverlay(false)" in sv
    assert "syncRail()" in _pick("applyI18n")
    assert "if(railOpen()&&railDesk()) return;" in s       # no tooltip while every label shows
    assert "ev.key==='Escape'&&closeRailOverlay(true)" in s
    assert "localStorage.setItem(RAIL_KEY" in s and "const RAIL_KEY='adpilot.rail';" in s


def test_rail_css_expands_pushes_on_wide_overlays_on_narrow_and_leaves_tablet_and_phone():
    css = _css()
    assert ".railtog,.railscrim{display:none}" in css     # hidden unless a desktop rule shows it
    desk = _media(css, "(min-width:1101px)")
    assert ".railtog{position:relative;display:flex" in desk
    assert '[data-rail="open"] .side{width:var(--rail-open)' in desk
    assert '[data-rail="open"] .nav a>span{position:static;width:auto;height:auto;overflow:visible;clip:auto;white-space:normal' in desk
    assert re.search(r":root\{--rail-open:2[3-9]\dpx\}", desk)
    wide = _media(css, "(min-width:1280px)")
    assert '[data-rail="open"]{--cl:calc(var(--fx) + var(--rail-open) + 26px)}' in wide
    narrow = _media(css, "(min-width:1101px) and (max-width:1279px)")
    assert '[data-rail="open"] .railscrim{display:block' in narrow and "--cl" not in narrow
    # the tablet strip and the phone bar never show the toggle or react to data-rail
    for q in ("(min-width:901px) and (max-width:1100px)", "(max-width:900px)"):
        assert "railtog" not in _media(css, q) and "data-rail" not in _media(css, q)


# ---- controls that stay readable ------------------------------------------------------------

def _all_css() -> list[tuple[str, str]]:
    out = [("studio.html", _css())]
    for f in sorted((API / "static").glob("*.css")) + sorted(EXT.glob("*.css")):
        out.append((f.name, f.read_text(encoding="utf-8")))
    for f in sorted(EXT.glob("*.js")):
        out.append((f.name, "\n".join(re.findall(r"'([^'\n]*\{[^'\n]*\})'", f.read_text(encoding="utf-8")))))
    return out


def test_every_select_chevron_rule_also_sets_no_repeat_and_position():
    rule = re.compile(r"([^{}]*)\{([^{}]*)\}")
    found = 0
    for name, css in _all_css():
        if name.startswith("landing") or name.startswith("public-site") or name == "kb.css":
            continue
        for sel, body in rule.findall(css):
            if "select" in sel and "background-image:url(" in body:
                found += 1
                assert "background-repeat:no-repeat" in body and "background-position:" in body, (name, sel.strip())
    assert found >= 4


def test_shared_field_look_beats_a_stale_one_class_extension_rule():
    css = _css()
    m = re.search(r"html\[data-theme\] \.inp,html\[data-theme\] \.pick\{([^}]*)\}", css)
    assert m and "background-color:var(--field)" in m.group(1) and "color:var(--ink)" in m.group(1)
    for theme in ("html[data-theme] select.inp", 'html[data-theme="day"] select.inp'):
        assert theme in css
    # every native field has the theme's fill / ink / border even with no sheet at all
    m = re.search(r":where\(input:not\(\[type=checkbox\][^{]*,select,textarea\)\{([^}]*)\}", css)
    assert m and all(p in m.group(1) for p in ("background-color:var(--field)", "color:var(--ink)", "border:1px solid var(--field-b)"))
    assert re.search(r":where\(input\[type=range\]\)::-webkit-slider-runnable-track\{[^}]*background:var\(--wash\)", css)
    assert re.search(r":where\(select:not\(\[multiple\],\[size\]\)\)\{[^}]*appearance:none", css)
    # the native popups, spinners and pickers follow the theme
    assert "color-scheme:dark" in css[css.index(':root,[data-theme="dusk"]{'):] and "color-scheme:light" in css


def test_extension_selects_leave_room_for_the_shared_chevron():
    intel = (EXT / "60-intelligence.css").read_text(encoding="utf-8")
    assert ".ip-field select{padding-right:32px}" in intel
    assert "'.appub-row select{padding-right:30px}'" in (EXT / "40-publish.js").read_text(encoding="utf-8")
    assert "'.ix-form select{padding-right:30px}'" in (EXT / "40-intel.js").read_text(encoding="utf-8")
    net = (EXT / "30-networks.js").read_text(encoding="utf-8")
    assert ".net-pick select{" in net and "background:var(--field)" not in net   # a shorthand would wipe the chevron


# ---- video editor save bar ----------------------------------------------------------------

def test_video_save_bar_is_the_last_item_of_the_right_column():
    js = (EXT / "30-video.js").read_text(encoding="utf-8")
    assert "right.appendChild(h('div', { cls: 'vx-foot' }" in js
    assert "wrap.appendChild(h('div', { cls: 'vx-foot' }" not in js
    css = (API / "static" / "video-editor.css").read_text(encoding="utf-8")
    assert ".vx-ed>div:last-child{align-self:stretch;display:flex;flex-direction:column}" in css
    foot = re.search(r"(?m)^\.vx-foot\{([^}]*)\}", css).group(1)
    assert "position:sticky" in foot and "margin-top:auto" in foot and "bottom:calc(12px - var(--cb" in foot
    # "+ Add scene" stays visible at the end of the scrolling strip (sticky, opaque)
    assert ".vx-strip>.btn{flex:none;align-self:center;position:sticky;right:2px;z-index:2}" in css
    assert ".vx-ed .vx-strip>.btn.ghost{background:var(--work);" in css
