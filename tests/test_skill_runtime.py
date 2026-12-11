"""The skill runtime with a scripted fake LLM: action handling, approval checkpoints,
budget / trial gates, metering, sandboxing and resume."""
from __future__ import annotations

import json

import pytest

from adpilot import accounts
from adpilot.skills import jobs, runtime


class Fake:
    def __init__(self, steps):
        self.steps = list(steps)
        self.prompts = []

    def chat_json(self, system, user, max_tokens=0):
        self.prompts.append((system, user))
        if not self.steps:
            raise RuntimeError("script exhausted")
        return self.steps.pop(0)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_SKILLS_SYNC", "1")
    monkeypatch.setenv("FAL_KEY", "fake-key")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    accounts.invalidate()
    return tmp_path


def _run(steps, **kw):
    fake = Fake(steps)
    rec = jobs.create(account=kw.pop("account", "acme"), skill=kw.pop("skill", "generating-image-ads"),
                      brief=kw.pop("brief", "make an ad"), **kw)
    rec = runtime.run_job(rec["id"], router=fake)
    return rec, fake


def _kinds(rec):
    return [(e["role"], e["kind"]) for e in rec["transcript"]]


def test_tool_question_reply_deliver(env):
    rec, fake = _run([
        {"thought": "start", "action": "tool", "tool": "workspace_write",
         "args": {"path": "files/concept.md", "content": "# Concept"}},
        {"action": "read_reference", "skill": "generating-image-ads", "path": "references/ad-craft.md"},
        {"action": "ask_user", "message": "Approve the concept?", "options": ["Approve", "Change"]},
        {"action": "deliver", "summary": "Made it", "assets": ["files/concept.md", "media/nope.png"]},
    ], dry_run=True, max_credits=5)
    assert rec["status"] == "awaiting_input" and rec["step"] == 3
    assert rec["pending_question"]["options"] == ["Approve", "Change"]
    assert ("system", "reference") in _kinds(rec)
    # the prompt carries the playbook, the brand block, the tool index and the transcript
    system, user = fake.prompts[-1]
    assert "generating-image-ads" in user and "image_generate" in system and "Transcript so far" in user
    # resume with the user's answer
    rec = jobs.reply(rec["id"], "acme", "Approve")           # sync submit → get_llm() is None → fails
    rec = jobs.load(rec["id"])
    assert rec["status"] == "failed" and "no LLM" in rec["error"]
    rec["status"] = "queued"
    jobs.save(rec)
    rec = runtime.run_job(rec["id"], router=fake)
    assert rec["status"] == "done"
    assert rec["assets"] == ["files/concept.md"] and rec["result"]["missing_assets"] == ["media/nope.png"]
    assert ("user", "reply") in _kinds(rec)
    pub = jobs.public(rec)
    assert pub["asset_urls"] == [f"/skills/jobs/{rec['id']}/files/files/concept.md"]
    assert "user_id" not in pub


def test_auto_approve_and_load_skill(env):
    rec, _ = _run([
        {"action": "ask_user", "message": "ok?"},
        {"action": "load_skill", "name": "writing-ad-copy"},
        {"action": "load_skill", "name": "nope"},
        {"action": "deliver", "summary": "done", "assets": []},
    ], auto_approve=True, dry_run=True)
    assert rec["status"] == "done" and rec["auto_approvals"] == 1
    assert rec["loaded_skills"] == ["generating-image-ads", "writing-ad-copy"]
    assert ("user", "auto_reply") in _kinds(rec)


def test_dry_run_generation_is_free_and_full_playbook(env):
    rec, _ = _run([
        {"action": "tool", "tool": "image_generate", "args": {"requests": [{"prompt": "bottle"}]}},
        {"action": "tool", "tool": "video_generate", "args": {"requests": [{"prompt": "spin", "duration": 10}]}},
        {"action": "deliver", "summary": "previewed", "assets": []},
    ], dry_run=True, max_credits=0)
    assert rec["status"] == "done" and rec["credits_used"] == 0
    results = [json.loads(e["content"]) if isinstance(e["content"], str) else e["content"]
               for e in rec["transcript"] if e["kind"] in ("image_generate", "video_generate")]
    assert all(r["result"]["results"][0]["_dry_run"] for r in results)
    assert "***" in json.dumps(results)        # the vendor key is masked in previews


