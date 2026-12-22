"""AdPilot Glass (stage 2): the dashboard in studio.html.

The data shaping runs under node with the real I18N tables and the real helpers lifted
from the studio script: the Monday-first month grid (month lengths, leap years), the
scheduler-status tints of the calendar, the greeting and the summary line (or the
neutral subtitle when there is nothing to say), the activity feed, the plan & usage rows
(unlimited, past due, permission gating), the campaign tiles (a progress bar only when
the campaign has posts), and that hostile campaign / brand / post names stay text."""
from __future__ import annotations

import calendar
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
node = shutil.which("node")
needs_node = pytest.mark.skipif(not node, reason="node not installed")
LANGS = ("en", "ro", "el", "fr", "de")
EVIL = "<img src=x onerror=alert(1)>"


def _html() -> str:
    return STUDIO.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _html(), re.S))


def _between(s: str, a: str, b: str) -> str:
    i = s.index(a)
    return s[i:s.index(b, i)]


def _prelude() -> str:
    """The I18N tables, the i18n / format / escaping helpers and the whole dashboard
    block (declarations only), with tiny stand-ins for the globals it reads."""
    s = _script()
    i18n = s[s.index("const I18N={"):s.index("\n};\n", s.index("const I18N={")) + 3]
    core = _between(s, "let LOCALE='en';", "function applyI18n(")
    small = "\n".join(re.search(rf"^function {n}\(.*$", s, re.M).group(0)
                      for n in ("initials", "esc", "validAsset", "validHex"))
    safe = _between(s, "function safeUrl(", "function galleryId(")
    dash = _between(s, "const DASH={", "function dashClosePop(")
    stubs = r"""
var location={origin:'https://app.test'}, window={}, _EXT={views:{},handlers:{}};
var currentUser=null, current=null, brands=[], _acct=null;
var _store={}; var localStorage={getItem:k=>(k in _store?_store[k]:null),setItem:(k,v)=>{_store[k]=String(v);}};
var _els={}, document={activeElement:null};
function _el(id){ if(!_els[id]){ const cl=new Set(); _els[id]={id,innerHTML:'',textContent:'',hidden:false,attrs:{},
  setAttribute(k,v){this.attrs[k]=String(v);}, getAttribute(k){return this.attrs[k];},
  classList:{add:c=>cl.add(c),remove:c=>cl.delete(c),contains:c=>cl.has(c),toggle:(c,f)=>{(f===undefined?!cl.has(c):f)?cl.add(c):cl.delete(c);}}}; }
  return _els[id]; }
var $=_el;
"""
    return stubs + i18n + "\n" + core + "\n" + small + "\n" + safe + "\n" + dash + "\n"


