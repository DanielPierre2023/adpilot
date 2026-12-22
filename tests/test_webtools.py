"""No external access. Fixtures exercise production session and tenant boundaries."""

import json
from types import SimpleNamespace
import httpx
import pytest
from fastapi.testclient import TestClient
from test_agency_api import env, _brand, _plan
from adpilot.brand import export
from adpilot.webtools import browser, places
from adpilot.store import get_store

ORIGIN = "https://acme.example.com"
SOURCE = dict(brand="acme", origin=ORIGIN, path="/catalog", rights_confirmed=True)
RUN = dict(**SOURCE, request_id="browser-0001")
PAGE = """<html lang="en"><title>Public</title><body><main><h1>Local studio</h1>
<p>Explore our workshops.</p><h2>Classes</h2><p>Learn printing.</p><script>tracker()</script>
<form action="https://tracker.invalid"><input value="private"><p>hidden</p></form>
<p>api_key=12345</p><p>person@example.com</p><img src="https://tracker.invalid"></main></body></html>"""


@pytest.fixture
def web(env, monkeypatch):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    _plan(admin, aid, "agency")
    monkeypatch.setenv(
        "ADPILOT_WEB_TOOLS", json.dumps({aid: ["browser", "rebuild", "places"]})
    )
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", json.dumps({aid: [ORIGIN]}))
    monkeypatch.setenv("ADPILOT_BROWSER_KEYS", json.dumps({aid: "m" * 36}))
    monkeypatch.setenv("ADPILOT_PLACES_KEY", "test-places-only")
    assert (
        owner.post(
            "/places/key",
            json={"key": "AIza" + "t" * 35, "revision": 0, "accept_billing": True},
        ).status_code
        == 200
    )
    calls = []

    def fetch(url, deadline, robots=False):
        calls.append(url)
        assert url in [ORIGIN + "/robots.txt", ORIGIN + "/catalog"]
        return "" if robots else PAGE

    monkeypatch.setattr(export, "fetch", fetch)
    worker = TestClient(app, headers={"X-Web-Account": aid, "X-Web-Token": "m" * 36})
    return SimpleNamespace(
        owner=owner, admin=admin, aid=aid, worker=worker, calls=calls, app=app
    )


def test_disabled_and_invalid(web, monkeypatch):
    for path, body in [("/browser-runs", RUN), ("/site-rebuilds", SOURCE)]:
        for bad in [
            "//other.invalid",
            "https://other.invalid",
            "/../x",
            "/%2e",
            "/x?token=abc",
        ]:
            assert web.owner.post(path, json=dict(body, path=bad)).status_code == 422
        assert (
            web.owner.post(
                path, json=dict(body, origin="https://other.invalid")
            ).status_code
            == 403
        )
        assert (
            web.owner.post(path, json=dict(body, rights_confirmed=False)).status_code
            == 422
        )
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", json.dumps({"*": [ORIGIN]}))
    assert web.owner.post("/site-rebuilds", json=SOURCE).status_code == 403
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", "{}")
    assert web.owner.post("/browser-runs", json=RUN).status_code == 404
    assert web.worker.post("/web-worker/claim").status_code == 404
    assert not web.calls


def test_worker_lease_and_cancel(web):
    create = web.owner.post("/browser-runs", json=RUN)
    assert create.status_code == 202, create.text
    rid = create.json()["id"]
    assert web.owner.post("/browser-runs", json=RUN).json()["id"] == rid
    assert (
        web.owner.post("/browser-runs", json=dict(RUN, path="/changed")).status_code
        == 409
    )
    assert web.owner.post("/web-worker/claim").status_code == 403
    assert not web.calls
    data = web.worker.post("/web-worker/claim").json()
    assert data["html"] == PAGE and "cookie" not in str(data)
    assert web.worker.post("/web-worker/claim").json()["job"] is None
    lease = data["job"]
    assert web.worker.post("/web-worker/check", json=lease).status_code == 200
    assert (
        web.worker.post(
            "/web-worker/check", json=dict(lease, token="0" * 64)
        ).status_code
        == 409
    )
    path = "/browser-runs/" + rid
    assert web.owner.post(path + "/cancel").json()["status"] == "cancelled"
    assert web.worker.post("/web-worker/check", json=lease).status_code == 409
    assert (
        web.worker.post("/web-worker/finish", json=dict(lease, checks=None)).status_code
        == 409
    )
    assert web.owner.get(path).json()["checks"] == []


