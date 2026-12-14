"""AdPilot Glass layout, measured in Chromium (review fixes, stage 5): one content frame
for the top bar, the rail and every view; the tablet padding really applies; the top tabs
do not clip their shadow or focus ring; Greek tile chips truncate with an ellipsis instead
of losing their first digit; inputs stay light in Daylight without backdrop-filter.
Local server, JSON store; no external network. Skipped without Playwright/Chromium."""
from __future__ import annotations

import socket
import threading
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")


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
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # pragma: no cover
            pytest.skip(f"no Chromium: {type(e).__name__}")
        yield b
        b.close()


def _ctx(browser, base_url, w, h, theme="dusk", locale=None, no_backdrop=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
    init = f"try{{localStorage.setItem('adpilot.theme','{theme}');"
    if locale:
        init += f"localStorage.setItem('adpilot_locale','{locale}');"
    ctx.add_init_script(init + "}catch(e){}")

    def route(r):
        url = r.request.url
        if not url.startswith(base_url):
            return r.fulfill(status=204, body="")
        if no_backdrop and url.split("#")[0].rstrip("/").endswith("/app"):
            resp = r.fetch()
            body = resp.text().replace(   # the fallback branch, as a browser without backdrop-filter takes it
                "@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px)))",
                "@supports (display:block)")
            return r.fulfill(response=resp, body=body)
        return r.continue_()
    ctx.route("**/*", route)
    return ctx


def _sign_in(page, base_url, first=True):
    page.goto(base_url + "/app")
    page.wait_for_selector("#authWrap.on")
    if first:
        page.fill("#auth_name", "Owner")
    elif page.is_visible("#auth_name"):
        page.click("#authAlt button")
    page.fill("#auth_email", "owner@example.com")
    page.fill("#auth_pw", "password123")
    page.click("#authBtn")
    page.wait_for_selector("#authWrap.on", state="hidden")
    if first:
        page.evaluate("""() => fetch('/brands', {method: 'POST', credentials: 'same-origin',
            headers: {'content-type': 'application/json'},
            body: JSON.stringify({name: 'Verdana Groves', slug: 'verdana', url: 'https://verdana.example',
              tagline: 'Cold-pressed olive oil', languages: ['en'], colors: [{hex: '#2e6b4f', role: 'primary'}]})})""")
    page.wait_for_function("() => (document.getElementById('meName').textContent || '—') !== '—'")
    page.wait_for_timeout(600)


_LEFT_JS = """v => { const root = document.getElementById('view-' + v); let L = 1e9;
  for (const e of root.querySelectorAll('*')) { const r = e.getBoundingClientRect();
    if (r.width < 40 || r.height < 16 || getComputedStyle(e).position === 'fixed') continue; L = Math.min(L, r.left); }
  return Math.round(L); }"""


def test_shell_and_every_view_share_one_frame_and_tablet_padding_applies(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900)
    page = ctx.new_page()
    _sign_in(page, base_url)
    shell = page.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
        return {brand: r('#topBrand').left, rail: r('.side').left, me: r('#meBtn').right,
                cl: parseFloat(getComputedStyle(document.getElementById('view-dashboard')).paddingLeft),
                tabs: getComputedStyle(document.getElementById('tabBar')).overflowX}; }""")
    assert shell["brand"] == shell["rail"] == 100                  # (1440 - 1240) / 2
    assert shell["me"] == 1340 and shell["cl"] == 184
    assert shell["tabs"] == "visible"                              # nothing clips the pill shadow / focus ring
    views = page.evaluate("[...document.querySelectorAll('.nav a[data-view]')].filter(a => a.style.display !== 'none').map(a => a.dataset.view)")
    assert len(views) >= 8
    lefts = {}
    for v in views:
        page.evaluate("v => switchView(v)", v)
        page.wait_for_timeout(500)
        lefts[v] = page.evaluate(_LEFT_JS, v)
    assert set(lefts.values()) == {184}, lefts                     # no view jumps to its own left edge
    page.set_viewport_size({"width": 1000, "height": 900})
    page.evaluate("switchView('dashboard')")
    page.wait_for_timeout(400)
    pad = page.evaluate("""() => { const s = getComputedStyle(document.getElementById('view-dashboard'));
        return [s.paddingLeft, s.paddingRight, document.querySelector('#topBrand').getBoundingClientRect().left]; }""")
    assert pad[:2] == ["18px", "18px"] and pad[2] == 18
    ctx.close()


def test_greek_tile_chip_keeps_its_first_digit_and_ends_in_an_ellipsis(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900, locale="el")
    page = ctx.new_page()
    _sign_in(page, base_url)
    res = page.evaluate("""() => {
      const m = {kind: 'camp', tone: 'teal', title: 'Χειμερινό χαρμάνι', date: '12 ΔΕΚ 2026', sub: 'Verdana',
                 status: 'partial', chip: t('dash.variants', {n: 3}), when: t('dash.live', {n: 2, total: 3}),
                 nets: ['instagram', 'facebook'], prog: {n: 2, t: 3}};
      const box = document.getElementById('dashTiles'); box.innerHTML = dashTileHTML(m, 0, false, true);
      const chip = box.querySelector('.db-chip.when'), cs = getComputedStyle(chip);
      const rg = document.createRange(); rg.selectNodeContents(chip);
      return {text: chip.textContent, title: chip.title, display: cs.display, ov: cs.textOverflow,
              chipL: chip.getBoundingClientRect().left, textL: rg.getClientRects()[0].left,
              clipped: chip.scrollWidth > chip.clientWidth}; }""")
    assert res["text"].startswith("2 από 3") and res["title"] == res["text"]
    assert res["display"] in ("block", "inline-block") and res["ov"] == "ellipsis"   # a flex item is blockified
    assert res["textL"] >= res["chipL"]                             # the leading "2" is inside the chip
    ctx.close()


def test_daylight_inputs_stay_light_without_backdrop_filter(browser, base_url):
    ctx = _ctx(browser, base_url, 1440, 900, theme="day", no_backdrop=True)
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.evaluate("switchView('brandkit')")
    page.wait_for_timeout(500)
    got = page.evaluate("""() => { const s = getComputedStyle(document.documentElement);
        const inp = document.querySelector('#view-brandkit .inp');
        return {field: s.getPropertyValue('--field').trim(), panel: s.getPropertyValue('--panel').trim(),
                bg: inp ? getComputedStyle(inp).backgroundColor : ''}; }""")
    assert got["panel"] == "rgba(255,255,255,.95)"                  # the fallback branch is active
    assert got["field"] == "rgba(255,255,255,.95)" and got["bg"] == "rgba(255, 255, 255, 0.95)"
    ctx.close()
