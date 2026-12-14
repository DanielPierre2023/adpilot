"""The cartoon style pack: cartoon stills of own pictures (2 credits, two house edit engines
in failover, the Free plan's watermarked trial) and brand mascots (a one-time fee, a base
picture plus poses on the character model, per-brand limits), both behind the Compliance
gate. All provider HTTP is mocked (video_router._http / _http_bytes, the result fetch)."""
from __future__ import annotations

import io
import json

import pytest

from tests.test_presenter_casting import _set_plan
from tests.test_remix import VENDOR_WORDS, _no_vendor
from tests.test_video_pipeline import FakeWaveSpeed, _drain, _job, _png, env  # noqa: F401

PRIMARY = "google/nano-banana-3/edit"
FALLBACK = "bytedance/seedream-v5.5/edit"
MASCOT = "ideogram-ai/ideogram-character"
PORTRAIT = "google/nano-banana-3/text-to-image"


class CartoonWaveSpeed(FakeWaveSpeed):
    """Uploads, one prediction per submit (an id that names the model), polls to completion."""

    def __init__(self, *, refuse=(), fail=(), pending=0):
        super().__init__()
        self.refuse, self.fail, self.pending, self.n = set(refuse), set(fail), pending, 0
        self.by_id: dict[str, str] = {}

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert url.startswith("https://api.wavespeed.ai/api/v3/"), url
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        path = url.rsplit("/api/v3/", 1)[1]
        if method == "POST":
            if path in self.refuse:
                return 400, {"code": 400, "message": "unsupported input"}
            self.n += 1
            rid = f"pred{self.n:04d}"
            self.by_id[rid] = path
            return 200, {"code": 200, "data": {"id": rid, "status": "created"}}
        rid = path.split("predictions/")[1].split("/")[0]
        self.polls += 1
        if self.polls <= self.pending:
            return 200, {"code": 200, "data": {"status": "processing", "outputs": []}}
        if self.by_id.get(rid) in self.fail:
            return 200, {"code": 200, "data": {"status": "failed", "error": "wavespeed model error", "outputs": []}}
        return 200, {"code": 200, "data": {"status": "completed", "outputs": [f"https://cdn.wavespeed.example/{rid}.png"]}}

    def posts(self):
        return [c["url"].rsplit("/api/v3/", 1)[1] for c in self.calls if c["method"] == "POST"]


def _cartoon_env(env, monkeypatch, ws):
    from adpilot.video import cartoon

    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("ADPILOT_RATE_CARTOON_PER_MIN", "1000")
    monkeypatch.setenv("ADPILOT_RATE_CAST_PER_MIN", "1000")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    monkeypatch.setattr(cartoon, "_fetch", lambda url: _big_png() if url else b"")


def _big_png() -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (400, 400), (240, 240, 240)).save(buf, format="PNG")
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# provider shapes (verified against the aggregator's docs, Dec 2026)
# --------------------------------------------------------------------------- #
def test_edit_models_and_the_character_model_send_the_documented_bodies(monkeypatch):
    from adpilot.providers import video_router as vr

    ws = CartoonWaveSpeed()
    monkeypatch.setattr(vr, "_http", ws)
    monkeypatch.setattr(vr, "_http_bytes", ws.upload)
    p = vr.get_provider("wavespeed")
    assert p.image_edit_fallback_model() == FALLBACK and p.mascot_model() == MASCOT
    # the failover edit model takes the same body as the first one
    sub = p.submit_image_edit([(_png(), "image/png"), (_png(), "image/png")], "redraw it", "house-ws-key",
                              aspect="4:5", resolution="2k", model=p.image_edit_fallback_model())
    assert sub.model == FALLBACK and sub.ref == "pred0001"
    assert ws.calls[-1]["url"].endswith("/" + FALLBACK)
    assert ws.calls[-1]["body"] == {"images": ["https://d2p7pge43lyniu.cloudfront.net/f1",
                                               "https://d2p7pge43lyniu.cloudfront.net/f2"],
                                    "prompt": "redraw it", "resolution": "2k", "output_format": "png",
                                    "aspect_ratio": "4:5"}
    # the character model: one reference picture, a style, a speed, a format
    sub = p.submit_mascot(_png(), "the same character, waving", "house-ws-key", style="Fiction")
    assert sub.model == MASCOT
    assert ws.calls[-1]["body"] == {"prompt": "the same character, waving", "image": "https://d2p7pge43lyniu.cloudfront.net/f3",
                                    "style": "Fiction", "rendering_speed": "Default", "aspect_ratio": "1:1"}
    with pytest.raises(vr.ProviderRejected):
        p.submit_mascot(b"", "x", "house-ws-key")
    # list prices and the overrides
    assert p.image_edit_fallback_cost_usd("2k", 1) == 0.0409 and p.image_edit_fallback_cost_usd("3k", 10) == 0.1511
    assert p.mascot_cost_usd() == 0.15 and p.mascot_cost_usd("Turbo") == 0.10 and p.mascot_cost_usd("Quality") == 0.20
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_USD", "0.02")
    monkeypatch.setenv("ADPILOT_WAVESPEED_MASCOT_USD", "0.12")
    assert p.image_edit_fallback_cost_usd("3k", 10) == 0.02 and p.mascot_cost_usd("Quality") == 0.12
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_MODEL", "none")
    monkeypatch.setenv("ADPILOT_WAVESPEED_MASCOT_MODEL", "off")
    assert p.image_edit_fallback_model() == "" and p.mascot_model() == ""
    with pytest.raises(vr.ProviderRejected):
        p.submit_mascot(_png(), "x", "house-ws-key")
    monkeypatch.setenv("ADPILOT_WAVESPEED_MASCOT_MODEL", "acme/character v2")        # not a model id
    assert p.mascot_model() == ""