def test_browser_redaction(web):
    rid = web.owner.post("/browser-runs", json=RUN).json()["id"]
    lease = web.worker.post("/web-worker/claim").json()["job"]
    checks = [
        dict(width=w, overflow=False, headings=1, missing_alt=1, main=True, title=True)
        for w in (390, 1440)
    ]

    def done(**kw):
        return web.worker.post(
            "/web-worker/finish", json=dict(lease, checks=checks, **kw)
        )

    assert done(html=PAGE).status_code == 422
    assert done().json()["status"] == "completed"
    assert done().status_code == 409
    result = web.owner.get("/browser-runs/" + rid)
    assert result.json()["checks"] == checks and "token" not in result.text
    assert "Local studio" not in str(get_store().control_read(web.aid, browser.QUEUE))


def test_revocation_before_claim(web, monkeypatch):
    rid = web.owner.post("/browser-runs", json=RUN).json()["id"]
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
    assert web.worker.post("/web-worker/claim").json()["job"] is None
    assert not web.calls
    assert web.owner.get("/browser-runs/" + rid).json()["status"] == "failed"


def test_rebuild_review(web, monkeypatch):
    r = web.owner.post("/site-rebuilds", json=SOURCE)
    assert r.status_code == 201, r.text
    rec = r.json()
    assert "Local studio" in rec["html"] and "Learn printing" in rec["html"]
    assert all(
        v not in rec["html"]
        for v in (
            "<script",
            "<form",
            "https://",
            "api_key",
            "person@",
            "tracker",
            "<img",
        )
    )
    path = "/site-rebuilds/" + rec["id"]

    def approve(r):
        return web.owner.post(
            path + "/approve",
            json=dict(
                version=r["version"],
                fingerprint=r["fingerprint"],
                rights_confirmed=True,
            ),
        )

    assert web.owner.get(path + "/export").status_code == 409
    assert approve(dict(rec, fingerprint="0" * 64)).status_code == 409
    monkeypatch.setenv("ADPILOT_SITE_TWO_PERSON", "1")
    assert approve(rec).status_code == 403
    monkeypatch.delenv("ADPILOT_SITE_TWO_PERSON")
    approved = approve(rec).json()
    assert approved["approved"]
    download = web.owner.get(path + "/export")
    assert (
        download.text == rec["html"]
        and "attachment" in download.headers["content-disposition"]
    )

    def edit(title):
        return web.owner.put(
            path, json=dict(version=2, model=dict(rec["model"], title=title))
        )

    assert edit("<script>bad</script>").status_code == 422
    assert edit("New title").json()["version"] == 3
    assert edit("Stale").status_code == 409
    assert web.owner.get(path + "/export").status_code == 409
    reset = web.owner.post(path + "/reset", json=dict(version=3)).json()
    assert reset["html"] == rec["html"] and not reset["approved"]
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
    assert web.owner.get(path).status_code == 403


def test_cross_account(web, monkeypatch):
    r = web.owner.post("/site-rebuilds", json=SOURCE).json()
    job = web.owner.post("/browser-runs", json=RUN).json()
    other = TestClient(web.app)
    aid = other.post(
        "/auth/signup", json={"email": "other@agency.com", "password": "password1"}
    ).json()["accountId"]
    _brand(other, "acme")
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", json.dumps({aid: ["browser", "rebuild"]}))
    assert other.get("/site-rebuilds/" + r["id"]).status_code == 404
    assert other.get("/browser-runs/" + job["id"]).status_code == 404


