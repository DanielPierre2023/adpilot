"""Platform admin console: overview KPIs, bug reports, owner-gating, page routes."""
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


def _client(monkeypatch, tmp_path):
    return TestClient(_fresh(monkeypatch, tmp_path))


# --- pages -------------------------------------------------------------- #
def test_pages_serve(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert 'id="pricing-app"' in c.get("/").text                 # landing (adpilot/landing.py)
    assert c.get("/admin").status_code == 200                      # admin console page
    assert c.get("/docs").status_code == 200                       # docs (not swagger)
    assert c.get("/help").status_code == 200                       # help center
    assert "<title>AdPilot</title>" in c.get("/app").text          # studio


def test_security_headers(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.get("/")
    csp = r.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert "strict-origin" in r.headers.get("Referrer-Policy", "")
    assert "camera=()" in r.headers.get("Permissions-Policy", "")


# --- overview + bugs (the admin API needs a signed-in platform admin) ---- #
def _admin_client(monkeypatch, tmp_path):
    from adpilot import users

    users.invalidate()
    c = _client(monkeypatch, tmp_path)
    assert c.post("/auth/signup", json={"email": "boss@x.com", "password": "password1"}).status_code == 200
    return c


def test_overview_shape(monkeypatch, tmp_path):
    c = _admin_client(monkeypatch, tmp_path)
    cust = TestClient(c.app)
    aid = cust.post("/auth/signup", json={"email": "cust@x.com", "password": "password1"}).json()["accountId"]
    assert c.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "growth"}).status_code == 200
    ov = c.get("/admin/api/overview").json()
    assert "users" in ov and "accounts" in ov and "revenue" in ov and "bugs" in ov
    # MRR comes from Stripe subscription data, never from plan labels: an admin plan
    # override ("growth" = old name of Business) is not revenue.
    assert ov["revenue"]["mrr_eur"] == 0.0 and ov["revenue"]["mrr_source"] == "stripe"
    assert ov["accounts"]["by_plan"].get("business") == 1


def test_bug_report_and_triage(monkeypatch, tmp_path):
    c = _admin_client(monkeypatch, tmp_path)
    r = c.post("/bugs", json={"title": "Export button does nothing",
                              "detail": "On Safari the download is a no-op",
                              "area": "studio", "severity": "high"})
    assert r.status_code == 200 and r.json()["ok"]
    bug_id = r.json()["id"]

    lst = c.get("/admin/api/bugs").json()
    assert lst["counts"]["open"] == 1 and lst["counts"]["by_severity"]["high"] == 1
    assert lst["bugs"][0]["title"] == "Export button does nothing"

    upd = c.post(f"/admin/api/bugs/{bug_id}", json={"status": "resolved"})
    assert upd.status_code == 200 and upd.json()["bug"]["status"] == "resolved"
    assert c.get("/admin/api/bugs").json()["counts"]["open"] == 0

    # bad status rejected, unknown id 404
    assert c.post(f"/admin/api/bugs/{bug_id}", json={"status": "nope"}).status_code == 400
    assert c.post("/admin/api/bugs/deadbeef", json={"status": "open"}).status_code == 404


def test_bug_requires_title(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/bugs", json={"detail": "no title"}).status_code == 400


# --- platform-admin-gating: an account owner cannot reach the admin API --- #
def test_admin_api_is_platform_admin_only(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin = TestClient(app)
    owner = TestClient(app)
    # first signup = PLATFORM ADMIN; second = a customer ACCOUNT OWNER
    assert admin.post("/auth/signup", json={"email": "boss@x.com", "password": "pw-aaaaaa1", "name": "Boss"}).status_code == 200
    assert owner.post("/auth/signup", json={"email": "cust@x.com", "password": "pw-bbbbbb2", "name": "Cust"}).status_code == 200

    # the account owner is blocked from the platform admin API
    assert owner.get("/admin/api/overview").status_code == 403
    assert owner.get("/admin/api/bugs").status_code == 403
    # the platform admin is allowed
    assert admin.get("/admin/api/overview").status_code == 200
    ov = admin.get("/admin/api/overview").json()
    assert ov["users"]["total"] == 2
    assert ov["users"]["platform_admins"] == 1 and ov["users"]["account_owners"] == 1

    # a signed-in account owner CAN still report a bug (that's not admin)
    assert owner.post("/bugs", json={"title": "typo on pricing"}).status_code == 200
