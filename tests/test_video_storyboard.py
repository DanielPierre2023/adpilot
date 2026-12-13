"""The editable storyboard step: POST /video with render=false saves the directed spot as
a document for review without reserving credits or queuing a render; the editor edits it;
POST /videos/{id}/render then bills it as a first render (motion graphics included).
The Videos extension offers the step in all five languages and builds it with textContent."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from tests.test_video_pipeline import _drain, _job, env  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "adpilot/api/static/ext/30-video.js"
CSS = ROOT / "adpilot/api/static/video-editor.css"


def _storyboard(env, **kw):
    body = {"brand": "demo", "platform": "meta", "duration": 8, "aspect": "9:16", "quality": "draft",
            "render": False, **kw}
    r = env["cust"].post("/video", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_storyboard_is_saved_without_a_render_or_a_reservation(env):
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _storyboard(env)
    assert out["status"] == "storyboard" and "job_id" not in out and "render_id" not in out
    assert out["video_doc_id"] and out["doc_version"] == 1
    assert e.available(aid) == before                              # nothing reserved
    assert out["estimate"]["credits"] > 0 and out["estimate"]["generate_seconds"] > 0
    assert out["storyboard"]["beats"] and out["doc"]["scenes"]       # the director's beats and the editable scenes
    assert "accountId" not in out["doc"]
    low = str(out).lower()
    assert "kling" not in low and "wavespeed" not in low and "adpilot_" not in low
    # listed under Videos as a storyboard, with no render behind it
    rows = env["cust"].get("/videos").json()["videos"]
    assert [r["status"] for r in rows if r["docId"] == out["video_doc_id"]] == ["storyboard"]
    d = env["cust"].get(f"/videos/{out['video_doc_id']}").json()
    assert d["meta"]["status"] == "storyboard" and d["render"] is None
    assert d["estimate"] == out["estimate"]
    assert env["cust"].get(f"/videos/{out['video_doc_id']}/render").status_code == 404
    assert env["cust"].get("/jobs?limit=5").status_code in (200, 404)


def test_edited_storyboard_renders_later_and_is_billed_then(env):
    e, aid = env["e"], env["aid"]
    out = _storyboard(env)
    doc_id, doc = out["video_doc_id"], out["doc"]
    before = e.available(aid)
    # the editor: rewrite the first beat, drop the last body scene, keep the end card
    doc["scenes"][0]["text"] = "Reviewed hook"
    doc["scenes"][0]["voiceover"] = "A line the client approved."
    if len(doc["scenes"]) > 1:
        doc["scenes"].pop()
    r = env["cust"].put(f"/videos/{doc_id}?expected_version=1", json=doc)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["doc"]["scenes"][0]["text"] == "Reviewed hook" and saved["doc"]["version"] == 2
    assert saved["estimate"]["credits"] > 0                       # still a first render to pay
    assert e.available(aid) == before                              # editing is free
    r = env["cust"].post(f"/videos/{doc_id}/render")
    assert r.status_code == 202, r.text
    j = r.json()
    assert j["credits_reserved"] == saved["estimate"]["credits"] and j["shots_to_generate"] == len(saved["doc"]["scenes"])
    assert e.available(aid) == before - j["credits_reserved"]
    _drain(env)
    assert _job(env, j["job_id"])["status"] == "succeeded"
    d = env["cust"].get(f"/videos/{doc_id}").json()
    assert d["meta"]["status"] == "ready" and d["doc"]["scenes"][0]["text"] == "Reviewed hook"
    assert d["estimate"]["credits"] == 0                           # a re-render reuses the footage


def test_motion_storyboard_first_render_bills_the_duration(env):
    e, aid = env["e"], env["aid"]
    out = _storyboard(env, quality="motion", duration=15)
    assert out["estimate"]["generate_seconds"] == 0 and out["estimate"]["credits"] > 0
    before = e.available(aid)
    r = env["cust"].post(f"/videos/{out['video_doc_id']}/render")
    assert r.status_code == 202, r.text
    assert r.json()["credits_reserved"] == out["estimate"]["credits"] > 0
    assert e.available(aid) == before - out["estimate"]["credits"]
    # once rendered, re-assembling is free again
    _drain(env)
    assert env["cust"].get(f"/videos/{out['video_doc_id']}").json()["estimate"]["credits"] == 0


def test_render_now_still_queues_in_one_step(env):
    r = env["cust"].post("/video", json={"brand": "demo", "platform": "meta", "duration": 8, "quality": "draft",
                                         "render": True})
    assert r.status_code == 202 and r.json()["job_id"] and r.json()["status"] == "queued"


def test_storyboard_needs_the_same_rights_as_a_render(env):
    r = env["other"].post("/video", json={"brand": "demo", "platform": "meta", "duration": 8, "render": False})
    assert r.status_code == 404                                    # another account's brand


# --------------------------------------------------------------------------- #
# the Videos extension
# --------------------------------------------------------------------------- #
SB_KEYS = ("vx.direct", "vx.st.storyboard", "vx.sb.ready", "vx.sb.title", "vx.sb.note", "vx.sb.cost",
           "vx.sb.costMotion", "vx.sb.hint")


@pytest.fixture(scope="module")
def tables():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    from tests.test_i18n_register import _dump

    return _dump(ROOT)


def test_storyboard_strings_exist_in_all_five_languages(tables):
    for L in ("en", "ro", "el", "fr", "de"):
        for k in SB_KEYS:
            v = str((tables.get(L, {}).get(k) or {}).get("v") or "").strip()
            assert v, (L, k)
            assert sorted(re.findall(r"\{\w+\}", v)) == sorted(re.findall(r"\{\w+\}", tables["en"][k]["v"])), (L, k)
    assert "{n}" in tables["en"]["vx.sb.cost"]["v"] and "{s}" in tables["en"]["vx.sb.cost"]["v"]


def test_video_extension_offers_the_storyboard_step_safely():
    src = JS.read_text(encoding="utf-8")
    assert "render: !!renderNow" in src                            # the form sends the choice
    assert "T('vx.direct')" in src and "T('vx.create')" in src      # review first, or render now
    assert "storyboard: 'sb'" in src                               # the list shows the state
    assert "function drawStoryboard()" in src and "T('vx.sb.note')" in src
    assert "S.meta.status === 'storyboard' ? 'vx.render' : 'vx.saveRender'" in src
    assert "S.sbTyping" in src                                     # typing keeps its focus
    assert ".innerHTML" not in src and "eval(" not in src
    css = CSS.read_text(encoding="utf-8")
    assert ".vx-tag.sb{" in css and ".vx-sb{" in css
    assert re.search(r"@media \(max-width:480px\)\{[^}]*\}[\s\S]*?\.vx-sb\{grid-template-columns:minmax\(0,1fr\)\}", css)
