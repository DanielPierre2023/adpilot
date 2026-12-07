"""Tests for the multi-provider LLM failover router (no network)."""
import pytest

import adpilot.providers.llm as llm
from adpilot.providers.llm import LLMAllFailed, LLMConfig, LLMRouter, get_llm


class _Boom:
    def __init__(self, msg="quota exceeded"):
        self.msg = msg

    def chat_json(self, *a, **k):
        raise RuntimeError(self.msg)


class _OK:
    def __init__(self, payload):
        self.payload = payload

    def chat_json(self, *a, **k):
        return self.payload


def test_failover_to_next_provider(monkeypatch):
    cfgs = [
        LLMConfig(provider="openai", api_key="k1", model="m1"),
        LLMConfig(provider="anthropic", api_key="k2", model="m2"),
    ]

    def fake_build(cfg):
        return _Boom("429 rate limit") if cfg.provider == "openai" else _OK({"variants": [{"headline": "hi"}]})

    monkeypatch.setattr(llm, "build_client", fake_build)
    router = LLMRouter(cfgs)
    out = router.chat_json("sys", "user")
    assert out == {"variants": [{"headline": "hi"}]}
    assert router.last_provider.startswith("anthropic")   # switched after openai failed


def test_all_providers_fail_raises(monkeypatch):
    monkeypatch.setattr(llm, "build_client", lambda cfg: _Boom())
    router = LLMRouter([LLMConfig(provider="openai", api_key="k", model="m")])
    with pytest.raises(LLMAllFailed):
        router.chat_json("s", "u")


def test_get_llm_from_request_configs():
    router = get_llm(configs=[{"provider": "openai", "api_key": "k", "model": "m"}])
    assert router is not None and router.usable


def test_get_llm_offline_when_no_keys(monkeypatch):
    from adpilot.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "llm_chain", "")
    monkeypatch.setattr(s, "llm_provider", "echo")
    assert get_llm(settings=s) is None


def test_chain_skips_providers_without_keys(monkeypatch):
    # openai has no key -> skipped; only anthropic remains usable
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    router = get_llm(configs=[
        {"provider": "openai"},                         # no key -> dropped at call time
        {"provider": "anthropic", "api_key": "k", "model": "m"},
    ])
    assert router is not None and router.usable
