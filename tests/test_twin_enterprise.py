# ruff: noqa: F811
"""Offline acceptance checks. No external generation or customer assets."""
import base64
import io

import numpy as np
import pytest
from PIL import Image

from adpilot import gallery
from adpilot.twin import motion, quality
from tests.test_twin_studio import tenv, env, _ready_twin, _script, _drain, _upload_clip  # noqa: F401


def picture(fmt="PNG", size=384):
    data = io.BytesIO()
    Image.new("RGB", (size, size), "navy").save(data, format=fmt)
    return "data:image/" + fmt.lower() + ";base64," + base64.b64encode(data.getvalue()).decode()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_import_normalization(fmt):
    from adpilot.twin.assets import normalize

    assert normalize(picture(fmt)).startswith(b"\x89PNG")
    for bad in [picture(size=50), "https://example.com/image", "data:image/png;base64,invalid"]:
        with pytest.raises(ValueError):
            normalize(bad)


def test_tenant_assets_and_voice(tenv):
    c = tenv["cust"]
    t, mid = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    url = path + "/appearance"
    c.post(path + "/voice", json={"rung": "economy"}).raise_for_status()
    before = c.get(path).json()["voice"]
    assert tenv["other"].post(url, json={"action": "remove"}).status_code == 404
    assert c.post(url, json={"action": "import", "image": picture()}).status_code == 409
    params = {"action": "import", "name": "Navy", "authorized": True, "image": picture()}
    response = c.post(url, json=params)
    assert response.status_code == 200, response.text
    look = response.json()["looks"][0]["image_id"]
    assert c.post(url, json={"action": "default", "selected": mid}).status_code == 409
    c.post(url, json={"action": "default", "selected": look}).raise_for_status()
    result = c.post(url, json={"action": "remove"}).json()
    assert result["default_look_id"] == look and result["voice"] == before
    assert not result["portrait"]["image_id"] and not gallery.load_image(mid)
    assert gallery.load_image(look)
    assert c.post(path + "/looks", json={"prompt": "new office"}).status_code == 409
    s = _script(c, t)
    assert all(sc["look_id"] == look for sc in s["scenes"])
    portrait_only = _script(c, t, scenes=[{"text": "Missing portrait", "look_id": None}])
    assert c.post("/twins/scripts/" + portrait_only["id"] + "/render").status_code == 409
    result = c.post(url, json=dict(params, action="replace")).json()
    assert result["portrait"]["image_id"] != mid and result["voice"] == before
    c.delete(path + "/looks/" + look).raise_for_status()
    assert not c.get(path).json()["default_look_id"]


def test_shared_and_storage_failure(tenv, monkeypatch):
    c = tenv["cust"]
    t, mid = _ready_twin(tenv)
    url = "/twins/" + t["id"] + "/appearance"
    with monkeypatch.context() as m:
        m.setattr(gallery, "delete_local", lambda _: False)
        assert c.post(url, json={"action": "remove"}).status_code == 409
    c.post("/twins", json={"name": "Second", "portrait_image_id": mid}).raise_for_status()
    assert c.post(url, json={"action": "remove"}).status_code == 409
    assert gallery.load_image(mid)


def test_reject_stale_and_refund_quality_failure(tenv, monkeypatch):
    c, aid, e = tenv["cust"], tenv["aid"], tenv["e"]
    t, _ = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    c.post(path + "/voice", json={"rung": "economy"}).raise_for_status()
    s = _script(c, t, scenes=[{"text": "Short preview"}])
    url = "/twins/scripts/" + s["id"]
    initial = e.available(aid)
    assert c.post(url + "/render?review=stale").status_code == 409
    assert e.available(aid) == initial
    def reject(*args):
        raise quality.Rejected("timing")
    monkeypatch.setattr(quality, "check_scene", reject)
    c.post(url + "/render?review=" + s["review"]).raise_for_status()
    assert c.post(path + "/appearance", json={"action": "remove"}).status_code == 409
    _drain(tenv)
    result = c.get(url).json()
    assert result["status"] == "failed" and result["error"] == "timing" and not result["outputs"]
    assert e.available(aid) == initial
    assert c.get("/twins/ops/quality").json()["failed"] == 1
    assert tenv["other"].get("/twins/ops/quality").json()["failed"] == 0


def test_soundtrack_and_visual_boundaries(monkeypatch):
    signal = np.random.default_rng(42).uniform(10, 500, 300)
    assert quality.offset(signal, np.r_[np.zeros(6), signal]) == 120
    assert quality.offset(signal, signal[7:]) == -140
    assert quality.offset(signal, np.zeros(300)) is None
    monkeypatch.setenv("ADPILOT_TWIN_ANALYZER", "fixture")
    monkeypatch.setattr(quality, "probe_duration", lambda _: 9)
    monkeypatch.setattr(quality, "visual", lambda *args: 120)
    assert quality.check_scene(" v", "a", 8, True) == (.12, "visual")
    with pytest.raises(quality.Rejected):
        quality.check_scene("v", "a", 10, True)
    monkeypatch.setattr(quality, "visual", lambda *args: -460)
    with pytest.raises(quality.Rejected):
        quality.check_scene("v", "a", 8, True)


