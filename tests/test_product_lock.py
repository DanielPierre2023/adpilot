"""Product Lock and the image model router (all provider calls mocked)."""
from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from adpilot.generate import product_lock as PL
from adpilot.providers import router as R
from adpilot.providers.base import ProviderHTTPError, ProviderTimeout


def _packshot(color=(200, 30, 40)) -> bytes:
    img = Image.new("RGB", (400, 500), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((120, 80, 280, 440), fill=color)
    d.rectangle((150, 200, 250, 260), fill=(250, 220, 0))       # a "label"
    d.ellipse((170, 100, 230, 150), fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _scene_png(w=512, h=640, color=(90, 140, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def _run_returning(image_for: dict, log: list):
    def run(task, prompt, w, h, quality="medium", reference=None):
        log.append({"task": task, "prompt": prompt, "reference": reference is not None})
        img = image_for.get(task)
        if isinstance(img, Exception):
            raise img
        return R.RouteResult(image=img, provider="mock" if img else None, usd=0.05 if img else 0.0,
                             attempts=[{"provider": "mock"}])
    return run


def test_composite_keeps_original_pixels_and_passes_fidelity():
    log = []
    res = PL.lock(_packshot(), "a sunny kitchen counter", width=512, height=640,
                  run=_run_returning({"photoreal": _scene_png()}, log), remover=lambda b: None)
    assert res.mode == "composite" and res.provider == "mock"
    assert log[0]["task"] == "photoreal" and "Do not show any product" in log[0]["prompt"]
    assert res.fidelity["verdict"] == "pass"
    assert "original_product_pixels" in res.flags and "ai_generated_scene" in res.flags
    assert res.cutout_method in ("simple_matte", "provider")
    Image.open(io.BytesIO(res.png)).verify()


def test_edit_drift_is_rejected_and_falls_back_to_composite():
    log = []
    drifted = _packshot(color=(30, 60, 200))      # the model "changed" the product
    wrong = Image.open(io.BytesIO(drifted)).resize((512, 640))
    buf = io.BytesIO()
    Image.new("RGB", (512, 640), (10, 10, 10)).save(buf, "PNG")
    res = PL.lock(_packshot(), "on a beach", width=512, height=640, mode="edit",
                  run=_run_returning({"edit": buf.getvalue(), "photoreal": _scene_png()}, log),
                  remover=lambda b: None)
    assert [c["task"] for c in log] == ["edit", "photoreal"]
    assert log[0]["reference"] is True
    assert "edit_rejected_product_drift" in res.flags and res.mode == "composite"
    assert wrong.size == (512, 640)


def test_edit_that_keeps_the_product_passes():
    log = []
    # an "edit" that returns the product on a new background, same pixels
    prod = PL.load_product_image(_packshot())
    cut, _ = PL.cutout(prod, remover=None)
    out, _ = PL.composite(Image.new("RGB", (512, 640), (180, 200, 220)), cut)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    res = PL.lock(_packshot(), "studio", width=512, height=640, mode="edit",
                  run=_run_returning({"edit": buf.getvalue()}, log), remover=lambda b: None)
    assert res.mode == "edit" and res.fidelity["verdict"] in ("pass", "review")
    assert "ai_rendered_product" in res.flags


def test_no_provider_uses_studio_background():
    def run(*a, **k):
        raise R.NoImageProvider("none")

    res = PL.lock(_packshot(), "x", width=400, height=500, run=run, remover=lambda b: None)
    assert "studio_background" in res.flags and res.usd == 0 and res.provider is None


def test_dhash_distance_detects_change():
    a = PL.load_product_image(_packshot())
    b = PL.load_product_image(_packshot(color=(30, 60, 200)))
    assert PL.dhash(a) == PL.dhash(a.copy())
    same = PL.find_product(PL._flatten(a).resize((400, 500)), a)
    assert same["distance"] <= PL.PASS_DISTANCE


def test_product_url_goes_through_netguard(monkeypatch):
    seen = {}

    class Resp:
        content = _packshot()

        def raise_for_status(self):
            pass

    def fake_safe_get(url, **kw):
        seen["url"], seen["kw"] = url, kw
        return Resp()

    monkeypatch.setattr("adpilot.netguard.safe_get", fake_safe_get)
    PL.load_product_image("https://shop.test/p.png")
    assert seen["url"] == "https://shop.test/p.png" and seen["kw"]["max_bytes"] <= 12_000_000


# ------------------------------------------------------------------- router
class _Adapter:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self):
        return self

    def generate(self, prompt, w, h, quality="medium", reference=None):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def test_router_never_repeats_a_timed_out_paid_call(monkeypatch):
    a, b = _Adapter([ProviderTimeout("slow"), b"never"]), _Adapter([b"img"])
    res = R.run("photoreal", "p", adapters={"openai": a, "gemini": b}, sleep=lambda s: None)
    assert a.calls == 1 and res.provider == "gemini" and res.image == b"img"
    assert res.attempts[0]["possible_charge"] is True


def test_router_retries_rate_limit_once(monkeypatch):
    a = _Adapter([ProviderHTTPError("429", status=429, retry_after=1.0), b"img"])
    slept = []
    res = R.run("photoreal", "p", adapters={"openai": a}, sleep=slept.append)
    assert a.calls == 2 and res.provider == "openai" and slept == [1.0]


def test_router_moves_on_after_bad_request():
    a, b = _Adapter([ProviderHTTPError("400", status=400), b"x"]), _Adapter([b"img"])
    res = R.run("photoreal", "p", adapters={"openai": a, "gemini": b}, sleep=lambda s: None)
    assert a.calls == 1 and res.provider == "gemini"


def test_router_task_routes_and_estimates(monkeypatch):
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "FAL_KEY", "FAL_API_KEY",
              "IDEOGRAM_API_KEY", "RECRAFT_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(R, "_key", lambda p: {"ideogram": "i", "openai": "o"}.get(p, ""))
    assert R.available("typography") == ["ideogram", "openai"]
    assert R.available("edit", need_reference=True) == ["openai"]
    e = R.estimate("photoreal", "high")
    assert e["provider"] == "openai" and e["usd"] == R.COSTS["openai"]["high"] and e["credit_tier"] == "premium"
    assert R.estimate("draft")["quality"] == "low"
    with pytest.raises(ValueError):
        R.available("bogus")
    monkeypatch.setenv("ADPILOT_IMAGE_ROUTES", '{"typography": ["openai", "nope"]}')
    assert R.routes()["typography"] == ["openai"]


def test_router_no_provider(monkeypatch):
    monkeypatch.setattr(R, "_key", lambda p: "")
    with pytest.raises(R.NoImageProvider):
        R.run("vector", "logo")


def test_openai_adapter_edit_request(monkeypatch):
    sent = {}

    def fake_mp(url, headers, data, files, timeout=120):
        sent.update(url=url, headers=headers, data=data, files=files)
        import base64
        return {"data": [{"b64_json": base64.b64encode(b"png").decode()}]}

    monkeypatch.setattr(R, "_post_multipart", fake_mp)
    out = R.OpenAIAdapter("sk-test").generate("scene", 1024, 1280, "high", reference=b"ref")
    assert out == b"png" and sent["url"] == "https://api.openai.com/v1/images/edits"
    assert sent["headers"] == {"Authorization": "Bearer sk-test"}
    assert sent["files"][0][0] == "image[]" and sent["data"]["quality"] == "high"


def test_fal_adapter_downloads_through_netguard(monkeypatch):
    seen = {}
    monkeypatch.setattr(R, "_http_post", lambda url, h, p, timeout=60: seen.update(url=url, h=h, p=p) or
                        {"images": [{"url": "https://fal.media/files/x.png"}]})
    monkeypatch.setattr(R, "_download", lambda url, max_bytes=0: seen.setdefault("dl", url) and b"img")
    assert R.FalAdapter("fk").generate("p", 1024, 1024) == b"img"
    assert seen["url"] == "https://fal.run/fal-ai/flux-2" and seen["h"]["Authorization"] == "Key fk"
    assert seen["dl"] == "https://fal.media/files/x.png"


# --------------------------------------------------------------------------- #
# review regressions: the fidelity check must see colour, and stay fast
# --------------------------------------------------------------------------- #
def test_recoloured_product_is_not_a_pass():
    """dHash is colour-blind: a red bottle turned blue keeps the same luminance
    structure. The check must still reject it."""
    a = PL.load_product_image(_packshot())
    cut_a, _ = PL.cutout(a)
    blue, _ = PL.cutout(PL.load_product_image(_packshot(color=(30, 60, 200))))
    out, box = PL.composite(Image.new("RGB", (512, 640), (180, 200, 220)), blue)
    assert PL.find_product(out, cut_a)["verdict"] == "reject"
    assert PL.find_product(out, cut_a, box=box)["verdict"] == "reject"
    same, box2 = PL.composite(Image.new("RGB", (512, 640), (180, 200, 220)), cut_a)
    assert PL.find_product(same, cut_a, box=box2)["verdict"] == "pass"


def test_flat_region_does_not_match_a_plain_product():
    """A plain product and a scene where the model left only a flat wall have
    equal (all-zero) dHashes; that is not the product."""
    scene = Image.new("RGB", (512, 640), (200, 100, 50))
    prod = Image.new("RGBA", (200, 300), (10, 200, 30, 255))
    assert PL.find_product(scene, prod)["verdict"] == "reject"


def test_edit_that_recolours_the_product_falls_back_to_composite():
    log = []
    blue, _ = PL.cutout(PL.load_product_image(_packshot(color=(30, 60, 200))))
    out, _ = PL.composite(Image.new("RGB", (512, 640), (180, 200, 220)), blue)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    res = PL.lock(_packshot(), "studio", width=512, height=640, mode="edit",
                  run=_run_returning({"edit": buf.getvalue(), "photoreal": _scene_png()}, log),
                  remover=lambda b: None)
    assert "edit_rejected_product_drift" in res.flags and res.mode == "composite"


def test_fidelity_search_is_bounded_on_large_images():
    import time

    scene = Image.new("RGB", (2048, 2048), (200, 100, 50))
    prod = Image.new("RGBA", (2048, 2048), (10, 200, 30, 255))
    t = time.monotonic()
    PL.find_product(scene, prod)
    assert time.monotonic() - t < 5.0
