"""Integration tests use the real session, API key and agency services."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from test_agency_api import env, _plan, _brand, _key, _auth, _mcp


@pytest.fixture
def tenant(env, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    for flag in ("TOOL_CATALOG", "TOOL_CONTROL", "INTEL_EXPORT"):
        monkeypatch.setenv("ADPILOT_" + flag, aid)
    client = TestClient(app)
    key = _key(owner, ["read", "generate", "approvals", "publish"])
    from adpilot import apikeys

    uid = apikeys.verify(key["key"])["user"]["id"]
    return owner, client, key, uid, aid


def policy(owner, rev=0, **changes):
    body = dict(
        brands=["acme"],
        roles=["owner"],
        tools=["create_campaign_kit"],
        data_classes=["brand"],
        daily_units=4,
        max_units=3,
        separate_reviewer=False,
    )
    body.update(changes)
    r = owner.put("/actions/policy", json={"expected_version": rev, "policy": body})
    assert r.status_code == 200, r.text
    return r.json()


def preview(t, key="example-001", **args):
    owner, c, k, uid, aid = t
    body = {
        "tool": "create_campaign_kit",
        "version": 1,
        "reviewer": uid,
        "idempotency_key": key,
        "arguments": {"brand": "acme", "n_variants": 2, **args},
    }
    return c.post("/actions/preview", headers=_auth(k["key"]), json=body)


def test_catalog_revocation(tenant):
    owner, c, k, _, aid = tenant
    headers = _auth(k["key"])
    r = c.get("/api/v1/tool-catalog", headers=headers)
    assert r.status_code == 200, r.text
    assert {x["id"] for x in r.json()["tools"]} == {
        "list_brands",
        "get_job",
        "list_creatives",
        "list_localizations",
    }
    policy(owner)
    tools = c.get("/api/v1/tool-catalog", headers=headers).json()["tools"]
    kit = next(x for x in tools if x["id"] == "create_campaign_kit")
    assert (
        kit["brands"] == ["acme"]
        and kit["input_schema"]["additionalProperties"] is False
    )
    assert c.get("/api/v1/tool-catalog?version=2", headers=headers).status_code == 422
    assert owner.delete("/account/api-keys/" + k["id"]).status_code == 200
    assert c.get("/api/v1/tool-catalog", headers=headers).status_code == 401
    assert (
        _mcp(
            c, k["key"], "tools/call", {"name": "list_brands", "arguments": {}}
        ).status_code
        == 401
    )


def test_policy_and_race(tenant):
    owner, c, k, uid, aid = tenant
    assert preview(tenant).status_code == 403
    assert (
        c.post(
            "/api/v1/campaign-kits", headers=_auth(k["key"]), json={"brand": "acme"}
        ).status_code
        == 403
    )
    policy(owner)
    assert preview(tenant, n_variants=4).status_code == 403
    r = preview(tenant)
    assert r.status_code == 200, r.text
    body = r.json()["confirmation"]
    assert (
        owner.post(
            "/actions/confirm",
            json={**body, "arguments": {"brand": "acme", "n_variants": 1}},
        ).status_code
        == 409
    )

    def confirm(_):
        return owner.post("/actions/confirm", json=body)

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(confirm, range(2)))
    assert sorted(x.status_code for x in results) == [200, 409], [
        x.text for x in results
    ]
    assert owner.get("/actions/policy").json()["used_units"] == 2


def test_contracts_and_missing_access(tenant):
    from dataclasses import replace
    from adpilot.api import tool_control as ctl

    owner, c, k, uid, aid = tenant
    tool = ctl.TOOLS["create_campaign_kit"]
    for specs in [[tool, tool], [replace(tool, version=2)]]:
        with pytest.raises(ValueError):
            ctl.registry(specs)
    policy(owner, separate_reviewer=True)
    assert preview(tenant).status_code == 403
    assert c.post("/actions/preview", json={}).status_code == 401
    assert c.get("/actions/policy").status_code == 401
    assert preview(tenant, brand="other").status_code == 404
    assert preview(tenant, account_id="other").status_code == 422
    assert preview(tenant, n_variants=True).status_code == 422
    assert _mcp(
        c,
        k["key"],
        "tools/call",
        {"name": "create_campaign_kit", "arguments": {"brand": "acme"}},
    ).json()["result"]["isError"]
    read = _key(owner, ["read"])
    assert preview((owner, c, read, uid, aid)).status_code == 403


def test_independent_reviewer_and_scope(tenant):
    owner, c, k, uid, aid = tenant
    _brand(owner, "bolt")
    m = owner.post(
        "/account/members",
        json={
            "email": "member@example.org",
            "password": "memberpass1",
            "permissions": ["keys.manage", "campaigns.view", "campaigns.manage"],
        },
    ).json()
    mem = TestClient(c.app)
    assert (
        mem.post(
            "/auth/login",
            json={"email": "member@example.org", "password": "memberpass1"},
        ).status_code
        == 200
    )
    mk = _key(mem, ["read", "generate"])
    client = owner.post(
        "/agency/clients", json={"name": "Acme", "brands": ["acme"]}
    ).json()
    owner.put(
        f"/agency/access/{m['id']}",
        json={"restricted": True, "clients": [client["id"]]},
    )
    policy(
        owner,
        separate_reviewer=True,
        roles=["member", "editor"],
        brands=["acme", "bolt"],
    )
    assert all(
        t["brands"] == ["acme"]
        for t in c.get("/api/v1/tool-catalog", headers=_auth(mk["key"])).json()["tools"]
    )
    team = (owner, c, mk, uid, aid)
    assert preview(team, brand="bolt").status_code == 404
    r = preview(team)
    assert r.status_code == 200, r.text
    body = r.json()["confirmation"]
    assert mem.post("/actions/confirm", json=body).status_code == 403
    assert owner.post("/actions/inspect", json=body).json()["actor"] == m["id"]
    assert owner.get("/actions/policy").json()["used_units"] == 0
    assert owner.post("/actions/confirm", json=body).status_code == 200


def test_policy_revision_restore_and_revoke(tenant):
    owner, c, k, uid, aid = tenant
    original = policy(owner)
    body = preview(tenant).json()["confirmation"]
    assert preview(tenant).json()["confirmation"] == body
    assert preview(tenant, n_variants=1).status_code == 409
    policy(owner, 1, data_classes=[])
    assert preview(tenant, "key-test-02").status_code == 403
    assert owner.post("/actions/confirm", json=body).status_code == 409
    assert (
        owner.put(
            "/actions/policy",
            json={"expected_version": 1, "policy": original["policy"]},
        ).status_code
        == 409
    )
    restored = owner.post(
        "/actions/policy/restore", json={"expected_version": 2, "from_version": 1}
    ).json()
    assert restored["version"] == 3 and restored["policy"] == original["policy"]
    assert owner.post("/actions/confirm", json=body).status_code == 409
    current = preview(tenant, "key-test-03").json()["confirmation"]
    owner.delete("/account/api-keys/" + k["id"])
    assert owner.post("/actions/confirm", json=current).status_code == 403


def test_uncertain_dispatch_reconciliation_and_budget(tenant, monkeypatch):
    from adpilot.api import agency_api

    owner, c, k, uid, aid = tenant
    policy(owner, daily_units=2)
    body = preview(tenant).json()["confirmation"]

    def ambiguous(*args, **kwargs):
        raise TimeoutError("do not disclose this")

    monkeypatch.setattr(agency_api, "create_campaign_kit", ambiguous)
    response = owner.post("/actions/confirm", json=body)
    assert response.status_code == 502 and "disclose" not in response.text
    ledger = "/actions/ledger/" + body["action_id"]
    assert owner.get(ledger).json()["status"] == "uncertain"
    assert owner.post("/actions/confirm", json=body).status_code == 409
    other = preview(tenant, "example-002").json()["confirmation"]
    assert owner.post("/actions/confirm", json=other).status_code == 403
    resolution = {"outcome": "not_executed", "evidence_ref": "OPS-452"}
    assert owner.post(ledger + "/reconcile", json=resolution).status_code == 200
    assert owner.post(ledger + "/reconcile", json=resolution).status_code == 409
    assert owner.get("/actions/policy").json()["used_units"] == 0
    assert owner.post("/actions/confirm", json=body).status_code == 409


def test_expiry_freeze_and_worker_policy(tenant, monkeypatch):
    from adpilot.api import tool_control as ctl
    from adpilot import jobs

    owner, c, k, uid, aid = tenant
    policy(owner)
    body = preview(tenant).json()["confirmation"]
    with monkeypatch.context() as m:
        m.setenv("ADPILOT_TOOL_FREEZE", aid)
        assert owner.post("/actions/confirm", json=body).status_code == 403
    with monkeypatch.context() as m:
        now = ctl.time.time()
        m.setattr(ctl.time, "time", lambda: now + 301)
        assert owner.post("/actions/confirm", json=body).status_code == 409
    body = preview(tenant, "example-003").json()["confirmation"]
    job = owner.post("/actions/confirm", json=body).json()["result"]
    policy(owner, 1, tools=[])
    jobs.run_pending(limit=5)
    assert jobs.get(job["id"], aid)["status"] == "failed"


def test_post_and_review_dispatch(tenant, monkeypatch):
    import base64
    from test_agency_api import PNG
    from adpilot.publish import graph

    def no_provider(*a, **kw):
        pytest.fail("unexpected provider call")

    monkeypatch.setattr(graph, "request", no_provider)
    owner, c, k, uid, aid = tenant
    policy(
        owner,
        tools=["schedule_post", "request_approval"],
        data_classes=["public", "creative"],
    )
    img = owner.post(
        "/media/upload",
        json={"image": "data:image/png;base64," + base64.b64encode(PNG).decode()},
    ).json()
    owner.post(
        "/agency/clients",
        json={"name": "Acme", "brands": ["acme"], "requireApproval": True},
    )
    for tool, args in [
        ("schedule_post", {"caption": "Local example"}),
        (
            "request_approval",
            {"items": [{"kind": "image", "ref": img["id"]}], "review_link": False},
        ),
    ]:
        body = {
            "tool": tool,
            "version": 1,
            "reviewer": uid,
            "idempotency_key": "test-" + tool,
            "arguments": {"brand": "acme", **args},
        }
        res = c.post("/actions/preview", headers=_auth(k["key"]), json=body)
        assert res.status_code == 200, res.text
        confirm = owner.post("/actions/confirm", json=res.json()["confirmation"])
        assert confirm.status_code == 200, confirm.text
        result = confirm.json()["result"]
        if tool == "schedule_post":
            assert result["held_for_approval"]
        else:
            assert result["approval"]["status"] == "pending"


def test_ambiguous_intent_blocks_different_key(tenant, monkeypatch):
    from adpilot.api import agency_api

    owner, c, k, uid, aid = tenant
    policy(owner)
    bodies = [
        preview(tenant, k).json()["confirmation"]
        for k in ("key-one-101", "key-two-102")
    ]
    calls = []

    def failed(*a, **kw):
        calls.append(1)
        raise TimeoutError()

    monkeypatch.setattr(agency_api, "create_campaign_kit", failed)
    assert owner.post("/actions/confirm", json=bodies[0]).status_code == 502
    assert owner.post("/actions/confirm", json=bodies[1]).status_code == 409
    assert len(calls) == 1


def test_competing_budget(tenant):
    owner, c, k, uid, aid = tenant
    policy(owner, daily_units=2)
    bodies = [
        preview(tenant, "action-00" + s, focus=s).json()["confirmation"]
        for s in ("blue", "green")
    ]
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda b: owner.post("/actions/confirm", json=b), bodies)
        )
    assert sorted(x.status_code for x in results) in ([200, 403], [200, 409])
    assert owner.get("/actions/policy").json()["used_units"] == 2


def test_unrelated_tenant_cannot_confirm_or_view(tenant, monkeypatch):
    owner, c, k, uid, aid = tenant
    policy(owner)
    body = preview(tenant).json()["confirmation"]
    other = TestClient(c.app)
    assert (
        other.post(
            "/auth/signup", json={"email": "other@example.com", "password": "password1"}
        ).status_code
        == 200
    )
    monkeypatch.setenv("ADPILOT_TOOL_CONTROL", "*")
    assert other.post("/actions/confirm", json=body).status_code == 404
    assert other.get("/actions/ledger/" + body["action_id"]).status_code == 404
    assert other.get("/actions/policy").json()["version"] == 0


def test_corrupt_local_ledger_never_reinitialized(tenant):
    from adpilot.store import get_store

    owner, c, k, uid, aid = tenant
    policy(owner)
    store = get_store()
    path, _ = store._control_state(aid)
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        store.control_read(aid, "policy")


def test_inspect_after_numeric_store_roundtrip(tenant, monkeypatch):
    from adpilot.store.jsonstore import JSONStore

    owner = tenant[0]
    policy(owner)
    read = JSONStore.control_read

    def read_numbers(store, aid, rid):
        record = read(store, aid, rid).copy()
        for k in ("version", "units", "policy_version", "seq"):
            if type(record.get(k)) is int:
                record[k] = float(record[k])
        return record

    monkeypatch.setattr(JSONStore, "control_read", read_numbers)
    body = preview(tenant).json()["confirmation"]
    response = owner.post("/actions/inspect", json=body)
    assert response.status_code == 200, response.text
    changed = {**body, "arguments": {**body["arguments"], "n_variants": 3}}
    assert owner.post("/actions/inspect", json=changed).status_code == 409
    assert owner.get("/actions/policy").json()["used_units"] == 0


@pytest.mark.parametrize(
    "value", [True, False, None, "1", 1.5, 0, -1, 2**53, float("inf"), float("nan")]
)
def test_approval_metadata_rejects_invalid_values(value):
    from fastapi import HTTPException
    from adpilot.api.tool_control import _approval_number

    with pytest.raises(HTTPException) as exc:
        _approval_number(value)
    assert exc.value.status_code == 409
