"""Runs ``scripts/ui_smoke.py`` (every Studio view + the admin console, desktop and
phone, Chromium) and ``scripts/live_check.py`` against a local server with the JSON
store and in-process jobs. Skipped without Playwright/Chromium (CI's e2e job has both)."""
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
    monkeypatch.setenv("ADPILOT_JOBS_INPROCESS", "1")
    monkeypatch.setenv("ADPILOT_OPEN_SIGNUP", "1")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot import jobs
    from adpilot.api.app import app

    assert jobs.start_dev_runner(interval=0.5)        # idempotent; the router starts it only at import time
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
    jobs.stop_dev_runner()


def test_every_studio_view_and_the_admin_console_render_clean(base_url, tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("ui_smoke", Path("scripts/ui_smoke.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        findings = mod.run(base_url, tmp_path / "shots")
    except Exception as e:  # pragma: no cover
        if "Executable doesn't exist" in str(e):
            pytest.skip("no Chromium")
        raise
    assert findings == [], "\n".join(findings)
    for theme in ("day", "dusk"):                         # both themes, every width
        assert (tmp_path / "shots" / f"phone-{theme}-ext-help.png").exists()
        assert (tmp_path / "shots" / f"desk-{theme}-dashboard.png").exists()


def test_live_check_passes_against_a_local_server(base_url, monkeypatch):
    import importlib.util
    from pathlib import Path

    import httpx

    spec = importlib.util.spec_from_file_location("live_check", Path("scripts/live_check.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.check(base_url) == []                       # anonymous part
    # the first sign-up is the platform admin: the signed-in part covers the 410s too
    r = httpx.post(base_url + "/auth/signup", json={"email": "check@example.com", "password": "check-pass-123",
                                                     "consent": True}, headers={"Origin": base_url})
    assert r.status_code == 200, r.text
    monkeypatch.setenv("ADPILOT_CHECK_EMAIL", "check@example.com")
    monkeypatch.setenv("ADPILOT_CHECK_PASSWORD", "check-pass-123")
    assert mod.check(base_url) == []


def test_rail_waits_for_layout_and_reports_clipped_labels():
    """A slow transition must not fail the smoke check or hide permanent clipping."""
    from scripts.ui_smoke import _rail_check

    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page()
            page.set_content("""
                <style>
                  .side {width: 1px; transition: width 900ms linear}
                  [data-rail=open] .side {width: 180px}
                  .nav span {display: block; white-space: nowrap; overflow: hidden}
                </style>
                <button id="railTog" aria-expanded="false" onclick="
                  const root = document.documentElement;
                  if (root.dataset.rail) delete root.dataset.rail;
                  else root.dataset.rail = 'open';
                  this.setAttribute('aria-expanded', String(!!root.dataset.rail))">Menu</button>
                <div class="side"><nav class="nav"><a data-view="workspace">
                  <span style="font:16px monospace">Marketing tools</span>
                </a></nav></div>
            """)
            assert _rail_check(page) == []
            page.add_style_tag(content=".nav span {max-width: 3px}")
            findings = _rail_check(page)
            assert len(findings) == 1 and "workspace" in findings[0]
        finally:
            browser.close()
