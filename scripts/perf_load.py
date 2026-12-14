"""Measure a signed-in Studio load: request count, bytes, serial depth, time to dashboard.

Opens ``/app`` in Chromium as a signed-in user, with Chrome DevTools network throttling
(``Network.emulateNetworkConditions``: 300 ms latency per request by default, which is
roughly the live Worker -> Container time to first byte, and a 10 Mbit/s download),
and reports, for a **cold** load (empty browser cache) and a **warm** reload (same
browser, cache filled by the cold load):

* ``requests``  — every request the page made until the dashboard was ready,
* ``network``   — of those, how many went to the server (not memory/disk cache),
* ``kb``        — bytes on the wire (encoded, i.e. after compression),
* ``depth``     — serial depth: the longest chain of requests where each one started
  only after the previous one had finished (1 = everything in parallel with the page),
* ``dcl_ms``    — DOMContentLoaded,
* ``ready_ms``  — "dashboard data rendered": the signed-in user is known, the selected
  brand's detail is loaded and every dashboard card's request has settled.

Each figure is the median of ``--runs`` loads. Two ways to run it::

    # against a server you started (it signs up / signs in the given user, adds a brand)
    python scripts/perf_load.py --base http://127.0.0.1:8765

    # or let it start one: a fresh temp data dir, no AI providers, responses gzip-
    # compressed like Cloudflare compresses them in production
    python scripts/perf_load.py --serve

``--json out.json`` writes the result. Never point it at production: it creates an
account and a brand.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMAIL, PASSWORD = "perf@example.com", "perf-pass-12345"

READY_JS = """() => { try {
  if (typeof currentUser === 'undefined' || !currentUser) return false;
  if (typeof current === 'undefined' || !current || !('colors' in current)) return false;
  if (typeof DASH === 'undefined') return false;
  return ['acct','sum','hist','posts','appr'].every(k => DASH.st[k] === 'ok' || DASH.st[k] === 'err');
} catch (e) { return false; } }"""

_SERVE = r"""
import uvicorn
from starlette.middleware.gzip import GZipMiddleware
from adpilot.api.app import app
uvicorn.run(GZipMiddleware(app, minimum_size=860), host="127.0.0.1", port=int(__import__("sys").argv[1]),
            log_level="warning")
