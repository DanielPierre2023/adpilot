"""Provider defaults and the Anthropic request shape for current Claude models.

All HTTP is mocked: ``_http_post`` is replaced, nothing leaves the process."""
from __future__ import annotations

import pytest

from adpilot.config import Settings
from adpilot.providers import llm as llm_mod
from adpilot.providers.llm import LLMConfig, LLMRouter, _AnthropicClient, chat_fast


def _client(model: str, fast_model: str = "") -> _AnthropicClient:
    return _AnthropicClient(LLMConfig(provider="anthropic", api_key="test-key", model=model,
                                      base_url="https://api.anthropic.com/v1",
                                      label="anthropic", fast_model=fast_model))


def _reply(text: str, stop: str = "end_turn") -> dict:
    # Current models return a thinking block (empty text by default) before the text.
    return {"id": "msg_test", "type": "message", "role": "assistant", "stop_reason": stop,
            "content": [{"type": "thinking", "thinking": "", "signature": "sig"},
                        {"type": "text", "text": text}]}


@pytest.fixture
def capture(monkeypatch):
    calls: list[dict] = []
    replies: list = []

    def fake_post(url, headers, payload, timeout=60):
        calls.append({"url": url, "headers": dict(headers), "payload": payload, "timeout": timeout})
        r = replies.pop(0) if replies else _reply('{"ok": true}')
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm_mod, "_http_post", fake_post)
    monkeypatch.delenv("ADPILOT_ANTHROPIC_EFFORT", raising=False)
    monkeypatch.delenv("ADPILOT_ANTHROPIC_FALLBACKS", raising=False)
    return calls, replies


def test_defaults_use_current_models(monkeypatch):
    for k in ("ADPILOT_ANTHROPIC_MODEL", "ADPILOT_ANTHROPIC_FAST_MODEL", "ADPILOT_GEMINI_MODEL",
              "ADPILOT_GEMINI_IMAGE_MODEL"):
        monkeypatch.delenv(k, raising=False)
    s = Settings()
    assert s.anthropic_model == "claude-sonnet-5-5"
    assert s.anthropic_fast_model == "claude-haiku-5-5"
    assert s.gemini_model == "gemini-3.8-flash"
    assert s.gemini_image_model == "gemini-3.1-flash-image"


def test_sonnet_55_request_has_no_temperature_and_uses_fallbacks(capture):
    calls, _ = capture
    out = _client("claude-sonnet-5-5").chat_json("sys", "user", max_tokens=1200)
    assert out == {"ok": True}
    p, h = calls[0]["payload"], calls[0]["headers"]
    assert calls[0]["url"] == "https://api.anthropic.com/v1/messages"
    assert "temperature" not in p and "top_p" not in p and "top_k" not in p
    assert "thinking" not in p  # adaptive by default; budget_tokens would be a 400
    assert p["model"] == "claude-sonnet-5-5"
    assert p["output_config"] == {"effort": "medium"}
    assert p["max_tokens"] >= 8000  # headroom for adaptive thinking
    assert h["anthropic-beta"] == "server-side-fallback-2026-07-01"
    assert p["fallbacks"] == "default"
    assert h["x-api-key"] == "test-key" and "test-key" not in calls[0]["url"]


def test_haiku_55_has_no_server_fallback(capture):
    calls, _ = capture
    _client("claude-haiku-5-5").chat_json("sys", "user")
    p, h = calls[0]["payload"], calls[0]["headers"]
    assert "temperature" not in p
    assert "fallbacks" not in p and "anthropic-beta" not in h


def test_older_model_keeps_temperature(capture):
    calls, _ = capture
    _client("claude-sonnet-4-6").chat_json("sys", "user", max_tokens=900)
    p = calls[0]["payload"]
    assert p["temperature"] == 0.8
    assert p["max_tokens"] == 900
    assert "output_config" not in p and "fallbacks" not in p


@pytest.mark.parametrize("model", ["claude-opus-5-5", "claude-opus-4-8", "claude-opus-4-7",
                                   "claude-fable-5-2", "claude-sonnet-5"])
def test_no_temperature_on_current_family(capture, model):
    calls, _ = capture
    _client(model).chat_json("sys", "user")
    assert "temperature" not in calls[0]["payload"]


