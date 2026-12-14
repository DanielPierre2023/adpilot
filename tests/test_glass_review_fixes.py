"""AdPilot Glass, review fixes (stage 5): static checks on studio.html, the extension
bundles and scripts/ui_smoke.py for each finding fixed. The layout itself is measured in a
real browser by tests/e2e/test_glass_layout.py."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "adpilot" / "api"
STUDIO = API / "studio.html"
EXT = API / "static" / "ext"
LANGS = ("en", "ro", "el", "fr", "de")


def _css() -> str:
    css = "\n".join(re.findall(r"<style>(.*?)</style>", STUDIO.read_text(encoding="utf-8"), re.S))
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _block_after(css: str, head: str) -> str:
    """The body of the at-rule / rule that starts with ``head`` (brace matched)."""
    i = css.index(head)
    j = css.index("{", i)
    depth = 0
    for k in range(j, len(css)):
        depth += {"{": 1, "}": -1}.get(css[k], 0)
        if depth == 0:
            return css[j + 1:k]
    raise AssertionError(head)


def _vars(rule_body: str) -> set[str]:
    return set(re.findall(r"(--[\w-]+)\s*:", rule_body))


def _rules(block: str) -> dict[str, str]:
    return {sel.strip(): body for sel, body in re.findall(r"([^{};]+)\{([^{}]*)\}", block)}


# ---- 1. glass fallbacks: Dusk-only values never leak into Daylight -------------------
def test_every_fallback_sets_the_same_variables_for_dusk_and_daylight():
    css = _css()
    for head in ("@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px)))",
                 "@media (prefers-reduced-transparency:reduce)"):
        rules = _rules(_block_after(css, head))
        dusk = [b for s, b in rules.items() if "--" in b and s != '[data-theme="day"]']
        day = [b for s, b in rules.items() if s == '[data-theme="day"]']
        assert len(dusk) == 1 and len(day) == 1, (head, list(rules))
        assert _vars(dusk[0]) == _vars(day[0]), head
        # <html> is :root in Daylight too: the Dusk rule must exclude it
        dsel = next(s for s, b in rules.items() if b == dusk[0])
        assert dsel == ':root:not([data-theme="day"])', dsel
    nobf = _rules(_block_after(css, "@supports not ((backdrop-filter"))['[data-theme="day"]']
    assert "--field:rgba(255,255,255,.95)" in nobf          # inputs stay light under dark text


# ---- 2 + 5. one content frame; tablet padding actually applies ------------------------
def test_one_frame_drives_top_bar_rail_and_every_view():
    css = _css()
    root = _block_after(css, ":root{")
    assert "--fx:max(20px,calc((100vw - var(--frame)) / 2))" in root and "--cl:calc(var(--fx) + 84px)" in root
    assert re.search(r"\.content\{[^}]*padding:12px var\(--fx\) var\(--cb\) var\(--cl\)", css)
    assert re.search(r"\.top\{display:grid;[^}]*padding:16px var\(--fx\) 12px", css)
    assert re.search(r"\.side\{position:fixed;left:var\(--fx\)", css)
    # the tablet override is a custom property on :root, so source order cannot defeat it
    tab = _block_after(css, "@media (min-width:901px) and (max-width:1100px)")
    assert ":root{--fx:18px;--cl:18px;--cb:48px}" in tab
    assert not re.search(r"\.content\{[^}]*padding", tab)
    # narrower reading columns keep the frame's left edge (no centring)
    assert ".wrap{max-width:none;margin:0}" in css


def test_extension_pages_fill_the_frame_instead_of_their_own_caps():
    caps = {EXT / "40-billing.js": ".bl-wrap{max-width:1040px}", EXT / "40-intel.js": "max-width:1100px}",
            EXT / "40-agency.js": ".ag-wide>*{max-width:1000px}", EXT / "60-intelligence.css": ".ip-wrap{max-width:980px}",
            API / "static" / "product-studio.css": ".px{max-width:1120px}",
            API / "static" / "video-editor.css": ".vx{max-width:1120px}"}
    for f, cap in caps.items():
        assert cap not in f.read_text(encoding="utf-8"), f.name


# ---- 3. tab bar: no clipped shadow or focus ring --------------------------------------
def test_tab_bar_only_scrolls_where_it_can_overflow_and_leaves_room_for_shadow_and_ring():
    css = _css()
    base = re.search(r"\.tabbar\{position:relative;[^}]*\}", css).group(0)
    assert "overflow:visible" in base and "overflow-x:auto" not in base
    tab = _block_after(css, "@media (min-width:901px) and (max-width:1100px)")
    row = re.search(r"\.top \.tabbar\{[^}]*\}", tab).group(0)
    assert "overflow-x:auto" in row and "padding:30px 8px" in row and "margin:-30px -8px" in row
    assert "pointer-events:none" in row and ".top .tabbar .tab{pointer-events:auto}" in tab
    assert ".top .tabpill{top:30px}" in tab


# ---- 4. selected Dusk / Daylight is obvious -------------------------------------------
def test_selected_theme_option_uses_the_accent_in_both_themes():
    css = _css()
    assert ".seg2 input:checked+span{background:var(--accent);color:#fff" in css
    assert ".thopt:has(input:checked){border-color:var(--accent-line);background:var(--accent-soft)" in css
    assert ".thopt input:checked~.thck{background:var(--accent)" in css
    assert STUDIO.read_text(encoding="utf-8").count('class="thck"') == 2


def _lum(hexc: str) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def test_white_on_the_accent_passes_and_the_state_differs_by_3_to_1_in_dusk():
    accent = "#0E7D9C"
    assert (1.05) / (_lum(accent) + 0.05) >= 4.5                     # label on the selected pill
    unselected = "#212839"                                            # --inner over the Dusk menu
    hi, lo = sorted((_lum(accent), _lum(unselected)), reverse=True)
    assert (hi + 0.05) / (lo + 0.05) >= 3.0                           # non-text state contrast


# ---- 6. tile chips truncate with an ellipsis and keep the start of the text -----------
def test_tile_chips_are_block_containers_with_a_title():
    css = _css()
    chip = re.search(r"\.db-chip\{[^}]*\}", css).group(0)
    assert "display:inline-block" in chip and "text-overflow:ellipsis" in chip and "inline-flex" not in chip
    when = re.search(r"\.db-chip\.when\{[^}]*\}", css).group(0)
    assert "text-align:left" in when and "justify-content" not in when
    html = STUDIO.read_text(encoding="utf-8")
    assert '<span class="db-chip" title="${esc(m.chip)}">' in html
    assert '<span class="db-chip when" title="${esc(m.when)}">' in html


# ---- 7. word gaps in bold Archivo headings ------------------------------------------
def test_display_headings_get_extra_word_spacing():
    css = _css()
    m = re.search(r"([^{}]*)\{word-spacing:\.06em\}", css)
    assert m and {"h1", "h2", "h3", ".db-ct", ".dash-h1"} <= {x.strip() for x in m.group(1).split(",")}


# ---- 9 + 10 + 11. tablet grid, scene labels, phone credits and the onboarding fade ----
def test_tablet_grid_phone_credits_scene_labels_and_onboarding_fade():
    css = _css()
    tab = _block_after(css, "@media (max-width:1100px){\n    .db-grid")
    assert ".db-act{grid-column:auto}" in tab                     # calendar and activity side by side
    assert "@media (max-width:1399px){.sc-dim{display:none}}" in css
    assert ".sc-dim.a{left:12px;bottom:12px}" in css
    phone = css[css.index("@media (max-width:900px){\n    body"):]
    phone = phone[:phone.index("@media (prefers-reduced-motion")]
    assert ".top .credits" not in phone and ".credits .t{position:absolute;width:1px" in phone
    assert ".credits .t{display:none}" not in css               # visually hidden, still in the name
    assert ".db-ob-steps.fade{-webkit-mask-image:linear-gradient(" in css
    html = STUDIO.read_text(encoding="utf-8")
    assert "function obFade(){" in html and "obFade();\n}" in html


# ---- 8. Billing credits read as remaining, like the dashboard -------------------------
def test_billing_credits_meter_shows_what_is_left():
    js = (EXT / "40-billing.js").read_text(encoding="utf-8")
    assert "function meterLeft(label, left, total, extra)" in js
    assert "meterLeft(t('bill.credits'), Math.max(0, c.remaining || 0), al + bought" in js
    assert "t('usage.left', { left: num(left), total: num(total) })" in js


# ---- 12. API key scopes are translated ------------------------------------------------
def test_api_key_scope_labels_exist_in_every_language():
    js = (EXT / "40-agency.js").read_text(encoding="utf-8")
    for key in ("ag.scope.read", "ag.scope.generate", "ag.scope.publish", "ag.scope.approvals", "ag.revoked"):
        assert js.count(f"'{key}':") == len(LANGS), key
    assert "' ' + scopeLabel(b[0])" in js and "value: s })" in js           # raw scope stays the value
    assert "text: 'revoked'" not in js


# ---- 13. ui_smoke screenshots the whole view at 1440 ----------------------------------
def test_ui_smoke_takes_whole_view_screenshots_at_1440():
    src = (ROOT / "scripts" / "ui_smoke.py").read_text(encoding="utf-8")
    assert "DESKTOP = (1440, 900)" in src
    assert "def _full_shot(" in src and "set_viewport_size" in src
    assert "_full_shot(page, str(shots /" in src


# ==== round 2 (findings 13-24) ==========================================================
def _tok(theme: str) -> dict[str, str]:
    head = ':root,[data-theme="dusk"]{' if theme == "dusk" else '[data-theme="day"]{'
    return dict(re.findall(r"(--[\w-]+):([^;]+);", _block_after(_css(), head.rstrip("{"))))


def _rgba(v: str):
    v = v.strip()
    if v.startswith("#"):
        x = v[1:]
        return (int(x[0:2], 16), int(x[2:4], 16), int(x[4:6], 16), 1.0)
    p = [float(q) for q in re.match(r"rgba?\(([^)]*)\)", v).group(1).split(",")]
    return (p[0], p[1], p[2], p[3] if len(p) > 3 else 1.0)


def _over(top, bottom):
    a = top[3]
    return tuple(top[i] * a + bottom[i] * (1 - a) for i in range(3)) + (1.0,)


def _rl(c):
    def ch(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def _cr(a, b):
    x, y = sorted((_rl(a), _rl(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


# ---- 16. small status text on its tinted fill, and muted labels on hover fills -----------
def test_status_text_on_tinted_fills_keeps_4_5_to_1_on_the_brightest_panel():
    # the brightest rendered glass-panel pixel measured in Chromium (Dusk: the clay glow
    # through the blurred, saturated panel), plus the Daylight panel over white
    brightest = {"dusk": (86, 67, 55, 1.0), "day": (255, 255, 255, 1.0)}
    pairs = (("--bad", "--bad-soft"), ("--warn-ink", "--warn-soft"), ("--muted", "--wash"),
             ("--muted", "--inner2"), ("--muted", "--inner"), ("--ok-ink", "--ok-soft"))
    for theme, panel in brightest.items():
        tok = _tok(theme)
        for fg, fill in pairs:
            bg = _over(_rgba(tok[fill]), panel)
            r = _cr(_over(_rgba(tok[fg]), bg), bg)
            assert r >= 4.5, (theme, fg, fill, round(r, 2))
    # muted stays below the secondary ink in the Dusk hierarchy
    dusk = _tok("dusk")
    assert _rgba(dusk["--muted"])[3] <= _rgba(dusk["--ink-soft"])[3]


# ---- 15. text straight on the scene (measured per pixel in tests/e2e/test_glass_a11y.py)
def test_on_scene_tokens_and_the_dimmer_scene_behind_the_content():
    assert _tok("dusk")["--on-scene"] == "#fff" and _tok("day")["--on-scene"] == "#2B3245"
    css = _css()
    assert "rgba(224,176,121,.30),transparent 65%)}" in css                 # Dusk clay glow
    assert re.search(r"\.sc-prism\{[^}]*opacity:\.38\}", css)


# ---- 17. account menu: focus the selected theme, cap the height under the button ---------
def test_account_menu_focuses_the_checked_theme_and_caps_its_height():
    html = STUDIO.read_text(encoding="utf-8")
    body = html[html.index("function openAcct("):html.index("function closeAcct(")]
    assert "m.querySelector('input[name=themeQuick]:checked')" in body
    assert "m.style.maxHeight=Math.max(160,innerHeight-top-12)+'px'" in body


# ---- 18. credits pill: the visible text is the accessible name --------------------------
def test_credits_pill_keeps_its_visible_text_as_the_name():
    html = STUDIO.read_text(encoding="utf-8")
    body = html[html.index("function renderCredits("):html.index("async function refreshTopCredits(")]
    assert "setAttribute('aria-label'" not in body and "el.removeAttribute('aria-label')" in body
    assert "el.setAttribute('title',lbl)" in body


# ---- 19. mini calendar: weekday column headers inside the grid ---------------------------
def test_mini_calendar_weekday_row_is_the_grids_header_row():
    html = STUDIO.read_text(encoding="utf-8")
    assert re.search(r'<div id="dashGrid" role="grid">\s*<div class="db-wd" id="dashWd" role="row"></div>\s*'
                     r'<div class="db-days" id="dashDays" role="rowgroup"></div>\s*</div>', html)
    assert '<span role="columnheader" aria-label="${esc(wdl[i])}">${esc(w)}</span>' in html
    assert "$('dashGrid').setAttribute('aria-label',mt)" in html


# ---- 21. Scheduled popover is a disclosure, not a dialog --------------------------------
def test_scheduled_popover_is_a_disclosure_region():
    html = STUDIO.read_text(encoding="utf-8")
    assert 'data-act="dashSched" aria-expanded="false">' in html
    assert 'data-act="dashSched" aria-expanded="false" aria-haspopup' not in html
    body = html[html.index("ACT.dashSched=el=>{"):html.index("ACT.dashBrandMenu=")]
    assert ",'region',t('dash.nextPosts')," in body and "'dialog'" not in body


# ---- 22. programmatic smooth scrolling honours prefers-reduced-motion --------------------
def test_no_unconditional_smooth_scrolling():
    files = [STUDIO] + sorted(EXT.glob("*.js"))
    for p in files:
        s = p.read_text(encoding="utf-8")
        assert not re.search(r"behavior\s*:\s*['\"]smooth['\"]", s), p.name
    assert "prefers-reduced-motion: reduce" in (EXT / "40-publish.js").read_text(encoding="utf-8")
    assert "function scrollBehavior(){" in STUDIO.read_text(encoding="utf-8")


# ---- 23. French calendar legend names the categories in the plural -----------------------
def test_french_legend_uses_plural_category_labels():
    html = STUDIO.read_text(encoding="utf-8")
    assert "'dash.lg.sched':'Programmées','dash.lg.pub':'Publiées'" in html


# ---- 24. publish calendar: aria-current="date" is today only ------------------------------
def test_publish_calendar_marks_today_not_the_focused_day_as_current():
    js = (EXT / "40-publish.js").read_text(encoding="utf-8")
    assert "if (dayKey(d) === today) cell.setAttribute('aria-current', 'date');" in js
    body = js[js.index("if (calendar.focus && dayKey(d) === calendar.focus) {"):]
    body = body[:body.index("wireDrop(cell")]
    assert "aria-current" not in body and "t('pub.focusDay')" in body and "cls: 'sr-only'" in body
    assert js.count("'pub.focusDay':") == len(LANGS)
