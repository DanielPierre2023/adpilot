"""/skills and /media over HTTP: listing, running a job, polling, replying, files, tenant
isolation, role gates, and the direct media tool call."""
from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient


class Fake:
    def __init__(self, steps):
        self.steps = list(steps)

    def chat_json(self, system, user, max_tokens=0):
        return self.steps.pop(0)


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_SKILLS_SYNC", "1")
    monkeypatch.setenv("FAL_KEY", "fake-key")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return app


def _script(monkeypatch, steps):
    from adpilot.skills import runtime

    fake = Fake(steps)
    monkeypatch.setattr(runtime, "get_llm", lambda configs=None: fake)
    return fake


def test_list_and_detail(app):
    c = TestClient(app)
    js = c.get("/skills").json()
    assert len(js["skills"]) == 23 and js["producers"]["image_ad"] == "generating-image-ads"
    d = c.get("/skills/generating-ugc-videos").json()
    assert d["name"] == "generating-ugc-videos" and "ask" in d["body"].lower()
    assert c.get("/skills/nope").status_code == 404


def test_run_poll_reply_files(app, monkeypatch):
    c = TestClient(app)
    c.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"})
    _script(monkeypatch, [
        {"action": "tool", "tool": "workspace_list", "args": {"path": "inputs"}},
        {"action": "tool", "tool": "workspace_write", "args": {"path": "files/script.md", "content": "# Script\nHello"}},
        {"action": "ask_user", "message": "Approve the script?", "options": ["Approve"]},
        {"action": "deliver", "summary": "UGC script ready", "assets": ["files/script.md", "inputs/product.png"]},
    ])
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 32).decode()
    r = c.post("/skills/run", json={"produce": "ugc_video", "brand": "demo", "brief": "a 15s UGC ad",
                                    "inputs": {"product_url": "https://demo.example/p"},
                                    "attachments": [{"name": "../../product.png", "data": f"data:image/png;base64,{png}"}],
                                    "dry_run": True, "max_credits": 20})
    assert r.status_code == 200, r.text
    job = r.json()
    assert job["status"] == "awaiting_input" and job["skill"] == "generating-ugc-videos"
    assert job["pending_question"]["message"].startswith("Approve")
    assert "transcript" in job and all(e["role"] != "system" for e in job["transcript"])
    # the attachment was saved under a safe name and listed to the agent
    listed = [e for e in job["transcript"] if e["kind"] == "workspace_list"][0]["content"]
    assert "inputs/product.png" in listed and ".." not in listed
    jid = job["id"]
    assert c.get("/skills/jobs").json()["jobs"][0]["id"] == jid
    r = c.post(f"/skills/jobs/{jid}/reply", json={"answer": "Approve"})
    assert r.status_code == 200 and r.json()["status"] == "done"
    done = c.get(f"/skills/jobs/{jid}").json()
    assert done["result"]["summary"] == "UGC script ready"
    assert done["asset_urls"] == [f"/skills/jobs/{jid}/files/files/script.md", f"/skills/jobs/{jid}/files/inputs/product.png"]
    f = c.get(f"/skills/jobs/{jid}/files/files/script.md")
    assert f.status_code == 200 and f.text.startswith("# Script") and "markdown" in f.headers["content-type"]
    assert c.get(f"/skills/jobs/{jid}/files/inputs/product.png").headers["content-type"] == "image/png"
    for bad in ("../job.json", "job.json", "files/../job.json", "/etc/passwd", "media/none.png"):
        assert c.get(f"/skills/jobs/{jid}/files/{bad}").status_code == 404, bad
    assert c.post(f"/skills/jobs/{jid}/reply", json={"answer": "again"}).status_code == 409
    assert c.get("/skills/jobs/deadbeefdeadbeefdeadbeef").status_code == 404


def test_run_validation(app):
    c = TestClient(app)
    assert c.post("/skills/run", json={"brief": "x"}).status_code == 400
    assert c.post("/skills/run", json={"skill": "nope", "brief": "x"}).status_code == 404
    assert c.post("/skills/run", json={"skill": "writing-ad-copy", "brand": "ghost"}).status_code == 404
    assert c.post("/skills/run", json={"skill": "writing-ad-copy", "attachments": [{"name": "a", "data": "!!!"}]}).status_code == 400


