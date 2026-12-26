"""Generative video providers behind one asynchronous interface, plus the router.

Providers (APIs checked against the vendors' current docs, Dec 2026):

* ``veo``      — Google Veo through the Gemini API long-running predict interface
  (``POST /v1beta/models/{model}:predictLongRunning``, poll the operation, download
  ``generateVideoResponse.generatedSamples[0].video.uri`` with the API key).
  Clips are 4, 6 or 8 s; 1080p and 4K are 8 s only; aspect 16:9 or 9:16.
  **Off unless configured:** Google shut down the Veo 3.1 preview models
  (``veo-3.1-[lite-|fast-]generate-preview``) in the Gemini API on 2026-10-22 and
  points to ``gemini-omni-1.2-flash`` (a different, Interactions API). Veo is only
  offered for a quality whose model id is set in ``ADPILOT_VEO_MODEL_<QUALITY>``
  (a model that still serves ``predictLongRunning``); otherwise it is left out of
  every chain, so no render spends a provider try on a model that no longer exists.
* ``kling``    — Kling 3.0 on fal.ai's queue (``fal-ai/kling-video/v3/{standard|pro|4k}/
  {text|image}-to-video``), 3-15 s clips.
* ``seedance`` — Seedance 2.0 on fal.ai (``bytedance/seedance-2.0[/fast]/
  {text|image}-to-video``), 4-15 s, up to 720p (no 4K).
* ``runway``   — Runway Gen-4.5 (``POST /v1/text_to_video`` | ``/v1/image_to_video``,
  ``X-Runway-Version: 2024-11-06``, poll ``GET /v1/tasks/{id}``), 2-10 s.
* ``wavespeed`` — WaveSpeed.ai, an aggregator like fal (``POST api.wavespeed.ai/api/v3/
  {model}/{text|image}-to-video`` → ``data.id``, poll ``GET /predictions/{id}/result``,
  ``data.outputs[0]``; start frames go up first through ``POST /media/upload/binary``).
  One model per quality (``ADPILOT_WAVESPEED_MODEL_<QUALITY>``; defaults: MiniMax H3
  for draft, Seedance 2.5 flash for standard, Veo 3.1 fast for premium / 4K).
  **House only:** it has no BYO key name, so it is never part of a render on a
  customer's own keys — customers bring a fal key for that (see ``accounts``).

Every model id can be overridden with an env var (``ADPILOT_VEO_MODEL_<QUALITY>``,
``ADPILOT_KLING_ENDPOINT_<QUALITY>``, ``ADPILOT_SEEDANCE_ENDPOINT_<QUALITY>``,
``ADPILOT_RUNWAY_MODEL``, ``ADPILOT_WAVESPEED_MODEL_<QUALITY>``) so a vendor rename
is a config change.

Interface (all network calls go through :func:`_http`, so tests mock one function)::

    p = get_provider("kling")
    sub = p.submit(ShotSpec(prompt=..., duration_s=4, aspect="9:16", quality="standard",
                            image=png_bytes_or_None), api_key)
    res = p.poll(sub, api_key)            # PollResult(state="pending"|"done"|"failed")
    mp4 = p.download(sub, res, api_key)   # bytes, SSRF-guarded, size-bounded

The model makes CLEAN footage: provider-native audio is turned off where the API
allows it (our own music / voice-over is mixed in post, in the spot's language).

Key selection (:func:`provider_chain`): a render runs either on the HOUSE keys
(credits) or on the account's OWN keys (BYO cap) — never a mix, so the meter that
was reserved is the one that pays. House keys are read without the per-request BYO
overrides; BYO keys come from the account's sealed key store.
"""
from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

QUALITIES = ("draft", "standard", "premium", "4k")
ASPECTS = ("9:16", "16:9", "1:1", "4:5")


def _speech_mime(audio: bytes) -> str:
    """Preserve PCM WAV references and returned takes without resampling."""
    return "audio/wav" if audio[:4] == b"RIFF" and audio[8:12] == b"WAVE" else "audio/mpeg"


class ProviderError(RuntimeError):
    """A provider call failed (network, 5xx, rate limit). Worth trying another provider."""


class ProviderRejected(ProviderError):
    """The provider refused this request (bad input, content policy, auth)."""


@dataclass
class ShotSpec:
    prompt: str
    duration_s: float
    aspect: str = "9:16"
    quality: str = "standard"
    image: Optional[bytes] = None          # start frame -> image-to-video
    image_mime: str = "image/png"
    negative: str = "on-screen text, words, letters, logos, watermark, UI, blur, distortion"
    seed: Optional[int] = None


@dataclass
class Submitted:
    provider: str
    model: str
    ref: str
    seconds: int
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"provider": self.provider, "model": self.model, "ref": self.ref,
                "seconds": self.seconds, "data": dict(self.data)}

    @classmethod
    def from_dict(cls, d: dict) -> "Submitted":
        return cls(provider=d["provider"], model=d.get("model", ""), ref=d["ref"],
                   seconds=int(d.get("seconds") or 0), data=dict(d.get("data") or {}))


@dataclass
class PollResult:
    state: str                     # pending | done | failed
    url: str = ""
    error: str = ""


# --------------------------------------------------------------------------- #
# HTTP (one seam for tests)
# --------------------------------------------------------------------------- #
def _http(method: str, url: str, *, headers: dict, json_body: Optional[dict] = None,
          timeout: int = 60) -> tuple[int, object]:
    """One HTTP call to a FIXED provider API host. Returns (status, parsed JSON or text)."""
    import httpx

    r = httpx.request(method, url, headers=headers, json=json_body, timeout=timeout)
    try:
        body: object = r.json()
    except Exception:
        body = r.text[:2000]
    return r.status_code, body


def _http_bytes(method: str, url: str, *, headers: dict, data: bytes,
                timeout: int = 90) -> tuple[int, object]:
    """Like :func:`_http` for a raw request body (media uploads to a FIXED provider host)."""
    import httpx

    r = httpx.request(method, url, headers=headers, content=data, timeout=timeout)
    try:
        body: object = r.json()
    except Exception:
        body = r.text[:2000]
    return r.status_code, body


def _err_text(body: object) -> str:
    if isinstance(body, dict):
        for k in ("error", "detail", "message", "failure"):
            v = body.get(k)
            if isinstance(v, dict):
                v = v.get("message") or json.dumps(v)[:300]
            if v:
                return re.sub(r"\s+", " ", str(v))[:300]
        return json.dumps(body)[:300]
    return re.sub(r"\s+", " ", str(body or ""))[:300]


def _check(status: int, body: object, who: str) -> None:
    if status < 400:
        return
    msg = f"{who}: HTTP {status}: {_err_text(body)}"
    if status in (400, 401, 403, 404, 422):
        raise ProviderRejected(msg)
    raise ProviderError(msg)


def _env(name: str, default: str) -> str:
    return (os.environ.get(name) or "").strip() or default


def _data_uri(image: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(image).decode()}"


def _pick(allowed: list[int], needed: float) -> int:
    for a in allowed:
        if a >= needed - 0.05:
            return a
    return allowed[-1]