def mock_places(monkeypatch, fn):
    # Do not replace the authentication and Convex clients in other modules.
    isolated = SimpleNamespace(**vars(httpx))
    isolated.Client = lambda **kw: httpx.Client(transport=httpx.MockTransport(fn), **kw)
    monkeypatch.setattr(places, "httpx", isolated)


def test_places(web, monkeypatch):
    calls = []

    def mock(req):
        calls.append(req)
        assert req.headers["x-goog-api-key"] == "AIza" + "t" * 35
        assert req.url.host == "places.googleapis.com"
        item = {
            "id": "unique123",
            "displayName": {"text": "Private example"},
            "formattedAddress": "Transient street",
            "attributions": [
                {"provider": "Sample", "providerUri": "https://sample.invalid"}
            ],
            "unrequested": "drop",
        }
        if req.method == "POST":
            assert req.url.path == "/v1/places:searchText" and req.headers[
                "x-goog-fieldmask"
            ].startswith("places.id,")
            return httpx.Response(200, json={"places": [item]})
        assert req.url.path == "/v1/places/unique123" and req.headers[
            "x-goog-fieldmask"
        ].startswith("id,")
        return httpx.Response(200, json=item)

    mock_places(monkeypatch, mock)
    for endpoint, body in [
        ("search", {"query": "coffee Cyprus"}),
        ("lookup", {"place_id": "unique123"}),
    ]:
        r = web.owner.post("/places/" + endpoint, json=body)
        assert r.status_code == 200, r.text
        assert "no-store" in r.headers["cache-control"]
        assert (
            r.json()["attribution"] == "Google Maps"
            and r.json()["results"][0]["attributions"][0]["provider"] == "Sample"
        )
        assert "drop" not in r.text and "test-places-only" not in r.text
    assert len(calls) == 2
    state = get_store()._control_state(web.aid)[1]
    assert all(
        v not in str(state)
        for v in ("unique123", "Private example", "coffee Cyprus", "Transient street")
    )
    assert (
        web.owner.post("/places/lookup", json={"place_id": "../../x"}).status_code
        == 422
    )
    _plan(web.admin, web.aid, "free")
    assert (
        web.owner.post("/places/search", json={"query": "coffee Cyprus"}).status_code
        == 403
    )
    assert len(calls) == 2


def test_provider_errors(web, monkeypatch):
    responses = [{}, 429, 504, 302, {"places": "bad"}]

    def provider(req):
        item = responses.pop(0)
        if item == 504:
            raise httpx.ReadTimeout("private details")
        if isinstance(item, int):
            return httpx.Response(item)
        return httpx.Response(200, json=item)

    mock_places(monkeypatch, provider)
    monkeypatch.setitem(places.PLANS, "agency", 5)
    for code in [200, 429, 504, 502, 502, 429]:
        res = web.owner.post("/places/search", json={"query": "coffee Cyprus"})
        assert res.status_code == code, res.text
        if code == 200:
            assert res.json()["results"] == []
        assert "private details" not in res.text


