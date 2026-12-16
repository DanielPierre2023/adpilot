"""Cast presenters: a brand describes a person, the house portrait engine makes four
portraits (one-time ``cast/presenter`` fee), and the presenter is then filmed again and
again through the talking-avatar chain (standard: two engines in failover order;
premium: the premium engine). Plan gates: feature, per-brand limit, premium tier.

All provider HTTP is mocked (video_router._http / _http_bytes, fetch): no real API."""
from __future__ import annotations

import pytest

from tests.test_video_pipeline import FakeWaveSpeed, _drain, _job, _png, env  # noqa: F401

BRIEF = "a woman in her thirties with a warm smile, short dark hair, linen shirt"
SCRIPT = "Hi, I'm Mara from Demo. This is the bag I carry every single day, and it still looks new."
PORTRAIT_URL = "https://api.wavespeed.ai/api/v3/google/nano-banana-3/text-to-image"


# --------------------------------------------------------------------------- #
# provider
# --------------------------------------------------------------------------- #
class Rec:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        self.calls.append({"method": method, "url": url, "body": json_body, "headers": headers})
        return self.responses.pop(0) if self.responses else (200, {"code": 200, "data": {"status": "created",
                                                                                            "id": "pred-x-0001"}})


def test_portrait_submit_uses_the_house_portrait_model(monkeypatch):
    from adpilot.providers import video_router as vr

    rec = Rec((200, {"code": 200, "data": {"id": "pred_portrait_01", "status": "created"}}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("wavespeed")
    assert p.portrait_model() == "google/nano-banana-3/text-to-image" and p.portrait_cost_usd() == 0.07
    sub = p.submit_portrait("Photorealistic portrait of " + BRIEF, "4:5", "wk")
    c = rec.calls[0]
    assert c["url"] == PORTRAIT_URL and c["headers"]["Authorization"] == "Bearer wk" and "wk" not in c["url"]
    assert c["body"] == {"prompt": "Photorealistic portrait of " + BRIEF, "aspect_ratio": "4:5",
                         "resolution": "2k", "output_format": "png"}
    assert sub.ref == "pred_portrait_01" and sub.model == p.portrait_model()
    # an unknown aspect falls back to the casting aspect; an empty brief is refused before any call
    p.submit_portrait("x", "7:3", "wk")
    assert rec.calls[1]["body"]["aspect_ratio"] == "4:5"
    with pytest.raises(vr.ProviderRejected):
        p.submit_portrait("  ", "4:5", "wk")
    monkeypatch.setenv("ADPILOT_WAVESPEED_PORTRAIT_MODEL", "../evil")
    assert p.portrait_model() == ""
    with pytest.raises(vr.ProviderRejected):
        p.submit_portrait("x", "4:5", "wk")
    monkeypatch.setenv("ADPILOT_WAVESPEED_PORTRAIT_USD", "0.12")
    assert p.portrait_cost_usd() == 0.12


def test_avatar_bodies_and_costs_follow_the_engine(monkeypatch):
    from adpilot.providers import video_router as vr

    p = vr.get_provider("wavespeed")
    assert p.avatar_body("heygen/avatar-6/turbo", "https://i", "https://a", "") == {
        "image": "https://i", "audio": "https://a", "resolution": "1080p"}
    assert p.avatar_body("bytedance/omni-human-2.0", "https://i", "https://a", "smile") == {
        "image": "https://i", "audio": "https://a", "prompt": "smile"}
    assert p.avatar_body("bytedance/seedance-2.5-flash/talking-avatar", "https://i", "https://a", "") == {
        "image": "https://i", "audio": "https://a", "resolution": "720p"}
    assert p.avatar_cost_usd(12, "heygen/avatar-6/turbo") == 0.72
    assert p.avatar_cost_usd(12, "bytedance/seedance-2.5-flash/talking-avatar") == 3.6
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_USD", "0.2")                 # one override for every engine
    assert p.avatar_cost_usd(10, "heygen/avatar-6/turbo") == 2.0
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_PREMIUM", "none")
    assert p.avatar_chain("premium") == []
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_MODEL", "bytedance/omni-human-2.0")   # same as the fallback
    assert p.avatar_chain() == ["bytedance/omni-human-2.0"]                   # no duplicate hop


# --------------------------------------------------------------------------- #
# casting flow
# --------------------------------------------------------------------------- #
class CastingWaveSpeed(FakeWaveSpeed):
    """Portrait submits (one prediction per take) + avatar submits, polled to completion."""

    def __init__(self, *, refuse=(), fail_polls=()):
        super().__init__()
        self.refuse = set(refuse)            # model paths that answer 400 at submit
        self.fail_polls = set(fail_polls)    # prediction ids whose render fails
        self.n = 0

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert url.startswith("https://api.wavespeed.ai/api/v3/"), url
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        path = url.rsplit("/api/v3/", 1)[1]
        if method == "POST":
            if path in self.refuse:
                return 400, {"code": 400, "message": "unsupported input"}
            self.n += 1
            kind = "portrait" if path.endswith("text-to-image") else path.split("/")[0]
            return 200, {"code": 200, "data": {"id": f"pred-{kind}-{self.n:04d}", "status": "created"}}
        rid = path.split("predictions/")[1].split("/")[0]
        if rid in self.fail_polls:
            return 200, {"code": 200, "data": {"status": "failed", "error": "model error", "outputs": []}}
        ext = "png" if "portrait" in rid else "mp4"
        return 200, {"code": 200, "data": {"status": "completed",
                                           "outputs": [f"https://cdn.wavespeed.example/{rid}.{ext}"]}}


def _casting_env(env, monkeypatch, ws):
    from adpilot.video import casting, tts

    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    monkeypatch.setenv("ADPILOT_RATE_CAST_PER_MIN", "1000")
    monkeypatch.setenv("ADPILOT_HOUSE_CAST", "0")           # the default cast has its own test
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    monkeypatch.setattr(tts, "synth", lambda *a, **k: b"ID3fake-mp3")
    monkeypatch.setattr(casting, "_fetch", lambda url: _png() if url.endswith(".png") else b"")


def _cast(c, **kw):
    return c.post("/presenters/cast", json={"brand": "demo", "brief": BRIEF, "name": "Mara", "voice": "warm", **kw})


def test_casting_makes_four_portraits_for_a_one_time_fee(env, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot import gallery

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    lst = c.get("/presenters?brand=demo").json()
    assert lst == {"presenters": [], "limit_per_brand": 3, "credits": 12, "available": True, "premium_in_plan": True,
                   "house": []}
    before = e.available(aid)
    r = _cast(c)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["status"] == "queued" and out["credits"] == 12 and out["status_url"] == f"/jobs/{out['job_id']}"
    assert out["brand"] == "demo" and out["name"] == "Mara" and out["voice"] == "warm" and out["ai_generated"] is True
    assert e.available(aid) == before - 12                                    # the fee is reserved up front
    assert "wavespeed" not in r.text.lower() and "banana" not in r.text.lower()
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    posts = [x for x in ws.calls if x["method"] == "POST"]
    assert len(posts) == 4 and all(x["url"] == PORTRAIT_URL for x in posts)
    assert all(x["body"]["aspect_ratio"] == "4:5" and x["body"]["output_format"] == "png" for x in posts)
    assert len({x["body"]["prompt"] for x in posts}) == 4 and all(BRIEF in x["body"]["prompt"] for x in posts)
    pres = c.get("/presenters?brand=demo").json()["presenters"]
    assert len(pres) == 1 and pres[0]["id"] == out["id"] and pres[0]["status"] == "ready"
    assert len(pres[0]["portraits"]) == 4 and pres[0]["chosen_image_id"] == pres[0]["portraits"][0]["image_id"]
    for p in pres[0]["portraits"]:
        assert p["url"] == f"/gallery/{p['image_id']}.png" and gallery.can_access(p["image_id"], aid)
        assert c.get(p["url"]).status_code == 200
    assert pres[0]["credits"] == 12 and e.available(aid) == before - 12       # committed, not released
    assert float(ent.snapshot(aid)["houseSpendUsd"]) == pytest.approx(0.28)   # 4 x $0.07 counted
    # the portraits are marked as AI-generated (a synthetic person)
    from adpilot.shield.provenance import digital_source_type

    img = c.get(pres[0]["portraits"][0]["url"]).content
    assert digital_source_type(img) == "trainedAlgorithmicMedia"
    # rename, choose another face, forget
    pid = out["id"]
    face = pres[0]["portraits"][2]["image_id"]
    r = c.patch(f"/presenters/{pid}", json={"name": "Mara K.", "chosen_image_id": face})
    assert r.status_code == 200 and r.json()["name"] == "Mara K." and r.json()["chosen_image_id"] == face
    assert c.patch(f"/presenters/{pid}", json={"chosen_image_id": "g" + "0" * 20}).status_code == 404
    assert c.delete(f"/presenters/{pid}").status_code == 200
    assert c.get("/presenters?brand=demo").json()["presenters"] == []
    assert c.get("/presenters?brand=nope").status_code == 404
    # another account never sees it
    assert env["other"].patch(f"/presenters/{pid}", json={"name": "x"}).status_code == 404
    assert env["other"].delete(f"/presenters/{pid}").status_code == 404
    assert c.patch("/presenters/evil", json={"name": "x"}).status_code == 404


def test_a_cast_presenter_is_filmed_with_its_own_voice(env, monkeypatch):
    e, aid, c, ws = env["e"], env["aid"], env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    r = _cast(c, voice="calm")
    assert r.status_code == 202, r.text
    pid = r.json()["id"]
    body = {"brand": "demo", "presenter_id": pid, "script": SCRIPT, "aspect": "9:16"}
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "presenter_not_ready"
    _drain(env)
    before = e.available(aid)
    ws.calls.clear()
    assert c.post("/videos/presenter", json={**body, "brand": "nope"}).status_code == 404
    assert c.post("/videos/presenter", json={**body, "presenter_id": "c" + "0" * 20}).status_code == 404
    assert env["other"].post("/videos/presenter", json=body).status_code == 404
    r = c.post("/videos/presenter", json=body)
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["presenter_id"] == pid and out["tier"] == "standard" and out["credits_reserved"] == 59
    assert e.available(aid) == before - 59
    doc = c.get(f"/videos/{out['video_doc_id']}").json()["doc"]
    assert doc["audio"]["voice"] == "calm"                                     # the presenter's voice
    face = c.get("/presenters?brand=demo").json()["presenters"][0]["chosen_image_id"]
    assert doc["scenes"][0]["asset_id"] == face
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["presenter_id"] == pid and job["result"]["tier"] == "standard"
    submits = [x for x in ws.calls if x["method"] == "POST"]
    assert len(submits) == 1 and submits[0]["url"].endswith("/heygen/avatar-6/turbo")
    assert submits[0]["body"]["resolution"] == "1080p"
    # a chosen voice wins over the presenter's
    r = c.post("/videos/presenter", json={**body, "voice": "deep"})
    assert r.status_code == 202
    assert c.get(f"/videos/{r.json()['video_doc_id']}").json()["doc"]["audio"]["voice"] == "deep"


def test_premium_tier_films_on_the_premium_engine_at_its_weight(env, monkeypatch):
    from adpilot import gallery

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    cat = c.get("/video/catalog").json()["presenter"]
    assert cat["premium_in_plan"] is True and cat["premium_available"] is True
    assert cat["premium_credits_per_15s"] == 130 and cat["credits_per_15s"] == 59
    assert cat["cast_available"] is True and cat["cast_credits"] == 12 and cat["cast_limit_per_brand"] == 3
    before = e.available(aid)
    r = c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "script": SCRIPT, "voice": "warm",
                                          "tier": "premium"})
    assert r.status_code == 202, r.text
    assert r.json()["tier"] == "premium" and r.json()["credits_reserved"] == 130 and r.json()["quality"] == "premium"
    assert e.available(aid) == before - 130
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "succeeded", job
    assert job["result"]["credits_used"] == 130 and job["result"]["tier"] == "premium"
    submits = [x for x in ws.calls if x["method"] == "POST"]
    assert len(submits) == 1 and submits[0]["url"].endswith("/bytedance/seedance-2.5-flash/talking-avatar")
    assert submits[0]["body"]["resolution"] == "720p"
    assert "seedance" not in r.text.lower() and "bytedance" not in r.text.lower()
    # the premium engine switched off: the tier is unavailable, standard still works
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_PREMIUM", "none")
    r = c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "script": SCRIPT, "tier": "premium"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "presenter_unavailable"
    assert c.get("/video/catalog").json()["presenter"]["premium_available"] is False
    assert c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "script": SCRIPT}).status_code == 202