# --------------------------------------------------------------------------- #
# Providers
# --------------------------------------------------------------------------- #
class VideoProvider:
    name = ""
    display = ""
    account_keys: tuple = ()        # BYO key names in the account's key store (only "fal" is offered)
    env_keys: tuple = ()            # house key env/settings names
    key_hosts: tuple = ()           # hosts that may receive the key on download
    qualities: tuple = QUALITIES
    usd_per_second: dict = {}       # house-spend estimate per quality

    def supports(self, quality: str) -> bool:
        return quality in self.qualities

    def clip_seconds(self, needed: float, quality: str) -> int:  # pragma: no cover - abstract
        raise NotImplementedError

    def submit(self, spec: ShotSpec, key: str) -> Submitted:  # pragma: no cover - abstract
        raise NotImplementedError

    def poll(self, sub: Submitted, key: str) -> PollResult:  # pragma: no cover - abstract
        raise NotImplementedError

    def download(self, sub: Submitted, res: PollResult, key: str) -> bytes:
        from ..video.fetch import fetch_media

        return fetch_media(res.url)

    def cost_usd(self, seconds: float, quality: str) -> float:
        return round(float(self.usd_per_second.get(quality, 0.5)) * max(0.0, seconds), 4)


class VeoProvider(VideoProvider):
    name, display = "veo", "Google Veo 3.1"
    # never on an own key: a Gemini key is stored for pictures, and own-key video runs
    # on fal.ai only (what the studio, docs and pricing promise)
    account_keys = ()
    env_keys = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
    key_hosts = ("generativelanguage.googleapis.com",)
    BASE = "https://generativelanguage.googleapis.com/v1beta"
    usd_per_second = {"draft": 0.05, "standard": 0.15, "premium": 0.40, "4k": 0.60}
    _NAME_RE = re.compile(r"^models/[A-Za-z0-9._-]+/operations/[A-Za-z0-9._-]+$")

    def model(self, quality: str) -> str:
        """The configured model id for ``quality`` ("" when Veo is not configured for it).
        There is no built-in default: the Veo 3.1 preview ids were shut down on 2026-10-22."""
        if quality not in QUALITIES:
            return ""
        m = _env(f"ADPILOT_VEO_MODEL_{quality.upper()}", "")
        return m if re.fullmatch(r"[A-Za-z0-9._-]{1,80}", m) else ""

    def supports(self, quality: str) -> bool:
        return quality in self.qualities and bool(self.model(quality))

    def clip_seconds(self, needed: float, quality: str) -> int:
        return 8 if quality in ("premium", "4k") else _pick([4, 6, 8], needed)

    def submit(self, spec: ShotSpec, key: str) -> Submitted:
        model = self.model(spec.quality)
        if not model:
            raise ProviderRejected(f"veo: no model configured for {spec.quality} (ADPILOT_VEO_MODEL_*)")
        secs = self.clip_seconds(spec.duration_s, spec.quality)
        inst: dict = {"prompt": f"{spec.prompt}\nAvoid: {spec.negative}."[:4000]}
        if spec.image:
            inst["image"] = {"inlineData": {"mimeType": spec.image_mime,
                                            "data": base64.b64encode(spec.image).decode()}}
        params = {"aspectRatio": "16:9" if spec.aspect == "16:9" else "9:16",
                  "durationSeconds": str(secs),
                  "resolution": {"premium": "1080p", "4k": "4k"}.get(spec.quality, "720p"),
                  "personGeneration": "allow_adult" if spec.image else "allow_all"}
        st, body = _http("POST", f"{self.BASE}/models/{model}:predictLongRunning",
                         headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                         json_body={"instances": [inst], "parameters": params}, timeout=90)
        _check(st, body, "veo")
        name = (body or {}).get("name") if isinstance(body, dict) else None
        if not name or not self._NAME_RE.match(str(name)):
            raise ProviderError("veo: no operation name in the response")
        return Submitted(self.name, model, str(name), secs)

    def poll(self, sub: Submitted, key: str) -> PollResult:
        if not self._NAME_RE.match(sub.ref):
            return PollResult("failed", error="veo: bad operation name")
        st, body = _http("GET", f"{self.BASE}/{sub.ref}", headers={"x-goog-api-key": key}, timeout=30)
        _check(st, body, "veo")
        b = body if isinstance(body, dict) else {}
        if not b.get("done"):
            return PollResult("pending")
        if b.get("error"):
            return PollResult("failed", error="veo: " + _err_text({"error": b["error"]}))
        resp = (b.get("response") or {}).get("generateVideoResponse") or {}
        samples = resp.get("generatedSamples") or []
        uri = ((samples[0] if samples else {}).get("video") or {}).get("uri")
        if not uri:
            why = resp.get("raiMediaFilteredReasons") or "no video returned"
            return PollResult("failed", error=f"veo: {str(why)[:200]}")
        return PollResult("done", url=str(uri))

    def download(self, sub: Submitted, res: PollResult, key: str) -> bytes:
        from ..video.fetch import fetch_media

        return fetch_media(res.url, key_headers={"x-goog-api-key": key}, key_hosts=self.key_hosts)


class _FalProvider(VideoProvider):
    """fal.ai queue: POST queue.fal.run/{endpoint}; poll status_url; GET response_url."""
    env_keys = ("FAL_KEY",)
    QUEUE = "https://queue.fal.run"
    _ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")

    def endpoint(self, quality: str, image: bool) -> str:  # pragma: no cover - abstract
        raise NotImplementedError

    def body(self, spec: ShotSpec, secs: int) -> dict:  # pragma: no cover - abstract
        raise NotImplementedError

    @staticmethod
    def _app(endpoint: str) -> str:
        return "/".join(endpoint.split("/")[:2])        # owner/app (the queue's request root)

    def _queue_url(self, url: object, endpoint: str, rid: str, suffix: str) -> str:
        """The provider's own status/response URL when it is on the fal queue host,
        else the documented shape. Our key is only ever sent to queue.fal.run."""
        u = str(url or "")
        if u.startswith(self.QUEUE + "/") and "\\" not in u and " " not in u:
            return u
        return f"{self.QUEUE}/{self._app(endpoint)}/requests/{rid}{suffix}"

    def submit(self, spec: ShotSpec, key: str) -> Submitted:
        ep = self.endpoint(spec.quality, bool(spec.image))
        secs = self.clip_seconds(spec.duration_s, spec.quality)
        st, body = _http("POST", f"{self.QUEUE}/{ep}",
                         headers={"Authorization": f"Key {key}", "Content-Type": "application/json"},
                         json_body=self.body(spec, secs), timeout=90)
        _check(st, body, self.name)
        b = body if isinstance(body, dict) else {}
        rid = str(b.get("request_id") or "")
        if not self._ID_RE.match(rid):
            raise ProviderError(f"{self.name}: no request id in the response")
        return Submitted(self.name, ep, rid, secs, data={
            "status_url": self._queue_url(b.get("status_url"), ep, rid, "/status"),
            "response_url": self._queue_url(b.get("response_url"), ep, rid, "")})

    def poll(self, sub: Submitted, key: str) -> PollResult:
        hdr = {"Authorization": f"Key {key}"}
        status_url = self._queue_url(sub.data.get("status_url"), sub.model, sub.ref, "/status")
        st, body = _http("GET", status_url, headers=hdr, timeout=30)
        _check(st, body, self.name)
        b = body if isinstance(body, dict) else {}
        state = str(b.get("status") or "").upper()
        if b.get("error"):
            return PollResult("failed", error=f"{self.name}: {_err_text({'error': b['error']})}")
        if state != "COMPLETED":
            return PollResult("pending")
        resp_url = self._queue_url(sub.data.get("response_url"), sub.model, sub.ref, "")
        st, res = _http("GET", resp_url, headers=hdr, timeout=60)
        if st >= 400:
            return PollResult("failed", error=f"{self.name}: HTTP {st}: {_err_text(res)}")
        url = ((res or {}).get("video") or {}).get("url") if isinstance(res, dict) else None
        if not url:
            return PollResult("failed", error=f"{self.name}: no video in the result")
        return PollResult("done", url=str(url))


