"""API: /providers must report the chain WITHOUT ever returning key values."""
import os

from fastapi.testclient import TestClient


def _client(monkeypatch, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    # rebuild cached settings so env is picked up
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_providers_reports_chain_without_leaking_keys(monkeypatch):
    c = _client(
        monkeypatch,
        ADPILOT_LLM_CHAIN="anthropic,openai,gemini",
        ANTHROPIC_API_KEY="sk-ant-TOPSECRET",
        OPENAI_API_KEY="",
    )
    r = c.get("/providers")
    assert r.status_code == 200
    body = r.text
    data = r.json()
    # the secret must never appear anywhere in the response
    assert "TOPSECRET" not in body
    # but presence is reported as a boolean
    chain = {p["provider"]: p for p in data["llm_chain"]}
    assert chain["anthropic"]["has_key"] is True
    assert chain["openai"]["has_key"] is False
    assert data["store"] == "json"
    assert all("api_key" not in p for p in data["llm_chain"])
