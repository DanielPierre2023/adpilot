"""Cross-tenant isolation sweep (final security review).

Tenant A (agency plan) owns one of every kind of resource: a brand, an uploaded
image, a creative document, a queued post, a social connection, an ads account, a
background job, an approval with a review link, an API key, an agency client, an
invite, brand memory, a studio copy edit and a team member. Every stored value
carries a marker string.

Tenant B (also agency plan, its own brand) then calls EVERY mounted route and
method with A's ids substituted into the path and into a JSON body. The test
asserts that:

* no response to B ever contains A's marker or A's secret token text, and
* afterwards every one of A's resources still exists, unchanged.

The REST API and the MCP server are swept the same way with B's own API key.
"""
from __future__ import annotations

import base64
import io
import itertools
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image

MARK = "ZZSECRETA"
TOKEN = "TOKSECRETA0123456789"
MCP_H = {"accept": "application/json, text/event-stream", "content-type": "application/json",
         "mcp-protocol-version": "2025-06-18"}

# routes B must not call in the sweep because they act on B itself (they cannot reach
# A by construction) or end B's session
_SKIP = {
    ("DELETE", "/account"), ("POST", "/auth/logout"), ("POST", "/auth/logout-all"),
    ("POST", "/auth/password/change"), ("POST", "/auth/mfa/setup"), ("POST", "/auth/mfa/activate"),
    ("POST", "/auth/mfa/disable"), ("POST", "/auth/signup"), ("POST", "/auth/login"),
    ("POST", "/auth/password/forgot"), ("POST", "/auth/password/reset"),
    ("POST", "/auth/invite/accept"), ("POST", "/auth/consent"),
}


def _png(color=(200, 30, 30)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (16, 16), color).save(b, format="PNG")
    return b.getvalue()


def _data_url(raw: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(raw).decode()


@pytest.fixture()
def world(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example")
    monkeypatch.setenv("ADPILOT_SERVE_LEGACY_MEDIA", "0")
    # no outbound network from any route in this sweep
    import adpilot.netguard as ng

    def _no_net(*a, **k):
        raise ng.UnsafeURLError("network disabled in the isolation sweep") \
            if hasattr(ng, "UnsafeURLError") else RuntimeError("network disabled")

    monkeypatch.setattr(ng, "safe_get", _no_net, raising=False)
    monkeypatch.setattr(ng, "safe_request", _no_net, raising=False)
    import requests

    def _no_requests(*a, **k):
        raise requests.ConnectionError("network disabled in the isolation sweep")

    monkeypatch.setattr(requests.Session, "request", _no_requests)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit.reset()
    from adpilot.api.app import app

    def signup(email):
        c = TestClient(app, base_url="https://testserver")
        r = c.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200, r.text
        return c, r.json()

    admin, _ = signup("admin@x.com")
    a, a_me = signup("owner@tenant-a.com")
    b, b_me = signup("owner@tenant-b.com")
    aid, bid = a_me["accountId"], b_me["accountId"]
    for acct in (aid, bid):
        assert admin.post(f"/admin/api/accounts/{acct}/plan", json={"plan": "agency"}).status_code == 200

    # ---- tenant A's resources ------------------------------------------------ #
    slug = "acme-secret"
    assert a.post("/brands", json={"slug": slug, "name": MARK + " brand",
                                   "url": "https://acme.example.com", "languages": ["en"]}).status_code == 200
    assert b.post("/brands", json={"slug": "globex", "name": "Globex",
                                   "url": "https://globex.example.com", "languages": ["en"]}).status_code == 200
    up = a.post("/media/upload", json={"image": _data_url(_png())})
    assert up.status_code == 200, up.text
    img_url = up.json()["url"]
    img_id = re.search(r"/gallery/([A-Za-z0-9_-]+)", img_url).group(1)

    doc = {"id": "cdsecret1", "kind": "image", "brand": slug, "placement": "meta_feed", "width": 400,
           "height": 500, "layers": [{"type": "text", "id": "h", "text": MARK + " headline",
                                      "x": .1, "y": .1, "w": .8, "h": .2, "font_size": 40}]}
    r = a.put("/creatives/cdsecret1", json=doc)
    assert r.status_code == 200, r.text

    from adpilot.publish import scheduler

    conn = connections.save_connection({"platform": "meta", "token": TOKEN, "target": "111",
                                        "name": MARK + " page"}, aid)
    post = scheduler.enqueue(slug, "meta", MARK + " caption", account_id=aid,
                             scheduled_for="2099-01-01T10:00:00Z") \
        if "account_id" in scheduler.enqueue.__code__.co_varnames else None
    if post is None:      # pragma: no cover - older signature
        from adpilot import request_ctx

        request_ctx.set_account(aid)
        try:
            post = scheduler.enqueue(slug, "meta", MARK + " caption", scheduled_for="2099-01-01T10:00:00Z")
        finally:
            request_ctx.set_account(None)

    from adpilot.ads import accounts as ads_accounts

    ads_accounts.save(aid, "meta", access_token=TOKEN, assets={"adAccounts": [{"id": "act_1", "name": MARK}]})

    from adpilot import jobs

    job = jobs.enqueue("api.campaign_kit", {"note": MARK}, aid)

    ap = a.post("/approvals", json={"brand": slug, "title": MARK + " approval",
                                    "items": [{"kind": "image", "ref": img_url}]})
    assert ap.status_code == 200, ap.text
    apid = ap.json().get("id") or ap.json().get("approval", {}).get("id")
    link = a.post(f"/approvals/{apid}/links", json={"label": MARK})
    assert link.status_code == 200, link.text
    lid = link.json()["id"]

    key = a.post("/account/api-keys", json={"name": MARK, "scopes": ["read", "generate", "approvals", "publish"]})
    assert key.status_code == 200, key.text
    a_key = key.json()
    cl = a.post("/agency/clients", json={"name": MARK + " client"})
    assert cl.status_code == 200, cl.text
    client_id = cl.json().get("id") or cl.json().get("client", {}).get("id")
    inv = a.post("/account/invites", json={"email": "zzsecreta-invitee@tenant-a.com", "role": "member"})
    assert inv.status_code == 200, inv.text
    invite_id = inv.json().get("id") or inv.json().get("invite", {}).get("id")
    mem = a.put(f"/memory/{slug}", json={"voice": MARK + " voice", "banned_words": [MARK]})
    assert mem.status_code == 200, mem.text
    a_uid = a_me.get("id") or a.get("/auth/me").json().get("id")

    b_key = b.post("/account/api-keys", json={"name": "b", "scopes": ["read", "generate", "approvals", "publish"]})
    assert b_key.status_code == 200, b_key.text

    ids = {
        "slug": slug, "brand": slug, "doc_id": "cdsecret1", "concept_id": "cdsecret1",
        "pid": post["id"], "post_id": post["id"], "cid": [conn["id"], client_id, "act_1"],
        "job_id": job["id"], "apid": apid, "lid": lid, "kid": a_key["id"], "uid": a_uid,
        "invite_id": invite_id, "media_id": img_id, "image_id": img_id, "video_id": img_id,
        "network": "meta", "platform": "meta", "provider": "openai", "version": "1",
        "hostname": "review.tenant-a.example", "aid": aid, "bug_id": "x1", "key": "cdsecret1",
        "kind": "image", "name": "x1", "rel": "x1", "market": "de",
    }
    return {"app": app, "admin": admin, "a": a, "b": b, "aid": aid, "bid": bid, "ids": ids,
            "img_url": img_url, "img_id": img_id, "post": post, "conn": conn, "job": job,
            "apid": apid, "lid": lid, "a_key": a_key, "b_key": b_key.json(), "client_id": client_id,
            "invite_id": invite_id, "slug": slug, "a_uid": a_uid}


def _routes(app):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent))
    from test_route_authorization import _routes as flat

    return flat(app)


