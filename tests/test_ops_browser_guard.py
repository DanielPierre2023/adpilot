"""SEC2-05: the headless browser may only reach public addresses — every request,
every redirect hop, subresources and WebSockets included (fakes, no real browser)."""
from __future__ import annotations

import sys
import types

from adpilot import netguard

PUBLIC = "http://93.184.216.34/"
PUBLIC2 = "https://93.184.216.35/next"


class FakeResp:
    def __init__(self, status, headers=None):
        self.status, self.headers = status, headers or {}


class FakeRequest:
    def __init__(self, url):
        self.url = url


class FakeRoute:
    def __init__(self, url, responses=None):
        self.request = FakeRequest(url)
        self.responses = dict(responses or {})
        self.fetched, self.result = [], None

    def fetch(self, url=None, max_redirects=None):
        assert max_redirects == 0            # Chromium never follows a redirect on its own
        self.fetched.append(url)
        return self.responses[url]

    def fulfill(self, response=None, **k):
        self.result = ("fulfill", response)

    def abort(self, code=None):
        self.result = ("abort", code)

    def continue_(self):
        self.result = ("continue", None)


def test_internal_targets_are_blocked_before_any_fetch():
    for url in ("http://127.0.0.1/", "http://169.254.169.254/latest/meta-data/", "http://10.0.0.5/",
                "file:///etc/passwd", "chrome://settings", "http://[::1]/"):
        r = FakeRoute(url)
        netguard._guarded_route(r)
        assert r.result == ("abort", "blockedbyclient"), url
        assert r.fetched == []


def test_public_request_is_fetched_and_fulfilled():
    ok = FakeResp(200)
    r = FakeRoute(PUBLIC, {PUBLIC: ok})
    netguard._guarded_route(r)
    assert r.result == ("fulfill", ok) and r.fetched == [PUBLIC]


def test_redirect_to_internal_address_is_blocked():
    r = FakeRoute(PUBLIC, {PUBLIC: FakeResp(302, {"location": "http://169.254.169.254/latest"})})
    netguard._guarded_route(r)
    assert r.result == ("abort", "blockedbyclient")
    assert r.fetched == [PUBLIC]


def test_public_redirect_chain_is_followed_hop_by_hop():
    final = FakeResp(200)
    r = FakeRoute(PUBLIC, {PUBLIC: FakeResp(301, {"location": PUBLIC2}), PUBLIC2: final})
    netguard._guarded_route(r)
    assert r.fetched == [PUBLIC, PUBLIC2] and r.result == ("fulfill", final)


def test_redirect_loop_is_cut():
    r = FakeRoute(PUBLIC, {PUBLIC: FakeResp(302, {"location": PUBLIC})})
    netguard._guarded_route(r, max_redirects=3)
    assert r.result == ("abort", "failed") and len(r.fetched) == 4


def test_in_page_schemes_stay_local():
    r = FakeRoute("data:image/png;base64,AAAA")
    netguard._guarded_route(r)
    assert r.result == ("continue", None)


def test_guard_installs_route_and_websocket_block():
    calls = {}

    class Ctx:
        def route(self, pattern, handler):
            calls["route"] = pattern

        def route_web_socket(self, pattern, handler):
            calls["ws"] = pattern
            closed = []

            class WS:
                def close(self, code=None, reason=None):
                    closed.append(code)

            handler(WS())
            calls["closed"] = closed

    netguard.guard_browser_context(Ctx())
    assert calls["route"] == "**/*" and calls["ws"] == "**/*" and calls["closed"] == [1008]


def test_chromium_sandbox_is_on_by_default(monkeypatch):
    monkeypatch.delenv("ADPILOT_CHROMIUM_NO_SANDBOX", raising=False)
    assert "--no-sandbox" not in netguard.chromium_args()
    monkeypatch.setenv("ADPILOT_CHROMIUM_NO_SANDBOX", "1")
    assert netguard.chromium_args("--x")[0] == "--no-sandbox"


def test_capture_screenshot_uses_a_guarded_context(monkeypatch):
    from adpilot.brand import intelligence

    seen = {}

    class Page:
        def goto(self, url, **k):
            seen["goto"] = url

        def screenshot(self, **k):
            return b"PNG"

    class Ctx:
        def route(self, pattern, handler):
            seen["routed"] = True

        def route_web_socket(self, pattern, handler):
            seen["ws"] = True

        def new_page(self):
            return Page()

    class Browser:
        def new_context(self, **k):
            seen["ctx"] = k
            return Ctx()

        def new_page(self, **k):           # the unguarded path must not be used
            raise AssertionError("unguarded page")

        def close(self):
            pass

    class PW:
        class chromium:
            @staticmethod
            def launch(args=None):
                seen["args"] = args
                return Browser()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    mod = types.ModuleType("playwright.sync_api")
    mod.sync_playwright = lambda: PW()
    monkeypatch.setitem(sys.modules, "playwright.sync_api", mod)
    assert intelligence.capture_screenshot(PUBLIC) == b"PNG"
    assert seen["routed"] and seen["ws"] and seen["ctx"]["service_workers"] == "block"
    assert intelligence.capture_screenshot("http://127.0.0.1/") is None
