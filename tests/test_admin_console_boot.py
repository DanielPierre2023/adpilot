"""The admin console (adpilot/api/admin.html) says *why* it cannot load instead of a
generic toast: a ``mfa_required`` refusal shows the blocking card with the server's
sentence and a link to Settings > Security; any other failure toasts the server's detail."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADMIN = ROOT / "adpilot" / "api" / "admin.html"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

_HARNESS = r"""
const fs = require('fs');
const [html, scenario] = [fs.readFileSync(process.argv[process.argv.length - 2], 'utf8'), JSON.parse(process.argv[process.argv.length - 1])];
const js = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).join('\n');
const els = {};
function el(id) {
  const cls = new Set(['hide']);
  return els[id] = els[id] || {id, value: '', textContent: '', innerHTML: '', disabled: false, style: {}, dataset: {}, attrs: {},
    classList: {add(c) { cls.add(c); }, remove(c) { cls.delete(c); }, toggle() {}, has(c) { return cls.has(c); }},
    setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {}, focus() {}};
}
const document = {getElementById: el, querySelectorAll: () => [], querySelector: () => null, addEventListener() {}};
async function fetch(path) {
  const r = scenario.responses[path] || {status: 404, body: {detail: 'not found'}};
  return {ok: r.status < 300, status: r.status, headers: {get: (k) => (r.headers || {})[k.toLowerCase()] || null},
          text: async () => JSON.stringify(r.body)};
}
const run = new Function('document', 'fetch', 'confirm', 'location', 'setTimeout', 'window', js);
run(document, fetch, () => true, {href: ''}, () => 0, {});
setTimeout(() => {
  const t = el('toast'), b = el('block');
  process.stdout.write(JSON.stringify({blocked: !b.classList.has('hide'), title: el('blockTitle').textContent,
    msg: el('blockMsg').textContent, link: el('blockLink').attrs.href || null, linkText: el('blockLink').textContent,
    toast: t.textContent, bad: t.style.background === '#C2453B', kpis: el('kpis').innerHTML}));
}, 20);
"""

ME = {"status": 200, "body": {"id": "u1", "email": "boss@x.com", "name": "Boss", "platformAdmin": True, "role": "owner"}}
MFA = {"status": 403, "headers": {"x-adpilot-code": "mfa_required"},
       "body": {"detail": "sign in with two-factor authentication to use the admin console "
                          "(set it up under Settings > Security)", "code": "mfa_required"}}


def _boot(responses):
    out = subprocess.run(["node", "-e", _HARNESS, str(ADMIN), json.dumps({"responses": responses})],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_mfa_required_shows_the_reason_and_the_way_to_fix_it():
    r = _boot({"/auth/me": ME, "/admin/api/overview": MFA})
    assert r["blocked"] is True
    assert r["title"] == "Two-factor sign-in required"
    assert "two-factor" in r["msg"] and "Settings > Security" in r["msg"]
    assert r["link"] == "/app#settings" and "Settings > Security" in r["linkText"]
    assert r["toast"] == ""


def test_mfa_required_is_recognised_from_the_header_alone():
    r = _boot({"/auth/me": ME, "/admin/api/overview": {**MFA, "body": {"detail": "two-factor needed"}}})
    assert r["blocked"] is True and r["msg"] == "two-factor needed"


def test_other_failures_show_the_servers_detail_not_a_generic_sentence():
    r = _boot({"/auth/me": ME, "/admin/api/overview": {"status": 503, "body": {"detail": "store unavailable"}}})
    assert r["blocked"] is False
    assert r["toast"] == "Could not load the console: store unavailable" and r["bad"]


def test_a_customer_owner_is_still_told_the_console_is_not_theirs():
    r = _boot({"/auth/me": {**ME, "body": {**ME["body"], "platformAdmin": False}}})
    assert r["blocked"] is True and "platform administrator only" in r["msg"] and r["link"] is None


def test_users_card_counts_a_missing_role_as_zero_not_undefined():
    # the overview reports roles as counted: "editor" may be absent and "member" is the same rank
    ov = {"status": 200, "body": {"users": {"total": 3, "by_role": {"owner": 1, "member": 2, "viewer": 0}},
                                  "accounts": {"total": 1, "by_plan": {}}, "revenue": {"mrr_eur": 0},
                                  "bugs": {"open": 0, "total": 0}}}
    r = _boot({"/auth/me": ME, "/admin/api/overview": ov})
    assert "undefined" not in r["kpis"] and "NaN" not in r["kpis"]
    assert "1 owner · 2 editor · 0 viewer" in r["kpis"]
    ov["body"]["users"] = {"total": 0}
    assert "0 owner · 0 editor · 0 viewer" in _boot({"/auth/me": ME, "/admin/api/overview": ov})["kpis"]
