"""SEC1-09: members cannot grant permissions they do not hold, cannot edit their own
permissions, only the owner grants members.manage, and BYO keys need keys.manage."""
from __future__ import annotations

from fastapi.testclient import TestClient

from adpilot import team


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return app


def _team_account(app, plan="agency"):
    admin, owner = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = owner.post("/auth/signup", json={"email": "o@acme.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": plan}).status_code == 200
    return admin, owner, aid


def _login(app, email, pw="memberpass1"):
    c = TestClient(app)
    assert c.post("/auth/login", json={"email": email, "password": pw}).status_code == 200
    return c


def test_member_cannot_escalate_itself_or_grant_beyond_own(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _admin, owner, aid = _team_account(app)
    r = owner.post("/account/members", json={"email": "lead@acme.com", "password": "memberpass1",
                                             "permissions": ["members.manage", "campaigns.manage"]})
    assert r.status_code == 200
    lead_id = r.json()["id"]
    lead = _login(app, "lead@acme.com")

    # the reproduced escalation: a members.manage member grants itself billing + top-up
    r = lead.put(f"/account/members/{lead_id}/permissions",
                 json={"permissions": ["members.manage", "billing.plan", "tokens.add", "campaigns.manage"]})
    assert r.status_code == 403
    # ...and may not grant a newcomer anything it lacks, nor members.manage
    assert lead.post("/account/members", json={"email": "n1@acme.com", "password": "memberpass1",
                                               "permissions": ["billing.plan"]}).status_code == 403
    assert lead.post("/account/members", json={"email": "n2@acme.com", "password": "memberpass1",
                                               "permissions": ["members.manage"]}).status_code == 403
    # a subset of its own permissions is fine
    r = lead.post("/account/members", json={"email": "n3@acme.com", "password": "memberpass1",
                                            "permissions": ["campaigns.manage"]})
    assert r.status_code == 200, r.text
    n3 = r.json()["id"]
    # the owner grants n3 billing; the lead may then neither change nor remove n3
    assert owner.put(f"/account/members/{n3}/permissions",
                     json={"permissions": ["campaigns.manage", "billing.plan"]}).status_code == 200
    assert lead.put(f"/account/members/{n3}/permissions", json={"permissions": []}).status_code == 403
    assert lead.delete(f"/account/members/{n3}").status_code == 403
    # BYO keys need keys.manage (members.manage no longer opens them)
    assert lead.post("/account/keys", json={"provider": "openai", "key": "sk-x"}).status_code == 403
    assert owner.put(f"/account/members/{lead_id}/permissions",
                     json={"permissions": ["members.manage", "keys.manage"]}).status_code == 200
    lead = _login(app, "lead@acme.com")
    assert lead.post("/account/keys", json={"provider": "openai", "key": "sk-x"}).status_code == 200

    # every change is audited, without secrets
    rows = team.list_audit(aid)
    actions = [r["action"] for r in rows]
    assert actions.count("member.add") == 2 and "member.permissions" in actions
    assert all("sk-x" not in str(r) for r in rows)


def test_check_grant_rules_unit():
    owner = {"id": "o", "role": "owner"}
    lead = {"id": "l", "role": "member", "permissions": ["members.manage", "campaigns.manage"]}
    assert team.check_grant(owner, {"id": "x", "permissions": []}, ["billing.plan", "bogus"]) == ["billing.plan"]
    for perms in (["billing.plan"], ["members.manage"]):
        try:
            team.check_grant(lead, None, perms)
            raise AssertionError("should refuse")
        except team.TeamError:
            pass
    try:
        team.check_grant(lead, {"id": "l", "permissions": []}, [])
        raise AssertionError("self edit must be refused")
    except team.TeamError:
        pass
    assert team.check_grant(lead, {"id": "m", "permissions": ["campaigns.manage"]}, []) == []
