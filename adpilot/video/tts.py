"""Voice-over (text-to-speech) for video spots.

Providers, tried in order (APIs checked Dec 2026):

* ``elevenlabs`` — ``POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps``
  (``xi-api-key``; ``model_id`` default ``eleven_v4``, override ``ADPILOT_ELEVENLABS_MODEL``;
  voice default ``ADPILOT_ELEVENLABS_VOICE``). Multilingual; the answer carries the audio
  (base64) and character timestamps, which become the captions' word times.
* ``openai``     — ``POST https://api.openai.com/v1/audio/speech`` (``gpt-4o-mini-tts``,
  override ``ADPILOT_OPENAI_TTS_MODEL``). OpenAI has deprecated this endpoint's models
  with shutdown on 2027-01-06; ElevenLabs is therefore first in the chain.

Keys: the account's own key when the render runs on BYO keys (``source="byo"``),
otherwise the house key. No key configured -> no voice-over (the render still
succeeds and reports ``voiceover: "skipped"``). Voice-over is included in the
video's credit price; it is never billed separately.

    synth(text, voice, language, source, account) -> bytes (MP3) | None
    synth_timed(...)                                 -> (bytes | None, [captions.Word] | None)
"""
from __future__ import annotations

import logging
import re
from typing import Optional

_log = logging.getLogger("adpilot.video.tts")

OPENAI_VOICES = ("alloy", "ash", "ballad", "coral", "echo", "fable", "onyx", "nova", "sage",
                 "shimmer", "verse", "marin", "cedar")
VOICES = [{"id": "", "label": "No voice-over"},
          {"id": "warm", "label": "Warm"}, {"id": "bright", "label": "Bright"},
          {"id": "deep", "label": "Deep"}, {"id": "calm", "label": "Calm"}]
_STYLE_TO_OPENAI = {"warm": "coral", "bright": "nova", "deep": "onyx", "calm": "sage"}
_EL_VOICE_RE = re.compile(r"^[A-Za-z0-9]{10,40}$")
MAX_CHARS = 1500


def _key(source: str, account: Optional[dict], account_names: tuple, env_names: tuple) -> str:
    from .. import accounts, secrets

    if source == "byo":
        for n in account_names:
            k = accounts.key_for(account, n)
            if k:
                return k
        return ""
    tok = secrets.set_key_overrides({})
    try:
        return secrets.get_secret(*env_names)
    finally:
        secrets.reset_key_overrides(tok)


def _post(url: str, headers: dict, body: dict, timeout: int = 60) -> bytes:
    import httpx

    r = httpx.post(url, headers=headers, json=body, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code} from {url.split('/')[2]}")
    ctype = r.headers.get("content-type", "")
    if "json" in ctype and "with-timestamps" not in url:
        raise RuntimeError("TTS returned JSON instead of audio")
    return r.content


def available(source: str = "house", account: Optional[dict] = None) -> bool:
    return bool(_key(source, account, ("elevenlabs",), ("ELEVENLABS_API_KEY",))
                or _key(source, account, ("openai",), ("OPENAI_API_KEY",)))


def synth(text: str, voice: str = "", language: str = "en", *, source: str = "house",
          account: Optional[dict] = None) -> Optional[bytes]:
    """MP3 bytes for ``text``, or None when no provider is configured / all failed."""
    audio, _ = synth_timed(text, voice, language, source=source, account=account)
    return audio


def _el_timed(raw: bytes) -> tuple[Optional[bytes], Optional[list]]:
    """The ``with-timestamps`` answer: (audio, words) — or (audio, None) when the body is
    plain audio (a provider that ignored the suffix, or a test double)."""
    import base64
    import json

    if not raw[:1] == b"{":
        return raw, None
    try:
        d = json.loads(raw.decode("utf-8"))
        audio = base64.b64decode(d.get("audio_base64") or "")
        al = d.get("alignment") or d.get("normalized_alignment") or {}
        from .captions import words_from_alignment

        words = words_from_alignment(al.get("characters") or [], al.get("character_start_times_seconds") or [],
                                     al.get("character_end_times_seconds") or [])
        return (audio or None), (words or None)
    except Exception:
        return None, None


def synth_timed(text: str, voice: str = "", language: str = "en", *, source: str = "house",
                account: Optional[dict] = None) -> tuple[Optional[bytes], Optional[list]]:
    """(MP3 bytes, word times) for ``text``. The words (``captions.Word``, seconds from
    the start of the audio) come from ElevenLabs' ``with-timestamps`` endpoint; OpenAI
    returns none, and the captions are then timed by word length. (None, None) when no
    provider is configured or all failed."""
    import os

    text = re.sub(r"\s+", " ", text or "").strip()[:MAX_CHARS]
    if not text or not voice:
        return None, None
    el = _key(source, account, ("elevenlabs",), ("ELEVENLABS_API_KEY",))
    if el:
        vid = (os.environ.get("ADPILOT_ELEVENLABS_VOICE") or "JBFqnCBsd6RMkjVDRZzb").strip()
        if not _EL_VOICE_RE.match(vid):
            vid = "JBFqnCBsd6RMkjVDRZzb"
        try:
            raw = _post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps"
                        "?output_format=mp3_44100_128",
                        {"xi-api-key": el, "Content-Type": "application/json"},
                        {"text": text, "model_id": (os.environ.get("ADPILOT_ELEVENLABS_MODEL") or "eleven_v4"),
                         "language_code": (language or "en")[:2]})
            audio, words = _el_timed(raw)
            if audio:
                return audio, words
            _log.warning("ElevenLabs TTS returned no audio")
        except Exception as e:
            _log.warning("ElevenLabs TTS failed: %s", type(e).__name__)
    oa = _key(source, account, ("openai",), ("OPENAI_API_KEY",))
    if oa:
        v = _STYLE_TO_OPENAI.get(voice, voice if voice in OPENAI_VOICES else "coral")
        try:
            return _post("https://api.openai.com/v1/audio/speech",
                         {"Authorization": f"Bearer {oa}", "Content-Type": "application/json"},
                         {"model": os.environ.get("ADPILOT_OPENAI_TTS_MODEL") or "gpt-4o-mini-tts",
                          "input": text, "voice": v, "response_format": "mp3",
                          "instructions": f"Speak naturally in the language of the text ({language}), "
                                          "like a premium commercial voice-over."}), None
        except Exception as e:
            _log.warning("OpenAI TTS failed: %s", type(e).__name__)
    return None, None