# --------------------------------------------------------------------------- #
# cartoon stills
# --------------------------------------------------------------------------- #
def test_a_cartoon_still_redraws_an_own_picture_for_two_credits(env, monkeypatch):
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CartoonWaveSpeed()
    img_id, _ = gallery.save(_png(), account_id=aid)
    other_id, _ = gallery.save(_png(), account_id=env["oid"])
    body = {"brand": "demo", "image_id": img_id, "style": "comic", "prompt": "keep the mug red", "aspect": "1:1"}
    r = c.post("/cartoon/stills", json=body)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "cartoon_unavailable"
    assert c.get("/cartoon/runs").json()["catalog"]["available"] is False
    _cartoon_env(env, monkeypatch, ws)
    cat = c.get("/cartoon/runs").json()["catalog"]
    assert cat["in_plan"] is True and cat["available"] is True and cat["credits"] == 2 and cat["trial"] is None
    assert cat["watermark"] is False and "comic" in cat["styles"] and len(cat["styles"]) == 9
    assert cat["mascots"] == {"in_plan": True, "limit_per_brand": 3, "credits": 11, "available": True, "poses": 4,
                              "styles": ["Fiction", "Auto"]}
    _no_vendor(json.dumps(cat))
    before = e.available(aid)
    assert c.post("/cartoon/stills", json={**body, "image_id": other_id}).status_code == 404
    assert c.post("/cartoon/stills", json={**body, "style": "oilpaint"}).status_code == 422
    assert env["other"].post("/cartoon/stills", json=body).status_code == 404          # not their picture
    r = c.post("/cartoon/stills", json=body)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["status"] == "queued" and out["credits"] == 2 and out["style"] == "comic" and out["watermark"] is False
    assert e.available(aid) == before - 2
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded", j
    res = j["result"]
    assert res["status"] == "ready" and res["credits"] == 2 and res["result"]["kind"] == "image"
    assert e.available(aid) == before - 2
    # the first engine drew it from the picture, the style text and the customer's note
    assert ws.posts() == [PRIMARY]
    sent = ws.calls[0]["body"]
    assert len(sent["images"]) == 1 and sent["aspect_ratio"] == "1:1" and sent["resolution"] == "2k"
    assert "comic-book" in sent["prompt"] and "keep the mug red" in sent["prompt"] and "mascot" not in sent["prompt"]
    # the result is in the account's gallery, AI-marked as an edit of own media, no watermark
    data = gallery.load_image(res["result"]["id"])
    assert data and digital_source_type(data) == "compositeSynthetic"
    assert gallery.owner_of(res["result"]["id"]) == aid
    assert c.get(res["result"]["url"]).status_code == 200
    assert env["other"].get(res["result"]["url"]).status_code == 404
    lst = c.get("/cartoon/runs?brand=demo").json()
    assert [x["id"] for x in lst["runs"]] == [res["id"]] and lst["mascots"] == []
    assert env["other"].get("/cartoon/runs").json()["runs"] == []
    _no_vendor(json.dumps(lst) + json.dumps(j))
    assert c.delete(f"/cartoon/runs/{res['id']}").json()["deleted"] is True
    assert c.get("/cartoon/runs").json()["runs"] == [] and gallery.load_image(res["result"]["id"])
    assert env["other"].delete(f"/cartoon/runs/{res['id']}").status_code == 404


