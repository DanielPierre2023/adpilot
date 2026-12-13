#!/usr/bin/env python3
"""Per-language screenshots of the studio's Settings → social accounts panel for the
Help view (``adpilot/api/static/help/<lang>/fb-1-settings.png``).

The English picture (``adpilot/api/static/help/fb-1-settings.png``, 1520x556: a 760x278
CSS-pixel clip at device scale 2) is the reference; every language gets the same pixel
size and framing. The script starts nothing itself: point ``--base`` at a running local
server (see ``tests/e2e/test_ui_smoke.py`` for the environment it uses), e.g.::

    ADPILOT_DATA_DIR=/tmp/ap-shots ADPILOT_OPEN_SIGNUP=1 ADPILOT_IMAGE_PROVIDER=none \\
    ADPILOT_JOBS_INPROCESS=1 ADPILOT_METRICS_FLUSH=0 \\
        python -m uvicorn adpilot.api.app:app --host 127.0.0.1 --port 8765 &
    python scripts/help_shots.py --base http://127.0.0.1:8765

It signs up a throwaway user on that server (never point it at production), signs in
in Chromium, switches the studio language and saves one PNG per language. Operator
configuration warnings of a bare local install (Meta app, public origin, scheduler)
and the neighbouring Settings panels are hidden in the shot: a configured deployment
does not show those warnings to customers.
Exit status 0 = all written, 2 = could not run.
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELP_DIR = ROOT / "adpilot" / "api" / "static" / "help"
REFERENCE = HELP_DIR / "fb-1-settings.png"
LANGS = ("ro", "el", "fr", "de")
SCALE = 2
PANEL = "#ext-set-publish-connections"        # the Settings panel registered by static/ext/40-publish.js
MARGIN = 4                                    # CSS px of page background around the panel, as in the reference


def png_size(p: Path) -> tuple[int, int]:
    b = p.read_bytes()[:24]
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{p} is not a PNG")
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")


def signup(base: str, email: str, password: str) -> None:
    body = json.dumps({"email": email, "password": password, "name": "Help Shots", "consent": True}).encode()
    req = urllib.request.Request(base + "/auth/signup", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Origin": base})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            if r.status != 200:
                raise SystemExit(f"signup {r.status}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"signup failed: {e.code} {e.read()[:200]!r}")


def shoot(base: str, langs: tuple[str, ...], out_dir: Path, headless: bool = True) -> list[Path]:
    from playwright.sync_api import sync_playwright

    w_px, h_px = png_size(REFERENCE)
    clip_w, clip_h = w_px / SCALE, h_px / SCALE
    email, password = f"help-shots-{secrets.token_hex(4)}@example.com", "help-shots-" + secrets.token_hex(8)
    signup(base, email, password)
    written: list[Path] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=headless)
        except Exception:                       # a pre-installed Chromium at the conventional path
            browser = p.chromium.launch(headless=headless, executable_path="/opt/pw-browsers/chromium")
        ctx = browser.new_context(viewport={"width": 1400, "height": 900}, device_scale_factor=SCALE)
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base)
                  else r.fulfill(status=204, body=""))      # no external network
        page = ctx.new_page()
        page.goto(base + "/app")
        page.wait_for_selector("#authWrap.on")
        if page.is_visible("#auth_name"):
            page.click("#authAlt button")
        page.fill("#auth_email", email)
        page.fill("#auth_pw", password)
        page.click("#authBtn")
        page.wait_for_selector("#authWrap.on", state="hidden", timeout=20000)
        for lang in langs:
            page.evaluate("l => setLocale(l)", lang)
            page.evaluate("() => switchView('dashboard')")
            page.evaluate("() => switchView('settings')")
            page.wait_for_selector(PANEL + " .ext-body button", timeout=15000)
            page.wait_for_timeout(1200)                       # async api calls settle
            got = page.evaluate("() => LOCALE")
            if got != lang:
                raise SystemExit(f"studio did not switch to {lang} (got {got})")
            box = page.evaluate(
                """([sel, w, m]) => {
                     document.querySelectorAll(sel + ' .appub-warn').forEach(e => { e.style.display = 'none'; });
                     const el = document.querySelector(sel);
                     [...el.parentElement.children].forEach(c => { if (c !== el) c.style.visibility = 'hidden'; });
                     el.style.width = (w - 2 * m) + 'px'; el.style.maxWidth = 'none'; el.style.margin = '0';
                     el.scrollIntoView({block: 'start'});
                     window.scrollBy(0, -40);
                     const r = el.getBoundingClientRect();
                     return {x: r.left + window.scrollX, y: r.top + window.scrollY};
                   }""", [PANEL, clip_w, MARGIN])
            page.wait_for_timeout(300)
            target = out_dir / lang / REFERENCE.name
            target.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(target), full_page=True,
                            clip={"x": box["x"] - MARGIN, "y": box["y"] - MARGIN, "width": clip_w, "height": clip_h})
            if png_size(target) != (w_px, h_px):
                raise SystemExit(f"{target}: {png_size(target)} != {(w_px, h_px)}")
            written.append(target)
        browser.close()
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True, help="origin of a running LOCAL server, e.g. http://127.0.0.1:8765")
    ap.add_argument("--langs", default=",".join(LANGS), help="comma-separated studio languages (default: ro,el,fr,de)")
    ap.add_argument("--out", default=str(HELP_DIR), help="help picture folder (default: adpilot/api/static/help)")
    ap.add_argument("--headed", action="store_true", help="show the browser")
    a = ap.parse_args(argv)
    langs = tuple(x.strip() for x in a.langs.split(",") if x.strip())
    bad = [x for x in langs if x not in LANGS]
    if bad:
        print(f"unsupported language(s): {bad}", file=sys.stderr)
        return 2
    try:
        for f in shoot(a.base.rstrip("/"), langs, Path(a.out), headless=not a.headed):
            print(f)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
