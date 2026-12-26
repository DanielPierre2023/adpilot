"""Public API keys, the REST API (/api/v1) and the MCP server (/mcp): hashed scoped
keys, tenant isolation, scope and permission narrowing, rate limits, and each tool."""
from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
MCP_H = {"accept": "application/json, text/event-stream", "content-type": "application/json",
         "mcp-protocol-version": "2025-06-18"}


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit.reset()
    from adpilot.api.app import app

    admin, owner = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = owner.post("/auth/signup", json={"email": "o@agency.com", "password": "password1"}).json()["accountId"]
    # a Meta Page connection to publish to; nothing is sent (publishing is stubbed)
    from adpilot.publish import connections as _c, scheduler as _s

    _c.save_connection({"platform": "meta", "token": "PT", "target": "111", "name": "Page"}, aid)
    monkeypatch.setattr(_s, "process_post", lambda rec, *a, **k: rec)
    return app, admin, owner, aid


def _plan(admin, aid, plan):
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": plan}).status_code == 200


def _brand(c, slug):
    assert c.post("/brands", json={"slug": slug, "name": slug.title(), "url": f"https://{slug}.example.com",
                                   "languages": ["en"]}).status_code == 200


def _key(c, scopes, name="ci"):
    r = c.post("/account/api-keys", json={"name": name, "scopes": scopes})
    assert r.status_code == 200, r.text
    assert r.headers.get("cache-control") == "no-store"
    return r.json()


def _auth(key):
    return {"authorization": f"Bearer {key}"}


