"""Stills on the house aggregator (WaveSpeed) and the engine-led failover chain.

Why: production had only the aggregator key set (it powers video, twins and cartoons),
yet the Create run's picture chain knew only OpenAI and Google, and an account's
default engine without a key returned *no* provider at all, so every picture became
the branded graphic. All HTTP is mocked (``video_router._http`` and ``fetch_media``).
"""
from __future__ import annotations

import pytest

PNG = b"\x89PNG\r\n\x1a\nfake-still"


@pytest.fixture()
def ws(monkeypatch):
    """A fake aggregator: records the submit, answers the poll as completed."""
    from adpilot.providers import images as I
    from adpilot.providers import video_router as vr

    calls: list[dict] = []
    state = {"polls_before_done": 1, "fail": None}

    def fake_http(method, url, *, headers, json_body=None, timeout=60):
        calls.append({"method": method, "url": url, "headers": dict(headers), "body": json_body})
        if method == "POST":
            if state["fail"] == "submit":
                return 422, {"code": 422, "message": "bad prompt"}
            return 200, {"code": 200, "data": {"id": "pred_img_0001", "status": "created"}}
        polls = sum(1 for c in calls if c["method"] == "GET")
        if state["fail"] == "poll":
            return 200, {"code": 200, "data": {"id": "pred_img_0001", "status": "failed", "error": "nsfw"}}
        if polls < state["polls_before_done"]:
            return 200, {"code": 200, "data": {"id": "pred_img_0001", "status": "processing"}}
        return 200, {"code": 200, "data": {"id": "pred_img_0001", "status": "completed",
                                           "outputs": ["https://cdn.example.test/out.png"]}}

    fetched: list[str] = []

    def fake_fetch(url, **kw):
        fetched.append(url)
        return PNG

    monkeypatch.setattr(vr, "_http", fake_http)
    monkeypatch.setattr("adpilot.video.fetch.fetch_media", fake_fetch)
    monkeypatch.setattr(I.WaveSpeedImageProvider, "POLL_S", 0.0)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("WAVESPEED_API_KEY", "ws-test-not-real")
    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "auto")
    monkeypatch.delenv("ADPILOT_LADDER", raising=False)
    return {"calls": calls, "state": state, "fetched": fetched}


def _settings():
    from adpilot.config import Settings

    return Settings()


def test_wavespeed_still_submits_the_ladder_model_and_fetches_the_output(ws):
    from adpilot.providers import catalog
    from adpilot.providers.images import WaveSpeedImageProvider, generate_with

    p = WaveSpeedImageProvider(_settings())
    out = generate_with(p, "a product on a table", 1080, 1350, quality="medium")
    assert out == PNG
    submit = ws["calls"][0]
    assert submit["method"] == "POST"
    assert submit["url"].endswith("/" + catalog.pick("image", "standard").id)
    assert submit["headers"]["Authorization"] == "Bearer ws-test-not-real"
    assert submit["body"]["aspect_ratio"] == "4:5"
    assert submit["body"]["output_format"] == "png"
    poll = ws["calls"][-1]
    assert poll["method"] == "GET" and poll["url"].endswith("/predictions/pred_img_0001/result")
    assert ws["fetched"] == ["https://cdn.example.test/out.png"]
    assert p.last["model"] == catalog.pick("image", "standard").id
    assert p.last["quality"] == "medium"


def test_quality_picks_the_rung(ws):
    from adpilot.providers import catalog
    from adpilot.providers.images import WaveSpeedImageProvider

    assert WaveSpeedImageProvider.models("low")[0] == catalog.pick("image", "simple").id
    assert WaveSpeedImageProvider.models("high")[0] == catalog.pick("image", "complex").id
    p = WaveSpeedImageProvider(_settings())
    p.generate("hero", 1920, 1080, quality="high")
    body = ws["calls"][0]["body"]
    assert body["aspect_ratio"] == "16:9" and body["resolution"] == "2k"


def test_the_prompt_never_leaks_the_key_into_the_url(ws):
    from adpilot.providers.images import WaveSpeedImageProvider

    WaveSpeedImageProvider(_settings()).generate("x", 1024, 1024)
    for c in ws["calls"]:
        assert "ws-test-not-real" not in c["url"]