def test_the_second_engine_takes_over_when_the_first_refuses_or_fails(env, monkeypatch):
    from adpilot import gallery

    e, aid, c = env["e"], env["aid"], env["cust"]
    img_id, _ = gallery.save(_png(), account_id=aid)
    body = {"brand": "demo", "image_id": img_id, "style": "watercolour"}
    # refused at the submit: no spend on the first engine, the second one draws it
    ws = CartoonWaveSpeed(refuse={PRIMARY})
    _cartoon_env(env, monkeypatch, ws)
    before = e.available(aid)
    out = c.post("/cartoon/stills", json=body).json()
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded" and j["result"]["status"] == "ready", j
    assert ws.posts() == [PRIMARY, FALLBACK]
    assert e.available(aid) == before - 2
    # only the engine that drew it was paid: the first one refused before any spend
    assert float(e._counters(aid).get("houseSpendUsd") or 0) == pytest.approx(0.0409, abs=0.0001)
    # failed while drawing on the first engine: the second one draws it
    ws = CartoonWaveSpeed(fail={PRIMARY})
    _cartoon_env(env, monkeypatch, ws)
    out = c.post("/cartoon/stills", json=body).json()
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded" and j["result"]["status"] == "ready", j
    assert ws.posts() == [PRIMARY, FALLBACK]
    # both fail: the credits come back and no vendor text leaks
    ws = CartoonWaveSpeed(fail={PRIMARY, FALLBACK})
    _cartoon_env(env, monkeypatch, ws)
    before = e.available(aid)
    out = c.post("/cartoon/stills", json=body).json()
    assert e.available(aid) == before - 2
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "failed" and "could not draw" in (j["error"] or ""), j
    assert e.available(aid) == before
    run = next(x for x in c.get("/cartoon/runs").json()["runs"] if x["id"] == out["id"])
    assert run["status"] == "failed" and run["credits"] == 0
    _no_vendor(json.dumps(run) + json.dumps(j))
    # only the second engine configured: it is used straight away
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL", "none")
    ws = CartoonWaveSpeed()
    _cartoon_env(env, monkeypatch, ws)
    assert c.get("/cartoon/runs").json()["catalog"]["available"] is True
    out = c.post("/cartoon/stills", json=body).json()
    _drain(env)
    assert _job(env, out["job_id"])["status"] == "succeeded" and ws.posts() == [FALLBACK]
    monkeypatch.setenv("ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_MODEL", "none")
    assert c.post("/cartoon/stills", json=body).status_code == 503


def test_the_free_plan_gets_two_watermarked_stills_to_try(env, monkeypatch):
    from PIL import Image

    from adpilot import gallery
    from adpilot.video import cartoon

    # the watermark itself: a different picture of the same size, still a PNG
    plain = _big_png()
    marked = cartoon.watermark(plain)
    assert marked != plain and Image.open(io.BytesIO(marked)).size == (400, 400)
    assert cartoon.watermark(b"not a picture") == b"not a picture"
    e, aid, c, ws = env["e"], env["aid"], env["cust"], CartoonWaveSpeed()
    _cartoon_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    body = {"brand": "demo", "image_id": img_id, "style": "sticker"}
    _set_plan(env, "free")
    cat = c.get("/cartoon/runs").json()["catalog"]
    assert cat["in_plan"] is True and cat["trial"] == {"total": 2, "used": 0} and cat["watermark"] is True
    assert cat["mascots"]["in_plan"] is False and cat["mascots"]["limit_per_brand"] == 0
    ids = []
    for n in (1, 2):
        r = c.post("/cartoon/stills", json=body)
        assert r.status_code == 202, r.text
        assert r.json()["watermark"] is True
        _drain(env)
        res = _job(env, r.json()["job_id"])["result"]
        assert res["status"] == "ready" and res["watermark"] is True
        ids.append(res["id"])
        assert c.get("/cartoon/runs").json()["catalog"]["trial"] == {"total": 2, "used": n}
        stored = gallery.load_image(res["result"]["id"])
        assert stored and Image.open(io.BytesIO(stored)).size == (400, 400)
        assert stored != gallery.load_image(img_id)
    r = c.post("/cartoon/stills", json=body)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "cartoon_trial", r.text
    assert "2 cartoon stills" in r.json()["detail"]
    # hiding a trial still does not give it back
    assert c.delete(f"/cartoon/runs/{ids[0]}").status_code == 200
    assert c.post("/cartoon/stills", json=body).status_code == 402
    assert c.get("/cartoon/runs").json()["catalog"]["trial"] == {"total": 2, "used": 2}
    # a paid plan: no trial, no watermark
    _set_plan(env, "creator")
    cat = c.get("/cartoon/runs").json()["catalog"]
    assert cat["trial"] is None and cat["watermark"] is False and cat["mascots"]["limit_per_brand"] == 1
    r = c.post("/cartoon/stills", json=body)
    assert r.status_code == 202 and r.json()["watermark"] is False
    _drain(env)
    res = _job(env, r.json()["job_id"])["result"]
    assert res["status"] == "ready" and res["watermark"] is False


