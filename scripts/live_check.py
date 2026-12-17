"""Post-deploy check of a running AdPilot (no sign-in needed).

    python scripts/live_check.py https://adpilot.daniel-dobos.workers.dev

Verifies, against the live service rather than a commit list: ``/health`` and
``/readyz`` are green, the Studio page and the extension bundle are served and contain
the Help view, the page references its CSS/JS with a content hash (``?v=``) and each of
those answers ``immutable`` while the page itself revalidates, every stylesheet and help picture the bundle references answers 200 with
the right content type and ``nosniff``, and (anonymously) nothing public mentions an
environment variable name.

The API has no public ``/openapi.json`` (product, not a playground) and every unknown
path answers 401 to anonymous callers, so the route checks need a sign-in. Set
``ADPILOT_CHECK_EMAIL`` and ``ADPILOT_CHECK_PASSWORD`` in the environment (never on the
command line) for an **account owner**; the script then verifies the export job route
(202 → job → ZIP download), that the radar never tells owners to set a token, and, when
that owner is also the platform admin, that the retired key-paste routes answer 410 and
``GET /settings`` reports set/not-set only. Exit status 0 = all good, 1 = findings.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request

import http.cookiejar
import os
import time

_OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

STATIC = ("/static/product-studio.css", "/static/ext/60-intelligence.css", "/static/help/fb-1-settings.png")


def _get(base: str, path: str, method: str = "GET", body: dict | None = None):
    """One request; the session cookie set by /auth/login is kept in the shared jar."""
    headers = {"User-Agent": "adpilot-live-check", "Origin": base}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, method=method, data=data, headers=headers)
    try:
        with _OPENER.open(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def _signed_in_checks(base: str, email: str, password: str) -> list[str]:
    out: list[str] = []
    st, _, body = _get(base, "/auth/login", "POST", body={"email": email, "password": password})
    if st != 200:
        return [f"sign-in as the check account failed: {st}"]
    st, _, body = _get(base, "/auth/me")
    me = json.loads(body) if st == 200 else {}
    if me.get("role") != "owner" and not me.get("platformAdmin"):
        return [f"the check account must be an account owner (is {me.get('role')!r})"]
    # export as a job: 202, then the job completes and the ZIP downloads
    st, _, body = _get(base, "/account/export", "POST")
    if st == 429:
        out.append("export: rate limited (3/h) — re-run later for the export check")
    elif st != 202:
        out.append(f"POST /account/export: {st} {body[:160]!r}")
    else:
        rec = json.loads(body)
        deadline = time.time() + 120
        job = {}
        while time.time() < deadline:
            st, _, body = _get(base, rec["statusUrl"])
            job = json.loads(body) if st == 200 else {}
            if job.get("status") in ("succeeded", "failed"):
                break
            time.sleep(1.5)
        else:
            out.append(f"export job did not finish in 2 minutes (last status {job.get('status')!r})")
        if job.get("status") == "succeeded":
            url = ((job.get("result") or {}).get("downloadUrl")) or f"/account/export/{rec['id']}"
            st, hdr, body = _get(base, url)
            ctype = hdr.get("Content-Type", hdr.get("content-type", ""))
            if st != 200 or "zip" not in ctype or not body.startswith(b"PK"):
                out.append(f"export download: {st} {ctype!r} {body[:40]!r}")
        elif job:
            out.append(f"export job ended {job.get('status')}: {job.get('error')!r}")
    # the competitor radar never tells tenants to set a platform variable
    st, _, body = _get(base, "/brands")
    brands = json.loads(body) if st == 200 else []
    slug = (brands[0].get("slug") if brands and isinstance(brands[0], dict) else None)
    if slug:
        st, _, body = _get(base, f"/intel/radar/{slug}/scan", "POST", body={})
        if b"ADPILOT_" in body:
            out.append("radar scan mentions an ADPILOT_ variable to a tenant")
    if me.get("platformAdmin"):
        for path, payload in (("/settings", {"OPENAI_API_KEY": "sk-not-stored"}),
                              ("/connections/facebook/config", {"app_id": "1", "app_secret": "not-stored"})):
            st, _, body = _get(base, path, "POST", body=payload)
            if st != 410:
                out.append(f"POST {path}: {st}, expected 410 (keys live in Cloudflare only)")
        st, _, body = _get(base, "/settings")
        g = json.loads(body) if st == 200 else {}
        ok = st == 200 and isinstance(g.get("keys"), dict) and all(
            isinstance(v, dict) and set(v) <= {"label", "set", "source"} and isinstance(v.get("set"), bool)
            for v in g["keys"].values())
        if not ok:
            out.append(f"GET /settings: {st} — must report set/not-set only, got {str(g)[:120]!r}")
        if g.get("legacy_stored"):
            out.append(f"GET /settings: legacy stored keys to delete: {g['legacy_stored']}")
    return out


def _cc(hdr) -> str:
    return (hdr.get("Cache-Control") or hdr.get("cache-control") or "").lower()


def _asset_checks(base: str, st: int, hdr, body: bytes) -> list[str]:
    """The studio page references its CSS/JS with a content hash, those answer
    "immutable", and the anonymous page itself is never cached."""
    out: list[str] = []
    if st != 200:
        return [f"/app: {st}"]
    if "no-store" not in _cc(hdr) and "no-cache" not in _cc(hdr):
        out.append(f"/app: Cache-Control {_cc(hdr)!r} (must revalidate)")
    if len(body) > 120_000:
        out.append(f"/app: {len(body)} bytes (the inline CSS/JS should be split out)")
    refs = re.findall(rb'(?:href|src)="(/(?:app/(?:studio|extensions)\.(?:css|js)|static/[^"?]+\.(?:css|js))\?v=[0-9a-f]{16})"',
                      body)
    for want in (b"/app/studio.css", b"/app/studio.js", b"/app/extensions.js", b"/static/fonts/fonts.css"):
        if not any(r.split(b"?")[0] == want for r in refs):
            out.append(f"/app: no versioned {want.decode()}")
    for ref in sorted(set(refs)):
        s2, h2, b2 = _get(base, ref.decode())
        if s2 != 200 or "immutable" not in _cc(h2) or not b2:
            out.append(f"{ref.decode()}: {s2} Cache-Control {_cc(h2)!r}")
    return out


def check(base: str) -> list[str]:
    out: list[str] = []
    for path in ("/health", "/readyz"):
        st, _, body = _get(base, path)
        if st != 200:
            out.append(f"{path}: {st} {body[:120]!r}")
        elif path == "/health" and b'"svg_logo": true' not in body and b'"svg_logo":true' not in body:
            out.append("/health: the container cannot rasterise SVG logos (svg_logo is not true)")
    st, hdr, body = _get(base, "/app")
    out.extend(_asset_checks(base, st, hdr, body))
    # the studio core script is served split out of the page as /app/studio.js?v=<hash>
    m = re.search(rb'src="(/app/studio\.js\?v=[0-9a-f]{16})"', body)
    core = _get(base, m.group(1).decode())[2] if m else body
    if st != 200 or b"help:'<circle" not in core:
        out.append(f"/app: {st}, help icon {'present' if b'help:' in core else 'missing'}")
    st, hdr, bundle = _get(base, "/app/extensions.js")
    if st != 200 or b"registerView({ id: 'help'" not in bundle:
        out.append(f"/app/extensions.js: {st}, Help view {'present' if b'help' in bundle else 'missing'}")
    # the Help view names its pictures as 'name.svg' and prefixes /static/help/ at run time
    pics = sorted(set(re.findall(rb"'((?:fb|ig|op)-[a-z0-9-]+\.(?:svg|png))'", bundle)))
    if len(pics) < 8:
        out.append(f"bundle references only {len(pics)} help pictures")
    for path in list(STATIC) + ["/static/help/" + p.decode() for p in pics]:
        st, hdr, body = _get(base, path)
        ctype = hdr.get("Content-Type", hdr.get("content-type", ""))
        want = {"css": "text/css", "svg": "image/svg+xml", "png": "image/png"}[path.rsplit(".", 1)[1]]
        if st != 200 or want not in ctype or not body:
            out.append(f"{path}: {st} {ctype!r} {len(body)} bytes")
        elif hdr.get("X-Content-Type-Options", hdr.get("x-content-type-options", "")).lower() != "nosniff":
            out.append(f"{path}: missing X-Content-Type-Options: nosniff")
    # anonymous callers never see a route exist or an env name: the gate answers 401
    for path, method in (("/settings", "POST"), ("/connections/facebook/config", "POST"), ("/account/export", "POST")):
        st, _, body = _get(base, path, method)
        if st != 401 or b"ADPILOT_" in body:
            out.append(f"{method} {path} anonymously: {st} {body[:80]!r} (expected a bare 401)")
    email, password = os.environ.get("ADPILOT_CHECK_EMAIL", ""), os.environ.get("ADPILOT_CHECK_PASSWORD", "")
    if email and password:
        out.extend(_signed_in_checks(base, email, password))
    else:
        print("note: ADPILOT_CHECK_EMAIL/ADPILOT_CHECK_PASSWORD not set — route checks that need a sign-in skipped")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    findings = check(argv[0].rstrip("/"))
    for f in findings:
        print("FINDING", f)
    print("ok" if not findings else f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
