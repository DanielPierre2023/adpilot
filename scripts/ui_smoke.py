"""Chromium smoke run of the whole Studio and the admin console.

Signs up a fresh owner against ``--base`` (a local server by default, see
``tests/e2e/test_ui_smoke.py`` for the fixture that starts one), opens **every** Studio
view — core and extension — at desktop (1440 px) and phone (390 px) width, in both UI
themes ("day", Daylight, the default, and "dusk"; ``--theme`` picks one), and fails on:

* a page error or an ``error``-level console message,
* an element wider than the viewport (horizontal overflow) inside the open view,
* an empty view (nothing rendered),
* the admin console not reaching its loaded state (or not showing the two-factor card),
* the saved theme not being applied, or the shell (top tabs, account button) missing,
* on desktop, the rail toggle not expanding the side panel to readable labels (and back).

Screenshots of every view land in ``--shots`` (default: none) as
``<desk|phone>-<theme>-<view>.png``, each the whole view top to bottom (the body does not
scroll, each view scrolls itself, so the window is grown to the view's height for the
shot). Usage::

    python scripts/ui_smoke.py --base http://127.0.0.1:8765 --shots /tmp/shots [--theme day]

Exit status 0 = clean, 1 = findings (printed one per line), 2 = could not run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

DESKTOP = (1440, 900)
THEMES = ("day", "dusk")
PHONE = (390, 844)
IGNORED_CONSOLE = (
    "Failed to load resource",            # blocked external fonts / 4xx the app handles itself
    "net::ERR_", "favicon",
)


def _signup(base: str, email: str, password: str) -> None:
    body = json.dumps({"email": email, "password": password, "name": "Smoke Owner",
                       "consent": True}).encode()
    req = urllib.request.Request(base + "/auth/signup", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Origin": base})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            if r.status != 200:
                raise SystemExit(f"signup {r.status}")
    except urllib.error.HTTPError as e:
        if e.code != 409:                 # already there (re-run): sign in works all the same
            raise SystemExit(f"signup failed: {e.code} {e.read()[:200]!r}")


def _views(page) -> list[str]:
    return page.evaluate("[...document.querySelectorAll('.nav a[data-view]')].map(a => a.dataset.view)")


_OVERFLOW_JS = """([sel, w]) => {
  const root = document.getElementById('view-' + sel) || document.body;
  const scrolls = (e) => { for (let a = e.parentElement; a && a !== root; a = a.parentElement) {
      const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
  const wide = [...root.querySelectorAll('*')]
    .filter(e => e.getClientRects().length && e.getBoundingClientRect().right > w + 1
                 && getComputedStyle(e).position !== 'fixed' && !scrolls(e))   // a scroll box is a layout choice
    .slice(0, 5)
    .map(e => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().right));
  if (document.documentElement.scrollWidth > w + 1) wide.unshift('page:' + document.documentElement.scrollWidth);
  return wide; }"""


def _overflow(page, view: str, width: int) -> list[str]:
    out = page.evaluate(_OVERFLOW_JS, [view, width])
    if out:                                  # transitions settle; report only what stays wide
        page.wait_for_timeout(700)
        out = page.evaluate(_OVERFLOW_JS, [view, width])
    return out


_VIEW_HEIGHT_JS = """(sel) => {
  const v = document.getElementById(sel ? 'view-' + sel : '') || document.querySelector('.content:not(.hide)');
  if (!v) return 0;
  const r = v.getBoundingClientRect();
  // what sits under the view (the phone tab bar's padding) stays below it in the tall window
  return Math.ceil(r.top + v.scrollHeight + Math.max(0, window.innerHeight - r.bottom)); }"""


def _full_shot(page, path: str, view: str | None, w: int, h: int, cap: int = 9000) -> None:
    """Screenshot the whole view: ``full_page`` alone stops at the window height because
    the body is ``overflow:hidden`` and the open ``.content`` view scrolls itself."""
    need = min(cap, max(h, int(page.evaluate(_VIEW_HEIGHT_JS, view) or h)))
    if need > h:
        page.set_viewport_size({"width": w, "height": need})
        page.wait_for_timeout(250)
    try:
        page.screenshot(path=path, full_page=True)
    finally:
        if need > h:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(150)


_RAIL_JS = """() => { const b = document.getElementById('railTog'); if (!b || !b.offsetParent) return {missing: true};
  const moving = [...document.querySelectorAll('.side')].some(el =>
    el.getAnimations().some(a => a.transitionProperty === 'width' && a.playState === 'running'));
  const links = [...document.querySelectorAll('.nav a[data-view]')].filter(a => getComputedStyle(a).display !== 'none');
  return {moving, aria: b.getAttribute('aria-expanded'), rail: document.documentElement.getAttribute('data-rail'),
          hidden: links.filter(a => { const s = a.querySelector('span'); const r = s.getBoundingClientRect();
                                      return r.width < 8 || s.scrollWidth > s.clientWidth + 1; }).map(a => a.dataset.view)}; }"""


def _rail_check(page) -> list[str]:
    """Desktop: the rail toggle expands the panel (every label readable) and collapses it again."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    if page.evaluate(_RAIL_JS).get("missing"):
        return ["rail toggle missing"]
    out: list[str] = []
    for expanded, message in ((True, "expand to readable labels"), (False, "collapse")):
        page.click("#railTog")
        # CSS transitions and font layout can span several slow frames on CI.
        # Evaluate the same label geometry as before, after the width settles.
        try:
            page.wait_for_function(
                """open => {
                    const state = (""" + _RAIL_JS + """)();
                    return !state.missing && !state.moving &&
                        state.aria === String(open) && state.rail === (open ? 'open' : null) &&
                        (!open || state.hidden.length === 0);
                }""",
                arg=expanded, timeout=3000,
            )
        except PlaywrightTimeout:
            out.append(f"rail did not {message}: {page.evaluate(_RAIL_JS)}")
    return out


_PANEL_JS = """() => {
  const a = document.getElementById('sidePanel'), b = document.getElementById('topPanel');
  if (!a || !b || b.hidden) return {missing: true};
  const r = a.getBoundingClientRect(), body = document.getElementById('sidePanelBody');
  const text = (body && body.innerText || '').trim();
  const clipped = [...a.querySelectorAll('button,label,b,span,p')]
    .filter(e => e.offsetParent !== null && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).textOverflow !== 'ellipsis')
    .slice(0, 4).map(e => (e.className || e.tagName) + ':' + e.textContent.trim().slice(0, 30));
  return {missing: false, open: document.body.classList.contains('has-panel'), hidden: a.hidden,
          width: Math.round(r.width), height: Math.round(r.height), right: Math.round(r.right), text: text.slice(0, 80),
          chips: a.querySelectorAll('.ag2-chip').length, clipped}; }"""


def _panel_check(page, width: int, shots: Path | None, label: str) -> list[str]:
    """The Agent side panel (AdPilot.registerSidePanel): opens with Alt+A, shows its
    context chips and text, fits the viewport with no clipped label, and stays open
    on the desktop (the views are checked with the panel pushing them)."""
    out: list[str] = []
    state = page.evaluate(_PANEL_JS)
    if state.get("missing"):
        return ["side panel or its toggle missing"]
    page.keyboard.press("Alt+KeyA")
    page.wait_for_timeout(500)
    state = page.evaluate(_PANEL_JS)
    if not state["open"] or state["hidden"]:
        return [f"side panel did not open: {state}"]
    if not state["text"]:
        out.append("side panel rendered nothing")
    if state["chips"] < 3:
        out.append(f"side panel shows {state['chips']} context chips, expected 3")
    if state["right"] > width + 1 or state["width"] < 300:
        out.append(f"side panel geometry off: {state}")
    if state["clipped"]:
        out.append(f"side panel clips text: {state['clipped']}")
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(shots / f"{label}-panel.png"))
    if width < 500:                              # the phone sheet covers the view: close it again
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        if page.evaluate("() => document.body.classList.contains('has-panel')"):
            out.append("side panel did not close on Escape")
    return out


