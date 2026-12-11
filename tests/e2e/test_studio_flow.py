"""Browser regressions for the create -> edit -> publish flow (desktop width), found by the
end-to-end pass: Undo works while a text field still has focus, the editor's confirm
dialogs (Apply to all sizes, discard changes) open ABOVE the editor, and the upgrade
prompt is not covered by the toast stack. Local server, JSON store, offline generation;
no external network. Skipped when Playwright or its Chromium is not installed."""
from __future__ import annotations

import re
import socket
import threading
import time
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def base_url(monkeypatch, tmp_path):
    import uvicorn

    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_METRICS_FLUSH", "0")
    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "none")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import users

    users.invalidate()
    from adpilot.api.app import app

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    th.join(5)


@pytest.fixture
def page(base_url):
    with pw.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as e:  # pragma: no cover
            pytest.skip(f"no Chromium: {type(e).__name__}")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base_url)
                  else r.fulfill(status=204, body=""))
        pg = ctx.new_page()
        errors: list = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.errors = errors
        yield pg
        browser.close()


def _on_top(page, selector: str) -> bool:
    """True when the centre of ``selector`` is not covered by another element."""
    return page.evaluate("""(sel) => { const e = document.querySelector(sel); if (!e) return false;
        const r = e.getBoundingClientRect(); const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !!t && (e === t || e.contains(t)); }""", selector)


def _signed_in_with_creatives(page, base_url):
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    page.fill("#auth_name", "Owner")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    page.evaluate("""() => fetch('/brands', {method: 'POST', credentials: 'same-origin',
        headers: {'content-type': 'application/json'},
        body: JSON.stringify({name: 'Verdana Groves', slug: 'verdana', url: 'https://verdana.example',
          tagline: 'Cold-pressed olive oil from Crete', languages: ['en'],
          colors: [{hex: '#2e6b4f', role: 'primary'}, {hex: '#1f2a22', role: 'bg'}]})})""")
    page.goto(base_url + "/app#studio")
    page.wait_for_function("() => (document.getElementById('meName').textContent || '—') !== '—'")
    page.evaluate("""() => { const i = brands.findIndex(b => b.slug === 'verdana'); return pickBrand(i); }""")
    page.evaluate("switchView('studio')")
    page.click("#genBtn")
    page.wait_for_selector("#results .card .acts [data-act=edit]", timeout=60000)
    page.wait_for_function("() => document.getElementById('runCancel').classList.contains('hide')", timeout=60000)


def test_editor_undo_while_typing_and_confirms_above_the_editor(page, base_url):
    _signed_in_with_creatives(page, base_url)
    page.click("#results .card .acts [data-act=edit]")
    page.wait_for_selector("#editor.open #edStage .ed-layer")
    lid = page.evaluate("""() => { const l = [...document.querySelectorAll('#edStage .ed-layer')]
        .filter(e => /^Text/.test(e.getAttribute('aria-label') || '')); return l[0] && l[0].dataset.lid; }""")
    assert lid, "no text layer in the editor"
    layer = f'#edStage .ed-layer[data-lid="{lid}"]'
    page.click(layer)
    before = page.input_value("#edTxt")
    page.fill("#edTxt", "Pressed at dawn")          # input events only: the field keeps focus
    assert page.is_enabled("#edUndoBtn"), "Undo stays disabled while the edited field has focus"
    page.click("#edUndoBtn")
    assert "Pressed at dawn" not in page.text_content(layer)
    assert before.split()[0] in page.text_content(layer)
    assert page.is_enabled("#edRedoBtn")
    page.click("#edRedoBtn")
    assert "Pressed at dawn" in page.text_content(layer)

    # Apply to all sizes asks first: the confirm must be visible and clickable over the editor
    if page.locator("#edPlaces [data-act=edApplyAll]").count():
        page.click("#edPlaces [data-act=edApplyAll]")
        page.wait_for_selector("#confirmModal.open #cfYes")
        assert _on_top(page, "#cfYes"), "the confirm dialog opened behind the editor"
        page.click("#cfYes")
        page.click("#edPlaces [data-act=edPlace]:nth-of-type(2)")
        assert "Pressed at dawn" in page.text_content("#edStage")

    # closing with unsaved changes asks too, and that dialog is reachable as well
    page.click("#editor [data-act=edClose]")
    page.wait_for_selector("#confirmModal.open #cfYes")
    assert _on_top(page, "#cfYes")
    page.click("#cfYes")
    page.wait_for_selector("#editor.open", state="hidden")
    assert not page.errors, page.errors


def test_upgrade_prompt_is_not_covered_by_a_toast(page, base_url):
    _signed_in_with_creatives(page, base_url)
    # the same 402 shows a toast (from the caller) and the billing upgrade prompt
    page.evaluate("() => toast('Your plan\\'s publishing limit is reached.', true)")
    page.route(re.compile(r".*/quota-probe$"), lambda r: r.fulfill(
        status=402, body='{"detail":"limit"}', headers={"X-AdPilot-Code": "quota_exceeded",
                                                         "content-type": "application/json"}))
    page.evaluate("() => fetch('/quota-probe')")
    page.wait_for_selector(".bl-up")
    assert _on_top(page, ".bl-up .btn.pri"), "the upgrade prompt is hidden under the toast stack"
    assert not page.errors, page.errors


