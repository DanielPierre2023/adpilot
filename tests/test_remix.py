"""Ad remix: a static remix of an own picture, a clone of a reference video the customer
confirms the rights to, and a restyle of an own clip — three house engines, credits per
mode, plan gates, the rights confirmation and the Compliance gate before any credit moves.

All provider HTTP is mocked (video_router._http / _http_bytes, the result fetch)."""
from __future__ import annotations

import json

import pytest

from tests.test_presenter_casting import _set_plan
from tests.test_video_pipeline import FakeWaveSpeed, _clip, _drain, _job, _png, env  # noqa: F401

PROMPT = "Same ad, but for our new oat milk: swap the product, keep the pacing, warm morning light."
VENDOR_WORDS = ("wavespeed", "nano", "banana", "copycat", "wan-", "alibaba", "google/", "bytedance")


class RemixWaveSpeed(FakeWaveSpeed):
    """Uploads (pictures, videos), one prediction per submit, polls to completion."""

    def __init__(self, *, refuse=(), fail_polls=(), pending=0):
        super().__init__()
        self.refuse, self.fail_polls, self.pending, self.n = set(refuse), set(fail_polls), pending, 0

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert url.startswith("https://api.wavespeed.ai/api/v3/"), url
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        path = url.rsplit("/api/v3/", 1)[1]
        if method == "POST":
            if path in self.refuse:
                return 400, {"code": 400, "message": "unsupported input"}
            self.n += 1
            kind = "img" if path.endswith("/edit") else "vid"
            return 200, {"code": 200, "data": {"id": f"pred-{kind}-{self.n:04d}", "status": "created"}}
        rid = path.split("predictions/")[1].split("/")[0]
        self.polls += 1
        if self.polls <= self.pending:
            return 200, {"code": 200, "data": {"status": "processing", "outputs": []}}
        if rid in self.fail_polls:
            return 200, {"code": 200, "data": {"status": "failed", "error": "wavespeed model error", "outputs": []}}
        ext = "png" if "img" in rid else "mp4"
        return 200, {"code": 200, "data": {"status": "completed",
                                           "outputs": [f"https://cdn.wavespeed.example/{rid}.{ext}"]}}


def _remix_env(env, monkeypatch, ws):
    from adpilot.video import remix

    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("ADPILOT_RATE_REMIX_PER_MIN", "1000")
    monkeypatch.setenv("ADPILOT_RATE_UPLOAD_VIDEO_PER_MIN", "1000")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    monkeypatch.setattr(remix, "_fetch", lambda url: _png() if url.endswith(".png") else (_clip() if url else b""))


def _upload(c, data=None, ctype="video/mp4"):
    return c.post("/media/upload-video", content=data if data is not None else _clip(),
                  headers={"content-type": ctype})


def _no_vendor(text: str) -> None:
    low = text.lower()
    for w in VENDOR_WORDS:
        assert w not in low, w


# --------------------------------------------------------------------------- #
# provider shapes (verified against the aggregator's docs, Dec 2026)
# --------------------------------------------------------------------------- #
def test_image_edit_submit_uploads_the_pictures_and_sends_the_documented_body(monkeypatch):
    from adpilot.providers import video_router as vr

    ws = RemixWaveSpeed()
    monkeypatch.setattr(vr, "_http", ws)
    monkeypatch.setattr(vr, "_http_bytes", ws.upload)
    p = vr.get_provider("wavespeed")
    assert p.image_edit_model() == "google/nano-banana-3/edit"
    sub = p.submit_image_edit([(_png(), "image/png"), (_png(), "image/png")], PROMPT, "house-ws-key", aspect="4:5")
    assert [u["mime"] for u in ws.ups] == ["image/png", "image/png"]
    c = ws.calls[0]
    assert c["url"] == "https://api.wavespeed.ai/api/v3/google/nano-banana-3/edit"
    assert c["body"] == {"images": ["https://d2p7pge43lyniu.cloudfront.net/f1", "https://d2p7pge43lyniu.cloudfront.net/f2"],
                         "prompt": PROMPT, "resolution": "2k", "output_format": "png", "aspect_ratio": "4:5"}
    assert sub.ref == "pred-img-0001" and sub.model == "google/nano-banana-3/edit"
    # price: 2k + one reference picture; the override wins; an unknown aspect follows the input
    assert p.image_edit_cost_usd("2k", 2) == 0.08 and p.image_edit_cost_usd("4k", 1) == 0.145
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_USD", "0.2")
    assert p.image_edit_cost_usd("2k", 3) == 0.2
    p.submit_image_edit([(_png(), "image/png")], PROMPT, "house-ws-key", aspect="7:3")
    assert "aspect_ratio" not in ws.calls[1]["body"]
    with pytest.raises(vr.ProviderRejected):
        p.submit_image_edit([], PROMPT, "house-ws-key")
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL", "none")
    assert p.image_edit_model() == ""
    with pytest.raises(vr.ProviderRejected):
        p.submit_image_edit([(_png(), "image/png")], PROMPT, "house-ws-key")


