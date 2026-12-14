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
        # the studio CSS is served as /app/studio.css?v=… (adpilot/api/studio_page.py)
        if no_backdrop and url.split("?")[0].split("#")[0].rstrip("/").endswith(("/app", "/app/studio.css")):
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


# ---- studio feedback round: expandable rail, readable controls, video save bar ----------

_RAIL_JS = """() => { const side = document.querySelector('.side').getBoundingClientRect();
  const v = [...document.querySelectorAll('.content')].find(e => !e.classList.contains('hide'));
  let L = 1e9;
  for (const e of v.querySelectorAll('*')) { const r = e.getBoundingClientRect();
    if (r.width < 40 || r.height < 16 || getComputedStyle(e).position === 'fixed') continue; L = Math.min(L, r.left); }
  const links = [...document.querySelectorAll('.nav a[data-view]')].filter(a => getComputedStyle(a).display !== 'none');
  const b = document.getElementById('railTog');
  return {sideL: Math.round(side.left), sideR: Math.round(side.right), content: Math.round(L),
          pad: parseFloat(getComputedStyle(v).paddingLeft), rail: document.documentElement.getAttribute('data-rail'),
          aria: b.getAttribute('aria-expanded'), label: b.getAttribute('aria-label'), title: b.title,
          scrim: getComputedStyle(document.getElementById('railScrim')).display,
          labels: links.map(a => { const s = a.querySelector('span'), r = s.getBoundingClientRect();
            return {v: a.dataset.view, w: Math.round(r.width), clipped: s.scrollWidth > s.clientWidth + 1 || r.right > a.getBoundingClientRect().right + 0.5}; })}; }"""


@pytest.mark.parametrize("theme", ["day", "dusk"])
def test_rail_expands_to_labels_pushes_the_frame_and_persists(browser, base_url, theme):
    ctx = _ctx(browser, base_url, 1440, 900, theme=theme, locale="de")
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.evaluate("switchView('ext-ip-markets')")
    page.wait_for_timeout(600)
    shut = page.evaluate(_RAIL_JS)
    # collapsed: the frame of the first test, icons only, labels are accessible names
    assert shut["rail"] is None and shut["aria"] == "false" and shut["label"] == "Menü ausklappen"
    assert shut["sideL"] == 100 and shut["sideR"] == 158 and shut["pad"] == 184 and shut["content"] == 184
    assert all(x["w"] <= 1 for x in shut["labels"])
    page.focus("#railTog")
    page.keyboard.press("Enter")                                   # keyboard works like a click
    page.wait_for_timeout(700)
    op = page.evaluate(_RAIL_JS)
    assert op["rail"] == "open" and op["aria"] == "true" and op["label"] == op["title"] == "Menü einklappen"
    assert op["sideL"] == 100 and op["sideR"] - op["sideL"] >= 230
    assert len(op["labels"]) >= 8 and all(x["w"] > 20 and not x["clipped"] for x in op["labels"]), op["labels"]
    assert op["content"] >= op["sideR"] + 20 and op["pad"] == op["content"]   # pushed: nothing under the panel
    assert op["scrim"] == "none"
    # the choice survives a reload (applied before first paint by the head script)
    page.reload()
    page.wait_for_selector("#authWrap.on", state="hidden", timeout=20000)
    page.wait_for_timeout(600)
    assert page.evaluate("[document.documentElement.getAttribute('data-rail'), localStorage.getItem('adpilot.rail'),"
                         " document.getElementById('railTog').getAttribute('aria-expanded')]") == ["open", "open", "true"]
    page.click("#railTog")
    page.wait_for_timeout(700)
    back = page.evaluate(_RAIL_JS)
    assert back["rail"] is None and back["aria"] == "false" and back["pad"] == 184
    assert page.evaluate("localStorage.getItem('adpilot.rail')") == "closed"
    ctx.close()