def _focus_in(page, selector: str) -> bool:
    return page.evaluate("(sel) => { const m = document.querySelector(sel); return !!m && m.contains(document.activeElement); }",
                         selector)


def test_editor_takes_keyboard_focus_when_it_opens(page, base_url):
    _signed_in_with_creatives(page, base_url)
    page.focus("#results .card .acts [data-act=edit]")
    page.keyboard.press("Enter")
    page.wait_for_selector("#editor.open #edStage .ed-layer")
    page.wait_for_timeout(200)
    assert _focus_in(page, "#editor"), "focus stayed on the page behind the editor"
    for _ in range(25):
        page.keyboard.press("Tab")
        assert _focus_in(page, "#editor"), "Tab left the editor"
    assert not page.errors, page.errors


def test_publish_sheet_holds_keyboard_focus_and_returns_it(page, base_url):
    _signed_in_with_creatives(page, base_url)
    # Publish all publishes in one click; the full sheet opens from "More options"
    page.focus("#pubMoreBtn")
    page.keyboard.press("Enter")
    page.wait_for_selector(".appub-sheet")
    page.wait_for_timeout(400)
    assert _focus_in(page, ".appub-ov"), "focus stayed behind the publish sheet"
    for _ in range(40):
        page.keyboard.press("Tab")
        assert _focus_in(page, ".appub-ov"), "Tab left the publish sheet"
    for _ in range(5):
        page.keyboard.press("Shift+Tab")
        assert _focus_in(page, ".appub-ov"), "Shift+Tab left the publish sheet"
    page.keyboard.press("Escape")
    page.wait_for_selector(".appub-ov", state="detached")
    assert page.evaluate("document.activeElement && document.activeElement.id") == "pubMoreBtn", \
        "focus did not return to the button that opened the sheet"
    assert not page.errors, page.errors


def test_keyboard_focus_is_kept_through_generate_and_the_editor(page, base_url):
    _signed_in_with_creatives(page, base_url)
    # Generate from the keyboard: focus must not fall back to <body> while or after it runs
    page.focus("#genBtn")
    page.keyboard.press("Enter")
    page.wait_for_function("() => !document.getElementById('runCancel').classList.contains('hide')")
    assert page.evaluate("document.activeElement.id") == "runCancel", "focus was dropped when the run started"
    page.wait_for_function("() => document.getElementById('runCancel').classList.contains('hide')", timeout=60000)
    page.wait_for_timeout(200)
    assert page.evaluate("document.activeElement.closest('#resHead') !== null"), \
        "focus was dropped when the run ended"
    # open the editor, save (the cards re-render), close: focus returns to that card
    page.focus("#results .card .acts [data-act=edit]")
    page.keyboard.press("Enter")
    page.wait_for_selector("#editor.open #edStage .ed-layer")
    page.keyboard.press("ControlOrMeta+s")
    page.wait_for_function("() => /saved|v\\d/i.test(document.getElementById('edStatus').textContent)", timeout=15000)
    page.wait_for_timeout(500)
    page.keyboard.press("Escape")
    page.wait_for_selector("#editor.open", state="hidden")
    page.wait_for_timeout(100)
    assert page.evaluate("!!document.activeElement.closest('#results .card')"), \
        "focus did not return to the creative after closing the editor"
    assert not page.errors, page.errors


def _connect_page(page):
    from adpilot.publish import connections

    aid = page.evaluate("() => fetch('/auth/me').then(r => r.json()).then(m => m.accountId)")
    connections.save_connection({"platform": "meta", "token": "PT", "target": "111", "name": "Verdana Page"}, aid)
    connections.invalidate()


def test_publish_all_toast_takes_keyboard_focus_only_from_the_keyboard(page, base_url):
    """Regression (keyboard-only e2e pass): after Publish all from the keyboard, the toast
    with Undo was ~50 Tabs away at the end of the page and gone after 15 s. Focus now
    moves to the toast (one Tab to Undo) and returns to the button when it closes; a
    mouse click leaves focus alone."""
    _signed_in_with_creatives(page, base_url)
    _connect_page(page)
    page.click("#pubAllBtn")
    page.wait_for_selector(".appub-toast")
    page.wait_for_timeout(100)
    assert not _focus_in(page, ".appub-toast"), "a mouse click moved focus into the toast"
    page.click(".appub-toast button[aria-label]")          # close it
    page.wait_for_selector(".appub-toast", state="detached")

    page.focus("#pubAllBtn")
    page.keyboard.press("Enter")
    page.wait_for_selector(".appub-toast")
    page.wait_for_timeout(100)
    assert _focus_in(page, ".appub-toast"), "focus stayed behind the Publish all toast"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "appub-undo"
    page.keyboard.press("Escape")
    page.wait_for_selector(".appub-toast", state="detached")
    assert page.evaluate("document.activeElement && document.activeElement.id") == "pubAllBtn"
    assert not page.errors, page.errors