def test_clone_submit_sends_the_reference_video_script_and_product_pictures(monkeypatch):
    from adpilot.providers import video_router as vr

    ws = RemixWaveSpeed()
    monkeypatch.setattr(vr, "_http", ws)
    monkeypatch.setattr(vr, "_http_bytes", ws.upload)
    p = vr.get_provider("wavespeed")
    assert p.clone_model() == "wavespeed-ai/copycat/clone"
    sub = p.submit_clone(_clip(), PROMPT, "house-ws-key", script="Meet the new oat milk.", seconds=30,
                         resolution="1080p", aspect="16:9", language="German",
                         reference_images=[(_png(), "image/png")])
    assert [u["mime"] for u in ws.ups] == ["video/mp4", "image/png"]
    body = ws.calls[0]["body"]
    assert ws.calls[0]["url"] == "https://api.wavespeed.ai/api/v3/wavespeed-ai/copycat/clone"
    assert body == {"reference_videos": ["https://d2p7pge43lyniu.cloudfront.net/f1"], "duration": 30,
                    "resolution": "1080p", "aspect_ratio": "16:9", "captions": True, "prompt": PROMPT,
                    "script": "Meet the new oat milk.", "language": "German",
                    "reference_images": ["https://d2p7pge43lyniu.cloudfront.net/f2"]}
    assert sub.seconds == 30
    # list prices step at 8 / 15 / 30 / 60 s; a duration in between is charged at the next step up
    assert p.clone_cost_usd(8, "480p") == 1.10 and p.clone_cost_usd(15, "720p") == 2.20
    assert p.clone_cost_usd(20, "1080p") == 6.70 and p.clone_cost_usd(60, "1080p") == 12.70
    assert p.clone_cost_usd(3, "720p") == 1.50 and p.clone_cost_usd(90, "720p") == 6.70     # clamped 8..60
    monkeypatch.setenv("ADPILOT_WAVESPEED_CLONE_USD", "0.1")
    assert p.clone_cost_usd(15, "720p") == 1.5
    with pytest.raises(vr.ProviderRejected):
        p.submit_clone(_clip(), "", "house-ws-key")                        # neither prompt nor script
    with pytest.raises(vr.ProviderRejected):
        p.submit_clone(b"", PROMPT, "house-ws-key")


def test_video_edit_submit_keeps_the_source_audio_unless_asked_otherwise(monkeypatch):
    from adpilot.providers import video_router as vr

    ws = RemixWaveSpeed()
    monkeypatch.setattr(vr, "_http", ws)
    monkeypatch.setattr(vr, "_http_bytes", ws.upload)
    p = vr.get_provider("wavespeed")
    assert p.restyle_model() == "alibaba/wan-3.0/video-edit"
    p.submit_video_edit(_clip(), "Make it a hand-drawn watercolour.", "house-ws-key", resolution="720p")
    body = ws.calls[0]["body"]
    assert ws.calls[0]["url"] == "https://api.wavespeed.ai/api/v3/alibaba/wan-3.0/video-edit"
    assert body == {"prompt": "Make it a hand-drawn watercolour.", "video": "https://d2p7pge43lyniu.cloudfront.net/f1",
                    "resolution": "720p", "generate_audio": False, "enable_prompt_expansion": False}
    p.submit_video_edit(_clip(), "x", "house-ws-key", seconds=5, resolution="1080p", keep_audio=False)
    assert ws.calls[1]["body"]["generate_audio"] is True and ws.calls[1]["body"]["duration"] == 5
    # billed seconds = input (<= 15) + output (= input when not asked); unknown input = 15 s
    assert p.restyle_cost_usd(5, 0, "720p") == 1.0 and p.restyle_cost_usd(15, 15, "1080p") == 6.0
    assert p.restyle_cost_usd(0, 0, "480p") == 1.5 and p.restyle_cost_usd(40, 10, "720p") == 2.5
    monkeypatch.setenv("ADPILOT_WAVESPEED_RESTYLE_MODEL", "../evil")
    assert p.restyle_model() == ""