def test_budget_gate_blocks_before_calling(env):
    rec, _ = _run([
        {"action": "tool", "tool": "video_generate", "args": {"requests": [{"prompt": "spin", "duration": 10}]}},
        {"action": "fail", "reason": "budget"},
    ], max_credits=10)
    blocked = json.loads(rec["transcript"][0]["content"])["result"]
    assert blocked["error"] == "budget_exceeded" and "50" in blocked["hint"]
    assert rec["status"] == "failed" and rec["credits_used"] == 0


def test_trial_cannot_generate_video_but_can_preview(env):
    accounts.set_plan("trialco", "trial")
    rec, _ = _run([
        {"action": "tool", "tool": "video_generate", "args": {"requests": [{"prompt": "spin"}]}},
        {"action": "deliver", "summary": "x", "assets": []},
    ], account="trialco", max_credits=100)
    assert json.loads(rec["transcript"][0]["content"])["result"]["error"] == "video_not_allowed"
    rec, _ = _run([
        {"action": "tool", "tool": "video_generate", "args": {"requests": [{"prompt": "spin"}]}},
        {"action": "deliver", "summary": "x", "assets": []},
    ], account="trialco", max_credits=100, dry_run=True)
    assert json.loads(rec["transcript"][0]["content"])["result"]["ok"] is True


def test_metering_on_real_results(env, monkeypatch):
    from adpilot.skills import tools

    def fake_media_call(name, args, **kw):
        return {"ok": True, "count": 1, "results": [{"ok": True, "images": [{"path": "media/a.png"}, {"path": "media/b.png"}]}]}

    monkeypatch.setattr(tools.media, "call", fake_media_call)
    before = accounts.usage("acme")["used"]
    rec, _ = _run([
        {"action": "tool", "tool": "image_generate", "args": {"requests": [{"prompt": "a"}, {"prompt": "b"}]}},
        {"action": "deliver", "summary": "x", "assets": []},
    ], max_credits=10)
    assert rec["credits_used"] == 2 and accounts.usage("acme")["used"] == before + 2
    assert json.loads(rec["transcript"][0]["content"])["result"]["_credits"] == 2


def test_sandbox_and_unknown_tool(env):
    rec, _ = _run([
        {"action": "tool", "tool": "workspace_read", "args": {"path": "/etc/passwd"}},
        {"action": "tool", "tool": "workspace_write", "args": {"path": "inputs/x.txt", "content": "no"}},
        {"action": "tool", "tool": "workspace_write", "args": {"path": "files/../../x.txt", "content": "no"}},
        {"action": "tool", "tool": "fetch_file", "args": {"url": "http://127.0.0.1:1/x", "path": "files/x"}},
        {"action": "tool", "tool": "run_script", "args": {"skill": "generating-images", "script": "../../x.py"}},
        {"action": "tool", "tool": "run_script", "args": {"skill": "analyzing-own-ads", "script": "build_ledger.py",
                                                            "args": ["/etc"]}},
        {"action": "tool", "tool": "rm_rf", "args": {}},
        {"action": "deliver", "summary": "x", "assets": ["/etc/passwd", "../x"]},
    ], dry_run=True)
    results = [json.loads(e["content"])["result"] for e in rec["transcript"][:7]]
    assert all(r["ok"] is False for r in results)
    assert results[0]["hint"].startswith("path must be relative")
    assert "read-only" in results[1]["hint"]
    assert "'..'" in results[2]["hint"]
    assert results[3]["error"] == "unsafe_url"
    assert "no script" in results[4]["hint"]
    assert "relative" in results[5]["hint"]          # an absolute path arg never reaches a script
    assert results[6]["error"] == "unknown_tool"
    assert rec["status"] == "done" and rec["assets"] == []


