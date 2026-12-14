"""The Clients view of the agency extension: "how it works" card, contact fields, the
pipeline strip per approval and the "Send for review" button — in five languages, built
with textContent only."""
from __future__ import annotations

import json
import re
import subprocess

import pytest

from tests.test_agency_studio_ext import EXT, FAKE_DOM, _node

NEW_KEYS = ["ag.howTitle", "ag.how1", "ag.how2", "ag.how3", "ag.how4", "ag.how5", "ag.contactName",
            "ag.contactEmail", "ag.lang", "ag.editContact", "ag.contactNone", "ag.copyLink", "ag.sendReview",
            "ag.sentOk", "ag.stDraft", "ag.stSent", "ag.stViewed", "ag.stDecision", "ag.stQueue",
            "ag.stScheduled", "ag.stPublished", "ag.reminded", "ag.lang.en", "ag.lang.ro", "ag.lang.el",
            "ag.lang.fr", "ag.lang.de"]


def _run(tmp_path, approvals_rows, clients_rows):
    api = {
        "/agency/clients": {"enabled": True, "clients": clients_rows},
        "/brands": [{"slug": "acme", "name": "Acme"}],
        "/approvals": {"approvals": approvals_rows},
    }
    run = FAKE_DOM + "const API=" + json.dumps(api) + r""";
const rec={i18n:{},views:[],panels:[]}; const calls=[];
global.console={error:(...a)=>errors.push(a.map(String).join(' ')),log(){}};
window.AdPilot={
  esc:s=>s, t:k=>(rec.i18n.en||{})[k]||k, toast:()=>{},
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}, locale:()=>'en'},
  api:(path,opts)=>{ calls.push([path,(opts&&opts.method)||'GET']); const k=path.split('?')[0];
    return k in API ? Promise.resolve(API[k]) : Promise.reject(new Error('no '+path)); },
  registerView:v=>{rec.views.push(v);return true;},
  registerSettingsPanel:p=>{rec.panels.push(p);return true;},
  registerCardAction:()=>true,
};
""" + EXT.read_text(encoding="utf-8") + r"""
const host=new El('div');
rec.views.filter(v=>v.id==='ag-clients').forEach(v=>v.render(host));
function walk(e,f){ f(e); (e.children||[]).forEach(c=>walk(c,f)); }
setTimeout(()=>{
  const steps=[], buttons=[], lis=[];
  walk(host,e=>{ if(e.className&&/\bag-step\b/.test(e.className)) steps.push({t:e._text,c:e.className});
                 if(e.tagName==='BUTTON') buttons.push(e._text);
                 if(e.tagName==='LI') lis.push(e._text); });
  // click "Send for review" on the first pending approval
  let sent=false;
  walk(host,e=>{ if(e.tagName==='BUTTON'&&e._text==='Send for review'&&!sent){ sent=true; e.listeners.click[0](); } });
  setTimeout(()=>{
    process.stdout.write(JSON.stringify({i18n:rec.i18n, steps, buttons, lis, errors, calls, texts}));
  },20);
},50);
"""
    f = tmp_path / "run.js"
    f.write_text(run, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    _node()
    rows = [
        {"id": "ap_1", "title": "Spring", "brand": "acme", "status": "pending", "version": 1, "items": 2,
         "createdAt": "2026-12-01T00:00:00Z", "sentAt": "2026-12-02T10:00:00Z", "sentTo": "jane@acme.com",
         "viewedAt": None, "remindedAt": "2026-12-04T10:00:00Z", "publishState": None},
        {"id": "ap_2", "title": "<img src=x>", "brand": "acme", "status": "approved", "version": 2, "items": 1,
         "createdAt": "2026-12-01T00:00:00Z", "sentAt": "2026-12-02T10:00:00Z", "sentTo": "jane@acme.com",
         "viewedAt": "2026-12-02T11:00:00Z", "decidedAt": "2026-12-02T12:00:00Z", "remindedAt": None,
         "publishState": "published"},
        {"id": "ap_3", "title": "Draft only", "brand": "acme", "status": "changes_requested", "version": 1, "items": 1,
         "createdAt": "2026-12-01T00:00:00Z", "sentAt": None, "sentTo": None, "viewedAt": None,
         "remindedAt": None, "publishState": None},
    ]
    clients_rows = [{"id": "c_1", "name": "Acme", "brands": ["acme"], "requireApproval": True,
                     "contactName": "Jane <b>D</b>", "contactEmail": "jane@acme.com", "contactLang": "ro"},
                    {"id": "c_2", "name": "Bolt", "brands": [], "requireApproval": False,
                     "contactName": "", "contactEmail": "", "contactLang": "en"}]
    return _run(tmp_path_factory.mktemp("ui"), rows, clients_rows)


def test_new_strings_exist_in_all_five_languages(rendered):
    tables = rendered["i18n"]
    assert sorted(tables) == ["de", "el", "en", "fr", "ro"]
    for lang, table in tables.items():
        missing = [k for k in NEW_KEYS if not table.get(k)]
        assert not missing, (lang, missing)
    # five distinct translations of the step texts (not copies of English)
    for k in ("ag.how1", "ag.sendReview", "ag.stSent"):
        assert len({tables[lang][k] for lang in tables}) == 5, k
    # the Romanian studio strings stay informal, the client-facing words formal are elsewhere
    assert "dumneavoastră" not in " ".join(tables["ro"][k] for k in NEW_KEYS)


def test_how_it_works_card_has_five_steps(rendered):
    assert rendered["errors"] == []
    assert len(rendered["lis"]) == 5
    assert rendered["lis"][0].startswith("Add the client") and "48 hours" in rendered["lis"][3]


def test_contact_fields_and_editor_are_rendered_as_text(rendered):
    texts = rendered["texts"]
    assert any("Jane <b>D</b> · jane@acme.com · Română" == t for t in texts)      # never parsed as markup
    assert any(t.startswith("No contact email yet") for t in texts)
    assert rendered["buttons"].count("Edit contact") == 2 and "Add" in rendered["buttons"]


def test_pipeline_strip_per_approval(rendered):
    steps = rendered["steps"]
    # three approvals x five stages
    assert len(steps) == 15
    by_row = [steps[i:i + 5] for i in range(0, 15, 5)]
    pend, appr, chg = by_row
    assert pend[0]["t"] == "Draft" and "done" in pend[0]["c"]
    assert pend[1]["t"].startswith("Sent · ") and pend[1]["t"].endswith("· jane@acme.com") and "done" in pend[1]["c"]
    assert pend[2]["t"] == "Viewed" and "done" not in pend[2]["c"]
    assert pend[3]["t"] == "Decision" and "now" in pend[3]["c"]
    assert pend[4]["t"] == "Scheduled / Published" and "done" not in pend[4]["c"]
    assert appr[2]["t"].startswith("Viewed · ") and appr[3]["t"].startswith("Approved · ") and appr[4]["t"] == "Published"
    assert all("done" in s["c"] for s in appr)
    assert chg[1]["t"] == "Sent" and "done" not in chg[1]["c"]
    assert chg[3]["t"] == "Changes requested" and "bad" in chg[3]["c"]
    assert any(t.startswith("Reminder sent · ") for t in rendered["texts"])
    # the untrusted title is a text node
    assert "<img src=x>" in rendered["texts"]


def test_send_for_review_button_posts_to_the_send_route(rendered):
    assert rendered["buttons"].count("Send for review") == 1          # only the pending one
    assert rendered["buttons"].count("Copy link") == 3
    assert ["/approvals/ap_1/send", "POST"] in rendered["calls"]


def test_no_colour_literals_or_markup_in_the_clients_code():
    src = EXT.read_text(encoding="utf-8")
    block = src[src.index("= Clients\n"):src.index("= Ads & analytics\n")]
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|rgba?\(", block)
    assert ".innerHTML" not in block and "insertAdjacentHTML" not in block
