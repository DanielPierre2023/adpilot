"""Regression tests from the independent review of the agency track."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)


# a time inside the scheduler's window (at most a year ahead)
_SOON = (datetime.now(timezone.utc) + timedelta(days=30)).replace(microsecond=0).isoformat()


def _restricted_member(app, owner, perms, clients_):
    m = owner.post("/account/members", json={"email": "m@agency.com", "password": "memberpass1",
                                             "permissions": perms}).json()
    assert owner.put(f"/agency/access/{m['id']}",
                     json={"restricted": True, "clients": clients_}).status_code == 200
    mem = TestClient(app)
    assert mem.post("/auth/login", json={"email": "m@agency.com", "password": "memberpass1"}).status_code == 200
    return m, mem


def test_restricted_member_cannot_pull_other_clients_brands(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    bolt = owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]}).json()
    _, mem = _restricted_member(app, owner, ["campaigns.manage", "campaigns.view", "clients.manage"], [acme["id"]])
    # moving another client's brand into its own client would widen its access
    assert mem.post(f"/agency/clients/{acme['id']}/brands", json={"brand": "bolt-bikes"}).status_code == 404
    assert mem.get("/brands/bolt-bikes").status_code == 404
    # nor may it touch clients outside its access
    assert mem.put(f"/agency/clients/{bolt['id']}", json={"requireApproval": False}).status_code == 404
    assert mem.delete(f"/agency/clients/{bolt['id']}").status_code == 404
    assert mem.delete(f"/agency/clients/{bolt['id']}/brands/bolt-bikes").status_code == 404
    assert mem.post("/agency/clients", json={"name": "Mine"}).status_code == 403
    rows = {c["name"]: c for c in owner.get("/agency/clients").json()["clients"]}
    assert rows["Bolt"]["brands"] == ["bolt-bikes"] and rows["Acme"]["brands"] == ["acme-shoes"]
    # inside its own client it can still work
    assert mem.put(f"/agency/clients/{acme['id']}", json={"notes": "ok"}).status_code == 200



def test_custom_domain_cannot_be_the_apps_own_host(env, monkeypatch):
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    monkeypatch.delenv("ADPILOT_ALLOWED_ORIGINS", raising=False)
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    # claiming the host the studio itself is served on would bind every review link
    # opened there to this agency
    for hdrs in ({"host": "studio.adpilot-prod.io"}, {"x-forwarded-host": "studio.adpilot-prod.io"}):
        r = owner.post("/agency/domains", json={"hostname": "studio.adpilot-prod.io"}, headers=hdrs)
        assert r.status_code == 400, r.text
    assert owner.post("/agency/domains", json={"hostname": "review.agency-one.com"}).status_code == 200


def test_restricted_member_cannot_create_an_unrestricted_member(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]})
    m = owner.post("/account/members", json={"email": "lead@agency.com", "password": "memberpass1",
                                             "permissions": ["members.manage", "campaigns.view"]}).json()
    assert owner.put(f"/agency/access/{m['id']}", json={"restricted": True, "clients": [acme["id"]]}).status_code == 200
    lead = TestClient(app)
    assert lead.post("/auth/login", json={"email": "lead@agency.com", "password": "memberpass1"}).status_code == 200
    r = lead.post("/account/members", json={"email": "sock@agency.com", "password": "sockpass11",
                                            "permissions": ["campaigns.view"]})
    assert r.status_code == 200, r.text
    sock = TestClient(app)
    assert sock.post("/auth/login", json={"email": "sock@agency.com", "password": "sockpass11"}).status_code == 200
    # the new member inherits the creator's client restriction
    assert {b["slug"] for b in sock.get("/brands").json()} == {"acme-shoes"}
    assert sock.get("/brands/bolt-bikes").status_code == 404
    # an owner-created member stays unrestricted
    owner.post("/account/members", json={"email": "free@agency.com", "password": "freepass11",
                                         "permissions": ["campaigns.view"]})
    free = TestClient(app)
    free.post("/auth/login", json={"email": "free@agency.com", "password": "freepass11"})
    assert {"acme-shoes", "bolt-bikes"} <= {b["slug"] for b in free.get("/brands").json()}


def test_restricted_member_cannot_manage_members_with_wider_client_access(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    lead = owner.post("/account/members", json={"email": "lead@agency.com", "password": "memberpass1",
                                                "permissions": ["members.manage", "campaigns.view",
                                                                "campaigns.manage"]}).json()
    owner.put(f"/agency/access/{lead['id']}", json={"restricted": True, "clients": [acme["id"]]})
    wide = owner.post("/account/members", json={"email": "wide@agency.com", "password": "widepass11",
                                                "permissions": ["campaigns.view"]}).json()   # unrestricted
    c = TestClient(app)
    c.post("/auth/login", json={"email": "lead@agency.com", "password": "memberpass1"})
    assert c.put(f"/account/members/{wide['id']}/permissions",
                 json={"permissions": ["campaigns.view", "campaigns.manage"]}).status_code == 403
    assert c.delete(f"/account/members/{wide['id']}").status_code == 403
    # a member it created (same restriction) stays manageable
    mine = c.post("/account/members", json={"email": "mine@agency.com", "password": "minepass11",
                                            "permissions": ["campaigns.view"]}).json()
    assert c.put(f"/account/members/{mine['id']}/permissions",
                 json={"permissions": ["campaigns.view", "campaigns.manage"]}).status_code == 200
    assert c.delete(f"/account/members/{mine['id']}").status_code == 200


def test_restricted_member_lists_only_its_clients_posts_and_history(env, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]})
    for b in ("acme-shoes", "bolt-bikes"):
        assert owner.post("/publish", json={"brand": b, "platform": "meta", "caption": f"hi {b}",
                                            "scheduled_for": _SOON}).status_code == 200
    from adpilot.models import AdSet, Objective
    from adpilot.store import get_store
    for b in ("acme-shoes", "bolt-bikes"):
        get_store().save_adset(AdSet(brand=b, objective=Objective.traffic, variants=[]), account_id=aid)
    _, mem = _restricted_member(app, owner, ["campaigns.manage", "campaigns.view"], [acme["id"]])
    posts = mem.get("/publish/posts").json()["posts"]
    assert {p["brand"] for p in posts} == {"acme-shoes"}
    bolt_post = next(p for p in owner.get("/publish/posts").json()["posts"] if p["brand"] == "bolt-bikes")
    assert mem.delete(f"/publish/posts/{bolt_post['id']}").status_code == 404
    assert any(p["id"] == bolt_post["id"] for p in owner.get("/publish/posts").json()["posts"])
    hist = mem.get("/history").json()["campaigns"]
    assert hist and {h["brand"] for h in hist} == {"acme-shoes"}
    assert {h["brand"] for h in owner.get("/history").json()["campaigns"]} >= {"acme-shoes", "bolt-bikes"}


def test_post_item_must_belong_to_the_approval_brand(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]})
    owner.post("/publish", json={"brand": "bolt-bikes", "platform": "meta", "caption": "secret launch",
                                 "scheduled_for": _SOON})
    bolt_post = owner.get("/publish/posts").json()["posts"][0]
    _, mem = _restricted_member(app, owner, ["campaigns.manage", "campaigns.view"], [acme["id"]])
    r = mem.post("/approvals", json={"brand": "acme-shoes", "items": [{"kind": "post", "ref": bolt_post["id"]}]})
    assert r.status_code == 404, r.text


def test_an_approval_is_decided_once_even_when_two_decisions_race(env, monkeypatch):
    from adpilot import approvals

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    rec = approvals.create(aid, brand="acme-shoes", actor={"kind": "user", "id": "u", "name": "U"},
                           items=[{"kind": "variant", "headline": "H", "primary_text": "T"}])
    hooks = []
    monkeypatch.setattr(approvals, "_APPROVED_HOOKS", [lambda a, r: hooks.append(r["id"])])
    # both requests read the record while it is still pending
    stale = approvals.must_get(aid, rec["id"])
    monkeypatch.setattr(approvals, "must_get", lambda a, i: dict(stale))
    approvals.decide(aid, rec["id"], "approve", {"kind": "reviewer", "id": "r1", "name": "A"})
    with pytest.raises(approvals.ApprovalError) as e:
        approvals.decide(aid, rec["id"], "approve", {"kind": "reviewer", "id": "r2", "name": "B"})
    assert e.value.status_code == 409
    assert hooks == [rec["id"]]