def test_tenant_isolation_and_roles(app, monkeypatch):
    admin, acme, globex = TestClient(app), TestClient(app), TestClient(app)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1", "name": "Admin"}).status_code == 200
    assert acme.post("/auth/signup", json={"email": "a@acme.com", "password": "password1", "name": "Acme"}).status_code == 200
    assert globex.post("/auth/signup", json={"email": "b@globex.com", "password": "password1", "name": "Globex"}).status_code == 200
    _script(monkeypatch, [{"action": "ask_user", "message": "secret concept for acme"}])
    jid = acme.post("/skills/run", json={"skill": "writing-ad-copy", "brief": "x", "dry_run": True}).json()["id"]
    assert acme.get(f"/skills/jobs/{jid}").status_code == 200
    assert globex.get(f"/skills/jobs/{jid}").status_code == 404
    assert globex.post(f"/skills/jobs/{jid}/reply", json={"answer": "hijack"}).status_code == 404
    assert globex.post(f"/skills/jobs/{jid}/cancel").status_code == 404
    assert globex.get(f"/skills/jobs/{jid}/files/files/x.md").status_code == 404
    assert globex.get("/skills/jobs").json()["jobs"] == []
    # a member without campaigns.manage may look but not run
    assert acme.post("/account/plan", json={"plan": "growth"}).status_code == 200
    r = acme.post("/account/members", json={"email": "m@acme.com", "password": "password1", "name": "M", "permissions": []})
    assert r.status_code == 200, r.text
    member = TestClient(app)
    member.post("/auth/login", json={"email": "m@acme.com", "password": "password1"})
    assert member.get("/skills").status_code == 200
    assert member.post("/skills/run", json={"skill": "writing-ad-copy", "brief": "x"}).status_code == 403
    assert member.post("/media/tools/image_generate", json={"args": {}}).status_code == 403
    anon = TestClient(app)
    assert anon.get("/skills").status_code == 401
    assert acme.post(f"/skills/jobs/{jid}/cancel").json()["status"] == "cancelled"


def test_trial_budget_clamped(app, monkeypatch):
    c = TestClient(app)
    c.post("/account/plan", json={"plan": "trial"})
    _script(monkeypatch, [{"action": "deliver", "summary": "x", "assets": []}])
    job = c.post("/skills/run", json={"skill": "writing-ad-copy", "brief": "x", "max_credits": 500}).json()
    assert job["mode"]["max_credits"] == 3           # the trial's whole allowance, never more


def test_media_endpoints(app, monkeypatch):
    c = TestClient(app)
    st = c.get("/media/status").json()
    assert "fake-key" not in str(st) and "source" in st
    assert set(c.get("/media/models").json()) == {"image", "video", "audio", "research"}
    tools = c.get("/media/tools").json()
    assert {t["name"] for t in tools["tools"]} >= {"image_generate", "video_generate", "url_extraction"}
    r = c.post("/media/tools/image_generate", json={"args": {"requests": [{"prompt": "bottle"}]}, "dry_run": True})
    assert r.status_code == 200 and r.json()["results"][0]["_dry_run"] and r.json()["credits"] == 0
    assert c.get(f"/skills/jobs/{r.json()['job']}").json()["skill"] == "_tool"
    assert c.post("/media/tools/nope", json={"args": {}}).status_code == 404
    r = c.post("/media/tools/image_generate", json={"args": {"requests": [{"prompt": "p", "reference_images": ["/etc/passwd"]}]}})
    assert r.json()["error"] == "unsafe_reference"
    c.post("/account/plan", json={"plan": "trial"})
    assert c.post("/media/tools/video_generate", json={"args": {"requests": [{"prompt": "p"}]}}).status_code == 402
    assert c.post("/media/tools/image_generate", json={"args": {"requests": [{"prompt": "p"}] * 4}}).status_code == 402
