"""Browser check of the studio's side-panel slot (AdPilot.registerSidePanel) and the two
shell events view:changed / selection:changed, with the Agent panel (49-agent.js) in the
slot. Local server, JSON store, no external network. Skipped without Playwright/Chromium."""
from __future__ import annotations

import pytest

from tests.e2e.test_studio_boot import READY, _ctx, _seed, base_url  # noqa: F401  (fixture re-used)

pw = pytest.importorskip("playwright.sync_api")

# listeners for the two shell events; the Agent extension has already registered the panel
REGISTER = """() => {
  window.__views = []; window.__sel = [];
  AdPilot.on('view:changed', d => window.__views.push(d.view));
  AdPilot.on('selection:changed', d => window.__sel.push(d));
  return !document.getElementById('topPanel').hidden;
}"""
PANEL = "#sidePanelBody .ag2-chips"


def _open(ctx, base, width, height=900):
    page = ctx.new_page()
    page.set_viewport_size({"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/app")
    page.wait_for_function(READY, timeout=20000)
    return page, errors


def test_panel_opens_on_every_view_remembers_state_and_announces_views(base_url):
    with pw.sync_playwright() as p:
        browser, ctx = _ctx(p, base_url)
        _seed(ctx, base_url)
        page, errors = _open(ctx, base_url, 1366)
        assert page.evaluate(REGISTER) is True                      # the Agent registered: the toggle shows
        assert page.evaluate("() => AdPilot.registerSidePanel({id:'other', render(){}})") is False   # one panel only
        page.keyboard.press("Alt+KeyA")
        page.wait_for_selector(PANEL, state="visible")
        assert page.evaluate("() => AdPilot.sidePanel.isOpen() && document.body.classList.contains('has-panel')")
        slug = page.evaluate("() => current.slug")
        assert slug and page.evaluate("() => AdPilot.sidePanel.context()") == {
            "view": "dashboard", "brand": slug, "selection": {"kind": None, "id": None}}
        # the docked column pushes the content: nothing sits under the panel
        box = page.evaluate("() => document.getElementById('sidePanel').getBoundingClientRect().toJSON()")
        assert round(box["width"]) == 380 and round(box["right"]) == 1366
        # (the padding animates for --speed: wait for the settled value)
        page.wait_for_function("() => getComputedStyle(document.querySelector('.content:not(.hide)')).paddingRight === '396px'",
                               timeout=3000)
        for view in ("studio", "brandkit", "settings", "dashboard"):
            page.evaluate("v => switchView(v)", view)
            assert page.evaluate("() => AdPilot.sidePanel.isOpen()")
            assert page.evaluate("() => AdPilot.sidePanel.context().view") == view
        assert page.evaluate("() => window.__views") == ["studio", "brandkit", "settings", "dashboard"]
        # a selection from an extension reaches the context and the listeners
        page.evaluate("() => AdPilot.emit('selection:changed', {kind: 'creative', id: 'doc1'})")
        assert page.evaluate("() => AdPilot.sidePanel.context().selection") == {"kind": "creative", "id": "doc1"}
        assert page.evaluate("() => window.__sel") == [{"kind": "creative", "id": "doc1"}]
        # the Agent's chips follow the context: view, brand and the selection
        chips = page.evaluate("() => [...document.querySelectorAll('#sidePanelBody .ag2-chip')].map(c => c.textContent)")
        assert len(chips) == 3 and chips[0].startswith("ViewDashboard") and "Creative" in chips[2] and "doc1" in chips[2]
        page.evaluate("() => switchView('studio')")
        assert page.evaluate("() => document.querySelector('#sidePanelBody .ag2-chip').textContent").startswith("ViewCreate")
        page.evaluate("() => switchView('dashboard')")
        # resize with the grip's keyboard, then reload: open state and width come back
        page.focus("#panelGrip")
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("ArrowLeft")
        assert page.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--panel-w').trim()") == "420px"
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector(PANEL, state="visible")
        box = page.evaluate("() => document.getElementById('sidePanel').getBoundingClientRect().toJSON()")
        assert round(box["width"]) == 420
        # Esc closes it when nothing is above, and the close is remembered
        page.keyboard.press("Escape")
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is False
        assert page.evaluate("() => localStorage.getItem('adpilot.panel')") == "closed"
        assert page.evaluate("() => window.__cspv") == [] and not errors, errors
        browser.close()


def test_panel_and_dialogs_stack_in_order_on_the_overlay_layout(base_url):
    with pw.sync_playwright() as p:
        browser, ctx = _ctx(p, base_url)
        _seed(ctx, base_url)
        page, errors = _open(ctx, base_url, 1100)
        assert page.evaluate(REGISTER) is True
        page.click("#topPanel")
        page.wait_for_selector(PANEL, state="visible")
        assert page.evaluate("() => !document.getElementById('panelScrim').hidden")
        assert page.evaluate("() => getComputedStyle(document.getElementById('panelScrim')).display") == "block"
        # the content is not pushed on the overlay layout
        assert page.evaluate("() => getComputedStyle(document.querySelector('.content:not(.hide)')).paddingRight") != "396px"
        # a dialog opens above the panel and takes the first Esc; the second closes the panel
        page.evaluate("() => openDialog('moreModal')")
        z_modal = page.evaluate("() => parseInt(getComputedStyle(document.getElementById('moreModal')).zIndex, 10)")
        z_panel = page.evaluate("() => parseInt(getComputedStyle(document.getElementById('sidePanel')).zIndex, 10)")
        assert z_modal > z_panel
        page.keyboard.press("Escape")
        assert page.evaluate("() => document.getElementById('moreModal').classList.contains('open')") is False
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is True
        page.keyboard.press("Escape")
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is False
        # an overlay is never remembered as open
        assert page.evaluate("() => localStorage.getItem('adpilot.panel')") in (None, "closed")
        # an outside click closes it too
        page.click("#topPanel")
        page.wait_for_selector(PANEL, state="visible")
        page.mouse.click(40, 400)
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is False
        assert page.evaluate("() => window.__cspv") == [] and not errors, errors
        browser.close()


def test_panel_is_a_full_sheet_on_the_phone(base_url):
    with pw.sync_playwright() as p:
        browser, ctx = _ctx(p, base_url)
        _seed(ctx, base_url)
        page, errors = _open(ctx, base_url, 390, 844)
        assert page.evaluate(REGISTER) is True
        assert page.evaluate("() => document.getElementById('topPanel').offsetParent !== null")   # visible on phones
        page.click("#topPanel")
        page.wait_for_selector(PANEL, state="visible")
        box = page.evaluate("() => document.getElementById('sidePanel').getBoundingClientRect().toJSON()")
        assert round(box["width"]) == 390 and round(box["height"]) == 844 and round(box["top"]) == 0
        assert page.evaluate("() => document.getElementById('panelGrip').offsetParent") is None     # no grip
        page.click("#sidePanel [data-act=closePanel]")
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is False
        assert page.evaluate("() => document.activeElement && document.activeElement.id") == "topPanel"
        assert page.evaluate("() => window.__cspv") == [] and not errors, errors
        browser.close()