# --------------------------------------------------------------------------- #
# the flows
# --------------------------------------------------------------------------- #
def test_static_remix_edits_an_own_picture_for_three_credits(env, monkeypatch):
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    e, aid, c, ws = env["e"], env["aid"], env["cust"], RemixWaveSpeed()
    img_id, _ = gallery.save(_png(), account_id=aid)
    ref_id, _ = gallery.save(_png(), account_id=aid)
    other_id, _ = gallery.save(_png(), account_id=env["oid"])
    body = {"brand": "demo", "image_id": img_id, "prompt": PROMPT, "aspect": "4:5", "ref_image_ids": [ref_id]}
    # not configured: 503 with a stable code, and the catalog says so
    r = c.post("/remix/static", json=body)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "remix_unavailable"
    assert c.get("/remix/runs").json()["catalog"]["static"]["available"] is False
    _remix_env(env, monkeypatch, ws)
    cat = c.get("/remix/runs").json()["catalog"]
    assert cat["static"] == {"in_plan": True, "available": True, "max_refs": 4, "credits": 3,
                             "aspects": ["1:1", "4:5", "9:16", "16:9", "3:4", "4:3"]}
    assert cat["clone"]["credits_per_15s"] == 55 and cat["clone"]["credits_hd_per_15s"] == 80
    assert cat["restyle"]["credits_per_15s"] == 65 and cat["restyle"]["credits_hd_per_15s"] == 130
    _no_vendor(json.dumps(cat))
    before = e.available(aid)
    assert c.post("/remix/static", json={**body, "image_id": other_id}).status_code == 404
    assert c.post("/remix/static", json={**body, "ref_image_ids": [other_id]}).status_code == 404
    assert env["other"].post("/remix/static", json=body).status_code == 404       # not their picture
    r = c.post("/remix/static", json=body)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["status"] == "queued" and out["credits"] == 3 and out["mode"] == "static"
    assert out["compliance"]["blocked"] is False and out["rights_confirmed"] is True
    assert e.available(aid) == before - 3
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded", j
    res = j["result"]
    assert res["status"] == "ready" and res["credits"] == 3 and res["result"]["kind"] == "image"
    assert e.available(aid) == before - 3
    # the engine got the picture AND the reference, the prompt and the aspect
    assert [u["mime"] for u in ws.ups] == ["image/png", "image/png"]
    assert ws.calls[0]["body"]["aspect_ratio"] == "4:5" and len(ws.calls[0]["body"]["images"]) == 2
    # the result is in the account's gallery, AI-marked as an edit of own media
    data = gallery.load_image(res["result"]["id"])
    assert data and digital_source_type(data) == "compositeSynthetic"
    assert gallery.owner_of(res["result"]["id"]) == aid
    assert c.get(res["result"]["url"]).status_code == 200
    assert env["other"].get(res["result"]["url"]).status_code == 404
    lst = c.get("/remix/runs?brand=demo").json()
    assert [x["id"] for x in lst["runs"]] == [res["id"]]
    assert env["other"].get("/remix/runs").json()["runs"] == []
    _no_vendor(json.dumps(lst) + json.dumps(j))
    # hide it; the picture stays
    assert c.delete(f"/remix/runs/{res['id']}").json()["deleted"] is True
    assert c.get("/remix/runs").json()["runs"] == []
    assert gallery.load_image(res["result"]["id"])
    assert env["other"].delete(f"/remix/runs/{res['id']}").status_code == 404