def _fill(path: str, ids: dict):
    names = re.findall(r"\{([^}:]+)(?::[^}]*)?\}", path)
    pools = []
    for n in names:
        v = ids.get(n, "x1")
        pools.append(v if isinstance(v, list) else [v])
    for combo in itertools.product(*pools):
        p = path
        for n, v in zip(names, combo):
            p = re.sub(r"\{" + re.escape(n) + r"(?::[^}]*)?\}", str(v), p, count=1)
        yield p


def _body(w) -> dict:
    ids = w["ids"]
    return {"brand": w["slug"], "slug": w["slug"], "image": w["img_url"], "image_url": w["img_url"],
            "image_id": w["img_id"], "media_id": w["img_id"], "doc_id": "cdsecret1", "ref": "cdsecret1",
            "post_ids": [w["post"]["id"]], "connection_id": w["conn"]["id"], "client_id": w["client_id"],
            "approval_id": w["apid"], "job_id": w["job"]["id"], "uid": w["a_uid"], "account_id": w["aid"],
            "accountId": w["aid"], "items": [{"kind": "image", "ref": w["img_url"]},
                                             {"kind": "creative", "ref": "cdsecret1"},
                                             {"kind": "post", "ref": w["post"]["id"]}],
            "caption": "hi", "platform": "meta", "network": "meta", "id": ids["doc_id"]}


def _leaks(res) -> bool:
    try:
        text = res.text
    except Exception:
        return False
    return MARK in text or TOKEN in text


def _snapshot(w) -> dict:
    """Tenant A's resources as A sees them."""
    from adpilot import approvals, apikeys, clients, jobs
    from adpilot.ads import accounts as ads_accounts
    from adpilot.publish import connections, scheduler
    from adpilot.store import get_store

    aid = w["aid"]
    connections.invalidate()
    post = scheduler.get_post(w["post"]["id"], aid) or {}
    ap = approvals.get(aid, w["apid"]) or {}
    link = get_store().get_record(approvals.LINKS, w["lid"], aid) or {}
    keys = {k["id"]: k["revoked"] for k in apikeys.list_keys(aid)}
    from adpilot import creative_doc as cd

    doc = cd.get_doc("cdsecret1", aid) or {}
    return {
        "brand": w["a"].get(f"/brands/{w['slug']}").json().get("name"),
        "doc_version": doc.get("version"),
        "post": (post.get("status"), post.get("caption"), post.get("scheduled_for")),
        "conn": bool(connections.get_by_id(w["conn"]["id"], aid)),
        "ads": bool(ads_accounts.get(aid, "meta")),
        "job": (jobs.get(w["job"]["id"], aid) or {}).get("status"),
        "approval": (ap.get("status"), ap.get("version"), len(approvals.comments(aid, w["apid"]))),
        "link_revoked": bool(link.get("revoked")),
        "key_revoked": keys.get(w["a_key"]["id"]),
        "client": bool(clients.get_client(aid, w["client_id"])),
        "invites": len(get_store().list_records("invites", aid)),
        "members": sorted(u.get("email") for u in w["a"].get("/account/members").json().get("members", [])
                          if isinstance(u, dict)) if isinstance(w["a"].get("/account/members").json(), dict)
        else w["a"].get("/account/members").json(),
        "image": w["a"].get(w["img_url"]).status_code,
        "a_me": w["a"].get("/auth/me").json().get("accountId"),
        "memory": w["a"].get(f"/memory/{w['slug']}").json().get("voice"),
    }


