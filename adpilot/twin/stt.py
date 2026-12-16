"""Speech-to-text for the twin consent check (the spoken code must be heard in the clip).

Providers, tried in order on the HOUSE keys only (the consent clip is the account's own
recording and never goes through a customer key):

* ElevenLabs — ``POST https://api.elevenlabs.io/v1/speech-to-text`` (multipart ``file`` +
  ``model_id`` ``scribe_v2``; the answer's ``text``).
* OpenAI     — ``POST https://api.openai.com/v1/audio/transcriptions`` (multipart ``file`` +
  ``model`` ``gpt-4o-mini-transcribe``; the answer's ``text``).
* WaveSpeed  — the house aggregator's Whisper Turbo (``wavespeed-ai/openai-whisper-turbo``,
  $0.0007 per second of audio, no timestamps): the clip goes up through the aggregator's
  upload endpoint, the task is submitted and polled; the transcript is in ``outputs``. Used
  when neither direct key is set, so the platform's one key opens Twin Studio too.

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
WS_MODEL = "wavespeed-ai/openai-whisper-turbo"
WS_USD_PER_S = 0.0007
WS_POLL_S = 2.0
WS_MAX_WAIT_S = 120.0
MAX_BYTES = 24 * 1024 * 1024
_WS_LANGS = frozenset("af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi "
                      "hr ht hu hy id is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn "
                      "no oc pa pl ps pt ro ru sa sd si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi "
                      "yi yo zh yue".split())


def _key(names: tuple) -> str:
    from ..video.tts import _key as tts_key

    return tts_key("house", None, (), names)


def _ws():
    from ..providers import video_router as vr

    try:
        p = vr.get_provider("wavespeed")
    except KeyError:
        return None, ""
    return p, vr.house_key(p)


def available() -> bool:
    if _key(("ELEVENLABS_API_KEY",)) or _key(("OPENAI_API_KEY",)):
        return True
    p, key = _ws()
    return bool(p and key)


def _ws_transcribe(audio: bytes, lang: str, account_id: Optional[str]) -> Optional[str]:
    """Upload, submit, poll (bounded); the list price per second is recorded as house spend."""
    import json
    import time

    from ..providers import video_router as vr
    from ..video import pipeline as pl
    from ..video.fetch import fetch_media

    p, key = _ws()
    if not (p and key):
        return None
    aid = pl._aid(account_id)
    seconds = max(1, int(round(len(audio) / 16000)))      # a rough MP3 length (128 kbit/s) for the cap check
    usd = round(seconds * WS_USD_PER_S, 4)
    if not pl._house_budget_ok(aid, usd):
        _log.info("house transcription skipped: budget")
        return None
    try:
        url = p._upload(audio, "audio/mpeg", key, "consent")
        sub = p._submit_json(WS_MODEL, {"audio": url, "language": lang if lang in _WS_LANGS else "auto",
                                        "enable_timestamps": False}, key)
    except vr.ProviderError as e:
        _log.warning("house transcription refused: %s", type(e).__name__)
        return None
    pl._record_spend(aid, usd)
    deadline = time.monotonic() + WS_MAX_WAIT_S
    while True:
        st, body = vr._http("GET", f"{p.BASE}/predictions/{sub.ref}/result",
                            headers={"Authorization": f"Bearer {key}"}, timeout=30)
        d = p._data(st, body, "wavespeed")
        state = str(d.get("status") or "").lower()
        if state == "completed":
            outs = d.get("outputs") or []
            out = outs[0] if isinstance(outs, list) and outs else None
            if isinstance(out, dict):
                out = out.get("text") or out.get("transcript") or out.get("transcription")
            if isinstance(out, str) and out.startswith("https://"):
                raw = fetch_media(out) or b""
                try:
                    body = json.loads(raw.decode("utf-8"))
                    out = body.get("text") if isinstance(body, dict) else None
                except Exception:
                    out = raw.decode("utf-8", "replace")
            return str(out).strip() if isinstance(out, str) and out.strip() else None
        if state in ("failed", "cancelled", "canceled", "timeout", "deleted"):
            _log.warning("house transcription failed upstream: %s", str(d.get("error") or state)[:120])
            return None
        if time.monotonic() > deadline:
            _log.warning("house transcription timed out")
            return None
        time.sleep(WS_POLL_S)


def _post(url: str, headers: dict, data: dict, audio: bytes) -> Optional[str]:
    import httpx

    r = httpx.post(url, headers=headers, data=data, files={"file": ("consent.mp3", audio, "audio/mpeg")},
                   timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code} from {url.split('/')[2]}")
    body = r.json()
    text = body.get("text") if isinstance(body, dict) else None
    return str(text) if text else None


def transcribe(audio: bytes, language: str = "en", account_id: Optional[str] = None) -> Optional[str]:
    """The words of ``audio`` (MP3), or None when no provider is configured / all failed.
    ``account_id`` only attributes the aggregator's cost (house spend); keys are the house's."""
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
    try:
        return _ws_transcribe(audio, lang, account_id)
    except Exception as e:
        _log.warning("house transcription failed: %s", type(e).__name__)
        return None