def test_clone_needs_an_uploaded_reference_and_the_rights_confirmation(env, monkeypatch):
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    e, aid, c, ws = env["e"], env["aid"], env["cust"], RemixWaveSpeed(pending=1)
    _remix_env(env, monkeypatch, ws)
    # the upload: raw MP4 only, size-capped, owner-served
    assert _upload(c, ctype="text/plain").status_code == 415
    assert _upload(c, b"not a video at all, just text that is long enough to pass the size check......").status_code == 400
    monkeypatch.setattr("adpilot.video.remix.VIDEO_UPLOAD_MAX_BYTES", 2000)
    assert _upload(c).status_code == 413
    monkeypatch.setattr("adpilot.video.remix.VIDEO_UPLOAD_MAX_BYTES", 32 * 1024 * 1024)
    up = _upload(c)
    assert up.status_code == 200, up.text
    up = up.json()
    assert up["url"] == f"/video/file/{up['id']}" and up["bytes"] == len(_clip()) and 7.5 <= up["seconds"] <= 8.5
    assert c.get(up["url"]).status_code == 200 and env["other"].get(up["url"]).status_code == 404
    prod_id, _ = gallery.save(_png(), account_id=aid)
    body = {"brand": "demo", "video_id": up["id"], "prompt": PROMPT, "script": "Meet the new oat milk.",
            "seconds": 30, "hd": False, "aspect": "9:16", "ref_image_ids": [prod_id], "language": "de"}
    before = e.available(aid)
    # without the rights confirmation nothing moves
    r = c.post("/remix/clone", json=body)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "rights_required"
    assert r.headers["x-adpilot-code"] == "rights_required" and e.available(aid) == before
    assert c.post("/remix/clone", json={**body, "rights_confirmed": True, "video_id": "n0tmyv1de0"}).status_code == 404
    assert env["other"].post("/remix/clone", json={**body, "rights_confirmed": True}).status_code == 404
    r = c.post("/remix/clone", json={**body, "rights_confirmed": True})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits"] == 110 and out["seconds"] == 30 and out["rights_confirmed"] is True   # 2 blocks x 55
    assert e.available(aid) == before - 110
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded", j
    res = j["result"]
    assert res["status"] == "ready" and res["credits"] == 110 and res["result"]["kind"] == "video"
    sent = ws.calls[0]["body"]
    assert sent["reference_videos"] == ["https://d2p7pge43lyniu.cloudfront.net/f1"] and sent["duration"] == 30
    assert sent["resolution"] == "720p" and sent["script"] == "Meet the new oat milk." and sent["language"] == "German"
    assert sent["reference_images"] == ["https://d2p7pge43lyniu.cloudfront.net/f2"]
    assert ws.polls == 2                                               # one pending, then done
    data = gallery.load_video(res["result"]["id"])
    assert data and digital_source_type(data) == "trainedAlgorithmicMedia"   # new synthetic footage
    assert c.get(res["result"]["url"]).status_code == 200
    assert env["other"].get(res["result"]["url"]).status_code == 404
    _no_vendor(json.dumps(j))
    # HD clone: 80 credits per block
    r = c.post("/remix/clone", json={**body, "rights_confirmed": True, "hd": True, "seconds": 15})
    assert r.status_code == 202 and r.json()["credits"] == 80


def test_restyle_bills_per_block_and_releases_the_credits_when_the_engine_fails(env, monkeypatch):
    e, aid, c = env["e"], env["aid"], env["cust"]
    ws = RemixWaveSpeed(fail_polls={"pred-vid-0001"})
    _remix_env(env, monkeypatch, ws)
    up = _upload(c).json()
    body = {"brand": "demo", "video_id": up["id"], "prompt": "Make it a hand-drawn watercolour, keep the product.",
            "hd": True, "keep_audio": True, "rights_confirmed": True}
    before = e.available(aid)
    r = c.post("/remix/restyle", json=body)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits"] == 130 and e.available(aid) == before - 130
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "failed"
    run = c.get("/remix/runs").json()["runs"][0]
    assert run["status"] == "failed" and run["credits"] == 0 and run["result"] is None
    assert "wavespeed" not in (run["error"] or "").lower() and "model error" not in (run["error"] or "")
    assert e.available(aid) == before                                   # released
    sent = ws.calls[0]["body"]
    assert sent["video"] == "https://d2p7pge43lyniu.cloudfront.net/f1" and sent["resolution"] == "1080p"
    assert sent["generate_audio"] is False and "duration" not in sent   # as long as the clip, own audio kept
    # the house spend was recorded at the submit: (8 s in + 8 s out) x 0.20
    assert float(e._counters(aid).get("houseSpendUsd") or 0) == pytest.approx(3.2, abs=0.01)
    # a second one succeeds: 65 credits, a shorter output, new audio
    ws2 = RemixWaveSpeed()
    monkeypatch.setattr(env["vr"], "_http", ws2)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws2.upload)
    r = c.post("/remix/restyle", json={**body, "hd": False, "seconds": 5, "keep_audio": False})
    assert r.status_code == 202 and r.json()["credits"] == 65
    _drain(env)
    assert _job(env, r.json()["job_id"])["status"] == "succeeded"
    assert ws2.calls[0]["body"]["duration"] == 5 and ws2.calls[0]["body"]["generate_audio"] is True
    assert c.post("/remix/restyle", json={**body, "seconds": 1}).status_code == 422


