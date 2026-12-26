"""Offline regression and tenant boundary tests for Studio tools."""

import json
from fastapi.testclient import TestClient
import pytest
from test_agency_api import env, _brand, _auth
from test_tool_control import tenant, policy
from adpilot import brand_memory, netguard
from adpilot.intelligence import code_map
from scripts.build_code_map import index


@pytest.fixture
def studio(tenant, monkeypatch):
    monkeypatch.setenv("ADPILOT_INTELLIGENCE", tenant[-1])
    return tenant


def test_gates(tenant):
    owner, c, k, uid, aid = tenant
    assert owner.get("/intelligence/capabilities").json()["tools"] == []
    assert owner.get("/brands/acme/design-tokens").status_code == 404
    assert c.get("/marketing-skills?brand=acme").status_code in (401, 403)


def test_docs(studio, monkeypatch):
    owner = studio[0]

    def get(url, **opts):
        assert (
            url.startswith("https://docs.python.org/") and not opts["follow_redirects"]
        )
        return netguard.SafeResponse(
            200,
            {
                "content-type": "text/html",
                "last-modified": "Mon, 01 Jan 2001 00:00:00 GMT",
            },
            b'<main><h2 id="parser">Parser</h2><script>do not use</script><p>A parser can read document fragments.</p><p>The parser receives an input string.</p></main>',
            url,
        )

    monkeypatch.setattr(netguard, "safe_get", get)

    def search(**kwargs):
        return owner.post(
            "/docs/search", json={"query": "parser", "provider": "python", **kwargs}
        )

    res = search().json()
    assert (
        res["freshness"] == "stale" and len(res["results"]) == 2 and res["retrieved_at"]
    )
    assert res["results"][0]["section_url"].endswith(
        "#parser"
    ) and "do not use" not in str(res)
    assert search(url="https://example.invalid").status_code == 422
    monkeypatch.setattr(
        netguard,
        "safe_get",
        lambda url, **kw: netguard.SafeResponse(
            302, {"location": "https://example.invalid"}, b"", url
        ),
    )
    assert search().json()["status"] == "unverified"


def test_code_map(env, tmp_path, monkeypatch):
    app, admin, owner, aid = env
    folder = tmp_path / "adpilot/api"
    folder.mkdir(parents=True)
    (folder / "example.py").write_text(
        "raise RuntimeError()\ndef helper(): return 1\ndef build(): return helper()\n"
    )
    (tmp_path / "adpilot/private.py").write_text("not valid python!")
    file = tmp_path / "index.json"
    file.write_text(json.dumps(index(tmp_path, "a" * 40, "12")))
    monkeypatch.setattr(code_map, "ARTIFACT", file)
    path = "/internal/code-map?q=helper&revision=" + "b" * 40
    for client in (owner, admin):
        res = client.get(path)
        assert res.status_code == 403 and "example.py" not in res.text
    monkeypatch.setenv(
        "ADPILOT_CODE_MAP_ACL",
        json.dumps({code_map.REPO: [admin.get("/auth/me").json()["id"]]}),
    )
    data = admin.get(path).json()
    assert data["freshness"] == "stale"
    hit = data["results"][0]
    assert hit["url"].endswith("example.py#L2-L2") and hit["callers"][0][
        "symbol"
    ].endswith(".build")
    file.unlink()
    assert admin.get(path).status_code == 503


def test_design(studio):
    owner, c, k, uid, aid = studio
    path = "/brands/acme/design-tokens"
    data = dict(headline="Open studio", tokens={})
    check = owner.post(path + "/preview", json=data).json()
    assert check["can_promote"] and len(check["previews"]) == 2
    assert (
        owner.put(
            path, json=dict(data, tokens={"foreground": "#102d3a"}, expected_version=0)
        ).status_code
        == 422
    )
    assert (
        owner.put(
            path, json=dict(data, headline="W" * 295, expected_version=0)
        ).status_code
        == 422
    )
    for v, color in enumerate(["#112233", "#002211"]):
        body = dict(data, tokens={"background": color}, expected_version=v)
        assert owner.put(path, json=body).json()["version"] == v + 1
        assert owner.put(path, json=body).status_code == 409
    assert (
        owner.post(
            path + "/restore", json=dict(expected_version=2, from_version=1)
        ).json()["version"]
        == 3
    )
    assert owner.get(path).json()["tokens"]["background"] == "#112233"
    assert owner.get("/brands/unknown/design-tokens").status_code == 404


def test_matrix(studio, monkeypatch):
    owner, other, k, uid, aid = studio
    second = other.post(
        "/auth/signup", json={"email": "other@agency.com", "password": "password1"}
    ).json()["accountId"]
    monkeypatch.setenv("ADPILOT_INTELLIGENCE", "*")
    _brand(other, "acme")
    for actor, foreign, account, product, deny in [
        (owner, other, aid, "Saffron", "Mandarin"),
        (other, owner, second, "Mandarin", "Saffron"),
    ]:
        brand_memory.save(
            "acme",
            account,
            brand_memory.BrandMemory(
                product_refs=[{"name": product}],
                banned_words=[deny],
                disclaimers=[{"text": product + " disclosure"}],
                approved_claims=[
                    {"text": "Unsupported"},
                    {"text": product + " available.", "evidence": "catalog", "product": product},
                ],
            ),
        )
        tasks = actor.get("/marketing-skills?brand=acme").json()["skills"]
        assert len(tasks) == 32
        for task in tasks:
            path = "/marketing-skills/" + task["id"] + "/draft"
            req = dict(
                brand="acme",
                reviewer=actor.get("/auth/me").json()["id"],
                product=product,
                request_id="sample-" + task["id"],
            )
            res = actor.post(path, json=req)
            assert res.status_code == 200, res.text
            item = res.json()
            assert (
                item["status"] == "draft" and product + " disclosure" in item["output"]
            )
            lines = item["output"].splitlines()
            if task["id"] == "newsletter":
                assert len(lines[2].split()) == 80
            if task["id"] == "partner-pitch":
                assert len(lines[1].split()) == 90
            if task["id"] == "social-post":
                assert product + " available." in lines[0]
                assert len(item["output"]) < 250
            assert deny not in res.text and "Unsupported" not in res.text
        assert actor.post(path, json=req).json()["id"] == item["id"]
        assert actor.post(path, json=dict(req, product=deny)).status_code == 422
        assert actor.post(path, json=dict(req, product="")).status_code == 409
        draft = "/marketing-skills/drafts/" + item["id"]
        assert (
            foreign.get(draft).status_code == 404
            and actor.get(draft).status_code == 200
        )


