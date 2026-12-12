"""Every HTML page the app serves runs under a CSP without 'unsafe-inline' for scripts:
each inline <script> is authorised by the response's nonce (or a hash in the policy),
inline event handlers and javascript: URLs are refused (script-src-attr 'none') and
none remain in the markup — neither in the static HTML nor in markup the page's
scripts build."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adpilot import csp

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "adpilot" / "api"

# every route that answers with an HTML page
PAGES = ["/", "/app", "/admin", "/docs", "/help", "/review", "/privacy", "/terms",
         "/legal", "/cookies", "/accessibility", "/withdraw", "/report",
         "/meta/data-deletion/status"]

# an inline handler attribute inside markup a script builds: <tag ... onclick="...">
_HANDLER_IN_MARKUP = re.compile(r"""<[a-zA-Z][^<>]*?\son[a-z]+\s*=\s*["'`$\\]""")
_JS_URL = re.compile(r"""(?:href|src|action|formaction)\s*=\s*["'`]?\s*javascript:""", re.IGNORECASE)


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def _directives(policy: str) -> dict:
    out = {}
    for part in policy.split(";"):
        bits = part.split()
        if bits:
            out[bits[0].lower()] = bits[1:]
    return out


class _Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts: list[tuple[dict, str]] = []
        self.handlers: list[str] = []
        self._cur = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k, v in attrs:
            if k.lower().startswith("on"):
                self.handlers.append(f"<{tag} {k}=...>")
            if k.lower() in ("href", "src", "action", "formaction") and (v or "").strip().lower().startswith("javascript:"):
                self.handlers.append(f"<{tag} {k}=javascript:...>")
        if tag == "script":
            self._cur = (a, [])

    def handle_data(self, data):
        if self._cur is not None:
            self._cur[1].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._cur is not None:
            self.scripts.append((self._cur[0], "".join(self._cur[1])))
            self._cur = None


def _check_page(r, path):
    assert r.status_code == 200, path
    assert r.headers["content-type"].startswith("text/html"), path
    pol = r.headers["content-security-policy"]
    assert "content-security-policy-report-only" not in r.headers, path
    d = _directives(pol)
    script_src = d.get("script-src")
    assert script_src is not None, f"{path}: no script-src"
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src, f"{path}: {script_src}"
    assert d.get("script-src-attr") == ["'none'"], f"{path}: inline handlers not refused"
    nonces = {s[len("'nonce-"):-1] for s in script_src if s.startswith("'nonce-")}
    hashes = {s for s in script_src if s.startswith("'sha256-")}
    p = _Scripts()
    p.feed(r.text)
    assert not p.handlers, f"{path}: inline handlers {p.handlers}"
    for attrs, body in p.scripts:
        if "src" in attrs:
            src = attrs["src"] or ""
            assert src.startswith("/") and not src.startswith("//"), f"{path}: external script {src}"
            continue
        ok = (attrs.get("nonce") in nonces) or (csp.script_hash(body) in hashes)
        assert ok, f"{path}: an inline script is not allowed by the policy"
    return pol


def test_every_served_page_has_no_unsafe_inline_and_every_inline_script_is_allowed(client):
    seen = {}
    for path in PAGES:
        seen[path] = _check_page(client.get(path), path)
    # the pages with inline scripts got a nonce, fresh per response
    for path in ("/", "/app", "/admin", "/docs", "/help"):
        assert "'nonce-" in seen[path], path
    assert len({seen[p] for p in ("/", "/app", "/admin", "/docs", "/help")}) == 5
    assert _check_page(client.get("/app"), "/app") != seen["/app"]


def test_non_page_responses_allow_no_inline_script(client):
    for path in ("/health", "/static/landing-pricing.js", "/app/extensions.js"):
        r = client.get(path)
        d = _directives(r.headers["content-security-policy"])
        assert d["script-src"] == ["'self'"] and d["script-src-attr"] == ["'none'"], path
    assert "'unsafe-inline'" not in " ".join(_directives(csp.DEFAULT)["script-src"])


def _sources():
    files = sorted(API.glob("*.html")) + sorted((API / "static").rglob("*.js"))
    assert len(files) > 8
    return files


def test_no_inline_handler_remains_in_any_page_or_script_source():
    bad = []
    for f in _sources():
        text = f.read_text(encoding="utf-8")
        for m in _HANDLER_IN_MARKUP.finditer(text):
            bad.append(f"{f.name}: {m.group(0)[:80]}")
        for m in _JS_URL.finditer(text):
            bad.append(f"{f.name}: {m.group(0)[:80]}")
        if re.search(r"setAttribute\(\s*['\"]on[a-z]+", text):
            bad.append(f"{f.name}: setAttribute('on…')")
    assert not bad, bad


def test_no_eval_like_calls_in_page_scripts():
    """The strict policy has no 'unsafe-eval': eval / new Function / string timers would break."""
    bad = []
    for f in _sources():
        text = f.read_text(encoding="utf-8")
        for pat in (r"\beval\s*\(", r"\bnew\s+Function\s*\(", r"\bset(?:Timeout|Interval)\s*\(\s*['\"`]"):
            if re.search(pat, text):
                bad.append(f"{f.name}: {pat}")
    assert not bad, bad


def test_handler_detector_catches_the_admin_markup_that_was_removed():
    """The detector finds the shapes the admin console used before the delegation rewrite."""
    old = """<select class="sel" onchange="setRole('${esc(u.id)}',this.value)">"""
    assert _HANDLER_IN_MARKUP.search(old)
    assert _HANDLER_IN_MARKUP.search("""<a onclick="logout()">""")
    assert not _HANDLER_IN_MARKUP.search("r.onload=()=>res(r.result); if(a<b){x.onclick=f}")
    assert not _HANDLER_IN_MARKUP.search('<button data-act="logout">')


def test_script_hash_matches_the_csp_algorithm():
    # CSP3 example: sha256 of "alert('Hello, world.');"
    assert csp.script_hash("alert('Hello, world.');") == "'sha256-qznLcsROx4GACP2dm0UCKCzCG+HiZ1guq6ZZDob/Tng='"
    assert csp.inline_script_hashes("<script>a()</script><script src='/x.js'></script>") == [csp.script_hash("a()")]
