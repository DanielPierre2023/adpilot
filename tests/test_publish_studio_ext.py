"""Studio publishing extension (adpilot/api/static/ext/40-publish.js): parses, keeps the
five UI languages in sync, converts zoned wall times correctly, never builds HTML from
data, and drives the backend API correctly from the Publish sheet, the calendar
(drag to reschedule, delete) and the connections panel — run under node against a
small fake DOM (tests/studio_fake_dom.js) and a recording AdPilot API stub."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "adpilot" / "api" / "static" / "ext" / "40-publish.js"
FAKE = Path(__file__).resolve().parent / "studio_fake_dom.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _node(tmp_path, script: str) -> dict:
    f = tmp_path / "run.js"
    f.write_text(script)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_extension_source_is_csp_and_xss_safe():
    src = EXT.read_text(encoding="utf-8")
    assert "innerHTML" not in src and "outerHTML" not in src and "insertAdjacentHTML" not in src
    assert not re.search(r"\beval\s*\(|new Function|setTimeout\(\s*['\"]", src)
    assert not re.search(r"""['"]on[a-z]+=""", src)          # no inline handler strings
    assert "document.write" not in src


@needs_node
def test_extension_parses():
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


@needs_node
def test_i18n_parity_and_time_helpers_without_a_dom(tmp_path):
    res = _node(tmp_path, f"""
const rec={{i18n:{{}}}};
global.window={{AdPilot:{{i18n:{{add:(l,d)=>{{rec.i18n[l]=Object.assign(rec.i18n[l]||{{}},d);}}}}, t:k=>k}}}};
require({json.dumps(str(EXT))});
const u=window.AdPilotPublish.util;
const iso=(ms)=>new Date(ms).toISOString();
process.stdout.write(JSON.stringify({{
  langs:Object.keys(rec.i18n).sort(),
  keys:Object.fromEntries(Object.entries(rec.i18n).map(([l,d])=>[l,Object.keys(d).sort()])),
  empty:Object.entries(rec.i18n).flatMap(([l,d])=>Object.entries(d).filter(([k,v])=>!v.trim()).map(([k])=>l+':'+k)),
  summer:iso(u.zonedToUtc('2027-07-01T12:00','Europe/Bucharest')),
  winter:iso(u.zonedToUtc('2027-01-15T12:00','Europe/Bucharest')),
  ny:iso(u.zonedToUtc('2027-07-04T09:30','America/New_York')),
  utc:iso(u.zonedToUtc('2027-02-28T23:59','UTC')),
  back:u.utcToZoned(Date.parse('2027-07-01T09:00:00Z'),'Europe/Bucharest'),
  bad:u.zonedToUtc('tomorrow','UTC'),
  paths:[u.mediaPath('https://app.test/gallery/abc','https://app.test'), u.mediaPath('/video/file/v1','https://app.test'),
         u.mediaPath('data:image/png;base64,AAAA','https://app.test'), u.mediaPath('http://cdn.test/a.jpg','https://app.test'),
         u.mediaPath('javascript:alert(1)','https://app.test'), u.mediaPath('https://u:p@cdn.test/a.jpg','https://app.test'),
         u.mediaPath('https://cdn.test/a.jpg','https://app.test')],
  variant:u.fromVariant({{ad_copy:{{headline:'H',primary_text:'P',extra:{{hashtags:['#a','#b'],link:'https://x.test',image:'/gallery/g1'}}}}}}),
  tags:u.countHashtags('#one two #three ##x a#b'),
  x:[u.xLength('hello'), u.xLength('https://mouflon.top/a/very/long/path/that/goes/on'), u.xLength('see mouflon.top now'),
     u.xLength('👨\u200d👩\u200d👧'), u.xLength('🇷🇴 ok'), u.xLength('日本'), u.xLength('Ωραία')],
  days:[u.dayNames([1,2,3],'en'), u.dayNames([0,2],'en'), u.dayNames([0,1,2,3,4,5,6],'en'), u.dayNames([1,2,3],'ro')],
}}));
""")
    assert res["langs"] == ["de", "el", "en", "fr", "ro"]
    en = res["keys"]["en"]
    assert len(en) > 60
    for lang, keys in res["keys"].items():
        assert keys == en, lang                                  # same key set in every language
    assert res["empty"] == []
    assert res["summer"] == "2027-07-01T09:00:00.000Z"          # EEST, UTC+3
    assert res["winter"] == "2027-01-15T10:00:00.000Z"          # EET, UTC+2
    assert res["ny"] == "2027-07-04T13:30:00.000Z"
    assert res["utc"] == "2027-02-28T23:59:00.000Z"
    assert res["back"] == "2027-07-01T12:00"
    assert res["bad"] is None
    assert res["paths"] == ["/gallery/abc", "/video/file/v1", None, None, None, None, "https://cdn.test/a.jpg"]
    assert res["variant"] == {"caption": "H\n\nP\n\n#a #b", "link": "https://x.test",
                              "media": [{"type": "image", "url": "/gallery/g1"}],
                              "cta": None, "objective": None, "headline": "H", "description": "P",
                              "concept_id": None}
    assert res["tags"] == 2
    # X's weighted count matches the server's (publish/specs.py x_length)
    assert res["x"] == [5, 23, 4 + 23 + 4, 2, 2 + 3, 4, 5]
    assert res["days"][0] == "Tue–Thu" and res["days"][1] == "Mon, Wed" and res["days"][2] == "Mon–Sun"
    assert res["days"][3].lower().startswith("ma")                      # Romanian weekday names


DRIVER = r"""
const {makeDom, byText} = require(FAKE);
const document = makeDom(); global.document = document;
const rec = {calls: [], toasts: [], views: [], panels: [], handlers: {}};
const DAY = 86400e3;
const p1When = new Date(Date.now() + 2 * DAY); p1When.setHours(10, 15, 0, 0);
const posts = [
  {id: 'p1', status: 'scheduled', platform: 'meta', target_name: 'Acme Page', caption: 'Hello <img src=x onerror=alert(1)>',
   scheduled_for: p1When.toISOString(), timezone: 'Europe/Bucharest', format: 'post', media: [{type: 'image', media_id: 'abc'}]},
  {id: 'p2', status: 'posted', platform: 'instagram', target_name: 'acme', caption: 'Posted',
   posted_at: new Date().toISOString(), permalink: 'https://www.instagram.com/p/x/'},
];
const R = {
  'GET /publish/specs': {networks: {meta: {label: 'Facebook Page', caption_max: 63206, formats: ['post', 'carousel']},
                                    instagram: {label: 'Instagram', caption_max: 2200, hashtags_max: 30, formats: ['post', 'carousel', 'reel', 'story']}}},
  'GET /publish/destinations': {destinations: [
      {id: 'meta:1', platform: 'meta', name: 'Acme Page', usable: true, last_used: true, network_label: 'Facebook Page'},
      {id: 'instagram:2', platform: 'instagram', username: 'acme', usable: true, last_used: false, network_label: 'Instagram'},
      {id: 'meta:3', platform: 'meta', name: 'Old Page', usable: false, last_used: true}], timezone: 'Europe/Bucharest'},
  'POST /publish/preview': {ok: true, destinations: [{connection: {id: 'meta:1'}, issues: [{level: 'warning', message: 'warn <b>x</b>'}]}]},
  'POST /publish': (b) => ({group_id: 'g', posts: b.destinations.map(d => ({id: 'x' + d, platform: d.split(':')[0], target_name: d,
      status: b.scheduled_for ? 'scheduled' : 'posted', permalink: b.scheduled_for ? null : 'https://www.facebook.com/1'}))}),
  'GET /publish/posts': {posts},
  'PATCH /publish/posts/p1': {id: 'p1', status: 'scheduled'},
  'DELETE /publish/posts/p1': {ok: true},
  'GET /publish/status': {meta_app_configured: false, public_origin_configured: true, scheduler_configured: false},
  'GET /publish/connections': {connections: [
      {id: 'meta:1', platform: 'meta', name: 'Acme Page', connected: true, status: 'connected', brands: [], primary: true},
      {id: 'instagram:2', platform: 'instagram', username: 'acme', name: 'Acme IG', connected: true, status: 'needs_reconnect',
       missing_scopes: ['instagram_content_publish'], brands: ['acme']}]},
  'GET /brands': [{slug: 'acme', name: 'Acme'}, {slug: 'beta', name: 'Beta'}],
  'PUT /publish/connections/instagram%3A2': {},
  'POST /connections/meta': {platform: 'meta', connected: true},
  'GET /connect/meta/start': {url: 'https://www.facebook.com/v27.0/dialog/oauth?client_id=1'},
};
const AP = {
  esc: s => String(s), t: k => k, toast: (m, bad) => rec.toasts.push((bad ? '!' : '') + (m && typeof m === 'object' ? m.message : m)),
  safeUrl: (u, kind) => { try { const p = new URL(u, 'https://app.test'); return /^https?:$/.test(p.protocol) ? p.href : ''; } catch (_) { return ''; } },
  i18n: {add: () => {}, locale: () => 'en'},
  on: (ev, fn) => { (rec.handlers[ev] = rec.handlers[ev] || []).push(fn); },
  registerView: v => { rec.views.push(v); return true; },
  registerSettingsPanel: p => { rec.panels.push(p); return true; },
  api: (path, opts) => {
    opts = opts || {};
    const method = (opts.method || 'GET').toUpperCase();
    rec.calls.push({method, path, body: opts.body === undefined ? null : JSON.parse(JSON.stringify(opts.body))});
    const r = R[method + ' ' + path.split('?')[0]];
    if (r === undefined) return Promise.reject(Object.assign(new Error('no stub ' + method + ' ' + path), {status: 404}));
    return Promise.resolve(JSON.parse(JSON.stringify(typeof r === 'function' ? r(opts.body) : r)));
  },
};
global.window = {AdPilot: AP, location: {origin: 'https://app.test', search: '?connect=meta&status=connected&x=1', pathname: '/app', hash: '', href: ''},
  history: {replaceState: (a, b, u) => { rec.replaced = u; }}, confirm: () => true, innerWidth: 1200,
  crypto: require('crypto').webcrypto};
const wait = (ms) => new Promise(r => setTimeout(r, ms || 0));
const W = window;
require(EXT);
const out = {toastsAfterLoad: rec.toasts.slice(), replaced: rec.replaced, views: rec.views.map(v => v.id + ':' + v.label),
             panels: rec.panels.map(p => p.id + ':' + p.title)};
const sheetOf = () => { const s = document.body.querySelectorAll('.appub-sheet'); return s[s.length - 1]; };
const closeAll = () => document.body.querySelectorAll('.appub-ov').forEach(o => document.body.removeChild(o));
const lastCall = (m, p) => rec.calls.filter(c => c.method === m && c.path.split('?')[0] === p).slice(-1)[0];
const v1 = {ad_copy: {headline: 'One', primary_text: 'First', extra: {image: '/gallery/i1', hashtags: ['#a']}}};
const v2 = {ad_copy: {headline: 'Two', primary_text: 'Second', extra: {image: 'https://app.test/gallery/i2', link: 'https://acme.test'}}};

(async () => {
  // --- Publish sheet: defaults, preview, schedule -------------------------------
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'Hi #a', link: null,
                         media: [{type: 'image', url: '/gallery/abc'}], variants: [v1, v2], kind: 'variant'});
  await wait(700);
  let sh = sheetOf();
  const boxes = sh.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox');
  out.destDefaults = boxes.slice(0, 3).map(b => [b.checked, b.disabled]);
  out.textareas = sh.querySelectorAll('textarea').map(t => t.value);
  out.counter = sh.querySelectorAll('.appub-count').map(c => c.textContent);
  out.previews = sh.querySelectorAll('.appub-pv').length;
  out.previewIssue = sh.querySelectorAll('.warning').map(n => n.textContent);
  out.previewCalls = rec.calls.filter(c => c.path === '/publish/preview').length;
  byText(sh, 'pub.schedule')[0].click();                       // the When toggle
  const dtInput = sh.querySelectorAll('input').filter(i => i.attributes.type === 'datetime-local')[0];
  out.defaultLocal = dtInput.value;
  dtInput.value = W.AdPilotPublish.util.utcToZoned(Date.parse('2031-05-04T06:30:00Z'), 'Europe/Bucharest');
  dtInput.dispatch('change');
  sh.querySelector('.appub-foot').childNodes[1].click();      // Schedule
  await wait(50);
  out.scheduled = lastCall('POST', '/publish').body;
  out.results = sh.querySelectorAll('.appub-res')[0].textContent;
  // past time is refused client-side
  dtInput.value = '2001-01-01T10:00'; dtInput.dispatch('change');
  const n0 = rec.calls.filter(c => c.path === '/publish').length;
  sh.querySelector('.appub-foot').childNodes[1].click();
  await wait(20);
  out.pastBlocked = rec.calls.filter(c => c.path === '/publish').length === n0 && rec.toasts.indexOf('!pub.pastTime') >= 0;
  // all variants, both networks, now
  byText(sh, 'pub.now')[0].click();
  const ig = sh.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox')[1];
  ig.checked = true; ig.dispatch('change');
  const allBox = sh.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox').slice(-1)[0];
  allBox.checked = true; allBox.dispatch('change');
  sh.querySelector('.appub-foot').childNodes[1].click();
  await wait(50);
  out.allVariants = rec.calls.filter(c => c.method === 'POST' && c.path === '/publish').slice(-2).map(c => c.body);
  closeAll();

  // --- the studio's pub() from a card and from the video result ------------------
  const results = document.createElement('div'); results.setAttribute('id', 'results'); document.body.appendChild(results);
  [0, 1].forEach(() => { const c = document.createElement('div'); c.className = 'card';
    const b = document.createElement('div'); b.className = 'a'; c.appendChild(b); results.appendChild(c); });
  W.__variants = [v1, v2];
  rec.handlers['brand:changed'].forEach(fn => fn({slug: 'acme', name: 'Acme'}));
  results.childNodes[1].childNodes[0].click(); W.pub(); await wait(50);
  out.fromCard = sheetOf().querySelectorAll('textarea').map(t => t.value);
  closeAll();
  const vid = document.createElement('div'); vid.setAttribute('id', 'vidOut'); document.body.appendChild(vid);
  const video = document.createElement('video'); video.setAttribute('src', 'https://app.test/video/file/vv1'); vid.appendChild(video);
  const vbtn = document.createElement('button'); vid.appendChild(vbtn);
  vbtn.click(); W.pub(); await wait(50);
  sheetOf().querySelector('.appub-foot').childNodes[1].click(); await wait(50);
  out.fromVideo = lastCall('POST', '/publish').body.media;
  closeAll();

  // --- calendar --------------------------------------------------------------------
  const host = document.createElement('div'); document.body.appendChild(host);
  rec.views[0].render(host); await wait(20);
  out.calQuery = lastCall('GET', '/publish/posts').path;
  // status key under the grid: the chip colours, named with the existing status strings
  out.legend = host.querySelectorAll('.appub-legend span').map(s => [s.className, s.textContent]);
  out.calHost = host.classList.contains('appub-cal');
  out.navBtns = host.querySelectorAll('button').filter(b => b.classList.contains('nav')).map(b => b.attributes['aria-label']);
  const chips = host.querySelectorAll('.appub-chip');
  out.chips = chips.map(c => [c.attributes.draggable || null, c.textContent]);
  const dayKey = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const target = new Date(p1When.getTime() + 86400e3);
  const cell = host.querySelectorAll('.appub-day').filter(c => c.dataset.day === dayKey(target))[0];
  const p1chip = chips.filter(c => c.attributes.draggable === 'true')[0];
  p1chip.dispatch('dragstart'); cell.dispatch('dragover'); cell.dispatch('drop');
  await wait(20);
  const patch = lastCall('PATCH', '/publish/posts/p1');
  out.patch = patch && {path: patch.path, hours: new Date(patch.body.scheduled_for).getHours(),
    minutes: new Date(patch.body.scheduled_for).getMinutes(), day: dayKey(new Date(patch.body.scheduled_for)), want: dayKey(target),
    tz: patch.body.timezone};
  // a posted chip is not draggable; opening p1 and deleting it calls DELETE
  host.querySelectorAll('.appub-chip').filter(c => c.attributes.draggable === 'true')[0].click(); await wait(10);
  out.detailText = sheetOf().textContent.indexOf('Hello <img src=x onerror=alert(1)>') >= 0;
  byText(sheetOf(), 'pub.delete')[0].click(); await wait(20);
  out.deleted = !!lastCall('DELETE', '/publish/posts/p1');
  closeAll();
  host.querySelectorAll('.appub-seg')[0].childNodes[1].click(); await wait(20);      // week view
  const wq = new URLSearchParams(lastCall('GET', '/publish/posts').path.split('?')[1]);
  out.weekSpanDays = (Date.parse(wq.get('end')) - Date.parse(wq.get('start'))) / 86400e3;
  // calendar:goto (the dashboard's mini calendar): an impossible date is ignored; a real
  // one moves the view to that day and marks it (class focus + hidden pub.focusDay text;
  // aria-current="date" stays reserved for today, it means "the current date")
  const focusOf = (hh) => hh.querySelectorAll('.appub-day').filter(c => c.classList.contains('focus'))
    .map(c => [c.dataset.day, c.attributes['aria-current'] || null,
               c.querySelectorAll('.sr-only').map(x => x.textContent).join('')]);
  rec.handlers['calendar:goto'].forEach(fn => fn({date: '2031-02-31', scope: 'all'}));
  rec.handlers['calendar:goto'].forEach(fn => fn({date: '<img src=x>', scope: 'all'}));
  const gh1 = document.createElement('div'); document.body.appendChild(gh1);
  rec.views[0].render(gh1); await wait(20);
  out.gotoBad = focusOf(gh1);
  rec.handlers['calendar:goto'].forEach(fn => fn({date: '2031-05-04', scope: 'all'}));
  const gh2 = document.createElement('div'); document.body.appendChild(gh2);
  rec.views[0].render(gh2); await wait(20);
  const gq = new URLSearchParams(lastCall('GET', '/publish/posts').path.split('?')[1]);
  out.gotoRange = [gq.get('start'), gq.get('end'), gq.get('brand')];
  out.gotoFocus = focusOf(gh2);

  // --- connections panel -----------------------------------------------------------
  const ph = document.createElement('div'); document.body.appendChild(ph);
  rec.panels[0].render(ph); await wait(20);
  out.warns = ph.querySelectorAll('.appub-warn').map(w => w.textContent);
  out.connRows = ph.querySelectorAll('.appub-conn').map(r => r.querySelectorAll('.appub-st')[0].textContent);
  const igRow = ph.querySelectorAll('.appub-conn')[1];
  byText(igRow, 'pub.reconnect')[0].click(); await wait(20);
  out.href = W.location.href;
  const brandBoxes = igRow.querySelectorAll('input');
  out.brandChecks = brandBoxes.map(b => [b.value, b.checked]);
  brandBoxes[0].checked = false; brandBoxes[1].checked = true;
  byText(igRow, 'pub.save')[0].click(); await wait(20);
  out.brandPut = lastCall('PUT', '/publish/connections/instagram%3A2').body;
  // the advanced Page-ID-and-token form (moved from the old core "Social accounts" panel)
  const tok = ph.querySelectorAll('.appub-tok');
  out.tokForms = tok.map(f => f.querySelectorAll('.nm')[0].textContent);
  byText(tok[0], 'conn.connect')[0].click(); await wait(10);
  out.tokNoId = !lastCall('POST', '/connections/meta');
  const ins = tok[0].querySelectorAll('input');
  out.tokTypes = ins.map(i => i.attributes.type);
  ins[0].value = ' 12345 '; ins[1].value = 'EAAB-token';
  byText(tok[0], 'conn.connect')[0].click(); await wait(20);
  out.tokPost = (lastCall('POST', '/connections/meta') || {}).body;
  out.tokToasts = rec.toasts.filter(t => t.indexOf('conn.') >= 0);
  out.toasts = rec.toasts;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


@needs_node
def test_publish_ui_drives_the_api(tmp_path):
    res = _node(tmp_path, f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + DRIVER)
    assert res["views"] == ["calendar:pub.calendar"]
    assert res["panels"] == ["publish-connections:pub.connections"]
    assert "pub.connectedOk" in res["toastsAfterLoad"] and res["replaced"] == "/app?x=1"
    # last-used usable destination preselected; the unusable one is disabled and unchecked
    assert res["destDefaults"] == [[True, False], [False, False], [False, True]]
    assert res["textareas"] == ["Hi #a"] and res["counter"] == ["5 / 63206"]
    assert res["previews"] == 1 and res["previewCalls"] >= 1
    assert res["previewIssue"] == ["warn <b>x</b>"]                # rendered as text
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", res["defaultLocal"])
    s = res["scheduled"]
    assert s["destinations"] == ["meta:1"] and s["brand"] == "acme"
    assert s["scheduled_for"] == "2031-05-04T06:30:00.000Z" and s["timezone"] == "Europe/Bucharest"
    assert re.fullmatch(r"ui-[0-9a-f]{16}", s["idempotency_key"])
    assert s["captions"] == {"meta": "Hi #a"} and s["media"] == [{"type": "image", "url": "/gallery/abc"}]
    assert "pub.status.scheduled" in res["results"]
    assert res["pastBlocked"] is True
    a, b = res["allVariants"]
    assert a["scheduled_for"] is None and a["destinations"] == ["meta:1", "instagram:2"]
    assert a["captions"] == {"meta": "One\n\nFirst\n\n#a", "instagram": "One\n\nFirst\n\n#a"}
    assert b["media"] == [{"type": "image", "url": "/gallery/i2"}] and b["link"] == "https://acme.test"
    assert a["idempotency_key"].endswith("-0") and b["idempotency_key"].endswith("-1")
    assert a["idempotency_key"][:-2] == b["idempotency_key"][:-2] != s["idempotency_key"]
    assert res["fromCard"] == ["Two\n\nSecond"]
    assert res["fromVideo"] == [{"type": "video", "url": "/video/file/vv1"}]
    assert "start=" in res["calQuery"] and "end=" in res["calQuery"]
    assert res["legend"] == [["scheduled", "pub.status.scheduled"], ["posted", "pub.status.posted"],
                             ["awaiting_approval", "pub.status.awaiting_approval"], ["failed", "pub.status.failed"],
                             ["planned", "pub.planned"]]                      # campaign-plan slots (dashed chips)
    assert res["calHost"] is True and res["navBtns"] == ["pub.prev", "pub.next"]
    assert sorted(str(d) for d, _ in res["chips"]) == ["None", "true"]
    p = res["patch"]
    assert p and p["path"] == "/publish/posts/p1" and p["day"] == p["want"]
    assert (p["hours"], p["minutes"]) == (10, 15) and p["tz"] == "Europe/Bucharest"
    assert res["detailText"] is True and res["deleted"] is True
    assert res["weekSpanDays"] == 7
    assert res["gotoBad"] == []                                    # impossible / hostile dates ignored
    assert res["gotoFocus"] == [["2031-05-04", None, "pub.focusDay"]]   # not today: no aria-current
    start, end, brand = res["gotoRange"]
    assert start <= "2031-05-04" < end and brand is None           # scope 'all': every brand
    assert res["warns"] == ["pub.warnApp", "pub.warnScheduler"]
    assert res["connRows"] == ["pub.conn.connected", "pub.conn.needs_reconnect"]
    assert res["href"].startswith("https://www.facebook.com/")
    assert res["brandChecks"] == [["acme", True], ["beta", False]]
    assert res["brandPut"] == {"brands": ["beta"]}
    # Facebook/Instagram appear once in Settings: the token form lives in this panel
    assert res["tokForms"] == ["Facebook Page", "Instagram"]
    assert res["tokNoId"] is True and res["tokTypes"] == ["text", "password"]
    assert res["tokPost"] == {"target": "12345", "token": "EAAB-token"}
    assert not [t for t in res["toasts"] if t.startswith("!") and t not in ("!pub.pastTime", "!conn.idFirst")]
    assert res["tokToasts"] == ["!conn.idFirst", "conn.saved"]


def test_bundle_includes_the_publish_extension(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from fastapi.testclient import TestClient
    from adpilot.api.app import app

    body = TestClient(app).get("/app/extensions.js").text
    assert "ext/40-publish.js" in body and "AdPilotPublish" in body


PUBLISH_ALL = r"""
const {makeDom, byText} = require(FAKE);
const document = makeDom(); global.document = document;
const rec = {calls: [], toasts: []};
let fail402 = false;
const R = {
  'GET /publish/specs': {networks: {meta: {formats: ['post']}, linkedin: {formats: ['post']}}},
  'GET /publish/destinations': {destinations: [
      {id: 'meta:1', platform: 'meta', name: 'Acme Page', usable: true, last_used: true},
      {id: 'linkedin:9', platform: 'linkedin', name: 'Acme Ltd', usable: true, last_used: false}]},
  'POST /publish/preview': {ok: true, destinations: []},
};
const AP = {
  esc: s => String(s), t: k => k, toast: (m, bad) => rec.toasts.push((bad ? '!' : '') + (m && typeof m === 'object' ? m.message : m)),
  safeUrl: u => u, i18n: {add: () => {}, locale: () => 'en'}, on: () => {}, registerView: () => true,
  registerSettingsPanel: () => true,
  api: (path, opts) => {
    opts = opts || {};
    const method = (opts.method || 'GET').toUpperCase();
    rec.calls.push({method, path, body: opts.body === undefined ? null : JSON.parse(JSON.stringify(opts.body))});
    if (method === 'POST' && path === '/publish') {
      if (fail402) return Promise.reject(Object.assign(new Error('Your plan\'s publishing limit is reached'), {status: 402}));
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
const fb = {platform: 'meta', ad_copy: {headline: 'FB', primary_text: 'one', extra: {}}};
const fb2 = {platform: 'meta', ad_copy: {headline: 'FB2', primary_text: 'two', extra: {}}};
const li = {platform: 'linkedin', ad_copy: {headline: 'LI', primary_text: 'three', extra: {}}};
(async () => {
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'FB\n\none', media: [], variants: [fb, li, fb2],
                         kind: 'variant', all: true});
  await wait(700);
  let sh = sheetOf();
  const boxes = () => sh.querySelectorAll('input').filter(i => i.attributes.type === 'checkbox');
  out.allPreset = boxes().slice(-1)[0].checked;
  const liBox = boxes()[1]; liBox.checked = true; liBox.dispatch('change');      // both networks picked
  sh.querySelector('.appub-foot').childNodes[1].click();
  await wait(80);
  out.jobs = rec.calls.filter(c => c.method === 'POST' && c.path === '/publish').map(c => [c.body.caption.split('\n')[0], c.body.destinations]);
  // a refused publish keeps its reason in the sheet
  fail402 = true;
  sh.querySelector('.appub-foot').childNodes[1].click();
  await wait(80);
  out.sheetError = sh.querySelectorAll('.error').map(n => n.textContent);
  // a single-variant sheet is not "all"
  document.body.querySelectorAll('.appub-ov').forEach(o => document.body.removeChild(o));
  W.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'x', media: [], variants: [fb], kind: 'variant', all: true});
  await wait(50);
  out.singleHasAllBox = sheetOf().textContent.indexOf('pub.allVariants') >= 0;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


@needs_node
def test_publish_all_presets_all_and_routes_each_variant_to_its_network(tmp_path):
    res = _node(tmp_path, f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + PUBLISH_ALL)
    assert res["allPreset"] is True                     # "Publish all / Schedule" means all variants
    # each variant only goes to its own network's destinations
    assert res["jobs"] == [["FB", ["meta:1"]], ["LI", ["linkedin:9"]], ["FB2", ["meta:1"]]]
    assert any("publishing limit" in e for e in res["sheetError"])
    assert res["singleHasAllBox"] is False


@needs_node
def test_destination_badges_come_from_the_connector_registry(tmp_path):
    """Regression: chips used `platform === 'instagram' ? 'IG' : 'FB'`, so a LinkedIn or
    TikTok destination was labelled FB. Every network now gets its registry badge."""
    from adpilot.publish.base import network_labels

    labels = network_labels()
    res = _node(tmp_path, f"""
global.window={{AdPilot:{{i18n:{{add:()=>{{}}}}, t:k=>k}}}};
require({json.dumps(str(EXT))});
const u=window.AdPilotPublish.util, L={json.dumps(labels)};
process.stdout.write(JSON.stringify({{
  all:Object.fromEntries(Object.keys(L).map(p=>[p,u.netInfo(p,L)])),
  fromDest:u.netInfo('mastodon',{{}},{{network_short:'MA',network_label:'Mastodon',brand_color:'#563ACC'}}),
  unknown:u.netInfo('newnet',{{}}),
  badColor:u.netInfo('x',{{x:{{short:'X',label:'X',brand_color:'red;background:url(x)'}}}},{{brand_color:'#000000'}}),
  proto:u.netInfo('__proto__',L),
}}));
""")
    assert set(labels) >= {"meta", "instagram", "linkedin", "tiktok", "x", "youtube", "pinterest",
                           "threads", "google_business"}
    for p, info in res["all"].items():
        assert info["short"] == labels[p]["short"] and info["label"] == labels[p]["label"], p
    shorts = [i["short"] for i in res["all"].values()]
    assert len(set(shorts)) == len(shorts)                         # every network distinguishable
    assert res["all"]["linkedin"]["short"] == "LI" and res["all"]["tiktok"]["short"] == "TT"
    assert res["all"]["meta"]["short"] == "FB" and res["all"]["instagram"]["short"] == "IG"
    assert res["fromDest"] == {"short": "MA", "label": "Mastodon", "color": "#563ACC"}
    assert res["unknown"]["short"] == "NE"
    assert res["badColor"]["color"] == "#000000"                    # only #rrggbb reaches a style
    assert res["proto"]["short"] == "__"



ONE_CLICK = r"""
const {makeDom, byText} = require(FAKE);
const document = makeDom(); global.document = document;
const toasts = document.createElement('div'); toasts.setAttribute('id', 'toasts'); document.body.appendChild(toasts);
const rec = {calls: [], toasts: [], views: []};
let dests = [], allReply = null, allError = null, undoKept = true;
const T = {'pub.allDone.one': '{n} post, first {first}', 'pub.allDone.other': '{n} posts, first {first}',
           'pub.allLimited.other': '{n} over limit', 'pub.allSkipped.one': '{n} skipped', 'pub.allSkipped.other': '{n} skipped',
           'pub.allHeld.other': '{n} held', 'pub.undoneKept.one': 'cancelled {canceled}, kept {n}'};
const AP = {
  esc: s => String(s), t: (k, v) => (T[k] || k).replace(/\{(\w+)\}/g, (m, n) => v && v[n] != null ? v[n] : m),
  toast: (m, bad) => rec.toasts.push((bad ? '!' : '') + (m && typeof m === 'object' ? m.message : m)), safeUrl: u => u,
  i18n: {add: () => {}, locale: () => 'en'}, on: () => {}, registerView: () => true, registerSettingsPanel: () => true,
  api: (path, opts) => {
    opts = opts || {};
    const method = (opts.method || 'GET').toUpperCase();
    rec.calls.push({method, path, body: opts.body === undefined ? null : JSON.parse(JSON.stringify(opts.body)), quiet: !!opts.quiet});
    const p = path.split('?')[0];
    if (p === '/publish/specs') return Promise.resolve({networks: {}, labels: {meta: {short: 'FB', label: 'Facebook'},
                                                                              linkedin: {short: 'LI', label: 'LinkedIn'}}});
    if (p === '/publish/destinations') return Promise.resolve({destinations: dests});
    if (p === '/publish/all') return allError ? Promise.reject(allError) : Promise.resolve(JSON.parse(JSON.stringify(allReply)));
    // the server's shape: `kept` lists the posts it could not cancel (an empty list when all went)
    if (method === 'DELETE' && p.indexOf('/publish/groups/') === 0)
      return Promise.resolve(undoKept ? {ok: true, canceled: 2, kept: [{id: 'c', status: 'posted'}]}
                                      : {ok: true, canceled: 3, kept: []});
    return Promise.reject(new Error('no stub ' + path));
  },
};
global.window = {AdPilot: AP, location: {origin: 'https://app.test', search: '', pathname: '/app', hash: '', href: ''},
  history: {replaceState: () => {}}, innerWidth: 390, crypto: require('crypto').webcrypto,
  switchView: v => rec.views.push(v)};
const wait = (ms) => new Promise(r => setTimeout(r, ms || 0));
require(EXT);
const W = window, out = {};
const brand = {slug: 'acme', name: 'Acme'};
const vs = [{platform: 'meta', ad_copy: {headline: 'H1', primary_text: 'P1', extra: {image: '/gallery/i1', hashtags: ['#a']}}},
            {platform: 'linkedin', ad_copy: {headline: 'H2', primary_text: 'P2', extra: {link: 'https://acme.test'}}}];
(async () => {
  // 1. nothing connected -> the connect flow, no publish request
  dests = [{id: 'meta:1', platform: 'meta', usable: false}];
  await W.AdPilotPublish.publishAll({brand, variants: vs}); await wait(100);
  out.connectViews = rec.views.slice();
  out.connectToasts = rec.toasts.slice();
  out.postedWhenNone = rec.calls.some(c => c.path === '/publish/all');
  out.sheetsWhenNone = document.body.querySelectorAll('.appub-sheet').length;
  // 2. one click: a single POST with every variant, no sheet, then an actionable toast
  dests = [{id: 'meta:1', platform: 'meta', usable: true}, {id: 'linkedin:9', platform: 'linkedin', usable: true}];
  rec.toasts.length = 0; rec.views.length = 0;
  allReply = {group_id: 'g0123456789abcdef', held_for_approval: false, posts: [{id: 'a'}, {id: 'b'}, {id: 'c'}],
              summary: {count: 3, networks: {meta: 2, linkedin: 1}, destinations: 2, first: '2031-05-04T06:30:00+00:00',
                        limited_by_quota: 1, skipped: [{variant: 2}]}};
  const res = await W.AdPilotPublish.publishAll({brand, variants: vs});
  const post = rec.calls.filter(c => c.path === '/publish/all');
  out.posts = post.length;
  out.body = post[0].body;
  out.sheets = document.body.querySelectorAll('.appub-sheet').length;
  const tst = toasts.querySelectorAll('.appub-toast');
  out.toastCount = tst.length;
  out.toastRole = tst[0].attributes.role;
  out.toastText = tst[0].textContent;
  out.toastButtons = tst[0].querySelectorAll('button').map(b => b.textContent);
  out.group = res.group_id;
  // View calendar switches view; Undo deletes the group
  byText(tst[0], 'pub.viewCalendar')[0].click();
  out.calendarView = rec.views.slice(-1)[0];
  out.toastGoneAfterNav = toasts.querySelectorAll('.appub-toast').length;
  await W.AdPilotPublish.publishAll({brand, variants: vs});
  const t2 = toasts.querySelectorAll('.appub-toast')[0];
  byText(t2, 'pub.undo')[0].click(); await wait(30);
  const del = rec.calls.filter(c => c.method === 'DELETE');
  out.undo = del.map(c => c.path);
  out.afterUndo = rec.toasts.slice(-1)[0];
  out.toastGoneAfterUndo = toasts.querySelectorAll('.appub-toast').length;
  // everything cancelled: the server answers kept: [] (an empty list is truthy in JS)
  undoKept = false;
  await W.AdPilotPublish.publishAll({brand, variants: vs});
  byText(toasts.querySelectorAll('.appub-toast')[0], 'pub.undo')[0].click(); await wait(30);
  out.afterFullUndo = rec.toasts.slice(-1)[0];
  out.keysDiffer = post.length === 1 && rec.calls.filter(c => c.path === '/publish/all')[1].body.idempotency_key !== out.body.idempotency_key;
  // 3. the server says nothing is connected (raced) -> connect flow; other errors -> translated toast
  rec.views.length = 0;
  allError = Object.assign(new Error('err.code.no_destination_connected'), {code: 'no_destination_connected', status: 409});
  await W.AdPilotPublish.publishAll({brand, variants: vs});
  out.raceViews = rec.views.slice();
  allError = Object.assign(new Error('Your plan publishing limit is reached'), {code: 'quota_exceeded', status: 402});
  await W.AdPilotPublish.publishAll({brand, variants: vs});
  out.quotaToast = rec.toasts.slice(-1)[0];
  // 4. a double click while one is in flight sends one request
  allError = null;
  const before = rec.calls.filter(c => c.path === '/publish/all').length;
  await Promise.all([W.AdPilotPublish.publishAll({brand, variants: vs}), W.AdPilotPublish.publishAll({brand, variants: vs})]);
  out.doubleClick = rec.calls.filter(c => c.path === '/publish/all').length - before;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


@needs_node
def test_publish_all_is_one_click_with_undo_and_connects_first_when_needed(tmp_path):
    res = _node(tmp_path, f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + ONE_CLICK)
    # nothing connected: the connect flow opens instead of a request or a sheet
    assert res["connectViews"] == ["settings"] and res["connectToasts"] == ["pub.connectFirst"]
    assert res["postedWhenNone"] is False and res["sheetsWhenNone"] == 0
    # one click = one request carrying every variant with its own network; no sheet, no confirm
    assert res["posts"] == 1 and res["sheets"] == 0
    b = res["body"]
    assert b["brand"] == "acme" and re.fullmatch(r"ui-[0-9a-f]{16}", b["idempotency_key"]) and b["timezone"]
    assert b["variants"] == [
        {"platform": "meta", "caption": "H1\n\nP1\n\n#a", "link": None, "media": [{"type": "image", "url": "/gallery/i1"}],
         "cta": None, "objective": None},
        {"platform": "linkedin", "caption": "H2\n\nP2", "link": "https://acme.test", "media": [], "cta": None, "objective": None}]
    # the summary toast: count, networks from the registry, quota and skipped notes, Undo + calendar
    assert res["toastCount"] == 1 and res["toastRole"] == "status"
    t = res["toastText"]
    assert t.startswith("3 posts, first ") and "Facebook 2" in t and "LinkedIn 1" in t
    assert "1 over limit" in t and "1 skipped" in t
    assert res["toastButtons"][:2] == ["pub.undo", "pub.viewCalendar"]
    assert res["calendarView"] == "ext-calendar" and res["toastGoneAfterNav"] == 0
    assert res["undo"] == ["/publish/groups/g0123456789abcdef"]
    assert res["afterUndo"] == "cancelled 2, kept 1" and res["toastGoneAfterUndo"] == 0
    # regression: `kept` is a list; an empty one used to read as "some posts were kept"
    assert res["afterFullUndo"] == "pub.undone"
    assert res["keysDiffer"] is True                      # every click is its own batch
    assert res["raceViews"] == ["settings"]
    assert res["quotaToast"] == "!Your plan publishing limit is reached"
    assert res["doubleClick"] == 1


def test_studio_results_bar_has_one_click_publish_all_and_more_options():
    html = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    assert 'id="pubAllBtn" data-act="publishAll"' in html and 'id="pubMoreBtn" data-act="publishMore"' in html
    assert "P.publishAll({brand:current,variants:vs})" in html
    for lang_label in ("'res.publishAll':'Publish all'", "'res.publishMore':'More options'"):
        assert lang_label in html
    assert html.count("'res.publishMore':") == 5


SHEET_REFUSED = r"""
const {makeDom, byText} = require(FAKE);
const document = makeDom(); global.document = document;
const rec = {calls: [], toasts: []};
const R = {
  'GET /publish/specs': {networks: {meta: {label: 'Facebook Page', caption_max: 63206, formats: ['post']}}},
  'GET /publish/destinations': {destinations: [{id: 'meta:1', platform: 'meta', name: 'Acme Page', usable: true, last_used: true}],
                                timezone: 'Europe/Bucharest'},
};
const AP = {
  esc: s => String(s), t: k => k, toast: (m, bad) => rec.toasts.push((bad ? '!' : '') + (m && typeof m === 'object' ? m.message : m)), safeUrl: u => u,
  i18n: {add: () => {}, locale: () => 'en'}, on: () => {}, registerView: () => true, registerSettingsPanel: () => true,
  // like the studio's AdPilot.api: a refusal is toasted unless the caller passes quiet
  api: (path, opts) => {
    opts = opts || {};
    const method = (opts.method || 'GET').toUpperCase();
    rec.calls.push({method, path: path.split('?')[0], quiet: !!opts.quiet});
    if (method === 'POST' && path === '/publish') {
      const e = Object.assign(new Error('Ai folosit alocarea acestei perioade.'), {status: 402, code: 'quota_exceeded'});
      if (!opts.quiet) AP.toast(e.message, true);
      return Promise.reject(e);
    }
    const r = R[method + ' ' + path.split('?')[0]];
    return r === undefined ? Promise.reject(new Error('no stub ' + path)) : Promise.resolve(JSON.parse(JSON.stringify(r)));
  },
};
global.window = {AdPilot: AP, location: {origin: 'https://app.test', search: '', pathname: '/app', hash: '', href: ''},
  history: {replaceState: () => {}}, confirm: () => true, innerWidth: 390, crypto: require('crypto').webcrypto};
const wait = (ms) => new Promise(r => setTimeout(r, ms || 0));
require(EXT);
(async () => {
  window.AdPilotPublish.open({brand: {slug: 'acme', name: 'Acme'}, caption: 'Hi', link: null, media: [], kind: 'variant'});
  await wait(300);
  const sh = document.body.querySelectorAll('.appub-sheet')[0];
  const go = sh.querySelector('.appub-foot').childNodes[1];
  go.click(); await wait(50);
  go.click(); await wait(50);                        // a second try replaces the message
  const errs = sh.querySelectorAll('.appub-res .error');
  process.stdout.write(JSON.stringify({
    errors: errs.map(e => e.textContent), role: errs.map(e => e.attributes.role),
    toasts: rec.toasts, posts: rec.calls.filter(c => c.path === '/publish').map(c => c.quiet)}));
})();
"""


@needs_node
def test_a_refused_publish_is_explained_once_in_the_sheet_not_also_as_a_toast(tmp_path):
    """Regression (e2e at 390 px): a refused post (e.g. the plan's publish limit) showed
    the message in the sheet AND as a sticky error toast that covered that message and
    the sheet's buttons; each retry stacked another toast."""
    res = _node(tmp_path, f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + SHEET_REFUSED)
    assert res["posts"] == [True, True]
    assert res["toasts"] == []
    assert res["errors"] == ["Ai folosit alocarea acestei perioade."]
    assert res["role"] == ["alert"]


@needs_node
def test_publish_all_toast_formats_the_first_slot_in_the_ui_language(tmp_path):
    """Regression: the "first at …" time used the browser's locale, so a Romanian toast read
    "prima la 12 Dec 2026" (English month)."""
    script = f"""
const {{makeDom}} = require({json.dumps(str(FAKE))});
const document = makeDom(); global.document = document;
const toasts = document.createElement('div'); toasts.setAttribute('id', 'toasts'); document.body.appendChild(toasts);
const AP = {{
  esc: s => String(s), t: (k, v) => k === 'pub.allDone.other' ? 'prima la {{first}}' : k, toast: () => {{}}, safeUrl: u => u,
  i18n: {{add: () => {{}}, locale: () => 'ro'}}, on: () => {{}}, registerView: () => true, registerSettingsPanel: () => true,
  api: (path) => path.indexOf('/publish/destinations') === 0 ? Promise.resolve({{destinations: [{{id: 'meta:1', platform: 'meta', usable: true}}]}})
    : path === '/publish/specs' ? Promise.resolve({{networks: {{}}, labels: {{}}}})
    : Promise.resolve({{group_id: 'g', posts: [{{}}, {{}}], summary: {{count: 2, networks: {{}}, first: '2031-05-04T12:00:00+00:00'}}}}),
}};
global.window = {{AdPilot: AP, location: {{origin: 'https://app.test', search: '', pathname: '/app', hash: '', href: ''}},
  history: {{replaceState: () => {{}}}}, innerWidth: 1200, crypto: require('crypto').webcrypto}};
require({json.dumps(str(EXT))});
window.AdPilotPublish.publishAll({{brand: {{slug: 'acme'}}, variants: [{{platform: 'meta', ad_copy: {{headline: 'H'}}}}]}}).then(() => {{
  process.stdout.write(JSON.stringify({{text: toasts.querySelectorAll('.appub-toast')[0].textContent}}));
}});
"""
    res = _node(tmp_path, script)
    assert "mai 2031" in res["text"], res["text"]
    assert "May" not in res["text"]


@needs_node
def test_a_card_publish_during_generation_offers_no_partial_all_variants(tmp_path):
    """Regression: while a run was still generating, a ready card's own Publish opened
    the sheet with every finished variant and its "Publish all variants (N)" box, the
    partial publish the gated Publish all button was meant to stop."""
    head = DRIVER[:DRIVER.index("(async () => {")]
    js = f"const FAKE={json.dumps(str(FAKE))}, EXT={json.dumps(str(EXT))};\n" + head + r"""
let GEN = true; AP.generating = () => GEN;
(async () => {
  const results = document.createElement('div'); results.setAttribute('id', 'results'); document.body.appendChild(results);
  [0, 1].forEach(() => { const c = document.createElement('div'); c.className = 'card';
    const b = document.createElement('div'); b.className = 'a'; c.appendChild(b); results.appendChild(c); });
  W.__variants = [v1, v2];
  rec.handlers['brand:changed'].forEach(fn => fn({slug: 'acme', name: 'Acme'}));
  const allBox = () => sheetOf().querySelectorAll('.appub-dest').filter(l => l.textContent.indexOf('pub.allVariants (') === 0).length;
  const notes = () => sheetOf().querySelectorAll('.appub-note').map(n => n.textContent);
  results.childNodes[0].childNodes[0].click(); W.pub(); await wait(50);
  const out = {busyBox: allBox(), busyNotes: notes(), busyText: sheetOf().querySelectorAll('textarea').map(t => t.value)};
  closeAll();
  GEN = false;
  results.childNodes[0].childNodes[0].click(); W.pub(); await wait(50);
  out.doneBox = allBox(); out.doneNotes = notes();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    res = _node(tmp_path, js)
    assert res["busyBox"] == 0 and "pub.allVariants: res.publishWait" in res["busyNotes"]
    assert res["busyText"] and res["busyText"][0].startswith("One")
    assert res["doneBox"] == 1 and "pub.allVariants: res.publishWait" not in res["doneNotes"]
