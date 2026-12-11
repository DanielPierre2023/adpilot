"""LLM router retry policy, chain order, usage accounting and structured
output (all HTTP mocked)."""
from __future__ import annotations

import pytest

import adpilot.providers.llm as llm
from adpilot.providers.base import ProviderHTTPError, ProviderTimeout
from adpilot.providers.costs import llm_cost, usage_from_response
from adpilot.providers.llm import LLMAllFailed, LLMConfig, LLMRouter


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    llm._COOLDOWN.clear()
    llm._SHAPE_CACHE.clear()
    monkeypatch.setattr("adpilot.providers.costs.book_llm_usage", lambda entry, account_id=None: None)
    for k in ("ADPILOT_LLM_RETRIES", "ADPILOT_LLM_DEADLINE_S", "ADPILOT_LLM_PREFER_OPENAI"):
        monkeypatch.delenv(k, raising=False)


class _Seq:
    """Client that raises/returns items from a list in order."""

    def __init__(self, items, usage=None):
        self.items, self.calls, self.last_usage = list(items), 0, usage or {}

    def chat_json(self, *a, **k):
        self.calls += 1
        it = self.items.pop(0)
        if isinstance(it, Exception):
            raise it
        return it


def _cfgs():
    return [LLMConfig(provider="anthropic", api_key="k1", model="claude-sonnet-5-5"),
            LLMConfig(provider="openai", api_key="k2", model="gpt-x")]


def test_rate_limit_retried_once_with_backoff_then_next(monkeypatch):
    a = _Seq([ProviderHTTPError("429", status=429, retry_after=2.0),
              ProviderHTTPError("429", status=429)])
    o = _Seq([{"ok": 1}])
    monkeypatch.setattr(llm, "build_client", lambda c: a if c.provider == "anthropic" else o)
    slept = []
    r = LLMRouter(_cfgs(), sleep=slept.append)
    assert r.chat_json("s", "u") == {"ok": 1}
    assert a.calls == 2 and slept == [2.0]
    assert r.last_provider.startswith("openai")


def test_timeout_is_not_retried(monkeypatch):
    a = _Seq([ProviderTimeout("slow")])
    o = _Seq([{"ok": 1}])
    monkeypatch.setattr(llm, "build_client", lambda c: a if c.provider == "anthropic" else o)
    r = LLMRouter(_cfgs(), sleep=lambda s: None)
    assert r.chat_json("s", "u") == {"ok": 1}
    assert a.calls == 1


def test_auth_error_rests_the_key(monkeypatch):
    a = _Seq([ProviderHTTPError("401", status=401)] + [{"never": 1}] * 3)
    o = _Seq([{"ok": 1}, {"ok": 2}])
    monkeypatch.setattr(llm, "build_client", lambda c: a if c.provider == "anthropic" else o)
    r = LLMRouter(_cfgs(), sleep=lambda s: None)
    assert r.chat_json("s", "u") == {"ok": 1}
    assert r.chat_json("s", "u") == {"ok": 2}
    assert a.calls == 1                       # second call skipped the resting key


def test_deadline_stops_retries(monkeypatch):
    monkeypatch.setenv("ADPILOT_LLM_DEADLINE_S", "0")
    a = _Seq([ProviderHTTPError("503", status=503)] * 3)
    monkeypatch.setattr(llm, "build_client", lambda c: a)
    with pytest.raises(LLMAllFailed):
        LLMRouter(_cfgs()[:1], sleep=lambda s: None).chat_json("s", "u")
    assert a.calls == 0


def test_explicit_chain_order_is_kept(monkeypatch):
    from adpilot.config import Settings

    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    s = Settings()
    s.llm_chain = "anthropic,openai"
    assert [c.provider for c in llm._chain_from_env(s)] == ["anthropic", "openai"]
    monkeypatch.setenv("ADPILOT_LLM_PREFER_OPENAI", "1")
    assert [c.provider for c in llm._chain_from_env(s)] == ["openai", "anthropic"]


def test_usage_and_cost_recorded(monkeypatch):
    booked = []
    monkeypatch.setattr("adpilot.providers.costs.book_llm_usage",
                        lambda entry, account_id=None: booked.append(entry))
    a = _Seq([{"ok": 1}], usage={"tokens_in": 1000, "tokens_out": 500})
    monkeypatch.setattr(llm, "build_client", lambda c: a)
    r = LLMRouter(_cfgs()[:1])
    r.chat_json("s", "u")
    u = r.last_usage
    assert u["tokens_in"] == 1000 and u["tokens_out"] == 500
    assert u["usd"] == pytest.approx((1000 * 2 + 500 * 10) / 1e6)
    assert u["byo"] is True and booked == [u]
    assert r.total_usage()["calls"] == 1


