"""Publish sheet regressions found by the browser e2e pass (run under node with the
small fake DOM, against the real adpilot/api/static/ext/40-publish.js):

* a partner-gated destination (Snapchat before Snap approved the app) said nothing and
  offered "Reconnect", which cannot help; it now says it needs the network's approval;
* with "Publish all variants" ticked (the More options default) and only networks no
  variant is for (e.g. Reddit), the sheet said "Choose at least one destination" although
  one was chosen; it now says no variant is for those networks;
* a refused publish shown in the sheet stayed in the language it was refused in; it now
  follows a language switch;
* "Publish all" stopped by the overage spending cap said "did not fit your plan's
  publishing limit"; it now names the overage cap.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "adpilot" / "api" / "static" / "ext" / "40-publish.js"
FAKE = Path(__file__).resolve().parent / "studio_fake_dom.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

HEAD = r"""
const {makeDom, byText} = require(FAKE);
const document = makeDom(); global.document = document;
const rec = {calls: [], toasts: [], handlers: {}};
let LOCALE = 'en';
const DICT = {
  en: {'net.approval.snapchat': 'Needs Snap partner approval', 'err.code.quota_exceeded': 'You have used this period\'s allowance.'},
  ro: {'net.approval.snapchat': 'Necesită aprobarea Snap ca partener', 'err.code.quota_exceeded': 'Ai folosit alocarea acestei perioade.'},
};
const t = k => (DICT[LOCALE] && DICT[LOCALE][k]) || k;
const R = {
  'GET /publish/specs': {networks: {meta: {formats: ['post']}, reddit: {formats: ['post']}, snapchat: {formats: ['story']}}},
  'GET /publish/destinations': {destinations: [
      {id: 'meta:1', platform: 'meta', name: 'Acme Page', usable: true, availability: 'available'},
      {id: 'reddit:u_acme', platform: 'reddit', name: 'u/acme', usable: true, availability: 'available'},
      {id: 'snapchat:p1', platform: 'snapchat', name: 'Acme Snap', usable: false, availability: 'approval_required',
       availability_note: 'Needs Snap partner approval: ...'}]},
  'POST /publish/preview': {ok: true, destinations: []},
};
let refuse = false;
const AP = {
  esc: s => String(s), t: t, safeUrl: u => u,
  toast: (m, bad) => rec.toasts.push((bad ? '!' : '') + (m && typeof m === 'object' ? m.message : m)),
  // like the studio: a coded error's message is rebuilt in the current language
  errMsg: e => (e && e.code && t('err.code.' + e.code) !== 'err.code.' + e.code) ? t('err.code.' + e.code) : (e && e.message),
  i18n: {add: () => {}, locale: () => LOCALE},
  on: (ev, fn) => { (rec.handlers[ev] = rec.handlers[ev] || []).push(fn); }, registerView: () => true,
  registerSettingsPanel: () => true,
  api: (path, opts) => {
    opts = opts || {};
    const method = (opts.method || 'GET').toUpperCase();
    rec.calls.push({method, path, body: opts.body === undefined ? null : JSON.parse(JSON.stringify(opts.body))});
    if (method === 'POST' && path === '/publish') {
      if (refuse) return Promise.reject(Object.assign(new Error(t('err.code.quota_exceeded')), {status: 402, code: 'quota_exceeded'}));
      return Promise.resolve({posts: opts.body.destinations.map(d => ({id: 'x' + d, platform: d.split(':')[0], status: 'posted'}))});
    }
    const r = R[method + ' ' + path.split('?')[0]];
    return r === undefined ? Promise.reject(new Error('no stub ' + path)) : Promise.resolve(JSON.parse(JSON.stringify(r)));
  },
};
global.window = {AdPilot: AP, location: {origin: 'https://app.test', search: '', pathname: '/app', hash: '', href: ''},
  history: {replaceState: () => {}}, innerWidth: 1200, crypto: require('crypto').webcrypto};
const wait = (ms) => new Promise(r => setTimeout(r, ms || 0));
require(EXT);
const W = window, out = {};
const sheetOf = () => { const s = document.body.querySelectorAll('.appub-sheet'); return s[s.length - 1]; };
const rowOf = (sh, name) => sh.querySelectorAll('.appub-dest').filter(r => r.textContent.indexOf(name) >= 0)[0];
const boxIn = row => row.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox')[0];
const closeAll = () => document.body.querySelectorAll('.appub-ov').forEach(o => document.body.removeChild(o));
const fb = {platform: 'meta', ad_copy: {headline: 'FB', primary_text: 'one', extra: {}}};
const fb2 = {platform: 'meta', ad_copy: {headline: 'FB2', primary_text: 'two', extra: {}}};
"""


def _node(tmp_path, body: str) -> dict:
    f = tmp_path / "drive.js"
    f.write_text(f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + HEAD + body, encoding="utf-8")
    r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@needs_node
def test_a_gated_destination_says_it_needs_approval_instead_of_offering_reconnect(tmp_path):
    res = _node(tmp_path, r"""
(async () => {
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'x', media: [], variants: [fb], kind: 'variant'});
  await wait(300);
  const row = rowOf(sheetOf(), 'Acme Snap');
  out.disabled = boxIn(row).disabled;
  out.text = row.textContent;
  out.reconnect = byText(row, 'pub.reconnect').length;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert res["disabled"] is True
    assert "Needs Snap partner approval" in res["text"]
    assert res["reconnect"] == 0