def test_rail_overlays_a_narrow_desktop_and_closes_on_esc_outside_click_and_navigation(browser, base_url):
    ctx = _ctx(browser, base_url, 1200, 900, theme="day", locale="el")
    page = ctx.new_page()
    _sign_in(page, base_url)
    page.evaluate("localStorage.setItem('adpilot.rail','open')")
    page.reload()                                                  # a saved "open" does not cover a narrow window
    page.wait_for_selector("#authWrap.on", state="hidden", timeout=20000)
    page.wait_for_timeout(500)
    assert page.evaluate("document.documentElement.getAttribute('data-rail')") is None
    page.click("#railTog")
    page.wait_for_timeout(500)
    op = page.evaluate(_RAIL_JS)
    assert op["rail"] == "open" and op["scrim"] == "block" and op["pad"] == 104   # over the content, frame unchanged
    assert all(x["w"] > 20 and not x["clipped"] for x in op["labels"]), op["labels"]
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    assert page.evaluate("[document.documentElement.getAttribute('data-rail'), document.activeElement.id]") == [None, "railTog"]
    page.click("#railTog")
    page.mouse.click(1100, 700)                                    # outside the panel (on the scrim)
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.getAttribute('data-rail')") is None
    page.click("#railTog")
    page.click(".nav a[data-view='settings']")
    page.wait_for_timeout(400)
    assert page.evaluate("[document.documentElement.getAttribute('data-rail'), activeView()]") == [None, "settings"]
    assert page.evaluate("localStorage.getItem('adpilot.rail')") == "open"     # overlay use never rewrote the choice
    ctx.close()


def test_tablet_and_phone_have_no_rail_toggle(browser, base_url):
    for w, h in ((1000, 900), (390, 844)):
        ctx = _ctx(browser, base_url, w, h)
        page = ctx.new_page()
        _sign_in(page, base_url, first=(w == 1000))
        assert page.evaluate("getComputedStyle(document.getElementById('railTog')).display") == "none"
        ctx.close()


_FIELDS_JS = """() => [...document.querySelectorAll('#view-ext-remix .inp, #view-ext-ip-markets select')]
  .filter(e => e.offsetParent).map(e => { const s = getComputedStyle(e);
    return {tag: e.tagName, bg: s.backgroundColor, color: s.color, img: s.backgroundImage !== 'none',
            rep: s.backgroundRepeat, scheme: s.colorScheme, pr: parseFloat(s.paddingRight)}; })"""


