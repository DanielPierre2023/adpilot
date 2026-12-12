"""Admin console: the "Mark verified" action for custom domains.

POST /admin/api/domains/{hostname}/verify had no button. The console now has a
Custom domains panel: the platform admin types a hostname, confirms, and the
hostname is sent URL-encoded; whatever the server returns is escaped.
The script runs in node against a stub DOM with fetch and confirm mocked.
"""
import json
import re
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
  const ls = {};
  return els[id] = els[id] || {id, value: '', textContent: '', innerHTML: '', disabled: false, style: {}, dataset: {},
    classList: {add() {}, remove() {}, toggle() {}}, focused: false, focus() { this.focused = true; },
    addEventListener(t, fn) { (ls[t] = ls[t] || []).push(fn); }, _fire(t, ev) { return Promise.all((ls[t] || []).map(f => f(ev))); }};
}
const document = {getElementById: el, querySelectorAll: () => [], querySelector: () => null, addEventListener() {}};
const calls = [], toasts = [], confirms = [];
async function fetch(path, o) {
  calls.push({path, method: (o || {}).method, body: (o || {}).body});
  if (path === '/auth/me') return {ok: false, status: 401, text: async () => '{"detail":"no session"}'};
  const r = scenario.response;
  return {ok: r.status < 300, status: r.status, text: async () => JSON.stringify(r.body)};
}
const win = {location: {href: ''}};
const run = new Function('document', 'fetch', 'confirm', 'location', 'setTimeout', 'window', js +
  '\n;return {toastFn: (m, b) => toast(m, b)};');
const confirmFn = (m) => { confirms.push(m); return scenario.confirm; };
run(document, fetch, confirmFn, win.location, () => 0, win);
(async () => {
  await new Promise(r => setImmediate(r));
  el('domHost').value = scenario.host;
  let prevented = false;
  await el('domForm')._fire('submit', {preventDefault() { prevented = true; }});
  await new Promise(r => setImmediate(r));
  const t = el('toast');
  process.stdout.write(JSON.stringify({calls: calls.filter(c => c.path !== '/auth/me'), confirms, prevented,
    result: el('domResult').innerHTML, toast: t.textContent, bad: t.style.background === '#C2453B',
    disabled: el('domVerifyBtn').disabled, focused: el('domHost').focused, value: el('domHost').value}));
})();
"""


def _run(host, confirm=True, response=None):
    scenario = {"host": host, "confirm": confirm,
                "response": response or {"status": 200, "body": {"hostname": host, "verified": True}}}
    out = subprocess.run(["node", "-e", _HARNESS, str(ADMIN), json.dumps(scenario)],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_accounts_view_has_a_custom_domains_panel_with_a_mark_verified_button():
    html = ADMIN.read_text(encoding="utf-8")
    view = html[html.index('id="v-accounts"'):html.index('id="v-subs"')]
    assert "Custom domains" in view
    assert re.search(r'<form[^>]*id="domForm"', view)
    assert re.search(r'<input[^>]*id="domHost"', view)
    assert re.search(r'<button[^>]*type="submit"[^>]*id="domVerifyBtn"[^>]*>Mark verified</button>', view)
    panel = view[view.index("Custom domains"):]
    assert not re.search(r"\son[a-z]+\s*=", panel), "no inline event handlers (CSP)"
    assert 'aria-live="polite"' in panel


def test_confirmed_hostname_is_normalised_encoded_and_posted_to_the_admin_route():
    r = _run("  HTTPS://Review.Client-Brand.com./  ", response={"status": 200, "body": {
        "hostname": "review.client-brand.com", "verified": True, "status": "active", "sslStatus": "active"}})
    assert r["prevented"]
    assert len(r["confirms"]) == 1 and "review.client-brand.com" in r["confirms"][0]
    assert r["calls"] == [{"path": "/admin/api/domains/review.client-brand.com/verify", "method": "POST", "body": "{}"}]
    assert "<b>review.client-brand.com</b>" in r["result"] and ">verified<" in r["result"]
    assert "status active · SSL active" in r["result"]
    assert r["toast"] == "review.client-brand.com marked verified" and not r["bad"]
    assert r["value"] == "" and r["disabled"] is False


def test_cancelling_the_confirm_sends_nothing():
    r = _run("review.client.com", confirm=False)
    assert len(r["confirms"]) == 1
    assert r["calls"] == [] and r["result"] == ""


@pytest.mark.parametrize("host", ["", "not a host", "../../admin", "review.client.com/../x", "10.0.0.1",
                                  "a..b.com", "-bad.example.com", "x" * 250 + ".com"])
def test_an_invalid_hostname_never_reaches_the_confirm_or_the_server(host):
    r = _run(host)
    assert r["confirms"] == [] and r["calls"] == []
    assert r["bad"] and "hostname" in r["toast"] and r["focused"]


def test_values_from_the_server_are_escaped():
    evil = '<img src=x onerror=alert(1)>'
    r = _run("review.client.com", response={"status": 200, "body": {
        "hostname": evil + ".com", "verified": True, "status": '"><script>x</script>', "sslStatus": "<b>active</b>"}})
    assert "<img" not in r["result"] and "<script" not in r["result"] and "<b>active" not in r["result"]
    assert "&lt;img src=x onerror=alert(1)&gt;.com" in r["result"]
    assert "&lt;script&gt;" in r["result"] and "&lt;b&gt;active&lt;/b&gt;" in r["result"]


def test_a_server_error_is_shown_and_the_button_comes_back():
    r = _run("review.client.com", response={"status": 404, "body": {"detail": "unknown hostname"}})
    assert r["toast"] == "unknown hostname" and r["bad"]
    assert r["result"] == "" and r["disabled"] is False and r["value"] == "review.client.com"
