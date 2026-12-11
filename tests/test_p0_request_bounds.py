"""Request bounds, per-request LLM config policy, autopilot metering and per-account
rate limits."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    import socket

    def _refuse(*a, **k):
        raise OSError("network disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    return app


# --------------------------------------------------------------------------- #
# schema bounds
# --------------------------------------------------------------------------- #
def test_n_variants_bounds():
    from adpilot.api.schemas import GenerateRequest, LaunchRequest

    for bad in (0, 7, 1000):
        with pytest.raises(ValidationError):
            GenerateRequest(brand="b", n_variants=bad)
        with pytest.raises(ValidationError):
            LaunchRequest(brand="b", n_variants=bad)
    assert GenerateRequest(brand="b", n_variants=6).n_variants == 6


def test_platforms_deduped_and_capped():
    from adpilot.api.schemas import GenerateRequest, LaunchRequest

    r = GenerateRequest(brand="b", platforms=["meta", "meta", "google", "meta"])
    assert [p.value for p in r.platforms] == ["meta", "google"]
    with pytest.raises(ValidationError):
        GenerateRequest(brand="b", platforms=[])
    with pytest.raises(ValidationError):
        GenerateRequest(brand="b", platforms=["meta", "google", "tiktok", "linkedin", "x", "reddit", "amazon"])
    assert len(LaunchRequest(brand="b", platforms=["meta"] * 50).platforms) == 1


def test_formats_deduped_and_capped():
    from adpilot.api.schemas import GenerateRequest

    r = GenerateRequest(brand="b", formats=["square"] * 100)
    assert len(r.formats) == 1


def test_video_duration_and_llm_list_bounds():
    from adpilot.api.schemas import VideoRequest

    with pytest.raises(ValidationError):
        VideoRequest(brand="b", duration=3600)
    with pytest.raises(ValidationError):
        VideoRequest(brand="b", llm=[{"provider": "openai"}] * 5)


def test_oversized_generate_is_422_over_http(monkeypatch, tmp_path):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    c.post("/brands", json={"name": "Demo", "slug": "demo"})
    r = c.post("/generate", json={"brand": "demo", "n_variants": 500, "want_images": False})
    assert r.status_code == 422


# --------------------------------------------------------------------------- #
# per-request llm configs
# --------------------------------------------------------------------------- #
def test_house_key_only_runs_allowlisted_models(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot.providers.llm import LLMConfigRejected, check_request_configs, house_models
    from adpilot.config import get_settings

    s = get_settings()
    default = s.anthropic_model
    assert default in house_models("anthropic", s)
    assert check_request_configs([{"provider": "anthropic", "model": default}])[0].model == default
    assert check_request_configs([{"provider": "anthropic"}])[0].model == ""        # -> default
    with pytest.raises(LLMConfigRejected):
        check_request_configs([{"provider": "anthropic", "model": "claude-opus-5-5"}])
    # with their own key, a caller may pick any well-formed model
    out = check_request_configs([{"provider": "anthropic", "api_key": "sk-own", "model": "claude-opus-5-5"}])
    assert out[0].api_key == "sk-own"


def test_extra_house_models_from_env(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_HOUSE_MODELS="openai:gpt-6-mini, anthropic:claude-opus-5-5")
    from adpilot.providers.llm import check_request_configs

    check_request_configs([{"provider": "anthropic", "model": "claude-opus-5-5"}])
    check_request_configs([{"provider": "openai", "model": "gpt-6-mini"}])


@pytest.mark.parametrize("cfg", [
    {"provider": "evil", "api_key": "k", "base_url": "http://169.254.169.254"},
    {"provider": "gemini", "api_key": "k", "model": "../../v1/files?x=y"},
    {"provider": "openai", "api_key": "k", "model": "a b"},
])
def test_rejected_configs(monkeypatch, tmp_path, cfg):
    _fresh(monkeypatch, tmp_path)
    from adpilot.providers.llm import LLMConfigRejected, check_request_configs

    with pytest.raises(LLMConfigRejected):
        check_request_configs([cfg])


def test_base_url_is_never_kept(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot.providers.llm import check_request_configs

    out = check_request_configs([{"provider": "openai", "api_key": "k", "base_url": "https://attacker.example"}])
    assert out[0].base_url == ""
    assert out[0].resolved(__import__("adpilot.config", fromlist=["x"]).get_settings()).base_url \
        == "https://api.openai.com/v1"


def test_gemini_model_is_quoted_in_url(monkeypatch):
    from adpilot.providers import llm

    seen = {}

    def fake_post(url, headers, payload, timeout=60):
        seen["url"] = url
        return {"candidates": [{"content": {"parts": [{"text": "{\"ok\": true}"}]}}]}

    monkeypatch.setattr(llm, "_http_post", fake_post)
    cli = llm._GeminiClient(llm.LLMConfig(provider="gemini", api_key="k", model="m?x=1#y",
                                          base_url="https://generativelanguage.googleapis.com/v1beta"))
    cli.chat_json("s", "u")
    assert seen["url"].endswith("/models/m%3Fx%3D1%23y:generateContent")


def test_generate_rejects_house_key_premium_model_over_http(monkeypatch, tmp_path):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    c.post("/brands", json={"name": "Demo", "slug": "demo"})
    r = c.post("/generate", json={"brand": "demo", "want_images": False,
                                  "llm": [{"provider": "anthropic", "model": "claude-opus-5-5"}]})
    assert r.status_code == 400 and "api_key" in r.json()["detail"]


# --------------------------------------------------------------------------- #
# autopilot launch: same gates + metering as /generate
# --------------------------------------------------------------------------- #
def _tenant(app):
    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo"}).status_code == 200
    return admin, cust, aid


def test_launch_video_blocked_on_trial(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, cust, _ = _tenant(app)
    r = cust.post("/autopilot/launch", json={"brand": "demo", "want_video": True, "want_images": False})
    assert r.status_code == 402 and "free plan" in r.json()["detail"].lower()


def test_launch_meters_rendered_videos(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    admin, cust, aid = _tenant(app)
    admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "pro"})
    from adpilot import billing
    from adpilot.autopilot import Autopilot
    from adpilot.models import Creative, CreativeFormat

    real_launch = Autopilot.launch

    def fake_launch(self, *a, **k):
        # skip the (browser) renderer; pretend one video was rendered per channel
        k["want_images"] = False
        k["want_video"] = False
        res = real_launch(self, *a, **k)
        for r in res:
            r["adset"].variants[0].creatives.append(
                Creative(format=CreativeFormat.square, width=0, height=0, headline="h", subhead="s",
                         cta="c", video_path="/tmp/x.mp4", template="video"))
        return res

    monkeypatch.setattr(Autopilot, "launch", fake_launch)
    r = cust.post("/autopilot/launch", json={"brand": "demo", "platforms": ["meta"], "want_video": True})
    assert r.status_code == 200, r.text
    # one template spot per channel, priced at the "draft" weight (25 credits / 15s)
    assert r.json()["credits_used"] == billing.credits_for("video", 1, quality="draft") == 25
    used = cust.get("/account").json()["credits"]["used"]
    assert used == 25


def test_launch_rejects_house_key_premium_model(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _, cust, _ = _tenant(app)
    r = cust.post("/autopilot/launch", json={"brand": "demo", "want_images": False,
                                             "llm": [{"provider": "openai", "model": "o9-pro-max"}]})
    assert r.status_code == 400


# --------------------------------------------------------------------------- #
# per-account rate limits — one tenant's burst doesn't block another tenant
# --------------------------------------------------------------------------- #
def test_generate_rate_limited_per_account(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_RATE_GENERATE_PER_MIN="2")
    admin, acme = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    acme.post("/auth/signup", json={"email": "a@acme.com", "password": "password1"})
    globex = TestClient(app)
    globex.post("/auth/signup", json={"email": "b@globex.com", "password": "password1"})
    body = {"brand": "nope", "want_images": False}
    assert acme.post("/generate", json=body).status_code == 404
    assert acme.post("/generate", json=body).status_code == 404
    assert acme.post("/generate", json=body).status_code == 429
    assert globex.post("/generate", json=body).status_code == 404     # separate budget


def test_video_and_launch_rate_limited(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_RATE_VIDEO_PER_MIN="1", ADPILOT_RATE_LAUNCH_PER_MIN="1")
    c = TestClient(app)
    assert c.post("/video", json={"brand": "nope"}).status_code == 404
    assert c.post("/video", json={"brand": "nope"}).status_code == 429
    assert c.post("/autopilot/launch", json={"brand": "nope", "want_images": False}).status_code == 400
    assert c.post("/autopilot/launch", json={"brand": "nope", "want_images": False}).status_code == 429
