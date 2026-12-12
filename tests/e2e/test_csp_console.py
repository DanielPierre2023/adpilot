"""Browser check that the studio and the admin console run under the enforced CSP
(no 'unsafe-inline' for scripts, script-src-attr 'none') without a single violation:
nothing in the console, no securitypolicyviolation event, no page error — and that
the admin console's buttons, now wired by delegation instead of onclick=, still
work. Local server, JSON store, no external network. Skipped when Playwright or its
Chromium is not installed."""
from __future__ import annotations

import socket
import threading
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")

_COLLECT = """
window.__cspv = [];
document.addEventListener('securitypolicyviolation', e => {
  window.__cspv.push((e.violatedDirective || '') + ' ' + (e.blockedURI || '') + ' ' + (e.sourceFile || '') + ':' + e.lineNumber);
});
"""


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
        ctx.add_init_script(_COLLECT)
        pg = ctx.new_page()
        pg.errors = []
        pg.csp_console = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.on("console", lambda m: pg.csp_console.append(m.text)
              if "content security policy" in m.text.lower() or "content-security-policy" in m.text.lower() else None)
        yield pg
        browser.close()


def _no_violation(page, where):
    v = page.evaluate("() => window.__cspv || []")
    assert not v, f"{where}: CSP violations {v}"
    assert not page.csp_console, f"{where}: CSP console messages {page.csp_console}"
    assert not page.errors, f"{where}: page errors {page.errors}"


def test_studio_and_admin_load_with_no_csp_violation(page, base_url):
    r = page.goto(base_url + "/app")
    pol = r.headers["content-security-policy"]
    script_src = [d for d in pol.split(";") if d.strip().startswith("script-src ")][0]
    assert "'unsafe-inline'" not in script_src and "script-src-attr 'none'" in pol
    page.wait_for_selector("#authWrap.on")
    page.wait_for_load_state("networkidle")          # the auth card re-renders after /auth/config
    page.fill("#auth_name", "Owner")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    page.wait_for_function("() => (document.getElementById('meName').textContent || '—') !== '—'")
    page.wait_for_load_state("networkidle")
    for view in ("settings", "dashboard"):
        page.evaluate(f"switchView('{view}')")
        page.wait_for_load_state("networkidle")
    _no_violation(page, "/app")

    # the admin console: the first sign-up is the platform admin; a second workspace
    # gives the accounts table a row with buttons
    import httpx

    r2 = httpx.post(base_url + "/auth/signup", json={"email": "b@example.com", "password": "password123", "name": "B"})
    assert r2.status_code == 200, r2.text
    page.goto(base_url + "/admin")
    page.wait_for_function("() => /platform admin/.test(document.getElementById('whoAmI').textContent || '')")
    page.click("a[data-view=accounts]")
    page.wait_for_selector("#accountsTable button[data-act=grantTokens]")
    prompts = []

    def _dismiss(d):
        prompts.append(d.message)
        d.dismiss()

    page.on("dialog", _dismiss)
    page.click("#accountsTable button[data-act=grantTokens]")          # delegated click opens the prompt
    for _ in range(40):
        if prompts:
            break
        time.sleep(0.05)
    assert prompts and "credits" in prompts[0]
    page.click("a[data-view=users]")
    page.wait_for_selector("#usersTable select[data-change=setRole]")
    _no_violation(page, "/admin")
    # the policy is enforced and the collector sees violations: an injected inline
    # handler does not run and is reported
    page.evaluate("""() => { const b = document.createElement('button'); b.id = 'cspProbe';
        b.setAttribute('onclick', 'window.__ran = 1'); document.body.appendChild(b); }""")
    page.click("#cspProbe")
    page.wait_for_function("() => (window.__cspv || []).length > 0")
    assert page.evaluate("() => window.__ran") is None
