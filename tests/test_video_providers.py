"""Video provider adapters (request shapes per the providers' current docs), failover
order, BYO-vs-house key selection, safe media download, the jobs Reschedule
lifecycle and storyboard -> VideoDoc fidelity. All HTTP is mocked."""
from __future__ import annotations

import pytest


class Rec:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, *, headers, json_body=None, timeout=60):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": json_body})
        return self.responses.pop(0)


@pytest.fixture
def vr(monkeypatch):
    from adpilot.providers import video_router

    return video_router


# --------------------------------------------------------------------------- #
# adapters
# --------------------------------------------------------------------------- #
def test_veo_text_and_image_to_video(vr, monkeypatch):
    monkeypatch.setenv("ADPILOT_VEO_MODEL_STANDARD", "veo-3.1-fast-generate-preview")
    monkeypatch.setenv("ADPILOT_VEO_MODEL_PREMIUM", "veo-3.1-generate-preview")
    op = "models/veo-3.1-fast-generate-preview/operations/abc123"
    rec = Rec((200, {"name": op}), (200, {"done": False}),
              (200, {"done": True, "response": {"generateVideoResponse": {"generatedSamples": [
                  {"video": {"uri": "https://generativelanguage.googleapis.com/v1beta/files/x:download"}}]}}}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("veo")
    sub = p.submit(vr.ShotSpec(prompt="a lighthouse", duration_s=5, aspect="9:16", quality="standard"), "gk")
    c = rec.calls[0]
    assert c["url"].endswith("/models/veo-3.1-fast-generate-preview:predictLongRunning")
    assert c["headers"]["x-goog-api-key"] == "gk" and "gk" not in c["url"]
    params = c["body"]["parameters"]
    assert params == {"aspectRatio": "9:16", "durationSeconds": "6", "resolution": "720p",
                      "personGeneration": "allow_all"}
    assert sub.ref == op and sub.seconds == 6
    assert p.poll(sub, "gk").state == "pending"
    done = p.poll(sub, "gk")
    assert done.state == "done" and done.url.startswith("https://generativelanguage.googleapis.com/")
    # image-to-video: inline start frame, adult-only people setting; premium = 8 s 1080p
    rec2 = Rec((200, {"name": "models/veo-3.1-generate-preview/operations/z9"}))
    monkeypatch.setattr(vr, "_http", rec2)
    p.submit(vr.ShotSpec(prompt="x", duration_s=3, quality="premium", aspect="16:9", image=b"\xff\xd8jpeg",
                         image_mime="image/jpeg"), "gk")
    body = rec2.calls[0]["body"]
    assert body["instances"][0]["image"]["inlineData"]["mimeType"] == "image/jpeg"
    assert body["parameters"]["personGeneration"] == "allow_adult"
    assert body["parameters"]["durationSeconds"] == "8" and body["parameters"]["resolution"] == "1080p"
    # a forged operation name is never polled
    assert p.poll(vr.Submitted("veo", "m", "https://evil.example/x", 4), "gk").state == "failed"


def test_veo_model_ids_are_configurable(vr, monkeypatch):
    monkeypatch.setenv("ADPILOT_VEO_MODEL_DRAFT", "veo-3.1-lite-generate-001")
    assert vr.get_provider("veo").model("draft") == "veo-3.1-lite-generate-001"


def test_veo_is_off_without_a_configured_model(vr, monkeypatch):
    """The Veo 3.1 preview ids were shut down in the Gemini API (2026-10-22): with no
    model configured Veo is in no chain, so a render never burns a try on it, and a
    Gemini-only BYO key does not route the render onto a dead provider."""
    for q in ("DRAFT", "STANDARD", "PREMIUM", "4K"):
        monkeypatch.delenv(f"ADPILOT_VEO_MODEL_{q}", raising=False)
    monkeypatch.setattr("adpilot.secrets.get_secret", lambda *names: "x")
    p = vr.get_provider("veo")
    assert not any(p.supports(q) for q in vr.QUALITIES)
    assert all("veo" not in [x.name for x in vr.provider_chain(q)] for q in vr.QUALITIES)
    monkeypatch.setattr("adpilot.accounts.key_for", lambda acct, name: "gk" if name == "gemini" else None)
    assert not vr.byo_available("premium", {"id": "a"})
    with pytest.raises(vr.ProviderRejected):
        p.submit(vr.ShotSpec(prompt="x", duration_s=4, quality="draft"), "gk")
    monkeypatch.setenv("ADPILOT_VEO_MODEL_PREMIUM", "some-model; rm -rf")     # junk id is ignored
    assert not p.supports("premium")
    monkeypatch.setenv("ADPILOT_VEO_MODEL_PREMIUM", "veo-ga-model-001")
    names = [x.name for x in vr.provider_chain("premium")]
    assert p.supports("premium") and names[:2] == ["wavespeed", "veo"]      # back in, right after the house aggregator


def test_kling_on_fal_queue(vr, monkeypatch):
    rec = Rec((200, {"request_id": "req-12345678",
                     "status_url": "https://queue.fal.run/fal-ai/kling-video/requests/req-12345678/status",
                     "response_url": "https://queue.fal.run/fal-ai/kling-video/requests/req-12345678"}),
              (200, {"status": "IN_QUEUE"}), (200, {"status": "COMPLETED"}),
              (200, {"video": {"url": "https://v3.fal.media/files/out.mp4"}}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("kling")
    sub = p.submit(vr.ShotSpec(prompt="coffee pour", duration_s=4.4, aspect="9:16", quality="premium"), "fk")
    c = rec.calls[0]
    assert c["url"] == "https://queue.fal.run/fal-ai/kling-video/v3/pro/text-to-video"
    assert c["headers"]["Authorization"] == "Key fk"
    assert c["body"]["duration"] == "5" and c["body"]["aspect_ratio"] == "9:16"
    assert c["body"]["generate_audio"] is False
    assert p.poll(sub, "fk").state == "pending"
    res = p.poll(sub, "fk")
    assert res.state == "done" and res.url == "https://v3.fal.media/files/out.mp4"
    # image-to-video sends the start frame as a data URI
    rec2 = Rec((200, {"request_id": "req-abcdefgh"}))
    monkeypatch.setattr(vr, "_http", rec2)
    p.submit(vr.ShotSpec(prompt="x", duration_s=3, quality="draft", image=b"img"), "fk")
    assert rec2.calls[0]["url"].endswith("/v3/standard/image-to-video")
    assert rec2.calls[0]["body"]["start_image_url"].startswith("data:image/png;base64,")


def test_fal_key_never_goes_to_a_foreign_status_url(vr, monkeypatch):
    rec = Rec((200, {"request_id": "req-12345678", "status_url": "https://evil.example/steal",
                     "response_url": "http://queue.fal.run.evil.example/x"}),
              (200, {"status": "IN_PROGRESS"}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("seedance")
    sub = p.submit(vr.ShotSpec(prompt="x", duration_s=5, quality="standard"), "fk")
    p.poll(sub, "fk")
    assert all(c["url"].startswith("https://queue.fal.run/") for c in rec.calls)
    assert rec.calls[1]["url"] == "https://queue.fal.run/bytedance/seedance-2.0/requests/req-12345678/status"
    assert rec.calls[0]["body"]["resolution"] == "720p"


def test_seedance_maps_4x5_to_its_closest_portrait_ratio(vr, monkeypatch):
    rec = Rec((200, {"request_id": "req-12345678"}))
    monkeypatch.setattr(vr, "_http", rec)
    vr.get_provider("seedance").submit(vr.ShotSpec(prompt="x", duration_s=5, aspect="4:5"), "fk")
    assert rec.calls[0]["body"]["aspect_ratio"] == "3:4"      # 4:5 is cropped from 3:4, not 1:1


def test_runway_gen45(vr, monkeypatch):
    tid = "17f20503-6c24-4c16-946b-35dbbce2af2f"
    rec = Rec((200, {"id": tid}), (200, {"status": "RUNNING"}),
              (200, {"status": "SUCCEEDED", "output": ["https://dnznrvs05pmza.cloudfront.net/v.mp4"]}),
              (200, {"status": "FAILED", "failure": "content moderation"}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("runway")
    sub = p.submit(vr.ShotSpec(prompt="p" * 2000, duration_s=4, aspect="16:9", quality="standard"), "rk")
    c = rec.calls[0]
    assert c["url"] == "https://api.dev.runwayml.com/v1/text_to_video"
    assert c["headers"]["Authorization"] == "Bearer rk" and c["headers"]["X-Runway-Version"] == "2024-11-06"
    assert c["body"] == {"model": "gen4.5", "promptText": "p" * 1000, "duration": 4, "ratio": "1280:720"}
    assert p.poll(sub, "rk").state == "pending"
    assert p.poll(sub, "rk").url.endswith("/v.mp4")
    assert p.poll(sub, "rk").state == "failed"
    assert not p.supports("4k")


def test_wavespeed_text_and_image_to_video(vr, monkeypatch):
    """WaveSpeed (house aggregator): submit to {model}/{text|image}-to-video, poll
    predictions/{id}/result, read outputs[0]; a start frame is uploaded first and the
    model gets its https download url (never inline bytes)."""
    for q in ("DRAFT", "STANDARD", "PREMIUM", "4K"):
        monkeypatch.delenv(f"ADPILOT_WAVESPEED_MODEL_{q}", raising=False)
    rec = Rec((200, {"code": 200, "message": "success", "data": {"id": "pred_0123abcXYZ", "status": "created"}}),
              (200, {"code": 200, "data": {"id": "pred_0123abcXYZ", "status": "processing", "outputs": []}}),
              (200, {"code": 200, "data": {"id": "pred_0123abcXYZ", "status": "completed",
                                           "outputs": ["https://d3adzk3bdr4w7v.cloudfront.net/out.mp4"]}}),
              (200, {"code": 200, "data": {"status": "failed", "error": "content policy"}}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("wavespeed")
    sub = p.submit(vr.ShotSpec(prompt="coffee pour", duration_s=4.4, aspect="9:16", quality="standard"), "wk")
    c = rec.calls[0]
    assert c["url"] == "https://api.wavespeed.ai/api/v3/bytedance/seedance-2.5-flash/text-to-video"
    assert c["headers"]["Authorization"] == "Bearer wk" and "wk" not in c["url"]
    assert c["body"]["duration"] == 5 and c["body"]["resolution"] == "720p"
    assert c["body"]["aspect_ratio"] == "9:16" and c["body"]["generate_audio"] is False
    assert sub.ref == "pred_0123abcXYZ" and sub.seconds == 5 and sub.model == "bytedance/seedance-2.5-flash"
    assert p.poll(sub, "wk").state == "pending"
    assert rec.calls[1]["url"] == "https://api.wavespeed.ai/api/v3/predictions/pred_0123abcXYZ/result"
    res = p.poll(sub, "wk")
    assert res.state == "done" and res.url == "https://d3adzk3bdr4w7v.cloudfront.net/out.mp4"
    failed = p.poll(sub, "wk")
    assert failed.state == "failed" and "content policy" in failed.error
    # a forged prediction id is never polled
    assert p.poll(vr.Submitted("wavespeed", "m", "../../evil", 4), "wk").state == "failed"
    assert len(rec.calls) == 4

    # image-to-video: the frame goes up through /media/upload/binary, the model gets the url
    ups = []

    def up(method, url, *, headers, data, timeout=90):
        ups.append({"method": method, "url": url, "headers": headers, "data": data})
        return 200, {"code": 200, "data": {"download_url": "https://d2p7pge43lyniu.cloudfront.net/frame.jpg"}}

    monkeypatch.setattr(vr, "_http_bytes", up)
    rec2 = Rec((200, {"code": 200, "data": {"id": "pred_img_000001"}}))
    monkeypatch.setattr(vr, "_http", rec2)
    p.submit(vr.ShotSpec(prompt="x", duration_s=3, quality="draft", aspect="16:9", image=b"\xff\xd8jpeg",
                         image_mime="image/jpeg"), "wk")
    assert ups[0]["url"] == "https://api.wavespeed.ai/api/v3/media/upload/binary"
    assert ups[0]["headers"]["Authorization"] == "Bearer wk" and ups[0]["headers"]["Content-Type"] == "image/jpeg"
    assert ups[0]["data"] == b"\xff\xd8jpeg"
    c = rec2.calls[0]
    assert c["url"] == "https://api.wavespeed.ai/api/v3/wavespeed-ai/minimax-h3/image-to-video"
    assert c["body"]["image"] == "https://d2p7pge43lyniu.cloudfront.net/frame.jpg"
    assert "aspect_ratio" not in c["body"] and c["body"]["resolution"] == "480p"
    assert c["body"]["enable_prompt_expansion"] is False and c["body"]["duration"] == 3
    # an upload that returns no https url never reaches the model
    monkeypatch.setattr(vr, "_http_bytes", lambda *a, **k: (200, {"code": 200, "data": {"download_url": "http://x/y"}}))
    with pytest.raises(vr.ProviderError):
        p.submit(vr.ShotSpec(prompt="x", duration_s=3, quality="draft", image=b"img"), "wk")


def test_wavespeed_talking_avatar_uploads_photo_and_speech_then_polls(vr, monkeypatch):
    """Presenter spots: the photo and the mp3 go up through /media/upload/binary, the
    avatar model gets their https urls (never inline bytes), the key travels only in the
    Authorization header, and the usual prediction poll applies. Priced per second of
    speech with the vendor's 4 s minimum."""
    monkeypatch.delenv("ADPILOT_WAVESPEED_AVATAR_MODEL", raising=False)
    monkeypatch.delenv("ADPILOT_WAVESPEED_AVATAR_USD", raising=False)
    ups = []

    def up(method, url, *, headers, data, timeout=90):
        ups.append({"url": url, "headers": headers, "data": data})
        n = len(ups)
        return 200, {"code": 200, "data": {"download_url": f"https://d2p7pge43lyniu.cloudfront.net/u{n}"}}

    monkeypatch.setattr(vr, "_http_bytes", up)
    rec = Rec((200, {"code": 200, "data": {"id": "pred_avatar_0001", "status": "created"}}),
              (200, {"code": 200, "data": {"status": "completed", "outputs": ["https://cdn.example/out.mp4"]}}))
    monkeypatch.setattr(vr, "_http", rec)
    p = vr.get_provider("wavespeed")
    sub = p.submit_avatar(b"\x89PNGphoto", "image/png", b"ID3mp3", "warm, light smile", "wk")
    assert [u["headers"]["Content-Type"] for u in ups] == ["image/png", "audio/mpeg"]
    assert ups[1]["headers"]["file"].endswith(".mp3") and ups[0]["data"] == b"\x89PNGphoto"
    assert all(u["headers"]["Authorization"] == "Bearer wk" and "wk" not in u["url"] for u in ups)
    c = rec.calls[0]
    assert c["url"] == "https://api.wavespeed.ai/api/v3/heygen/avatar-6/turbo"       # the default engine
    assert c["body"] == {"image": "https://d2p7pge43lyniu.cloudfront.net/u1",
                         "audio": "https://d2p7pge43lyniu.cloudfront.net/u2", "prompt": "warm, light smile",
                         "resolution": "1080p"}
    assert c["headers"]["Authorization"] == "Bearer wk" and "wk" not in c["url"]
    assert sub.provider == "wavespeed" and sub.ref == "pred_avatar_0001"
    assert p.poll(sub, "wk").url == "https://cdn.example/out.mp4"
    assert p.avatar_cost_usd(2.5) == 0.24 and p.avatar_cost_usd(12) == 0.72    # 4 s minimum, $0.06 / s
    # the fallback engine takes the same inputs without a resolution and is priced on its own
    assert p.avatar_cost_usd(2.5, "bytedance/omni-human-2.0") == 0.4
    assert p.avatar_cost_usd(12, "bytedance/omni-human-2.0") == 1.2
    assert p.avatar_chain() == ["heygen/avatar-6/turbo", "bytedance/omni-human-2.0"]
    assert p.avatar_chain("premium") == ["bytedance/seedance-2.5-flash/talking-avatar"]
    assert p.avatar_cost_usd(12, p.avatar_chain("premium")[0]) == 3.6
    # no photo or speech -> refused before any upload; a bad model name is ignored
    with pytest.raises(vr.ProviderRejected):
        p.submit_avatar(b"", "image/png", b"ID3", "", "wk")
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_MODEL", "../evil")
    assert p.avatar_chain() == ["bytedance/omni-human-2.0"]            # the bad name is dropped
    monkeypatch.setenv("ADPILOT_WAVESPEED_AVATAR_FALLBACK", "none")
    assert p.avatar_chain() == [] and p.avatar_model() == ""


def test_wavespeed_models_are_configurable_per_quality_and_priced(vr, monkeypatch):
    p = vr.get_provider("wavespeed")
    for q in ("DRAFT", "STANDARD", "PREMIUM", "4K"):
        monkeypatch.delenv(f"ADPILOT_WAVESPEED_MODEL_{q}", raising=False)
        monkeypatch.delenv(f"ADPILOT_WAVESPEED_USD_{q}", raising=False)
    assert p.model("premium") == "google/veo3.1-fast" and p.resolution("premium") == "1080p"
    assert p.cost_usd(15, "premium") == 1.5 and p.cost_usd(15, "4k") == 3.75          # Veo 3.1 fast list price
    assert p.cost_usd(15, "draft") == 0.3 and p.cost_usd(15, "standard") == 3.24        # MiniMax H3 / Seedance 2.5
    assert all(p.supports(q) for q in vr.QUALITIES)
    # a Veo family model for draft: Veo request shape, 4|6|8 s clips, 720p
    monkeypatch.setenv("ADPILOT_WAVESPEED_MODEL_DRAFT", "google/veo3.1-lite")
    rec = Rec((200, {"code": 200, "data": {"id": "pred_veo_000001"}}))
    monkeypatch.setattr(vr, "_http", rec)
    sub = p.submit(vr.ShotSpec(prompt="x", duration_s=5, quality="draft", aspect="1:1", seed=7), "wk")
    c = rec.calls[0]
    assert c["url"] == "https://api.wavespeed.ai/api/v3/google/veo3.1-lite/text-to-video"
    assert c["body"]["duration"] == 6 and sub.seconds == 6 and c["body"]["resolution"] == "720p"
    assert c["body"]["aspect_ratio"] == "9:16" and c["body"]["negative_prompt"] and c["body"]["seed"] == 7
    assert p.cost_usd(10, "draft") == 0.8
    monkeypatch.setenv("ADPILOT_WAVESPEED_USD_DRAFT", "0.05")
    assert p.cost_usd(10, "draft") == 0.5                                                 # price override
    # MiniMax tops out at 1080p: configured for 4k it is left out of that tier
    monkeypatch.setenv("ADPILOT_WAVESPEED_MODEL_4K", "wavespeed-ai/minimax-h3")
    assert not p.supports("4k")
    # a malformed model id disables the tier instead of building a URL from it
    monkeypatch.setenv("ADPILOT_WAVESPEED_MODEL_STANDARD", "../predictions?x=")
    assert p.model("standard") == "" and not p.supports("standard")
    with pytest.raises(vr.ProviderRejected):
        p.submit(vr.ShotSpec(prompt="x", duration_s=4, quality="standard"), "wk")


def test_wavespeed_envelope_errors_are_classified(vr, monkeypatch):
    monkeypatch.setattr(vr, "_http", Rec((200, {"code": 400, "message": "invalid prompt", "data": {}})))
    with pytest.raises(vr.ProviderRejected):
        vr.get_provider("wavespeed").submit(vr.ShotSpec(prompt="x", duration_s=3), "wk")
    monkeypatch.setattr(vr, "_http", Rec((429, {"message": "rate limited"})))
    with pytest.raises(vr.ProviderError):
        vr.get_provider("wavespeed").submit(vr.ShotSpec(prompt="x", duration_s=3), "wk")
    monkeypatch.setattr(vr, "_http", Rec((200, {"code": 200, "data": {"status": "completed", "outputs": ["ftp://x/y"]}})))
    assert vr.get_provider("wavespeed").poll(vr.Submitted("wavespeed", "m", "pred_000001", 4), "wk").state == "failed"


def test_wavespeed_is_house_only(vr, monkeypatch):
    """WaveSpeed leads the house chains and is never part of a BYO render, even when a
    customer managed to store a key under its name: a customer's own video runs on
    their fal key, the house account is never spent on it."""
    for k in ("FAL_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "RUNWAYML_API_SECRET", "RUNWAY_API_KEY",
              "WAVESPEED_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for q in ("DRAFT", "STANDARD", "PREMIUM", "4K"):
        monkeypatch.delenv(f"ADPILOT_WAVESPEED_MODEL_{q}", raising=False)
        monkeypatch.delenv(f"ADPILOT_VEO_MODEL_{q}", raising=False)
    monkeypatch.setattr("adpilot.secrets.get_secret",
                        lambda *names: "x" if set(names) & {"FAL_KEY", "WAVESPEED_API_KEY"} else "")
    monkeypatch.setattr("adpilot.accounts.key_for", lambda acct, name: "tenant-key")   # every name, wavespeed too
    acct = {"id": "a"}
    ws = vr.get_provider("wavespeed")
    assert ws.account_keys == () and vr.byo_key(ws, acct) == ""
    for q in vr.QUALITIES:
        house = [p.name for p in vr.provider_chain(q)]
        byo = [p.name for p in vr.provider_chain(q, account=acct, source="byo")]
        assert house[0] == "wavespeed", (q, house)
        assert "wavespeed" not in byo and byo, (q, byo)
    assert [p.name for p in vr.provider_chain("standard")] == ["wavespeed", "kling", "seedance"]
    assert [p.name for p in vr.provider_chain("4k")] == ["wavespeed", "kling"]
    assert [p.name for p in vr.provider_chain("standard", preferred="v1")][0] == "kling"
    assert [p.name for p in vr.provider_chain("standard", preferred="v5", account=acct, source="byo")][0] == "kling"
    assert vr.alias_of("wavespeed") == "v5" and vr.real_name("v5") == "wavespeed"
    assert vr.key_for(ws, acct, "house") == "x" and vr.key_for(ws, acct, "byo") == ""


def test_http_errors_are_classified(vr, monkeypatch):
    monkeypatch.setattr(vr, "_http", Rec((401, {"detail": "bad key"})))
    with pytest.raises(vr.ProviderRejected):
        vr.get_provider("kling").submit(vr.ShotSpec(prompt="x", duration_s=3), "k")
    monkeypatch.setattr(vr, "_http", Rec((503, "upstream")))
    with pytest.raises(vr.ProviderError):
        vr.get_provider("kling").submit(vr.ShotSpec(prompt="x", duration_s=3), "k")


# --------------------------------------------------------------------------- #
# chain + keys
# --------------------------------------------------------------------------- #
def test_chain_uses_only_configured_house_keys_and_prefers_the_choice(vr, monkeypatch):
    for k in ("FAL_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "RUNWAYML_API_SECRET", "RUNWAY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr("adpilot.secrets.get_secret",
                        lambda *names: "x" if set(names) & {"FAL_KEY", "RUNWAYML_API_SECRET"} else "")
    names = [p.name for p in vr.provider_chain("standard")]
    assert names == ["kling", "seedance", "runway"]
    assert [p.name for p in vr.provider_chain("standard", preferred="v4")][0] == "runway"   # alias
    assert [p.name for p in vr.provider_chain("4k")] == ["kling"]
    assert vr.alias_of("kling") == "v1" and vr.real_name("v3") == "veo" and vr.real_name("evil") == ""


def test_byo_keys_are_separate_from_house_keys(vr, monkeypatch):
    monkeypatch.setattr("adpilot.accounts.key_for", lambda acct, name: "byo-fal" if name == "fal" else None)
    monkeypatch.setattr("adpilot.secrets.get_secret", lambda *names: "")
    acct = {"id": "a"}
    assert vr.byo_available("standard", acct)
    assert [p.name for p in vr.provider_chain("standard", account=acct, source="byo")] == ["kling", "seedance"]
    assert vr.provider_chain("standard", account=acct, source="house") == []
    assert vr.key_for(vr.get_provider("kling"), acct, "byo") == "byo-fal"


# --------------------------------------------------------------------------- #
# safe download
# --------------------------------------------------------------------------- #
class _Raw:
    """An unread urllib3-like response for netguard._transport."""

    def __init__(self, status, headers=None, body=b""):
        self.status, self.headers, self._chunks = status, headers or {}, [body]

    def read1(self, n):
        return self._chunks.pop(0) if self._chunks else b""

    def release_conn(self):
        pass


def _dns(monkeypatch, mapping):
    """getaddrinfo stub (host -> answers, one per call) that counts lookups."""
    import socket

    calls: dict = {}

    def fake(host, port, *a, **k):
        answers = mapping[host]
        i = calls.get(host, 0)
        calls[host] = i + 1
        ip = answers[min(i, len(answers) - 1)]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    monkeypatch.setattr("socket.getaddrinfo", fake)
    return calls


def test_fetch_media_sends_the_key_only_to_named_hosts(monkeypatch):
    from adpilot.video import fetch

    _dns(monkeypatch, {"generativelanguage.googleapis.com": ["142.250.1.1"], "cdn.example.net": ["93.184.216.34"]})
    seen = []

    def fake_transport(method, scheme, ip, port, host, path, headers, timeout):
        seen.append((host, ip, {k: v for k, v in headers.items() if k.lower() == "x-goog-api-key"}))
        if "googleapis" in host:
            return _Raw(302, {"Location": "https://cdn.example.net/v.mp4"})
        return _Raw(200, {"Content-Length": "5", "Content-Type": "video/mp4"}, b"video")

    monkeypatch.setattr("adpilot.netguard._transport", fake_transport)
    out = fetch.fetch_media("https://generativelanguage.googleapis.com/f:download",
                            key_headers={"x-goog-api-key": "secret"},
                            key_hosts=("generativelanguage.googleapis.com",))
    assert out == b"video"
    assert seen[0][2] == {"x-goog-api-key": "secret"} and seen[1][2] == {}      # CDN never sees it
    with pytest.raises(fetch.FetchError):
        fetch.fetch_media("http://cdn.example.net/v.mp4")
    monkeypatch.setattr("adpilot.netguard._transport",
                        lambda *a, **k: _Raw(200, {"Content-Length": "999999"}, b"x" * 999999))
    with pytest.raises(fetch.FetchError, match="too large"):
        fetch.fetch_media("https://cdn.example.net/v.mp4", max_bytes=1000)
    # no declared length: the streamed body is still capped
    monkeypatch.setattr("adpilot.netguard._transport", lambda *a, **k: _Raw(200, {}, b"x" * 5000))
    with pytest.raises(fetch.FetchError, match="too large"):
        fetch.fetch_media("https://cdn.example.net/v.mp4", max_bytes=1000)


def test_fetch_media_connects_to_the_vetted_ip_dns_rebinding(monkeypatch):
    """The provider host resolves to a public address when checked and to loopback
    afterwards: the download resolves once and connects to the vetted address, with
    the hostname kept for Host/SNI."""
    from adpilot.video import fetch

    calls = _dns(monkeypatch, {"media.provider.example": ["93.184.216.34", "127.0.0.1"]})
    seen = []

    def fake_transport(method, scheme, ip, port, host, path, headers, timeout):
        seen.append((ip, host, headers.get("Host")))
        return _Raw(200, {"Content-Type": "video/mp4"}, b"clip")

    monkeypatch.setattr("adpilot.netguard._transport", fake_transport)
    assert fetch.fetch_media("https://media.provider.example/v.mp4") == b"clip"
    assert seen == [("93.184.216.34", "media.provider.example", "media.provider.example")]
    assert calls["media.provider.example"] == 1
    # a redirect to a host that resolves internally is refused before any connection
    _dns(monkeypatch, {"media.provider.example": ["93.184.216.34"], "evil.example": ["10.0.0.5"]})
    from adpilot.netguard import UnsafeURLError

    monkeypatch.setattr("adpilot.netguard._transport",
                        lambda *a, **k: _Raw(302, {"Location": "https://evil.example/x"}))
    with pytest.raises(UnsafeURLError):
        fetch.fetch_media("https://media.provider.example/v.mp4")


def test_fetch_media_has_a_deadline(monkeypatch):
    from adpilot.video import fetch

    _dns(monkeypatch, {"cdn.example.net": ["93.184.216.34"]})
    monkeypatch.setattr("adpilot.netguard._transport",
                        lambda *a, **k: _Raw(302, {"Location": "https://cdn.example.net/again"}))
    clock = iter(range(0, 10_000, 400))
    monkeypatch.setattr("time.monotonic", lambda: float(next(clock)))
    with pytest.raises(fetch.FetchError, match="too long"):
        fetch.fetch_media("https://cdn.example.net/v.mp4", deadline=600)


def test_fetch_media_blocks_internal_addresses():
    from adpilot.netguard import UnsafeURLError
    from adpilot.video import fetch

    with pytest.raises((UnsafeURLError, fetch.FetchError)):
        fetch.fetch_media("https://169.254.169.254/latest/meta-data")


# --------------------------------------------------------------------------- #
# jobs.Reschedule
# --------------------------------------------------------------------------- #
def test_reschedule_requeues_without_spending_an_attempt(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import jobs

    now = [1000.0]
    monkeypatch.setattr(jobs, "_now", lambda: now[0])
    seen = []

    @jobs.register("test.waiter")
    def _h(ctx):
        seen.append(ctx.attempt)
        if len(seen) < 5:
            raise jobs.Reschedule(20, "waiting")
        return {"ok": True}

    j = jobs.enqueue("test.waiter", {}, "acme", max_attempts=1)
    for _ in range(4):
        jobs.run_pending()
        rec = jobs.get(j["id"], "acme")
        assert rec["status"] == "queued" and rec["attempts"] == 0
        assert jobs.run_pending()["ran"] == 0                  # not due before the delay
        now[0] += 21
    jobs.run_pending()
    rec = jobs.get(j["id"], "acme")
    assert rec["status"] == "succeeded" and seen == [1, 1, 1, 1, 1]

    monkeypatch.setattr(jobs, "MAX_TICKS", 2)

    @jobs.register("test.forever")
    def _f(ctx):
        raise jobs.Reschedule(1)

    j2 = jobs.enqueue("test.forever", {}, "acme")
    for _ in range(5):
        jobs.run_pending()
        now[0] += 2
    rec = jobs.get(j2["id"], "acme")
    assert rec["status"] == "failed" and "waited too long" in rec["error"]


# --------------------------------------------------------------------------- #
# storyboard -> VideoDoc
# --------------------------------------------------------------------------- #
def test_doc_from_spec_keeps_the_storyboard(monkeypatch):
    from adpilot.models import BrandColor, BrandProfile
    from adpilot.video.build import doc_from_spec

    brand = BrandProfile(slug="cy", name="Cyprus Mag", url="https://cy.example", tagline="Live Cyprus",
                         colors=[BrandColor(hex="#0e7490", role="primary")])
    spec = {"language": "el", "aspect": "9:16", "duration_s": 15,
            "brief": {"pace": "calm", "concept": "Καλοκαίρι",
                      "end_card": {"cta_label": "Διαβάστε", "destination_url": "https://cy.example/gr"}},
            "storyboard": {"beats": [
                {"t_start": 0, "t_end": 4, "on_screen_text": "Ζήστε την Κύπρο", "voiceover": "Ένα καλοκαίρι",
                 "scene": "beach"},
                {"t_start": 4, "t_end": 9, "on_screen_text": "Κάθε εβδομάδα", "voiceover": "", "scene": "cafe"},
                {"t_start": 9, "t_end": 12, "on_screen_text": "Νέο τεύχος", "voiceover": "Τώρα", "scene": "mag"},
                {"t_start": 12, "t_end": 15, "on_screen_text": "Διαβάστε", "scene": "end"}]},
            "master_prompt": {"shots": [{"prompt": "golden beach at dawn"}, {"prompt": "cafe"},
                                        {"prompt": "magazine on a table"}]}}
    d = doc_from_spec(spec, brand, doc_id="v1", quality="standard", image_id="a" * 32).model_dump()
    assert [s["text"] for s in d["scenes"]] == ["Ζήστε την Κύπρο", "Κάθε εβδομάδα", "Νέο τεύχος"]
    assert [s["prompt"] for s in d["scenes"]] == ["golden beach at dawn", "cafe", "magazine on a table"]
    assert d["language"] == "el" and d["end_card"]["cta"] == "Διαβάστε"
    assert d["end_card"]["url"] == "https://cy.example/gr"
    assert [c["text"] for c in d["captions"]] == ["Ένα καλοκαίρι", "Τώρα"]
    assert abs(d["duration"] - 15) < 0.05 and d["audio"]["music_track"] == "calm"
    assert d["scenes"][0]["asset_id"] == "a" * 32 and len({s["sid"] for s in d["scenes"]}) == 3
    # an end-card URL that is not https is not shown on the card
    spec["brief"]["end_card"]["destination_url"] = "javascript:alert(1)"
    assert doc_from_spec(spec, brand, doc_id="v2").model_dump()["end_card"]["url"] is None
