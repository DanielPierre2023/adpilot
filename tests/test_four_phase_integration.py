"""One tenant, one ledger, all fourteen capabilities, no real provider or publication."""

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from adpilot import netguard
from adpilot.brand import export
from adpilot.intelligence import code_map
from adpilot.private_tools import protocol
from scripts.build_code_map import index
from test_agency_api import env, _key, _auth
from test_private_tools import lab, start, finish, paired, task, wav
from test_tool_control import policy
from test_webtools import web, SOURCE, RUN, PAGE, mock_places


def test_campaign_rehearsal(web, lab, tmp_path, monkeypatch):
    owner, aid = web.owner, web.aid
    assert aid == lab.aid
    uid = owner.get("/auth/me").json()["id"]
    for flag in ("TOOL_CONTROL", "TOOL_CATALOG", "INTEL_EXPORT", "INTELLIGENCE"):
        monkeypatch.setenv("ADPILOT_" + flag, aid)
    policy(owner, tools=["schedule_post"], data_classes=["public"])
    automation = TestClient(
        web.app, headers=_auth(_key(owner, ["read", "publish"])["key"])
    )
    tools = automation.get("/api/v1/tool-catalog").json()["tools"]
    assert any(t["id"] == "schedule_post" and t["requires_preview"] for t in tools)

    # Real Python symbol index scoped to an authorized engineering user.
    artifact = tmp_path / "symbols.json"
    artifact.write_text(
        json.dumps(index(Path(__file__).resolve().parents[1], "a" * 40, "123"))
    )
    monkeypatch.setattr(code_map, "ARTIFACT", artifact)
    admin = web.admin
    monkeypatch.setenv(
        "ADPILOT_CODE_MAP_ACL",
        json.dumps({code_map.REPO: [admin.get("/auth/me").json()["id"]]}),
    )
    symbol = "/internal/code-map?q=intel_export"
    assert owner.get(symbol).status_code == 403
    assert (
        admin.get(symbol).json()["results"][0]["path"] == "adpilot/api/routes_intel.py"
    )

    def documentation(url, **kw):
        return netguard.SafeResponse(
            200,
            {"content-type": "text/html"},
            b'<main><h2 id="parser">Parser</h2><p>The parser reads HTML product pages.</p></main>',
            url,
        )

    monkeypatch.setattr(netguard, "safe_get", documentation)
    doc = owner.post("/docs/search", json={"query": "parser", "provider": "python"})
    assert doc.json()["status"] == "source_matched"
    with monkeypatch.context() as m:
        mock_places(m, lambda req: httpx.Response(200, json={"places": []}))
        assert (
            owner.post("/places/search", json={"query": "Art studios Cyprus"}).json()[
                "results"
            ]
            == []
        )

    def site(url, deadline, robots=False):
        if robots:
            return ""
        return (
            PAGE
            + '<script type="application/ld+json">{"@type":"Product","name":"Print kit","sku":"K1"}</script>'
        )

    monkeypatch.setattr(export, "fetch", site)
    products = owner.post("/brands/acme/intel/export", json={"rights_confirmed": True})
    assert products.json()["records"][0]["fields"]["sku"] == "K1"
    owner.put(
        "/brands/acme/design-tokens",
        json={
            "expected_version": 0,
            "tokens": {"background": "#112233"},
            "headline": "Print kit",
        },
    ).raise_for_status()
    site_data = owner.post("/site-rebuilds", json=SOURCE).json()
    assert "#112233" in site_data["html"]
    assert owner.get("/site-rebuilds/" + site_data["id"] + "/export").status_code == 409
    rid = owner.post("/browser-runs", json=RUN).json()["id"]
    lease = web.worker.post("/web-worker/claim").json()["job"]
    assert lease["id"] == rid

    draft = owner.post(
        "/marketing-skills/social-post/draft",
        json=dict(brand="acme", reviewer=uid, request_id="social-001"),
    ).json()
    plan = automation.post(
        "/api/v1/assistant/preview",
        json=dict(
            brand="acme",
            reviewer=uid,
            request_id="social-001",
            steps=[dict(intent="find"), dict(intent="publish", draft_id=draft["id"])],
        ),
    )
    assert "no-store" in plan.headers["cache-control"]
    assert plan.json()["executed_actions"] == 0
    confirm = plan.json()["steps"][-1]["review"]["confirmation"]
    assert confirm["arguments"]["caption"] == draft["output"]
    owner.post("/actions/inspect", json=confirm).raise_for_status()

    voice, jid, consent = start(lab)
    pad, auth = paired(lab, "desktop")
    text = draft["output"][:1000]
    owner.post("/desktop/jobs", json=dict(task(auth), text=text)).raise_for_status()
    packet = protocol.verify(auth, pad.post("/private-device/poll").json(), "claimed")
    assert packet["text"] == text
    ticket = {"job": packet["job"]}
    pad.post("/private-device/approve", json=ticket).raise_for_status()
    assert finish(voice, jid).status_code == 200
    audio = "/local-voice/" + jid + "/audio"
    assert owner.get(audio).content == wav()
    owner.delete(consent).raise_for_status()
    assert owner.get(audio).status_code == 404
    assert pad.post("/private-device/check", json=ticket).json()["active"]
    pad.post(
        "/private-device/finish", json=dict(ticket, status="completed")
    ).raise_for_status()
    assert web.worker.post("/web-worker/check", json=lease).json()["active"]
    assert (
        owner.post("/browser-runs/" + rid + "/cancel").json()["status"] == "cancelled"
    )
    policy(owner, rev=1, tools=["schedule_post"], data_classes=["public"])
    assert owner.post("/actions/confirm", json=confirm).status_code == 409
    assert owner.get("/actions/policy").json()["used_units"] == 0