def test_a_refusing_engine_hands_the_spot_to_the_next_one(env, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot import gallery

    e, aid, c = env["e"], env["aid"], env["cust"]
    ws = CastingWaveSpeed(refuse={"heygen/avatar-6/turbo"})
    _casting_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=aid)
    before = e.available(aid)
    r = c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "script": SCRIPT, "voice": "warm"})
    assert r.status_code == 202, r.text
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "succeeded", job
    posts = [x["url"].rsplit("/api/v3/", 1)[1] for x in ws.calls if x["method"] == "POST"]
    assert posts == ["heygen/avatar-6/turbo", "bytedance/omni-human-2.0"]
    assert e.available(aid) == before - 59
    # only the accepted submit is house spend (the refused one was never billed)
    secs = float(ent.snapshot(aid)["houseSpendUsd"])
    assert secs == pytest.approx(ws_cost(env, "bytedance/omni-human-2.0", job))


def ws_cost(env, model, job):
    p = env["vr"].get_provider("wavespeed")
    return p.avatar_cost_usd(float(job["result"]["seconds"]), model)


def test_casting_falls_back_to_the_house_image_chain(env, monkeypatch):
    """No portrait model on the aggregator (or every take failed): the house image chain
    makes the portraits synchronously; the fee and the marking are the same."""
    from adpilot.providers import router as R

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    monkeypatch.setenv("ADPILOT_WAVESPEED_PORTRAIT_MODEL", "none")
    monkeypatch.setattr(R, "available", lambda task: [])
    assert c.get("/presenters").json()["available"] is False                  # no image chain either
    assert _cast(c).status_code == 503

    class Out:
        image, provider, usd = _png(), "x", 0.03

    ran = []
    monkeypatch.setattr(R, "available", lambda task: ["x"])
    monkeypatch.setattr(R, "estimate", lambda task, q: {"usd": 0.03})
    monkeypatch.setattr(R, "run", lambda task, prompt, w, h, quality="medium": ran.append(prompt) or Out())
    assert c.get("/presenters").json()["available"] is True
    before = e.available(aid)
    r = _cast(c)
    assert r.status_code == 202, r.text
    _drain(env)
    assert _job(env, r.json()["job_id"])["status"] == "succeeded"
    assert len(ran) == 4 and not [x for x in ws.calls if x["method"] == "POST"]
    pres = c.get("/presenters?brand=demo").json()["presenters"][0]
    assert pres["status"] == "ready" and len(pres["portraits"]) == 4 and e.available(aid) == before - 12


