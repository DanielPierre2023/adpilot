"""AdPilot Glass, accessibility review fixes (round 2), measured in Chromium: text that sits
straight on the drawn scene keeps 4.5:1 at every pixel; the account menu starts on the
selected theme and fits short windows; the credits pill's name is its visible text; the
mini calendar has weekday column headers; the top tabs stay navigation links; the
Scheduled popover is a disclosure; scrolling honours reduced motion; dashboard stars and
pins are stored per user id, never by email. Local server, JSON store; no external network.
Skipped without Playwright/Chromium."""
from __future__ import annotations

import io

import pytest

from tests.e2e.test_glass_layout import _ctx, _sign_in, base_url, browser  # noqa: F401  (fixtures)

pytest.importorskip("playwright.sync_api")
Image = pytest.importorskip("PIL.Image")


def _lin(v: int) -> float:
    v /= 255
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


_LIN = [_lin(i) for i in range(256)]


def _lum(c) -> float:
    return 0.2126 * _LIN[int(round(c[0]))] + 0.7152 * _LIN[int(round(c[1]))] + 0.0722 * _LIN[int(round(c[2]))]


_COLOR_JS = """t => { const e = document.createElement('i'); e.style.color = t; document.body.appendChild(e);
  const m = getComputedStyle(e).color.match(/[\\d.]+/g).map(Number); e.remove(); return m; }"""


@pytest.mark.parametrize("theme", ["dusk", "day"])
def test_text_on_the_scene_keeps_4_5_to_1_at_every_pixel(browser, base_url, theme):
    """--on-scene text has no panel behind it, so it is checked against the rendered scene
    itself (every 4th pixel), not against a few sampled colours."""
    worst = []
    for w, h in ((1440, 900), (1920, 1080), (1000, 800), (390, 844)):
        ctx = _ctx(browser, base_url, w, h, theme=theme)
        page = ctx.new_page()
        page.goto(base_url + "/app")
        page.wait_for_timeout(500)
        tok = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--on-scene').trim()")
        col = page.evaluate(_COLOR_JS, tok)
        page.add_style_tag(content="body>*:not(.scene){visibility:hidden!important}")
        page.wait_for_timeout(250)
        img = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        ctx.close()
        a = col[3] if len(col) > 3 else 1.0
        px = img.load()
        lo = (99.0, None)
        for y in range(0, h, 4):
            for x in range(0, w, 4):
                bg = px[x, y]
                fg = [col[i] * a + bg[i] * (1 - a) for i in range(3)]
                la, lb = sorted((_lum(fg), _lum(bg)), reverse=True)
                r = (la + 0.05) / (lb + 0.05)
                if r < lo[0]:
                    lo = (r, (x, y, bg))
        worst.append((w, h, round(lo[0], 2), lo[1]))
    assert all(r >= 4.5 for _w, _h, r, _at in worst), worst


def test_account_menu_starts_on_the_selected_theme_and_fits_a_short_window(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900, theme="day")
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.click("#meBtn")
    page.wait_for_timeout(150)
    act = page.evaluate("() => ({name: document.activeElement.name, value: document.activeElement.value})")
    assert act == {"name": "themeQuick", "value": "day"}
    page.keyboard.press("Escape")
    page.wait_for_timeout(100)
    for w, h in ((390, 400), (1280, 480)):
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_timeout(250)
        page.evaluate("() => { const m = document.getElementById('acctMenu'); if (!m.hidden) closeAcct(false); }")
        page.click("#meBtn")
        page.wait_for_timeout(200)
        got = page.evaluate("""() => { const m = document.getElementById('acctMenu'), r = m.getBoundingClientRect();
            const out = m.querySelector('[data-act="logout"]'); out.scrollIntoView({block: 'nearest'});
            const o = out.getBoundingClientRect();
            return {bottom: r.bottom, vh: innerHeight, scrolls: m.scrollHeight > m.clientHeight,
                    outTop: o.top, outBottom: o.bottom}; }""")
        assert got["bottom"] <= got["vh"], (w, h, got)                # the box ends inside the window
        assert 0 <= got["outTop"] and got["outBottom"] <= got["vh"], (w, h, got)  # Sign out is reachable
        page.evaluate("closeAcct(false)")
    ctx.close()


