"""Agency portal: client workspaces, per-client access, usage CSV, approvals with
signed review links, the publishing gate, white-label branding and custom hosts."""
from __future__ import annotations

import base64
import json
import time

import pytest
from fastapi.testclient import TestClient

from adpilot import approvals, clients, whitelabel

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ZONE_ID", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    whitelabel._CACHE.clear()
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
    r = c.post("/brands", json={"slug": slug, "name": slug.title(), "url": f"https://{slug}.example.com"})
    assert r.status_code == 200, r.text


def test_clients_need_agency_plan_and_group_brands(env):
    app, admin, owner, aid = env
    assert owner.post("/agency/clients", json={"name": "Acme"}).status_code == 402
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    r = owner.post("/agency/clients", json={"name": "Acme Ltd", "brands": ["acme-shoes"], "requireApproval": True})
    assert r.status_code == 200, r.text
    acme = r.json()
    assert acme["brands"] == ["acme-shoes"] and acme["requireApproval"] is True
    bolt = owner.post("/agency/clients", json={"name": "Bolt"}).json()
    # a brand belongs to one client: moving it removes it from the other
    assert owner.post(f"/agency/clients/{bolt['id']}/brands", json={"brand": "acme-shoes"}).status_code == 200
    rows = {c["name"]: c for c in owner.get("/agency/clients").json()["clients"]}
    assert rows["Acme Ltd"]["brands"] == [] and rows["Bolt"]["brands"] == ["acme-shoes"]
    assert owner.post(f"/agency/clients/{bolt['id']}/brands", json={"brand": "nope"}).status_code == 404
    assert owner.put("/agency/clients/c_000000000000", json={"name": "x"}).status_code == 404
    assert owner.put(f"/agency/clients/{acme['id']}", json={"contactEmail": "bad"}).status_code == 400


def test_restricted_member_sees_only_its_clients(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]})
    m = owner.post("/account/members", json={"email": "m@agency.com", "password": "memberpass1",
                                             "permissions": ["campaigns.manage", "campaigns.view"]}).json()
    assert owner.put(f"/agency/access/{m['id']}", json={"restricted": True, "clients": [acme["id"]]}).status_code == 200
    mem = TestClient(app)
    assert mem.post("/auth/login", json={"email": "m@agency.com", "password": "memberpass1"}).status_code == 200
    slugs = {b["slug"] for b in mem.get("/brands").json()}
    assert "acme-shoes" in slugs and "bolt-bikes" not in slugs
    assert mem.get("/brands/bolt-bikes").status_code == 404
    assert mem.get("/brands/acme-shoes").status_code == 200
    assert mem.get("/history", params={"brand": "bolt-bikes"}).status_code == 404
    assert mem.post("/publish", json={"brand": "bolt-bikes", "platform": "meta", "caption": "x"}).status_code == 404
    assert [c["name"] for c in mem.get("/agency/clients").json()["clients"]] == ["Acme"]
    # the member can't widen its own access
    assert mem.put(f"/agency/access/{m['id']}", json={"restricted": False}).status_code == 403


