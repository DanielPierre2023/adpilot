"""Async video: POST /video -> 202 + job; the ``video.render`` job submits the storyboard's
shots to a (mocked) provider, polls, downloads, assembles and bills only what was
generated; edits re-render only changed scenes; /video/file serves byte ranges.

All provider HTTP is mocked (video_router._http + fetch_media): no real API is called."""
from __future__ import annotations

import os
import subprocess

import pytest
from fastapi.testclient import TestClient

_CLIP: dict = {}


def _clip() -> bytes:
    """A tiny real H.264 clip (what a provider would return)."""
    if "b" not in _CLIP:
        from adpilot.video.assemble import ffmpeg_exe

        out = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"adpilot-test-clip-{os.getpid()}.mp4")
        subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=360x640:rate=24:duration=8", "-c:v", "libx264", "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p", out], check=True, timeout=120)
        with open(out, "rb") as f:
            _CLIP["b"] = f.read()
        os.unlink(out)
    return _CLIP["b"]


class FakeFal:
    """fal.ai queue emulation: submit -> IN_PROGRESS once -> COMPLETED -> video url."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls: list[tuple[str, str, dict]] = []
        self.polls: dict[str, int] = {}
        self.n = 0

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        self.calls.append((method, url, json_body or {}))
        assert url.startswith("https://queue.fal.run/"), url
        assert headers.get("Authorization") == "Key test-fal-key"
        if self.fail:
            return 500, {"detail": "upstream overloaded"}
        if method == "POST":
            self.n += 1
            rid = f"req-{self.n:08d}"
            app = "/".join(url[len("https://queue.fal.run/"):].split("/")[:2])
            return 200, {"request_id": rid,
                         "status_url": f"https://queue.fal.run/{app}/requests/{rid}/status",
                         "response_url": f"https://queue.fal.run/{app}/requests/{rid}"}
        rid = url.split("/requests/")[1].split("/")[0]
        if url.endswith("/status"):
            self.polls[rid] = self.polls.get(rid, 0) + 1
            return 200, {"status": "IN_PROGRESS" if self.polls[rid] < 2 else "COMPLETED"}
        return 200, {"video": {"url": f"https://v3.fal.media/files/{rid}.mp4"}}

    def submits(self):
        return [c for c in self.calls if c[0] == "POST"]


class Clock:
    def __init__(self):
        import time

        self.t = time.time()

    def __call__(self):
        return self.t


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY",
              "RUNWAYML_API_SECRET", "RUNWAY_API_KEY", "ELEVENLABS_API_KEY", "ADPILOT_ACCOUNT_SPEND_CAP_USD",
              "ADPILOT_MONTHLY_CAP", "REPLICATE_API_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("FAL_KEY", "test-fal-key")
    monkeypatch.setenv("ADPILOT_RATE_VIDEO_PER_MIN", "1000")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, jobs, users
    from adpilot.providers import video_router as vr

    users.invalidate()
    accounts.invalidate()
    fal = FakeFal()
    monkeypatch.setattr(vr, "_http", fal)
    fetched: list[str] = []

    def fake_fetch(url, **kw):
        fetched.append(url)
        return _clip()

    monkeypatch.setattr("adpilot.video.fetch.fetch_media", fake_fetch)
    clock = Clock()
    monkeypatch.setattr(jobs, "_now", clock)
    from adpilot.api.app import app

    admin, cust, other = TestClient(app), TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    oid = other.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).json()["accountId"]
    for a in (aid, oid):
        assert admin.post(f"/admin/api/accounts/{a}/plan", json={"plan": "business"}).status_code == 200
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"}).status_code == 200
    from adpilot import entitlements as e

    return {"cust": cust, "other": other, "admin": admin, "aid": aid, "oid": oid, "fal": fal, "clock": clock,
            "e": e, "fetched": fetched, "vr": vr}


def _drain(env, max_ticks=40):
    from adpilot import jobs

    for _ in range(max_ticks):
        env["clock"].t += 30
        out = jobs.run_pending(limit=20)
        if out["ran"] == 0 and not jobs._due(env["clock"].t + 3600, 1):
            return
    raise AssertionError("jobs did not finish")


def _job(env, job_id):
    r = env["cust"].get(f"/jobs/{job_id}")
    assert r.status_code == 200, r.text
    return r.json()


def _create(env, **kw):
    body = {"brand": "demo", "platform": "meta", "duration": 8, "aspect": "9:16", "quality": "draft", **kw}
    r = env["cust"].post("/video", json=body)
    assert r.status_code == 202, r.text
    return r.json()


# --------------------------------------------------------------------------- #
# lifecycle + billing
# --------------------------------------------------------------------------- #
def test_post_video_is_async_and_bills_only_generated_seconds(env):
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _create(env)
    assert out["job_id"] and out["status_url"] == f"/jobs/{out['job_id']}"
    assert out["quality"] == "draft" and out["credits_reserved"] == 30 and out["shots_to_generate"] >= 2
    assert out["engine"] in ("", "v1", "v2", "v3", "v4") and "kling" not in str(out)
    assert e.available(aid) == before - 30                       # reserved up front
    assert _job(env, out["job_id"])["status"] == "queued"

    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    res = job["result"]
    assert res["credits_used"] == 30 and res["degraded_scenes"] == []
    assert e.available(aid) == before - 30
    # every shot went to the fal queue (Kling first for draft? chain order) and was polled
    assert len(env["fal"].submits()) == out["shots_to_generate"]
    assert all("/requests/" not in c[1] for c in env["fal"].submits())
    assert len(env["fetched"]) == out["shots_to_generate"]
    assert all(u.startswith("https://v3.fal.media/") for u in env["fetched"])
    # the spot is a real MP4 at the asked aspect
    o = res["outputs"]["9:16"]
    assert o["width"] < o["height"] and o["duration"] > 4
    f = env["cust"].get(res["video_url"])
    assert f.status_code == 200 and f.headers["content-type"] == "video/mp4"
    assert f.content[4:8] == b"ftyp" and len(f.content) > 5000
    # the document now records the generated clips (server-owned)
    doc = env["cust"].get(f"/videos/{out['video_doc_id']}").json()
    assert all(s["clip_id"] for s in doc["doc"]["scenes"])
    assert doc["meta"]["status"] == "ready" and doc["render"]["status"] == "succeeded"
    assert doc["estimate"] == {"generate_seconds": 0, "credits": 0}


def test_provider_failure_degrades_and_refunds(env):
    e, aid = env["e"], env["aid"]
    env["fal"].fail = True
    before = e.available(aid)
    out = _create(env)
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded"                      # brand-colour scenes instead of footage
    assert job["result"]["credits_used"] == 0
    assert len(job["result"]["degraded_scenes"]) == out["shots_to_generate"]
    assert e.available(aid) == before                        # nothing billed
    assert env["fetched"] == []


def test_no_provider_key_means_no_footage_and_no_charge(env, monkeypatch):
    monkeypatch.delenv("FAL_KEY")
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _create(env)
    _drain(env)
    assert _job(env, out["job_id"])["result"]["credits_used"] == 0
    assert e.available(aid) == before and env["fal"].calls == []


def test_render_failure_releases_the_reservation(env, monkeypatch):
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    import adpilot.video.pipeline as pl

    def boom(*a, **k):
        raise RuntimeError("ffmpeg exploded")

    monkeypatch.setattr(pl, "_assemble_and_store", boom)
    out = _create(env)
    _drain(env, max_ticks=80)
    job = _job(env, out["job_id"])
    assert job["status"] == "failed"
    assert e.available(aid) == before
    doc = env["cust"].get(f"/videos/{out['video_doc_id']}").json()
    assert doc["render"]["status"] == "failed" and doc["meta"]["status"] == "failed"


def test_motion_graphic_costs_two_credits_and_calls_no_provider(env):
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _create(env, quality="motion", duration=15)
    assert out["credits_reserved"] == 2 and out["mode"] == "motion graphic" and out["shots_to_generate"] == 0
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded" and job["result"]["credits_used"] == 2
    assert e.available(aid) == before - 2 and env["fal"].calls == []


def test_free_plan_gets_402_before_any_work(env):
    from adpilot.api.app import app

    c = TestClient(app)
    c.post("/auth/signup", json={"email": "free@x.com", "password": "password1"})
    c.post("/brands", json={"name": "F", "slug": "f"})
    r = c.post("/video", json={"brand": "f", "platform": "meta", "duration": 8})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "not_in_plan"


# --------------------------------------------------------------------------- #
# editing + re-render
# --------------------------------------------------------------------------- #
def test_edit_rerenders_only_changed_scenes(env):
    e, aid, cust = env["e"], env["aid"], env["cust"]
    out = _create(env)
    _drain(env)
    did = out["video_doc_id"]
    doc = cust.get(f"/videos/{did}").json()["doc"]
    n_submits = len(env["fal"].submits())
    clip0 = doc["scenes"][0]["clip_id"]

    # text / order / captions / music edits: no new footage, no charge
    doc["scenes"] = list(reversed(doc["scenes"]))
    doc["scenes"][0]["text"] = "Νέα προσφορά"                 # non-Latin on-screen text
    doc["captions"] = [{"start": 0.2, "end": 1.8, "text": "Hello"}, {"start": 50, "end": 60, "text": "dropped"}]
    doc["audio"]["music_track"] = "calm"
    doc["scenes"][1]["clip_id"] = "forgedclip0001"            # server-owned: ignored
    r = cust.put(f"/videos/{did}", params={"expected_version": doc["version"]}, json=doc)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["estimate"] == {"generate_seconds": 0, "credits": 0}
    assert len(saved["doc"]["captions"]) == 1
    assert saved["doc"]["scenes"][-1]["clip_id"] == clip0 and "forgedclip0001" not in str(saved)
    before = e.available(aid)
    r = cust.post(f"/videos/{did}/render")
    assert r.status_code == 202 and r.json()["credits_reserved"] == 0 and r.json()["shots_to_generate"] == 0
    _drain(env)
    assert _job(env, r.json()["job_id"])["status"] == "succeeded"
    assert len(env["fal"].submits()) == n_submits and e.available(aid) == before

    # a stale editor version is refused
    assert cust.put(f"/videos/{did}", params={"expected_version": doc["version"]}, json=doc).status_code == 409

    # change ONE scene's prompt -> exactly one new shot, billed one block
    cur = cust.get(f"/videos/{did}").json()["doc"]
    cur["scenes"][1]["prompt"] = "A different shot of the product on a marble table"
    r = cust.put(f"/videos/{did}", json=cur)
    assert r.json()["estimate"]["credits"] == 30
    r = cust.post(f"/videos/{did}/render")
    assert r.json()["shots_to_generate"] == 1 and r.json()["credits_reserved"] == 30
    assert cust.post(f"/videos/{did}/render").status_code == 409          # already rendering
    _drain(env)
    assert _job(env, r.json()["job_id"])["result"]["credits_used"] == 30
    assert len(env["fal"].submits()) == n_submits + 1
    assert e.available(aid) == before - 30


def test_videos_are_private_to_their_account(env):
    out = _create(env)
    _drain(env)
    did = out["video_doc_id"]
    other = env["other"]
    url = _job(env, out["job_id"])["result"]["video_url"]
    assert other.get(f"/videos/{did}").status_code == 404
    assert other.put(f"/videos/{did}", json={"scenes": []}).status_code == 404
    assert other.post(f"/videos/{did}/render").status_code == 404
    assert other.get(url).status_code == 404
    assert other.get("/videos").json()["videos"] == []
    assert [v["docId"] for v in env["cust"].get("/videos").json()["videos"]] == [did]


def test_catalog_lists_qualities_with_prices_and_aliases(env):
    r = env["cust"].get("/video/catalog")
    assert r.status_code == 200
    q = {x["id"]: x for x in r.json()["qualities"]}
    assert [q[k]["credits_per_15s"] for k in ("motion", "draft", "standard", "premium", "4k")] == [2, 30, 59, 130, 200]
    assert q["draft"]["engines"] and set(q["draft"]["engines"]) <= {"v1", "v2"}      # fal key only
    assert "kling" not in r.text and "seedance" not in r.text and "wavespeed" not in r.text
    assert {m["id"] for m in r.json()["music"]} >= {"", "uplift"}
    # cost comparison: credits + their EUR value always; own-key prices only once a key is stored
    body = r.json()
    assert body["byo_video_key"] is False and body["byo_remaining"] > 0 and body["credits_remaining"] > 0
    assert q["standard"]["eur_per_15s"] > q["draft"]["eur_per_15s"] > 0
    assert all(x["byo_usd_per_15s"] is None and x["runs_on"] == "house" for x in q.values())


def test_only_a_fal_key_runs_own_key_video(env, monkeypatch):
    """Own-key video runs on fal.ai only. A legacy key stored for runway / kling /
    seedance before the four-vendor list is inert (never used, never exported), and a
    Gemini key stored for pictures never puts a render on Veo, even with Veo enabled."""
    from adpilot import accounts
    from adpilot.providers import video_router as vr

    aid = env["aid"]
    monkeypatch.setenv("ADPILOT_VEO_MODEL_PREMIUM", "veo-ga-model-001")
    for legacy in ("runway", "kling", "seedance", "veo", "flux"):
        accounts.set_key(aid, legacy, f"legacy-{legacy}-key")
    accounts.set_key(aid, "google", "own-gemini-key")
    accounts.invalidate()
    acct = accounts.get_or_create(aid)
    for name in ("runway", "kling", "seedance", "veo"):
        assert vr.byo_key(vr.get_provider(name), acct) == "", name
    assert not any(vr.byo_available(q, acct) for q in vr.QUALITIES)
    assert all(vr.provider_chain(q, account=acct, source="byo") == [] for q in vr.QUALITIES)
    env_over = accounts.env_key_overrides(acct)
    assert not {"RUNWAY_API_KEY", "RUNWAYML_API_SECRET", "KLING_API_KEY", "SEEDANCE_API_KEY",
                "FLUX_API_KEY", "BFL_API_KEY"} & set(env_over)
    assert "legacy-veo-key" not in env_over.values() and env_over.get("GEMINI_API_KEY") == "own-gemini-key"
    q = {x["id"]: x for x in env["cust"].get("/video/catalog").json()["qualities"]}
    assert all(x["byo_usd_per_15s"] is None and x["runs_on"] == "house" for x in q.values())
    # with a fal.ai key the premium chain is fal-only: Veo never takes the customer's Gemini key
    accounts.set_key(aid, "fal", "byo-fal-key")
    accounts.invalidate()
    acct = accounts.get_or_create(aid)
    assert [p.name for p in vr.provider_chain("premium", account=acct, source="byo")] and \
        "veo" not in [p.name for p in vr.provider_chain("premium", account=acct, source="byo")]
    q = {x["id"]: x for x in env["cust"].get("/video/catalog").json()["qualities"]}
    assert q["premium"]["byo_usd_per_15s"] == round(vr.get_provider("kling").cost_usd(15, "premium"), 2)


def test_catalog_compares_credits_with_the_accounts_own_fal_key(env):
    """With a fal.ai key stored the catalog says each quality renders on the account's own
    key, what 15 s costs there (the vendor's list price) and how many own-key render
    credits are left — the house aggregator never appears on the BYO side."""
    from adpilot import accounts
    from adpilot.providers import video_router as vr

    accounts.set_key(env["aid"], "fal", "byo-fal-key")
    body = env["cust"].get("/video/catalog").json()
    q = {x["id"]: x for x in body["qualities"]}
    assert body["byo_video_key"] is True and body["byo_remaining"] == env["e"].available(env["aid"], byo=True)
    assert q["motion"]["runs_on"] == "house" and q["motion"]["byo_usd_per_15s"] is None
    for k in ("draft", "standard", "premium", "4k"):
        assert q[k]["runs_on"] == "byo" and q[k]["byo_engines"] and "v5" not in q[k]["byo_engines"]
        assert q[k]["byo_usd_per_15s"] == round(vr.get_provider("kling").cost_usd(15, k), 2)
    assert q["standard"]["byo_usd_per_15s"] == 1.26 and q["4k"]["byo_usd_per_15s"] == 6.3
    assert "wavespeed" not in env["cust"].get("/video/catalog").text


# --------------------------------------------------------------------------- #
# Animate a creative
# --------------------------------------------------------------------------- #
def _png(w=64, h=96) -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20, 184, 166)).save(buf, format="PNG")
    return buf.getvalue()


def test_animate_a_creative_is_one_image_to_video_scene_billed_as_video(env):
    """"Animate" on a creative card: its saved picture becomes a 5-10 s image-to-video
    clip — a one-scene VideoDoc with no end card or sound, reserved like any video
    (one 15 s block at the quality), rendered by the same job, listed under Videos.
    Another account's picture is unknown; durations outside 5-10 s are refused."""
    from adpilot import gallery

    e, aid, c = env["e"], env["aid"], env["cust"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    other_id, _ = gallery.save(_png(), account_id=env["oid"])
    before = e.available(aid)
    assert c.post("/videos/animate", json={"brand": "demo", "image_id": other_id}).status_code == 404
    assert c.post("/videos/animate", json={"brand": "demo", "image_id": img_id, "duration": 3}).status_code == 422
    assert c.post("/videos/animate", json={"brand": "nope", "image_id": img_id}).status_code == 404
    r = c.post("/videos/animate", json={"brand": "demo", "image_id": img_id, "duration": 6, "quality": "standard",
                                        "aspect": "1:1", "headline": "Spring drop", "prompt": "slow push-in"})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits_reserved"] == 59 and out["shots_to_generate"] == 1 and out["byo"] is False
    assert out["mode"] == "animated creative" and "kling" not in r.text and "wavespeed" not in r.text
    assert e.available(aid) == before - 59
    doc = c.get(f"/videos/{out['video_doc_id']}").json()["doc"]
    assert doc["title"] == "Spring drop" and doc["duration"] == 8 and doc["aspect"] == "1:1"
    assert doc["end_card"]["duration"] == 2.0 and doc["audio"]["voice"] == ""
    assert doc["audio"]["music_track"] == "uplift"             # a music bed; the end card carries the brand
    assert len(doc["scenes"]) == 1 and doc["scenes"][0]["asset_id"] == img_id
    assert doc["scenes"][0]["text"] == ""                     # the finished creative already carries its text
    assert doc["scenes"][0]["source"] == "generated" and "slow push-in" in doc["scenes"][0]["prompt"]

    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["credits_used"] == 59 and job["result"]["degraded_scenes"] == []
    subs = env["fal"].submits()
    assert len(subs) == 1 and subs[0][1].endswith("/image-to-video")          # the picture drives the shot
    assert subs[0][2]["start_image_url"].startswith("data:image/") and subs[0][2]["duration"] == "6"
    assert out["video_doc_id"] in {v["docId"] for v in c.get("/videos").json()["videos"]}
    assert e.available(aid) == before - 59
    # a viewer (no campaigns.manage) cannot animate; another account cannot see the clip
    assert env["other"].get(f"/videos/{out['video_doc_id']}").status_code == 404


class FakeWaveSpeed:
    """WaveSpeed emulation for the presenter: binary uploads, the avatar submit, polls."""

    def __init__(self):
        self.ups: list[dict] = []
        self.calls: list[dict] = []
        self.polls = 0

    def upload(self, method, url, *, headers, data, timeout=90):
        assert url == "https://api.wavespeed.ai/api/v3/media/upload/binary"
        assert headers["Authorization"] == "Bearer house-ws-key"
        self.ups.append({"mime": headers["Content-Type"], "size": len(data)})
        return 200, {"code": 200, "data": {"download_url": f"https://d2p7pge43lyniu.cloudfront.net/f{len(self.ups)}"}}

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert url.startswith("https://api.wavespeed.ai/api/v3/"), url
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        if method == "POST":
            return 200, {"code": 200, "data": {"id": "pred_presenter_01", "status": "created"}}
        self.polls += 1
        if self.polls < 2:
            return 200, {"code": 200, "data": {"status": "processing", "outputs": []}}
        return 200, {"code": 200, "data": {"status": "completed", "outputs": ["https://cdn.wavespeed.example/p.mp4"]}}


def test_presenter_spot_is_a_talking_avatar_clip_on_house_credits(env, monkeypatch):
    """A presenter spot: an own photo + a script -> house voice -> talking-avatar model on
    the house aggregator -> one video, listed under Videos as a one-scene document.
    Billed as standard video per 15 s of speech, always on credits (never an own key);
    off (503) until the house engine and a voice are configured; another account's
    photo is unknown; a viewer cannot start one."""
    from adpilot import gallery
    from adpilot.video import presenter, tts

    e, aid, c, ws = env["e"], env["aid"], env["cust"], FakeWaveSpeed()
    img_id, _ = gallery.save(_png(), account_id=aid)
    other_id, _ = gallery.save(_png(), account_id=env["oid"])
    script = "Hi, I'm Mara from Demo. This is the bag I carry every single day, and it still looks new."
    body = {"brand": "demo", "image_id": img_id, "script": script, "voice": "warm", "aspect": "9:16",
            "headline": "Mara's everyday bag"}
    # not configured yet: the house aggregator key is missing -> 503 with a stable code
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "presenter_unavailable"
    assert c.get("/video/catalog").json()["presenter"]["available"] is False

    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")          # a house voice engine
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    spoken: list = []

    def fake_synth(text, voice, language="en", *, source="house", account=None):
        spoken.append((text, voice, language, source, account))
        return b"ID3fake-mp3"

    monkeypatch.setattr(tts, "synth", fake_synth)
    cat = c.get("/video/catalog").json()["presenter"]
    assert cat["available"] is True and cat["credits_per_15s"] == 59 and cat["max_script_chars"] == 1200
    before = e.available(aid)
    assert c.post("/videos/presenter", json={**body, "image_id": other_id}).status_code == 404
    assert c.post("/videos/presenter", json={**body, "brand": "nope"}).status_code == 404
    assert c.post("/videos/presenter", json={**body, "script": "short"}).status_code == 422
    assert c.post("/videos/presenter", json={**body, "voice": "nobody"}).status_code == 422
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["mode"] == "presenter" and out["byo"] is False and out["quality"] == "standard"
    assert out["credits_reserved"] == 59 and out["seconds_estimated"] == presenter.estimate_seconds(script)
    assert "wavespeed" not in r.text.lower() and "omni" not in r.text.lower()
    assert e.available(aid) == before - 59
    doc = c.get(f"/videos/{out['video_doc_id']}").json()["doc"]
    assert doc["title"] == "Mara's everyday bag" and doc["audio"]["voiceover_text"] == script
    assert len(doc["scenes"]) == 1 and doc["scenes"][0]["source"] == "image" and doc["scenes"][0]["asset_id"] == img_id

    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    assert spoken and spoken[0][1] == "warm" and spoken[0][3] == "house"      # house voice, never the tenant's
    assert [u["mime"] for u in ws.ups] == ["image/png", "audio/mpeg"]
    submit = [x for x in ws.calls if x["method"] == "POST"]
    assert len(submit) == 1 and submit[0]["url"].endswith("/heygen/avatar-6/turbo")
    assert submit[0]["body"]["image"].startswith("https://") and submit[0]["body"]["audio"].startswith("https://")
    assert env["fetched"][-1] == "https://cdn.wavespeed.example/p.mp4"        # output url fetched without the key
    res = job["result"]
    assert res["credits_used"] == 59 and res["byo"] is False and res["mode"] == "presenter"
    assert res["video_url"].startswith("/video/file/") and res["poster_url"] == f"/gallery/{img_id}.png"
    assert e.available(aid) == before - 59
    v = c.get(f"/videos/{out['video_doc_id']}").json()
    assert v["meta"]["status"] == "ready" and v["render"]["status"] == "succeeded"
    assert out["video_doc_id"] in {x["docId"] for x in c.get("/videos").json()["videos"]}
    assert c.get(res["video_url"]).status_code == 200
    assert env["other"].get(f"/videos/{out['video_doc_id']}").status_code == 404
    assert env["other"].get(res["video_url"]).status_code == 404
    # the house spend was recorded for this account (never for BYO work)
    from adpilot import entitlements as ent

    assert ent.snapshot(aid)["houseSpendUsd"] > 0


def test_presenter_spot_fails_cleanly_when_the_voice_is_missing(env, monkeypatch):
    """No speech -> the job fails, the reservation is released, the spot shows failed."""
    from adpilot import gallery
    from adpilot.video import tts

    e, aid, c = env["e"], env["aid"], env["cust"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    monkeypatch.setattr(tts, "synth", lambda *a, **k: None)
    before = e.available(aid)
    r = c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "voice": "warm",
                                          "script": "Twelve words of script that nobody will ever get to hear today."})
    assert r.status_code == 202 and e.available(aid) == before - 59
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "failed" and "voice" in (job["error"] or "")
    assert e.available(aid) == before                                        # released
    v = c.get(f"/videos/{r.json()['video_doc_id']}").json()
    assert v["meta"]["status"] == "failed" and v["render"]["status"] == "failed"


def _presenter_env(env, monkeypatch, ws):
    from adpilot import gallery
    from adpilot.video import tts

    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    monkeypatch.setattr(tts, "synth", lambda *a, **k: b"ID3fake-mp3")
    img_id, _ = gallery.save(_png(), account_id=env["aid"])
    return {"brand": "demo", "image_id": img_id, "voice": "warm",
            "script": "Hi, I'm Mara from Demo. This is the bag I carry every single day, and it still looks new."}


def test_presenter_spot_respects_the_house_spend_ceilings(env, monkeypatch):
    """Presenter spots run on the house engine, so the account's house spend cap and the
    platform cap apply as for every house shot: refused before anything is reserved, and
    re-checked before the (billed) avatar submit — a spot over the ceiling fails and
    releases its credits without reaching the vendor."""
    from adpilot import entitlements as ent

    e, aid, c, ws = env["e"], env["aid"], env["cust"], FakeWaveSpeed()
    body = _presenter_env(env, monkeypatch, ws)
    before = e.available(aid)
    monkeypatch.setenv("ADPILOT_ACCOUNT_SPEND_CAP_USD", "0.5")         # below one spot
    r = c.post("/videos/presenter", json=body)
    assert r.status_code in (402, 429), r.text
    assert e.available(aid) == before
    monkeypatch.delenv("ADPILOT_ACCOUNT_SPEND_CAP_USD")
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 202, r.text
    assert e.available(aid) == before - 59
    monkeypatch.setenv("ADPILOT_ACCOUNT_SPEND_CAP_USD", "0.01")        # the ceiling is hit meanwhile
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "failed" and "ceiling" in (job["error"] or "")
    assert not [x for x in ws.calls if x["method"] == "POST"]          # never submitted to the vendor
    assert e.available(aid) == before                                  # released
    assert float(ent.snapshot(aid).get("houseSpendUsd") or 0) == 0


class FailingWaveSpeed(FakeWaveSpeed):
    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        if method == "POST":
            return super().__call__(method, url, headers=headers, json_body=json_body, timeout=timeout)
        self.calls.append({"method": method, "url": url, "body": json_body})
        return 200, {"code": 200, "data": {"status": "failed", "error": "model error", "outputs": []}}


def test_presenter_spend_is_recorded_at_submit_even_when_the_clip_fails(env, monkeypatch):
    """The vendor bills the avatar job from the submit on: a spot that fails at poll is
    not billed to the customer, but its house spend is still counted. A failed render
    hands the speech to the next engine of the chain first (each submit counts)."""
    from adpilot import entitlements as ent
    from adpilot.providers import video_router as vr

    e, aid, c, ws = env["e"], env["aid"], env["cust"], FailingWaveSpeed()
    body = _presenter_env(env, monkeypatch, ws)
    before = e.available(aid)
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 202, r.text
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "failed"
    chain = vr.get_provider("wavespeed").avatar_chain()
    posts = [x["url"].rsplit("/api/v3/", 1)[1] for x in ws.calls if x["method"] == "POST"]
    assert posts == chain and len(chain) == 2                          # every engine tried once
    assert e.available(aid) == before                                  # the customer is not billed
    assert float(ent.snapshot(aid)["houseSpendUsd"]) > 0               # ... but the house spend counts


# --------------------------------------------------------------------------- #
# HTTP Range on /video/file
# --------------------------------------------------------------------------- #
def test_video_file_supports_ranges(env):
    from adpilot import gallery, request_ctx

    request_ctx.set_account(env["aid"])
    try:
        data = bytes(range(256)) * 400
        vid, url = gallery.save_video(data)
    finally:
        request_ctx.set_account(None)
    c = env["cust"]
    full = c.get(url)
    assert full.status_code == 200 and full.content == data
    assert full.headers["accept-ranges"] == "bytes" and full.headers["content-length"] == str(len(data))
    r = c.get(url, headers={"Range": "bytes=100-199"})
    assert r.status_code == 206 and r.content == data[100:200]
    assert r.headers["content-range"] == f"bytes 100-199/{len(data)}"
    r = c.get(url, headers={"Range": "bytes=-10"})
    assert r.status_code == 206 and r.content == data[-10:]
    r = c.get(url, headers={"Range": f"bytes={len(data) - 5}-"})
    assert r.status_code == 206 and r.content == data[-5:]
    r = c.get(url, headers={"Range": f"bytes={len(data)}-"})
    assert r.status_code == 416 and r.headers["content-range"] == f"bytes */{len(data)}"
    r = c.get(url, headers={"Range": "bytes=0-1,5-6"})                  # multi-range: whole file
    assert r.status_code == 200 and r.content == data
    h = c.head(url)
    assert h.status_code == 200 and h.headers["content-length"] == str(len(data)) and h.content == b""
    etag = full.headers["etag"]
    assert c.get(url, headers={"If-None-Match": etag}).status_code == 304
    r = c.get(url, headers={"Range": "bytes=0-9", "If-Range": '"stale"'})
    assert r.status_code == 200                                             # changed: whole file
    assert env["other"].get(url, headers={"Range": "bytes=0-9"}).status_code == 404
    assert c.get("/video/file/..%2F..%2Fetc%2Fpasswd").status_code == 404


def test_parse_range_unit():
    from adpilot.video.serve import parse_range

    assert parse_range(None, 100) is None
    assert parse_range("bytes=0-0", 100) == (0, 0)
    assert parse_range("bytes=90-500", 100) == (90, 99)
    assert parse_range("bytes=-500", 100) == (0, 99)
    assert parse_range("bytes=-0", 100) == "unsatisfiable"
    assert parse_range("bytes=5-2", 100) == "unsatisfiable"
    assert parse_range("items=0-5", 100) is None
    assert parse_range("bytes=abc", 100) is None


def test_rerender_is_rate_limited(env, monkeypatch):
    from adpilot import ratelimit

    out = _create(env)
    _drain(env)
    monkeypatch.setenv("ADPILOT_RATE_VIDEO_PER_MIN", "2")
    monkeypatch.setattr(ratelimit, "_hits", {})
    did = out["video_doc_id"]
    assert env["cust"].post(f"/videos/{did}/render").status_code == 202
    assert env["cust"].post(f"/videos/{did}/render").status_code == 409      # still rendering
    assert env["cust"].post(f"/videos/{did}/render").status_code == 429


def test_byo_key_renders_on_the_accounts_key_and_draws_the_byo_cap(env, monkeypatch):
    from adpilot import accounts

    monkeypatch.delenv("FAL_KEY")                                  # no house key at all
    e, aid, fal = env["e"], env["aid"], env["fal"]
    accounts.set_key(aid, "fal", "byo-fal-key")
    accounts.invalidate()
    seen = []
    inner = fal.__call__

    def spy(method, url, *, headers, json_body=None, timeout=60):
        seen.append(headers.get("Authorization"))
        return inner(method, url, headers={"Authorization": "Key test-fal-key"}, json_body=json_body, timeout=timeout)

    monkeypatch.setattr(env["vr"], "_http", spy)
    credits0, byo0 = e.available(aid), e.available(aid, byo=True)
    out = _create(env)
    assert out["byo"] is True and out["credits_reserved"] == 30
    assert e.available(aid) == credits0 and e.available(aid, byo=True) == byo0 - 30
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded" and job["result"]["byo"] is True and job["result"]["credits_used"] == 30
    assert seen and set(seen) == {"Key byo-fal-key"}               # only the account's own key was used
    assert e.available(aid) == credits0                             # house credits untouched


def _mp3() -> bytes:
    from adpilot.video.assemble import ffmpeg_exe

    out = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"adpilot-test-vo-{os.getpid()}.mp3")
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
                    "-c:a", "libmp3lame", out], check=True, timeout=60)
    with open(out, "rb") as f:
        data = f.read()
    os.unlink(out)
    return data


