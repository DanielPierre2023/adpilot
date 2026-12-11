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