"""


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _post(base: str, path: str, body: dict, cookie: str = "") -> tuple[int, dict, str]:
    h = {"Content-Type": "application/json", "Origin": base}
    if cookie:
        h["Cookie"] = cookie
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            ck = "; ".join(c.split(";")[0] for c in r.headers.get_all("Set-Cookie") or [])
            return r.status, json.loads(r.read() or b"{}"), ck
    except urllib.error.HTTPError as e:
        return e.code, {}, ""


def prepare(base: str) -> None:
    """A user with one brand, so /app lands on the dashboard."""
    st, _, ck = _post(base, "/auth/signup", {"email": EMAIL, "password": PASSWORD, "name": "Perf Owner",
                                             "consent": True})
    if st != 200:
        st, _, ck = _post(base, "/auth/login", {"email": EMAIL, "password": PASSWORD})
        if st != 200:
            raise SystemExit(f"could not sign in ({st})")
    _post(base, "/brands", {"name": "Northwind Coffee", "slug": "northwind", "url": "https://northwind.example",
                            "tagline": "Small-batch roasts", "languages": ["en"],
                            "colors": [{"hex": "#1F6F78", "role": "primary"}]}, ck)


def _depth(reqs: list[dict]) -> int:
    """Longest chain of requests each starting after the previous one finished."""
    rs = sorted((r for r in reqs if r.get("end") is not None), key=lambda r: r["start"])
    best: dict[str, int] = {}
    for r in rs:
        d = 1 + max((best[o["id"]] for o in rs if o["id"] in best and o["end"] <= r["start"] + 0.0005),
                    default=0)
        best[r["id"]] = d
    return max(best.values(), default=0)


def load_once(page, cdp, base: str, timeout_s: float = 60) -> dict:
    reqs: dict[str, dict] = {}

    def sent(e):
        if e.get("type") == "WebSocket" or not e["request"]["url"].startswith(base):
            return
        reqs.setdefault(e["requestId"], {"id": e["requestId"], "url": e["request"]["url"],
                                         "start": e["timestamp"], "end": None, "bytes": 0, "cache": False})

    def cached(e):
        if e["requestId"] in reqs:
            reqs[e["requestId"]]["cache"] = True

    def resp(e):
        r = reqs.get(e["requestId"])
        if r is not None and (e["response"].get("fromDiskCache") or e["response"].get("fromPrefetchCache")
                              or e["response"].get("fromServiceWorker")):
            r["cache"] = True

    def done(e):
        r = reqs.get(e["requestId"])
        if r is not None:
            r["end"] = e["timestamp"]
            r["bytes"] = e.get("encodedDataLength") or 0

    cdp.on("Network.requestWillBeSent", sent)
    cdp.on("Network.requestServedFromCache", cached)
    cdp.on("Network.responseReceived", resp)
    cdp.on("Network.loadingFinished", done)
    cdp.on("Network.loadingFailed", done)
    t0 = time.perf_counter()
    page.goto(base + "/app", wait_until="commit")
    page.wait_for_function(READY_JS, timeout=timeout_s * 1000, polling=10)
    ready = (time.perf_counter() - t0) * 1000
    dcl = page.evaluate("() => { const n = performance.getEntriesByType('navigation')[0];"
                        " return n ? n.domContentLoadedEventEnd : 0; }")
    page.wait_for_timeout(300)
    for ev, fn in (("Network.requestWillBeSent", sent), ("Network.requestServedFromCache", cached),
                   ("Network.responseReceived", resp), ("Network.loadingFinished", done),
                   ("Network.loadingFailed", done)):
        cdp.remove_listener(ev, fn)
    nav_start = min((r["start"] for r in reqs.values()), default=0)
    upto = [r for r in reqs.values() if r["start"] - nav_start <= ready / 1000]
    net = [r for r in upto if not r["cache"] and r["bytes"] > 0]
    return {"requests": len(upto), "network": len(net), "kb": round(sum(r["bytes"] for r in upto) / 1024, 1),
            "depth": _depth([r for r in upto if not r["cache"]]), "dcl_ms": round(dcl), "ready_ms": round(ready),
            "urls": sorted({r["url"].replace(base, "").split("?")[0] + ("?v" if "?v=" in r["url"] else "")
                            + (" (cache)" if r["cache"] else "") for r in upto})}


def _throttle(cdp, latency: float, down_kbps: float) -> None:
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {
        "offline": False, "latency": latency,
        "downloadThroughput": down_kbps * 1000 / 8, "uploadThroughput": down_kbps * 500 / 8})


def measure(base: str, runs: int, latency: float, down_kbps: float) -> dict:
    from playwright.sync_api import sync_playwright

    cold, warm = [], []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
        for _ in range(runs):
            ctx = browser.new_context(viewport={"width": 1366, "height": 900}, device_scale_factor=1)
            # no ctx.route(): request interception turns Chromium's HTTP cache off
            rr = ctx.request.post(base + "/auth/login", data=json.dumps({"email": EMAIL, "password": PASSWORD}),
                                  headers={"Content-Type": "application/json", "Origin": base})
            if rr.status != 200:
                raise SystemExit(f"sign-in failed: {rr.status}")
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            _throttle(cdp, latency, down_kbps)
            cold.append(load_once(page, cdp, base))
            warm.append(load_once(page, cdp, base))
            ctx.close()
        browser.close()

    def med(xs: list[dict]) -> dict:
        out = {k: statistics.median(x[k] for x in xs) for k in ("requests", "network", "kb", "depth", "dcl_ms",
                                                                 "ready_ms")}
        out["ready_ms_all"] = [x["ready_ms"] for x in xs]
        out["urls"] = xs[-1]["urls"]
        return out

    return {"latency_ms": latency, "down_kbps": down_kbps, "runs": runs, "cold": med(cold), "warm": med(warm)}


def _serve() -> tuple[str, subprocess.Popen, str]:
    data = tempfile.mkdtemp(prefix="adpilot-perf-")
    port = _free_port()
    env = {**os.environ, "ADPILOT_DATA_DIR": data, "ADPILOT_METRICS_FLUSH": "0", "ADPILOT_IMAGE_PROVIDER": "none",
           "ADPILOT_JOBS_INPROCESS": "1", "ADPILOT_OPEN_SIGNUP": "1", "ADPILOT_LLM_PROVIDER": "none",
           "ADPILOT_LOG_LEVEL": "WARNING"}
    proc = subprocess.Popen([sys.executable, "-c", _SERVE, str(port)], cwd=str(ROOT), env=env)
    base = f"http://127.0.0.1:{port}"
    for _ in range(150):
        try:
            urllib.request.urlopen(base + "/health", timeout=2)
            break
        except Exception:
            time.sleep(0.2)
    else:
        proc.terminate()
        raise SystemExit("server did not start")
    return base, proc, data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", help="a running server (never production)")
    ap.add_argument("--serve", action="store_true", help="start a local gzip-compressed server for the run")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--latency", type=float, default=300.0, help="added latency per request, ms")
    ap.add_argument("--down", type=float, default=10000.0, help="download throughput, kbit/s")
    ap.add_argument("--json", help="write the result here")
    a = ap.parse_args(argv)
    if not a.base and not a.serve:
        ap.error("give --base or --serve")
    proc = None
    base = a.base
    if a.serve:
        base, proc, _ = _serve()
    try:
        prepare(base)
        res = measure(base, a.runs, a.latency, a.down)
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=20)
    for k in ("cold", "warm"):
        r = res[k]
        print(f"{k:5}  ready {r['ready_ms']:>6.0f} ms  dcl {r['dcl_ms']:>6.0f} ms  requests {r['requests']:>3.0f}"
              f"  network {r['network']:>3.0f}  {r['kb']:>7.1f} KB  depth {r['depth']:.0f}   runs {r['ready_ms_all']}")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