def _lum(c: str) -> float:
    import re as _re
    v = [float(x) for x in _re.findall(r"[\d.]+", c)][:3]
    f = [(x / 255 / 12.92) if x / 255 <= 0.03928 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


@pytest.mark.parametrize("theme", ["dusk", "day"])
def test_fields_stay_readable_with_a_stale_extension_sheet(browser, base_url, theme):
    """The CEO's browser kept an old cached remix.css (".rx .inp{background:#fff}"): fields
    went white under Dusk ink and the Daylight chevron tiled across the field."""
    ctx = _ctx(browser, base_url, 1366, 900, theme=theme)
    page = ctx.new_page()

    def stale(route):
        resp = route.fetch()
        route.fulfill(response=resp, body=resp.text() + "\n.rx .inp{width:100%;border:1px solid var(--line);"
                      "border-radius:9px;padding:9px 12px;background:#fff;color:var(--ink)}")
    page.route("**/static/remix.css*", stale)
    _sign_in(page, base_url)
    page.evaluate("switchView('ext-remix')")
    page.wait_for_timeout(900)
    page.evaluate("switchView('ext-ip-markets')")
    page.wait_for_timeout(900)
    page.evaluate("switchView('ext-remix')")
    page.wait_for_timeout(600)
    fields = page.evaluate(_FIELDS_JS)
    assert len(fields) >= 3
    for f in fields:
        assert f["scheme"] == ("dark" if theme == "dusk" else "light"), f
        ratio = (max(_lum(f["bg"]), _lum(f["color"])) + 0.05) / (min(_lum(f["bg"]), _lum(f["color"])) + 0.05)
        assert ratio >= 4.5 or "0." in f["bg"].split(",")[-1], f       # translucent fills sit on the panel
        if theme == "dusk":
            assert _lum(f["bg"]) < 0.3, f                                # never a white field under light ink
        if f["tag"] == "SELECT":
            assert f["img"] and f["rep"] == "no-repeat" and f["pr"] >= 28, f
    page.evaluate("switchView('ext-ip-markets')")
    page.wait_for_timeout(600)
    sel = page.evaluate(_FIELDS_JS)
    assert sel and all(s["img"] and s["rep"] == "no-repeat" and s["pr"] >= 28 for s in sel), sel
    ctx.close()


def test_range_sliders_have_a_themed_track_in_dusk(browser, base_url):
    ctx = _ctx(browser, base_url, 1366, 900, theme="dusk")
    page = ctx.new_page()
    _sign_in(page, base_url)
    got = page.evaluate("""() => { const r = document.createElement('input'); r.type = 'range';
        document.getElementById('view-dashboard').appendChild(r); const s = getComputedStyle(r);
        const out = {app: s.appearance}; r.remove(); return out; }""")
    assert got["app"] == "none"
    ctx.close()


_DOC = {"id": "vd1", "title": "A calm journey", "quality": "standard", "aspect": "9:16", "outputs": ["9:16"],
        "engine": "", "version": 1, "audio": {}, "caption_style": {"enabled": True, "position": "bottom"},
        "captions": [{"start": 0, "end": 2, "text": "Hello"}],
        "end_card": {"headline": "Learn more", "cta": "Go", "url": "https://example.com/", "duration": 3},
        "scenes": [{"text": f"Scene {i}", "voiceover": "", "source": "generated", "color": "#C8A040",
                    "duration": 3, "transition": "cut", "prompt": "A long shot prompt " * 8} for i in range(4)]}


@pytest.mark.parametrize("w,h", [(1366, 768), (768, 1024), (390, 844)])
def test_video_save_bar_sits_in_its_column_and_never_covers_the_scenes(browser, base_url, w, h):
    import json as _json

    ctx = _ctx(browser, base_url, w, h, theme="day")
    page = ctx.new_page()
    page.route("**/videos/vd1", lambda r: r.fulfill(status=200, content_type="application/json", body=_json.dumps({
        "doc": _DOC, "meta": {"status": "failed"}, "estimate": {"credits": 55, "generate_seconds": 12},
        "render": {"status": "failed", "error": "TypeError: list indices must be integers or slices, not float"}})))
    page.route("**/videos?*", lambda r: r.fulfill(status=200, content_type="application/json", body=_json.dumps(
        {"videos": [{"docId": "vd1", "title": "A calm journey", "quality": "standard", "aspect": "9:16", "status": "failed"}]})))
    page.route("**/videos", lambda r: r.fulfill(status=200, content_type="application/json", body=_json.dumps(
        {"videos": [{"docId": "vd1", "title": "A calm journey", "quality": "standard", "aspect": "9:16", "status": "failed"}]})))
    _sign_in(page, base_url)
    page.evaluate("switchView('ext-video')")
    page.wait_for_selector("#view-ext-video .vx-item")
    page.click("#view-ext-video .vx-item")
    page.wait_for_selector("#view-ext-video .vx-foot")
    page.wait_for_timeout(400)
    js = """() => { const root = document.getElementById('view-ext-video'), ed = root.querySelector('.vx-ed');
      const foot = root.querySelector('.vx-foot'), cols = ed.children, f = foot.getBoundingClientRect();
      const left = cols[0].getBoundingClientRect(), right = cols[1].getBoundingClientRect(), vp = root.getBoundingClientRect();
      const hits = [...cols[0].querySelectorAll('input,textarea,select,button,.vx-scene')].filter(e => { const r = e.getBoundingClientRect();
        return r.width && r.bottom > f.top + 1 && r.top < f.bottom - 1 && r.right > f.left + 1 && r.left < f.right - 1; }).length;
      foot.style.position = 'static'; const nat = foot.getBoundingClientRect().top; foot.style.position = '';
      return {inRight: cols[1].contains(foot), last: cols[1].lastElementChild === foot, hits: hits,
              stuck: nat > f.top + 1,
              fl: f.left, fr: f.right, rl: right.left, rr: right.right, ft: f.top, fb: f.bottom, vb: vp.bottom,
              failed: root.textContent.indexOf('list indices must be integers') >= 0}; }"""
    stuck_seen = False
    for y in (0, 400, 900, 1400, 100000):
        page.evaluate("y => { document.getElementById('view-ext-video').scrollTop = y; }", y)
        page.wait_for_timeout(250)
        r = page.evaluate(js)
        assert r["inRight"] and r["last"] and r["failed"], r
        assert r["hits"] == 0, (y, r)                              # no scene field or strip card under the bar
        if w > 900:
            assert r["fl"] >= r["rl"] - 1 and r["fr"] <= r["rr"] + 1, r  # inside its own column
        else:
            # audit: at phone width the stuck bar floated 12 px above the bottom tab bar and a
            # strip of scrolled content showed between them; now it is flush and edge to edge
            assert r["fl"] <= 1 and r["fr"] >= w - 1, r
            if r["stuck"] and r["ft"] < r["vb"]:            # on screen, held by sticky
                stuck_seen = True
                assert abs(r["vb"] - r["fb"]) <= 1, (y, r)
        assert r["ft"] >= r["vb"] or r["fb"] <= r["vb"] + 1, r     # once on screen, never cut off at the bottom
    assert stuck_seen or w > 900
    assert page.evaluate("() => { const v = document.getElementById('view-ext-video'); v.scrollLeft = 300; "
                         "return v.scrollLeft; }") == 0                # the edge-to-edge bar adds no sideways scroll
    ctx.close()
