"""SEC2-20: every page gets a per-response script nonce and enforces a CSP without
'unsafe-inline' (no page keeps inline handlers); other responses allow no inline script."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from adpilot import csp

PAGES = Path(__file__).resolve().parents[1] / "adpilot" / "api"
_INLINE_HANDLER = re.compile(r"""<[a-zA-Z][^<>]*?\son[a-z]+\s*=\s*["'`$\\]|(?:href|src|action)\s*=\s*["'`]?\s*javascript:""",
                             re.IGNORECASE)


def _client():
    from adpilot.api.app import app

    return TestClient(app)


def _nonce(policy: str) -> str:
    m = re.search(r"'nonce-([A-Za-z0-9_-]+)'", policy)
    assert m, policy
    return m.group(1)


def test_no_page_has_inline_handlers():
    for f in sorted(PAGES.glob("*.html")):
        html = f.read_text(encoding="utf-8")
        assert not _INLINE_HANDLER.search(html), f"{f.name} has an inline handler or javascript: URL"


def test_pages_enforce_a_nonce_policy_without_unsafe_inline():
    c = _client()
    seen = set()
    for path in ("/", "/docs", "/help", "/app", "/admin"):
        r = c.get(path)
        assert r.status_code == 200
        assert "content-security-policy-report-only" not in r.headers
        pol = r.headers["content-security-policy"]
        script_src = [d for d in pol.split(";") if d.strip().startswith("script-src ")][0]
        assert "'unsafe-inline'" not in script_src and "script-src-attr 'none'" in pol
        n = _nonce(pol)
        seen.add(n)
        tags = re.findall(r"<script[^>]*>", r.text, re.IGNORECASE)
        # /docs and /help have no script at all; the other pages do, each with the nonce
        assert bool(tags) == (path not in ("/docs", "/help"))
        assert all(f'nonce="{n}"' in t for t in tags)
    assert len(seen) == 5                                     # fresh nonce per response


def test_api_responses_get_the_default_policy_without_inline_script():
    r = _client().get("/health")
    assert r.headers["content-security-policy"] == csp.DEFAULT
    script_src = [d for d in csp.DEFAULT.split(";") if d.strip().startswith("script-src ")][0]
    assert script_src.strip() == "script-src 'self'"