def test_a_failed_prediction_falls_to_the_standard_rung_then_raises(ws):
    from adpilot.providers import video_router as vr
    from adpilot.providers.images import WaveSpeedImageProvider

    ws["state"]["fail"] = "poll"
    p = WaveSpeedImageProvider(_settings())
    with pytest.raises(vr.ProviderError):
        p.generate("x", 1024, 1024, quality="low")      # economy, then standard: both fail
    assert sum(1 for c in ws["calls"] if c["method"] == "POST") == 2
    assert ws["fetched"] == []


def test_rejected_submit_raises_a_provider_error(ws):
    from adpilot.providers import video_router as vr
    from adpilot.providers.images import WaveSpeedImageProvider

    ws["state"]["fail"] = "submit"
    with pytest.raises(vr.ProviderError):
        WaveSpeedImageProvider(_settings()).generate("x", 1024, 1024, quality="medium")
    assert ws["fetched"] == []


def test_costs_come_from_the_catalogue_and_keep_the_margin():
    from adpilot.providers import catalog
    from adpilot.providers.images import IMAGE_COSTS, estimate_image_cost

    assert IMAGE_COSTS["wavespeed"]["medium"] == catalog.pick("image", "standard").usd
    assert estimate_image_cost("wavespeed", "high") == catalog.pick("image", "complex").usd
    assert estimate_image_cost("wavespeed", "medium") < estimate_image_cost("openai", "medium")


# ---- the chain -----------------------------------------------------------------

def test_house_default_engine_without_a_key_falls_back_to_the_keyed_engine(ws):
    """The production failure: the account's engine is 'openai', only the aggregator key is set."""
    from adpilot.providers.images import get_image_providers

    names = [p.name for p in get_image_providers(_settings(), engine="openai")]
    assert names == ["wavespeed"]


def test_engine_leads_and_the_other_keyed_house_engines_follow(ws, monkeypatch):
    from adpilot.providers.images import get_image_providers

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("GEMINI_API_KEY", "g-test-not-real")
    s = _settings()
    assert [p.name for p in get_image_providers(s, engine="google")] == ["google", "openai", "wavespeed"]
    assert [p.name for p in get_image_providers(s)] == ["openai", "google", "wavespeed"]
    assert [p.name for p in get_image_providers(s, engine="wavespeed")] == ["wavespeed", "openai", "google"]


def test_a_bring_your_own_key_run_never_gets_a_house_failover(ws, monkeypatch):
    from adpilot.providers.images import get_image_providers

    s = _settings()
    assert [p.name for p in get_image_providers(s, engine="openai", failover=False)] == ["none"]
    monkeypatch.setenv("OPENAI_API_KEY", "sk-cust-not-real")
    assert [p.name for p in get_image_providers(_settings(), engine="openai", failover=False)] == ["openai"]


def test_operator_pin_and_off_still_win(ws, monkeypatch):
    from adpilot.providers.images import get_image_providers

    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "none")
    assert [p.name for p in get_image_providers(_settings(), engine="wavespeed")] == ["none"]
    monkeypatch.setenv("ADPILOT_IMAGE_PROVIDER", "wavespeed")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    assert [p.name for p in get_image_providers(_settings(), engine="openai")] == ["wavespeed"]


def test_the_create_run_makes_real_pictures_with_only_the_aggregator_key(ws, monkeypatch, tmp_path):
    """End to end through /generate: the account's engine is the house default (openai),
    only WAVESPEED_API_KEY is set, and the picture must still be a real AI photo."""
    from fastapi.testclient import TestClient

    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.providers import llm as llm_mod

    users.invalidate()
    accounts.invalidate()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: None)
    import importlib

    app_mod = importlib.import_module("adpilot.api.app")
    monkeypatch.setattr(app_mod, "get_llm", lambda *a, **k: None)
    # a real PNG the composer can open
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 80), (20, 120, 200)).save(buf, "PNG")
    monkeypatch.setattr("adpilot.video.fetch.fetch_media", lambda url, **kw: buf.getvalue())

    a = TestClient(app_mod.app)
    assert a.post("/auth/signup", json={"email": "owner@x.com", "password": "password1"}).status_code == 200
    assert a.post("/brands", json={"slug": "acme", "name": "Acme"}).status_code == 200
    r = a.post("/generate", json={"brand": "acme", "n_variants": 1, "platforms": ["meta"], "want_images": True})
    assert r.status_code == 200, r.text
    v = r.json()["variants"][0]["ad_copy"]["extra"]
    assert v.get("image_source") == "i4", v.get("image_error")          # the public alias of the ladder
    assert v["ai_generated"] is True
    assert any(c["method"] == "POST" for c in ws["calls"])
