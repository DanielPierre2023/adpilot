"""EU AI Act Art. 50(2) marking for the features added after the marking landed:

* the product photo studio (``product.shots`` job): a scene an AI engine made around
  the real product is stored ``compositeSynthetic`` in the PNG's XMP — exactly like
  ``POST /intel/product-lock`` — and every picture in the job result and in
  ``/product-studio/runs`` carries a ``provenance`` record; the brand-colour fallback
  (nothing generated) is neither marked nor claimed;
* "Animate" (``POST /videos/animate``): the image-to-video clip is stored
  ``trainedAlgorithmicMedia``, the finished MP4 ``compositeSynthetic``, and the job
  result carries the video record (it runs through the normal render pipeline);
* presenter spots (``video.presenter``): the talking-avatar MP4 is raw model output,
  stored ``trainedAlgorithmicMedia``; its record says what was generated and flags the
  spot as a deep fake (Art. 50(4) visible disclosure is the brand's caption label).

No provider is called: image engines and video providers are fakes."""
from __future__ import annotations

import pytest

from tests.test_product_studio import _run_jobs, _upload, studio  # noqa: F401  (fixture)
from tests.test_video_pipeline import FakeWaveSpeed, _drain, _job, _png, env  # noqa: F401  (fixture)


# --------------------------------------------------------------------------- #
# product photo studio
# --------------------------------------------------------------------------- #
def test_product_studio_pictures_are_marked_and_carry_a_record(studio):
    from adpilot.shield.provenance import IPTC_DST, digital_source_type

    acme = studio["acme"]
    iid = _upload(acme)
    r = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot", "lifestyle"]})
    assert r.status_code == 202, r.text
    _run_jobs()
    job = acme.get(f"/jobs/{r.json()['job_id']}").json()
    assert job["status"] == "succeeded", job
    images = job["result"]["images"]
    assert len(images) == 2
    for img in images:
        data = acme.get(img["url"]).content
        assert digital_source_type(data) == "compositeSynthetic"            # embedded in the PNG
        rec = img["provenance"]
        assert rec["ai_generated"] is True and rec["digitalSourceType"] == "compositeSynthetic"
        assert rec["digitalSourceTypeUri"] == IPTC_DST + "compositeSynthetic"
        assert rec["embedded"] == "IPTC XMP" and rec["content"] == "image" and rec["generator"] == "AdPilot"
    # the run listing carries the same record
    listed = acme.get("/product-studio/runs").json()["runs"][0]["images"]
    assert [i["provenance"]["digitalSourceType"] for i in listed] == ["compositeSynthetic"] * 2


def test_product_studio_fallback_with_nothing_generated_is_not_claimed(studio, monkeypatch):
    """No engine made a scene (the brand-colour studio gradient): the picture is neither
    marked nor claimed as AI-generated — marking is accurate, not blanket."""
    from adpilot.providers import router as R
    from adpilot.shield.provenance import digital_source_type

    def no_engine(task, prompt, w, h, **kw):
        return R.RouteResult(image=None, provider=None, usd=0.0, quality=kw.get("quality", "medium"),
                             attempts=[{"provider": "fal", "ok": False}])

    monkeypatch.setattr(R, "run", no_engine)
    acme = studio["acme"]
    iid = _upload(acme)
    r = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"]})
    assert r.status_code == 202, r.text
    _run_jobs()
    res = acme.get("/product-studio/runs").json()["runs"][0]
    img = res["images"][0]
    assert img.get("url"), res
    assert digital_source_type(acme.get(img["url"]).content) is None
    assert img["provenance"]["ai_generated"] is False and img["provenance"]["digitalSourceType"] is None
    assert "embedded" not in img["provenance"]


def test_product_runs_stored_before_the_marking_do_not_claim_an_embedded_mark():
    from adpilot.api.routes_product import _image_provenance

    old_ai = _image_provenance({"imageId": "x" * 16, "provider": "fal"}, 1765000000.0)
    assert old_ai["ai_generated"] is True and old_ai["digitalSourceType"] == "compositeSynthetic"
    assert "embedded" not in old_ai and old_ai["created"].startswith("2025-")
    old_plain = _image_provenance({"imageId": "x" * 16, "provider": None})
    assert old_plain["ai_generated"] is False


