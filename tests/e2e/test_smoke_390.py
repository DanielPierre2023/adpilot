"""Browser smoke test of the studio at phone width (390 px): the sign-in card with
the ops additions (consent, forgot password), first-run sign-up, and the Settings
security / data panels — no page errors, no horizontal overflow. Runs against a
local server with the JSON store; no external network. Skipped when Playwright or
its Chromium is not installed (CI installs both in the e2e job)."""
from __future__ import annotations

import socket
import threading
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")

W, H = 390, 844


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
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=2, is_mobile=True,
                                  has_touch=True)
        # no external network: Google Fonts etc. are answered empty
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base_url)
                  else r.fulfill(status=204, body=""))
        pg = ctx.new_page()
        errors: list = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.errors = errors
        yield pg
        browser.close()


def _no_overflow(page):
    """Nothing this track adds (sign-in card additions, link cards, settings panels)
    reaches past the viewport. (The page itself currently scrolls ~16 px sideways
    at 390 px because of a studio toolbar button behind the auth screen — owned by
    the studio layout, not checked here.)"""
    wide = page.evaluate(
        """(w) => [...document.querySelectorAll('.authcard, [class*="ops-"], [id^="ext-set-ops-"]')]
            .filter(e => e.offsetParent !== null && e.getBoundingClientRect().right > w + 1)
            .map(e => (e.id || e.className) + ':' + Math.round(e.getBoundingClientRect().right))""", W)
    assert not wide, f"wider than {W}px: {wide}"


def test_studio_auth_and_settings_at_390(page, base_url):
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    # first run: the platform owner's sign-up (no consent box, no forgot link)
    assert not page.is_visible("#ops_consent")
    assert not page.is_visible("text=Forgot password?")
    _no_overflow(page)
    page.fill("#auth_name", "Owner")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    page.evaluate("switchView('settings')")
    page.wait_for_selector("#ext-set-ops-security >> text=Change password")
    page.wait_for_selector("#ext-set-ops-security >> text=Sign out everywhere")
    _no_overflow(page)
    assert not page.errors, page.errors


def test_forgot_password_and_reset_link_at_390(page, base_url):
    # an account exists, so the card opens in sign-in mode
    import httpx

    httpx.post(base_url + "/auth/signup", json={"email": "owner@example.com", "password": "password123"})
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    assert page.is_visible("text=Forgot password?") and not page.is_visible("#ops_consent")
    page.click("#authAlt button")                       # "Create one": sign-up mode shows consent
    assert page.is_visible("#ops_consent") and not page.is_visible("text=Forgot password?")
    page.check("#ops_consent")
    page.click("#authAlt button")                       # back to sign-in
    page.fill("#auth_email", "owner@example.com")
    page.click("text=Forgot password?")
    page.wait_for_selector("#toasts .toast")   # the studio-ux toast stack
    # a reset link opens the new-password card on top of the sign-in card
    page.goto(base_url + "/app#reset=" + "x" * 32)
    page.wait_for_selector("text=Choose a new password")
    _no_overflow(page)
    page.fill("input[autocomplete=new-password]", "another-pass-1")
    page.click("[role=dialog][aria-modal=true].authwrap.on button.btn.pri")   # the ops reset card
    page.wait_for_selector(".ops-note.bad")          # bogus token is refused, message shown
    assert not page.errors, page.errors


