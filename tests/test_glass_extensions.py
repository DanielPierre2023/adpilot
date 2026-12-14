"""AdPilot Glass, stage 3b: the extension views (static/ext/*.js, 60-intelligence.css,
product-studio.css, video-editor.css, remix.css, cartoon.css) in both themes.

Pure source checks: extension CSS uses the shared theme tokens instead of fixed colours
(only data defaults and semantic overlays are allowed), select fields keep the shared
chevron, text that sits straight on the scene uses full ink and stays >= 4.5:1 over the
brightest glow, outlined chips replace tinted-on-tinted ones, and a few layout fixes
(video head, product title, calendar toolbar) stay in place."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "adpilot" / "api" / "static"
EXT = STATIC / "ext"
STUDIO = ROOT / "adpilot" / "api" / "studio.html"

CSS_FILES = [EXT / "60-intelligence.css", STATIC / "product-studio.css", STATIC / "video-editor.css",
             STATIC / "remix.css", STATIC / "cartoon.css"]
JS_FILES = sorted(EXT.glob("*.js"))

# Colour literals that are data or meaning, not theme: defaults for colour pickers and
# creative layers, the network brand colours a badge is painted with, the media letterbox
# (#000) and the red "unsafe zone" hatch over a creative. Everything else is a token.
ALLOWED = {
    "30-networks.js": {"#fff", "#0F172A"},                 # text on the dark --side badge / on a light brand colour
    "30-video.js": {"#0f172a", "#000", "#ffd60a"},         # scene colour default, video letterbox, caption accent default
    "40-agency.js": {"rgba(127,140,160,.28)", "#0E7D9C", "#C2905A", "#5C6473", "#A0703A", "#13172A"},  # SVG attrs (overridden by CSS classes) + picker defaults
    "40-billing.js": {"#fff", "rgba(255,255,255,.3)"},     # text on the dark --side banner
    "40-placements.js": {"rgba(239,68,68,.22)", "rgba(239,68,68,.08)", "#fff", "#ffffff", "#0e7d9c"},
    "40-publish.js": {"#fff", "#0f1016"},                  # white on --accent, media letterbox
    "45-planner.js": {"#fff"},                             # white on the --accent "build" phase bar
    "95-help.js": {"#fff"},                                # white on the dark --side step number
    "60-intelligence.css": {"#fff", "rgba(14,125,156,.28)", "rgba(255,255,255,.30)"},  # the CTA gradient button
    "video-editor.css": {"#000", "#fff"},
}
COLOUR = re.compile(r"#[0-9A-Fa-f]{3,8}\b|rgba?\([^)]*\)")


def _colours(path: Path) -> set[str]:
    src = path.read_text(encoding="utf-8")
    # ignore regexes that validate hex input (/^#[0-9a-fA-F]{6}$/) and comments
    src = re.sub(r"/\^#\[[^/]*/", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return {m.group(0) for m in COLOUR.finditer(src)}


def test_extension_styles_use_theme_tokens_not_fixed_colours():
    for f in CSS_FILES + JS_FILES:
        extra = _colours(f) - ALLOWED.get(f.name, set())
        assert not extra, (f.name, sorted(extra))


def test_select_fields_keep_the_shared_chevron():
    # a background shorthand on a .inp rule wipes the select chevron (Dusk) or tiles it
    # across the whole field (Daylight); background-color is the safe property
    rule = re.compile(r"([^{}'\"]*\.inp[^{}]*)\{([^}]*)\}")
    for f in CSS_FILES + JS_FILES:
        for sel, body in rule.findall(f.read_text(encoding="utf-8")):
            assert not re.search(r"(^|;)\s*background\s*:", body), (f.name, sel.strip())
    vx = (STATIC / "video-editor.css").read_text(encoding="utf-8")
    assert ".vx select.inp{padding-right:30px}" in vx                 # text clears the chevron


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb) -> float:
    def f(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = rgb
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def _ratio(a, b) -> float:
    x, y = _lum(a), _lum(b)
    return (max(x, y) + .05) / (min(x, y) + .05)


def test_text_on_the_scene_uses_full_ink_and_keeps_4_5_to_1_over_the_glows():
    css = {
        "60-intelligence.css": (EXT / "60-intelligence.css").read_text(encoding="utf-8"),
        "product-studio.css": (STATIC / "product-studio.css").read_text(encoding="utf-8"),
        "video-editor.css": (STATIC / "video-editor.css").read_text(encoding="utf-8"),
        "95-help.js": (EXT / "95-help.js").read_text(encoding="utf-8"),
        "40-publish.js": (EXT / "40-publish.js").read_text(encoding="utf-8"),
    }
    assert ".ip-wrap>.ip-sub{color:var(--ink)" in css["60-intelligence.css"]
    assert ".ip-wrap>.ip-empty{color:var(--ink)}" in css["60-intelligence.css"]
    assert ".px .px-lede{color:var(--ink)" in css["product-studio.css"]
    assert re.search(r"\.vx-empty\{[^}]*color:var\(--ink\)", css["video-editor.css"])
    assert ".hp-sub{font-size:13px;color:var(--ink)" in css["95-help.js"]
    assert ".appub-cal>.appub-note{color:var(--ink)}" in css["40-publish.js"]
    assert re.search(r"\.appub-legend\{[^}]*color:var\(--ink\)", css["40-publish.js"])
    # the tokens behind it: Dusk ink over the brightest scene glow, Daylight ink over the lightest
    html = STUDIO.read_text(encoding="utf-8")
    dusk = re.search(r':root,\[data-theme="dusk"\]\{[^}]*--ink:(#[0-9A-Fa-f]{6})', html).group(1)
    day = re.search(r'\[data-theme="day"\]\{[^}]*--ink:(#[0-9A-Fa-f]{6})', html).group(1)
    assert _ratio(_hex(dusk), (40, 110, 140)) >= 4.5
    assert _ratio(_hex(day), (243, 227, 204)) >= 4.5


def test_tinted_chips_are_outlined_so_text_stays_readable_on_dusk_tiles():
    ip = (EXT / "60-intelligence.css").read_text(encoding="utf-8")
    for sel in (".ip-chip{background:transparent", ".ip-chip.warn{background:transparent",
                ".ip-chip.bad{background:transparent", ".ip-chip.ok{background:transparent"):
        assert sel in ip, sel
    ag = (EXT / "40-agency.js").read_text(encoding="utf-8")
    assert ".ag-badge.bad{color:var(--bad);border-color:var(--bad-line);background:transparent}" in ag
    pub = (EXT / "40-publish.js").read_text(encoding="utf-8")
    assert ".appub-chip .appub-net{background:transparent;border:1px solid var(--line2)" in pub


def test_calendar_chips_and_key_share_the_status_colours():
    pub = (EXT / "40-publish.js").read_text(encoding="utf-8")
    for st, tok in (("posted", "--ok"), ("failed", "--bad"), ("awaiting_approval", "--clay"), ("scheduled", "--teal")):
        assert re.search(rf"\.appub-chip[^']*\.{st}[^']*\{{--st:var\({tok}\)", pub), st
        assert re.search(rf"\.appub-legend \.{st}\{{--st:var\({tok}\)", pub), st
    assert "'.appub-cal-tb .btn.sm.nav{flex:0 0 40px;width:40px" in pub    # round arrows, also on phones
    assert re.search(r"@media \(max-width:640px\)\{'.*?'\.appub-sheet\{[^}]*background:var\(--pop-solid\)", pub, re.S)


def test_video_view_head_and_empty_state_layout():
    vx = (STATIC / "video-editor.css").read_text(encoding="utf-8")
    assert re.search(r"\.vx-head h1\{[^}]*margin-right:auto", vx)             # buttons group on the right
    assert re.search(r"\.vx-empty\{grid-column:1/-1", vx)                     # empty state spans the list
    assert re.search(r"\.vx-head \.vx-tag\{background:var\(--pop-solid\)", vx)  # status chip readable on the scene


def test_product_studio_shows_its_title_once():
    js = (EXT / "35-product.js").read_text(encoding="utf-8")
    assert js.count("T('px.title')") == 1
    assert "h('p', { cls: 'px-sub px-lede', text: T('px.sub') })" in js


def test_remix_cartoon_and_planner_follow_the_glass_views():
    rx = (STATIC / "remix.css").read_text(encoding="utf-8")
    ct = (STATIC / "cartoon.css").read_text(encoding="utf-8")
    cp = (EXT / "45-planner.js").read_text(encoding="utf-8")
    # the sublines sit straight on the scene: full ink (4.5:1 over the glows, see above)
    assert ".rx>.rx-sub{color:var(--ink)" in rx
    assert ".ct>.ct-sub{color:var(--ink)" in ct
    assert "'.cp>.cp-sub{color:var(--ink)" in cp
    assert re.search(r"\.cp-empty\{[^}]*color:var\(--ink\)", cp)
    # the mode tabs on the scene are a glass segment; the active tab is the dark pill
    for src, p in ((rx, "rx"), (ct, "ct")):
        assert re.search(rf"\.{p}-tabs\{{[^}}]*background:var\(--glass\)", src), p
        assert f".{p}-tab.on{{background:var(--solid);color:var(--on-solid)" in src, p
    # cards are glass; uploads, results and pose sheets are solid work surfaces
    for src, p in ((rx, "rx"), (ct, "ct"), (cp, "cp")):
        assert re.search(rf"\.{p}-card\{{background:var\(--panel\);border:1px solid var\(--glass-b\)", src), p
    assert ".rx-drop,.rx-result,.rx-runs{--panel:var(--work)" in rx
    assert ".ct-drop,.ct-result,.ct-runs,.ct-sheet{--panel:var(--work)" in ct
    assert "'.cp-mini{--panel:var(--work)" in cp
    # the accent is a fill; accent as text is --accent2 (Dusk --accent on glass is < 4.5:1)
    for name, src in (("remix.css", rx), ("cartoon.css", ct), ("45-planner.js", cp),
                      ("video-editor.css", (STATIC / "video-editor.css").read_text(encoding="utf-8"))):
        assert not re.search(r"(?<![-\w])color:var\(--accent\)", src), name


def test_cast_presenters_and_storyboard_fit_the_editor():
    vx = (STATIC / "video-editor.css").read_text(encoding="utf-8")
    assert ".vx-tiles{--panel:var(--work)" in vx                              # faces on a neutral ground
    assert ".vx-sb.on .vx-sb-n b{color:var(--accent2)}" in vx
    js = (EXT / "30-video.js").read_text(encoding="utf-8")
    assert "tabCast.setAttribute('aria-selected'" in js                       # role=tablist has real tabs


def test_every_rail_view_has_a_studio_icon_and_a_label_in_every_language():
    html = STUDIO.read_text(encoding="utf-8")
    icons = set(re.findall(r"^\s+([a-z]+):'<", html[html.index("const _EXT_ICONS={"):html.index("function _extOk")], re.M))
    seen = {}
    for f in JS_FILES:
        src = f.read_text(encoding="utf-8")
        for vid, label, icon in re.findall(r"registerView\(\{ id: '([\w-]+)', label: '([\w.]+)', icon: '(\w+)'", src):
            assert icon in icons, (f.name, vid, icon)
            seen.setdefault(icon, []).append(vid)
            # the rail tooltip is the label: one string per language (en, ro, el, fr, de)
            assert len(re.findall(rf"'{re.escape(label)}':\s*'[^']+'", src)) == 5, (f.name, label)
    for vid in ("remix", "cartoon", "planner"):
        icon = next(i for i, v in seen.items() if vid in v)
        assert seen[icon] == [vid], (vid, icon, seen[icon])                       # its own icon in the rail
