"""Speech-to-text for the twin consent check (the spoken code must be heard in the clip).

Providers, tried in order on the HOUSE keys only (the consent clip is the account's own
recording and never goes through a customer key):

* ElevenLabs — ``POST https://api.elevenlabs.io/v1/speech-to-text`` (multipart ``file`` +
  ``model_id`` ``scribe_v2``; the answer's ``text``).
* OpenAI     — ``POST https://api.openai.com/v1/audio/transcriptions`` (multipart ``file`` +
  ``model`` ``gpt-4o-mini-transcribe``; the answer's ``text``).

No key configured -> :func:`available` is False and twin creation is closed (503), so a
consent is never recorded without the check. The transcript is used for the digit check
only and is not stored.
"""
from __future__ import annotations

import logging
from typing import Optional

_log = logging.getLogger("adpilot.twin.stt")

EL_MODEL = "scribe_v2"
OA_MODEL = "gpt-4o-mini-transcribe"
MAX_BYTES = 24 * 1024 * 1024


def _key(names: tuple) -> str:
    from ..video.tts import _key as tts_key

    return tts_key("house", None, (), names)


def available() -> bool:
    return bool(_key(("ELEVENLABS_API_KEY",)) or _key(("OPENAI_API_KEY",)))


def _post(url: str, headers: dict, data: dict, audio: bytes) -> Optional[str]:
    import httpx

    r = httpx.post(url, headers=headers, data=data, files={"file": ("consent.mp3", audio, "audio/mpeg")},
                   timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code} from {url.split('/')[2]}")
    body = r.json()
    text = body.get("text") if isinstance(body, dict) else None
    return str(text) if text else None


def transcribe(audio: bytes, language: str = "en") -> Optional[str]:
    """The words of ``audio`` (MP3), or None when no provider is configured / all failed."""
    if not audio or len(audio) > MAX_BYTES:
        return None
    lang = (language or "en")[:2].lower()
    el = _key(("ELEVENLABS_API_KEY",))
    if el:
        try:
            out = _post("https://api.elevenlabs.io/v1/speech-to-text", {"xi-api-key": el},
                        {"model_id": EL_MODEL, "language_code": lang}, audio)
            if out:
                return out
        except Exception as e:
            _log.warning("ElevenLabs transcription failed: %s", type(e).__name__)
    oa = _key(("OPENAI_API_KEY",))
    if oa:
        try:
            return _post("https://api.openai.com/v1/audio/transcriptions", {"Authorization": f"Bearer {oa}"},
                         {"model": OA_MODEL, "language": lang, "response_format": "json"}, audio)
        except Exception as e:
            _log.warning("OpenAI transcription failed: %s", type(e).__name__)
    return None