def test_tenant_b_cannot_read_or_change_any_tenant_a_resource(world, monkeypatch):
    w = world
    from adpilot.publish import scheduler

    monkeypatch.setattr(scheduler, "process_post", lambda rec, *a, **k: rec)
    before = _snapshot(w)
    b = w["b"]
    body = _body(w)
    leaks, calls = [], 0
    for r in _routes(w["app"]):
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            if (method, r.path) in _SKIP or r.path.startswith(("/admin/api", "/auth/users")):
                continue
            for path in _fill(r.path, w["ids"]):
                kw = {"json": body} if method in ("POST", "PUT", "PATCH") else {}
                res = b.request(method, path, **kw)
                calls += 1
                if _leaks(res):
                    leaks.append(f"{method} {path} -> {res.status_code}")
                if method == "GET" and "{" not in r.path:
                    for q in ("brand", "doc_id", "job_id"):
                        res = b.get(path, params={q: w["ids"].get(q, w["slug"])})
                        calls += 1
                        if _leaks(res):
                            leaks.append(f"GET {path}?{q} -> {res.status_code}")
    assert calls > 250
    assert not leaks, "tenant A data reached tenant B: " + "; ".join(leaks)
    after = _snapshot(w)
    assert after == before


def test_admin_and_user_routes_refuse_a_tenant_owner(world):
    w = world
    b = w["b"]
    for method, path in (("GET", "/auth/users"), ("POST", f"/auth/users/{w['a_uid']}/role"),
                         ("DELETE", f"/auth/users/{w['a_uid']}"), ("GET", "/admin/api/accounts"),
                         ("POST", f"/admin/api/accounts/{w['aid']}/plan"),
                         ("POST", f"/admin/api/accounts/{w['aid']}/status"),
                         ("DELETE", f"/admin/api/accounts/{w['aid']}"), ("GET", "/admin/api/users"),
                         ("GET", "/admin/api/billing"), ("POST", "/settings"), ("GET", "/settings")):
        res = b.request(method, path, json={"plan": "owner", "role": "viewer", "status": "blocked"})
        assert res.status_code == 403, (method, path, res.status_code)
        assert not _leaks(res)


def test_tenant_b_api_key_and_mcp_tools_cannot_reach_tenant_a(world):
    w = world
    c = TestClient(w["app"], base_url="https://testserver")
    h = {"authorization": "Bearer " + w["b_key"]["key"]}
    assert w["slug"] not in c.get("/api/v1/brands", headers=h).text
    assert c.get(f"/api/v1/jobs/{w['job']['id']}", headers=h).status_code == 404
    assert c.get("/api/v1/creatives", headers=h, params={"brand": w["slug"]}).status_code == 404
    r = c.post("/api/v1/approvals", headers=h, json={"brand": "globex", "items": [{"kind": "image", "ref": w["img_url"]}]})
    assert r.status_code == 404 and not _leaks(r)
    r = c.post("/api/v1/approvals", headers=h, json={"brand": "globex", "items": [{"kind": "post", "ref": w["post"]["id"]}]})
    assert r.status_code == 404 and not _leaks(r)
    r = c.post("/api/v1/approvals", headers=h, json={"brand": "globex", "items": [{"kind": "creative", "ref": "cdsecret1"}]})
    assert r.status_code == 404 and not _leaks(r)
    r = c.post("/api/v1/posts", headers=h, json={"brand": w["slug"], "caption": "x"})
    assert r.status_code == 404
    # B's post may not carry A's picture
    r = c.post("/api/v1/posts", headers=h, json={"brand": "globex", "caption": "x", "image": w["img_url"]})
    assert r.status_code in (400, 404, 409, 422) or w["img_id"] not in r.text, r.text

    def mcp(method, params=None, rid=1):
        return c.post("/mcp", headers={**MCP_H, **h},
                      json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})

    init = mcp("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "t", "version": "1"}})
    assert init.status_code == 200, init.text
    for name, args in (("get_job", {"job_id": w["job"]["id"]}),
                       ("list_creatives", {"brand": w["slug"]}),
                       ("list_brands", {}),
                       ("request_approval", {"brand": w["slug"], "items": [{"kind": "image", "ref": w["img_url"]}]}),
                       ("request_approval", {"brand": "globex", "items": [{"kind": "image", "ref": w["img_url"]}]}),
                       ("schedule_post", {"brand": w["slug"], "caption": "x"}),
                       ("create_campaign_kit", {"brand": w["slug"]})):
        res = mcp("tools/call", {"name": name, "arguments": args}, rid=2)
        assert res.status_code == 200
        assert not _leaks(res) and w["slug"] not in res.text.replace(f"'{w['slug']}'", ""), (name, res.text[:300])
        if name != "list_brands":
            assert '"isError":true' in res.text.replace(" ", ""), (name, res.text[:300])
    # A's key is unaffected and still only sees A
    ha = {"authorization": "Bearer " + w["a_key"]["key"]}
    assert w["slug"] in c.get("/api/v1/brands", headers=ha).text
    assert "globex" not in c.get("/api/v1/brands", headers=ha).text


def test_review_link_of_tenant_a_is_bound_to_its_approval(world):
    """A review token is the only way in without a session; it opens A's approval only,
    and a token with a changed account or link id is refused."""
    from adpilot import approvals

    w = world
    a = w["a"]
    tok = a.post(f"/approvals/{w['apid']}/links", json={"label": "r"}).json()["url"].split("#", 1)[1]
    anon = TestClient(w["app"], base_url="https://testserver")
    ok = anon.get("/review/api/session", headers={"x-review-token": tok})
    assert ok.status_code == 200 and MARK in ok.text
    # re-signing is impossible without the server key; a tampered payload fails
    head, body, sig = tok.split(".")
    raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).replace(w["aid"].encode(), w["bid"].encode())
    forged = f"{head}.{base64.urlsafe_b64encode(raw).rstrip(b'=').decode()}.{sig}"
    assert anon.get("/review/api/session", headers={"x-review-token": forged}).status_code == 401
    # a valid token from B's own approval never shows A's approval
    assert approvals.get(w["bid"], w["apid"]) is None