def test_failed_portraits_release_the_fee(env, monkeypatch):
    e, aid, c = env["e"], env["aid"], env["cust"]
    ws = CastingWaveSpeed(fail_polls={f"pred-portrait-{i:04d}" for i in range(1, 5)})
    _casting_env(env, monkeypatch, ws)
    monkeypatch.setattr("adpilot.providers.router.available", lambda task: [])
    before = e.available(aid)
    r = _cast(c)
    assert r.status_code == 202, r.text
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "failed" and "portrait" in (job["error"] or "")
    pres = c.get("/presenters?brand=demo").json()["presenters"][0]
    assert pres["status"] == "failed" and pres["portraits"] == [] and pres["credits"] == 0
    assert e.available(aid) == before                                          # the fee came back
    assert c.post("/videos/presenter", json={"brand": "demo", "presenter_id": pres["id"],
                                             "script": SCRIPT}).status_code == 409


# --------------------------------------------------------------------------- #
# plan gates
# --------------------------------------------------------------------------- #
def _set_plan(env, plan):
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    admin = TestClient(app)
    assert admin.post("/auth/login", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    assert admin.post(f"/admin/api/accounts/{env['aid']}/plan", json={"plan": plan}).status_code == 200


def test_plans_gate_casting_the_limit_and_the_premium_tier(env, monkeypatch):
    from adpilot import gallery

    c, ws = env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    img_id, _ = gallery.save(_png(), account_id=env["aid"])
    _set_plan(env, "creator")
    lst = c.get("/presenters?brand=demo").json()
    assert lst["limit_per_brand"] == 1 and lst["premium_in_plan"] is False
    r = c.post("/videos/presenter", json={"brand": "demo", "image_id": img_id, "script": SCRIPT, "tier": "premium"})
    assert r.status_code == 402 and "premium" in r.text.lower() and "Creator" in r.text
    assert _cast(c).status_code == 202
    r = _cast(c)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "cast_limit" and "Creator" in r.text
    cat = c.get("/video/catalog").json()["presenter"]
    assert cat["premium_in_plan"] is False and cat["cast_limit_per_brand"] == 1
    _set_plan(env, "free")
    r = _cast(c)
    assert r.status_code == 402 and r.headers["x-adpilot-code"] == "not_in_plan" and "Free" in r.text
    assert c.get("/presenters?brand=demo").json()["limit_per_brand"] == 0
    _set_plan(env, "agency_pro")
    assert c.get("/presenters?brand=demo").json()["limit_per_brand"] == -1
    for _ in range(3):
        assert _cast(c).status_code == 202                                     # no fixed limit


def test_casting_respects_roles_and_the_house_ceilings(env, monkeypatch):
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    e, aid, c, ws = env["e"], env["aid"], env["cust"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    before = e.available(aid)
    monkeypatch.setenv("ADPILOT_ACCOUNT_SPEND_CAP_USD", "0.2")                # below 4 x $0.07
    r = _cast(c)
    assert r.status_code in (402, 429), r.text
    assert e.available(aid) == before
    monkeypatch.delenv("ADPILOT_ACCOUNT_SPEND_CAP_USD")
    # a viewer can list but not cast
    r = c.post("/account/invites", json={"email": "v@x.com", "role": "viewer"})
    assert r.status_code == 200, r.text
    token = r.json().get("token") or (r.json().get("invite") or {}).get("token")
    if token:
        v = TestClient(app)
        assert v.post("/auth/invite/accept", json={"token": token, "password": "password1",
                                                   "name": "V"}).status_code == 200
        assert v.get("/presenters?brand=demo").status_code == 200
        assert _cast(v).status_code == 403
    # validation
    assert _cast(c, brief="too short").status_code == 422
    assert _cast(c, voice="nobody").status_code == 422
    assert _cast(c, brief="x" * 500).status_code == 422


# --------------------------------------------------------------------------- #
# the house cast: default presenters every account can film
# --------------------------------------------------------------------------- #
def test_the_house_cast_is_seeded_once_and_filmable_by_every_account(env, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot import gallery, usage
    from adpilot.video import casting

    e, aid, c, o, ws = env["e"], env["aid"], env["cust"], env["other"], CastingWaveSpeed()
    _casting_env(env, monkeypatch, ws)
    monkeypatch.setenv("ADPILOT_HOUSE_CAST", "1")
    spent_before = usage.get_usage()["spend"]
    r = c.get("/presenters?brand=demo")
    assert r.status_code == 200
    house = r.json()["house"]
    assert [p["name"] for p in house] == [x["name"] for x in casting.HOUSE_CAST]             # cast order
    assert all(p["house"] is True and p["status"] == "queued" and p["credits"] == 0 and p["brand"] == "" for p in house)
    assert r.json()["presenters"] == []
    # a second listing (any account) queues nothing more
    n_jobs = len(ws.calls)
    assert len(o.get("/presenters").json()["house"]) == len(casting.HOUSE_CAST) and len(ws.calls) == n_jobs
    assert casting.seed_house() == []
    _drain(env)
    posts = [x for x in ws.calls if x["method"] == "POST"]
    assert len(posts) == 4 * len(casting.HOUSE_CAST) and all(x["url"] == PORTRAIT_URL for x in posts)
    house = c.get("/presenters?brand=demo").json()["house"]
    assert all(p["status"] == "ready" and len(p["portraits"]) == 4 for p in house)
    mara = [p for p in house if p["name"] == "Mara"][0]
    assert mara["voice"] == "warm"
    # the portraits belong to the house cast: every account may view them, none owns them
    for p in mara["portraits"]:
        assert gallery.owner_of(p["image_id"]) == casting.HOUSE_OWNER
        assert gallery.can_access(p["image_id"], aid) and gallery.can_access(p["image_id"], env["oid"])
        assert c.get(p["url"]).status_code == 200 and o.get(p["url"]).status_code == 200
    # spend: the platform's monthly meter only, no account credits, no account house-spend
    assert usage.get_usage()["spend"] == pytest.approx(spent_before + 0.07 * 4 * len(casting.HOUSE_CAST))
    assert float(ent.snapshot(aid)["houseSpendUsd"]) == 0 and float(ent.snapshot(casting.HOUSE_OWNER)["houseSpendUsd"]) == 0
    # tenants cannot rename or forget a house presenter
    assert c.patch(f"/presenters/{mara['id']}", json={"name": "x"}).status_code == 404
    assert c.delete(f"/presenters/{mara['id']}").status_code == 404
    assert len(c.get("/presenters").json()["house"]) == len(casting.HOUSE_CAST)
    # both accounts film the same default presenter, on their own brand, with its voice
    assert o.post("/brands", json={"name": "Other", "slug": "other", "url": "https://other.example"}).status_code == 200
    ws.calls.clear()
    before = e.available(aid)
    r = c.post("/videos/presenter", json={"brand": "demo", "presenter_id": mara["id"], "script": SCRIPT, "aspect": "9:16"})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["presenter_id"] == mara["id"] and e.available(aid) == before - 59
    doc = c.get(f"/videos/{out['video_doc_id']}").json()["doc"]
    assert doc["audio"]["voice"] == "warm" and doc["scenes"][0]["asset_id"] == mara["chosen_image_id"]
    r2 = o.post("/videos/presenter", json={"brand": "other", "presenter_id": mara["id"], "script": SCRIPT, "voice": "deep"})
    assert r2.status_code == 202, r2.text
    _drain(env)
    assert _job(env, out["job_id"])["status"] == "succeeded", _job(env, out["job_id"])
    j2 = o.get(f"/jobs/{r2.json()['job_id']}").json()
    assert j2["status"] == "succeeded", j2
    submits = [x for x in ws.calls if x["method"] == "POST"]
    assert len(submits) == 2 and all(x["url"].endswith("/heygen/avatar-6/turbo") for x in submits)
    # a house presenter never satisfies a tenant-only lookup
    assert casting.get(aid, mara["id"]) is None and casting.get_house(mara["id"])["name"] == "Mara"
    assert casting.get_house("c" + "0" * 20) is None


def test_the_house_cast_retries_failures_and_the_admin_can_force_it(env, monkeypatch):
    from adpilot.video import casting

    c, admin, ws = env["cust"], env["admin"], CastingWaveSpeed(refuse={"google/nano-banana-3/text-to-image"})
    _casting_env(env, monkeypatch, ws)
    monkeypatch.setenv("ADPILOT_HOUSE_CAST", "1")
    monkeypatch.setattr(env["vr"], "_http_bytes", ws.upload)
    from adpilot.providers import router as R

    monkeypatch.setattr(R, "available", lambda task: False)       # no fallback chain either: every casting fails
    st = admin.get("/admin/api/presenters/house").json()
    assert st["enabled"] is True and st["available"] is True and st["wanted"] == [x["name"] for x in casting.HOUSE_CAST]
    assert st["presenters"] == []
    assert c.get("/admin/api/presenters/house").status_code in (401, 403)       # platform admin only
    r = admin.post("/admin/api/presenters/house", json={})
    assert r.status_code == 200 and len(r.json()["queued"]) == len(casting.HOUSE_CAST)
    _drain(env)
    house = c.get("/presenters").json()["house"]
    assert len(house) == len(casting.HOUSE_CAST) and all(p["status"] == "failed" for p in house)
    assert all(p["credits"] == 0 for p in house)
    # within the hour nothing is retried; force recasts at once and the failed ones disappear
    assert casting.seed_house() == []
    assert admin.post("/admin/api/presenters/house", json={}).json()["queued"] == []
    ws.refuse = set()
    r = admin.post("/admin/api/presenters/house", json={"force": True})
    assert r.status_code == 200 and len(r.json()["queued"]) == len(casting.HOUSE_CAST)
    _drain(env)
    house = c.get("/presenters").json()["house"]
    assert len(house) == len(casting.HOUSE_CAST) and all(p["status"] == "ready" for p in house)
    # after the hour a failed one is retried by the next listing
    env["clock"].t += casting.HOUSE_RETRY_S + 1
    rec = casting.house_records()[0]
    rec["status"], rec["createdAt"] = "failed", __import__("time").time() - casting.HOUSE_RETRY_S - 5
    casting._put(rec, rec["id"], casting.HOUSE_OWNER)
    assert len(casting.seed_house()) == 1
    # switched off: nothing is listed and nothing is seeded
    monkeypatch.setenv("ADPILOT_HOUSE_CAST", "0")
    assert c.get("/presenters").json()["house"] == []
    assert admin.post("/admin/api/presenters/house", json={}).status_code == 409
