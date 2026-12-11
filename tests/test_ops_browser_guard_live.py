"""SEC2-05 against a real headless Chromium (skipped when no browser is installed):
a redirect hop, a subresource and a fetch() to a forbidden address never leave the
browser, while allowed requests still load."""
from __future__ import annotations

import http.server
import threading

import pytest

pw = pytest.importorskip("playwright.sync_api")


class _Handler(http.server.BaseHTTPRequestHandler):
    hits: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        _Handler.hits.append(self.path)
        if self.path == "/start":
            self.send_response(302)
            self.send_header("Location", "/forbidden-redirect")
            self.end_headers()
            return
        if self.path == "/page":
            body = (b"<html><body><h1 id=h>ok</h1><img src='/forbidden-img.png'>"
                    b"<script>fetch('/forbidden-fetch').catch(()=>{});"
                    b"fetch('/allowed-fetch').then(r=>r.text()).then(t=>{document.getElementById('h').dataset.f=t})"
                    b"</script></body></html>")
            ctype = "text/html"
        elif self.path == "/hop":
            self.send_response(301)
            self.send_header("Location", "/page")
            self.end_headers()
            return
        else:
            body, ctype = b"fine", "text/plain"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    _Handler.hits = []
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox"])
        except Exception as e:  # pragma: no cover - no browser installed
            pytest.skip(f"no Chromium: {type(e).__name__}")
        yield b
        b.close()


def test_guard_blocks_forbidden_hops_and_subresources(server, browser, monkeypatch):
    from adpilot import netguard

    # the test server is on 127.0.0.1: allow it, but treat any "/forbidden" path as internal
    monkeypatch.setattr(netguard, "browser_url_allowed",
                        lambda u: str(u).startswith(server) and "/forbidden" not in str(u)
                        or str(u).startswith(("data:", "blob:", "about:")))
    ctx = browser.new_context(service_workers="block")
    netguard.guard_browser_context(ctx)
    page = ctx.new_page()

    page.goto(server + "/hop")                    # an allowed redirect chain is followed
    page.wait_for_function("() => document.getElementById('h').dataset.f === 'fine'")
    with pytest.raises(Exception):
        page.goto(server + "/start", timeout=5000)  # redirect to a forbidden target is blocked
    ctx.close()
    assert "/allowed-fetch" in _Handler.hits
    assert not [h for h in _Handler.hits if h.startswith("/forbidden")], _Handler.hits