# --------------------------------------------------------------------------- #
# mascots
# --------------------------------------------------------------------------- #
def _cast(c, **kw):
    return c.post("/mascots/cast", json={"brand": "demo", "name": "Pip", "brief": "a cheerful orange fox in a blue "
                                                                                     "scarf, big round eyes", **kw})


def test_a_mascot_is_a_base_picture_plus_poses_for_a_one_time_fee(env, monkeypatch):
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CartoonWaveSpeed()
    r = _cast(c)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "mascots_unavailable"
    _cartoon_env(env, monkeypatch, ws)
    lst = c.get("/mascots").json()
    assert lst == {"mascots": [], "limit_per_brand": 3, "credits": 11, "available": True, "poses": 4}
    assert _cast(c, brief="fox").status_code == 422                                    # too short
    assert env["other"].post("/mascots/cast", json={"brand": "demo", "brief": "a cheerful orange fox"}).status_code == 404
    before = e.available(aid)
    r = _cast(c)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["status"] == "queued" and out["credits"] == 11 and out["name"] == "Pip" and out["own_base"] is False
    assert e.available(aid) == before - 11
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "succeeded", j
    m = j["result"]
    assert m["status"] == "ready" and m["credits"] == 11 and len(m["sheet"]) == 5
    assert [s["pose"] for s in m["sheet"]] == ["base", 0, 1, 2, 3]
    assert m["chosen_image_id"] == m["sheet"][0]["image_id"]
    assert e.available(aid) == before - 11
    # the base came from the portrait model, every pose from the character model with the base as its reference
    assert ws.posts() == [PORTRAIT] + [MASCOT] * 4
    base = ws.calls[0]["body"]
    assert "orange fox" in base["prompt"] and base["aspect_ratio"] == "1:1" and "mascot" in base["prompt"].lower()
    poses = [c_["body"] for c_ in ws.calls if c_["method"] == "POST" and c_["url"].endswith(MASCOT)]
    assert all(p["style"] == "Fiction" and p["image"].startswith("https://") for p in poses)
    assert "waving" in poses[0]["prompt"] and "thumbs-up" in poses[2]["prompt"]
    assert len(ws.ups) == 4 and all(u["mime"] == "image/png" for u in ws.ups)
    # every sheet picture is AI-marked as a new synthetic character and belongs to the account
    for s in m["sheet"]:
        data = gallery.load_image(s["image_id"])
        assert data and digital_source_type(data) == "trainedAlgorithmicMedia"
        assert gallery.owner_of(s["image_id"]) == aid
        assert c.get(s["url"]).status_code == 200 and env["other"].get(s["url"]).status_code == 404
    lst = c.get("/mascots?brand=demo").json()
    assert [x["id"] for x in lst["mascots"]] == [m["id"]]
    assert env["other"].get("/mascots").json()["mascots"] == []
    assert [x["id"] for x in c.get("/cartoon/runs?brand=demo").json()["mascots"]] == [m["id"]]
    _no_vendor(json.dumps(lst) + json.dumps(j))
    # rename, choose another reference picture, refuse a foreign one
    r = c.patch(f"/mascots/{m['id']}", json={"name": "Pip the fox", "chosen_image_id": m["sheet"][2]["image_id"]})
    assert r.status_code == 200 and r.json()["name"] == "Pip the fox" and r.json()["chosen_image_id"] == m["sheet"][2]["image_id"]
    other_img, _ = gallery.save(_png(), account_id=aid)
    assert c.patch(f"/mascots/{m['id']}", json={"chosen_image_id": other_img}).status_code == 404
    assert env["other"].patch(f"/mascots/{m['id']}", json={"name": "x"}).status_code == 404
    assert env["other"].delete(f"/mascots/{m['id']}").status_code == 404
    assert c.delete(f"/mascots/{m['id']}").json()["deleted"] is True
    assert c.get("/mascots").json()["mascots"] == [] and gallery.load_image(m["sheet"][0]["image_id"])


