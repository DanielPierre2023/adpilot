"""Twin Studio: a person's own face and voice, with recorded consent, on the model ladder.

Flow under test: portrait + name -> consent sentence with a code -> consent clip -> the
``twin.verify`` job (audio extracted, transcribed on the house speech-to-text, the code
must be heard) -> looks (``image/look``) -> voice (economy instant / premium clone job)
-> script studio: estimate, reserve by kind (avatar blocks, speech per 1k chars, B-roll),
``twin.render`` scene by scene with per-scene reuse, assembled per aspect, settled once
-> dubbing (transcreated scenes rendered with the same voice).

All provider HTTP is mocked (video_router._http / _http_bytes, fetch, stt): no real API."""
from __future__ import annotations

import os
import subprocess
from contextlib import contextmanager

import pytest

from tests.test_video_pipeline import FakeWaveSpeed, _clip, _drain, _job, _png, env  # noqa: F401

SCENE1 = "Hi, I'm Dana from Demo. This bag goes everywhere with me, and after two years it still looks new."
SCENE2 = "Here it is on the trail, in the office and at the airport. Light, tough and made to last."
VENDOR = ("wavespeed", "heygen", "minimax", "infinitetalk", "omni", "elevenlabs", "openai", "scribe")
_MP3: dict = {}


def _mp3() -> bytes:
    if "b" not in _MP3:
        from adpilot.video.assemble import ffmpeg_exe

        out = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"adpilot-test-tone-{os.getpid()}.mp3")
        subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=8",
                        "-c:a", "libmp3lame", "-b:a", "64k", out], check=True, timeout=120)
        with open(out, "rb") as f:
            _MP3["b"] = f.read()
        os.unlink(out)
    return _MP3["b"]


def _no_vendor(text: str) -> None:
    low = text.lower()
    for w in VENDOR:
        assert w not in low, w


class TwinWaveSpeed(FakeWaveSpeed):
    """Every submit answers with its own prediction id; polls complete at once."""

    def __init__(self):
        super().__init__()
        self.n = 0
        self.models: dict = {}

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert url.startswith("https://api.wavespeed.ai/api/v3/"), url
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        if method == "POST":
            self.n += 1
            self.models[f"pred_twin_{self.n:04d}"] = url
            return 200, {"code": 200, "data": {"id": f"pred_twin_{self.n:04d}", "status": "created"}}
        pid = url.rsplit("/", 2)[-2]
        kind = "audio" if "voice" in self.models.get(pid, "") else "video"
        return 200, {"code": 200, "data": {"status": "completed", "outputs": [f"https://cdn.wavespeed.example/{pid}.{kind}"]}}


@pytest.fixture
def tenv(env, monkeypatch):
    """The env plus a configured twin engine: house aggregator key, speech-to-text, a
    fetch that returns a clip for video urls and a tone for audio urls, and a consent
    check that extracts audio and hears the code (patchable per test)."""
    from adpilot import twin as tw
    from adpilot.twin import stt

    ws = TwinWaveSpeed()
    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    monkeypatch.setenv("ADPILOT_RATE_TWIN_PER_MIN", "1000")
    monkeypatch.setenv("ADPILOT_RATE_UPLOAD_VIDEO_PER_MIN", "1000")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)

    def fake_fetch(url, **kw):
        env["fetched"].append(url)
        return _mp3() if url.endswith(".audio") else _clip()

    monkeypatch.setattr("adpilot.video.fetch.fetch_media", fake_fetch)
    monkeypatch.setattr(tw, "_extract_audio", lambda clip: b"ID3consent-audio")
    monkeypatch.setattr(tw, "_seconds_of", lambda data, suffix: 20.0 if suffix == ".mp4" and data == _clip() else 8.0)
    heard = {"text": "I am Dana. I allow this account to make videos with my face and my voice. My code is {code}."}
    monkeypatch.setattr(stt, "transcribe", lambda audio, language="en", **k: heard["text"])
    env.update(ws=ws, heard=heard, tw=tw)
    return env