def _mcp(c, key, method, params=None, rid=1):
    r = c.post("/mcp", headers={**MCP_H, **_auth(key)},
               json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
    return r


def test_keys_are_plan_gated_hashed_scoped_and_revocable(env):
    from adpilot.store import get_store

    app, admin, owner, aid = env
    assert owner.post("/account/api-keys", json={"scopes": ["read"]}).status_code == 402
    _plan(admin, aid, "business")
    _brand(owner, "acme")
    assert owner.post("/account/api-keys", json={"scopes": ["root"]}).status_code == 400
    k = _key(owner, ["read"])
    key = k["key"]
    assert key.startswith("adp_") and k["prefix"] == key[:20]
    # only a hash is stored; the list never shows the key
    rec = get_store().get_record("api_keys", k["id"], aid)
    assert key not in str(rec) and rec["hash"] and len(rec["hash"]) == 64
    assert key not in owner.get("/account/api-keys").text
    c = TestClient(app)
    assert c.get("/api/v1/brands").status_code == 401
    assert c.get("/api/v1/brands", headers=_auth(key[:-1] + ("A" if key[-1] != "A" else "B"))).status_code == 401
    assert c.get("/api/v1/brands", params={"key": key}).status_code == 401        # never from the URL
    r = c.get("/api/v1/brands", headers=_auth(key))
    assert r.status_code == 200 and "acme" in {b["slug"] for b in r.json()["brands"]}
    # read-only key: no posting, no generation
    assert c.post("/api/v1/posts", headers=_auth(key), json={"brand": "acme", "caption": "hi"}).status_code == 403
    assert c.post("/api/v1/campaign-kits", headers=_auth(key), json={"brand": "acme"}).status_code == 403
    # revoked -> refused
    assert owner.delete(f"/account/api-keys/{k['id']}").status_code == 200
    assert c.get("/api/v1/brands", headers=_auth(key)).status_code == 401
    assert owner.delete("/account/api-keys/zzz").status_code == 404
    # downgraded plan -> keys stop working
    k2 = _key(owner, ["read"])
    _plan(admin, aid, "free")
    assert c.get("/api/v1/brands", headers=_auth(k2["key"])).status_code == 401


def test_tenant_isolation_and_member_narrowing(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    _brand(owner, "bolt")
    other = TestClient(app)
    oid = other.post("/auth/signup", json={"email": "z@other.com", "password": "password1"}).json()["accountId"]
    _plan(admin, oid, "agency")
    _brand(other, "zeta")
    ok = _key(other, ["read", "publish"])["key"]
    c = TestClient(app)
    slugs = {b["slug"] for b in c.get("/api/v1/brands", headers=_auth(ok)).json()["brands"]}
    assert "zeta" in slugs and "acme" not in slugs
    assert c.post("/api/v1/posts", headers=_auth(ok), json={"brand": "acme", "caption": "x"}).status_code == 404
    # a member can't mint scopes it doesn't hold
    m = owner.post("/account/members", json={"email": "m@agency.com", "password": "memberpass1",
                                             "permissions": ["campaigns.view", "keys.manage"]}).json()
    mem = TestClient(app)
    mem.post("/auth/login", json={"email": "m@agency.com", "password": "memberpass1"})
    assert mem.post("/account/api-keys", json={"scopes": ["publish"]}).status_code == 403
    mk = _key(mem, ["read"])["key"]
    # a restricted member's key sees only its clients' brands
    acme_client = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme"]}).json()
    owner.put(f"/agency/access/{m['id']}", json={"restricted": True, "clients": [acme_client["id"]]})
    slugs = {b["slug"] for b in c.get("/api/v1/brands", headers=_auth(mk)).json()["brands"]}
    assert slugs == {"acme"}
    # removing the member disables its keys
    assert owner.delete(f"/account/members/{m['id']}").status_code == 200
    assert c.get("/api/v1/brands", headers=_auth(mk)).status_code == 401


def test_rest_campaign_kit_job_approval_and_post(env, monkeypatch):
    from adpilot import jobs

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    key = _key(owner, ["read", "generate", "approvals", "publish"])["key"]
    c = TestClient(app)
    r = c.post("/api/v1/campaign-kits", headers=_auth(key), json={"brand": "acme", "n_variants": 1})
    assert r.status_code == 202, r.text
    job = r.json()
    assert job["status"] == "queued" and job["kind"] == "api.campaign_kit"
    jobs.run_pending(limit=5)
    done = c.get(f"/api/v1/jobs/{job['id']}", headers=_auth(key)).json()
    assert done["status"] == "succeeded", done
    assert done["result"]["variants"][0]["headline"]
    # EU AI Act Art. 50(2): every variant carries its machine-readable provenance record
    prov = done["result"]["variants"][0]["provenance"]
    assert prov["generator"] == "AdPilot" and prov["content"] == "creative"
    assert set(prov) >= {"ai_generated", "digitalSourceType", "created", "text", "media"}
    assert c.get("/api/v1/jobs/jdeadbeef00000000000000000", headers=_auth(key)).status_code == 404
    cr = c.get("/api/v1/creatives", headers=_auth(key), params={"brand": "acme"}).json()["creatives"]
    assert cr and cr[0]["brand"] == "acme"
    assert cr[0]["provenance"]["generator"] == "AdPilot"            # the REST/MCP creatives carry it too
    # approval request with an owned image + a signed review link
    img = owner.post("/media/upload", json={"image": "data:image/png;base64," + base64.b64encode(PNG).decode()}).json()
    r = c.post("/api/v1/approvals", headers=_auth(key),
               json={"brand": "acme", "items": [{"kind": "image", "ref": img["id"]}], "title": "Hero"})
    assert r.status_code == 200, r.text
    assert "/review#rv1." in r.json()["review_url"]
    assert r.json()["approval"]["status"] == "pending"
    # posts: queued, or held when the client requires approval
    p = c.post("/api/v1/posts", headers=_auth(key), json={"brand": "acme", "caption": "Hello"}).json()
    assert p["status"] in ("pending", "scheduled")
    owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme"], "requireApproval": True})
    held = c.post("/api/v1/posts", headers=_auth(key), json={"brand": "acme", "caption": "Held"}).json()
    assert held["status"] == "awaiting_approval"
    assert c.post("/api/v1/posts", headers=_auth(key), json={"brand": "acme", "caption": " "}).status_code == 400


def test_mcp_server_tools_are_scoped_to_the_key(env, monkeypatch):
    from adpilot.api import routes_api

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    read = _key(owner, ["read"])["key"]
    c = TestClient(app)
    assert c.post("/mcp", headers=MCP_H, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    r = _mcp(c, read, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "t", "version": "1"}})
    assert r.status_code == 200 and r.json()["result"]["serverInfo"]["name"] == "AdPilot"
    tools = {t["name"] for t in _mcp(c, read, "tools/list").json()["result"]["tools"]}
    assert tools == {"list_localizations", "list_brands", "create_campaign_kit", "get_job", "list_creatives", "request_approval",
                     "schedule_post"}
    out = _mcp(c, read, "tools/call", {"name": "list_brands", "arguments": {}}).json()["result"]
    assert not out["isError"] and "acme" in out["content"][0]["text"]
    denied = _mcp(c, read, "tools/call", {"name": "schedule_post",
                                          "arguments": {"brand": "acme", "caption": "x"}}).json()["result"]
    assert denied["isError"] and "publish" in denied["content"][0]["text"]
    gen = _key(owner, ["read", "generate"])["key"]
    out = _mcp(c, gen, "tools/call", {"name": "create_campaign_kit", "arguments": {"brand": "acme"}}).json()
    assert not out["result"]["isError"] and "api.campaign_kit" in out["result"]["content"][0]["text"]
    # rate limited per key
    monkeypatch.setattr(routes_api, "KEY_RATE", 1)
    from adpilot import ratelimit

    ratelimit.reset()
    assert _mcp(c, read, "tools/list").status_code == 200
    assert _mcp(c, read, "tools/list").status_code == 429


def test_a_queued_campaign_kit_does_not_run_after_its_key_is_revoked(env, monkeypatch):
    """The key is re-checked when the job starts: revoked after queueing, the job fails
    with a clear reason before any generation (no credits reserved or spent)."""
    import importlib

    from adpilot import entitlements as ent, jobs

    appmod = importlib.import_module("adpilot.api.app")

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme")
    created = _key(owner, ["read", "generate"])
    c = TestClient(app)
    job = c.post("/api/v1/campaign-kits", headers=_auth(created["key"]), json={"brand": "acme"}).json()
    assert owner.delete(f"/account/api-keys/{created['id']}").status_code == 200
    calls = []
    monkeypatch.setattr(appmod, "generate", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(AssertionError))
    reserved = []
    real_reserve = ent.reserve
    monkeypatch.setattr(ent, "reserve", lambda *a, **k: reserved.append(a) or real_reserve(*a, **k))
    jobs.run_pending(limit=5)
    j = jobs.get(job["id"], aid)
    assert j["status"] == "failed", j
    assert "revoked" in (j.get("error") or "")
    assert calls == [] and reserved == []


def test_a_queued_campaign_kit_stops_when_the_key_loses_its_scope_or_expires(env):
    from adpilot import apikeys

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    created = _key(owner, ["read", "generate"])
    from adpilot.users import get_user

    u = get_user("o@agency.com")
    assert u
    assert apikeys.inactive_reason(aid, created["id"], u, "generate") is None
    assert "scope" in apikeys.inactive_reason(aid, created["id"], u, "publish")
    assert "without an API key" in apikeys.inactive_reason(aid, "", u, "generate")
    from adpilot.store import get_store

    rec = get_store().get_record(apikeys.COLLECTION, created["id"], aid)
    get_store().put_record(apikeys.COLLECTION, created["id"],
                           {**{k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")},
                            "expiresAt": 1.0}, aid)
    assert "expired" in apikeys.inactive_reason(aid, created["id"], u, "generate")
    _plan(admin, aid, "creator")
    assert apikeys.inactive_reason(aid, created["id"], u, "generate")