def test_an_own_drawing_becomes_the_base_and_the_mascot_goes_into_a_still(env, monkeypatch):
    from adpilot import gallery

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CartoonWaveSpeed()
    _cartoon_env(env, monkeypatch, ws)
    drawing, _ = gallery.save(_png(), account_id=aid)
    other_drawing, _ = gallery.save(_png(), account_id=env["oid"])
    assert _cast(c, image_id=other_drawing).status_code == 404
    before = e.available(aid)
    out = _cast(c, image_id=drawing, style="Auto").json()
    assert out["own_base"] is True and out["sheet"] == []
    _drain(env)
    m = _job(env, out["job_id"])["result"]
    assert m["status"] == "ready" and len(m["sheet"]) == 5 and m["sheet"][0]["image_id"] == drawing
    assert ws.posts() == [MASCOT] * 4 and all(c_["body"]["style"] == "Auto" for c_ in ws.calls if c_["method"] == "POST")
    assert e.available(aid) == before - 11
    # a still with the mascot: two pictures go to the engine, the prompt asks for it
    photo, _ = gallery.save(_png(), account_id=aid)
    ws.calls.clear(); ws.ups.clear()
    r = c.post("/cartoon/stills", json={"brand": "demo", "image_id": photo, "style": "toon3d", "mascot_id": m["id"]})
    assert r.status_code == 202, r.text
    assert r.json()["mascot_id"] == m["id"]
    _drain(env)
    res = _job(env, r.json()["job_id"])["result"]
    assert res["status"] == "ready" and res["mascot_id"] == m["id"]
    sent = ws.calls[0]["body"]
    assert len(sent["images"]) == 2 and "brand mascot shown in the second picture" in sent["prompt"]
    assert "3D animated-film" in sent["prompt"]
    # a mascot of another brand, an unknown one, a not-ready one
    assert c.post("/brands", json={"name": "Two", "slug": "two", "url": "https://two.example"}).status_code == 200
    r = c.post("/cartoon/stills", json={"brand": "two", "image_id": photo, "style": "flat", "mascot_id": m["id"]})
    assert r.status_code == 422
    assert c.post("/cartoon/stills", json={"brand": "demo", "image_id": photo, "mascot_id": "m" + "0" * 20}).status_code == 404
    ws2 = CartoonWaveSpeed(pending=99)
    _cartoon_env(env, monkeypatch, ws2)
    pending = _cast(c, brand="two", image_id=drawing).json()
    r = c.post("/cartoon/stills", json={"brand": "two", "image_id": photo, "style": "flat", "mascot_id": pending["id"]})
    assert r.status_code == 422 and "not ready" in r.text