def test_voiceover_is_synthesised_per_scene_in_the_spot_language(env, monkeypatch):
    """Regression: the TTS step ran with an undefined name; a scene voice-over line now
    reaches the TTS provider (mocked) with the document's language and lands in the mix."""
    from adpilot.video import tts

    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-house-key")
    calls = []
    mp3 = _mp3()

    def fake_post(url, headers, body, timeout=60):
        calls.append((url, headers.get("xi-api-key"), body))
        return mp3

    monkeypatch.setattr(tts, "_post", fake_post)
    out = _create(env, quality="motion", voice="warm")
    _drain(env)
    did = out["video_doc_id"]
    doc = env["cust"].get(f"/videos/{did}").json()["doc"]
    doc["language"] = "el"
    doc["scenes"][0]["voiceover"] = "Ζήστε την Κύπρο"
    assert env["cust"].put(f"/videos/{did}", json=doc).status_code == 200
    r = env["cust"].post(f"/videos/{did}/render")
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["voiceover"] == "on"
    assert calls and calls[-1][1] == "el-house-key" and calls[-1][2]["text"] == "Ζήστε την Κύπρο"
    assert calls[-1][2]["language_code"] == "el" and calls[-1][0].startswith("https://api.elevenlabs.io/")


# --------------------------------------------------------------------------- #
# review fixes (regressions)
# --------------------------------------------------------------------------- #
def test_byo_render_never_falls_back_to_house_tts(env, monkeypatch):
    """A render on the account's own keys draws the BYO cap, not credits: it must not
    spend the house TTS key when the account has no TTS key of its own."""
    from adpilot import accounts
    from adpilot.video import tts

    monkeypatch.delenv("FAL_KEY")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-house-key")
    accounts.set_key(env["aid"], "fal", "byo-fal-key")
    accounts.invalidate()
    inner = env["fal"].__call__
    monkeypatch.setattr(env["vr"], "_http", lambda m, u, *, headers, json_body=None, timeout=60:
                        inner(m, u, headers={"Authorization": "Key test-fal-key"}, json_body=json_body))
    calls = []
    monkeypatch.setattr(tts, "_post", lambda url, headers, body, timeout=60: calls.append(url) or _mp3())
    out = _create(env, voice="warm")
    assert out["byo"] is True
    _drain(env)
    job = _rerender_with_voiceover(env, out["video_doc_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["byo"] is True
    assert calls == [] and job["result"]["voiceover"] == "skipped"


def _rerender_with_voiceover(env, did):
    doc = env["cust"].get(f"/videos/{did}").json()["doc"]
    doc["scenes"][0]["voiceover"] = "Taste the coast"
    assert env["cust"].put(f"/videos/{did}", json=doc).status_code == 200
    r = env["cust"].post(f"/videos/{did}/render")
    assert r.status_code == 202, r.text
    _drain(env)
    return _job(env, r.json()["job_id"])


def test_house_render_still_uses_house_tts(env, monkeypatch):
    from adpilot.video import tts

    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-house-key")
    keys = []
    monkeypatch.setattr(tts, "_post", lambda url, headers, body, timeout=60:
                        keys.append(headers.get("xi-api-key")) or _mp3())
    out = _create(env, voice="warm")
    assert out["byo"] is False
    _drain(env)
    job = _rerender_with_voiceover(env, out["video_doc_id"])
    assert job["status"] == "succeeded" and job["result"]["voiceover"] == "on"
    assert keys and set(keys) == {"el-house-key"}


def test_assemble_heartbeats_between_ffmpeg_passes(tmp_path):
    """The render job's lease (15 min) is renewed between ffmpeg passes, so a long
    spot is not presumed dead and run twice by another runner."""
    from adpilot.video.assemble import BrandKit, SceneInput, SpotInput, assemble

    beats = []
    spot = SpotInput(scenes=[SceneInput(duration=0.6, text="A"), SceneInput(duration=0.6, text="B")],
                     kit=BrandKit(name="Demo"), aspect="1:1", quality="draft",
                     end_card={"headline": "Hi", "cta": "Go", "duration": 0.6})
    info = assemble(spot, str(tmp_path / "w"), str(tmp_path / "o.mp4"), on_step=lambda: beats.append(1))
    assert info["duration"] > 1.5 and len(beats) >= 5          # 2 scenes + end card + concat + final


def test_other_accounts_assets_are_never_used(env, monkeypatch):
    """Scene stills, start frames and the end-card logo are drawn only from the
    account's own gallery: another tenant's media id is ignored."""
    from adpilot import gallery
    from adpilot.video import pipeline as pl

    png = _png()
    foreign = gallery.save(png, account_id=env["oid"])[0]
    out = _create(env, quality="motion")
    _drain(env)
    did = out["video_doc_id"]
    doc = env["cust"].get(f"/videos/{did}").json()["doc"]
    doc["scenes"][0]["source"] = "image"
    doc["scenes"][0]["asset_id"] = foreign
    doc["end_card"] = {**(doc.get("end_card") or {}), "logo_asset_id": foreign, "duration": 1.0}
    assert env["cust"].put(f"/videos/{did}", json=doc).status_code == 200
    loaded = []
    real = gallery.load_image
    monkeypatch.setattr(gallery, "load_image", lambda i: loaded.append(i) or real(i))
    r = env["cust"].post(f"/videos/{did}/render")
    _drain(env)
    assert _job(env, r.json()["job_id"])["status"] == "succeeded"
    assert foreign not in loaded
    assert pl._start_image({"asset_id": foreign}, env["aid"]) == (None, "image/png")


def test_insufficient_credits_refused_before_any_llm_work(env, monkeypatch):
    from adpilot.api import routes_video  # noqa: F401
    from adpilot.generate import video_director

    e, aid = env["e"], env["aid"]
    left = e.available(aid)
    e.consume_unchecked(aid, left - 10, note="test: leave 10 credits")
    assert e.available(aid) == 10
    called = []
    monkeypatch.setattr(video_director, "direct_video", lambda *a, **k: called.append(1) or {})
    r = env["cust"].post("/video", json={"brand": "demo", "platform": "meta", "duration": 8, "quality": "standard"})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "quota_exceeded"
    assert called == [] and e.available(aid) == 10
    # a motion graphic (2 credits) still fits
    assert env["cust"].post("/video", json={"brand": "demo", "platform": "meta", "duration": 8,
                                            "quality": "motion"}).status_code == 202


def _png() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(buf, format="PNG")
    return buf.getvalue()


def test_long_scene_is_billed_for_the_footage_delivered_not_the_held_frame(env):
    """A 25 s scene reserves two 15 s blocks, but the provider delivers an 8 s clip (the
    rest is a held frame): only one block of generated footage is charged."""
    e, aid, cust = env["e"], env["aid"], env["cust"]
    out = _create(env)
    _drain(env)
    did = out["video_doc_id"]
    doc = cust.get(f"/videos/{did}").json()["doc"]
    doc["scenes"] = doc["scenes"][:1]
    doc["scenes"][0].update(duration=25, prompt="One long slow dolly across the product")
    doc["captions"] = []
    r = cust.put(f"/videos/{did}", json=doc)
    assert r.status_code == 200, r.text
    assert r.json()["estimate"]["credits"] == 60
    before = e.available(aid)
    r = cust.post(f"/videos/{did}/render")
    assert r.json()["credits_reserved"] == 60
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["credits_used"] == 30 and e.available(aid) == before - 30


def test_billable_seconds_unit():
    from adpilot.video.pipeline import _billable_seconds

    assert _billable_seconds({"seconds": 25, "clipSeconds": 8.0}) == 8.25
    assert _billable_seconds({"seconds": 5, "clipSeconds": 4.96}) == 5
    assert _billable_seconds({"seconds": 6}) == 6


def test_video_list_settles_a_render_whose_job_died(env):
    """A job that ends 'failed' without its handler finishing (runner lost on the last
    attempt, wait budget spent) must not leave the spot 'rendering' with credits held."""
    from adpilot import jobs

    e, aid, cust = env["e"], env["aid"], env["cust"]
    before = e.available(aid)
    out = _create(env)
    assert e.available(aid) == before - 30
    rec = jobs.get(out["job_id"], aid)
    jobs._update(rec, status="failed", error="the job runner stopped before the job finished")
    row = [v for v in cust.get("/videos").json()["videos"] if v["docId"] == out["video_doc_id"]][0]
    assert row["status"] == "failed"
    assert e.available(aid) == before                              # reservation released
    cust.get("/videos")                                             # settling twice refunds once
    assert e.available(aid) == before


def test_brand_logo_url_is_used_on_the_spot_through_netguard(monkeypatch, tmp_path):
    """The spot shows the brand's own logo (its logo_url, fetched by the composer's
    netguard-guarded loader), not just the wordmark; a failed fetch falls back."""
    from types import SimpleNamespace

    from PIL import Image

    import adpilot.config as cfg
    from adpilot.generate import compose
    from adpilot.video import pipeline as pl

    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path))
    brand = SimpleNamespace(name="Demo", primary_color="#112233", accent_color="#445566",
                            logo_url="https://cdn.example/logo.png")
    monkeypatch.setattr(cfg, "load_brands", lambda **kw: {"demo": brand})
    asked = []
    monkeypatch.setattr(compose, "_load_logo",
                        lambda url, px, aid=None: asked.append(url) or Image.new("RGBA", (40, 20), (255, 0, 0, 255)))
    kit = pl._brand_kit({"brand": "demo"}, {}, "house")
    assert asked == ["https://cdn.example/logo.png"]
    assert kit.logo_image() is not None and kit.logo_image().size == (40, 20)
    monkeypatch.setattr(compose, "_load_logo", lambda url, px, aid=None: None)
    assert pl._brand_kit({"brand": "demo"}, {}, "house").logo_png is None


