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
    """POST /video queues a render job; once it ran the spot is a real, playable MP4."""
    for k in ("FAL_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "RUNWAYML_API_SECRET", "RUNWAY_API_KEY"):
        monkeypatch.delenv(k, raising=False)          # no provider: brand-colour scenes, no spend
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    r = c.post("/video", json={"brand": "demo", "platform": "meta", "duration": 4, "aspect": "9:16"})
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]
    from adpilot import jobs

    jobs.run_pending()
    job = c.get(f"/jobs/{job_id}").json()
    assert job["status"] == "succeeded", job
    url = job["result"]["video_url"]
    assert url.startswith("/video/file/")

    rf = c.get(url)
    assert rf.status_code == 200
    assert rf.headers["content-type"] == "video/mp4"
    assert len(rf.content) > 2000
    assert _is_real_mp4(rf.content) > 10                     # a genuine, playable MP4


def test_template_scenes_follow_the_directors_storyboard():
    """ENG-03 regression: the storyboard is {"beats": [...]} with on_screen_text in the
    spot's language and the end card under brief.end_card — not the English tagline."""
    from adpilot.generate.video_render import _scenes
    from adpilot.models import BrandProfile

    brand = BrandProfile(slug="cy", name="Cyprus Mag", url="https://x", tagline="Live Cyprus",
                         value_props=["Fresh every week"], default_cta="Read the magazine")
    spec = {"brief": {"end_card": {"cta_label": "Διαβάστε τώρα", "destination_url": "https://x/gr"}},
            "storyboard": {"beats": [{"on_screen_text": "Ζήστε την Κύπρο"},
                                     {"on_screen_text": "Κάθε εβδομάδα"},
                                     {"on_screen_text": "Διαβάστε τώρα"}]}}
    sc = _scenes(brand, spec)
    assert [s["text"] for s in sc] == ["Ζήστε την Κύπρο", "Κάθε εβδομάδα", "Διαβάστε τώρα"]
    assert sc[-1]["cta"] is True and not any("Live Cyprus" in s["text"] for s in sc)
