"""The Anthropic request marks the system prompt as a prompt-cache breakpoint."""
from adpilot.providers.llm import LLMConfig, _AnthropicClient


def test_system_prompt_is_cacheable():
    c = _AnthropicClient(LLMConfig(provider="anthropic", api_key="test-key", model="claude-opus-5-5"))
    _headers, payload = c.build_request("BRAND MEMORY ... task rules", "the user input")
    sysb = payload["system"]
    assert isinstance(sysb, list) and len(sysb) == 1
    assert sysb[0]["type"] == "text" and sysb[0]["text"].startswith("BRAND MEMORY")
    assert "JSON" in sysb[0]["text"]
    assert sysb[0]["cache_control"] == {"type": "ephemeral"}
    assert payload["messages"] == [{"role": "user", "content": "the user input"}]   # volatile part uncached