def run(base: str, shots: Path | None, headless: bool = True, themes=THEMES) -> list[str]:
    from playwright.sync_api import sync_playwright

    findings: list[str] = []
    email, password = f"smoke-{int(time.time())}@example.com", "smoke-pass-12345"
    _signup(base, email, password)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=headless)
        except Exception:                      # a pre-installed Chromium at the conventional path
            browser = p.chromium.launch(headless=headless, executable_path="/opt/pw-browsers/chromium")
        for theme, ((w, h), size) in [(t, s) for t in themes for s in ((DESKTOP, "desk"), (PHONE, "phone"))]:
            label = f"{size}-{theme}"
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                      is_mobile=(w < 500), has_touch=(w < 500))
            # the saved theme, as the Settings > Appearance switch stores it
            ctx.add_init_script(f"try{{localStorage.setItem('adpilot.theme',{json.dumps(theme)})}}catch(e){{}}")
            # no external network: fonts etc. answer empty
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base)
                      else r.fulfill(status=204, body=""))
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            page.on("console", lambda m: errors.append("console: " + m.text)
                    if m.type == "error" and not any(s in m.text for s in IGNORED_CONSOLE) else None)
            page.goto(base + "/app")
            page.wait_for_selector("#authWrap.on")
            # sign in (the account exists): switch to the sign-in card when needed
            if page.is_visible("#auth_name"):
                page.click("#authAlt button")
            page.fill("#auth_email", email)
            page.fill("#auth_pw", password)
            page.click("#authBtn")
            page.wait_for_selector("#authWrap.on", state="hidden", timeout=20000)
            got = page.evaluate("document.documentElement.getAttribute('data-theme')")
            if got != theme:
                findings.append(f"{label}: theme {theme!r} not applied (data-theme={got!r})")
            shell = page.evaluate("({tabs: document.querySelectorAll('#tabBar .tab').length,"
                                  " me: !!(document.getElementById('meBtn') || {}).offsetParent})")
            if not shell["me"] or (size == "desk" and shell["tabs"] < 3):
                findings.append(f"{label}: shell incomplete: {shell}")
            if size == "desk":
                findings.extend(f"{label}: {f}" for f in _rail_check(page))
            views = _views(page)
            if len(views) < 8:
                findings.append(f"{label}: only {len(views)} views registered: {views}")
            if size == "desk":
                findings.extend(f"{label}: {f}" for f in _panel_check(page, w, shots, label))
            for v in views:
                page.evaluate("v => switchView(v)", v)
                page.wait_for_timeout(600)           # extension renders are async (api calls)
                text = page.evaluate("v => (document.getElementById('view-' + v) || {}).innerText || ''", v)
                if not text.strip():
                    findings.append(f"{label}/{v}: view rendered nothing")
                over = _overflow(page, v, w)
                if over:
                    findings.append(f"{label}/{v}: wider than {w}px: {over}")
                if shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    _full_shot(page, str(shots / f"{label}-{re.sub(r'[^a-z0-9-]', '', v)}.png"), v, w, h)
            if size == "phone":
                page.evaluate("v => switchView(v)", "dashboard")
                findings.extend(f"{label}: {f}" for f in _panel_check(page, w, shots, label))
            # the admin console: the owner of a fresh install is the platform admin
            page.goto(base + "/admin")
            page.wait_for_timeout(1200)
            state = page.evaluate(
                "() => ({block: !!(document.getElementById('block') && document.getElementById('block').offsetParent),"
                " title: (document.getElementById('blockTitle') || {}).textContent || '',"
                " body: document.body.innerText.slice(0, 400)})")
            if state["block"] and "Two-factor" not in state["title"]:
                findings.append(f"{label}/admin: blocked without the two-factor card: {state['title']!r}")
            if "Could not load the console" in state["body"]:
                findings.append(f"{label}/admin: {state['body'][:160]!r}")
            if shots:
                page.screenshot(path=str(shots / f"{label}-admin.png"), full_page=True)
            findings.extend(f"{label}: {e}" for e in errors)
            ctx.close()
        browser.close()
    return findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="http://127.0.0.1:8765")
    ap.add_argument("--shots", default=None, help="directory for screenshots")
    ap.add_argument("--theme", choices=THEMES, default=None, help="run one theme only (default: both)")
    a = ap.parse_args(argv)
    try:
        findings = run(a.base.rstrip("/"), Path(a.shots) if a.shots else None,
                       themes=(a.theme,) if a.theme else THEMES)
    except Exception as e:  # noqa: BLE001 - report, don't trace
        print(f"could not run: {type(e).__name__}: {e}")
        return 2
    for f in findings:
        print("FINDING", f)
    print("ok" if not findings else f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
