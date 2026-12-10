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
    assert "campaign engine" in c.get("/").text                    # landing (Machine design)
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


# --- overview + bugs (bootstrap-open: no users yet) --------------------- #
def test_overview_shape(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/account/plan", json={"plan": "growth"})               # give the workspace a paid plan
    ov = c.get("/admin/api/overview").json()
    assert "users" in ov and "accounts" in ov and "revenue" in ov and "bugs" in ov
    # growth is €49 net -> MRR reflects it
    assert ov["revenue"]["mrr_eur"] == 49.0
    assert ov["accounts"]["by_plan"].get("growth") == 1


def test_bug_report_and_triage(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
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


# --- owner-gating: a viewer cannot reach the admin API ------------------ #
def test_admin_api_is_owner_only(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    owner = TestClient(app)
    viewer = TestClient(app)
    # first signup becomes the owner; second is a viewer
    assert owner.post("/auth/signup", json={"email": "boss@x.com", "password": "pw-aaaaaa1", "name": "Boss"}).status_code == 200
    assert viewer.post("/auth/signup", json={"email": "vee@x.com", "password": "pw-bbbbbb2", "name": "Vee"}).status_code == 200

    # viewer is blocked from the admin API and from reading users
    assert viewer.get("/admin/api/overview").status_code == 403
    assert viewer.get("/admin/api/bugs").status_code == 403
    # owner is allowed
    assert owner.get("/admin/api/overview").status_code == 200
    # the overview counts both users with correct roles
    ov = owner.get("/admin/api/overview").json()
    assert ov["users"]["total"] == 2
    assert ov["users"]["by_role"]["owner"] == 1 and ov["users"]["by_role"]["viewer"] == 1

    # a signed-in viewer CAN still report a bug (that's not admin)
    assert viewer.post("/bugs", json={"title": "typo on pricing"}).status_code == 200
