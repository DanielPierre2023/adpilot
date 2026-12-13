"""AdPilot Glass (stage 3a): the core studio views read well in both themes.

Pure checks on studio.html's CSS and templates: the tokens added for text that sits straight
on the drawn scene, the neutral ground behind creatives and the danger button exist in both
themes and keep 4.5:1; light colours are only hard-coded where the surface is deliberately
light in both themes (a white logo plate, the active rail icon, editor handles...); the
creative editor and the result cards keep solid neutral work surfaces; the account menu's
.mi rules no longer leak onto the brand-map inputs that share the class; the phone editor
header stays on one line; a second sign-in layer (reset / invite links) hides the card under
it."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "adpilot" / "api" / "studio.html"

DUSK = ':root,[data-theme="dusk"]{'
DAY = '[data-theme="day"]{'
# what can sit behind text that has no panel: the page base and the brightest parts of the scene
SCENE = {DUSK: ("#1A2840", "#2C5878", "#3E6F8C", "#7A6248"),
         DAY: ("#E8EDF4", "#FFFFFF", "#CFE7F0", "#F3E3CC")}


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _css() -> str:
    css = "\n".join(re.findall(r"<style>(.*?)</style>", _html(), re.S))
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _block(css: str, head: str) -> str:
    i = css.index(head)
    return css[i:css.index("}", i)]


def _rules(css: str):
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield m.group(1).strip(), m.group(2)


def _rule(css: str, selector: str) -> str:
    found = [d for s, d in _rules(css) if s.split("\n")[-1].strip() == selector]
    assert found, selector
    return ";".join(found)


def _tok(head: str) -> dict:
    return dict(re.findall(r"(--[\w-]+):([^;]+);", _block(_css(), head)))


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


# ---- tokens -------------------------------------------------------------------------------

NEW_TOKENS = ("--on-scene", "--scene-shadow", "--stage", "--stage-grid", "--bad-btn")


def test_sweep_tokens_exist_in_both_themes():
    for head in (DUSK, DAY):
        tok = _tok(head)
        missing = [t for t in NEW_TOKENS if t not in tok]
        assert not missing, (head, missing)


def test_text_straight_on_the_scene_keeps_4_5_to_1():
    for head, behind in SCENE.items():
        tok = _tok(head)
        for b in behind:
            bg = _rgba(b)
            fg = _over(_rgba(tok["--on-scene"]), bg)
            assert _ratio(fg, bg) >= 4.5, (head, b, round(_ratio(fg, bg), 2))


def test_red_text_on_soft_red_and_on_the_danger_button_keeps_4_5_to_1():
    for head, behind in SCENE.items():
        tok = _tok(head)
        for b in behind:
            panel = _over(_rgba(tok["--panel"]), _rgba(b))
            soft = _over(_rgba(tok["--bad-soft"]), panel)           # .pillx.bad, failed-slot notes
            assert _ratio(_rgba(tok["--bad"]), soft) >= 4.5, (head, b, "pill")
            btn = _over(_rgba(tok["--bad-btn"]), _rgba(b))           # Delete brand sits on the scene
            assert _ratio(_rgba(tok["--bad"]), btn) >= 4.5, (head, b, "button")
    css = _css()
    assert "background:var(--bad-btn)" in _rule(css, ".btn.danger")


def test_secondary_text_that_has_no_panel_uses_the_scene_token():
    css = _css()
    for sel in (".dash-sub", ".rhead .s", ".mapstatus", ".tabs button", "#studioEmpty", ".empty"):
        assert "color:var(--on-scene)" in _rule(css, sel), sel


def test_edited_badge_reads_on_its_white_chip_in_both_themes():
    css = _css()
    rule = _rule(css, ".card .edited")
    assert "color:var(--teal3)" in rule and "rgba(255,255,255,.94)" in rule
    teal3 = re.search(r"--teal3:(#[0-9A-Fa-f]{6})", css).group(1)
    assert _ratio(_rgba(teal3), (255, 255, 255, 1.0)) >= 4.5


# ---- no leftover light surfaces -------------------------------------------------------------

# surfaces that are light on purpose in both themes (or only inside the day theme)
LIGHT_OK = {".nav a.on",                       # active icon on the always-dark rail
            '[data-theme="day"] .topbrand .logo', ".db-count", ".db-pbar span", ".db-pin.on",
            ".bstrip .monogram img", ".logoprev:has(img)",   # logos are judged on a white plate
            ".ed-h",                           # editor resize handles on the canvas
            ".card .edited"}                   # small chip over the creative


def test_light_colours_are_only_hard_coded_where_the_surface_is_meant_to_be_light():
    bad = []
    pat = re.compile(r"#fff\b|#ffffff\b|#F7F8FB|rgba\(255,\s*255,\s*255,\s*(0?\.[5-9]\d*|1)\)", re.I)
    for sel, decl in _rules(_css()):
        sel = sel.split("\n")[-1].strip()
        if sel.startswith("--") or ":root" in sel or sel == '[data-theme="day"]':
            continue
        for d in decl.split(";"):
            d = d.strip()
            if re.match(r"background(-color)?:", d) and pat.search(d) and sel not in LIGHT_OK:
                bad.append((sel, d))
    assert bad == []


def test_logo_preview_uses_the_field_fill_until_there_is_a_logo():
    css = _css()
    rule = _rule(css, ".logoprev")
    assert "background:var(--field)" in rule and "#fff" not in rule
    assert "background:#fff" in _rule(css, ".logoprev:has(img)")


def test_card_template_has_no_inline_colours():
    h = _html()
    assert "#9aa0ad" not in h
    assert 'style="stroke:#fff"' not in h
    assert '<span class="noimg">${esc(t(\'card.noImage\'))}</span>' in h
    assert "color:var(--muted)" in _rule(_css(), ".card .noimg")


# ---- solid work surfaces --------------------------------------------------------------------

def test_creatives_sit_on_a_solid_neutral_stage():
    css = _css()
    assert "background:var(--stage)" in _rule(css, ".card .imgwrap,.slot .imgwrap")
    assert "background:var(--work)" in _rule(css, ".ed")
    wrap = _rule(css, ".ed-stage-wrap")
    assert "background:var(--stage)" in wrap and "var(--stage-grid)" in wrap and "44px 44px" in wrap
    for head in (DUSK, DAY):
        tok = _tok(head)
        stage = _rgba(tok["--stage"])
        assert stage[3] == 1.0, head                          # opaque: no glass under creatives
        r, g, b = stage[:3]
        assert max(r, g, b) - min(r, g, b) <= 16, head        # neutral grey, not tinted


def test_phone_editor_head_stays_on_one_line():
    css = _css()
    i = css.index("@media (max-width:900px){")
    phone = css[i:css.index("@media (prefers-reduced-motion", i)]
    assert ".ed-head{flex-wrap:nowrap;" in phone
    assert re.search(r"\.ed-title\{[^}]*text-overflow:ellipsis", phone)
    # the save status stays in the accessibility tree, only visually hidden
    assert re.search(r"\.ed-status\{position:absolute;width:1px;height:1px;overflow:hidden;clip:", phone)


# ---- menus / overlays -----------------------------------------------------------------------

def test_account_menu_item_rules_do_not_leak_onto_map_inputs():
    css = _css()
    sels = [s.split("\n")[-1].strip() for s, _ in _rules(css)]
    leaked = [s for s in sels if re.search(r"(^|,)\s*\.mi([:.\[ ]|$)", s)]
    assert leaked == [], leaked
    assert ".acct .mi" in sels
    # the brand-map inputs still carry the class their reader looks for
    assert "card.querySelectorAll('.mi')" in _html()


def test_a_second_sign_in_layer_hides_the_card_under_it():
    css = _css()
    rule = _rule(css, ".authwrap.on:not(#authWrap)")
    assert "background:var(--scrim)" in rule and "backdrop-filter:blur(" in rule
    assert ".authcard h1,.authcard h2" in [s.split("\n")[-1].strip() for s, _ in _rules(css)]


def test_error_toast_close_button_is_darker_than_the_toast():
    assert "background:rgba(0,0,0,.24)" in _rule(_css(), ".toast.bad button")