def test_a_post_cannot_name_another_tenants_media_by_absolute_url(world, monkeypatch):
    """Own media named by an absolute URL on the app's public origin is ownership-checked
    like the relative form (it is not an "external" https URL)."""
    w = world
    from adpilot.publish import connections, scheduler

    monkeypatch.setattr(scheduler, "process_post", lambda rec, *a, **k: rec)
    connections.save_connection({"platform": "meta", "token": "BT", "target": "222", "name": "B page"}, w["bid"])
    b = w["b"]
    for ref in ("https://app.example" + w["img_url"], "https://APP.example:443" + w["img_url"],
                f"https://app.example/video/file/{w['img_id']}", f"https://app.example/m/image/{w['img_id']}?exp=1&sig=x"):
        for body in ({"image": ref}, {"media": [{"url": ref, "type": "image"}]}):
            r = b.post("/publish", json={"brand": "globex", "platform": "meta", "caption": "x", **body})
            assert r.status_code == 400 and "bad_media" in r.text, (ref, r.status_code, r.text[:200])
            r = b.post("/publish/preview", json={"brand": "globex", "platform": "meta", "caption": "x", **body})
            assert r.status_code == 400, (ref, r.status_code)
    # the owner may use its own media in that form
    a = w["a"]
    connections.save_connection({"platform": "meta", "token": "AT", "target": "333", "name": "A2"}, w["aid"])
    r = a.post("/publish", json={"brand": w["slug"], "platform": "meta", "caption": "x",
                                 "image": "https://app.example" + w["img_url"]})
    assert r.status_code == 200, r.text
    assert r.json()["posts"][0]["media"][0].get("media_id") == w["img_id"]
    # an unrelated https URL stays an external URL
    r = b.post("/publish", json={"brand": "globex", "platform": "meta", "caption": "x",
                                 "image": "https://cdn.example.org/pic.png"})
    assert r.status_code == 200, r.text


# --------------------------------------------------------------------------- #
# Inside one agency: a member restricted to some clients
# --------------------------------------------------------------------------- #
MARK2 = "ZZCLIENTONLY"


