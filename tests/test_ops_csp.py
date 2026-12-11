"""SEC2-20: pages get a per-response script nonce; pages without inline handlers
enforce a CSP without 'unsafe-inline'; the rest report violations of it."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from adpilot import csp

PAGES = Path(__file__).resolve().parents[1] / "adpilot" / "api"
_INLINE_HANDLER = re.compile(r"""<[^>]+\son[a-z]+\s*=|javascript:""", re.IGNORECASE)


def _client():
    from adpilot.api.app import app

    return TestClient(app)


def _nonce(policy: str) -> str:
    m = re.search(r"'nonce-([A-Za-z0-9_-]+)'", policy)
    assert m, policy
    return m.group(1)


def test_strict_pages_have_no_inline_handlers():
    for name in sorted(csp.STRICT_PAGES):
        html = (PAGES / name).read_text(encoding="utf-8")
        assert not _INLINE_HANDLER.search(html), f"{name} has an inline handler or javascript: URL"


def test_public_pages_enforce_a_nonce_policy_without_unsafe_inline():
    c = _client()
    seen = set()
    for path in ("/", "/docs", "/help"):
        r = c.get(path)
        assert r.status_code == 200
        pol = r.headers["content-security-policy"]
        script_src = [d for d in pol.split(";") if d.strip().startswith("script-src ")][0]
        assert "'unsafe-inline'" not in script_src and "script-src-attr 'none'" in pol
        n = _nonce(pol)
        seen.add(n)
        tags = re.findall(r"<script[^>]*>", r.text, re.IGNORECASE)
        assert tags and all(f'nonce="{n}"' in t for t in tags)
    assert len(seen) == 3                                     # fresh nonce per response


def test_studio_and_admin_report_the_strict_policy():
    c = _client()
    for path in ("/app", "/admin"):
        r = c.get(path)
        assert "'unsafe-inline'" in r.headers["content-security-policy"]       # still compatible
        ro = r.headers["content-security-policy-report-only"]
        n = _nonce(ro)
        assert "script-src-attr 'none'" in ro and f'nonce="{n}"' in r.text


def test_strict_all_switch(monkeypatch):
    monkeypatch.setenv("ADPILOT_CSP_STRICT_ALL", "1")
    r = _client().get("/app")
    assert "content-security-policy-report-only" not in r.headers
    assert "'unsafe-inline'" not in [d for d in r.headers["content-security-policy"].split(";")
                                     if d.strip().startswith("script-src ")][0]


def test_api_responses_keep_the_default_policy():
    r = _client().get("/health")
    assert r.headers["content-security-policy"] == csp.COMPAT.replace(
        "connect-src 'self'; script-src 'self' 'unsafe-inline'", "script-src 'self' 'unsafe-inline'; connect-src 'self'")