@needs_node
def test_all_variants_with_only_networks_no_variant_is_for_says_so(tmp_path):
    res = _node(tmp_path, r"""
(async () => {
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'FB\n\none', media: [], variants: [fb, fb2],
                         kind: 'variant', all: true});
  await wait(300);
  let sh = sheetOf();
  const rd = boxIn(rowOf(sh, 'u/acme')); rd.checked = true; rd.dispatch('change');     // Reddit only
  sh = sheetOf();
  out.allTicked = sh.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox').slice(-1)[0].checked;
  sh.querySelector('.appub-foot').childNodes[1].click();
  await wait(50);
  out.toasts = rec.toasts.slice();
  out.posts = rec.calls.filter(c => c.method === 'POST' && c.path === '/publish').length;
  // nothing picked at all: still "choose a destination"
  closeAll(); rec.toasts.length = 0;
  R['GET /publish/destinations'].destinations.forEach(d => { d.last_used = false; });
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'FB', media: [], variants: [fb, fb2], kind: 'variant', all: true});
  await wait(300);
  sheetOf().querySelector('.appub-foot').childNodes[1].click();
  await wait(50);
  out.none = rec.toasts.slice();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert res["allTicked"] is True and res["posts"] == 0
    assert res["toasts"] == ["!pub.noVariantForDest"]
    assert res["none"] == ["!pub.pickDest"]


@needs_node
def test_a_refusal_in_the_sheet_follows_a_language_switch(tmp_path):
    res = _node(tmp_path, r"""
(async () => {
  refuse = true; LOCALE = 'ro';
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'x', media: [], variants: [fb], kind: 'variant'});
  await wait(300);
  const sh = sheetOf();
  const pg = boxIn(rowOf(sh, 'Acme Page')); pg.checked = true; pg.dispatch('change');
  sheetOf().querySelector('.appub-foot').childNodes[1].click();
  await wait(50);
  const err = () => sheetOf().querySelectorAll('.appub-res .error').map(e => e.textContent);
  out.ro = err();
  LOCALE = 'en'; (rec.handlers['locale:changed'] || []).forEach(fn => fn('en'));
  out.en = err();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert res["ro"] == ["Ai folosit alocarea acestei perioade."]
    assert res["en"] == ["You have used this period's allowance."]


@needs_node
def test_publish_all_stopped_by_the_overage_cap_names_the_cap(tmp_path):
    res = _node(tmp_path, r"""
const toasts = document.createElement('div'); toasts.setAttribute('id', 'toasts'); document.body.appendChild(toasts);
let LIM = 'overage_cap';
AP.api = (path) => path.indexOf('/publish/destinations') === 0 ? Promise.resolve({destinations: [{id: 'meta:1', platform: 'meta', usable: true}]})
  : path === '/publish/specs' ? Promise.resolve({networks: {}, labels: {}})
  : Promise.resolve({group_id: 'g', posts: [{}, {}], summary: {count: 2, networks: {}, first: '2031-05-04T12:00:00+00:00',
                                                               limited_by_quota: 1, limited_by: LIM}});
(async () => {
  await W.AdPilotPublish.publishAll({brand: {slug: 'acme'}, variants: [fb, fb2, fb]});
  out.cap = toasts.querySelectorAll('.appub-toast')[0].textContent;
  toasts.childNodes.slice().forEach(c => toasts.removeChild(c));
  LIM = 'plan';
  await W.AdPilotPublish.publishAll({brand: {slug: 'acme'}, variants: [fb, fb2, fb]});
  out.plan = toasts.querySelectorAll('.appub-toast')[0].textContent;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert "pub.allCapLimited" in res["cap"] and "pub.allLimited" not in res["cap"]
    assert "pub.allLimited" in res["plan"] and "pub.allCapLimited" not in res["plan"]


@needs_node
def test_the_publish_all_toast_follows_a_language_switch(tmp_path):
    """The batch toast ("9 posts scheduled… / Undo / View calendar") stayed in the language
    Publish all was pressed in; the studio's own toasts already follow a switch."""
    res = _node(tmp_path, r"""
Object.assign(DICT.en, {'pub.allDone.other': '{n} posts scheduled', 'pub.undo': 'Undo', 'pub.viewCalendar': 'View calendar',
                        'pub.allCapLimited.other': '{n} more did not fit your overage cap'});
Object.assign(DICT.ro, {'pub.allDone.other': '{n} postări programate', 'pub.undo': 'Anulează', 'pub.viewCalendar': 'Vezi calendarul',
                        'pub.allCapLimited.other': 'Încă {n} nu au încăput în plafon'});
const toasts = document.createElement('div'); toasts.setAttribute('id', 'toasts'); document.body.appendChild(toasts);
AP.api = (path) => path.indexOf('/publish/destinations') === 0 ? Promise.resolve({destinations: [{id: 'meta:1', platform: 'meta', usable: true}]})
  : path === '/publish/specs' ? Promise.resolve({networks: {}, labels: {}})
  : Promise.resolve({group_id: 'g', posts: [{}, {}], summary: {count: 2, networks: {}, limited_by_quota: 1, limited_by: 'overage_cap'}});
const read = () => { const b = toasts.querySelectorAll('.appub-toast')[0];
  return [b.querySelector('.appub-tmsg').textContent, b.querySelectorAll('button').map(x => x.textContent).join('|')]; };
(async () => {
  await W.AdPilotPublish.publishAll({brand: {slug: 'acme'}, variants: [fb, fb2, fb]});
  out.en = read();
  LOCALE = 'ro'; (rec.handlers['locale:changed'] || []).forEach(fn => fn('ro'));
  out.ro = read();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert res["en"] == ["2 posts scheduled1 more did not fit your overage cap", "Undo|View calendar|×"]
    assert res["ro"] == ["2 postări programateÎncă 1 nu au încăput în plafon", "Anulează|Vezi calendarul|×"]
