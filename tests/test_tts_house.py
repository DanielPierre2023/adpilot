"""The house voice-over runs on the aggregator key when no direct speech key is set:
every spot gets its voice (and the presenter feature turns on) with the keys the
platform already has. Provider HTTP is mocked; no real API."""
from __future__ import annotations

import pytest

from tests.test_video_pipeline import _png, env  # noqa: F401  (fixture)

SPEECH_URL = "https://api.wavespeed.ai/api/v3/minimax/speech-2.8-hd"


class SpeechWaveSpeed:
    def __init__(self, *, fail=False, pending=1):
        self.calls, self.polls, self.fail, self.pending = [], 0, fail, pending

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        assert headers["Authorization"] == "Bearer house-ws-key" and "house-ws-key" not in url
        self.calls.append({"method": method, "url": url, "body": json_body})
        if method == "POST":
            return 200, {"code": 200, "data": {"id": "pred-speech-0001", "status": "created"}}
        self.polls += 1
        if self.polls <= self.pending:
            return 200, {"code": 200, "data": {"status": "processing", "outputs": []}}
        if self.fail:
            return 200, {"code": 200, "data": {"status": "failed", "error": "model error", "outputs": []}}
        return 200, {"code": 200, "data": {"status": "completed", "outputs": ["https://cdn.wavespeed.example/vo.mp3"]}}


def _house(env, monkeypatch, ws):
    from adpilot.video import tts

    for k in ("ELEVENLABS_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("WAVESPEED_API_KEY", "house-ws-key")
    monkeypatch.setattr(env["vr"], "_http", ws)
    monkeypatch.setattr(tts, "WS_POLL_S", 0.0)
    monkeypatch.setattr(tts, "fetch_media", lambda url, **k: b"ID3fake-mp3" if url.endswith(".mp3") else b"", raising=False)
    import adpilot.video.fetch as fetch

    monkeypatch.setattr(fetch, "fetch_media", lambda url, **k: b"ID3fake-mp3" if url.endswith(".mp3") else b"")


def test_house_voice_runs_on_the_aggregator_when_no_direct_key_is_set(env, monkeypatch):
    from adpilot import entitlements as ent
    from adpilot.video import tts

    ws = SpeechWaveSpeed()
    _house(env, monkeypatch, ws)
    assert tts.available("house") is True
    assert tts.available("byo", {"id": env["aid"]}) is False         # an own key is still an own key
    audio, words = tts.synth_timed("Hi, I'm Mara from Demo.", "deep", "ro", source="house", account={"id": env["aid"]})
    assert audio == b"ID3fake-mp3" and words is None
    post = [c for c in ws.calls if c["method"] == "POST"]
    assert len(post) == 1 and post[0]["url"] == SPEECH_URL
    body = post[0]["body"]
    assert body["text"] == "Hi, I'm Mara from Demo." and body["voice_id"] == "Deep_Voice_Man"
    assert body["format"] == "mp3" and body["language_boost"] == "Romanian"
    assert ws.polls == 2
    # the list price (one 1k-character unit) is counted as house spend for the account
    assert float(ent.snapshot(env["aid"])["houseSpendUsd"]) == pytest.approx(0.10)
    # every style maps to a stock voice; unknown styles get the friendly default
    assert {tts.WS_VOICES[v["id"]] for v in tts.VOICES if v["id"]} == {"Friendly_Person", "Lively_Girl",
                                                                       "Deep_Voice_Man", "Calm_Woman"}


def test_house_voice_failures_fall_back_to_no_voice_not_an_exception(env, monkeypatch):
    from adpilot.video import tts

    ws = SpeechWaveSpeed(fail=True)
    _house(env, monkeypatch, ws)
    assert tts.synth("Hello there, friend.", "warm", "en", source="house") is None
    # no key at all: not available, nothing called
    monkeypatch.delenv("WAVESPEED_API_KEY")
    ws2 = SpeechWaveSpeed()
    monkeypatch.setattr(env["vr"], "_http", ws2)
    assert tts.available("house") is False
    assert tts.synth("Hello there, friend.", "warm", "en", source="house") is None and ws2.calls == []


def test_direct_keys_still_win_over_the_aggregator(env, monkeypatch):
    from adpilot.video import tts

    ws = SpeechWaveSpeed()
    _house(env, monkeypatch, ws)
    monkeypatch.setenv("OPENAI_API_KEY", "house-oa-key")
    seen = {}

    def fake_post(url, headers, body, timeout=60):
        seen["url"] = url
        return b"ID3openai"

    monkeypatch.setattr(tts, "_post", fake_post)
    audio, _ = tts.synth_timed("Hello there.", "warm", "en", source="house")
    assert audio == b"ID3openai" and seen["url"].startswith("https://api.openai.com/") and ws.calls == []