def test_the_compliance_gate_refuses_blocked_text_before_any_credit_moves(env, monkeypatch):
    from adpilot import gallery

    e, aid, c, ws = env["e"], env["aid"], env["cust"], RemixWaveSpeed()
    _remix_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    assert c.put("/memory/demo", json={"banned_words": ["cheap"]}).status_code == 200
    before = e.available(aid)
    # the brand's own banned word
    r = c.post("/remix/static", json={"brand": "demo", "image_id": img_id, "prompt": "Make it look cheap and fun."})
    assert r.status_code == 422, r.text
    d = r.json()["detail"]
    assert d["code"] == "compliance_blocked" and r.headers["x-adpilot-code"] == "compliance_blocked"
    assert any(i["id"] == "brand.banned_words" for i in d["issues"])
    # a personal-attributes claim (every network rejects it)
    r = c.post("/remix/static", json={"brand": "demo", "image_id": img_id,
                                      "prompt": "Headline: are you depressed? This tea fixes it."})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "compliance_blocked"
    # a clone's script is checked too
    up = _upload(c).json()
    r = c.post("/remix/clone", json={"brand": "demo", "video_id": up["id"], "prompt": "same ad, our product",
                                     "script": "Our cheap new range.", "rights_confirmed": True})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "compliance_blocked"
    assert e.available(aid) == before and c.get("/remix/runs").json()["runs"] == [] and ws.calls == []
    # a medium issue (a superlative) is a warning in the record, not a refusal
    r = c.post("/remix/static", json={"brand": "demo", "image_id": img_id,
                                      "prompt": "The world's best oat milk, same scene."})
    assert r.status_code == 202 and r.json()["compliance"]["blocked"] is False
    assert r.json()["compliance"]["issues"][0]["severity"] == "low"


def test_plans_gate_each_remix_mode(env, monkeypatch):
    from adpilot import gallery

    aid, c, ws = env["aid"], env["cust"], RemixWaveSpeed()
    _remix_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    up = _upload(c).json()
    static = {"brand": "demo", "image_id": img_id, "prompt": PROMPT}
    clone = {"brand": "demo", "video_id": up["id"], "prompt": PROMPT, "rights_confirmed": True}
    restyle = {"brand": "demo", "video_id": up["id"], "prompt": PROMPT, "rights_confirmed": True}
    _set_plan(env, "creator")                      # static yes; clone and restyle no
    cat = c.get("/remix/runs").json()["catalog"]
    assert (cat["static"]["in_plan"], cat["clone"]["in_plan"], cat["restyle"]["in_plan"]) == (True, False, False)
    assert c.post("/remix/static", json=static).status_code == 202
    for path, body in (("/remix/clone", clone), ("/remix/restyle", restyle)):
        r = c.post(path, json=body)
        assert r.status_code == 402 and r.headers["x-adpilot-code"] == "not_in_plan", r.text
    _set_plan(env, "free")
    r = c.post("/remix/static", json=static)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "not_in_plan"
    _set_plan(env, "business")
    assert c.post("/remix/clone", json=clone).status_code == 202
    # a viewer may look but not start; another account's brand is unknown
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    import re as _re

    import adpilot.email

    sent: list = []
    monkeypatch.setattr(adpilot.email, "send", lambda to, subject, text, **k: sent.append(text) or True)
    inv = c.post("/account/invites", json={"email": "v@x.com", "role": "viewer"})
    assert inv.status_code == 200, inv.text
    m = _re.search(r"/app#invite=([A-Za-z0-9_-]+)", sent[-1])
    assert m, sent
    v = TestClient(app)
    assert v.post("/auth/invite/accept", json={"token": m.group(1), "password": "password1",
                                               "name": "Vee"}).status_code == 200
    assert v.get("/remix/runs").status_code == 200
    assert v.post("/remix/static", json=static).status_code == 403
    assert env["other"].post("/remix/static", json={**static, "brand": "demo"}).status_code == 404
