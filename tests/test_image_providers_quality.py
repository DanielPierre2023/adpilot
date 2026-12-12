"""ENG-11: image requests carry the quality that is billed and the native aspect ratio.

All HTTP is mocked (``_http_post``); no provider is contacted.
"""
from __future__ import annotations

import base64

import pytest

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()


@pytest.fixture()
def captured(monkeypatch):
    calls = []

    def fake_post(url, headers, payload, timeout=60):
        calls.append({"url": url, "payload": payload})
        if "openai" in url:
            return {"data": [{"b64_json": PNG}]}
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": PNG}}]}}]}

    monkeypatch.setattr("adpilot.providers.images._http_post", fake_post)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("GEMINI_API_KEY", "g-test-not-real")
    return calls


def _settings(**kw):
    from adpilot.config import Settings

    s = Settings()
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def test_openai_sends_quality_and_native_size(captured):
    from adpilot.providers.images import OpenAIImageProvider, generate_with

    p = OpenAIImageProvider(_settings(openai_image_model="gpt-image-2"))
    assert generate_with(p, "a scene", 1080, 1920, quality="high")
    body = captured[-1]["payload"]
    assert body["quality"] == "high"
    w, h = (int(v) for v in body["size"].split("x"))
    assert w % 16 == 0 and h % 16 == 0 and abs(w / h - 1080 / 1920) < 0.02
    assert p.last == {"model": "gpt-image-2", "size": body["size"], "quality": "high"}


def test_openai_legacy_models_use_standard_sizes(captured):
    from adpilot.providers.images import OpenAIImageProvider

    p = OpenAIImageProvider(_settings(openai_image_model="gpt-image-1.5"))
    p.generate("x", 1200, 628, quality="medium")
    assert captured[-1]["payload"]["size"] == "1536x1024"
    assert (1024, 1536) in p.candidate_sizes()



@pytest.mark.parametrize("model", ["gpt-image-2.6-flare", "gpt-image-2.6-sunburst", "gpt-image-2.5-flare"])
def test_openai_sunburst_and_flare_get_native_sizes(captured, model):
    # OpenAI image guide: Sunburst/Flare accept WIDTHxHEIGHT, multiples of 16, 1:3..3:1,
    # 655,360..8,294,400 pixels (gpt-image-2 shuts down 2027-02-10; these replace it)
    from adpilot.providers.images import OpenAIImageProvider

    p = OpenAIImageProvider(_settings(openai_image_model=model))
    p.generate("x", 1200, 628, quality="medium")
    w, h = (int(v) for v in captured[-1]["payload"]["size"].split("x"))
    assert w % 16 == 0 and h % 16 == 0 and 655_360 <= w * h <= 8_294_400
    assert abs(w / h - 1200 / 628) < 0.03

def test_gemini_sends_the_nearest_aspect_ratio(captured):
    from adpilot.providers.images import GoogleImageProvider, nearest_gemini_aspect

    p = GoogleImageProvider(_settings(gemini_image_model="gemini-2.5-flash-image"))
    p.generate("x", 1080, 1350)
    assert captured[-1]["payload"]["generationConfig"]["imageConfig"] == {"aspectRatio": "4:5"}
    assert nearest_gemini_aspect(1200, 628) == "16:9"
    assert nearest_gemini_aspect(1000, 1500) == "2:3"
    assert nearest_gemini_aspect(1080, 1920) == "9:16"


def test_gemini_retries_without_image_config(monkeypatch):
    from adpilot.providers import images

    seen = []

    def post(url, headers, payload, timeout=60):
        seen.append(payload)
        if "imageConfig" in payload["generationConfig"]:
            raise RuntimeError("HTTP 400 from generativelanguage.googleapis.com: unknown field imageConfig")
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": PNG}}]}}]}

    monkeypatch.setattr(images, "_http_post", post)
    monkeypatch.setenv("GEMINI_API_KEY", "g-test-not-real")
    p = images.GoogleImageProvider(_settings(gemini_image_model="old-model"))
    assert p.generate("x", 1080, 1350) and len(seen) == 2 and p.last["aspect"] == "1:1"


def test_generate_with_supports_three_argument_providers():
    from adpilot.providers.images import generate_with

    class Old:
        def generate(self, prompt, w, h):
            return b"ok"

    assert generate_with(Old(), "p", 10, 10, quality="high") == b"ok"


def test_cost_is_booked_at_the_quality_sent():
    from adpilot.providers.images import QUALITY_FOR_TIER, estimate_image_cost

    assert QUALITY_FOR_TIER["standard"] == "medium"
    assert estimate_image_cost("openai", QUALITY_FOR_TIER["premium"]) > estimate_image_cost("openai", "medium")


@pytest.mark.parametrize("err", ["HTTP 500 from x: oops", "HTTP 429 from x: slow down", "timed out"])
def test_transient_errors_are_not_retried_with_fewer_parameters(monkeypatch, err):
    """Only a parameter rejection (HTTP 400/422) earns a second, cheaper request; a
    timeout or server error goes straight to the caller's provider failover."""
    from adpilot.providers import images

    seen = []

    def post(url, headers, payload, timeout=60):
        seen.append(payload)
        raise RuntimeError(err)

    monkeypatch.setattr(images, "_http_post", post)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("GEMINI_API_KEY", "g-test-not-real")
    for p in (images.GoogleImageProvider(_settings()), images.OpenAIImageProvider(_settings())):
        seen.clear()
        with pytest.raises(RuntimeError):
            p.generate("x", 1080, 1350)
        assert len(seen) == 1, p.name


def test_openai_retries_a_rejected_parameter_set(monkeypatch):
    from adpilot.providers import images

    seen = []

    def post(url, headers, payload, timeout=60):
        seen.append(payload)
        if "quality" in payload:
            raise RuntimeError("HTTP 400 from api.openai.com: unknown parameter quality")
        return {"data": [{"b64_json": PNG}]}

    monkeypatch.setattr(images, "_http_post", post)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    p = images.OpenAIImageProvider(_settings(openai_image_model="gpt-image-1"))
    assert p.generate("x", 1080, 1350) and len(seen) == 3 and "quality" not in seen[-1]
