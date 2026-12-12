"""Phase 3 — team members + granular permissions, all scoped to one account."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return app


def test_members_plan_gating_and_permissions(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin = TestClient(app)
    owner = TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1", "name": "Admin"})
    aid = owner.post("/auth/signup", json={"email": "o@acme.com", "password": "password1", "name": "Owner"}).json()["accountId"]

    # on the trial (1 seat) the owner cannot add members
    r = owner.post("/account/members", json={"email": "m@acme.com", "password": "memberpass1",
                                             "permissions": ["campaigns.manage"]})
    assert r.status_code == 402

    # upgrade to a team plan (growth = 3 seats), then add a member with ONLY campaigns.manage
    assert owner.post("/account/plan", json={"plan": "growth"}).status_code == 402   # checkout only
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "growth"}).status_code == 200
    r = owner.post("/account/members", json={"email": "m@acme.com", "password": "memberpass1",
                                             "name": "Mem", "permissions": ["campaigns.manage"]})
    assert r.status_code == 200
    assert r.json()["role"] == "member" and r.json()["permissions"] == ["campaigns.manage"]

    team = owner.get("/account/members").json()
    assert team["seats_used"] == 2 and team["team_enabled"] is True
    assert {m["email"] for m in team["members"]} == {"o@acme.com", "m@acme.com"}

    # the member logs in and acts INSIDE the owner's account, limited to their permission
    member = TestClient(app)
    assert member.post("/auth/login", json={"email": "m@acme.com", "password": "memberpass1"}).status_code == 200
    assert member.post("/brands", json={"slug": "mem-brand", "name": "Mem Brand"}).status_code == 200  # campaigns.manage
    assert member.post("/account/plan", json={"plan": "pro"}).status_code == 403          # no billing.plan
    assert member.post("/account/members", json={"email": "x@acme.com", "password": "password1"}).status_code == 403
    assert member.post("/account/keys", json={"provider": "openai", "key": "sk-x"}).status_code == 403  # owner-only

    # the member's brand lives in the shared account — the owner sees it too
    assert "mem-brand" in {b["slug"] for b in member.get("/brands").json()}
    assert "mem-brand" in {b["slug"] for b in owner.get("/brands").json()}

    # the owner has every capability
    assert owner.post("/account/plan", json={"plan": "pro"}).status_code == 402      # allowed, but checkout
    assert owner.post("/account/keys", json={"provider": "openai", "key": "sk-owner"}).status_code == 200


def test_members_cannot_cross_accounts(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin = TestClient(app)
    acme = TestClient(app)
    globex = TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1", "name": "Admin"})
    acme_aid = acme.post("/auth/signup", json={"email": "a@acme.com", "password": "password1", "name": "Acme"}).json()["accountId"]
    globex.post("/auth/signup", json={"email": "b@globex.com", "password": "password1", "name": "Globex"})
    admin.post(f"/admin/api/accounts/{acme_aid}/plan", json={"plan": "growth"})
    mid = acme.post("/account/members", json={"email": "m@acme.com", "password": "memberpass1",
                                              "permissions": ["members.manage"]}).json()["id"]
    # Globex (a different account) can never see or remove Acme's member
    assert mid not in {m["id"] for m in globex.get("/account/members").json()["members"]}
    assert globex.delete(f"/account/members/{mid}").status_code == 404