def test_usage_parsers():
    assert usage_from_response("anthropic", {"usage": {"input_tokens": 3, "output_tokens": 4,
                                                       "cache_read_input_tokens": 5}})["cache_read"] == 5
    assert usage_from_response("gemini", {"usageMetadata": {"promptTokenCount": 7,
                                                           "candidatesTokenCount": 2}})["tokens_in"] == 7
    o = usage_from_response("openai", {"usage": {"prompt_tokens": 10, "completion_tokens": 3,
                                                 "prompt_tokens_details": {"cached_tokens": 4}}})
    assert o == {"tokens_in": 6, "tokens_out": 3, "cache_read": 4}
    assert llm_cost("unknown-model", 1_000_000, 0)[1] is True


def test_openai_only_cycles_shapes_on_param_errors(monkeypatch):
    calls = []

    def fake_post(url, headers, payload, timeout=60):
        calls.append(payload)
        if len(calls) == 1:
            raise ProviderHTTPError("HTTP 400: Unsupported parameter: 'max_completion_tokens'", status=400)
        return {"choices": [{"message": {"content": '{"a": 1}'}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1}}

    monkeypatch.setattr(llm, "_http_post", fake_post)
    cli = llm._OpenAICompatClient(LLMConfig(provider="openai", api_key="k", model="m",
                                            base_url="https://api.openai.com/v1"))
    assert cli.chat_json("s", "u") == {"a": 1}
    assert len(calls) == 2
    # the accepted shape is remembered
    cli.chat_json("s", "u")
    assert len(calls) == 3 and "max_tokens" in calls[-1]


def test_openai_rate_limit_is_not_replayed_as_another_shape(monkeypatch):
    calls = []

    def fake_post(url, headers, payload, timeout=60):
        calls.append(payload)
        raise ProviderHTTPError("HTTP 429: rate limit", status=429)

    monkeypatch.setattr(llm, "_http_post", fake_post)
    cli = llm._OpenAICompatClient(LLMConfig(provider="openai", api_key="k", model="m",
                                            base_url="https://api.openai.com/v1"))
    with pytest.raises(ProviderHTTPError):
        cli.chat_json("s", "u")
    assert len(calls) == 1


def test_anthropic_structured_output_and_fallback_without_schema(monkeypatch):
    calls = []
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"],
              "additionalProperties": False}

    def fake_post(url, headers, payload, timeout=60):
        calls.append(payload)
        if len(calls) == 1:
            raise ProviderHTTPError("HTTP 400: output_config.format: schema not supported", status=400)
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text": '{"a": 1}'}],
                "usage": {"input_tokens": 1, "output_tokens": 1}}

    monkeypatch.setattr(llm, "_http_post", fake_post)
    cli = llm._AnthropicClient(LLMConfig(provider="anthropic", api_key="k", model="claude-sonnet-5-5",
                                         base_url="https://api.anthropic.com/v1"))
    assert cli.chat_json("s", "u", schema=schema) == {"a": 1}
    assert calls[0]["output_config"]["format"] == {"type": "json_schema", "schema": schema}
    assert "format" not in calls[1].get("output_config", {})


def test_gemini_structured_output_shape(monkeypatch):
    seen = {}

    def fake_post(url, headers, payload, timeout=60):
        seen.update(payload)
        return {"candidates": [{"content": {"parts": [{"text": '{"a": 2}'}]}}]}

    monkeypatch.setattr(llm, "_http_post", fake_post)
    cli = llm._GeminiClient(LLMConfig(provider="gemini", api_key="k", model="g",
                                      base_url="https://generativelanguage.googleapis.com/v1beta"))
    assert cli.chat_json("s", "u", schema={"type": "object"}) == {"a": 2}
    rf = seen["generationConfig"]["responseFormat"]["text"]
    assert rf["mimeType"] == "APPLICATION_JSON" and "responseMimeType" not in seen["generationConfig"]


def test_http_errors_are_typed(monkeypatch):
    import httpx

    from adpilot.providers import base

    class R:
        status_code = 429
        text = "slow down"
        headers = {"retry-after": "3"}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: R())
    with pytest.raises(ProviderHTTPError) as ei:
        base._http_post("https://api.x.test/v1", {}, {})
    assert ei.value.status == 429 and ei.value.retry_after == 3.0 and ei.value.transient
    assert isinstance(ei.value, RuntimeError)

    def boom(*a, **k):
        raise httpx.ReadTimeout("t")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(ProviderTimeout):
        base._http_post("https://api.x.test/v1", {}, {})


def test_cache_read_prices_follow_the_published_table():
    # Anthropic list prices: Opus 5.5 cache reads $0.20/MTok, Sonnet 5.5 $0.10, Fable 5.2 $0.20
    assert llm_cost("claude-opus-5-5", 0, 0, cache_read=1_000_000)[0] == 0.20
    assert llm_cost("claude-sonnet-5-5", 0, 0, cache_read=1_000_000)[0] == 0.10
    assert llm_cost("claude-fable-5-2", 0, 0, cache_read=1_000_000)[0] == 0.20
    # unlisted cache price: 10% of the input price
    assert llm_cost("claude-sonnet-4-6", 0, 0, cache_read=1_000_000)[0] == 0.30
