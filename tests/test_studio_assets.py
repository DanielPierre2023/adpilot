"""The studio loads fast and never mixes stale assets (adpilot/assets.py,
adpilot/api/routes_static.py, adpilot/api/studio_page.py):

* every CSS/JS the studio loads is referenced with a content-hash ``?v=``; the current
  version is immutable-cached, an old or missing one revalidates (no-cache + ETag),
* /app is small: the big inline <style>/<script> of studio.html are served as
  /app/studio.css and /app/studio.js (byte-identical to the source blocks), script order
  is kept and the CSP stays strict,
* a signed-in /app embeds the boot payload (/auth/me + /brands), JSON-escaped, never
  cached (no-store, private, Vary: Cookie),
* GET /publish/attention gives the bell's three counts in one call.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adpilot import assets, csp

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
EXT = ROOT / "adpilot" / "api" / "static" / "ext"
IMMUTABLE = "public, max-age=31536000, immutable"
_V = re.compile(r"\?v=([0-9a-f]{16})")


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_OPEN_SIGNUP", "1")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import users

    users.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def _signup(c, email="owner@example.com"):
    r = c.post("/auth/signup", json={"email": email, "password": "assets-pass-12345", "name": "Ana",
                                     "consent": True})
    assert r.status_code == 200, r.text
    return r.json()


def _boot(html: str):
    m = re.search(r'<script[^>]*id="apBoot"[^>]*>(.*?)</script>', html, re.DOTALL)
    return json.loads(m.group(1)) if m else None


# ---- asset versioning ------------------------------------------------------------------


def test_versions_are_content_hashes_and_follow_the_file(tmp_path, monkeypatch):
    d = tmp_path / "static"
    d.mkdir()
    f = d / "a.css"
    f.write_text("body{color:red}")
    monkeypatch.setattr(assets, "STATIC_DIR", d.resolve())
    v1 = assets.version("a.css")
    assert v1 == assets.digest(b"body{color:red}")[0] and len(v1) == 16
    f.write_text("body{color:blue}!")            # new bytes (and size) -> new version
    v2 = assets.version("a.css")
    assert v2 != v1 and v2 == assets.digest(b"body{color:blue}!")[0]
    assert assets.url("a.css") == f"/static/a.css?v={v2}"
    assert assets.version("missing.css") is None and assets.url("missing.css") == "/static/missing.css"
    for bad in ("../x.css", "/etc/passwd", "a/../../x.css", ".hidden.css", "a\\b.css", "x.exe"):
        assert assets.version(bad) is None


def test_stamp_versions_static_css_and_js_refs_only():
    v = assets.version("fonts/fonts.css")
    html = ('<link rel="stylesheet" href="/static/fonts/fonts.css">'
            '<script src="/static/landing.js"></script><img src="/static/landing/og.png">'
            '<link href="/static/nope.css">')
    out = assets.stamp(html)
    assert f'href="/static/fonts/fonts.css?v={v}"' in out
    assert f'src="/static/landing.js?v={assets.version("landing.js")}"' in out
    assert 'src="/static/landing/og.png"' in out          # images: unversioned (long max-age)
    assert 'href="/static/nope.css"' in out              # unknown file: left alone
    assert assets.stamp(out) == out                       # idempotent


def test_static_current_version_is_immutable_others_revalidate(client):
    v = assets.version("video-editor.css")
    r = client.get(f"/static/video-editor.css?v={v}")
    assert r.status_code == 200 and r.headers["cache-control"] == IMMUTABLE
    for url in ("/static/video-editor.css", "/static/video-editor.css?v=0000000000000000",
                "/static/video-editor.css?v=garbage"):
        r2 = client.get(url)
        assert r2.status_code == 200 and r2.headers["cache-control"] == "no-cache", url
        assert r2.headers["etag"] == r.headers["etag"]
    assert client.get("/static/video-editor.css", headers={"If-None-Match": r.headers["etag"]}).status_code == 304
    font = client.get("/static/fonts/archivo-latin-wght-normal.woff2")
    assert font.headers["cache-control"] == "public, max-age=31536000"
    img = client.get("/static/landing/og.png")
    assert img.status_code == 200 and img.headers["cache-control"] == "public, max-age=2592000"
    assert client.get("/static/../app.py").status_code == 404


def test_extension_bundle_is_versioned(client):
    from adpilot.api import routes_static

    body, ver, tag = routes_static.extensions_bundle()
    r = client.get(f"/app/extensions.js?v={ver}")
    assert r.headers["cache-control"] == IMMUTABLE and r.content == body and r.headers["etag"] == tag
    assert client.get("/app/extensions.js").headers["cache-control"] == "no-cache"
    assert client.get("/app/extensions.js", headers={"If-None-Match": tag}).status_code == 304


def test_the_bundle_version_changes_when_an_extension_changes(tmp_path, monkeypatch):
    from adpilot.api import routes_static

    d = tmp_path / "ext"
    d.mkdir()
    (d / "10-a.js").write_text("var a=1;")
    monkeypatch.setattr(routes_static, "EXT_DIR", d)
    v1 = routes_static.extensions_version()
    (d / "20-b.js").write_text("var b=2;")
    v2 = routes_static.extensions_version()
    assert v1 != v2 and b"var b=2;" in routes_static.extensions_bundle()[0]


def test_every_extension_injects_its_stylesheet_through_csshref():
    for f in sorted(EXT.glob("*.js")):
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\.href\s*=\s*([^;]*'/static/[^']+\.css'[^;]*);", src):
            assert "AP.cssHref(" in m.group(1), f"{f.name}: {m.group(0)[:120]}"


# ---- the split studio page -------------------------------------------------------------


def test_app_is_small_and_the_big_blocks_are_served_as_files(client):
    src = STUDIO.read_text(encoding="utf-8")
    big_style = max(re.findall(r"<style>(.*?)</style>", src, re.DOTALL), key=len)
    big_script = max(re.findall(r"<script>(.*?)</script>", src, re.DOTALL), key=len)
    r = client.get("/app")
    html = r.text
    assert len(r.content) < 80_000, len(r.content)        # was ~570 KB with everything inline
    assert big_script[:200] not in html and big_style[:200] not in html
    css_v = re.search(r'href="/app/studio\.css\?v=([0-9a-f]{16})"', html).group(1)
    js_v = re.search(r'src="/app/studio\.js\?v=([0-9a-f]{16})"', html).group(1)
    css, js = client.get(f"/app/studio.css?v={css_v}"), client.get(f"/app/studio.js?v={js_v}")
    assert css.headers["cache-control"] == IMMUTABLE and js.headers["cache-control"] == IMMUTABLE
    assert css.text == big_style and js.text == big_script
    assert css.headers["content-type"].startswith("text/css")
    assert js.headers["content-type"].startswith("text/javascript")
    assert client.get("/app/studio.js").headers["cache-control"] == "no-cache"
    assert client.get("/app/studio.js?v=0000000000000000").headers["cache-control"] == "no-cache"


def test_script_order_theme_prepaint_preloads_and_csp(client):
    r = client.get("/app")
    html = r.text
    head, body = html.split("</head>", 1)
    # the pre-paint theme script stays inline, first, before any stylesheet (no flash)
    first = re.search(r"<script nonce=\"[^\"]+\">(.*?)</script>", head, re.DOTALL)
    assert "adpilot.theme" in first.group(1) and first.start() < head.index('rel="stylesheet"')
    # stylesheets before the preloads; studio.js then extensions.js, both blocking, at the end
    assert head.index('href="/app/studio.css?v=') < head.index('rel="preload"')
    srcs = re.findall(r'<script[^>]*\ssrc="([^"]+)"[^>]*>', body)
    assert [s.split("?")[0] for s in srcs] == ["/app/studio.js", "/app/extensions.js"]
    assert all(_V.search(s) for s in srcs)
    assert not re.search(r"<script[^>]*\s(?:defer|async)\b", body)
    for s in srcs:
        assert f'rel="preload" href="{s}" as="script"' in head
    assert 'href="/static/fonts/archivo-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin' in head
    assert re.search(r'href="/static/fonts/fonts\.css\?v=[0-9a-f]{16}"', head)
    amap = json.loads(re.search(r'id="apAssets">(.*?)</script>', head, re.DOTALL).group(1))
    assert amap["/static/video-editor.css"] == assets.version("video-editor.css")
    assert amap["/static/ext/60-intelligence.css"] == assets.version("ext/60-intelligence.css")
    # CSP: strict, every inline script carries the response nonce
    pol = r.headers["content-security-policy"]
    nonce = re.search(r"'nonce-([^']+)'", pol).group(1)
    assert "'unsafe-inline'" not in pol.split("script-src", 1)[1].split(";")[0]
    for tag in re.findall(r"<script\b[^>]*>", html):
        assert f'nonce="{nonce}"' in tag, tag


def test_anonymous_app_has_no_boot_data(client):
    r = client.get("/app")
    assert _boot(r.text) is None
    assert r.headers["cache-control"] == "no-cache" and r.headers["vary"] == "Cookie"
    client.cookies.set("adpilot_session", "not-a-valid-token")
    r2 = client.get("/app")
    assert _boot(r2.text) is None and r2.headers["cache-control"] == "no-cache"


def test_signed_in_app_embeds_me_and_brands_and_is_never_cached(client):
    _signup(client)
    assert client.post("/brands", json={"name": "Northwind", "slug": "northwind",
                                        "url": "https://northwind.example"}).status_code == 200
    r = client.get("/app")
    boot = _boot(r.text)
    assert boot == {"me": client.get("/auth/me").json(), "brands": client.get("/brands").json()}
    assert any(b["slug"] == "northwind" for b in boot["brands"])
    assert r.headers["cache-control"] == "no-store, private" and r.headers["vary"] == "Cookie"
    assert "token" not in json.dumps(boot["me"]).lower()


def test_boot_data_cannot_break_out_of_its_script_block(client):
    _signup(client)
    evil = "</script><script>alert(1)</script><!-- &  "
    assert client.post("/brands", json={"name": evil, "slug": "evil", "url": "https://evil.example"}).status_code == 200
    html = client.get("/app").text
    block = re.search(r'id="apBoot">(.*?)</script>', html, re.DOTALL).group(1)
    assert "<" not in block and ">" not in block and "&" not in block and " " not in block
    assert any(b["name"] == evil for b in json.loads(block)["brands"])
    assert html.count("<script>alert(1)") == 0


def test_json_for_html_escapes():
    from adpilot.api.studio_page import json_for_html

    s = json_for_html({"a": "</script><!--&  "})
    assert json.loads(s) == {"a": "</script><!--&  "}
    assert not re.search("[<>&  ]", s)


def test_app_pages_csp_helper_versions_static_refs(client):
    html = client.get("/help").text
    assert re.search(r'href="/static/kb\.css\?v=[0-9a-f]{16}"', html)
    assert csp.page_response('<link rel="stylesheet" href="/static/kb.css">', "x").body.decode().count("?v=") == 1


def test_studio_source_uses_the_boot_payload_and_one_bell_call():
    src = STUDIO.read_text(encoding="utf-8")
    assert "bootTake('me')" in src and "bootTake('brands')" in src
    assert "api('/publish/attention'" in src
    assert "'/publish/posts?status='" not in src                    # the three bell queries are gone
    assert "cssHref:cssHref" in src


# ---- the bell in one call --------------------------------------------------------------


def test_publish_attention_counts_match_the_three_queries(client):
    from datetime import datetime, timedelta, timezone

    me = _signup(client)
    aid = me.get("accountId") or me.get("account_id")
    from adpilot.publish import scheduler

    now = datetime.now(timezone.utc)
    for st, days in (("awaiting_approval", 3), ("awaiting_approval", -40), ("failed", -2), ("failed", -30),
                     ("needs_reconnect", -1), ("scheduled", 2)):
        scheduler.save_post({"accountId": aid, "brand": "b", "platform": "x", "caption": "c", "status": st,
                             "scheduled_for": (now + timedelta(days=days)).isoformat()})
    r = client.get("/publish/attention")
    assert r.status_code == 200
    since = (now - timedelta(days=14)).isoformat()
    want = {
        "awaiting_approval": len(client.get("/publish/posts?status=awaiting_approval").json()["posts"]),
        "failed": len(client.get("/publish/posts", params={"status": "failed", "start": since}).json()["posts"]),
        "needs_reconnect": len(client.get("/publish/posts?status=needs_reconnect").json()["posts"]),
    }
    assert r.json() == want == {"awaiting_approval": 2, "failed": 1, "needs_reconnect": 1}


def test_publish_attention_needs_a_session(client):
    _signup(client)
    client.cookies.clear()
    assert client.get("/publish/attention").status_code == 401


def test_help_pictures_are_versioned_so_a_new_screenshot_is_never_stale(client):
    """Audit: Help pictures were loaded as /static/help/<name> with no version and an
    unversioned picture is cached for 30 days, so a replaced screenshot could stay stale
    for a month. The asset map carries their content hash and 95-help.js asks for the
    versioned URL (immutable-cached; a new picture means a new URL)."""
    amap = assets.asset_map()
    pics = sorted(p for p in (ROOT / "adpilot/api/static/help").rglob("*") if p.is_file()
                  and p.suffix.lower() in assets.HELP_PICTURES)
    assert pics
    for p in pics:
        rel = p.relative_to(ROOT / "adpilot/api/static").as_posix()
        assert amap["/static/" + rel] == assets.version(rel), rel
    html = client.get("/app").text
    embedded = json.loads(re.search(r'id="apAssets">(.*?)</script>', html, re.DOTALL).group(1))
    assert embedded == amap
    one = "/static/" + pics[0].relative_to(ROOT / "adpilot/api/static").as_posix()
    r = client.get(f"{one}?v={amap[one]}")
    assert r.status_code == 200 and r.headers["cache-control"] == IMMUTABLE
    js = (EXT / "95-help.js").read_text(encoding="utf-8")
    assert "AP.assetHref" in js and "ver('/static/help/'" in js
    assert "AP.safeUrl('/static/help/'" not in js                      # every picture URL goes through ver()
    assert "assetHref:cssHref" in STUDIO.read_text(encoding="utf-8")