class KlingProvider(_FalProvider):
    name, display = "kling", "Kling 3.0"
    account_keys = ("fal",)
    usd_per_second = {"draft": 0.084, "standard": 0.084, "premium": 0.168, "4k": 0.42}

    def endpoint(self, quality: str, image: bool) -> str:
        tier = {"draft": "standard", "standard": "standard", "premium": "pro", "4k": "4k"}[quality]
        base = _env(f"ADPILOT_KLING_ENDPOINT_{quality.upper()}", f"fal-ai/kling-video/v3/{tier}")
        return f"{base}/{'image' if image else 'text'}-to-video"

    def clip_seconds(self, needed: float, quality: str) -> int:
        return _pick(list(range(3, 16)), needed)

    def body(self, spec: ShotSpec, secs: int) -> dict:
        b = {"prompt": spec.prompt[:2500], "duration": str(secs), "generate_audio": False,
             "negative_prompt": spec.negative[:500], "cfg_scale": 0.5}
        if spec.image:
            b["start_image_url"] = _data_uri(spec.image, spec.image_mime)
        else:
            b["aspect_ratio"] = {"16:9": "16:9", "1:1": "1:1", "4:5": "1:1"}.get(spec.aspect, "9:16")
        return b


class SeedanceProvider(_FalProvider):
    name, display = "seedance", "Seedance 2.0"
    account_keys = ("fal",)
    qualities = ("draft", "standard", "premium")
    usd_per_second = {"draft": 0.12, "standard": 0.24, "premium": 0.30}

    def endpoint(self, quality: str, image: bool) -> str:
        base = {"draft": "bytedance/seedance-2.0/fast", "standard": "bytedance/seedance-2.0/fast",
                "premium": "bytedance/seedance-2.0"}[quality]
        base = _env(f"ADPILOT_SEEDANCE_ENDPOINT_{quality.upper()}", base)
        return f"{base}/{'image' if image else 'text'}-to-video"

    def clip_seconds(self, needed: float, quality: str) -> int:
        return _pick(list(range(4, 16)), needed)

    def body(self, spec: ShotSpec, secs: int) -> dict:
        b = {"prompt": f"{spec.prompt} Avoid: {spec.negative}."[:2500], "duration": str(secs),
             "resolution": "480p" if spec.quality == "draft" else "720p",
             "aspect_ratio": {"16:9": "16:9", "1:1": "1:1", "4:5": "3:4"}.get(spec.aspect, "9:16"),
             "generate_audio": False}
        if spec.image:
            b["image_url"] = _data_uri(spec.image, spec.image_mime)
        return b


class RunwayProvider(VideoProvider):
    name, display = "runway", "Runway Gen-4.5"
    account_keys = ()               # own-key video runs on fal.ai only
    env_keys = ("RUNWAYML_API_SECRET", "RUNWAY_API_KEY")
    qualities = ("draft", "standard", "premium")
    BASE = "https://api.dev.runwayml.com/v1"
    VERSION = "2024-11-06"
    usd_per_second = {"draft": 0.12, "standard": 0.12, "premium": 0.12}
    _ID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")

    def _hdr(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}", "X-Runway-Version": self.VERSION,
                "Content-Type": "application/json"}

    def clip_seconds(self, needed: float, quality: str) -> int:
        return _pick(list(range(2, 11)), needed)

    def submit(self, spec: ShotSpec, key: str) -> Submitted:
        model = _env("ADPILOT_RUNWAY_MODEL", "gen4.5")
        secs = self.clip_seconds(spec.duration_s, spec.quality)
        body: dict = {"model": model, "promptText": spec.prompt[:1000], "duration": secs}
        if spec.image:
            body["promptImage"] = _data_uri(spec.image, spec.image_mime)
            body["ratio"] = {"16:9": "1280:720", "1:1": "960:960", "4:5": "832:1104"}.get(spec.aspect, "720:1280")
            path = "image_to_video"
        else:
            body["ratio"] = "1280:720" if spec.aspect == "16:9" else "720:1280"
            path = "text_to_video"
        st, b = _http("POST", f"{self.BASE}/{path}", headers=self._hdr(key), json_body=body, timeout=90)
        _check(st, b, "runway")
        tid = str((b or {}).get("id") or "") if isinstance(b, dict) else ""
        if not self._ID_RE.match(tid):
            raise ProviderError("runway: no task id in the response")
        return Submitted(self.name, model, tid, secs)

    def poll(self, sub: Submitted, key: str) -> PollResult:
        if not self._ID_RE.match(sub.ref):
            return PollResult("failed", error="runway: bad task id")
        st, b = _http("GET", f"{self.BASE}/tasks/{sub.ref}", headers=self._hdr(key), timeout=30)
        _check(st, b, "runway")
        b = b if isinstance(b, dict) else {}
        state = str(b.get("status") or "").upper()
        if state == "SUCCEEDED":
            out = b.get("output") or []
            url = out[0] if isinstance(out, list) and out else None
            return PollResult("done", url=str(url)) if url else PollResult("failed", error="runway: no output")
        if state in ("FAILED", "CANCELLED", "CANCELED"):
            return PollResult("failed", error=f"runway: {str(b.get('failure') or state)[:200]}")
        return PollResult("pending")