def test_a_provider_whose_status_polls_keep_failing_is_abandoned(env, monkeypatch):
    """Polls that keep erroring (5xx) no longer hold the render for the whole wait
    budget: after MAX_POLL_ERRORS the shot falls back (unbilled) and the spot finishes."""
    from adpilot.video import pipeline as pl

    monkeypatch.setattr(pl, "MAX_POLL_ERRORS", 3)
    fal = env["fal"]

    def flaky(method, url, *, headers, json_body=None, timeout=60):
        if method == "GET":
            return 502, "bad gateway"
        return fal(method, url, headers=headers, json_body=json_body, timeout=timeout)

    monkeypatch.setattr(env["vr"], "_http", flaky)
    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _create(env)
    _drain(env, max_ticks=12)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["credits_used"] == 0 and job["result"]["degraded_scenes"]
    assert e.available(aid) == before


def test_concurrent_settlements_refund_a_failed_render_once(env, monkeypatch):
    """Two status reads (or a read and the job) that both see a dead render and both
    read the reservation as 'reserved' before either writes must not both refund it."""
    import copy

    from adpilot import entitlements as ent
    from adpilot.video import pipeline as pl

    e, aid = env["e"], env["aid"]
    before = e.available(aid)
    out = _create(env)
    assert e.available(aid) == before - 30
    rec = pl.get_render(out["render_id"], aid)
    snap = ent.get_reservation(aid, rec["reservationId"])
    monkeypatch.setattr(ent, "get_reservation", lambda a, r: copy.deepcopy(snap))   # both read 'reserved'
    pl._fail(dict(rec), aid, "runner lost")
    pl._fail(dict(rec), aid, "runner lost")
    assert e.available(aid) == before


