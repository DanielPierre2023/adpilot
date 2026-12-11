"""Real video rendering: Pillow scenes -> MP4 (bundled ffmpeg), stored durably and served
at a same-origin /video/file/<id>. Verifies the whole path produces a readable MP4."""
from __future__ import annotations

import os
import tempfile

import imageio
from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def _brand(c):
    c.post("/brands", json={"name": "Demo", "slug": "demo",
                            "url": "https://demo.example", "languages": ["en"]})


def _is_real_mp4(data: bytes) -> int:
    fd, p = tempfile.mkstemp(suffix=".mp4")
    os.write(fd, data)
    os.close(fd)
    try:
        return sum(1 for _ in imageio.get_reader(p))
    finally:
        os.unlink(p)


def test_render_brand_video_unit():
    from adpilot.generate.video_render import render_brand_video
    from adpilot.models import BrandColor, BrandProfile

    brand = BrandProfile(slug="demo", name="Demo Co", url="https://x",
                         tagline="We build the future",
                         colors=[BrandColor(hex="#0e7490", role="primary")], default_cta="Book a call")
    spec = {"storyboard": [{"caption": "AI that works for you"}], "end_card": {"cta_label": "Get started"}}
    fd, out = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    made = render_brand_video(brand, spec, aspect="9:16", duration=4, out_path=out)
    assert made and os.path.getsize(out) > 2000
    assert _is_real_mp4(open(out, "rb").read()) > 10      # readable frames
    os.unlink(out)
    # no-spec fallback still renders
    fd2, out2 = tempfile.mkstemp(suffix=".mp4")
    os.close(fd2)
    assert render_brand_video(brand, None, aspect="1:1", duration=4, out_path=out2)
    os.unlink(out2)


def test_video_endpoint_renders_and_serves(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    r = c.post("/video", json={"brand": "demo", "platform": "meta", "duration": 4, "aspect": "9:16"})
    assert r.status_code == 200, r.text
    spec = r.json()
    assert spec.get("video_url"), spec.get("render_error")   # a real spot was produced
    assert spec["video_url"].startswith("/video/file/")

    rf = c.get(spec["video_url"])
    assert rf.status_code == 200
    assert rf.headers["content-type"] == "video/mp4"
    assert len(rf.content) > 2000
    assert _is_real_mp4(rf.content) > 10                     # a genuine, playable MP4