def test_cancel_removes_container(monkeypatch):
    from deploy.browser import runner
    import subprocess

    calls = []

    class Process:
        def communicate(self, *args, **kwargs):
            raise subprocess.TimeoutExpired("docker", 1)

        def poll(self):
            return None

        def kill(self):
            calls.append("kill")

        def wait(self):
            calls.append("wait")

    def start(cmd, **kwargs):
        calls.append(cmd)
        assert (
            "--network=none" in cmd and "--read-only" in cmd and "--cap-drop=ALL" in cmd
        )
        assert "-e" not in cmd and "-v" not in cmd and PAGE not in str(cmd)
        return Process()

    monkeypatch.setattr(runner.subprocess, "Popen", start)
    monkeypatch.setattr(runner.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    active = iter([True, False])
    assert runner.execute(PAGE, lambda: next(active)) is None
    assert calls[1] == ["docker", "rm", "-f", calls[0][calls[0].index("--name") + 1]]
    assert calls[2:] == ["kill", "wait"]


def test_worker_round_trip(web, monkeypatch):
    from deploy.browser import runner

    job = web.owner.post("/browser-runs", json=RUN).json()

    def execute(html, active):
        assert html == PAGE and active()
        return [
            dict(
                width=w,
                overflow=False,
                headings=1,
                missing_alt=1,
                main=True,
                title=True,
            )
            for w in (390, 1440)
        ]

    monkeypatch.setattr(runner, "execute", execute)

    class Local:
        def post(self, operation, **kwargs):
            kwargs.pop("timeout", None)
            return web.worker.post("/web-worker/" + operation, **kwargs)

    assert runner.once(Local())
    assert not runner.once(Local())
    assert web.owner.get("/browser-runs/" + job["id"]).json()["status"] == "completed"


def test_expiry_erases_preview_on_access(web, monkeypatch):
    from adpilot.webtools import rebuild

    site = web.owner.post("/site-rebuilds", json=SOURCE).json()
    monkeypatch.setattr(
        rebuild, "time", SimpleNamespace(time=lambda: site["expires"] + 1)
    )
    assert web.owner.get("/site-rebuilds/" + site["id"]).status_code == 410
    assert "model" not in get_store().control_read(web.aid, site["id"])


def test_cancel_before_claim_and_timeout(web, monkeypatch):
    rid = web.owner.post("/browser-runs", json=RUN).json()["id"]
    assert web.owner.post("/browser-runs/" + rid + "/cancel").status_code == 200
    assert web.worker.post("/web-worker/claim").json()["job"] is None
    other = web.owner.post(
        "/browser-runs", json=dict(RUN, request_id="browser-0002")
    ).json()
    monkeypatch.setattr(
        browser, "time", SimpleNamespace(time=lambda: other["created"] + 301)
    )
    assert web.worker.post("/web-worker/claim").json()["job"] is None
    assert web.owner.get("/browser-runs/" + other["id"]).json()["status"] == "expired"
    assert not web.calls


def test_missing_provider_configuration(web, monkeypatch):
    assert (
        web.owner.post("/places/key", json={"revision": 1, "remove": True}).status_code
        == 200
    )
    mock_places(monkeypatch, lambda _: pytest.fail("provider reached"))
    assert web.owner.post("/places/search", json={"query": "coffee"}).status_code == 503
    assert web.owner.get("/web-tools").json()["places"] == 0


def test_robots_block_both_paths(web, monkeypatch):
    def rules(url, deadline, robots=False):
        assert robots
        return "User-agent: *\nDisallow: /catalog"

    monkeypatch.setattr(export, "fetch", rules)
    assert web.owner.post("/site-rebuilds", json=SOURCE).status_code == 403
    job = web.owner.post("/browser-runs", json=RUN).json()
    assert web.worker.post("/web-worker/claim").json()["job"] is None
    assert web.owner.get("/browser-runs/" + job["id"]).json()["status"] == "failed"


def test_revoke_origin_during_fetch(web, monkeypatch):
    rid = web.owner.post("/browser-runs", json=RUN).json()["id"]
    original = browser.read_page

    def withdraw(*args):
        page = original(*args)
        monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
        return page

    monkeypatch.setattr(browser, "read_page", withdraw)
    result = web.worker.post("/web-worker/claim")
    assert result.json() == {"job": None}
    assert web.owner.get("/browser-runs/" + rid).json()["status"] == "failed"


def test_revoke_origin_during_worker_run(web, monkeypatch):
    web.owner.post("/browser-runs", json=RUN).raise_for_status()
    lease = web.worker.post("/web-worker/claim").json()["job"]
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
    assert web.worker.post("/web-worker/check", json=lease).status_code == 403
    assert (
        web.worker.post("/web-worker/finish", json=dict(lease, checks=None)).status_code
        == 200
    )


def test_recheck_site_approval_on_export(web, monkeypatch):
    rec = web.owner.post("/site-rebuilds", json=SOURCE).json()
    path = "/site-rebuilds/" + rec["id"]
    approved = web.owner.post(
        path + "/approve",
        json=dict(
            version=rec["version"],
            fingerprint=rec["fingerprint"],
            rights_confirmed=True,
        ),
    )
    assert approved.json()["approved"]
    monkeypatch.setenv("ADPILOT_SITE_TWO_PERSON", "1")
    assert web.owner.get(path + "/export").status_code == 409
    assert not web.owner.get(path).json()["approved"]
    monkeypatch.delenv("ADPILOT_SITE_TWO_PERSON")
    from adpilot.webtools import rebuild
    from adpilot import users

    record = rebuild.load(web.aid, rec["id"])
    assert rebuild.preview(record, web.aid)["approved"]
    monkeypatch.setattr(users, "get_user_by_id", lambda uid: None)
    assert not rebuild.preview(record, web.aid)["approved"]


@pytest.mark.parametrize("body", [{"active": False}, {"active": 1}, {}, [], None])
def test_browser_worker_needs_explicit_liveness(monkeypatch, body):
    from deploy.browser import runner

    def transport(request):
        if request.url.path == "/claim":
            return httpx.Response(200, json={"job": {"id": "job"}, "html": PAGE})
        if request.url.path == "/check":
            return httpx.Response(200, content=json.dumps(body))
        assert request.url.path == "/finish"
        assert json.loads(request.content)["checks"] is None
        return httpx.Response(200, json={})

    def unexpected_launch(*args, **kwargs):
        pytest.fail("worker must not start a container without explicit authorization")

    monkeypatch.setattr(runner.subprocess, "Popen", unexpected_launch)
    with httpx.Client(
        base_url="https://worker.invalid", transport=httpx.MockTransport(transport)
    ) as worker:
        assert runner.once(worker)


def test_places_withdrawn_while_waiting(web, monkeypatch):
    def provider(request):
        monkeypatch.setenv("ADPILOT_WEB_TOOLS", "{}")
        return httpx.Response(200, json={"places": []})

    mock_places(monkeypatch, provider)
    assert (
        web.owner.post(
            "/places/search", json={"query": "Art studios Cyprus"}
        ).status_code
        == 404
    )


def test_browser_completion_must_commit_before_expiry(web, monkeypatch):
    web.owner.post("/browser-runs", json=RUN).raise_for_status()
    lease = web.worker.post("/web-worker/claim").json()["job"]
    from adpilot.webtools import common

    store = get_store()
    monkeypatch.setattr(common, "get_store", lambda: store)
    commit = store.control_commit
    deadlines = []

    def too_late(aid, rows, expires=None):
        deadlines.append(expires)
        return commit(aid, rows, expires=1 if expires else None)

    monkeypatch.setattr(store, "control_commit", too_late)
    result = web.worker.post("/web-worker/finish", json=dict(lease, checks=None))
    assert result.status_code == 409
    assert deadlines and all(deadlines)


def test_places_response_over_deadline_is_discarded(web, monkeypatch):
    clock = iter([0, 13])
    monkeypatch.setattr(places, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    mock_places(monkeypatch, lambda req: httpx.Response(200, json={"places": []}))
    response = web.owner.post("/places/search", json={"query": "Art studios Cyprus"})
    assert response.status_code == 504


def test_internal_owner_places_does_not_upgrade_customer_owners(web, monkeypatch):
    customer = web.owner.get("/auth/me").json()["accountId"]
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", json.dumps({"default": ["places"]}))
    mock_places(monkeypatch, lambda req: httpx.Response(200, json={"places": []}))
    assert places.available("default") == 0
    places.configure(
        "default", {"key": "AIza" + "a" * 35, "revision": 0, "accept_billing": True}
    )
    assert places.available("default") == 400
    assert places.request("default", places.Search(query="Museums"))["results"] == []
    assert web.owner.get("/web-tools").json()["places"] == 0
    assert (
        web.owner.post("/places/search", json={"query": "Museums"}).status_code == 404
    )
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", json.dumps({customer: ["places"]}))
    for plan in ("free", "creator", "owner"):
        monkeypatch.setattr(places.entitlements, "plan_of", lambda aid, p=plan: p)
        assert places.available(customer) == 0
        assert (
            web.owner.post("/places/search", json={"query": "Museums"}).status_code
            == 403
        )


def test_workspace_key_lifecycle(web, monkeypatch):
    customer = web.owner
    path = "/places/key"
    key = "AIza" + "r" * 35
    data = {"key": key, "revision": 1, "accept_billing": True}
    for bad in [
        dict(data, key=key + "!"),
        dict(data, accept_billing=1),
        dict(data, extra=key),
    ]:
        res = customer.post(path, json=bad)
        assert res.status_code == 400 and key not in res.text
    assert customer.post(path, content=key).status_code == 415
    res = customer.post(path, json=data)
    assert res.json() == {"revision": 2, "configured": True}
    assert customer.post(path, json=data).status_code == 409
    cap = customer.get("/web-tools")
    assert key not in cap.text and cap.json()["places_key"]["revision"] == 2
    assert "no-store" in cap.headers["cache-control"]
    record = places._record(web.aid)
    assert key not in str(record)
    assert places._credential(web.aid) == key
    with monkeypatch.context() as m:
        m.setattr(places, "_record", lambda aid: record)
        with pytest.raises(places.HTTPException) as exc:
            places._credential("another-account")
        assert exc.value.status_code == 503
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", "{}")
    assert customer.post(path, json=dict(data, revision=2)).status_code == 404
    assert customer.post(path, json={"remove": True, "revision": 2}).status_code == 200
    assert not places._credential(web.aid)
    assert "sealed" not in places._record(web.aid)


def test_offline_sample_and_no_shared_key(web, monkeypatch):
    monkeypatch.setenv(
        "ADPILOT_WEB_TOOLS", json.dumps({web.aid: ["places"], "default": ["places"]})
    )
    mock_places(monkeypatch, lambda req: pytest.fail("Google called"))
    body = {"query": "Museums in Nicosia"}
    assert web.owner.post("/places/sample", json=body).status_code == 404
    assert web.admin.post("/places/search", json=body).status_code == 503
    sample = web.admin.post("/places/sample", json=body).json()
    item = sample["results"][0]
    assert (
        web.admin.post("/places/sample", json={"place_id": item["place_id"]}).json()
        == sample
    )
    assert "fictional" in sample["attribution"]


def test_revoke_discards_pending_results(web, monkeypatch):
    def revoke(req):
        places.configure(web.aid, {"revision": 1, "remove": True})
        return httpx.Response(200, json={"places": []})

    mock_places(monkeypatch, revoke)
    assert web.owner.post("/places/search", json={"query": "museum"}).status_code == 403


def test_editor_cannot_manage_credentials(web):
    from adpilot.api.deps import current_user

    member = dict(web.owner.get("/auth/me").json(), role="editor", admin=False)
    web.app.dependency_overrides[current_user] = lambda: member
    try:
        assert (
            web.owner.post(
                "/places/key", json={"revision": 1, "remove": True}
            ).status_code
            == 403
        )
        assert "places_key" not in web.owner.get("/web-tools").json()
    finally:
        web.app.dependency_overrides.pop(current_user)


def test_public_metadata_fallback(web, monkeypatch):
    def generate(head, body=""):
        page = f"<html><head>{head}</head><body>{body}<script>secret()</script></body></html>"
        monkeypatch.setattr(export, "fetch", lambda url, deadline, robots=False: "" if robots else page)
        return web.owner.post("/site-rebuilds", json=SOURCE)

    meta = '<meta name="description" content="Public studio overview">'
    assert generate(meta).json()["model"]["intro"] == "Public studio overview"
    assert generate(meta, "<p>Public paragraph</p>").json()["model"]["intro"] == "Public paragraph"
    unsafe = '<meta name="description" content="contact@example.com">'
    assert generate(unsafe).status_code == 422
    assert generate(unsafe + '<meta property="og:description" content="Studio events">').json()["model"]["intro"] == "Studio events"
    assert generate('<meta name="description" content="&lt;img onerror=alert()&gt;">').status_code == 422