def test_fast_call_uses_fast_model_at_low_effort(capture):
    calls, _ = capture
    _client("claude-sonnet-5-5", fast_model="claude-haiku-5-5").chat_json("s", "u", 500, fast=True)
    p = calls[0]["payload"]
    assert p["model"] == "claude-haiku-5-5"
    assert p["output_config"] == {"effort": "low"}
    assert "fallbacks" not in p


def test_effort_env_is_validated(capture, monkeypatch):
    calls, _ = capture
    monkeypatch.setenv("ADPILOT_ANTHROPIC_EFFORT", "High")
    _client("claude-sonnet-5-5").chat_json("s", "u")
    monkeypatch.setenv("ADPILOT_ANTHROPIC_EFFORT", "ludicrous")
    _client("claude-sonnet-5-5").chat_json("s", "u")
    assert calls[0]["payload"]["output_config"] == {"effort": "high"}
    assert calls[1]["payload"]["output_config"] == {"effort": "medium"}


def test_fallbacks_can_be_disabled(capture, monkeypatch):
    calls, _ = capture
    monkeypatch.setenv("ADPILOT_ANTHROPIC_FALLBACKS", "0")
    _client("claude-sonnet-5-5").chat_json("s", "u")
    assert "fallbacks" not in calls[0]["payload"]
    assert "anthropic-beta" not in calls[0]["headers"]


def test_only_text_blocks_are_parsed(capture):
    _, replies = capture
    replies.append({"stop_reason": "end_turn", "content": [
        {"type": "thinking", "thinking": "{\"wrong\": 1}", "signature": "x"},
        {"type": "text", "text": "```json\n{\"headline\": \"Hi\"}\n```"}]})
    assert _client("claude-sonnet-5-5").chat_json("s", "u") == {"headline": "Hi"}


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_refusal_and_truncation_raise(capture, stop):
    _, replies = capture
    replies.append(_reply('{"partial": ', stop=stop))
    with pytest.raises(RuntimeError):
        _client("claude-sonnet-5-5").chat_json("s", "u")


def test_router_moves_on_after_refusal(capture):
    calls, replies = capture
    replies.extend([_reply("", stop="refusal"), _reply('{"ok": 2}')])
    r = LLMRouter([LLMConfig(provider="anthropic", api_key="k1", model="claude-sonnet-5-5"),
                   LLMConfig(provider="anthropic", api_key="k2", model="claude-opus-5-5",
                             label="backup")])
    assert r.chat_json("s", "u") == {"ok": 2}
    assert r.last_provider == "backup:claude-opus-5-5"
    assert len(calls) == 2


def test_router_fast_resolves_fast_model_from_settings(capture, monkeypatch):
    calls, _ = capture
    monkeypatch.delenv("ADPILOT_ANTHROPIC_FAST_MODEL", raising=False)
    r = LLMRouter([LLMConfig(provider="anthropic", api_key="k1")], settings=Settings())
    assert chat_fast(r, "s", "u", 300) == {"ok": True}
    assert calls[0]["payload"]["model"] == "claude-haiku-5-5"
    assert r.last_provider == "anthropic:claude-haiku-5-5"
    r.chat_json("s", "u")
    assert calls[1]["payload"]["model"] == "claude-sonnet-5-5"


def test_explicit_model_is_not_swapped_for_fast(capture):
    calls, _ = capture
    r = LLMRouter([LLMConfig(provider="anthropic", api_key="k1", model="claude-opus-5-5")],
                  settings=Settings())
    chat_fast(r, "s", "u")
    assert calls[0]["payload"]["model"] == "claude-opus-5-5"


def test_request_configs_cannot_set_fast_model():
    from adpilot.providers.llm import check_request_configs

    out = check_request_configs([{"provider": "anthropic", "fast_model": "claude-fable-5-2"}],
                                settings=Settings())
    assert out[0].fast_model == ""
    resolved = out[0].resolved(Settings())
    assert resolved.fast_model != "claude-fable-5-2"


def test_chat_fast_accepts_plain_objects():
    class Stub:
        def chat_json(self, system, user, max_tokens=1200):
            return {"n": max_tokens}

    assert chat_fast(Stub(), "s", "u", 77) == {"n": 77}