def test_plans(studio, monkeypatch):
    owner, c, k, uid, aid = studio
    from adpilot.api import agency_api

    policy(owner, tools=["schedule_post"], data_classes=["public"])
    calls = []

    def record(*a, **kw):
        calls.append(kw)
        return {"held_for_approval": True}

    monkeypatch.setattr(agency_api, "schedule_post", record)
    body = dict(
        brand="acme", reviewer=uid, request_id="action-001", steps=[dict(intent="find")]
    )
    assert (
        owner.post("/assistant/preview", json=body).json()["steps"][0]["result"][0][
            "slug"
        ]
        == "acme"
    )

    def preview():
        return c.post("/api/v1/assistant/preview", json=body, headers=_auth(k["key"]))

    body["steps"].append(dict(intent="shell"))
    assert preview().status_code == 422
    body["steps"][-1] = dict(intent="publish", arguments={"caption": "Local example"})
    res = preview()
    assert res.status_code == 200, res.text
    confirm = res.json()["steps"][-1]["review"]["confirmation"]
    assert (
        preview().json()["steps"][-1]["review"]["confirmation"] == confirm and not calls
    )
    body["steps"][-1]["arguments"]["caption"] = "Changed"
    assert preview().status_code == 409
    assert owner.post("/actions/confirm", json=confirm).status_code == 200
    owner.post("/actions/confirm", json=confirm)
    assert len(calls) == 1


def test_approval_invalidated_by_memory_changes(studio, monkeypatch):
    owner, c, k, uid, aid = studio
    policy(owner, tools=["schedule_post"], data_classes=["public"])
    draft = owner.post(
        "/marketing-skills/social-post/draft",
        json={"brand": "acme", "reviewer": uid, "request_id": "social-001"},
    ).json()
    body = dict(
        brand="acme",
        reviewer=uid,
        request_id="social-001",
        steps=[dict(intent="publish", draft_id=draft["id"])],
    )

    def preview():
        return c.post("/api/v1/assistant/preview", json=body, headers=_auth(k["key"]))

    review = preview().json()["steps"][0]["review"]
    confirm = review["confirmation"]
    assert confirm["arguments"]["caption"] == draft["output"]
    assert owner.post("/actions/inspect", json=confirm).status_code == 200
    with monkeypatch.context() as m:
        m.setenv("ADPILOT_INTELLIGENCE_TOOLS", "skills")
        assert owner.post("/actions/inspect", json=confirm).status_code == 404
    brand_memory.save("acme", aid, brand_memory.BrandMemory(banned_words=["Acme"]))
    assert preview().status_code == 409
    assert owner.post("/actions/inspect", json=confirm).status_code == 409
    assert (
        owner.post(
            "/marketing-skills/social-post/draft",
            json={"brand": "acme", "reviewer": uid, "request_id": "social-002"},
        ).status_code
        == 422
    )


def test_failed_read_stops_plan(studio, monkeypatch):
    owner, c, k, uid, aid = studio
    from adpilot.api import tool_control

    monkeypatch.setattr(
        tool_control,
        "preview",
        lambda *a, **kw: pytest.fail("action after failed read"),
    )
    body = dict(
        brand="acme",
        reviewer=uid,
        request_id="read-001",
        steps=[
            dict(intent="job", arguments={"job_id": "j" + "a" * 25}),
            dict(intent="campaign"),
        ],
    )
    assert (
        c.post(
            "/api/v1/assistant/preview", json=body, headers=_auth(k["key"])
        ).status_code
        == 404
    )
    body["steps"].reverse()
    assert (
        c.post(
            "/api/v1/assistant/preview", json=body, headers=_auth(k["key"])
        ).status_code
        == 422
    )


def test_applied_design_is_tenant_bound(studio):
    from adpilot.intelligence import design

    owner, c, k, uid, aid = studio
    sample = {
        "tokens": {"margin_percent": 9, "family": "Poppins"},
        "headline": "Studio",
        "expected_version": 0,
    }
    assert owner.put("/brands/acme/design-tokens", json=sample).status_code == 200
    concept = design.Concept("sample", brand="acme")
    design.apply_active(concept, "other")
    assert concept.margin_percent is None
    design.apply_active(concept, aid)
    assert concept.margin_percent == 9 and concept.head_family == "Poppins"


def test_document_alias_shares_deadline(studio, monkeypatch):
    from adpilot.intelligence import references
    from types import SimpleNamespace

    clock = iter([0, 0, 7])
    calls = []

    def redirect(url, **opts):
        calls.append(url)
        return netguard.SafeResponse(301, {}, b"", url)

    monkeypatch.setattr(
        references, "time", SimpleNamespace(monotonic=lambda: next(clock))
    )
    monkeypatch.setattr(netguard, "safe_get", redirect)
    assert references.search("anthropic", "plugins")["status"] == "unverified"
    assert len(calls) == 1