# --------------------------------------------------------------------------- #
# Live-store numbers + clean failure messages (CEO report: "Eșuat: TypeError: list
# indices must be integers or slices, not float" on a storyboard -> render)
# --------------------------------------------------------------------------- #
def _as_convex_numbers(v):
    """What the Convex store hands back: every JSON number is a float64, so an int
    written as ``0`` is read as ``0.0`` (bools stay bools)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return float(v)
    if isinstance(v, dict):
        return {k: _as_convex_numbers(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_as_convex_numbers(x) for x in v]
    return v


_floatify = _as_convex_numbers


class _FloatStore:
    """Every record read or written comes back with ints turned into floats."""

    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def put_record(self, collection, rid, data, account_id):
        return _floatify(self._inner.put_record(collection, rid, data, account_id))

    def get_record(self, collection, rid, account_id):
        return _floatify(self._inner.get_record(collection, rid, account_id))


def test_render_survives_ints_stored_as_floats(env, monkeypatch):
    """Regression: a render record read back with index 0.0 / seconds 3.0 / attempt
    counts as floats must still pick its scene and assemble (TypeError: list indices
    must be integers or slices, not float)."""
    from adpilot.video import pipeline as pl

    real = pl._store
    monkeypatch.setattr(pl, "_store", lambda: _FloatStore(real()))
    out = _create(env)
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["degraded_scenes"] == []
    assert len(env["fal"].submits()) == out["shots_to_generate"]


@pytest.fixture
def convex_numbers(monkeypatch):
    from adpilot.store.jsonstore import JSONStore

    for name in ("get_record", "list_records", "list_all_records", "get_counters"):
        orig = getattr(JSONStore, name)
        monkeypatch.setattr(JSONStore, name,
                            (lambda o: lambda self, *a, **k: _as_convex_numbers(o(self, *a, **k)))(orig))


def test_storyboard_render_and_rerender_work_when_the_store_returns_floats(env, convex_numbers):
    """Regression: the shot plan's scene ``index`` came back from Convex as 0.0 and
    ``doc["scenes"][0.0]`` failed every render with generated footage."""
    e, aid, cust = env["e"], env["aid"], env["cust"]
    r = cust.post("/video", json={"brand": "demo", "platform": "meta", "duration": 8, "aspect": "9:16",
                                  "quality": "draft", "render": False})
    assert r.status_code == 200, r.text
    did = r.json()["video_doc_id"]
    before = e.available(aid)
    r = cust.post(f"/videos/{did}/render")
    assert r.status_code == 202, r.text
    j = r.json()
    assert j["shots_to_generate"] >= 2
    _drain(env)
    job = _job(env, j["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["credits_used"] == j["credits_reserved"] and not job["result"]["degraded_scenes"]
    assert e.available(aid) == before - j["credits_reserved"]
    # re-render after editing one scene's prompt: only that scene is generated
    cur = cust.get(f"/videos/{did}").json()["doc"]
    cur["scenes"][-1]["prompt"] = "The product on a marble table, slow push-in"
    assert cust.put(f"/videos/{did}", json=cur).status_code == 200
    r = cust.post(f"/videos/{did}/render")
    assert r.status_code == 202 and r.json()["shots_to_generate"] == 1, r.text
    _drain(env)
    assert _job(env, r.json()["job_id"])["status"] == "succeeded"
    d = cust.get(f"/videos/{did}").json()
    assert d["render"]["status"] == "succeeded" and d["meta"]["status"] == "ready"


def test_scene_lookup_tolerates_float_indices_and_missing_scenes():
    from adpilot.video import pipeline as pl

    doc = {"scenes": [{"sid": "a", "prompt": "one"}, {"sid": "b", "prompt": "two"}, {"prompt": "three"}]}
    assert pl._scene_of(doc, {"sid": "b", "index": 0.0})["prompt"] == "two"      # by sid first
    assert pl._scene_of(doc, {"sid": "i2", "index": 2.0})["prompt"] == "three"   # unnamed scene
    assert pl._scene_of(doc, {"sid": "gone", "index": 1.0})["prompt"] == "two"   # float index
    assert pl._scene_of(doc, {"sid": "gone", "index": 7.0}) is None
    assert pl._scene_of(doc, {"sid": "gone", "index": "x"}) is None
    assert pl._scene_of(doc, {"sid": "gone", "index": float("nan")}) is None
    assert pl._as_int(3.0) == 3 and pl._as_int("2") == 2 and pl._as_int(True) == -1


def test_an_unexpected_render_error_never_reaches_the_person(env, monkeypatch, caplog):
    """A crash inside the render is logged with its traceback on the server; the job,
    the render, the video list and the editor show a plain sentence with a message
    code, and the reserved credits are all returned."""
    import logging

    import adpilot.video.pipeline as pl

    e, aid, cust = env["e"], env["aid"], env["cust"]
    before = e.available(aid)

    def boom(*a, **k):
        raise TypeError("list indices must be integers or slices, not float")

    monkeypatch.setattr(pl, "_assemble_and_store", boom)
    out = _create(env)
    assert e.available(aid) == before - out["credits_reserved"]      # a draft render, at the current weight
    with caplog.at_level(logging.WARNING, logger="adpilot.video.pipeline"):
        _drain(env, max_ticks=80)
    job = _job(env, out["job_id"])
    assert job["status"] == "failed"
    d = cust.get(f"/videos/{out['video_doc_id']}").json()
    row = [v for v in cust.get("/videos").json()["videos"] if v["docId"] == out["video_doc_id"]][0]
    shown = [job["error"], d["render"]["error"], d["meta"]["error"], row["error"]]
    for text in shown:
        assert "TypeError" not in text and "list indices" not in text and "float" not in text, text
    assert job["error"] == pl.ERROR_MESSAGES[pl.ERR_RENDER_FAILED]     # no "PermanentError:" prefix
    assert cust.get(f"/jobs/{out['job_id']}").json()["error"] == pl.ERROR_MESSAGES[pl.ERR_RENDER_FAILED]
    assert d["render"]["error"] == pl.ERROR_MESSAGES[pl.ERR_RENDER_FAILED]
    assert d["render"]["error_code"] == d["meta"]["errorCode"] == row["errorCode"] == "render_failed"
    assert e.available(aid) == before                              # every reserved credit is back
    assert "list indices must be integers" in caplog.text           # the detail is in the server log
    # a new render clears the old failure
    monkeypatch.undo()
    monkeypatch.setattr(env["vr"], "_http", env["fal"])
    r = cust.post(f"/videos/{out['video_doc_id']}/render")
    assert r.status_code == 202, r.text
    row = [v for v in cust.get("/videos").json()["videos"] if v["docId"] == out["video_doc_id"]][0]
    assert row["status"] == "rendering" and row["error"] is None and row["errorCode"] is None


def test_a_raw_error_stored_by_an_older_release_is_shown_clean(env):
    """Renders that already failed with the raw TypeError (before this fix) read back
    as the plain sentence, in the editor and in the list."""
    from adpilot.video import pipeline as pl

    aid, cust = env["aid"], env["cust"]
    out = _create(env)
    raw = "TypeError: list indices must be integers or slices, not float"
    rec = pl.get_render(out["render_id"], aid)
    pl._save({**rec, "status": "failed", "error": raw}, aid)
    pl._put_meta(aid, rec["doc"], status="failed", error=raw)
    d = cust.get(f"/videos/{out['video_doc_id']}").json()
    row = [v for v in cust.get("/videos").json()["videos"] if v["docId"] == out["video_doc_id"]][0]
    for text in (d["render"]["error"], d["meta"]["error"], row["error"]):
        assert text == pl.ERROR_MESSAGES[pl.ERR_RENDER_FAILED]
    assert d["render"]["error_code"] == row["errorCode"] == "render_failed"


def test_public_error_unit():
    from adpilot.video import pipeline as pl

    failed, slow = pl.ERROR_MESSAGES["render_failed"], pl.ERROR_MESSAGES["render_timeout"]
    assert pl.public_error("TypeError: list indices must be integers or slices, not float") == failed
    assert pl.public_error("adpilot.store.records.RecordError: boom") == failed
    assert pl.public_error("PermanentError: the house spend ceiling is reached") == "the house spend ceiling is reached"
    assert pl.public_error("PermanentError: KeyError: 'x'") == failed
    assert pl.public_error("the job waited too long") == slow
    assert pl.public_error("the job runner stopped before the job finished") == \
        "the job runner stopped before the job finished"
    assert pl.public_error("") is None and pl.public_error(None) is None
    assert pl.error_code("ZeroDivisionError: division by zero") == "render_failed"
    assert pl.error_code("PermanentError: the job waited too long") == "render_timeout"
    assert pl.error_code(failed) == "render_failed"
    assert pl.error_code("the presenter photo is gone") is None
    from adpilot import jobs
    assert pl.error_code(jobs.FAILED_MESSAGE) == pl.error_code(jobs.RETRY_MESSAGE) == "render_failed"