def test_lock_result_says_ai_only_when_model_pixels_are_in_the_picture():
    """Regression: the product-lock marking keyed on paid attempts, so an edit rejected
    for drift that fell back to the brand-colour gradient was still claimed as AI."""
    from adpilot.generate.product_lock import LockResult

    def lr(mode, flags):
        return LockResult(b"", mode, None, 0.0, {}, "simple_matte", flags, [{"ok": True}])

    assert lr("edit", []).ai_generated is True
    assert lr("composite", ["ai_generated_scene", "original_product_pixels"]).ai_generated is True
    assert lr("composite", ["edit_rejected", "studio_background"]).ai_generated is False


# --------------------------------------------------------------------------- #
# Animate
# --------------------------------------------------------------------------- #
def test_animated_creative_clip_and_spot_are_marked_with_a_record(env):
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    c, aid = env["cust"], env["aid"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    r = c.post("/videos/animate", json={"brand": "demo", "image_id": img_id, "duration": 6})
    assert r.status_code == 202, r.text
    out = r.json()
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    res = job["result"]
    assert digital_source_type(c.get(res["video_url"]).content) == "compositeSynthetic"
    assert res["provenance"]["ai_generated"] is True and "footage" in res["provenance"]["ai_elements"]
    assert res["provenance"]["embedded"] == "IPTC XMP"
    doc = c.get(f"/videos/{out['video_doc_id']}").json()
    clip = gallery.load_video(doc["doc"]["scenes"][0]["clip_id"])
    assert digital_source_type(clip) == "trainedAlgorithmicMedia"         # the raw generated clip
    assert doc["render"]["result"]["provenance"] == res["provenance"]     # the editor sees it too


# --------------------------------------------------------------------------- #
# presenter spots
# --------------------------------------------------------------------------- #
def _presenter(env, monkeypatch):
    from adpilot import gallery
    from adpilot.video import tts

    ws = FakeWaveSpeed()
    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    monkeypatch.setattr(tts, "synth", lambda *a, **k: b"ID3fake-mp3")
    img_id, _ = gallery.save(_png(), account_id=env["aid"])
    r = env["cust"].post("/videos/presenter", json={
        "brand": "demo", "image_id": img_id, "voice": "warm",
        "script": "Hi, I'm Mara from Demo. This is the bag I carry every single day."})
    assert r.status_code == 202, r.text
    _drain(env)
    return r.json(), img_id


def test_presenter_spot_is_marked_as_raw_ai_video_and_flagged_as_a_deep_fake(env, monkeypatch):
    from adpilot.shield.provenance import IPTC_DST, digital_source_type

    out, img_id = _presenter(env, monkeypatch)
    c = env["cust"]
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    res = job["result"]
    data = c.get(res["video_url"]).content
    assert digital_source_type(data) == "trainedAlgorithmicMedia"         # avatar model output
    rec = res["provenance"]
    assert rec["ai_generated"] is True and rec["digitalSourceType"] == "trainedAlgorithmicMedia"
    assert rec["digitalSourceTypeUri"] == IPTC_DST + "trainedAlgorithmicMedia"
    assert rec["embedded"] == "IPTC XMP" and rec["content"] == "video"
    assert rec["ai_elements"] == ["footage", "voice"]                     # the script is the customer's
    assert rec["deep_fake"] is True
    v = c.get(f"/videos/{out['video_doc_id']}").json()
    assert v["render"]["result"]["provenance"]["deep_fake"] is True and v["meta"]["mode"] == "presenter"
    # the poster is the customer's own photo: it is not re-stored or claimed
    assert res["poster_url"] == f"/gallery/{img_id}.png"


def test_presenter_marking_keeps_the_mp4_playable(env, monkeypatch, tmp_path):
    from adpilot.video.assemble import probe_duration

    out, _ = _presenter(env, monkeypatch)
    res = _job(env, out["job_id"])["result"]
    f = tmp_path / "p.mp4"
    f.write_bytes(env["cust"].get(res["video_url"]).content)
    assert probe_duration(str(f)) > 7