def test_two_factor_sign_in_at_390(page, base_url):
    import httpx

    from adpilot import mfa

    c = httpx.Client(base_url=base_url)
    c.post("/auth/signup", json={"email": "owner@example.com", "password": "password123"})
    s = c.post("/auth/mfa/setup", json={"password": "password123"}, headers={"Origin": base_url}).json()
    r = c.post("/auth/mfa/activate", json={"code": mfa.totp(s["secret"])}, headers={"Origin": base_url})
    assert r.status_code == 200, r.text
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    try:
        page.wait_for_function("() => /authenticator/i.test(document.getElementById('authErr').textContent || '')",
                               timeout=10000)
    except Exception:
        raise AssertionError("no two-factor prompt; sign-in said: " + repr(page.text_content("#authErr")))
    page.wait_for_selector("#ops_mfa")               # the server asked for the code
    _no_overflow(page)
    time.sleep(0.1)
    # the code used at activation can't be replayed: use the next time step
    page.fill("#ops_mfa", mfa.totp(s["secret"], time.time() + 30))
    with page.expect_navigation():                   # signed in: the studio reloads
        page.click("button:has-text('Verify')")
    # onAuthed() fills the user menu, loads brands, then opens the dashboard: wait for all of it
    page.wait_for_function("() => (document.getElementById('meName').textContent || '—') !== '—'")
    page.wait_for_load_state("networkidle")
    page.evaluate("switchView('settings')")
    page.wait_for_selector("#ext-set-ops-security >> text=Two-factor sign-in: On")
    _no_overflow(page)
    if __import__("os").environ.get("ADPILOT_E2E_SHOTS"):
        for pid in ("security", "data"):
            page.locator(f"#ext-set-ops-{pid}").screenshot(path=__import__("os").environ["ADPILOT_E2E_SHOTS"] + f"/ops-{pid}-390.png")
    assert not page.errors, page.errors


def test_upgrade_prompt_uses_the_phone_width(page, base_url):
    """Regression: the prompt is centred with left:50%, which left a shrink-to-fit box only
    half the viewport wide (a ~200 px column of text and stacked buttons over the sheet)."""
    import re

    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    page.fill("#auth_name", "Owner")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    page.route(re.compile(r".*/quota-probe$"), lambda r: r.fulfill(
        status=402, body='{"detail":"limit"}', headers={"X-AdPilot-Code": "quota_exceeded",
                                                         "content-type": "application/json"}))
    page.evaluate("() => fetch('/quota-probe')")
    page.wait_for_selector(".bl-up")
    box = page.evaluate("""() => { const r = document.querySelector('.bl-up').getBoundingClientRect();
        return {left: r.left, right: r.right, width: r.width}; }""")
    assert box["width"] >= W - 24 - 1, f"upgrade prompt squeezed to {box['width']:.0f}px at {W}px"
    assert box["left"] >= 0 and box["right"] <= W, box
    assert not page.errors, page.errors


def test_no_view_can_be_dragged_sideways_at_390(page, base_url):
    """Audit regression: the onboarding step pills' screen-reader text (.sr-only, position
    absolute) was laid out against the view instead of its pill, so the Dashboard was
    611 px wide inside a 390 px phone and could be dragged 221 px into blank space. Every
    view's content must fit its own width (ui_smoke misses this: each culprit is 1 px)."""
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    page.fill("#auth_name", "Owner")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    page.wait_for_load_state("networkidle")
    page.evaluate("switchView('dashboard')")
    page.wait_for_function("() => (document.getElementById('obList') || {children: []}).children.length > 0")
    ids = page.evaluate("() => [...document.querySelectorAll('[id^=\"view-\"]')].map(v => v.id.slice(5))")
    assert "dashboard" in ids
    wide = []
    for theme in ("day", "dusk"):
        page.evaluate("(t) => document.documentElement.setAttribute('data-theme', t)", theme)
        for vid in ids:
            page.evaluate("(v) => { try { switchView(v); } catch (e) {} }", vid)
            page.wait_for_timeout(60)
            m = page.evaluate("""(v) => { const el = document.getElementById('view-' + v);
                if (!el || getComputedStyle(el).display === 'none') return null;
                el.scrollLeft = 400;
                return {sw: el.scrollWidth, cw: el.clientWidth, left: el.scrollLeft,
                        doc: document.documentElement.scrollWidth}; }""", vid)
            if m and (m["sw"] > m["cw"] + 1 or m["left"] > 0 or m["doc"] > W + 1):
                wide.append((theme, vid, m))
    assert not wide, f"views wider than the phone: {wide}"
    assert not page.errors, page.errors