@pytest.fixture()
def agency(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example")
    import requests

    def _no_requests(*a, **k):
        raise requests.ConnectionError("network disabled in the isolation sweep")

    monkeypatch.setattr(requests.Session, "request", _no_requests)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections, scheduler

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit.reset()
    monkeypatch.setattr(scheduler, "process_post", lambda rec, *a, **k: rec)
    from adpilot.api.app import app

    admin = TestClient(app, base_url="https://testserver")
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    owner = TestClient(app, base_url="https://testserver")
    aid = owner.post("/auth/signup", json={"email": "o@agency.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "agency"}).status_code == 200
    for slug in ("open-brand", "hidden-brand"):
        assert owner.post("/brands", json={"slug": slug, "name": slug, "url": f"https://{slug}.example.com",
                                           "languages": ["en"]}).status_code == 200
    open_c = owner.post("/agency/clients", json={"name": "Open", "brands": ["open-brand"]}).json()
    hidden_c = owner.post("/agency/clients", json={"name": MARK2 + " client", "brands": ["hidden-brand"]}).json()
    up = owner.post("/media/upload", json={"image": _data_url(_png())}).json()
    img_id = re.search(r"/gallery/([A-Za-z0-9_-]+)", up["url"]).group(1)
    doc = {"id": "cdhidden1", "kind": "image", "brand": "hidden-brand", "placement": "meta_feed", "width": 400,
           "height": 500, "layers": [{"type": "text", "id": "h", "text": MARK2, "x": .1, "y": .1, "w": .8,
                                      "h": .2, "font_size": 40}]}
    assert owner.put("/creatives/cdhidden1", json=doc).status_code == 200
    connections.save_connection({"platform": "meta", "token": "T", "target": "111", "name": "Page"}, aid)
    post = scheduler.enqueue("hidden-brand", "meta", MARK2 + " caption", account_id=aid,
                             scheduled_for="2099-01-01T10:00:00Z")
    ap = owner.post("/approvals", json={"brand": "hidden-brand", "title": MARK2,
                                        "items": [{"kind": "creative", "ref": "cdhidden1"}]}).json()
    assert owner.put("/memory/hidden-brand", json={"voice": MARK2}).status_code == 200
    m = owner.post("/account/members", json={"email": "m@agency.com", "password": "memberpass1",
                                             "permissions": ["campaigns.manage", "campaigns.view",
                                                             "clients.manage", "ads.spend"]}).json()
    assert owner.put(f"/agency/access/{m['id']}", json={"restricted": True,
                                                        "clients": [open_c["id"]]}).status_code == 200
    mem = TestClient(app, base_url="https://testserver")
    assert mem.post("/auth/login", json={"email": "m@agency.com", "password": "memberpass1"}).status_code == 200
    ids = {"slug": "hidden-brand", "brand": "hidden-brand", "doc_id": "cdhidden1", "concept_id": "cdhidden1",
           "pid": post["id"], "post_id": post["id"], "cid": [hidden_c["id"]], "apid": ap["id"],
           "media_id": img_id, "image_id": img_id, "network": "meta", "platform": "meta", "version": "1",
           "key": "cdhidden1", "uid": "x1"}
    return {"app": app, "owner": owner, "mem": mem, "aid": aid, "ids": ids, "post": post, "apid": ap["id"],
            "hidden_client": hidden_c["id"]}


def test_client_restricted_member_cannot_reach_other_clients_brands(agency):
    w = agency
    from adpilot import approvals, creative_doc as cd
    from adpilot.publish import scheduler

    def snap():
        p = scheduler.get_post(w["post"]["id"], w["aid"]) or {}
        a = approvals.get(w["aid"], w["apid"]) or {}
        return ((cd.get_doc("cdhidden1", w["aid"]) or {}).get("version"), p.get("status"), p.get("caption"),
                a.get("status"), a.get("version"), len(approvals.comments(w["aid"], w["apid"])),
                w["owner"].get("/memory/hidden-brand").json().get("voice"),
                [c["id"] for c in w["owner"].get("/agency/clients").json()["clients"]])

    before = snap()
    body = {"brand": "hidden-brand", "slug": "hidden-brand", "doc_id": "cdhidden1", "ref": "cdhidden1",
            "post_ids": [w["post"]["id"]], "client_id": w["hidden_client"], "text": "x", "decision": "approve",
            "items": [{"kind": "creative", "ref": "cdhidden1"}, {"kind": "post", "ref": w["post"]["id"]}],
            "caption": "changed", "scheduled_for": "2099-02-02T10:00:00Z"}
    leaks, calls = [], 0
    for r in _routes(w["app"]):
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            if (method, r.path) in _SKIP or r.path.startswith(("/admin/api", "/auth/users")):
                continue
            for path in _fill(r.path, w["ids"]):
                kw = {"json": body} if method in ("POST", "PUT", "PATCH") else {}
                res = w["mem"].request(method, path, **kw)
                calls += 1
                if MARK2 in res.text:
                    leaks.append(f"{method} {path} -> {res.status_code}")
                if method == "GET" and "{" not in r.path:
                    res = w["mem"].get(path, params={"brand": "hidden-brand"})
                    if MARK2 in res.text:
                        leaks.append(f"GET {path}?brand -> {res.status_code}")
    assert calls > 200
    assert not leaks, "another client's data reached a restricted member: " + "; ".join(leaks)
    assert snap() == before


def test_record_id_routes_apply_client_access(agency):
    """Routes keyed by a creative, video, concept or job id check the record's brand
    against the member's clients (the middleware only sees brand slugs)."""
    w = agency
    from adpilot import creative_doc as cd, jobs
    from adpilot.render.pipeline import CONCEPTS
    from adpilot.store import get_store

    aid, mem, owner = w["aid"], w["mem"], w["owner"]
    vdoc = cd.VideoDoc(id="vdhidden1", brand="hidden-brand", title=MARK2, duration=15.0)
    cd.save_doc(vdoc, aid)
    get_store().put_record(CONCEPTS, "cohidden1", {"brand": "hidden-brand", "copy": {"headline": MARK2},
                                                  "docs": [{"id": "cdhidden1", "placement": "meta_feed"}]}, aid)
    job = jobs.enqueue("api.campaign_kit", {"request": {"brand": "hidden-brand"}}, aid)
    open_doc = {"id": "cdopen1", "kind": "image", "brand": "open-brand", "placement": "meta_feed",
                "width": 400, "height": 500, "layers": []}
    assert mem.put("/creatives/cdopen1", json=open_doc).status_code == 200          # its own client: fine
    for method, path, body in (
            ("GET", "/creatives/cdhidden1", None), ("GET", "/creatives/cdhidden1/versions", None),
            ("GET", "/creatives/cdhidden1/versions/1", None), ("POST", "/creatives/cdhidden1/render", None),
            ("PUT", "/creatives/cdhidden1", {**open_doc, "id": "cdhidden1"}),      # moving it into reach
            ("GET", "/score/creatives/cdhidden1", None), ("POST", "/score/creatives/cdhidden1", {}),
            ("GET", "/videos/vdhidden1", None), ("PUT", "/videos/vdhidden1", {"brand": "open-brand"}),
            ("GET", "/videos/vdhidden1/render", None), ("POST", "/videos/vdhidden1/render", None),
            ("GET", "/creatives/concepts/cohidden1", None),
            ("POST", "/creatives/cohidden1/apply", {"layers": {}}),
            ("GET", f"/jobs/{job['id']}", None)):
        r = mem.request(method, path, **({"json": body} if body is not None else {}))
        assert r.status_code == 404, (method, path, r.status_code, r.text[:200])
        assert MARK2 not in r.text
    # a doc of another client can't be moved into the member's own client either
    assert mem.put("/creatives/cdopen1", json={**open_doc, "brand": "hidden-brand"}).status_code == 404
    assert "vdhidden1" not in mem.get("/videos").text
    # the owner still reaches everything
    assert owner.get("/creatives/cdhidden1").status_code == 200
    assert owner.get("/videos/vdhidden1").status_code == 200
    assert owner.get("/creatives/concepts/cohidden1").status_code == 200
    assert owner.get(f"/jobs/{job['id']}").status_code == 200
    assert (cd.get_doc("cdhidden1", aid) or {}).get("brand") == "hidden-brand"


def test_saved_copy_edits_keep_their_brand_and_apply_client_access(agency):
    """A saved copy edit remembers the brand it was saved under; a member restricted
    to other clients neither reads nor overwrites it."""
    w = agency
    owner, mem = w["owner"], w["mem"]
    key = "imghidden01"
    r = owner.put(f"/studio/copy/{key}", json={"brand": "hidden-brand", "headline": MARK2 + " headline"})
    assert r.status_code == 200, r.text
    assert MARK2 in owner.get("/studio/copy", params={"keys": key}).text
    assert MARK2 not in mem.get("/studio/copy", params={"keys": key}).text
    # without a brand in the body (the middleware has nothing to check) the record's brand applies
    assert mem.put(f"/studio/copy/{key}", json={"headline": "changed"}).status_code == 404
    assert mem.put(f"/studio/copy/{key}", json={"brand": "open-brand", "headline": "changed"}).status_code in (403, 404)
    assert owner.get("/studio/copy", params={"keys": key}).json()["copy"][key]["headline"] == MARK2 + " headline"
    # the member's own client still works, and the brand sticks to the record
    own = "imgopen0001"
    assert mem.put(f"/studio/copy/{own}", json={"brand": "open-brand", "headline": "mine"}).status_code == 200
    assert mem.put(f"/studio/copy/{own}", json={"headline": "mine 2"}).status_code == 200
    assert mem.get("/studio/copy", params={"keys": own}).json()["copy"][own]["headline"] == "mine 2"


# Every route that takes a brand in its JSON body, with a body that passes validation.
# The auth middleware only inspects bodies that declare a Content-Length (up to 1 MB),
# so each of these routes must check the brand itself.
_H = "hidden-brand"
BODY_BRAND_ROUTES = [
    ("POST", "/site-rebuilds", {"brand": _H, "origin": "https://hidden.example", "rights_confirmed": True}),
    ("POST", "/browser-runs", {"brand": _H, "origin": "https://hidden.example", "rights_confirmed": True, "request_id": "scope-test"}),
    ("POST", "/assistant/preview", {"brand": _H, "request_id": "scope-test", "steps": [{"intent": "find"}]}),
    ("POST", "/marketing-skills/{task}/draft", {"brand": _H, "request_id": "scope-test", "reviewer": "owner"}),
    ("POST", "/generate", {"brand": _H}),
    ("POST", "/autopilot/launch", {"brand": _H}),
    ("POST", "/autopilot/optimize", {"brand": _H}),
    ("POST", "/brands", {"slug": _H, "name": "taken over"}),
    ("POST", "/presenters/cast", {"brand": _H, "brief": "a woman in her thirties with a warm smile"}),
    ("POST", "/publish/preview", {"brand": _H, "caption": "x"}),
    ("POST", "/publish", {"brand": _H, "caption": "x"}),
    ("POST", "/publish/all", {"brand": _H, "variants": [{"platform": "meta", "caption": "x"}]}),
    ("POST", "/intel/product-lock", {"brand": _H, "scene": "a calm studio", "product_url": "https://p.example.com/x.png"}),
    ("POST", "/video", {"brand": _H}),
    ("POST", "/campaign-plans", {"brand": _H, "objective": "awareness", "start": "2030-01-10", "end": "2030-02-10"}),
    ("POST", "/team/run", {"brand": _H, "objective": "awareness"}),
    ("POST", "/agent/actions", {"brand": _H, "action": "score_variant", "args": {"headline": "x"}}),
    ("POST", "/agent/daily", {"brand": _H, "op": "dismiss"}),
    ("POST", "/videos/animate", {"brand": _H, "image_id": "imgopen0001"}),
    ("POST", "/videos/presenter", {"brand": _H, "image_id": "imgopen0001", "script": "Hello from the hidden brand's presenter."}),
    ("POST", "/studio/background", {"brand": _H}),
    ("POST", "/product-studio/shots", {"brand": _H, "image_id": "imgopen0001", "scenes": ["packshot"]}),
    ("POST", "/remix/static", {"brand": _H, "image_id": "imgopen0001", "prompt": "same scene, our product"}),
    ("POST", "/remix/clone", {"brand": _H, "video_id": "vidopen0001", "prompt": "same ad, our product", "rights_confirmed": True}),
    ("POST", "/remix/restyle", {"brand": _H, "video_id": "vidopen0001", "prompt": "a watercolour look", "rights_confirmed": True}),
    ("POST", "/cartoon/stills", {"brand": _H, "image_id": "imgopen0001", "style": "flat"}),
    ("POST", "/mascots/cast", {"brand": _H, "brief": "a cheerful orange fox in a scarf"}),
    ("PUT", "/studio/copy/{key}", {"brand": _H, "headline": "x"}),
    ("POST", "/score/variant", {"brand": _H, "variant": {"headline": "x", "primary_text": "y"}}),
    ("POST", "/shield/check", {"brand": _H, "text": "x"}),
    ("POST", "/approvals", {"brand": _H, "title": "x", "items": [{"kind": "creative", "ref": "cdopen9"}]}),
    ("POST", "/ads/launch/preview", {"brand": _H}),
    ("PUT", "/creatives/{doc_id}", {"id": "cdchunked1", "kind": "image", "brand": _H, "placement": "meta_feed",
                                      "width": 400, "height": 500, "layers": []}),
    ("PUT", "/videos/{doc_id}", {"brand": _H}),
    ("PUT", "/publish/scorecard/manual", {"brand": _H, "connection_id": "conn-open-1", "followers": 10}),
    ("POST", "/publish/dm-flows/preview", {"brand": _H, "connection_id": "conn-open-1", "keywords": ["guide"]}),
    ("POST", "/publish/dm-flows", {"brand": _H, "connection_id": "conn-open-1", "keywords": ["guide"],
                                   "offer": "link", "url": "https://p.example.com/guide"}),
    ("PUT", "/publish/dm-flows/{fid}", {"brand": _H, "connection_id": "conn-open-1", "enabled": False}),
    ("POST", "/agent/messages", {"brand": _H, "message": "what should we post?",
                                 "context": {"view": "dashboard", "brand": _H}}),
]
_PATH_IDS = {"/marketing-skills/{task}/draft": "/marketing-skills/social-post/draft",
             "/studio/copy/{key}": "/studio/copy/imgchunked01", "/creatives/{doc_id}": "/creatives/cdchunked1",
             "/videos/{doc_id}": "/videos/vdopen9", "/publish/dm-flows/{fid}": "/publish/dm-flows/dmopen9"}


def _chunked(body: dict):
    import json as _json

    raw = _json.dumps(body).encode()

    def gen():                       # no Content-Length: sent with Transfer-Encoding: chunked
        yield raw[:5]
        yield raw[5:]

    return gen()


def test_body_brand_routes_check_client_access_without_the_middleware(agency, monkeypatch):
    """A client-restricted member names another client's brand in a chunked JSON body
    (which the auth middleware does not read): each route refuses it with 404, the
    refusal comes from the route's own check, and nothing changes."""
    w = agency
    from adpilot import clients, creative_doc as cd
    from adpilot.api.routes_studio import COPY
    from adpilot.config import load_brands
    from adpilot.store import get_store

    aid, mem = w["aid"], w["mem"]
    cd.save_doc(cd.VideoDoc(id="vdopen9", brand="open-brand", title="v", duration=15.0), aid)
    seen: list = []
    real = clients.brand_allowed

    def spy(user, slug):
        seen.append(slug)
        return real(user, slug)

    monkeypatch.setattr(clients, "brand_allowed", spy)
    hidden_before = load_brands(account_id=aid)["hidden-brand"].model_dump()
    monkeypatch.setenv("ADPILOT_INTELLIGENCE", aid)
    import json as _json
    monkeypatch.setenv("ADPILOT_WEB_TOOLS", _json.dumps({aid: ["browser", "rebuild"]}))
    for method, path, body in BODY_BRAND_ROUTES:
        seen.clear()
        r = mem.request(method, _PATH_IDS.get(path, path), content=_chunked(body),
                        headers={"content-type": "application/json"})
        assert r.status_code == 404, (method, path, r.status_code, r.text[:300])
        assert _H in seen, f"{method} {path} did not check the body's brand itself"
        assert MARK2 not in r.text
    # the same requests with a Content-Length are stopped by the middleware too
    r = mem.post("/studio/background", json={"brand": _H})
    assert r.status_code == 404
    # nothing was created or changed for the hidden client
    assert load_brands(account_id=aid)["hidden-brand"].model_dump() == hidden_before
    assert get_store().get_record(COPY, "imgchunked01", aid) is None
    assert cd.get_doc("cdchunked1", aid) is None
    assert (cd.get_doc("vdopen9", aid) or {}).get("brand") == "open-brand"


def test_body_brand_sweep_covers_every_route_with_a_brand_field(agency):
    """A new route whose body model has a ``brand`` field must join the sweep above."""
    swept = {(m, p) for m, p, _ in BODY_BRAND_ROUTES}
    found, missing = 0, []
    for path, route in _api_routes(agency["app"]):
        if path.startswith("/api/v1"):            # API-key routes: the key's own client access applies
            continue
        bf = route.body_field
        model = getattr(bf, "type_", None) or getattr(getattr(bf, "field_info", None), "annotation", None)
        if "brand" not in (getattr(model, "model_fields", None) or {}):
            continue
        for method in route.methods & {"POST", "PUT", "PATCH"}:
            found += 1
            if (method, path) not in swept:
                missing.append(f"{method} {path}")
    assert found >= 10
    assert not missing, "add these routes to BODY_BRAND_ROUTES: " + ", ".join(missing)


def _api_routes(app):
    from fastapi.routing import APIRoute

    def walk(routes, prefix=""):
        for r in routes:
            if type(r).__name__ == "_IncludedRouter":
                ctx = r.include_context
                yield from walk(r.original_router.routes, prefix + (ctx.prefix or ""))
            elif isinstance(r, APIRoute):
                yield prefix + r.path, r

    return list(walk(app.routes))


def test_brandless_copy_edits_are_out_of_reach_for_restricted_members(agency):
    """Copy edits saved before records carried a brand have no brand: a member
    restricted to some clients neither reads nor overwrites them; owners still do."""
    w = agency
    from adpilot.store import get_store

    from adpilot.api.routes_studio import COPY

    aid, owner, mem = w["aid"], w["owner"], w["mem"]
    key = "imglegacy01"
    get_store().put_record(COPY, key, {"headline": MARK2 + " legacy", "platform": "meta"}, aid)
    assert MARK2 in owner.get("/studio/copy", params={"keys": key}).text
    assert mem.get("/studio/copy", params={"keys": key}).json()["copy"] == {}
    assert mem.put(f"/studio/copy/{key}", json={"headline": "mine now"}).status_code == 404
    assert mem.put(f"/studio/copy/{key}", json={"brand": "open-brand", "headline": "mine now"}).status_code == 404
    assert get_store().get_record(COPY, key, aid)["headline"] == MARK2 + " legacy"
    # a restricted member names the brand of a new edit (one of its clients)
    assert mem.put("/studio/copy/imgnobrand1", json={"headline": "x"}).status_code == 400
    # the owner still reads and edits the legacy record
    r = owner.put(f"/studio/copy/{key}", json={"headline": "owner edit"})
    assert r.status_code == 200, r.text
    assert owner.get("/studio/copy", params={"keys": key}).json()["copy"][key]["headline"] == "owner edit"


def test_re_adding_another_clients_brand_is_refused_before_its_site_is_read(agency, monkeypatch):
    import adpilot.brand.extractor as ex

    calls = []
    monkeypatch.setattr(ex, "extract_brand", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(AssertionError))
    r = agency["mem"].post("/brands", json={"slug": "hidden-brand", "url": "https://hidden-brand.example.com",
                                            "extract": True})
    assert r.status_code == 404 and calls == []


def test_product_studio_runs_and_brandless_runs_apply_client_access(agency, monkeypatch):
    """Product-studio runs list only the member's clients' runs (brand, pictures and
    download links of another client stay hidden), and a restricted member cannot dodge
    the brand check by starting a run with no brand."""
    w = agency
    from adpilot.api import routes_product as rp
    from adpilot.providers import router as R

    aid, mem, owner = w["aid"], w["mem"], w["owner"]
    base = {"imageId": w["ids"]["image_id"], "mode": "composite", "quality": "medium", "aspect": "4:5",
            "status": "succeeded", "results": [], "createdAt": 1.0}
    rp._store().put_record(rp.RUNS, "p" + "1" * 20, {**base, "brand": "hidden-brand", "scenes": [MARK2]}, aid)
    rp._store().put_record(rp.RUNS, "p" + "2" * 20, {**base, "brand": "", "scenes": [MARK2 + " nobrand"]}, aid)
    rp._store().put_record(rp.RUNS, "p" + "3" * 20, {**base, "brand": "open-brand", "scenes": ["packshot"]}, aid)
    r = mem.get("/product-studio/runs")
    assert r.status_code == 200 and MARK2 not in r.text
    assert [x["run_id"] for x in r.json()["runs"]] == ["p" + "3" * 20]
    assert len(owner.get("/product-studio/runs").json()["runs"]) == 3           # the owner sees all
    monkeypatch.setattr(R, "available", lambda task, need_reference=False: ["fal"])
    r = mem.post("/product-studio/shots", json={"image_id": w["ids"]["image_id"], "scenes": ["packshot"]})
    assert r.status_code == 422, r.text
    r = mem.post("/product-studio/shots", json={"image_id": w["ids"]["image_id"], "scenes": ["packshot"],
                                                "brand": "hidden-brand"})
    assert r.status_code == 404
    r = mem.post("/product-studio/shots", json={"image_id": w["ids"]["image_id"], "scenes": ["packshot"],
                                                "brand": "open-brand"})
    assert r.status_code == 202, r.text