class WaveSpeedProvider(VideoProvider):
    """WaveSpeed.ai — the platform's own aggregator for house renders (credits).

    ``account_keys`` is empty on purpose: :func:`byo_key` can never find a customer key
    for it, so it is left out of every BYO chain and a customer's own render never
    touches the house WaveSpeed account. The key is sent to ``api.wavespeed.ai`` only;
    output URLs are untrusted and fetched through :func:`fetch_media` without it.
    """
    name, display = "wavespeed", "WaveSpeed"
    account_keys = ()
    env_keys = ("WAVESPEED_API_KEY",)
    key_hosts = ()
    BASE = "https://api.wavespeed.ai/api/v3"
    DEFAULT_MODELS = {"draft": "wavespeed-ai/minimax-h3", "standard": "bytedance/seedance-2.5-flash",
                      "premium": "google/veo3.1-fast", "4k": "google/veo3.1-fast"}
    # resolution the quality maps to, per model family (the model's own vocabulary)
    RESOLUTION = {"veo": {"draft": "720p", "standard": "720p", "premium": "1080p", "4k": "4k"},
                  "seedance": {"draft": "480p", "standard": "720p", "premium": "1080p", "4k": "4k"},
                  "minimax": {"draft": "480p", "standard": "768p", "premium": "1080p"}}
    # list price per second of clean footage (audio off), per family and resolution
    USD = {"veo": {"720p": 0.08, "1080p": 0.10, "4k": 0.25},
           "seedance": {"480p": 0.108, "720p": 0.216, "1080p": 0.54, "4k": 1.08},
           "minimax": {"480p": 0.02, "540p": 0.03, "768p": 0.04, "1080p": 0.08}}
    usd_per_second = {"draft": 0.02, "standard": 0.216, "premium": 0.10, "4k": 0.25}
    _ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,80}$")
    _MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,60}/[a-z0-9][a-z0-9._/-]{0,80}$")

    def model(self, quality: str) -> str:
        if quality not in QUALITIES:
            return ""
        m = _env(f"ADPILOT_WAVESPEED_MODEL_{quality.upper()}", self.DEFAULT_MODELS[quality])
        return m if self._MODEL_RE.match(m) else ""

    @staticmethod
    def family(model: str) -> str:
        m = model.lower()
        for fam in ("veo", "seedance", "minimax"):
            if fam in m:
                return fam
        return "generic"

    def resolution(self, quality: str) -> str:
        fam = self.family(self.model(quality))
        return self.RESOLUTION.get(fam, {}).get(quality, "")

    def supports(self, quality: str) -> bool:
        if quality not in self.qualities or not self.model(quality):
            return False
        fam = self.family(self.model(quality))
        return fam == "generic" or bool(self.resolution(quality))

    def clip_seconds(self, needed: float, quality: str) -> int:
        fam = self.family(self.model(quality))
        if fam == "veo":
            return _pick([4, 6, 8], needed)
        if fam == "minimax":
            return _pick(list(range(3, 16)), needed)
        return _pick(list(range(4, 16)), needed)

    def cost_usd(self, seconds: float, quality: str) -> float:
        fam = self.family(self.model(quality))
        rate = self.USD.get(fam, {}).get(self.resolution(quality))
        if rate is None:
            rate = self.usd_per_second.get(quality, 0.5)
        rate = float(_env(f"ADPILOT_WAVESPEED_USD_{quality.upper()}", str(rate)) or rate)
        return round(rate * max(0.0, seconds), 4)

    def _hdr(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    @staticmethod
    def _data(st: int, body: object, who: str) -> dict:
        """The ``data`` of a WaveSpeed envelope; its own ``code`` counts as the status."""
        b = body if isinstance(body, dict) else {}
        code = b.get("code")
        if st < 400 and isinstance(code, int) and code >= 400:
            st = code
        _check(st, body, who)
        d = b.get("data")
        return d if isinstance(d, dict) else {}

    def _upload(self, image: bytes, mime: str, key: str, name: str = "frame") -> str:
        ext = {"image/jpeg": "jpg", "image/webp": "webp", "audio/mpeg": "mp3", "audio/wav": "wav",
               "video/mp4": "mp4"}.get(mime, "png")
        st, body = _http_bytes("POST", f"{self.BASE}/media/upload/binary",
                               headers={"Authorization": f"Bearer {key}", "Content-Type": mime,
                                        "file": f"{name}.{ext}"}, data=image, timeout=90)
        url = str(self._data(st, body, "wavespeed").get("download_url") or "")
        if not url.startswith("https://"):
            raise ProviderError("wavespeed: the upload returned no https download url")
        return url

    def body(self, spec: ShotSpec, secs: int, model: str, image_url: str) -> dict:
        fam = self.family(model)
        res = self.RESOLUTION.get(fam, {}).get(spec.quality, "")
        wide = {"16:9": "16:9", "1:1": "1:1", "4:5": "3:4"}.get(spec.aspect, "9:16")
        if fam == "veo":
            b: dict = {"prompt": spec.prompt[:4000], "duration": secs, "resolution": res,
                       "generate_audio": False, "negative_prompt": spec.negative[:500]}
            if image_url:
                b["image"] = image_url
            else:
                b["aspect_ratio"] = "16:9" if spec.aspect == "16:9" else "9:16"
        elif fam == "seedance":
            b = {"prompt": f"{spec.prompt} Avoid: {spec.negative}."[:2500], "duration": secs,
                 "resolution": res, "generate_audio": False}
            if image_url:
                b["image"] = image_url
            else:
                b["aspect_ratio"] = wide
        elif fam == "minimax":
            b = {"prompt": f"{spec.prompt} Avoid: {spec.negative}."[:2500], "duration": secs,
                 "resolution": res, "enable_prompt_expansion": False}
            if image_url:
                b["image"] = image_url
            else:
                b["aspect_ratio"] = wide
        else:
            b = {"prompt": f"{spec.prompt} Avoid: {spec.negative}."[:2500], "duration": secs}
            if image_url:
                b["image"] = image_url
            else:
                b["aspect_ratio"] = wide
        if spec.seed is not None and fam in ("veo", "minimax", "generic"):
            b["seed"] = int(spec.seed)
        return b

    def submit(self, spec: ShotSpec, key: str) -> Submitted:
        model = self.model(spec.quality)
        if not model or not self.supports(spec.quality):
            raise ProviderRejected(f"wavespeed: no model configured for {spec.quality} (ADPILOT_WAVESPEED_MODEL_*)")
        secs = self.clip_seconds(spec.duration_s, spec.quality)
        image_url = self._upload(spec.image, spec.image_mime, key) if spec.image else ""
        st, body = _http("POST", f"{self.BASE}/{model}/{'image' if image_url else 'text'}-to-video",
                         headers=self._hdr(key), json_body=self.body(spec, secs, model, image_url), timeout=90)
        rid = str(self._data(st, body, "wavespeed").get("id") or "")
        if not self._ID_RE.match(rid):
            raise ProviderError("wavespeed: no prediction id in the response")
        return Submitted(self.name, model, rid, secs)

    # -- talking avatar (presenter spots): a person photo + speech -> a clip of them saying it.
    # Two tiers, each a chain the presenter job walks on a rejection or a failed render:
    # standard = HeyGen Avatar 6 Turbo (1080p, $0.06/s) then OmniHuman 2.0 ($0.10/s);
    # premium = Seedance 2.5 Flash talking avatar (720p, $0.30/s). Prices are per second
    # of speech; every vendor bills from a 4 s minimum. Model names are configurable but
    # must match _MODEL_RE; a bad name is ignored (the chain skips it).
    AVATAR_MODEL = "heygen/avatar-6/turbo"
    AVATAR_FALLBACK = "bytedance/omni-human-2.0"
    AVATAR_PREMIUM = "bytedance/seedance-2.5-flash/talking-avatar"
    AVATAR_USD = {"heygen": 0.06, "omni-human": 0.10, "seedance": 0.30, "infinitetalk": 0.08}
    AVATAR_USD_PER_S = 0.10          # unknown family: the dearest standard-tier rate
    AVATAR_MIN_S, AVATAR_MAX_S = 4, 300
    AVATAR_MAX_BY_FAMILY = {"heygen": 600, "seedance": 120}
    AVATAR_TIERS = ("standard", "premium")

    @staticmethod
    def avatar_family(model: str) -> str:
        m = (model or "").lower()
        for fam in ("heygen", "omni-human", "seedance", "infinitetalk"):
            if fam in m:
                return fam
        return "generic"

    def avatar_model(self, tier: str = "standard") -> str:
        """The first model of the tier's chain ("" when none is configured)."""
        chain = self.avatar_chain(tier)
        return chain[0] if chain else ""

    def avatar_chain(self, tier: str = "standard") -> list[str]:
        """The models tried in order for a presenter tier (env overrides, bad names dropped)."""
        if tier == "premium":
            names = [_env("ADPILOT_WAVESPEED_AVATAR_PREMIUM", self.AVATAR_PREMIUM)]
        else:
            names = [_env("ADPILOT_WAVESPEED_AVATAR_MODEL", self.AVATAR_MODEL),
                     _env("ADPILOT_WAVESPEED_AVATAR_FALLBACK", self.AVATAR_FALLBACK)]
        out: list[str] = []
        for m in names:
            m = (m or "").strip()
            if m and m.lower() not in ("none", "off", "-") and self._MODEL_RE.match(m) and m not in out:
                out.append(m)
        return out

    def avatar_cost_usd(self, seconds: float, model: Optional[str] = None) -> float:
        """List price of ``seconds`` of speech on ``model`` (default: the standard tier's
        first model); ``ADPILOT_WAVESPEED_AVATAR_USD`` overrides the per-second rate."""
        model = model or self.avatar_model()
        fam = self.avatar_family(model)
        per = self.AVATAR_USD.get(fam, self.AVATAR_USD_PER_S)
        raw = _env("ADPILOT_WAVESPEED_AVATAR_USD", "")
        if raw:
            try:
                per = float(raw)
            except ValueError:
                pass
        cap = float(self.AVATAR_MAX_BY_FAMILY.get(fam, self.AVATAR_MAX_S))
        secs = min(cap, max(float(self.AVATAR_MIN_S), float(seconds or 0)))
        return round(secs * per, 4)

    def avatar_body(self, model: str, image_url: str, audio_url: str, prompt: str) -> dict:
        """The request body in the model's own vocabulary (all talking-avatar models on the
        aggregator take ``image`` + ``audio``; HeyGen and Seedance also take a resolution)."""
        fam = self.avatar_family(model)
        payload: dict = {"image": image_url, "audio": audio_url}
        if fam == "heygen":
            payload["resolution"] = "1080p"
        elif fam == "seedance":
            payload["resolution"] = "720p"
        if prompt:
            payload["prompt"] = prompt[:1000]
        return payload

    def submit_avatar(self, image: bytes, mime: str, audio: bytes, prompt: str, key: str,
                      model: Optional[str] = None) -> Submitted:
        """Upload the photo and the speech, then start the avatar model; same poll."""
        model = model or self.avatar_model()
        if not model or not self._MODEL_RE.match(model):
            raise ProviderRejected("wavespeed: no talking-avatar model configured (ADPILOT_WAVESPEED_AVATAR_MODEL)")
        if not image or not audio:
            raise ProviderRejected("wavespeed: a presenter needs a photo and speech")
        image_url = self._upload(image, mime, key, "presenter")
        audio_url = self._upload(audio, "audio/mpeg", key, "speech")
        st, body = _http("POST", f"{self.BASE}/{model}", headers=self._hdr(key),
                         json_body=self.avatar_body(model, image_url, audio_url, prompt), timeout=90)
        rid = str(self._data(st, body, "wavespeed").get("id") or "")
        if not self._ID_RE.match(rid):
            raise ProviderError("wavespeed: no prediction id in the response")
        return Submitted(self.name, model, rid, 0)

    # -- Twin Studio (adpilot/twin): the ladder's avatar, speech and clone rungs
    # (providers/catalog.py picks the model; the bodies below speak each family's vocabulary).
    # Avatar: image + audio -> the person saying it (InfiniteTalk, HeyGen Avatar IV, OmniHuman).
    # Speech: text -> audio in a cloned voice: HeyGen Voice (Turbo) clones instantly from a
    # reference recording and returns WAV; MiniMax Speech 2.8 HD speaks with a voice id made
    # once by MiniMax Voice Clone ($1.60). Every id is checked against _MODEL_RE; keys go to
    # api.wavespeed.ai only; output urls are untrusted.
    TWIN_ASPECTS = ("9:16", "1:1", "16:9", "4:5")
    SPEECH_LANG = {"en": "English", "ro": "Romanian", "el": "Greek", "fr": "French", "de": "German"}

    def twin_avatar_body(self, model: str, image_url: str, audio_url: str, prompt: str, aspect: str,
                         *, restrained: bool = False) -> dict:
        fam = self.avatar_family(model)
        payload: dict = {"image": image_url, "audio": audio_url}
        if prompt:
            payload["prompt"] = prompt[:1000]
        if fam == "heygen":
            low = restrained and model == "heygen/avatar-iv"
            payload.update(resolution="1080p", expressiveness="low" if low else "medium")
            if aspect in self.TWIN_ASPECTS:
                payload["aspect_ratio"] = aspect
        elif fam == "seedance":
            payload["resolution"] = "720p"
        return payload

    def submit_twin_avatar(self, model: str, image: bytes, mime: str, audio: bytes, prompt: str,
                           aspect: str, key: str, *, restrained: bool = False) -> Submitted:
        """Upload the twin's picture and the speech, start ``model``; same poll."""
        if not model or not self._MODEL_RE.match(model):
            raise ProviderRejected("wavespeed: no talking-avatar model on this rung")
        if not image or not audio:
            raise ProviderRejected("wavespeed: a twin clip needs a picture and speech")
        image_url = self._upload(image, mime, key, "twin")
        audio_url = self._upload(audio, _speech_mime(audio), key, "speech")
        body = self.twin_avatar_body(model, image_url, audio_url, prompt, aspect, restrained=restrained)
        return self._submit_json(model, body, key)

    def speech_body(self, model: str, text: str, language: str, *, reference_audio_url: str = "",
                    voice_id: str = "") -> dict:
        fam = "heygen" if "heygen" in (model or "") else ("minimax" if "minimax" in (model or "") else "generic")
        lang = (language or "en")[:2].lower()
        if fam == "heygen":
            payload: dict = {"text": text[:5000], "language": lang, "expressiveness_boost": 0.8}
            if reference_audio_url:
                payload["reference_audio"] = reference_audio_url
            return payload
        if fam == "minimax":
            payload = {"text": text[:5000], "voice_id": voice_id or "Friendly_Person", "format": "mp3",
                       "sample_rate": 44100, "bitrate": 128000, "channel": "1"}
            if lang in self.SPEECH_LANG:
                payload["language_boost"] = self.SPEECH_LANG[lang]
            return payload
        return {"text": text[:5000], "language": lang}

    def submit_speech(self, model: str, text: str, language: str, key: str, *, reference_audio: bytes = b"",
                      voice_id: str = "") -> Submitted:
        """Text -> speech on ``model``: a reference recording (uploaded) clones the voice on the
        instant-clone models; a voice id (from :meth:`submit_voice_clone`) on the others."""
        if not model or not self._MODEL_RE.match(model):
            raise ProviderRejected("wavespeed: no speech model on this rung")
        if not (text or "").strip():
            raise ProviderRejected("wavespeed: nothing to say")
        ref_url = ""
        if reference_audio:
            ref_url = self._upload(reference_audio, _speech_mime(reference_audio), key, "reference")
        body = self.speech_body(model, text.strip(), language, reference_audio_url=ref_url, voice_id=voice_id)
        return self._submit_json(model, body, key)

    def submit_voice_clone(self, model: str, audio: bytes, key: str, *, custom_voice_id: str,
                           language: str = "en") -> Submitted:
        """Make a reusable voice id from a recording (the premium clone); same poll (the
        voice id is the one we chose; the output is only a preview)."""
        if not model or not self._MODEL_RE.match(model):
            raise ProviderRejected("wavespeed: no voice-clone model on this rung")
        if not audio or not re.match(r"^[A-Za-z0-9_-]{6,64}$", custom_voice_id or ""):
            raise ProviderRejected("wavespeed: a voice clone needs a recording and a voice id")
        url = self._upload(audio, "audio/mpeg", key, "voice")
        payload = {"audio": url, "custom_voice_id": custom_voice_id, "model": "speech-02-hd",
                   "need_noise_reduction": True, "need_volume_normalization": True, "accuracy": 0.8}
        lang = (language or "en")[:2].lower()
        if lang in self.SPEECH_LANG:
            payload["language_boost"] = self.SPEECH_LANG[lang]
        sub = self._submit_json(model, payload, key)
        sub.data["expected_voice_id"] = custom_voice_id
        return sub

    # -- portraits (presenter casting): a text brief -> a photoreal portrait of a person who
    # does not exist. 2k output ($0.07 list) so the face holds up as the avatar model's
    # reference; PNG so nothing is lost before the AI marker is written into the file.
    PORTRAIT_MODEL = "google/nano-banana-3/text-to-image"
    PORTRAIT_USD = 0.07
    PORTRAIT_ASPECTS = ("4:5", "1:1", "3:4", "9:16")

    def portrait_model(self) -> str:
        m = _env("ADPILOT_WAVESPEED_PORTRAIT_MODEL", self.PORTRAIT_MODEL).strip()
        if m.lower() in ("none", "off", "-"):
            return ""
        return m if self._MODEL_RE.match(m) else ""

    def portrait_cost_usd(self) -> float:
        try:
            return round(float(_env("ADPILOT_WAVESPEED_PORTRAIT_USD", str(self.PORTRAIT_USD))), 4)
        except ValueError:
            return self.PORTRAIT_USD

    def submit_portrait(self, prompt: str, aspect: str, key: str) -> Submitted:
        model = self.portrait_model()
        if not model:
            raise ProviderRejected("wavespeed: no portrait model configured (ADPILOT_WAVESPEED_PORTRAIT_MODEL)")
        if not (prompt or "").strip():
            raise ProviderRejected("wavespeed: a portrait needs a brief")
        payload = {"prompt": prompt[:2000], "aspect_ratio": aspect if aspect in self.PORTRAIT_ASPECTS else "4:5",
                   "resolution": "2k", "output_format": "png"}
        st, body = _http("POST", f"{self.BASE}/{model}", headers=self._hdr(key), json_body=payload, timeout=90)
        rid = str(self._data(st, body, "wavespeed").get("id") or "")
        if not self._ID_RE.match(rid):
            raise ProviderError("wavespeed: no prediction id in the response")
        return Submitted(self.name, model, rid, 0)

    # -- remix (ad remix studio): three edit models on the house aggregator.
    # static  = Nano Banana 3 edit: the account's own picture(s) + a prompt -> a new still
    #           ($0.05 1k / $0.07 2k / $0.14 4k, + $0.005 per reference picture);
    # clone   = Copycat Clone: one reference video (the customer confirms the rights) + a
    #           prompt / script (+ own product pictures) -> a new ad in the same format
    #           (fixed + per-second list price, billed on the requested duration);
    # restyle = Wan 3.0 video edit: the customer's own clip (<= 15 s) + a prompt -> the same
    #           clip restyled ($0.05 / $0.10 / $0.20 per billed second at 480p / 720p / 1080p,
    #           billed seconds = input + output).
    # Model names are configurable (ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL / _CLONE_MODEL /
    # _RESTYLE_MODEL; "none" = off), must match _MODEL_RE, and never reach a tenant.
    IMAGE_EDIT_MODEL = "google/nano-banana-3/edit"
    IMAGE_EDIT_USD = {"1k": 0.05, "2k": 0.07, "4k": 0.14}
    IMAGE_EDIT_REF_USD = 0.005
    IMAGE_EDIT_ASPECTS = ("1:1", "3:2", "2:3", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")
    IMAGE_EDIT_MAX_IMAGES = 6
    # cartoon style pack: the same image-edit model first, then Seedream 5.5 edit as the
    # failover ($0.019 1k / $0.03325 2k / $0.07505 3k, + $0.0076 per input picture);
    # mascots: Ideogram Character (one reference picture -> the same character again;
    # $0.10 / $0.15 / $0.20 per picture at Turbo / Default / Quality rendering speed).
    IMAGE_EDIT_FALLBACK_MODEL = "bytedance/seedream-v5.5/edit"
    IMAGE_EDIT_FALLBACK_USD = {"1k": 0.019, "2k": 0.03325, "3k": 0.07505}
    IMAGE_EDIT_FALLBACK_REF_USD = 0.0076
    MASCOT_MODEL = "ideogram-ai/ideogram-character"
    MASCOT_USD = {"Turbo": 0.10, "Default": 0.15, "Quality": 0.20}
    MASCOT_STYLES = ("Auto", "Fiction", "Realistic")
    MASCOT_ASPECTS = ("1:1", "16:9", "9:16", "4:3", "3:4")
    CLONE_MODEL = "wavespeed-ai/copycat/clone"
    VIDEO_EDIT_RESOLUTIONS = ("480p", "720p", "1080p")
    # list price (USD) of a clone at (duration, resolution): the vendor's own four durations;
    # another duration is charged at the next listed duration up
    CLONE_USD = {8: {"480p": 1.10, "720p": 1.50, "1080p": 2.30}, 15: {"480p": 1.45, "720p": 2.20, "1080p": 3.70},
                 30: {"480p": 2.20, "720p": 3.70, "1080p": 6.70}, 60: {"480p": 3.70, "720p": 6.70, "1080p": 12.70}}
    CLONE_MIN_S, CLONE_MAX_S = 8, 60
    CLONE_MAX_REFS = 6
    RESTYLE_MODEL = "alibaba/wan-3.0/video-edit"
    RESTYLE_USD = {"480p": 0.05, "720p": 0.10, "1080p": 0.20}      # per billed second
    RESTYLE_MIN_S, RESTYLE_MAX_S = 2, 15                             # output; input is trimmed to 15 s
    RESTYLE_MAX_REFS = 10

    def _remix_model(self, env_name: str, default: str) -> str:
        m = _env(env_name, default).strip()
        if m.lower() in ("none", "off", "-"):
            return ""
        return m if self._MODEL_RE.match(m) else ""

    def image_edit_model(self) -> str:
        return self._remix_model("ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL", self.IMAGE_EDIT_MODEL)

    def image_edit_fallback_model(self) -> str:
        return self._remix_model("ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_MODEL", self.IMAGE_EDIT_FALLBACK_MODEL)

    def mascot_model(self) -> str:
        return self._remix_model("ADPILOT_WAVESPEED_MASCOT_MODEL", self.MASCOT_MODEL)

    def clone_model(self) -> str:
        return self._remix_model("ADPILOT_WAVESPEED_CLONE_MODEL", self.CLONE_MODEL)

    def restyle_model(self) -> str:
        return self._remix_model("ADPILOT_WAVESPEED_RESTYLE_MODEL", self.RESTYLE_MODEL)

    @staticmethod
    def _usd_override(env_name: str) -> Optional[float]:
        raw = _env(env_name, "")
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    def image_edit_cost_usd(self, resolution: str = "2k", images: int = 1) -> float:
        """List price of one edited still (``ADPILOT_WAVESPEED_IMAGE_EDIT_USD`` overrides it)."""
        per = self._usd_override("ADPILOT_WAVESPEED_IMAGE_EDIT_USD")
        if per is None:
            per = self.IMAGE_EDIT_USD.get(resolution, self.IMAGE_EDIT_USD["2k"]) + \
                self.IMAGE_EDIT_REF_USD * max(1, int(images))
        return round(per, 4)

    def image_edit_fallback_cost_usd(self, resolution: str = "2k", images: int = 1) -> float:
        """List price of one still on the failover edit model
        (``ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_USD`` overrides it)."""
        per = self._usd_override("ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_USD")
        if per is None:
            per = self.IMAGE_EDIT_FALLBACK_USD.get(resolution, self.IMAGE_EDIT_FALLBACK_USD["2k"]) + \
                self.IMAGE_EDIT_FALLBACK_REF_USD * max(1, int(images))
        return round(per, 4)

    def mascot_cost_usd(self, speed: str = "Default") -> float:
        """List price of one mascot picture (``ADPILOT_WAVESPEED_MASCOT_USD`` overrides it)."""
        per = self._usd_override("ADPILOT_WAVESPEED_MASCOT_USD")
        if per is None:
            per = self.MASCOT_USD.get(speed, self.MASCOT_USD["Default"])
        return round(per, 4)

    def clone_seconds(self, seconds: float) -> int:
        return int(min(self.CLONE_MAX_S, max(self.CLONE_MIN_S, int(seconds or 0))))

    def clone_cost_usd(self, seconds: float, resolution: str = "720p") -> float:
        """List price of a clone of ``seconds`` at ``resolution`` (``ADPILOT_WAVESPEED_CLONE_USD``
        is a per-second override; the list price steps at 8 / 15 / 30 / 60 s)."""
        secs = self.clone_seconds(seconds)
        res = resolution if resolution in self.VIDEO_EDIT_RESOLUTIONS else "720p"
        per = self._usd_override("ADPILOT_WAVESPEED_CLONE_USD")
        if per is not None:
            return round(per * secs, 4)
        step = next((d for d in sorted(self.CLONE_USD) if secs <= d), self.CLONE_MAX_S)
        return round(self.CLONE_USD[step][res], 4)

    def restyle_cost_usd(self, input_seconds: float, output_seconds: float, resolution: str = "720p") -> float:
        """List price of a restyle: (normalized input + output) seconds x the per-second rate
        (``ADPILOT_WAVESPEED_RESTYLE_USD`` overrides the rate). An unknown input length is
        charged as the 15 s maximum; output 0 = follows the input."""
        res = resolution if resolution in self.VIDEO_EDIT_RESOLUTIONS else "720p"
        per = self._usd_override("ADPILOT_WAVESPEED_RESTYLE_USD")
        if per is None:
            per = self.RESTYLE_USD[res]
        inp = float(input_seconds) if input_seconds and input_seconds > 0 else float(self.RESTYLE_MAX_S)
        inp = min(float(self.RESTYLE_MAX_S), max(1.0, inp))
        out = min(float(self.RESTYLE_MAX_S), max(float(self.RESTYLE_MIN_S), float(output_seconds or inp)))
        return round(per * (inp + out), 4)

    def _submit_json(self, model: str, payload: dict, key: str, seconds: int = 0) -> Submitted:
        st, body = _http("POST", f"{self.BASE}/{model}", headers=self._hdr(key), json_body=payload, timeout=90)
        rid = str(self._data(st, body, "wavespeed").get("id") or "")
        if not self._ID_RE.match(rid):
            raise ProviderError("wavespeed: no prediction id in the response")
        return Submitted(self.name, model, rid, seconds)

    def submit_image_edit(self, images: list, prompt: str, key: str, *, aspect: str = "",
                          resolution: str = "2k", model: Optional[str] = None) -> Submitted:
        """Upload the pictures (``(bytes, mime)`` pairs; the first is the one edited) and start
        the image-edit model (``model`` = another edit model with the same body, e.g. the
        cartoon failover); same poll (the result url is a picture)."""
        model = self.image_edit_model() if model is None else (model if self._MODEL_RE.match(model) else "")
        if not model:
            raise ProviderRejected("wavespeed: no image-edit model configured (ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL)")
        if not images or not (prompt or "").strip():
            raise ProviderRejected("wavespeed: an image remix needs a picture and a prompt")
        urls = [self._upload(data, mime, key, f"remix{i}") for i, (data, mime) in
                enumerate(images[:self.IMAGE_EDIT_MAX_IMAGES])]
        payload: dict = {"images": urls, "prompt": prompt.strip()[:4000],
                         "resolution": resolution if resolution in self.IMAGE_EDIT_USD else "2k",
                         "output_format": "png"}
        if aspect in self.IMAGE_EDIT_ASPECTS:
            payload["aspect_ratio"] = aspect
        return self._submit_json(model, payload, key)

    def submit_mascot(self, image: bytes, prompt: str, key: str, *, mime: str = "image/png", style: str = "Fiction",
                      speed: str = "Default", aspect: str = "1:1") -> Submitted:
        """Upload the mascot's reference picture and ask the character model for the same
        character in a new pose / scene (``prompt``); same poll (the result url is a picture)."""
        model = self.mascot_model()
        if not model:
            raise ProviderRejected("wavespeed: no mascot model configured (ADPILOT_WAVESPEED_MASCOT_MODEL)")
        if not image or not (prompt or "").strip():
            raise ProviderRejected("wavespeed: a mascot picture needs the reference and a prompt")
        payload = {"prompt": prompt.strip()[:2000], "image": self._upload(image, mime, key, "mascot"),
                   "style": style if style in self.MASCOT_STYLES else "Fiction",
                   "rendering_speed": speed if speed in self.MASCOT_USD else "Default",
                   "aspect_ratio": aspect if aspect in self.MASCOT_ASPECTS else "1:1"}
        return self._submit_json(model, payload, key)

    def submit_clone(self, video: bytes, prompt: str, key: str, *, script: str = "", seconds: int = 15,
                     resolution: str = "720p", aspect: str = "9:16", language: str = "",
                     reference_images: Optional[list] = None, captions: bool = True) -> Submitted:
        """Upload the reference video (and the own product pictures) and start the clone."""
        model = self.clone_model()
        if not model:
            raise ProviderRejected("wavespeed: no clone model configured (ADPILOT_WAVESPEED_CLONE_MODEL)")
        if not video or not ((prompt or "").strip() or (script or "").strip()):
            raise ProviderRejected("wavespeed: a clone needs a reference video and a prompt or script")
        secs = self.clone_seconds(seconds)
        video_url = self._upload(video, "video/mp4", key, "reference")
        payload: dict = {"reference_videos": [video_url], "duration": secs,
                         "resolution": resolution if resolution in self.VIDEO_EDIT_RESOLUTIONS else "720p",
                         "aspect_ratio": "16:9" if aspect == "16:9" else "9:16", "captions": bool(captions)}
        if (prompt or "").strip():
            payload["prompt"] = prompt.strip()[:4000]
        if (script or "").strip():
            payload["script"] = script.strip()[:5000]
        if language and re.match(r"^[A-Za-z][A-Za-z -]{1,31}$", language):
            payload["language"] = language
        refs = [self._upload(d, m, key, f"product{i}") for i, (d, m) in
                enumerate((reference_images or [])[:self.CLONE_MAX_REFS])]
        if refs:
            payload["reference_images"] = refs
        return self._submit_json(model, payload, key, secs)

    def submit_video_edit(self, video: bytes, prompt: str, key: str, *, seconds: int = 0,
                          resolution: str = "720p", keep_audio: bool = True,
                          reference_images: Optional[list] = None) -> Submitted:
        """Upload the customer's own clip (and reference pictures) and start the restyle.
        ``seconds`` 0 = the output follows the input length."""
        model = self.restyle_model()
        if not model:
            raise ProviderRejected("wavespeed: no video-edit model configured (ADPILOT_WAVESPEED_RESTYLE_MODEL)")
        if not video or not (prompt or "").strip():
            raise ProviderRejected("wavespeed: a restyle needs a video and a prompt")
        video_url = self._upload(video, "video/mp4", key, "own")
        payload: dict = {"prompt": prompt.strip()[:4000], "video": video_url,
                         "resolution": resolution if resolution in self.VIDEO_EDIT_RESOLUTIONS else "720p",
                         "generate_audio": not keep_audio, "enable_prompt_expansion": False}
        secs = 0
        if seconds:
            secs = int(min(self.RESTYLE_MAX_S, max(self.RESTYLE_MIN_S, int(seconds))))
            payload["duration"] = secs
        refs = [self._upload(d, m, key, f"ref{i}") for i, (d, m) in
                enumerate((reference_images or [])[:self.RESTYLE_MAX_REFS])]
        if refs:
            payload["reference_images"] = refs
        return self._submit_json(model, payload, key, secs)

    def poll(self, sub: Submitted, key: str) -> PollResult:
        if not self._ID_RE.match(sub.ref):
            return PollResult("failed", error="wavespeed: bad prediction id")
        st, body = _http("GET", f"{self.BASE}/predictions/{sub.ref}/result",
                         headers={"Authorization": f"Bearer {key}"}, timeout=30)
        d = self._data(st, body, "wavespeed")
        state = str(d.get("status") or "").lower()
        if state == "completed":
            outs = d.get("outputs") or []
            url = str(outs[0]) if isinstance(outs, list) and outs else ""
            expected = sub.data.get("expected_voice_id")
            if expected and sub.model == "minimax/voice-clone":
                # A clone without preview text may have no media. The saved
                # custom ID belongs to this prediction, never take one from output.
                if (d.get("id") and d["id"] != sub.ref) or (d.get("model") and d["model"] != sub.model):
                    return PollResult("failed", error="voice prediction mismatch")
                if d.get("error"):
                    return PollResult("failed", error="voice prediction reported an error")
                values = outs if isinstance(outs, list) else [outs]
                confirmed = d.get("id") == sub.ref
                for item in [d, *values]:
                    if isinstance(item, str) and item.lstrip().startswith("{"):
                        try:
                            item = json.loads(item)
                        except ValueError:
                            return PollResult("failed", error="invalid voice output")
                    if isinstance(item, dict):
                        for id_key in ("voice_id", "custom_voice_id", "voiceId", "customVoiceId"):
                            if item.get(id_key) == expected:
                                confirmed = True
                            if item.get(id_key) and item[id_key] != expected:
                                return PollResult("failed", error="voice identifier mismatch")
                    elif item == expected or str(item).startswith("https://"):
                        confirmed = True
                    elif item:
                        return PollResult("failed", error="unrecognized voice output")
                if not confirmed:
                    return PollResult("failed", error="unconfirmed voice prediction")
                return PollResult("done")
            if not url.startswith("https://"):
                return PollResult("failed", error="wavespeed: no video in the result")
            return PollResult("done", url=url)
        if state in ("failed", "cancelled", "canceled", "timeout", "deleted"):
            return PollResult("failed", error=f"wavespeed: {str(d.get('error') or state)[:200]}")
        return PollResult("pending")


_PROVIDERS: dict[str, VideoProvider] = {p.name: p for p in
                                        (WaveSpeedProvider(), VeoProvider(), KlingProvider(),
                                         SeedanceProvider(), RunwayProvider())}

# Default order per quality: best value for that tier first (house keys). WaveSpeed
# leads every tier; it is skipped for BYO renders because it has no customer key name.
DEFAULT_CHAIN = {
    "draft": ("wavespeed", "veo", "kling", "seedance", "runway"),
    "standard": ("wavespeed", "kling", "veo", "seedance", "runway"),
    "premium": ("wavespeed", "veo", "kling", "seedance", "runway"),
    "4k": ("wavespeed", "veo", "kling"),
}


def get_provider(name: str) -> VideoProvider:
    p = _PROVIDERS.get((name or "").strip().lower())
    if not p:
        raise KeyError(f"unknown video provider {name!r}")
    return p


def all_providers() -> list[VideoProvider]:
    return list(_PROVIDERS.values())


def house_key(p: VideoProvider) -> str:
    """The platform's key for ``p`` (settings store, then env) — never a customer's."""
    from .. import secrets

    tok = secrets.set_key_overrides({})
    try:
        return secrets.get_secret(*p.env_keys)
    finally:
        secrets.reset_key_overrides(tok)


BYO_VIDEO_KEYS = ("fal",)         # the only own key a video render may run on


def byo_key(p: VideoProvider, account: Optional[dict]) -> str:
    """The account's own key for ``p`` (sealed key store), or "". Only a fal.ai key
    counts for video: legacy keys of other vendors are never used."""
    from .. import accounts

    for name in p.account_keys:
        if name not in BYO_VIDEO_KEYS:
            continue
        k = accounts.key_for(account, name)
        if k:
            return k
    return ""


def key_for(p: VideoProvider, account: Optional[dict], source: str) -> str:
    return byo_key(p, account) if source == "byo" else house_key(p)


# The browser only ever sees opaque engine ids (same map as the studio's engine picker).
ALIASES = {"v1": "kling", "v2": "seedance", "v3": "veo", "v4": "runway", "v5": "wavespeed"}
_REAL2ALIAS = {r: a for a, r in ALIASES.items()}


def real_name(engine: Optional[str]) -> str:
    """Provider name for an opaque id (``v1``) or a real name; "" when unknown."""
    e = (engine or "").strip().lower()
    e = ALIASES.get(e, e)
    return e if e in _PROVIDERS else ""


def alias_of(engine: Optional[str]) -> str:
    """The opaque id for a provider name (or id); "" when unknown."""
    return _REAL2ALIAS.get(real_name(engine), "")


def provider_chain(quality: str, *, preferred: str = "", account: Optional[dict] = None,
                   source: str = "house") -> list[VideoProvider]:
    """Providers to try for ``quality``, preferred first, that have a key in ``source``."""
    order = list(DEFAULT_CHAIN.get(quality, ()))
    pref = real_name(preferred)
    if pref in order:
        order.remove(pref)
        order.insert(0, pref)
    out = []
    for name in order:
        p = _PROVIDERS[name]
        if p.supports(quality) and key_for(p, account, source):
            out.append(p)
    return out


def byo_available(quality: str, account: Optional[dict]) -> bool:
    """True when the account holds its own key for at least one provider of ``quality``."""
    return any(p.supports(quality) and byo_key(p, account) for p in _PROVIDERS.values())