def test_credits_pill_name_is_its_visible_text(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.evaluate("renderCredits({credits: {included: 2000, purchased: 0, remaining: 1234, used: 766}})")
    pill = page.locator("#topCredits")
    assert pill.get_attribute("aria-label") is None
    assert pill.get_attribute("title") == "1,234 of 2,000 credits left"   # the total, as the description
    # WCAG 2.5.3 label in name: the accessible name is exactly what the pill shows
    assert pill.aria_snapshot() == '- button "1,234 credits"'
    assert page.get_by_role("button", name="1,234 credits", exact=True).count() == 1
    # compact desktop and phone hide the word visually, but it stays in the name (not just "1,234")
    for w, h in ((1280, 800), (390, 844)):
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_timeout(150)
        assert pill.aria_snapshot() == '- button "1,234 credits"', (w, h)
        assert page.evaluate("document.querySelector('#topCredits .t').getBoundingClientRect().width") <= 1
    ctx.close()


def test_mini_calendar_has_weekday_column_headers_and_tabs_stay_links(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.wait_for_selector("#dashDays [data-d]")
    cal = page.evaluate("""() => { const g = document.getElementById('dashGrid');
        const hs = [...g.querySelectorAll('[role=columnheader]')];
        return {role: g.getAttribute('role'), label: g.getAttribute('aria-label') || '',
                headers: hs.map(h => h.getAttribute('aria-label')), inRow: hs.every(h => h.parentNode.getAttribute('role') === 'row'),
                hidden: !!g.closest('[aria-hidden=true]') || hs.some(h => h.closest('[aria-hidden=true]')),
                rows: g.querySelectorAll('[role=row]').length, today: g.querySelectorAll('[aria-current=date]').length}; }""")
    assert cal["role"] == "grid" and cal["label"]
    assert cal["headers"] == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert cal["inRow"] and not cal["hidden"] and cal["rows"] >= 5 and cal["today"] == 1
    # the top tabs switch pages with their own deep links: a nav of links, not ARIA tabs
    tabs = page.evaluate("""() => { const b = document.getElementById('tabBar');
        switchView('brandkit');
        return {tag: b.tagName, role: b.getAttribute('role'), ariaTabs: b.querySelectorAll('[role=tab],[aria-selected]').length,
                links: [...b.querySelectorAll('a.tab')].every(a => a.getAttribute('href') === '#' + a.dataset.view),
                current: [...b.querySelectorAll('a.tab[aria-current=page]')].map(a => a.dataset.view)}; }""")
    assert tabs == {"tag": "NAV", "role": None, "ariaTabs": 0, "links": True, "current": ["brandkit"]}
    ctx.close()


def test_scheduled_popover_is_a_disclosure(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.wait_for_selector('[data-act="dashSched"]')
    btn = page.locator('[data-act="dashSched"]')
    assert btn.get_attribute("aria-haspopup") is None and btn.get_attribute("aria-expanded") == "false"
    btn.click()
    page.wait_for_timeout(100)
    got = page.evaluate("""() => { const p = document.querySelector('.db-sched'), b = document.querySelector('[data-act="dashSched"]');
        return {role: p.getAttribute('role'), label: p.getAttribute('aria-label'), next: b.nextElementSibling === p,
                expanded: b.getAttribute('aria-expanded'), focusOnBtn: document.activeElement === b}; }""")
    assert got == {"role": "region", "label": "Next scheduled posts", "next": True, "expanded": "true", "focusOnBtn": True}
    page.keyboard.press("Escape")
    page.wait_for_timeout(100)
    assert page.evaluate("!document.querySelector('.db-sched') && document.activeElement.dataset.act === 'dashSched'")
    ctx.close()


def test_scheduled_popover_survives_the_dashboards_staged_redraw(browser, base_url):
    """Regression: the dashboard loads in five pieces and redraws after each. A redraw
    while the scheduled list was open wiped it together with its button, so Escape then
    closed nothing and focus fell to the body (flaky in CI, where the pieces land late).
    The list is now reopened on the new button and the focus stays on it."""
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.wait_for_selector('[data-act="dashSched"]')
    page.locator('[data-act="dashSched"]').click()
    page.wait_for_timeout(100)
    got = page.evaluate("""() => { dashRenderAll();                 // what a late-arriving piece does
        const p = document.querySelector('.db-sched'), b = document.querySelector('[data-act="dashSched"]');
        return {open: !!p, next: !!p && b.nextElementSibling === p, expanded: b.getAttribute('aria-expanded'),
                focusOnBtn: document.activeElement === b, one: document.querySelectorAll('.db-sched').length}; }""")
    assert got == {"open": True, "next": True, "expanded": "true", "focusOnBtn": True, "one": 1}
    page.keyboard.press("Escape")
    page.wait_for_timeout(100)
    assert page.evaluate("!document.querySelector('.db-sched') && document.activeElement.dataset.act === 'dashSched'")
    # A late response after Escape must keep keyboard focus on the closed disclosure.
    assert page.evaluate("""() => {
        dashRenderAll();
        const b = document.querySelector('[data-act="dashSched"]');
        return !!b && b === document.activeElement && b.getAttribute('aria-expanded') === 'false';
    }""")
    # a redraw with nothing open opens nothing
    assert page.evaluate("(dashRenderAll(), !document.querySelector('.db-pop'))")
    ctx.close()


@pytest.mark.parametrize("motion,want", [("reduce", "auto"), ("no-preference", "smooth")])
def test_programmatic_scrolling_honours_reduced_motion(browser, base_url, motion, want):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, reduced_motion=motion)
    page = ctx.new_page()
    page.goto(base_url + "/app")
    page.wait_for_timeout(300)
    assert page.evaluate("scrollBehavior()") == want
    ctx.close()


def test_dashboard_stars_and_pins_are_keyed_by_user_id_never_email(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    got = page.evaluate("""() => { dashToggleSet('stars', 'camp-1'); dashToggleSet('pins', 'ev-1');
        const keys = Object.keys(localStorage).filter(k => k.startsWith('adpilot.dash.'));
        const id = String(currentUser.id);
        const saved = currentUser; currentUser = Object.assign({}, saved, {id: ''});
        dashToggleSet('pins', 'ev-2');                       // no id: kept in memory only
        const after = Object.keys(localStorage).filter(k => k.startsWith('adpilot.dash.'));
        const mem = dashLoadSet('pins'); currentUser = saved;
        return {keys: keys.sort(), id, after: after.sort(), mem, back: dashLoadSet('pins'),
                email: keys.some(k => k.indexOf('@') >= 0 || k.indexOf(saved.email) >= 0)}; }""")
    assert got["id"] and not got["email"]
    assert got["keys"] == sorted([f"adpilot.dash.pins:{got['id']}", f"adpilot.dash.stars:{got['id']}"])
    assert got["after"] == got["keys"] and got["mem"] == ["ev-2"] and got["back"] == ["ev-1"]
    ctx.close()