def test_motion_adapter(tenv, monkeypatch):
    t, _ = _ready_twin(tenv)
    c = tenv["cust"]
    url = "/twins/" + t["id"] + "/appearance"
    monkeypatch.delenv("ADPILOT_TWIN_MOTION", raising=False)
    params = {"action": "motion", "authorized": True, "video_id": _upload_clip(c)}
    assert c.post(url, json=params).status_code == 409
    monkeypatch.setenv("ADPILOT_TWIN_MOTION", "1")
    assert c.post(url, json=dict(params, video_id=_upload_clip(tenv["other"]))).status_code == 409
    response = c.post(url, json=params)
    assert response.status_code == 200, response.text
    assert response.json()["looks"][0]["motion"]
    from adpilot import twin
    rec = twin.get(tenv["aid"], t["id"])
    mid = motion.source(rec, {"lookId": rec["looks"][0]["imageId"]})
    motion.submit(twin._provider(), tenv["aid"], mid, b"fake", "house-ws-key")
    req = tenv["ws"].calls[-1]
    assert req["url"].endswith("/sync/lipsync-2-pro") and req["body"]["sync_mode"] == "loop"


def test_real_decode_frozen_and_recheck(tmp_path, monkeypatch):
    import subprocess
    from tests.test_twin_studio import _mp3, _clip

    audio, video = tmp_path / "master.mp3", tmp_path / "clip.mp4"
    audio.write_bytes(_mp3())
    subprocess.run([quality.ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=navy:s=256x256:d=3",
                    "-c:v", "libx264", str(video)], check=True)
    with pytest.raises(quality.Rejected, match="froze"):
        quality.verify_motion(str(video), str(audio), 3, 0)
    video.write_bytes(_clip())
    monkeypatch.setenv("ADPILOT_TWIN_ANALYZER", "fixture")
    offsets = iter([150, 100])
    monkeypatch.setattr(quality, "visual", lambda *args: next(offsets))
    with pytest.raises(quality.Rejected, match="did not pass"):
        quality.prepare_scene(str(video), str(audio), 6, True)
    assert next(offsets, None) is None


def test_strict_check_fails_before_billing(tenv, monkeypatch):
    c = tenv["cust"]
    t, _ = _ready_twin(tenv)
    c.post("/twins/" + t["id"] + "/voice", json={"rung": "economy"}).raise_for_status()
    draft = _script(c, t)
    monkeypatch.setenv("ADPILOT_TWIN_REQUIRE_VISUAL", "1")
    monkeypatch.delenv("ADPILOT_TWIN_ANALYZER", raising=False)
    initial = tenv["e"].available(tenv["aid"])
    result = c.post("/twins/scripts/" + draft["id"] + "/render")
    assert result.status_code == 409 and "verification unavailable" in result.text
    assert tenv["e"].available(tenv["aid"]) == initial


def test_mutation_guard_is_tenant_local(tenv):
    from adpilot.api.routes_twin import _mutation_guard

    t, _ = _ready_twin(tenv)
    url = "/twins/" + t["id"] + "/appearance"
    guard = _mutation_guard(None, tenv["aid"])
    next(guard)
    try:
        assert tenv["cust"].post(url, json={"action": "remove"}).status_code == 409
        assert tenv["other"].post(url, json={"action": "remove"}).status_code == 404
    finally:
        guard.close()
    tenv["cust"].post(url, json={"action": "remove"}).raise_for_status()


def test_mouth_alignment_rejects_bad_tracks():
    from scripts.twin_visual import measure
    signal = np.random.default_rng(42).uniform(3, 8, 200)
    audio = np.expm1(signal)
    mouth = signal * .04
    for frames in (-4, 0, 5):
        reading = measure(audio, np.roll(mouth, frames))
        assert reading["offset_ms"] == frames*40 and reading["confidence"] >= .9
    for invalid in [np.zeros(200), [np.nan]*200, mouth[:50]]:
        assert measure(audio, invalid)["artifacts"]
    drift = np.r_[mouth[:100], np.roll(mouth, 6)[100:]]
    reading = measure(audio, drift)
    assert reading["drift_ms"] > 40 or reading["confidence"] < .9


