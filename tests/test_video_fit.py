"""Fitting pictures and clips to the output aspect, and Animate 2.0.

Why: an animated creative was a 4:5 picture cover-cropped into a 9:16 reel — the headline
baked into it cut off, the picture "zoomed" — with no text, no end card and no sound.
"""
from __future__ import annotations

import io
import os
import subprocess

import numpy as np
import pytest
from PIL import Image

from adpilot.video import assemble as A
from adpilot.video import fit as F

from tests.test_video_pipeline import _drain, _job, env  # noqa: F401  (fixture)


def _two_tone(w: int, h: int) -> bytes:
    """Left half red, right half blue: a crop or a blur is visible in one pixel."""
    im = Image.new("RGB", (w, h), (220, 20, 20))
    im.paste((20, 20, 220), (w // 2, 0, w, h))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_mismatch_threshold():
    assert F.mismatch(1920, 1080, 1080, 1920)          # landscape into a reel
    assert F.mismatch(1080, 1350, 1080, 1920)          # 4:5 into 9:16
    assert not F.mismatch(1080, 1920, 1080, 1920)
    assert not F.mismatch(1088, 1920, 1080, 1920)      # a model's rounding
    assert not F.mismatch(0, 0, 1080, 1920)


def test_fit_image_keeps_the_whole_picture_over_a_blurred_copy():
    out = F.fit_image(_two_tone(400, 300), 540, 960)
    im = Image.open(io.BytesIO(out)).convert("RGB")
    assert im.size == (540, 960)
    a = np.asarray(im)
    mid = a[480]                                       # the fitted picture: full width, two tones
    assert tuple(mid[60]) [0] > 150 and mid[60][2] < 80 and mid[480][2] > 150 and mid[480][0] < 80
    top = a[20, 270]                                   # the blur band: a darkened mix, no hard edge
    assert 20 < top[0] < 160 and 20 < top[2] < 160
    # a matching aspect is still a plain cover crop (no bands)
    same = Image.open(io.BytesIO(F.fit_image(_two_tone(540, 960), 540, 960))).convert("RGB")
    assert tuple(np.asarray(same)[20, 60]) == (220, 20, 20)


def test_ffmpeg_fit_blurs_only_on_a_mismatch():
    cover = F.ffmpeg_fit(1080, 1920, 1080, 1920)
    assert "boxblur" not in cover and cover.startswith("[0:v]scale=1080:1920")
    fill = F.ffmpeg_fit(1080, 1920, 1920, 1080, "0:v", "b")
    assert "boxblur" in fill and "overlay=(1080-w)/2:(1920-h)/2" in fill and fill.endswith("[b]")


def test_a_landscape_clip_is_blur_filled_into_a_reel(tmp_path):
    src = tmp_path / "wide.png"
    src.write_bytes(_two_tone(640, 360))
    clip = tmp_path / "wide.mp4"
    subprocess.run([A.ffmpeg_exe(), "-y", "-loglevel", "error", "-loop", "1", "-t", "1", "-i", str(src),
                    "-pix_fmt", "yuv420p", "-r", "30", str(clip)], check=True)
    assert A.probe_dims(str(clip)) == (640, 360)
    overlay = tmp_path / "ov.png"
    Image.new("RGBA", (360, 640), (0, 0, 0, 0)).save(overlay)
    out = tmp_path / "seg.mp4"
    A._clip_segment(str(clip), str(overlay), 0.0, 1.0, 360, 640, str(out), fade_in=False)
    frame = tmp_path / "f.png"
    subprocess.run([A.ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(out), "-frames:v", "1",
                    str(frame)], check=True)
    a = np.asarray(Image.open(frame).convert("RGB"))
    assert a.shape[:2] == (640, 360)
    assert a[320, 40][0] > 150 and a[320, 320][2] > 150          # the whole clip, both halves, mid band
    top = a[40, 180]
    assert 20 < top[0] < 170 and 20 < top[2] < 170               # a blurred, darkened band above it


def test_start_image_is_fitted_to_the_spot_aspect(env):
    from adpilot import gallery
    from adpilot.video import pipeline as pl

    img_id, _ = gallery.save(_two_tone(400, 500), account_id=env["aid"])
    data, mime = pl._start_image({"asset_id": img_id}, env["aid"], "9:16")
    assert mime == "image/jpeg"
    assert Image.open(io.BytesIO(data)).size == (1080, 1920)
    data, _ = pl._start_image({"asset_id": img_id}, env["aid"], "4:5")
    assert Image.open(io.BytesIO(data)).size == (1080, 1350)
    assert pl._start_image({"asset_id": img_id}, env["oid"], "9:16") == (None, "image/png")


def test_animate_moves_the_clean_picture_and_adds_text_end_card_and_music(env):
    from adpilot import gallery

    e, aid, c = env["e"], env["aid"], env["cust"]
    composed, _ = gallery.save(_two_tone(432, 540), account_id=aid)
    clean, _ = gallery.save(_two_tone(432, 540), account_id=aid)
    foreign, _ = gallery.save(_two_tone(432, 540), account_id=env["oid"])
    before = e.available(aid)
    r = c.post("/videos/animate", json={"brand": "demo", "image_id": composed, "background_id": clean,
                                        "headline": "Thinking of moving to Cyprus?", "cta": "Book a call",
                                        "url": "https://demo.example/move", "aspect": "9:16"})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits_reserved"] == 59                       # still one block: 6 s + a 2 s end card
    doc = c.get(f"/videos/{out['video_doc_id']}").json()["doc"]
    sc = doc["scenes"][0]
    assert sc["asset_id"] == clean and sc["text"] == "Thinking of moving to Cyprus?"
    assert doc["end_card"]["cta"] == "Book a call" and doc["end_card"]["url"] == "https://demo.example/move"
    assert doc["end_card"]["duration"] == 2.0 and doc["duration"] == 8.0
    assert doc["audio"]["music_track"] == "uplift"
    assert doc["title"] == "Thinking of moving to Cyprus?"
    # another account's clean picture is ignored: the finished creative moves, its text is in it already
    r = c.post("/videos/animate", json={"brand": "demo", "image_id": composed, "background_id": foreign,
                                        "headline": "Hello", "music": False})
    assert r.status_code == 202, r.text
    doc2 = c.get(f"/videos/{r.json()['video_doc_id']}").json()["doc"]
    assert doc2["scenes"][0]["asset_id"] == composed and doc2["scenes"][0]["text"] == ""
    assert doc2["audio"]["music_track"] == "" and doc2["end_card"]["cta"]      # the brand's default button
    _drain(env)
    assert _job(env, out["job_id"])["status"] == "succeeded"
    subs = env["fal"].submits()
    assert subs and subs[0][1].endswith("/image-to-video")
    start = subs[0][2]["start_image_url"]
    raw = __import__("base64").b64decode(start.split(",", 1)[1])
    assert Image.open(io.BytesIO(raw)).size == (1080, 1920)   # the picture reaches the model at the reel's aspect
    assert e.available(aid) == before - 59 - 59