def test_mascot_failures_release_the_fee_and_the_base_has_a_fallback(env, monkeypatch):
    from adpilot import gallery
    from adpilot.providers import router as R
    from adpilot.video import cartoon

    e, aid, c = env["e"], env["aid"], env["cust"]
    # the character model refuses every pose: the base alone is the sheet, the fee is kept
    ws = CartoonWaveSpeed(refuse={MASCOT})
    _cartoon_env(env, monkeypatch, ws)
    before = e.available(aid)
    out = _cast(c).json()
    _drain(env)
    m = _job(env, out["job_id"])["result"]
    assert m["status"] == "ready" and len(m["sheet"]) == 1 and e.available(aid) == before - 11
    assert c.delete(f"/mascots/{m['id']}").status_code == 200
    # the portrait model refuses the base: the house image chain draws it (vector task)
    ws = CartoonWaveSpeed(refuse={PORTRAIT})
    _cartoon_env(env, monkeypatch, ws)
    drawn = []
    monkeypatch.setattr(R, "available", lambda task, **k: ["recraft"] if task == "vector" else [])
    monkeypatch.setattr(R, "estimate", lambda task, q="medium": {"usd": 0.04})

    class Out:
        image, usd = _png(), 0.04

    def fake_run(task, prompt, w, h, **kw):
        drawn.append((task, prompt, w, h))
        return Out()

    monkeypatch.setattr(R, "run", fake_run)
    out = _cast(c).json()
    _drain(env)
    m = _job(env, out["job_id"])["result"]
    assert m["status"] == "ready" and len(m["sheet"]) == 5 and drawn and drawn[0][0] == "vector"
    assert "orange fox" in drawn[0][1] and ws.posts() == [PORTRAIT] + [MASCOT] * 4
    assert c.delete(f"/mascots/{m['id']}").status_code == 200
    # nothing can draw the base: the mascot fails and the fee comes back
    monkeypatch.setattr(R, "available", lambda task, **k: [])
    before = e.available(aid)
    out = _cast(c).json()
    assert e.available(aid) == before - 11
    _drain(env)
    j = _job(env, out["job_id"])
    assert j["status"] == "failed" and "could not be drawn" in (j["error"] or "")
    assert e.available(aid) == before
    assert next(x for x in c.get("/mascots").json()["mascots"] if x["id"] == out["id"])["status"] == "failed"
    _no_vendor(json.dumps(j))
    # the base picture of a failed cast is not in the sheet; a gone base fails the poses
    assert gallery.load_image("nope") is None
    assert cartoon.mascot_face({"status": "ready", "sheet": [], "chosenImageId": None}) is None


# --------------------------------------------------------------------------- #
# plans, roles, the Compliance gate
# --------------------------------------------------------------------------- #
def test_plans_gate_mascots_and_the_compliance_shield_gates_the_text(env, monkeypatch):
    from adpilot import gallery

    aid, c, ws = env["aid"], env["cust"], CartoonWaveSpeed()
    _cartoon_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    _set_plan(env, "free")
    r = _cast(c)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "not_in_plan", r.text
    _set_plan(env, "creator")                      # one mascot per brand
    assert _cast(c).status_code == 202
    r = _cast(c)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "cast_limit" and "1 mascot per brand" in r.text
    _set_plan(env, "business")
    assert _cast(c).status_code == 202 and _cast(c).status_code == 202
    assert _cast(c).status_code == 402                                              # 3 per brand
    # the Compliance gate: the brand's banned word in the note or the brief
    assert c.put("/memory/demo", json={"banned_words": ["cheap"]}).status_code == 200
    r = c.post("/cartoon/stills", json={"brand": "demo", "image_id": img_id, "style": "flat", "prompt": "make it look cheap and fun"})
    assert r.status_code == 422 and r.headers["x-adpilot-code"] == "compliance_blocked", r.text
    assert any(i["id"] == "brand.banned_words" for i in r.json()["detail"]["issues"])
    _set_plan(env, "agency")
    r = _cast(c, brief="a cheap-looking fox mascot with a scarf")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "compliance_blocked"
    # no note at all passes without a gate run
    r = c.post("/cartoon/stills", json={"brand": "demo", "image_id": img_id, "style": "flat"})
    assert r.status_code == 202 and r.json()["compliance"]["blocked"] is False
    # a viewer may look but not start; another account's brand is unknown
    import re as _re

    from fastapi.testclient import TestClient

    import adpilot.email
    from adpilot.api.app import app

    sent: list = []
    monkeypatch.setattr(adpilot.email, "send", lambda to, subject, text, **k: sent.append(text) or True)
    inv = c.post("/account/invites", json={"email": "v@x.com", "role": "viewer"})
    assert inv.status_code == 200, inv.text
    tok = _re.search(r"/app#invite=([A-Za-z0-9_-]+)", sent[-1]).group(1)
    v = TestClient(app)
    assert v.post("/auth/invite/accept", json={"token": tok, "password": "password1", "name": "Vee"}).status_code == 200
    assert v.get("/cartoon/runs").status_code == 200 and v.get("/mascots").status_code == 200
    assert v.post("/cartoon/stills", json={"brand": "demo", "image_id": img_id, "style": "flat"}).status_code == 403
    assert v.post("/mascots/cast", json={"brand": "demo", "brief": "a cheerful orange fox"}).status_code == 403
    assert env["other"].post("/cartoon/stills", json={"brand": "demo", "image_id": img_id, "style": "flat"}).status_code == 404
    for w in VENDOR_WORDS:
        assert w not in json.dumps(c.get("/cartoon/runs").json()).lower()