def _set_plan(env, plan):
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    admin = TestClient(app)
    assert admin.post("/auth/login", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    assert admin.post(f"/admin/api/accounts/{env['aid']}/plan", json={"plan": plan}).status_code == 200


def _upload_clip(c):
    r = c.post("/media/upload-video", content=_clip(), headers={"content-type": "video/mp4"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _make_twin(tenv, name="Dana", language="en"):
    from adpilot import gallery

    c, aid = tenv["cust"], tenv["aid"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    r = c.post("/twins", json={"name": name, "portrait_image_id": img_id, "language": language})
    assert r.status_code == 201, r.text
    return r.json(), img_id


def _ready_twin(tenv, **kw):
    """A twin through the consent check (the fake transcript carries its code)."""
    t, img_id = _make_twin(tenv, **kw)
    c = tenv["cust"]
    tenv["heard"]["text"] = tenv["heard"]["text"].replace("{code}", " ".join(t["consent"]["code"]))
    r = c.post(f"/twins/{t['id']}/consent", json={"video_id": _upload_clip(c)})
    assert r.status_code == 202, r.text
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "succeeded"
    t = c.get(f"/twins/{t['id']}").json()
    assert t["status"] == "ready"
    return t, img_id


# --------------------------------------------------------------------------- #
# consent
# --------------------------------------------------------------------------- #
def test_code_heard_accepts_digits_and_number_words_in_five_languages():
    from adpilot.twin import code_heard

    assert code_heard("my code is 4 7 2 9, thanks", "4729")
    assert code_heard("my code is four seven two nine", "4729")
    assert code_heard("codul meu este patru șapte doi nouă", "4729")
    assert code_heard("ο κωδικός μου είναι τέσσερα επτά δύο εννέα", "4729")
    assert code_heard("mon code est quatre sept deux neuf", "4729")
    assert code_heard("mein Code ist vier sieben zwei neun", "4729")
    assert code_heard("4729", "4729") and code_heard("the number 14729 appears", "4729")
    assert not code_heard("my code is 4 7 9 2", "4729")          # order matters
    assert not code_heard("", "4729") and not code_heard("4729", "")


def test_twin_needs_consent_and_the_spoken_code_before_it_is_ready(tenv, monkeypatch):
    from adpilot import gallery

    c, aid, e = tenv["cust"], tenv["aid"], tenv["e"]
    other_img, _ = gallery.save(_png(), account_id=tenv["oid"])
    cat = c.get("/twins").json()
    assert cat["available"] is True and cat["limit"] == 3 and cat["credits"]["look"] == 3
    assert cat["credits"]["avatar_per_block"] == {"economy": 4, "standard": 11, "premium": 25}
    assert cat["credits"]["clone"] == {"economy": 3, "premium": 30} and cat["consent"]["min_seconds"] == 10
    _no_vendor(c.get("/twins").text)
    # another account's portrait is unknown; the twin is consent-pending with its sentence
    r = c.post("/twins", json={"name": "Dana", "portrait_image_id": other_img})
    assert r.status_code == 404
    t, img_id = _make_twin(tenv)
    assert t["status"] == "consent_pending" and t["likeness"] == "pending" and t["portrait"]["image_id"] == img_id
    code = t["consent"]["code"]
    assert len(code) == 4 and code.isdigit() and " ".join(code) in t["consent"]["sentence"]
    assert "Dana" in t["consent"]["sentence"] and "AdPilot" in t["consent"]["sentence"]
    assert "transcript" not in r.text and "audioId" not in c.get(f"/twins/{t['id']}").text
    # renaming before consent rewrites the sentence
    assert "Dan" in c.patch(f"/twins/{t['id']}", json={"name": "Dan"}).json()["consent"]["sentence"]
    assert tenv["other"].get(f"/twins/{t['id']}").status_code == 404
    assert tenv["other"].patch(f"/twins/{t['id']}", json={"name": "x"}).status_code == 404
    # the clip must be the account's own upload
    assert c.post(f"/twins/{t['id']}/consent", json={"video_id": "vid_nope_000000000"}).status_code == 404
    # a transcript without the code fails the check (and nothing is charged)
    before = e.available(aid)
    r = c.post(f"/twins/{t['id']}/consent", json={"video_id": _upload_clip(c)})
    assert r.status_code == 202 and r.json()["twin"]["status"] == "checking"
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "failed"
    t2 = c.get(f"/twins/{t['id']}").json()
    assert t2["status"] == "consent_failed" and "code" in t2["consent"]["error"].lower()
    assert t2["consent"]["checks"]["code_heard"] is False and t2["consent"]["checks"]["face_match"] == "not_checked"
    # a clip outside the bounds is refused
    monkeypatch.setattr(tenv["tw"], "_seconds_of", lambda data, suffix: 4.0)
    r = c.post(f"/twins/{t['id']}/consent", json={"video_id": _upload_clip(c)})
    _drain(tenv)
    assert "10 to 120" in c.get(f"/twins/{t['id']}").json()["consent"]["error"]
    monkeypatch.setattr(tenv["tw"], "_seconds_of", lambda data, suffix: 20.0)
    # the code heard -> ready, consent recorded with the clip, the time and the checks
    tenv["heard"]["text"] = f"I am Dan, I allow this account to use my face and my voice, my code is {' '.join(code)}."
    vid = _upload_clip(c)
    r = c.post(f"/twins/{t['id']}/consent", json={"video_id": vid})
    assert r.status_code == 202
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "succeeded"
    t3 = c.get(f"/twins/{t['id']}").json()
    assert t3["status"] == "ready" and t3["likeness"] == "consented" and t3["consent"]["clip_video_id"] == vid
    assert t3["consent"]["verified_at"] and t3["consent"]["checks"]["code_heard"] is True
    assert t3["consent"]["clip_seconds"] == 20.0 and t3["voice"]["status"] == "none"
    assert e.available(aid) == before                                   # consent is free
    _no_vendor(c.get(f"/twins/{t['id']}").text)
    # the plan keeps up to three twins per account
    _make_twin(tenv, "B"), _make_twin(tenv, "C")
    r = c.post("/twins", json={"name": "D", "portrait_image_id": img_id})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "twin_limit"
    assert len(c.get("/twins").json()["twins"]) == 3
    # delete on request: the twin is gone from the list and the reference recording with it
    assert c.delete(f"/twins/{t['id']}").json()["deleted"] is True
    assert c.get(f"/twins/{t['id']}").status_code == 404
    assert c.post("/twins", json={"name": "D", "portrait_image_id": img_id}).status_code == 201


def test_twin_studio_is_closed_without_the_house_engines(env, monkeypatch):
    from adpilot import gallery

    c = env["cust"]
    assert c.get("/twins").json()["available"] is False
    img_id, _ = gallery.save(_png(), account_id=env["aid"])
    r = c.post("/twins", json={"name": "Dana", "portrait_image_id": img_id})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "twin_unavailable"
    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-key")               # speech-to-text without the engine
    assert c.get("/twins").json()["available"] is False
    monkeypatch.delenv("ELEVENLABS_API_KEY")
    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")           # the one key: engine + its speech-to-text
    assert c.get("/twins").json()["available"] is True


def test_free_plan_has_no_twins(tenv):
    from adpilot import entitlements as ent, gallery

    c, aid = tenv["cust"], tenv["aid"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    _set_plan(tenv, "free")
    assert ent.plan(ent.plan_of(aid))["features"]["twins"] == 0
    r = c.post("/twins", json={"name": "Dana", "portrait_image_id": img_id})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "not_in_plan"


# --------------------------------------------------------------------------- #
# looks + voice
# --------------------------------------------------------------------------- #
def test_looks_are_identity_kept_edits_billed_as_image_look(tenv):
    c, aid, e, ws = tenv["cust"], tenv["aid"], tenv["e"], tenv["ws"]
    t, img_id = _ready_twin(tenv)
    before = e.available(aid)
    r = c.post(f"/twins/{t['id']}/looks", json={"prompt": "navy blazer in a bright office"})
    assert r.status_code == 202 and r.json()["credits_reserved"] == 3
    assert e.available(aid) == before - 3
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "succeeded"
    t2 = c.get(f"/twins/{t['id']}").json()
    assert len(t2["looks"]) == 1 and t2["looks"][0]["status"] == "ready" and t2["looks"][0]["url"].startswith("/gallery/")
    assert t2["looks"][0]["image_id"] != img_id and t2["looks"][0]["prompt"] == "navy blazer in a bright office"
    assert e.available(aid) == before - 3
    sub = [x for x in ws.calls if x["method"] == "POST"][-1]
    assert sub["url"].endswith("/edit") and "Keep the same person" in sub["body"]["prompt"]
    assert "navy blazer" in sub["body"]["prompt"] and sub["body"]["aspect_ratio"] == "9:16"
    assert c.get(t2["looks"][0]["url"]).status_code == 200
    assert tenv["other"].get(t2["looks"][0]["url"]).status_code == 404
    # delete a look; an unknown one is 404; a twin that is not ready cannot be dressed
    assert c.delete(f"/twins/{t['id']}/looks/{t2['looks'][0]['image_id']}").json()["deleted"] is True
    assert c.get(f"/twins/{t['id']}").json()["looks"] == []
    assert c.delete(f"/twins/{t['id']}/looks/img_nope_000000000000").status_code == 404
    pending, _ = _make_twin(tenv, "Pending")
    assert c.post(f"/twins/{pending['id']}/looks", json={"prompt": "a red coat"}).status_code == 409


def test_voice_economy_is_instant_and_premium_is_a_one_time_clone(tenv, monkeypatch):
    monkeypatch.setattr(tenv["tw"], "_audible_seconds", lambda audio: 18)
    c, aid, e, ws = tenv["cust"], tenv["aid"], tenv["e"], tenv["ws"]
    t, _ = _ready_twin(tenv)
    before = e.available(aid)
    assert c.post(f"/twins/{t['id']}/voice", json={"rung": "studio"}).status_code == 422
    r = c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    assert r.status_code == 200 and r.json() == {"status": "ready", "rung": "economy", "credits_reserved": 3}
    assert e.available(aid) == before - 3
    assert c.get(f"/twins/{t['id']}").json()["voice"] == {"status": "ready", "rung": "economy", "error": None}
    assert c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"}).json()["credits_reserved"] == 0   # idempotent
    # premium: a one-time clone on the premium rung, voice id never shown
    r = c.post(f"/twins/{t['id']}/voice", json={"rung": "premium"})
    assert r.status_code == 202 and r.json()["credits_reserved"] == 30 and r.json()["status"] == "cloning"
    assert e.available(aid) == before - 3 - 30
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "succeeded"
    v = c.get(f"/twins/{t['id']}").json()["voice"]
    assert v["status"] == "ready" and v["rung"] == "premium" and "voiceId" not in c.get(f"/twins/{t['id']}").text
    sub = [x for x in ws.calls if x["method"] == "POST"][-1]
    assert sub["url"].endswith("/minimax/voice-clone") and sub["body"]["custom_voice_id"].startswith("ap")
    assert sub["body"]["audio"].startswith("https://") and sub["body"]["language_boost"] == "English"
    assert [u["mime"] for u in ws.ups][-1] == "audio/mpeg"
    assert e.available(aid) == before - 33
    _no_vendor(c.get(f"/twins/{t['id']}").text)
    # forgetting the voice
    assert c.delete(f"/twins/{t['id']}/voice").json()["deleted"] is True
    assert c.get(f"/twins/{t['id']}").json()["voice"]["status"] == "none"


def test_premium_voice_needs_the_premium_presenter_feature(tenv):
    c = tenv["cust"]
    t, _ = _ready_twin(tenv)
    _set_plan(tenv, "creator")
    r = c.post(f"/twins/{t['id']}/voice", json={"rung": "premium"})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "not_in_plan"
    assert c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"}).status_code == 200


# --------------------------------------------------------------------------- #
# scripts
# --------------------------------------------------------------------------- #
def _script(c, t, **kw):
    body = {"twin_id": t["id"], "title": "Everyday bag", "scenes": [{"text": SCENE1}, {"text": SCENE2, "broll": "a hiking trail at dawn"}],
            "aspects": ["9:16", "16:9"], "rung": "economy", "caption_style": "highlight", **kw}
    r = c.post("/twins/scripts", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_script_estimate_render_reuse_and_settlement(tenv):
    from adpilot.twin import scripts as ts

    c, aid, e, ws = tenv["cust"], tenv["aid"], tenv["e"], tenv["ws"]
    t, img_id = _ready_twin(tenv)
    assert ts.scene_seconds(SCENE1) == 8 and ts.scene_seconds(SCENE2) == 8 and ts.scene_seconds("Hi.") == 3
    s = _script(c, t)
    est = s["estimate"]
    # scene 1: 8 s -> one economy block (4) + speech (1); scene 2: 8 s -> 4 + 1 + B-roll (10)
    assert est["credits"] == 20 and est["seconds"] == 16 and [x["credits"] for x in est["scenes"]] == [5, 15]
    assert est["rung"] == "economy" and est["voice"] == "economy" and est["per_block"] == 4
    assert s["status"] == "draft" and s["aspects"] == ["9:16", "16:9"] and s["caption_style"] == "highlight"
    assert len(s["scenes"]) == 2 and s["scenes"][1]["broll"] == "a hiking trail at dawn"
    assert tenv["other"].get(f"/twins/scripts/{s['id']}").status_code == 404
    # no voice yet -> 409; then the economy voice
    assert c.post(f"/twins/scripts/{s['id']}/render").status_code == 409
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    before = e.available(aid)
    r = c.post(f"/twins/scripts/{s['id']}/render")
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits_reserved"] == 20 and out["status_url"] == f"/jobs/{out['job_id']}"
    assert e.available(aid) == before - 20
    assert c.get(f"/twins/scripts/{s['id']}").json()["status"] == "rendering"
    assert c.patch(f"/twins/scripts/{s['id']}", json={"title": "x"}).status_code == 409   # locked while rendering
    _drain(tenv, max_ticks=80)
    job = _job(tenv, out["job_id"])
    assert job["status"] == "succeeded", job
    s2 = c.get(f"/twins/scripts/{s['id']}").json()
    assert s2["status"] == "ready" and set(s2["outputs"]) == {"9:16", "16:9"}
    for aspect, o in s2["outputs"].items():
        assert o["url"].startswith("/video/file/") and o["duration"] > 10 and o["provenance"]["deep_fake"] is True
        assert c.get(o["url"]).status_code == 200 and tenv["other"].get(o["url"]).status_code == 404
    assert s2["outputs"]["9:16"]["width"] == 1080 and s2["outputs"]["16:9"]["width"] == 1920
    assert all(sc["rendered"] and sc["current"] for sc in s2["scenes"])
    # billed: 2 avatar blocks (8), 2 speech units (2), one B-roll (10) = 20
    assert s2["credits_used"] == 20 and e.available(aid) == before - 20
    posts = [x for x in ws.calls if x["method"] == "POST"]
    speech = [x for x in posts if x["url"].endswith("/heygen/voice/turbo")]
    avatar = [x for x in posts if x["url"].endswith("/wavespeed-ai/infinitetalk-fast")]
    assert len(speech) == 2 and len(avatar) == 2 and len(posts) == 5          # + one B-roll
    assert speech[0]["body"]["text"] == SCENE1 and speech[0]["body"]["reference_audio"].startswith("https://")
    assert speech[0]["body"]["language"] == "en" and "voice_id" not in speech[0]["body"]
    assert avatar[0]["body"]["image"].startswith("https://") and avatar[0]["body"]["audio"].startswith("https://")
    _no_vendor(c.get(f"/twins/scripts/{s['id']}").text)
    _no_vendor(c.get("/twins/scripts").text)
    # nothing changed -> no re-render; an edited scene re-renders only itself
    assert c.post(f"/twins/scripts/{s['id']}/render").status_code == 409
    sc = s2["scenes"]
    r = c.patch(f"/twins/scripts/{s['id']}", json={"scenes": [{"id": sc[0]["id"], "text": SCENE1},
                                                              {"id": sc[1]["id"], "text": SCENE2 + " Order yours today."}]})
    assert r.status_code == 200
    s3 = r.json()
    assert s3["scenes"][0]["current"] is True and s3["scenes"][1]["current"] is False
    assert s3["estimate"]["credits"] == 5 and [x["reused"] for x in s3["estimate"]["scenes"]] == [True, False]
    ws.calls.clear()
    r = c.post(f"/twins/scripts/{s['id']}/render")
    assert r.status_code == 202 and r.json()["credits_reserved"] == 5
    _drain(tenv, max_ticks=80)
    assert _job(tenv, r.json()["job_id"])["status"] == "succeeded"
    s4 = c.get(f"/twins/scripts/{s['id']}").json()
    assert s4["status"] == "ready" and s4["credits_used"] == 5 and e.available(aid) == before - 25
    assert len([x for x in ws.calls if x["method"] == "POST"]) == 2        # speech + footage for scene 2 only
    assert all(sc["current"] for sc in s4["scenes"])
    # listing, and deleting the script keeps the clips in the gallery
    assert s["id"] in {x["id"] for x in c.get(f"/twins/scripts?twin_id={t['id']}").json()["scripts"]}
    assert c.delete(f"/twins/scripts/{s['id']}").json()["deleted"] is True
    assert c.get(f"/twins/scripts/{s['id']}").status_code == 404
    assert c.get(s4["outputs"]["9:16"]["url"]).status_code == 200


def test_render_failure_releases_every_reservation(tenv, monkeypatch):
    c, aid, e, ws = tenv["cust"], tenv["aid"], tenv["e"], tenv["ws"]
    t, _ = _ready_twin(tenv)
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    s = _script(c, t)
    before = e.available(aid)

    def failing(method, url, *, headers, json_body=None, timeout=60):
        ws.calls.append({"method": method, "url": url, "body": json_body})
        if method == "POST":
            return 200, {"code": 200, "data": {"id": "pred_twin_9999", "status": "created"}}
        return 200, {"code": 200, "data": {"status": "failed", "error": "content moderation"}}

    monkeypatch.setattr(tenv["vr"], "_http", failing)
    r = c.post(f"/twins/scripts/{s['id']}/render")
    assert r.status_code == 202 and e.available(aid) == before - 20
    _drain(tenv)
    assert _job(tenv, r.json()["job_id"])["status"] == "failed"
    s2 = c.get(f"/twins/scripts/{s['id']}").json()
    assert s2["status"] == "failed" and s2["error"] and e.available(aid) == before
    _no_vendor(c.get(f"/twins/scripts/{s['id']}").text)
    # the script can be edited and rendered again
    assert c.patch(f"/twins/scripts/{s['id']}", json={"title": "Take two"}).status_code == 200


def test_premium_footage_needs_the_feature_and_the_standard_rung_bills_11_per_block(tenv):
    c, aid, e = tenv["cust"], tenv["aid"], tenv["e"]
    t, _ = _ready_twin(tenv)
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    s = _script(c, t, rung="standard", scenes=[{"text": SCENE1}])
    assert s["estimate"]["credits"] == 12 and s["estimate"]["per_block"] == 11
    _set_plan(tenv, "creator")
    before = e.available(aid)
    r = c.post(f"/twins/scripts/{s['id']}/render")
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "not_in_plan"
    assert e.available(aid) == before                                # nothing reserved


def test_translate_makes_a_dubbed_script_with_the_same_voice(tenv, monkeypatch):
    from adpilot import llm_tasks
    from adpilot.twin import scripts as ts

    import adpilot.config as cfg

    c = tenv["cust"]
    t, _ = _ready_twin(tenv)
    s = _script(c, t)
    # no AI writer -> 503 with a stable code (the house speech-to-text key is not a writer here)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg._settings = cfg.Settings()
    r = c.post(f"/twins/scripts/{s['id']}/translate", json={"language": "ro"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "no_llm"
    asked: list = []

    @contextmanager
    def fake_router(account):
        yield object()

    def fake_ask(router, system, user, model, max_tokens=1500, schema=None):
        asked.append((system, user))
        return ts._Transcreated(title="Geanta de zi cu zi",
                                scenes=["Salut, sunt Dana de la Demo. Geanta asta merge peste tot cu mine.",
                                        "Iat-o pe traseu, la birou și în aeroport, zi de zi. Ușoară, rezistentă și "
                                        "făcută să țină ani întregi, oriunde ai merge."])

    monkeypatch.setattr(llm_tasks, "account_router", fake_router)
    monkeypatch.setattr(llm_tasks, "ask_json", fake_ask)
    assert c.post(f"/twins/scripts/{s['id']}/translate", json={"language": "en"}).status_code == 422
    r = c.post(f"/twins/scripts/{s['id']}/translate", json={"language": "ro"})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["language"] == "ro" and d["title"] == "Geanta de zi cu zi" and d["source_script_id"] == s["id"]
    assert [x["text"] for x in d["scenes"]][0].startswith("Salut") and d["scenes"][1]["broll"] == "a hiking trail at dawn"
    assert d["aspects"] == ["9:16", "16:9"] and d["status"] == "draft" and d["estimate"]["credits"] == 20
    assert "Romanian" in asked[0][1] and SCENE1 in asked[0][1]
    assert len(c.get(f"/twins/scripts?twin_id={t['id']}").json()["scripts"]) == 2


def test_recover_stopped_assembly_without_new_generation(tenv, monkeypatch):
    from adpilot import jobs, gallery
    from adpilot.twin import scripts as ts

    c, aid = tenv["cust"], tenv["aid"]
    t, _ = _ready_twin(tenv)
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    s = _script(c, t, scenes=[{"text": SCENE1}], aspects=["9:16"])
    url = f"/twins/scripts/{s['id']}"
    retry = url + "/render?assembly_only=true"
    assert c.post(retry).status_code == 409
    job_id = c.post(url + "/render").json()["job_id"]
    assert c.post(retry).status_code == 409
    rec = ts.get(aid, s["id"])
    scene = rec["scenes"][0]
    scene["render"] = dict(videoId=gallery.save_video(_clip(), aid)[0],
                           audioId=gallery.save_audio(_mp3(), aid)[0], seconds=2,
                           hash=ts.scene_hash(rec, scene, t))
    rec.update(renderSeq=1.0, render={"stage": "assemble", "progress": 80})
    ts._put(rec, s["id"], aid)
    jobs._update(jobs.get(job_id, aid), status="failed")
    assert c.get(url).json()["can_assemble"]
    assert c.get("/twins/scripts?twin_id=" + t["id"]).json()["scripts"][0]["status"] == "failed"
    before = len(tenv["ws"].calls)
    result = c.post(retry)
    assert result.status_code == 202 and result.json()["credits_reserved"] == 0
    assert c.post(retry).status_code == 409
    _drain(tenv)
    assert c.get(url).json()["status"] == "ready"
    assert c.get(url).json()["outputs"]["9:16"]["url"]
    assert len(tenv["ws"].calls) == before
    assert ts._claim(dict(id=s["id"], renderSeq=1), aid) is False


def test_hd_rejection_and_failed_replacement_preserve_economy(tenv, monkeypatch):
    from adpilot.providers import video_router as vr
    tw, c, aid = tenv["tw"], tenv["cust"], tenv["aid"]
    t, _ = _ready_twin(tenv)
    url = "/twins/" + t["id"]
    c.post(url + "/voice", json={"rung": "economy"})
    before = tenv["e"].available(aid)
    assert tw._audible_seconds(_mp3()) < 10
    assert c.post(url + "/voice", json={"rung": "premium"}).status_code >= 400
    assert tenv["e"].available(aid) == before
    monkeypatch.setattr(tw, "_audible_seconds", lambda audio: 18)
    monkeypatch.setattr(tw._provider(), "poll", lambda *a: vr.PollResult("failed", error="upstream"))
    assert c.post(url + "/voice", json={"rung": "premium"}).status_code == 202
    _drain(tenv)
    v = c.get(url).json()["voice"]
    assert v["rung"] == "economy" and v["status"] == "ready" and v["error"]
    assert tenv["e"].available(aid) == before
    old = tw.get(aid, t["id"])["consent"]["audioId"]
    tenv["heard"]["text"] = "no digits"
    assert c.post(url + "/consent", json={"video_id": _upload_clip(c)}).status_code == 202
    _drain(tenv)
    current = tw.get(aid, t["id"])
    assert current["status"] == "ready" and current["consent"]["audioId"] == old
    assert current["consent"]["error"] and current["voice"]["status"] == "ready"


def test_twin_remote_storage_outage_never_reports_local_success(monkeypatch):
    from adpilot import gallery
    from types import SimpleNamespace
    monkeypatch.setattr("adpilot.store.get_store", lambda: SimpleNamespace(save_image=lambda data: None))
    assert gallery.save_video(b"video", durable=True) is None
    assert gallery.save_audio(b"audio", durable=True) is None


def test_ro_voice_and_saved_look_reach_provider(tenv, monkeypatch):
    from adpilot import gallery
    from adpilot.twin import scripts as ts
    c = tenv["cust"]
    t, portrait = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    c.post(path + "/voice", json={"rung":"economy"})
    c.post(path + "/looks", json={"prompt":"navy blazer in a newsroom studio"})
    _drain(tenv)
    look = c.get(path).json()["looks"][0]["image_id"]
    assert look and look != portrait
    text = "Micro, MICRO și Micro. Microfonul funcționează."
    assert ts.spoken_text({"language":"en"}, {"text":text}) == text
    assert ts.spoken_text({"language":"ro"}, {"text":"micro.ro și /micro"}) == "micro.ro și /micro"
    s = _script(c, t, language="ro", scenes=[{"text":text,"look_id":look}], aspects=["9:16"])
    route = "/twins/scripts/" + s["id"]
    ids = []
    orig = gallery.load_image
    monkeypatch.setattr(gallery, "load_image", lambda mid: ids.append(mid) or orig(mid))
    monkeypatch.setattr(ts, "_assemble_all", lambda *args: {})
    assert c.post(route + "/render").status_code == 202
    _drain(tenv)
    saved = c.get(route).json()
    assert saved["status"] == "ready" and saved["scenes"][0]["text"] == text
    assert look in ids and portrait not in ids
    speech = [s for s in tenv["ws"].calls if s["url"].endswith("/voice/turbo")][-1]["body"]
    assert speech["language"] == "ro" and speech["text"] == "mi-cro, mi-cro și mi-cro. Microfonul funcționează."
    assert c.delete(path + "/looks/" + look).status_code == 200
    before = len(tenv["ws"].calls)
    assert c.post(route + "/render").status_code == 409
    assert len(tenv["ws"].calls) == before


def test_hd_check_free_and_submission_timeout_never_repeats(tenv, monkeypatch):
    c, tw = tenv["cust"], tenv["tw"]
    t, _ = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    c.post(path + "/voice", json={"rung":"economy"})
    before = tenv["e"].available(tenv["aid"])
    assert tenv["other"].post(path + "/hd-check").status_code == 404
    assert not c.post(path + "/hd-check").json()["eligible"]
    monkeypatch.setattr(tw, "_audible_seconds", lambda data: 10.1)
    assert c.post(path + "/hd-check").json() == {"audible_seconds":10.1, "eligible":True, "minimum_seconds":10}
    assert tenv["e"].available(tenv["aid"]) == before
    calls = []

    def lost(*a, **kw):
        calls.append(1)
        raise TimeoutError()

    monkeypatch.setattr(tw._provider(), "submit_voice_clone", lost)
    assert c.post(path + "/voice", json={"rung":"premium"}).status_code == 202
    _drain(tenv)
    assert calls == [1]
    assert c.get(path).json()["voice"]["rung"] == "economy"
    assert tenv["e"].available(tenv["aid"]) == before


def test_audio_boundaries_and_repeated_captions(tmp_path):
    import wave
    from adpilot.twin.timing import narration
    from adpilot.video.captions import segments, Word
    f = tmp_path / "sample.wav"
    with wave.open(str(f), "wb") as w:
        w.setparams((1,2,8000,0,"NONE",""))
        w.writeframes(bytes(8000)+b"\x00\x20"*2400+bytes(16000)+b"\x00\x20"*7200+bytes(3200))
    duration, words = narration(str(f), "Micro acum")
    assert duration == pytest.approx(2.9)
    assert [(w.start,w.end) for w in words] == [(.5,.8),(1.8,2.7)]
    caps = [{"text":"Micro acum", "start":i,"end":i+3} for i in [0,3]]
    timed = {("Micro acum",i): [Word(w.text,w.start+i,w.end+i) for w in words] for i in [0,3]}
    out, n = segments(caps,"highlight",timed=timed)
    assert n == 2 and [g.start for g in out] == [.5,1.8,3.5,4.8]
    assert out[0].end == .8 and out[2].end == 3.8


def test_clone_identifier_is_not_a_video(monkeypatch):
    from adpilot.providers import video_router as vr
    p = vr.WaveSpeedProvider()
    sub = vr.Submitted("wavespeed","minimax/voice-clone","prediction000012",0,{"expected_voice_id":"ap123456"})
    data = {"status":"completed","outputs":["ap123456"]}
    monkeypatch.setattr(vr, "_http", lambda *a, **k:(200, {"code":200,"data":data}))
    assert p.poll(sub,"key").state == "done"
    data["outputs"] = ["other"]
    assert p.poll(sub,"key").state == "failed"
    sub.model = "other"
    data["outputs"] = ["ap123456"]
    assert p.poll(sub,"key").state == "failed"


def test_decoded_export_caption_and_audio_onsets(tmp_path):
    """Measure actual MP4 frames and sound independently of the timeline data."""
    import wave
    from adpilot.twin.timing import narration
    from adpilot.video.assemble import BrandKit, SceneInput, SpotInput, assemble, ffmpeg_exe
    f, out = tmp_path / "tone.wav", tmp_path / "render.mp4"
    with wave.open(str(f), "wb") as w:
        w.setparams((1,2,8000,0,"NONE",""))
        tone = b"\x00\x20\x00\xe0" * 4 + b"\x00\x00"*8
        w.writeframes(bytes(8000)+tone*250+bytes(9600)+tone*250+bytes(3200))
    duration, words = narration(str(f), "Micro acum")
    spot = SpotInput([SceneInput(duration=duration, color="#000000", voiceover_path=str(f),
                                 voice_delay=0, words=words)], BrandKit(name="", watermark=False),
                     quality="draft", language="ro", captions=[dict(start=0,end=duration,text="Micro acum")],
                     caption_style={"style":"oneword"})
    assemble(spot, str(tmp_path), str(out))

    def extract(*args):
        return subprocess.check_output([ffmpeg_exe(), "-loglevel", "error", "-i", str(out), *args, "pipe:1"],
                                       timeout=60)
    video = extract("-an","-vf","scale=160:256,format=gray","-f","rawvideo")
    audio = memoryview(extract("-vn","-ac","1","-ar","8000","-f","s16le")).cast("h")
    pixels = 160*256
    for start in [0.5, 1.6]:
        sound = next(i/8000 for i in range(int((start-.2)*8000),len(audio)) if abs(audio[i]) > 800)
        caption = next(i/30 for i in range(int((start-.2)*30),len(video)//pixels)
                       if max(video[i*pixels:(i+1)*pixels]) > 80)
        assert abs(sound-start) < .04 and abs(caption-sound) <= .08


def test_clone_no_preview_matches_saved_prediction(monkeypatch):
    from adpilot.providers import video_router as vr
    p = vr.WaveSpeedProvider()
    sub = vr.Submitted("wavespeed", "minimax/voice-clone", "prediction000012", 0,
                       {"expected_voice_id": "ap123456"})
    data = {"status": "completed", "id": sub.ref, "model": sub.model, "outputs": []}
    monkeypatch.setattr(vr, "_http", lambda *a, **k: (200, {"code": 200, "data": data}))
    for outputs in ([], None, ['{"voice_id":"ap123456"}'], [{"voiceId": "ap123456"}], ["https://example.org/a"]):
        data["outputs"] = outputs
        assert p.poll(sub, "key").state == "done"
    for patch in ({"id": "wrong"}, {"model": "other"}, {"error": "failed"},
                  {"outputs": [{"voiceId": "wrong"}]}, {"outputs": ['{"custom_voice_id":"wrong"}']},
                  {"outputs": [], "id": None}, {"outputs": ["https://example.org/a", "other"]}):
        old = data.copy()
        data.update(patch)
        assert p.poll(sub, "key").state == "failed"
        data.update(old)


def test_unrecognized_clone_keeps_private_reference_and_prevents_rebilling(tenv, monkeypatch):
    from adpilot.providers import video_router as vr
    tw, c = tenv["tw"], tenv["cust"]
    monkeypatch.setattr(tw, "_audible_seconds", lambda audio: 18)
    t, _ = _ready_twin(tenv)
    path = f"/twins/{t['id']}"
    assert c.post(path + "/voice", json={"rung": "economy"}).status_code == 200
    monkeypatch.setattr(tw._provider(), "poll", lambda *a: vr.PollResult("failed", error="voice identifier mismatch"))
    assert c.post(path + "/voice", json={"rung": "premium"}).status_code == 202
    _drain(tenv)
    v = tw.get(tenv["aid"], t["id"])["voice"]
    assert v["rung"] == "economy" and v["reviewPrediction"]["ref"]
    assert v["reviewPrediction"]["ref"] not in c.get(path).text
    assert c.post(path + "/voice", json={"rung": "premium"}).status_code >= 400


def test_five_directions_one_romanian_take(tenv, monkeypatch):
    from adpilot.twin import scripts as ts

    c, aid, e, ws = tenv["cust"], tenv["aid"], tenv["e"], tenv["ws"]
    t, _ = _ready_twin(tenv)
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    scenes = [{"text": "Bună dimineața! Mă plimb prin Micro 3.", "direction": mode}
              for mode in ("wide", "close", "podcast", "wide", "close")]
    s = _script(c, t, language="ro", scenes=scenes, aspects=["9:16"])
    route = "/twins/scripts/" + s["id"]
    takes = []
    def inspect(rec, *args):
        takes.extend(sc["render"]["audioId"] for sc in rec["scenes"])
        return {}
    monkeypatch.setattr(ts, "_assemble_all", inspect)
    before = e.available(aid)
    start = len(ws.calls)
    response = c.post(route + "/render")
    assert response.status_code == 202, response.text
    assert response.json()["credits_reserved"] == s["estimate"]["credits"] == 21
    _drain(tenv, max_ticks=120)
    saved = c.get(route).json()
    assert saved["status"] == "ready", saved
    posts = [x["url"] for x in ws.calls[start:] if x["method"] == "POST"]
    assert sum(url.endswith("/heygen/voice/turbo") for url in posts) == 1
    assert sum(url.endswith("/wavespeed-ai/infinitetalk-fast") for url in posts) == 5
    assert len(takes) == 5 and len(set(takes)) == 1
    assert saved["credits_used"] == 21 and e.available(aid) == before - 21


def test_saved_ro_caption_refresh_is_local_and_never_resubmits(tenv, monkeypatch):
    from adpilot import gallery, twin
    from adpilot.twin import scripts as ts

    c, aid = tenv["cust"], tenv["aid"]
    t, _ = _ready_twin(tenv)
    c.post(f"/twins/{t['id']}/voice", json={"rung": "economy"})
    s = _script(c, t, language="ro", scenes=[{"text": "Bună. Micro 3."}], aspects=["9:16"])
    route = "/twins/scripts/" + s["id"]
    rec = ts.get(aid, s["id"])
    scene = rec["scenes"][0]
    scene["render"] = dict(videoId=gallery.save_video(_clip(), aid)[0],
                           audioId=gallery.save_audio(_mp3(), aid)[0], seconds=2,
                           hash=ts.scene_hash(rec, scene, twin.get(aid, t["id"]), legacy=True))
    rec.update(status="ready", outputs={"9:16": {"url": "old"}})
    ts._put(rec, s["id"], aid)
    cost = tenv["e"].available(aid)
    calls = len(tenv["ws"].calls)
    assembled = []

    def assemble(record, *_):
        assembled.append(record["captionStyle"])
        return {"9:16": {"url": "refreshed"}}

    monkeypatch.setattr(ts, "_assemble_all", assemble)
    assert c.get(route).json()["can_assemble"]
    for style in ["highlight", "box"]:
        assert c.patch(route, json={"caption_style": style}).json()["estimate"]["credits"] == 0
        res = c.post(route + "/render?assembly_only=true")
        assert res.status_code == 202, res.text
        assert res.json()["credits_reserved"] == 0
        _drain(tenv)
        assert not c.get(route).json()["can_assemble"]
        assert c.post(route + "/render").status_code == 409
    assert assembled == ["highlight", "box"]
    # A missing take cannot silently cause paid replacement.
    rec = ts.get(aid, s["id"])
    rec["scenes"][0]["render"]["audioId"] = "missing"
    ts._put(rec, s["id"], aid)
    assert c.post(route + "/render").status_code == 409
    assert c.post(route + "/render?assembly_only=true").status_code == 409
    assert tenv["e"].available(aid) == cost
    assert len(tenv["ws"].calls) == calls