def test_usage_csv_per_client_and_formula_guard(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    owner.post("/agency/clients", json={"name": "=HYPERLINK(\"x\")", "brands": ["acme-shoes"]})
    from adpilot.store import get_store

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    get_store().put_record("reservations", "r1", {"kind": "image", "units": 4, "credits": 4, "byo": False,
                                                  "status": "committed", "usedUnits": 3, "usedCredits": 3,
                                                  "meta": {"brand": "acme-shoes"}, "ts": now}, aid)
    get_store().put_record("posts", "p1", {"brand": "acme-shoes", "status": "posted", "posted_at": now}, aid)
    r = owner.get("/agency/usage.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("month,client_id,client,brand,credits")
    assert "acme-shoes" in lines[1] and ",3,0,3,0,1," in lines[1]
    assert "'=HYPERLINK" in lines[1]            # neutralised for spreadsheets
    other = TestClient(app)
    other.post("/auth/signup", json={"email": "z@other.com", "password": "password1"})
    assert "acme-shoes" not in other.get("/agency/usage.csv").text


def test_approval_flow_with_review_link_and_held_post(env, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"], "requireApproval": True})
    from adpilot import gallery

    img_id, _ = gallery.save(PNG, account_id=aid)
    # publishing a client brand that needs approval: the post is held
    r = owner.post("/publish", json={"brand": "acme-shoes", "platform": "meta", "caption": "Hello",
                                     "image": f"/gallery/{img_id}"})
    assert r.status_code == 200, r.text
    assert r.json()["held_for_approval"] is True
    held = {**r.json()["posts"][0], "approval_id": r.json()["approval_id"]}
    assert held["status"] == "awaiting_approval" and held["approval_id"]
    from adpilot.publish.scheduler import due_posts

    assert all(p["id"] != held["id"] for p in due_posts())      # the scheduler skips it
    apid = held["approval_id"]

    link = owner.post(f"/approvals/{apid}/links", json={"label": "Jane (Acme)", "ttl_hours": 48}).json()
    assert "/review#rv1." in link["url"] and "?" not in link["url"]
    token = link["url"].split("#", 1)[1]
    anon = TestClient(app)
    page = anon.get("/review")
    assert page.status_code == 200
    assert "fonts.googleapis.com" not in page.text                # self-hosted fonts only
    assert anon.get("/static/fonts/fonts.css").status_code == 200
    assert anon.get("/review/api/session").status_code == 401
    s = anon.get("/review/api/session", headers={"X-Review-Token": token})
    assert s.status_code == 200 and s.headers["cache-control"] == "no-store"
    view = s.json()
    assert view["status"] == "pending" and view["items"][0]["kind"] == "post"
    assert view["items"][0]["image_url"].startswith(f"/m/image/{img_id}?")
    assert anon.get(view["items"][0]["image_url"]).status_code == 200      # signed media works anonymously
    # tampered token
    bad = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    assert anon.get("/review/api/session", headers={"X-Review-Token": bad}).status_code == 401
    # comments pinned to a point; bad pins refused
    assert anon.post("/review/api/comments", headers={"X-Review-Token": token},
                     json={"item": 0, "text": "Logo bigger", "pin": {"x": 0.4, "y": 0.2}, "name": "Jane"}).status_code == 200
    assert anon.post("/review/api/comments", headers={"X-Review-Token": token},
                     json={"item": 0, "text": "x", "pin": {"x": 4}}).status_code == 400
    assert anon.post("/review/api/comments", headers={"X-Review-Token": token},
                     json={"item": 9, "text": "x"}).status_code == 400
    # request changes -> resubmit (v2) -> approve releases the post
    assert anon.post("/review/api/decision", headers={"X-Review-Token": token},
                     json={"decision": "request_changes", "name": "Jane"}).json()["status"] == "changes_requested"
    assert anon.post("/review/api/decision", headers={"X-Review-Token": token},
                     json={"decision": "approve"}).status_code == 409
    assert owner.post(f"/approvals/{apid}/resubmit", json={"note": "bigger logo"}).json()["version"] == 2
    assert anon.post("/review/api/decision", headers={"X-Review-Token": token},
                     json={"decision": "approve", "name": "Jane"}).json()["status"] == "approved"
    from adpilot.publish.scheduler import get_post

    assert get_post(held["id"], aid)["status"] == "pending"
    full = owner.get(f"/approvals/{apid}").json()
    actions = [e["action"] for e in full["events"]]
    for a in ("requested", "link_created", "viewed", "commented", "changes_requested", "resubmitted", "approved"):
        assert a in actions
    assert full["comments"][0]["pin"] == {"x": 0.4, "y": 0.2} and full["comments"][0]["version"] == 1
    # revoked link stops working; other tenants never see the approval
    lid = full["links"][0]["id"]
    assert owner.delete(f"/approvals/{apid}/links/{lid}").status_code == 200
    assert anon.get("/review/api/session", headers={"X-Review-Token": token}).status_code == 401
    other = TestClient(app)
    other.post("/auth/signup", json={"email": "z@other.com", "password": "password1"})
    assert other.get(f"/approvals/{apid}").status_code == 404


def test_expired_link_and_custom_host_binding(env, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    from adpilot import gallery

    img_id, _ = gallery.save(PNG, account_id=aid)
    ap = owner.post("/approvals", json={"brand": "acme-shoes", "items": [{"kind": "image", "ref": img_id}]}).json()
    link = approvals.create_link(aid, ap["id"], {"kind": "user", "id": "o"}, ttl_hours=1)
    # custom hostname mapped to ANOTHER agency: this agency's token is refused there
    from adpilot.store import get_store

    get_store().put_record("custom_hosts", "review.other.com", {"tenant": "someone-else", "status": "active"},
                           "__platform__")
    anon = TestClient(app)
    h = {"X-Review-Token": link["token"]}
    assert anon.get("/review/api/session", headers={**h, "X-Forwarded-Host": "review.other.com"}).status_code == 401
    assert anon.get("/review/api/session", headers=h).status_code == 200
    # an expired token is refused
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 2 * 3600)
    with pytest.raises(approvals.ApprovalError):
        approvals.verify_token(link["token"])
    monkeypatch.setattr(time, "time", real)
    # an image of another account can't be put up for approval
    other_img, _ = gallery.save(PNG, account_id="someone-else")
    r = owner.post("/approvals", json={"brand": "acme-shoes", "items": [{"kind": "image", "ref": other_img}]})
    assert r.status_code == 404


def test_whitelabel_branding_and_custom_domain(env, monkeypatch):
    app, admin, owner, aid = env
    assert owner.put("/agency/whitelabel", json={"name": "Studio X"}).status_code == 402
    _plan(admin, aid, "agency")
    assert owner.put("/agency/whitelabel", json={"accent": "red"}).status_code == 400
    from adpilot import gallery

    logo, _ = gallery.save(PNG, account_id=aid)
    r = owner.put("/agency/whitelabel", json={"name": "Studio X", "accent": "#AA3366", "logoId": logo,
                                              "hidePoweredBy": True})
    assert r.status_code == 200 and r.json()["branding"]["accent"] == "#aa3366"
    pub = whitelabel.public_branding(aid)
    assert pub["poweredBy"] is False and pub["logo_url"].startswith(f"/m/image/{logo}?")
    # custom domain without Cloudflare configured: stored for manual setup
    assert owner.post("/agency/domains", json={"hostname": "127.0.0.1"}).status_code == 400
    assert owner.post("/agency/domains", json={"hostname": "x.workers.dev"}).status_code == 400
    r = owner.post("/agency/domains", json={"hostname": "Review.StudioX.com"})
    assert r.status_code == 200 and r.json()["status"] == "manual" and r.json()["verified"] is False
    # an unverified (manual) hostname is not served: it binds no review link to the agency
    assert whitelabel.tenant_for_host("review.studiox.com") is None
    assert owner.post("/admin/api/domains/review.studiox.com/verify").status_code == 403    # operator only
    r = admin.post("/admin/api/domains/review.studiox.com/verify")
    assert r.status_code == 200 and r.json()["verified"] is True, r.text
    assert whitelabel.tenant_for_host("review.studiox.com") == aid
    assert owner.get("/agency/domains").json()["domains"][0]["verified"] is True
    assert owner.post("/agency/domains/review.studiox.com/refresh").status_code == 200       # keeps it
    assert whitelabel.tenant_for_host("review.studiox.com") == aid
    assert owner.post("/agency/domains", json={"hostname": "two.studiox.com"}).status_code == 402   # 1 on agency
    other = TestClient(app)
    oid = other.post("/auth/signup", json={"email": "z@other.com", "password": "password1"}).json()["accountId"]
    _plan(admin, oid, "agency_pro")
    assert other.post("/agency/domains", json={"hostname": "review.studiox.com"}).status_code == 409


def test_custom_domain_with_cloudflare_mocked(env, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-token-test")
    monkeypatch.setenv("CLOUDFLARE_ZONE_ID", "0" * 32)
    calls = []

    class R:
        def __init__(self, data, code=200):
            self._d, self.status_code = data, code

        def json(self):
            return self._d

    def fake_request(method, url, json=None, headers=None, timeout=None):
        calls.append((method, url, json, headers))
        assert url.startswith("https://api.cloudflare.com/client/v4/zones/" + "0" * 32 + "/custom_hostnames")
        return R({"success": True, "result": {"id": "24c8c68e-bec2-49b6", "status": "pending",
                                              "ssl": {"status": "pending_validation"},
                                              "ownership_verification": {"type": "txt", "name": "_cf-custom-hostname.r.x.com",
                                                                         "value": "abc"}}})

    import httpx

    monkeypatch.setattr(httpx, "request", fake_request)
    r = owner.post("/agency/domains", json={"hostname": "r.x.com"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "pending" and d["verification"]["txt_name"] == "_cf-custom-hostname.r.x.com"
    assert calls[0][0] == "POST" and calls[0][2] == {"hostname": "r.x.com", "ssl": {"method": "http", "type": "dv"}}
    assert calls[0][3]["Authorization"] == "Bearer cf-token-test"
    assert "cf-token-test" not in json.dumps(d)


def test_clients_unit_access_helpers(env):
    app, admin, owner, aid = env
    assert clients.allowed_brands({"role": "owner", "accountId": aid}) is None
    assert clients.allowed_brands(None) is None


def test_unverified_custom_host_is_not_served(env, monkeypatch):
    """Claiming a hostname is not enough: until it is verified, review links of other
    agencies still open on it and the claimant's own links are not bound to it."""
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    from adpilot import gallery
    from adpilot.store import get_store

    img_id, _ = gallery.save(PNG, account_id=aid)
    ap = owner.post("/approvals", json={"brand": "acme-shoes", "items": [{"kind": "image", "ref": img_id}]}).json()
    link = approvals.create_link(aid, ap["id"], {"kind": "user", "id": "o"}, ttl_hours=1)
    h = {"X-Review-Token": link["token"], "X-Forwarded-Host": "review.claimed.com"}
    anon = TestClient(app)
    for status in ("manual", "pending"):
        get_store().put_record("custom_hosts", "review.claimed.com", {"tenant": "someone-else", "status": status},
                               "__platform__")
        whitelabel._CACHE.clear()
        assert whitelabel.tenant_for_host("review.claimed.com") is None
        assert anon.get("/review/api/session", headers=h).status_code == 200
    get_store().put_record("custom_hosts", "review.claimed.com", {"tenant": "someone-else", "status": "active"},
                           "__platform__")
    whitelabel._CACHE.clear()
    assert whitelabel.tenant_for_host("review.claimed.com") == "someone-else"
    assert anon.get("/review/api/session", headers=h).status_code == 401