def test_run_script_works_in_workspace(env):
    rec, _ = _run([
        {"action": "tool", "tool": "workspace_write", "args": {"path": "files/research/pull.json", "content": json.dumps(
            {"ok": True, "platform": "meta", "endpoint": "meta_ad_library", "data": {"total": 1, "results": [
                {"ad_archive_id": "123", "page_name": "Rival Co", "status": "active", "days_running": 40,
                 "creative_kind": "video", "publisher_platform": ["facebook"], "cta_text": "Shop now",
                 "title": "Half price", "body_text": "Our best offer", "media_url": "https://cdn.example/x.mp4"}]}})}},
        {"action": "tool", "tool": "run_script", "args": {"skill": "researching-competitor-ads", "script": "build_ledger.py",
                                                            "args": ["files/research", "--depth", "quick", "--out", "files/research"]}},
        {"action": "deliver", "summary": "x", "assets": ["files/research/ledger.md"]},
    ], dry_run=True)
    res = json.loads(rec["transcript"][1]["content"])["result"]
    assert res["returncode"] == 0, res
    assert rec["assets"] == ["files/research/ledger.md"]


def test_malformed_replies_then_fail(env):
    rec, _ = _run(["not json at all", {"nope": 1}, {"action": "dance"}, {"action": 5}], dry_run=True)
    assert rec["status"] == "failed" and "invalid actions" in rec["error"]


def test_step_limit_and_cancel(env):
    rec, _ = _run([{"action": "tool", "tool": "workspace_list", "args": {}}] * 10, dry_run=True, max_steps=4)
    assert rec["status"] == "failed" and "4 steps" in rec["error"]
    fake = Fake([{"action": "ask_user", "message": "?"}])
    rec = jobs.create(account="acme", skill="generating-image-ads", brief="x", dry_run=True)
    rec = runtime.run_job(rec["id"], router=fake)
    assert rec["status"] == "awaiting_input"
    assert jobs.cancel(rec["id"], "acme")["status"] == "cancelled"
    with pytest.raises(jobs.JobError):
        jobs.reply(rec["id"], "acme", "late")


def test_brand_seeds_company_folder(env, monkeypatch):
    from adpilot.models import BrandColor, BrandProfile

    brand = BrandProfile(slug="demo", name="Demo Co", url="https://demo.example", tagline="Fast",
                         products=["Widget"], colors=[BrandColor(hex="#0e7490", role="primary")])
    monkeypatch.setattr(runtime, "load_brands", lambda account_id=None: {"demo": brand})
    rec, fake = _run([
        {"action": "tool", "tool": "workspace_read", "args": {"path": "company/brand.md"}},
        {"action": "tool", "tool": "workspace_write", "args": {"path": "company/competitors.md", "content": "- Rival"}},
        {"action": "tool", "tool": "brand_profile", "args": {}},
        {"action": "deliver", "summary": "x", "assets": ["company/competitors.md"]},
    ], brand_slug="demo", dry_run=True)
    read = json.loads(rec["transcript"][0]["content"])["result"]
    assert "Demo Co" in read["content"] and "Widget" in read["content"] and "#0e7490" in read["content"]
    assert json.loads(rec["transcript"][2]["content"])["result"]["brand"]["slug"] == "demo"
    # persists for the next job of the same brand, and is not visible to another tenant
    assert (jobs.brand_dir("acme", "demo") / "competitors.md").read_text() == "- Rival"
    assert not (jobs.brand_dir("globex", "demo") / "competitors.md").exists()
    assert "Demo Co" in fake.prompts[0][1]


def test_tenant_scoping(env):
    rec, _ = _run([{"action": "deliver", "summary": "x", "assets": []}], dry_run=True)
    assert jobs.get(rec["id"], "acme")["id"] == rec["id"]
    with pytest.raises(jobs.JobNotFound):
        jobs.get(rec["id"], "globex")
    with pytest.raises(jobs.JobNotFound):
        jobs.get("../../etc", "acme")
    assert [j["id"] for j in jobs.list_jobs("acme")] == [rec["id"]]
    assert jobs.list_jobs("globex") == []
