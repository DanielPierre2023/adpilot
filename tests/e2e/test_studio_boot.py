"""Browser check of the fast studio start (adpilot/api/studio_page.py):

* a signed-in load uses the embedded boot payload: no /auth/me and no /brands request,
  the dashboard renders with the user's name and brand, the brand detail and the
  dashboard cards are requested together (no brand-detail-first round trip), the bell
  is one /publish/attention call;
* every stylesheet the extensions inject carries the current ?v=, and a reload takes
  studio.js / studio.css / extensions.js from the browser cache;
* signed out, the studio still falls back to /auth/me (sign-in card), and signing in
  through the form loads the brand list itself;
* no page error, no CSP violation.
Local server, JSON store, no external network. Skipped without Playwright/Chromium."""
from __future__ import annotations

import json
import socket
import threading
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")
EMAIL, PW = "boot@example.com", "boot-pass-12345"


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
    monkeypatch.setenv("ADPILOT_OPEN_SIGNUP", "1")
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


def _ctx(p, base):
    try:
        browser = p.chromium.launch()
    except Exception as e:  # pragma: no cover
        pytest.skip(f"no Chromium: {type(e).__name__}")
    # no ctx.route(): request interception would switch the HTTP cache off
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    ctx.add_init_script("window.__cspv=[];document.addEventListener('securitypolicyviolation',"
                        "e=>window.__cspv.push(e.violatedDirective+' '+e.blockedURI));")
    return browser, ctx


def _seed(ctx, base):
    h = {"Content-Type": "application/json", "Origin": base}
    r = ctx.request.post(base + "/auth/signup", data=json.dumps({"email": EMAIL, "password": PW, "name": "Ana Pop",
                                                                 "consent": True}), headers=h)
    assert r.status == 200, r.text()
    r = ctx.request.post(base + "/brands", data=json.dumps({"name": "Northwind Coffee", "slug": "northwind",
                                                            "url": "https://northwind.example",
                                                            "colors": [{"hex": "#1F6F78", "role": "primary"}]}),
                         headers=h)
    assert r.status == 200, r.text()


READY = """() => typeof DASH !== 'undefined' && currentUser && current && ('colors' in current)
  && ['acct','sum','hist','posts','appr'].every(k => DASH.st[k] === 'ok' || DASH.st[k] === 'err')"""


def test_signed_in_load_uses_boot_data_and_versioned_cached_assets(base_url):
    with pw.sync_playwright() as p:
        browser, ctx = _ctx(p, base_url)
        _seed(ctx, base_url)
        page = ctx.new_page()
        errors, reqs = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: reqs.append((r.url.replace(base_url, ""), time.monotonic())))
        resps = {}
        page.on("response", lambda r: resps.setdefault(r.url.replace(base_url, "").split("?")[0], time.monotonic()))
        page.goto(base_url + "/app")
        page.wait_for_function(READY, timeout=20000)
        paths = [u.split("?")[0] for u, _ in reqs]
        assert "/auth/me" not in paths and "/brands" not in paths, paths
        detail = "/brands/" + page.evaluate("() => current.slug")
        assert detail in paths
        assert paths.count("/publish/attention") == 1
        assert not any(u.startswith("/publish/posts?status=") for u, _ in reqs)
        # the brand detail went out with the dashboard calls, not before them: /account was
        # requested before the detail's response had arrived
        t = {}
        for u, ts in reqs:
            t.setdefault(u.split("?")[0], ts)
        assert t["/account"] < resps[detail], (t["/account"], resps[detail])
        assert page.evaluate("() => document.getElementById('dashHi').textContent").find("Ana") >= 0
        hrefs = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.getAttribute('href'))")
        for want in ("/static/video-editor.css", "/static/product-studio.css", "/static/remix.css",
                     "/static/cartoon.css", "/static/ext/60-intelligence.css", "/app/studio.css",
                     "/static/fonts/fonts.css"):
            got = [h for h in hrefs if h.split("?")[0] == want]
            assert got and all("?v=" in h for h in got), (want, hrefs)
        assert page.evaluate("() => document.getElementById('apBoot')") is None     # read once, removed
        assert page.evaluate("() => window.__cspv") == [] and not errors, (errors,)
        # a reload: the HTML is fetched again, the versioned files come from the cache
        reqs.clear()
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_timeout(300)
        from_net = {u.split("?")[0] for u, _ in reqs}
        h = page.evaluate("""() => performance.getEntriesByType('resource')
            .filter(e => /\\/app\\/(studio|extensions)\\.|\\/static\\/.*\\.css/.test(e.name))
            .map(e => [e.name, e.transferSize])""")
        assert h and all(size == 0 for _, size in h), h          # transferSize 0: served from the cache
        assert "/auth/me" not in from_net
        assert not errors, errors
        browser.close()


def test_signed_out_falls_back_to_auth_me_and_the_sign_in_form(base_url):
    with pw.sync_playwright() as p:
        browser, ctx = _ctx(p, base_url)
        _seed(ctx, base_url)
        ctx.clear_cookies()
        page = ctx.new_page()
        errors, reqs = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: reqs.append(r.url.replace(base_url, "").split("?")[0]))
        page.goto(base_url + "/app")
        page.wait_for_selector("#authWrap.on")
        assert "/auth/me" in reqs
        if page.is_visible("#auth_name"):
            page.click("#authAlt button")
        page.fill("#auth_email", EMAIL)
        page.fill("#auth_pw", PW)
        page.click("#authBtn")
        page.wait_for_function(READY, timeout=20000)
        assert "/brands" in reqs                                  # no boot data: fetched as before
        assert page.evaluate("() => brands.some(b => b.slug === 'northwind')")
        assert not errors, errors
        browser.close()