def _run(body: str):
    out = subprocess.run([node, "-"], input=_prelude() + body, capture_output=True, text=True, timeout=60,
                         env={"TZ": "Europe/Bucharest", "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# ---- markup ------------------------------------------------------------------------------
def _dash_markup() -> str:
    h = _html()
    i = h.index('id="view-dashboard"')
    return h[i:h.index('id="view-studio"', i)]


def test_dashboard_markup_has_every_card_and_keeps_the_hooks():
    m = _dash_markup()
    for i in ("dashHi", "dashSub", "dashPlanPill", "dashMonth", "onboard", "obList", "obCount", "obTitle",
              "dashBrand", "dashCamp", "dashCampToggle", "dashTiles", "dashPlan", "dashPlanRows",
              "dashCal", "dashDays", "dashWd", "dashLegend", "dashAct", "dashFeed", "dashAllAct"):
        assert f'id="{i}"' in m, i
    assert re.search(r'<button[^>]*class="[^"]*\beditor-up\b[^"]*"[^>]*data-act="newCampaign"', m)
    assert 'role="grid"' in m and 'data-act="dashCalNav"' in m and 'data-act="dashMode"' in m
    # the old stat tiles and recent list are gone; the panels the plan rows jump to exist
    assert 'id="dashStats"' not in m and 'id="dashRecent"' not in m
    assert 'id="teamPanel"' in _html() and 'id="keysPanel"' in _html()
    # no inline handlers in the new markup
    assert not re.search(r"\son[a-z]+=", m)


def test_dashboard_js_uses_no_eval_or_inline_handlers():
    dash = _between(_script(), "const DASH={", "ACT.goSettings=")
    assert "eval(" not in dash and "new Function" not in dash and "document.write" not in dash
    assert not re.search(r"""\son[a-z]+=['"\\]""", dash)                 # no inline handler strings
    # user text reaches the DOM through esc() / textContent; the only style values written
    # are checked hex colours and numbers (see the hostile-name test below)
    assert "validHex" in _between(dash, "function dashRenderBrand(", "function dashRenderCamp(")


# ---- month grid --------------------------------------------------------------------------
@needs_node
def test_month_grid_is_monday_first_with_real_month_lengths():
    months = [(y, m) for y in (2024, 2025, 2026, 2027, 2100) for m in range(12)]
    res = _run(f"process.stdout.write(JSON.stringify({json.dumps(months)}.map(([y,m])=>dashMonthGrid(y,m))));")
    for (y, m), g in zip(months, res):
        lead, days = calendar.monthrange(y, m + 1)                 # Monday == 0, like the grid
        assert g == {"lead": lead, "days": days, "rows": -(-(lead + days) // 7)}, (y, m)
    feb = dict(zip(months, res))
    assert feb[(2024, 1)]["days"] == 29 and feb[(2026, 1)]["days"] == 28 and feb[(2100, 1)]["days"] == 28
    assert feb[(2026, 5)]["lead"] == 0                             # 1 June 2026 is a Monday
    assert feb[(2026, 2)] == {"lead": 6, "days": 31, "rows": 6}    # March 2026: Sunday the 1st, six rows


@needs_node
def test_calendar_cells_carry_status_today_and_selection():
    res = _run(r"""
const rows=dashCalCells(2026,11,{'2026-12-03':{s:'fail',n:2},'2026-12-24':{s:'pub',n:1}},'2026-12-13','2026-12-24');
const flat=[].concat(...rows);
process.stdout.write(JSON.stringify({len:flat.length,rows:rows.length,first:flat.findIndex(Boolean),
  d3:flat.find(c=>c&&c.d===3),d13:flat.find(c=>c&&c.d===13),d24:flat.find(c=>c&&c.d===24),
  last:flat.filter(Boolean).slice(-1)[0].key,week:rows.every(r=>r.length===7)}));
""")
    assert res["rows"] == 5 and res["len"] == 35 and res["week"]
    assert res["first"] == 1                                       # 1 Dec 2026 is a Tuesday
    assert res["d3"] == {"d": 3, "key": "2026-12-03", "s": "fail", "n": 2, "today": False, "sel": False}
    assert res["d13"]["today"] and not res["d13"]["sel"] and res["d13"]["s"] == ""
    assert res["d24"]["sel"] and res["d24"]["s"] == "pub"
    assert res["last"] == "2026-12-31"


# ---- statuses ----------------------------------------------------------------------------
@needs_node
def test_status_tints_follow_the_scheduler_statuses():
    res = _run(r"""
const now=Date.parse('2026-12-16T10:00:00Z');
const st=['pending','scheduled','retrying','processing','publishing','posted','failed','needs_reconnect','awaiting_approval','canceled','weird'];
const past=new Date(now-3600e3).toISOString(), fut=new Date(now+3600e3).toISOString();
const one=st.map(s=>dashStatusOf({status:s,scheduled_for:fut},now));
const remote=[dashStatusOf({status:'scheduled_remote',scheduled_for:past},now),dashStatusOf({status:'scheduled_remote',scheduled_for:fut},now)];
const day='2026-12-18T09:00:00Z';
const map=dashDayMap([{status:'posted',posted_at:day},{status:'scheduled',scheduled_for:day},{status:'failed',scheduled_for:day},
  {status:'canceled',scheduled_for:'2026-12-19T09:00:00Z'},
  {status:'awaiting_approval',scheduled_for:'2026-12-20T09:00:00Z'},{status:'scheduled',scheduled_for:'2026-12-20T10:00:00Z'},
  {status:'posted',posted_at:'2026-12-21T09:00:00Z'},{status:'scheduled'}],now);
process.stdout.write(JSON.stringify({one,remote,map}));
""")
    assert res["one"] == ["sched"] * 5 + ["pub", "fail", "fail", "hold", "", ""]
    assert res["remote"] == ["pub", "sched"]                       # handed to Facebook: live once due
    assert res["map"] == {"2026-12-18": {"s": "fail", "n": 3},     # the most urgent status of the day wins
                          "2026-12-20": {"s": "hold", "n": 2},
                          "2026-12-21": {"s": "pub", "n": 1}}      # cancelled and undated posts never show


# ---- head --------------------------------------------------------------------------------
@needs_node
def test_greeting_first_name_and_summary_line():
    res = _run(r"""
const g=[0,4,5,11,12,17,18,23].map(dashGreeting);
const names=[dashFirstName({name:'  Ana  Maria Pop '}),dashFirstName({name:''}),dashFirstName(null),dashFirstName({name:'x'.repeat(60)}).length];
const now=new Date(2026,11,16,10,0).getTime();          // a Wednesday
const at=(d,h)=>new Date(2026,11,d,h,0).toISOString();
const posts=[{status:'scheduled',scheduled_for:at(16,15)},{status:'scheduled',scheduled_for:at(20,23)},
  {status:'scheduled',scheduled_for:at(21,9)},{status:'posted',posted_at:at(16,8)},{status:'awaiting_approval',scheduled_for:at(18,9)}];
const appr=[{status:'pending',items:3},{status:'approved',items:5},{status:'pending',items:'x'}];
const c=dashCounts(posts,appr,now), c2=dashCounts(posts,null,now), c0=dashCounts([],[],now);
const out={g,names,c,c2,c0,en:dashSubtitle(c),one:dashSubtitle({week:1,approval:0}),empty:dashSubtitle(c0)};
LOCALE='ro'; out.ro=[dashSubtitle({week:1,approval:0}),dashSubtitle({week:3,approval:0}),dashSubtitle({week:20,approval:0})];
out.roHi=t('dash.hiName',{greet:t('dash.hi.'+dashGreeting(9)),name:'Ana'});
LOCALE='de'; out.de=dashSubtitle({week:0,approval:1});
process.stdout.write(JSON.stringify(out));
""")
    assert res["g"] == ["evening", "evening", "morning", "morning", "afternoon", "afternoon", "evening", "evening"]
    assert res["names"] == ["Ana", "", "", 40]
    assert res["c"] == {"week": 2, "approval": 3}                  # Sunday night counts, next Monday does not
    assert res["c2"] == {"week": 2, "approval": 1}                 # no approvals data: the held posts
    assert res["c0"] == {"week": 0, "approval": 0}
    assert res["en"] == "2 posts go out this week. 3 creatives are waiting for a client’s approval."
    assert res["one"] == "1 post goes out this week."
    assert res["empty"].startswith("Your AI advertising studio")   # nothing to report: the neutral subtitle
    assert res["ro"] == ["1 postare se publică săptămâna aceasta.", "3 postări se publică săptămâna aceasta.",
                         "20 de postări se publică săptămâna aceasta."]
    assert res["roHi"] == "Bună dimineața, Ana"
    assert res["de"] == "1 Anzeige wartet auf die Freigabe eines Kunden."


# ---- activity ----------------------------------------------------------------------------
@needs_node
def test_activity_groups_batches_and_orders_newest_first_with_pins():
    res = _run(r"""
const now=Date.parse('2026-12-16T12:00:00Z'), h=n=>new Date(now-n*3600e3).toISOString();
const posts=[
  {id:'a',group_id:'g1',status:'posted',platform:'facebook',posted_at:h(2),brand:'acme'},
  {id:'b',group_id:'g1',status:'posted',platform:'instagram',posted_at:h(1),brand:'acme'},
  {id:'c',status:'failed',platform:'linkedin',scheduled_for:h(5),brand:'acme'},
  {id:'d',status:'needs_reconnect',platform:'tiktok',scheduled_for:h(-4),brand:'acme'},
  {id:'e',status:'posted',platform:'x',posted_at:h(24*20),brand:'acme'},
  {id:'f',status:'scheduled',platform:'x',scheduled_for:h(-30),brand:'acme'},
  {id:'g',status:'awaiting_approval',platform:'x',scheduled_for:h(-30),brand:'acme'}];
const appr=[{id:'r1',title:'Winter',status:'pending',items:4,createdAt:h(3),brand:'acme'},
  {id:'r2',title:'Spring',status:'approved',items:2,createdAt:h(50),decidedAt:h(0.5),brand:'acme'},
  {id:'r3',title:'Old',status:'canceled',createdAt:h(1)}];
const ev=dashActivity(posts,appr,now,{acme:'Acme'});
const noAppr=dashActivity(posts,undefined,now,{});
const ord=dashFeedOrder(ev,[ev[4].id],3).map(e=>e.kind);
process.stdout.write(JSON.stringify({kinds:ev.map(e=>e.kind),posted:ev.find(e=>e.kind==='posted'),
  texts:ev.map(dashEventText),held:noAppr.filter(e=>e.kind==='held').length,ord,empty:dashActivity([],[],now,{})}));
""")
    # a post waiting for a reconnect is a current state: it sorts as "now"
    assert res["kinds"] == ["reconnect", "apprOk", "posted", "apprWait", "failed"]
    p = res["posted"]
    assert p["n"] == 2 and p["nets"] == ["Facebook", "Instagram"] and p["who"] == "Acme"
    assert res["texts"] == ["A post is waiting: reconnect TikTok to send it.", "“Spring” was approved.",
                            "2 posts went live on Facebook and Instagram.", "“Winter” was sent for approval.",
                            "A post failed on LinkedIn. Open it to retry."]
    assert res["held"] == 1                                        # held posts only when approvals are unknown
    assert res["ord"] == ["failed", "reconnect", "apprOk"]            # the pinned event leads, then newest first
    assert res["empty"] == []


# ---- plan & usage ------------------------------------------------------------------------
@needs_node
def test_plan_rows_cover_unlimited_past_due_and_permissions():
    res = _run(r"""
const acct={plan:'business',plan_name:'Business',status:'active',keys_set:['openai'],
  credits:{included:400,purchased:100,used:450,remaining:50,unlimited:false},publishes:{used:30,remaining:70,unlimited:false}};
const sum={plan:'business',status:'past_due',subscription:{status:'past_due',currentPeriodEnd:'2027-01-05T00:00:00Z'},
  meters:{publishes:{used:30,remaining:70,unlimited:false},brands:{used:2,limit:-1},seats:{used:3,limit:5},byo:{allowed:true}}};
const all={credits:true,calendar:true,team:true,keys:true};
const rows=dashPlanRows(acct,sum,all,2), none=dashPlanRows(acct,sum,{},2);
const unl=dashPlanRows({plan:'agency',credits:{unlimited:true,included:0,used:9},keys_set:[]},{meters:{publishes:{used:4,unlimited:true}}},{},1);
const free=dashPlanRows({plan:'free',credits:{included:10,used:10,remaining:0}},null,{},0);
process.stdout.write(JSON.stringify({rows,none:none.map(r=>r.act),unl,free,html:rows.map(dashRowHTML).join('')}));
""")
    rows = {r["k"]: r for r in res["rows"]}
    assert list(rows) == ["plan", "credits", "publishes", "brands", "keys"]
    assert rows["plan"]["v"] == "Business" and rows["plan"]["tag"] == {"cls": "bad", "text": "Past due"}
    assert rows["plan"]["small"].startswith("· renews ") and rows["plan"]["led"] == "bad"
    assert rows["credits"]["v"] == "50" and rows["credits"]["small"] == "of 500 left" and rows["credits"]["bar"] == 10
    assert rows["credits"]["barCls"] == "bad" and rows["credits"]["act"]["act"] == "topup"
    assert rows["publishes"]["v"] == "30" and rows["publishes"]["small"] == "of 100 this month" and rows["publishes"]["bar"] == 30
    assert rows["brands"]["v"] == "2 · unlimited" and rows["brands"]["small"] == "· 3 of 5 seats"
    assert rows["keys"]["v"] == "1 key added" and rows["keys"]["act"]["act"] == "dashGoKeys"
    assert res["none"] == [None] * 5                               # no permission: no action buttons
    unl = {r["k"]: r for r in res["unl"]}
    assert unl["credits"]["v"] == "Unlimited" and unl["credits"]["bar"] is None and unl["credits"]["small"] == ""
    assert unl["publishes"]["small"] == "this month · unlimited" and unl["publishes"]["bar"] is None
    assert unl["keys"]["v"] == "None added" and unl["keys"]["led"] == "off"
    free = {r["k"]: r for r in res["free"]}
    assert free["plan"]["v"] == "Free" and free["plan"]["tag"] is None
    assert free["credits"]["v"] == "0" and free["credits"]["led"] == "bad" and free["credits"]["bar"] == 0
    assert 'data-act="topup"' in res["html"] and 'width:10%' in res["html"]


@needs_node
def test_publishes_row_counts_scheduled_posts_like_billing():
    """Scheduled posts already hold a publish each (Billing shows "3 of 3 · 4 scheduled · 0
    left"): the dashboard row must not show headroom that is not there."""
    res = _run(r"""
const full=dashPlanRows({plan:'free'},{meters:{publishes:{unlimited:false,allowance:3,purchasedRemaining:0,used:0,
  remaining:3,scheduled:4,available:0}}},{},1);
const some=dashPlanRows({plan:'starter'},{meters:{publishes:{unlimited:false,allowance:30,purchasedRemaining:10,used:5,
  remaining:35,scheduled:1,available:34}}},{},1);
const unl=dashPlanRows({plan:'agency'},{meters:{publishes:{unlimited:true,used:2,scheduled:1}}},{},1);
const pick=r=>r.find(x=>x.k==='publishes');
process.stdout.write(JSON.stringify({full:pick(full),some:pick(some),unl:pick(unl)}));
""")
    f = res["full"]
    assert f["v"] == "3" and f["small"] == "of 3 this month · 4 scheduled"
    assert f["bar"] == 100 and f["led"] == "bad" and f["barCls"] == "bad"
    s = res["some"]                                                # 40 in all, 34 still free
    assert s["v"] == "6" and s["small"] == "of 40 this month · 1 scheduled" and s["bar"] == 15 and s["led"] == ""
    assert res["unl"]["small"] == "this month · unlimited · 1 scheduled" and res["unl"]["bar"] is None


# ---- campaign tiles ----------------------------------------------------------------------
@needs_node
def test_campaign_tile_shows_progress_only_with_real_posts():
    res = _run(r"""
const now=Date.parse('2026-12-16T12:00:00Z');
const r={brand:'acme',headline:'Winter sale',objective:'sales',variants:2,created_at:'2026-12-14T09:00:00Z',
  images:['/gallery/imgAAAAAAAA1','/gallery/imgAAAAAAAA2']};
const alone=dashCampaignTile(r,0,[],now,{acme:'Acme'});
const posts=[{brand:'acme',status:'posted',platform:'instagram',posted_at:'2026-12-15T09:00:00Z',media:[{url:'/gallery/imgAAAAAAAA1'}]},
  {brand:'acme',status:'scheduled',platform:'facebook',scheduled_for:'2026-12-20T09:00:00Z',image:'https://app.test/gallery/imgAAAAAAAA2'},
  {brand:'other',status:'posted',platform:'x',posted_at:'2026-12-15T09:00:00Z',media:[{url:'/gallery/imgAAAAAAAA2'}]}];
const live=dashCampaignTile(r,1,posts,now,{acme:'Acme'});
const all=dashCampaignTile(r,2,posts.map(p=>Object.assign({},p,{status:'posted'})),now,{});
const held=dashCampaignTile(r,0,[{brand:'acme',status:'awaiting_approval',media:[{media_id:'imgAAAAAAAA1'}],scheduled_for:'2026-12-20T09:00:00Z'}],now,{});
process.stdout.write(JSON.stringify({alone,live,all:[all.status,all.prog],held:held.status,
  html:dashTileHTML(alone,0,false,true),htmlLive:dashTileHTML(live,1,true,true)}));
""")
    a = res["alone"]
    assert a["prog"] is None and a["status"] == "ready" and a["nets"] == []
    assert a["title"] == "Winter sale" and a["sub"].startswith("Acme · ") and a["chip"] == "2 variants"
    assert a["when"] == "2 days ago"
    lv = res["live"]
    assert lv["prog"] == {"n": 1, "t": 2} and lv["status"] == "partial" and lv["when"] == "1 of 2 live"
    assert lv["nets"] == ["instagram", "facebook"]                 # the other brand's post is not counted
    assert res["all"] == ["pub", {"n": 2, "t": 2}] and res["held"] == "hold"
    assert 'role="progressbar"' not in res["html"] and 'role="progressbar"' in res["htmlLive"]
    assert 'aria-valuenow="1"' in res["htmlLive"] and 'aria-pressed="true"' in res["htmlLive"]


# ---- escaping ----------------------------------------------------------------------------
def _tags_and_handlers(html: str):
    """(unexpected tags, on* attributes) in the HTML: hostile text must stay text."""
    from html.parser import HTMLParser

    bad_tags, handlers = set(), []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag in ("img", "b", "script", "iframe", "object", "embed") or (tag == "svg" and dict(attrs).get("class") != "ic"):
                bad_tags.add(tag)
            handlers.extend(k for k, _v in attrs if k.startswith("on"))

    P().feed(html)
    return bad_tags, handlers


@needs_node
def test_dashboard_rendering_escapes_hostile_names():
    res = _run(r"""
const EVIL='<img src=x onerror=alert(1)>', now=Date.now();
currentUser={id:'u1',name:EVIL+' Bob',role:'owner'};
brands=[{slug:'acme',name:EVIL}];
current={slug:'acme',name:EVIL,tagline:EVIL,url:'https://acme.test',colors:['#112233','red;background:url(javascript:x)',{hex:'#445566'}],
  languages:['"><b>']};
window.AdPilotPublish={};
DASH.now=now;
DASH.hist=[{brand:'acme',headline:EVIL,category:EVIL,variants:2,created_at:new Date(now-3600e3).toISOString(),images:['/gallery/imgAAAAAAAA1']}];
DASH.posts=[{id:'p1',brand:'acme',status:'scheduled',platform:'"><svg onload=1>',caption:EVIL,scheduled_for:new Date(now+864e5).toISOString(),
  media:[{url:'/gallery/imgAAAAAAAA1'}],permalink:'javascript:alert(1)'},
  {id:'p2',brand:'acme',status:'posted',platform:'x',caption:'ok',posted_at:new Date(now-3600e3).toISOString(),permalink:'javascript:alert(1)'}];
DASH.appr=[{id:'a1',title:EVIL,brand:'acme',status:'pending',items:1,createdAt:new Date(now-60e3).toISOString()}];
DASH.acct={plan:'pro',plan_name:EVIL,status:EVIL,credits:{included:5,used:1},keys_set:[]};
DASH.sum=null; DASH.cal={y:new Date(now).getFullYear(),m:new Date(now).getMonth()};
DASH.mode='recent'; dashRenderAll();
const recent=$('dashTiles').innerHTML;
DASH.mode='sched'; dashRenderCamp();
const sched=$('dashTiles').innerHTML;
const posted=dashPostTile(DASH.posts[1],0,now,{});
process.stdout.write(JSON.stringify({brand:$('dashBrand').innerHTML,recent,sched,plan:$('dashPlanRows').innerHTML,
  pill:$('dashPlanPill').innerHTML,feed:$('dashFeed').innerHTML,hi:$('dashHi').textContent,days:$('dashDays').innerHTML,
  postedLink:posted.link,menu:dashMenuHTML(dashTileMenuItems(posted),0)}));
""")
    for k in ("brand", "recent", "sched", "plan", "pill", "feed", "days"):
        html = res[k]
        assert _tags_and_handlers(html) == (set(), []), k
    assert "&lt;img src=x onerror=alert(1)&gt;" in res["brand"] and "&lt;img" in res["recent"] and "&lt;img" in res["feed"]
    assert all("&lt;img" in res[k] for k in ("sched", "plan", "pill"))
    assert "javascript" not in res["brand"] and "red;background" not in res["brand"]   # only real hex colours
    assert "--mono:conic-gradient(from 210deg,#112233,#445566,#112233)" in res["brand"]
    assert res["hi"].endswith(", <img")                            # textContent: a first name, never HTML
    assert res["postedLink"] == "" and "javascript" not in res["menu"]


# ---- i18n --------------------------------------------------------------------------------
def _tables() -> dict:
    s = _script()
    src = s[s.index("const I18N={"):s.index("\n};\n", s.index("const I18N={")) + 3]
    out = subprocess.run([node, "-"], input=src + "\nprocess.stdout.write(JSON.stringify(I18N));",
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_every_dashboard_string_exists_in_all_five_languages():
    tables = _tables()
    dash = _between(_script(), "const DASH={", "ACT.goSettings=")
    used = {k for k in re.findall(r"\bt\('((?:dash|ob|acct|btn|top)\.[\w.]+)'", dash) if not k.endswith(".")}
    plural = set(re.findall(r"\btn\('(dash\.[\w.]+)'", dash))
    dyn = {"dash.hi." + g for g in ("morning", "afternoon", "evening")} | \
          {"dash.st." + s for s in ("ready", "sched", "hold", "fail", "pub", "partial")} | \
          {"dash.tag." + s for s in ("active", "trial", "pastDue", "canceled", "hold")} | \
          {"dash.lg." + s for s in ("sched", "pub", "hold", "fail")} | \
          {"dash.act.apprWait", "dash.act.apprOk", "dash.act.apprChanges"}
    plural |= {"dash.act.posted", "dash.act.failed", "dash.act.reconnect", "dash.act.held"}
    assert {"dash.loadFail", "dash.options", "dash.qaCreate"} <= used
    for lang in LANGS:
        t = tables[lang]
        for k in sorted(used | dyn):
            assert (t.get(k) or "").strip(), (lang, k)
        for k in sorted(plural):
            assert t.get(k + ".one") and t.get(k + ".other"), (lang, k)
    ro = tables["ro"]
    for k in plural:
        assert ro.get(k + ".few"), k                               # Romanian 2–19
    # the dashboard keys are the same set in every language (Romanian adds .few forms)
    en = {k for k in tables["en"] if k.startswith("dash.")}
    for lang in LANGS[1:]:
        keys = {k for k in tables[lang] if k.startswith("dash.") and not k.endswith(".few")}
        assert keys == en, (lang, en ^ keys)
    for lang in LANGS:
        for k, v in tables[lang].items():
            if k.startswith("dash.") and "{" in tables["en"].get(k.replace(".few", ".other"), ""):
                want = set(re.findall(r"\{(\w+)\}", tables["en"][k.replace(".few", ".other")]))
                assert set(re.findall(r"\{(\w+)\}", v)) == want, (lang, k)


def test_dashboard_popovers_use_their_own_class_names():
    """Regression: the tile / brand menus were created with the class "menu", which the
    shell's own .menu rule (position:fixed; display:none until .open) hid. Every class the
    dashboard gives a popover is db- prefixed and has its own rule."""
    s = _script()
    kinds = re.findall(r"dashOpenPop\(el,'([^']+)'", s)
    assert kinds and all(k.startswith("db-") for k in kinds), kinds
    css = "\n".join(re.findall(r"<style>(.*?)</style>", _html(), re.S))
    for k in set(kinds):
        assert f".db-pop.{k}{{" in css, k
    focus = _between(s, "function dashOpenPop(", "ACT.dashRetry=")
    assert "offsetParent" not in focus                             # null inside positioned/fixed ancestors