def test_reviewed_preview_keeps_source_and_rejects_replay(tenv, monkeypatch):
    from adpilot import twin
    t, _ = _ready_twin(tenv)
    c, e, aid = tenv["cust"], tenv["e"], tenv["aid"]
    c.post("/twins/"+t["id"]+"/voice", json={"rung":"economy"}).raise_for_status()
    original = _script(c, t, language="ro", scenes=[{"text": "Bună ziua. "*20, "broll":"some cutaway"}])
    url = "/twins/scripts/"+original["id"]
    request = url + "/preview?review=" + original["review"]
    initial = e.available(aid)
    assert tenv["other"].post(request).status_code == 404
    assert c.post(url + "/preview?review=stale").status_code == 409
    draft = c.post(request).json()
    assert draft["source_script_id"] == original["id"] and draft["language"] == "ro"
    assert len(draft["scenes"][0]["text"].split()) == 18 and not draft["scenes"][0]["broll"]
    assert c.get(url).json()["scenes"] == original["scenes"] and e.available(aid) == initial
    attempts = []
    def lost(*args, **kwargs):
        attempts.append(1)
        raise TimeoutError
    monkeypatch.setattr(twin, "submit_speech", lost)
    path = "/twins/scripts/"+draft["id"]
    reviewed = path + "/render?review=" + draft["review"]
    c.post(reviewed).raise_for_status()
    _drain(tenv)
    assert c.get(path).json()["status"] == "failed"
    assert c.post(reviewed).status_code == 409
    assert attempts == [1] and e.available(aid) == initial


def test_early_mouth_is_delayed_and_rechecked(monkeypatch, tmp_path):
    from tests.test_twin_studio import _mp3, _clip
    audio, video = tmp_path / "master.mp3", tmp_path / "clip.mp4"
    audio.write_bytes(_mp3())
    video.write_bytes(_clip())
    monkeypatch.setenv("ADPILOT_TWIN_ANALYZER", "fixture")
    offsets = iter([-160, 0])
    monkeypatch.setattr(quality, "visual", lambda *args: next(offsets))
    assert quality.prepare_scene(str(video), str(audio), 6, True) == (-.16, "visual")
    assert abs(quality.probe_duration(str(video)+".aligned.mp4") - 6) < .1


def test_private_live_probe_limit_and_single_submission(tmp_path, monkeypatch):
    import subprocess
    from types import SimpleNamespace
    from scripts import twin_live_check as probe, twin_visual
    from tests.test_twin_studio import _clip, _mp3

    sha = "1" * 40
    env = dict(GITHUB_REPOSITORY="DanielPierre2023/adpilot", GITHUB_SHA=sha, GITHUB_RUN_ID="21",
               GITHUB_RUN_ATTEMPT="2", GITHUB_REF="refs/heads/feature/enterprise-twin-studio-v2",
               APPROVED_TEST=sha+":21:2", STAGING_SHA="qa-"+sha, QA_VIDEO="https://invalid.example/input",
               STAGING_WAVESPEED_API_KEY="fixture")
    assert probe.authorized(env)
    for k in env:
        assert not probe.authorized({**env, k:""})
    assert not probe.authorized({**env, "GITHUB_RUN_ATTEMPT":"3"})
    for k, v in env.items():
        monkeypatch.setenv(k,v)
    video, audio, source = tmp_path/"v.mp4", tmp_path/"a.mp3", tmp_path/"fixture.mp4"
    video.write_bytes(_clip())
    audio.write_bytes(_mp3())
    subprocess.run([probe.ffmpeg_exe(), "-v","error","-i",str(video),"-i",str(audio),
                    "-c","copy",str(source)],check=True)
    calls = []
    def submit(provider, movie, speech, key):
        calls.append((len(movie), len(speech)))
        return "test"
    monkeypatch.setattr(motion,"submit_bytes",submit)
    monkeypatch.setattr(probe, "fetch_media", lambda *args,**kwargs: source.read_bytes())
    monkeypatch.setattr(probe.WaveSpeedProvider, "poll",lambda *args: SimpleNamespace(state="done",url="fixture"))
    monkeypatch.setattr(twin_visual, "analyze",lambda *args: dict(artifacts=False,confidence=1.,offset_ms=120,drift_ms=0))
    with pytest.raises(ValueError,match="Visual review"):
        probe.run(tmp_path)
    assert len(calls) == 1 and motion.cost(5.85) == .63


def test_romanian_legacy_diacritics_preserve_script():
    from adpilot.twin.scripts import spoken_text
    original = "Ştiu că mâine, în Ţară, vorbiţi şi despre oraş."
    scene = {"text": original}
    assert spoken_text({"language":"ro-RO"}, scene) == "Știu că mâine, în Țară, vorbiți și despre oraș."
    assert scene["text"] == spoken_text({"language":"en"}, scene) == original


def test_romanian_scene_boundaries_and_local_drift(monkeypatch):
    speech = np.random.default_rng(42).uniform(50, 2000, 900)
    monkeypatch.setattr(quality, "_levels", lambda _: speech)
    export = np.r_[np.zeros(125), speech]
    quality.verify_narration(export, "master", 2.5, 18)
    shifted = export.copy()
    shifted[-300:] = np.roll(shifted[-300:], 5)
    with pytest.raises(quality.Rejected, match="shifted"):
        quality.verify_narration(shifted, "master", 2.5, 18)
    with pytest.raises(quality.Rejected, match="Missing"):
        quality.verify_narration(np.zeros_like(export), "master", 2.5, 18)
