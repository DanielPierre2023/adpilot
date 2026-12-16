"""The caption pack: styles, word timing, phrases, the safe-zone / size / contrast gate,
the one-stream overlay in the assembler, and real word times from the voice-over."""
from __future__ import annotations

import base64
import json
import os
import subprocess

import pytest

from adpilot.video import captions as C

from tests.test_video_pipeline import _create, _drain, _job, env  # noqa: F401  (fixture)


# --------------------------------------------------------------------------- #
# timing and phrases
# --------------------------------------------------------------------------- #
def test_estimated_word_times_cover_the_caption_in_order():
    ws = C.estimate_words("Most creators only know one way to get paid.", 1.0, 4.0)
    assert [w.text for w in ws] == "Most creators only know one way to get paid.".split()
    assert ws[0].start == 1.0 and ws[-1].end == 4.0
    assert all(a.end <= b.start for a, b in zip(ws, ws[1:]))
    assert ws[1].end - ws[1].start > ws[0].end - ws[0].start          # longer word, longer share


def test_alignment_characters_become_words():
    chars = list("Hi you,  ok")
    n = len(chars)
    ws = C.words_from_alignment(chars, [i * 0.1 for i in range(n)], [(i + 1) * 0.1 for i in range(n)], offset=2.0)
    assert [(w.text, w.start, w.end) for w in ws] == [("Hi", 2.0, 2.2), ("you,", 2.3, 2.7), ("ok", 2.9, 3.1)]


def test_real_times_are_used_only_for_the_same_words():
    cap = {"start": 0.0, "end": 3.0, "text": "Buy it today"}
    real = [C.Word("Buy", 0.2, 0.5), C.Word("it", 0.5, 0.7), C.Word("today", 0.8, 1.4)]
    assert [(w.start, w.end) for w in C.time_caption(cap, real)] == [(0.2, 0.5), (0.5, 0.7), (0.8, 1.4)]
    other = [C.Word("Something", 0.2, 0.5), C.Word("else", 0.5, 0.7)]
    est = C.time_caption(cap, other)
    assert [w.text for w in est] == ["Buy", "it", "today"] and est[-1].end == 3.0


def test_phrases_break_on_length_and_clause_ends():
    ws = C.estimate_words("One two three, four five six seven eight", 0, 8)
    ph = C.phrases(ws, 4, 24)
    assert [" ".join(w.text for w in p) for p in ph] == ["One two three,", "four five six seven", "eight"]


def test_segments_per_style_do_not_overlap_and_stop_before_the_end_card():
    caps = [{"start": 0.0, "end": 4.0, "text": "Most creators only know one way to get paid."},
            {"start": 3.5, "end": 9.0, "text": "Here are five, starting today!"}]
    for name, st in C.STYLES.items():
        segs, _ = C.segments(caps, name, body_end=6.0)
        assert segs, name
        assert all(a.end <= b.start + 1e-6 for a, b in zip(segs, segs[1:])), name
        assert max(s.end for s in segs) <= 6.0, name
        if st["per"] == "word":
            assert all(s.hi is not None for s in segs), name
            assert sum(1 for s in segs) == len("Most creators only know one way to get paid. Here are five, starting today!".split())
        if name == "oneword":
            assert all(len(s.words) == 1 for s in segs)
        if name == "slam":
            assert all(len(s.words) <= 2 for s in segs)


def test_too_many_word_segments_fall_back_to_phrases():
    text = " ".join(f"w{i}" for i in range(120))
    caps = [{"start": i * 10.0, "end": i * 10.0 + 9.5, "text": text} for i in range(4)]
    segs, _ = C.segments(caps, "oneword")
    assert len(segs) <= C.MAX_SEGMENTS and all(s.hi is None for s in segs)


# --------------------------------------------------------------------------- #
# the gate
# --------------------------------------------------------------------------- #
def test_contrast_gate_replaces_a_pair_under_three_to_one():
    assert C.contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21.0)
    t, b, _, fixed = C.colours({"color": "#777777", "background": "#888888"})
    assert fixed and t[:3] == (255, 255, 255) and b[:3] == (0, 0, 0)
    t, b, _, fixed = C.colours({"color": "#ffffff", "background": "#1e3a8a"})
    assert not fixed and b[:3] == (0x1e, 0x3a, 0x8a)
    _, _, _, fixed = C.colours({"color": "#ffffff", "background": "#00000010"})   # see-through box
    assert fixed


def test_placement_keeps_the_reels_safe_zone_and_moves_off_the_headline():
    W, H = 1080, 1920
    t, r, b, left = C.safe_zone("9:16")
    avoid = C.avoid_boxes(W, H, headline=True, watermark=True)
    x, y, moved = C.place(W, H, 700, 140, aspect="9:16", position="bottom", avoid=avoid)
    assert not moved and y + 140 <= H * (1 - b) and x + 700 <= W * (1 - r) and y >= H * t
    # a centred box lands on a headline band drawn mid-frame and moves to the next clear spot
    avoid = C.avoid_boxes(W, H, headline=True, watermark=True, bands=[0.46])
    x2, y2, moved2 = C.place(W, H, 700, 140, aspect="9:16", position="center", avoid=avoid)
    assert moved2 and y2 != int((H * t + H * (1 - b)) / 2 + (H * (1 - b) - H * t) * 0.12 - 70)
    assert H * t <= y2 and y2 + 140 <= H * (1 - b)


def test_letters_never_go_under_the_minimum_size():
    rep = C.Report()
    seg = C.Segment(0.0, 1.0, ["tiny"])
    img = C.render(540, 960, seg, {"style": "box", "size": 0.5}, aspect="9:16",
                   avoid=C.avoid_boxes(540, 960, headline=False, watermark=False), report=rep)
    assert rep.enlarged == 1 and C.min_px(540, 960) == 14
    bbox = img.getbbox()
    assert bbox and bbox[3] - bbox[1] >= C.min_px(540, 960)


def test_every_style_draws_inside_the_safe_zone_of_each_aspect():
    caps = [{"start": 0.0, "end": 2.0, "text": "Fresh coffee, delivered before seven every morning"}]
    for aspect, (W, H) in {"9:16": (720, 1280), "1:1": (720, 720), "4:5": (720, 900), "16:9": (1280, 720)}.items():
        t, r, b, left = C.safe_zone(aspect)
        for name in C.STYLES:
            segs, frames, rep = C.plan(caps, {"style": name}, W, H, aspect=aspect, body_end=2.0, headline=True,
                                       watermark=True, workdir="")
            seg = segs[0]
            img = C.render(W, H, seg, {"style": name}, aspect=aspect,
                           avoid=C.avoid_boxes(W, H, headline=True, watermark=True))
            x0, y0, x1, y1 = img.getbbox()
            assert x0 >= W * left - 1 and x1 <= W * (1 - r) + 1, (aspect, name)
            assert y0 >= H * t - 1 and y1 <= H * (1 - b) + 1, (aspect, name)


def test_overlay_list_is_one_stream_of_our_own_files(tmp_path):
    segs = [C.Segment(0.5, 1.0, ["a"]), C.Segment(1.0, 1.4, ["b"]), C.Segment(2.0, 2.5, ["c"])]
    p = tmp_path / "caps.txt"
    C.write_overlay_list(segs, ["/w/cap0.png", "/w/cap1.png", "/w/cap2.png"], "/w/blank.png", 3.0, str(p))
    lines = p.read_text().splitlines()
    assert lines[0] == "ffconcat version 1.0"
    assert lines[1:5] == ["file '/w/blank.png'", "duration 0.500", "file '/w/cap0.png'", "duration 0.500"]
    assert "file '/w/cap2.png'" in lines and lines[-1] == "file '/w/blank.png'"
    durs = [float(ln.split()[1]) for ln in lines if ln.startswith("duration")]
    assert sum(durs) == pytest.approx(3.0)


# --------------------------------------------------------------------------- #
# the assembler
# --------------------------------------------------------------------------- #
def _frame_px(video: str, t: float, x: int, y: int):
    from PIL import Image

    from adpilot.video.assemble import ffmpeg_exe

    out = video + f".{t:.2f}.png"
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", out],
                   check=True)
    with Image.open(out) as im:
        return im.convert("RGB").getpixel((x, y))


def test_assembler_burns_word_captions_as_one_overlay_and_not_over_the_end_card(tmp_path):
    from adpilot.video.assemble import BrandKit, SceneInput, SpotInput, assemble

    spot = SpotInput(scenes=[SceneInput(duration=2.0, color="#1d4ed8",
                                        words=[C.Word("Hello", 0.0, 0.6), C.Word("world", 0.7, 1.2)])],
                     kit=BrandKit(name="Demo"), aspect="9:16", quality="draft",
                     end_card={"headline": "Hi", "cta": "Go", "duration": 1.0},
                     captions=[{"start": 0.0, "end": 2.0, "text": "Hello world"},
                               {"start": 2.2, "end": 3.0, "text": "Never over the end card"}],
                     caption_style={"style": "oneword", "position": "bottom"})
    info = assemble(spot, str(tmp_path / "w"), str(tmp_path / "o.mp4"))
    rep = info["captions"]
    assert rep["style"] == "oneword" and rep["segments"] == 2 and rep["timed"] == 1
    lst = (tmp_path / "w" / "captions.txt").read_text()
    assert lst.startswith("ffconcat version 1.0")
    assert lst.count("/cap0.png'") == 1 and lst.count("/cap1.png'") == 1 and "/cap2.png'" not in lst
    W, H = info["width"], info["height"]
    # the first word's box sits in the lower part of the frame while it is spoken ...
    t, r, b, left = C.safe_zone("9:16")
    y = int(H * (1 - b)) - int(min(W, H) * 0.025) - int(min(W, H) * 0.046 * 1.7 * 0.6)
    from PIL import Image

    with Image.open(tmp_path / "w" / "cap0.png") as cap:       # the overlay frame itself
        alpha = [cap.getpixel((x, y))[3] for x in range(W)]
    x0 = next(x for x, a in enumerate(alpha) if a > 0)          # the box's left edge ...
    x = x0 + 6                                                  # ... probed in its padding, off the letters
    assert cap.getpixel((x, y))[:3] == (0, 0, 0)
    px = _frame_px(str(tmp_path / "o.mp4"), 0.45, x, y)
    assert max(px) < 90                                     # the dark caption box, not the blue scene (b=216)
    # ... and the end card carries no caption box at all
    px2 = _frame_px(str(tmp_path / "o.mp4"), 2.6, x, y)
    assert px2 != px


def test_render_result_reports_real_word_times_from_the_voice_over(env, monkeypatch):
    """ElevenLabs answers with character timestamps; the captions use them and the job
    result says so."""
    from adpilot.video import tts

    from tests.test_video_pipeline import _mp3

    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-house-key")
    mp3 = _mp3()
    seen = []

    def fake_post(url, headers, body, timeout=60):
        seen.append(url)
        text = body["text"]
        chars = list(text)
        n = len(chars)
        return json.dumps({"audio_base64": base64.b64encode(mp3).decode(),
                           "alignment": {"characters": chars,
                                         "character_start_times_seconds": [i * 0.05 for i in range(n)],
                                         "character_end_times_seconds": [(i + 1) * 0.05 for i in range(n)]}}).encode()

    monkeypatch.setattr(tts, "_post", fake_post)
    out = _create(env, quality="motion", voice="warm")
    _drain(env)
    did = out["video_doc_id"]
    doc = env["cust"].get(f"/videos/{did}").json()["doc"]
    doc["scenes"][0]["voiceover"] = "Fresh coffee every morning"
    doc["captions"] = [{"start": 0.1, "end": 2.5, "text": "Fresh coffee every morning"}]
    doc["caption_style"] = {"enabled": True, "style": "highlight", "position": "bottom"}
    assert env["cust"].put(f"/videos/{did}", json=doc).status_code == 200
    r = env["cust"].post(f"/videos/{did}/render")
    _drain(env)
    job = _job(env, r.json()["job_id"])
    assert job["status"] == "succeeded", job
    assert seen and "/with-timestamps" in seen[-1]
    cap = job["result"]["captions"]
    assert cap["style"] == "highlight" and cap["timed"] == 1 and cap["segments"] == 4


def test_a_plain_audio_answer_still_works_without_times():
    from adpilot.video import tts

    audio, words = tts._el_timed(b"ID3\x03\x00\x00\x00")
    assert audio.startswith(b"ID3") and words is None
    audio, words = tts._el_timed(b"{not json")
    assert audio is None and words is None


def test_caption_style_rejects_an_unknown_style_and_a_bad_colour():
    from pydantic import ValidationError

    from adpilot.creative_doc import CaptionStyle

    assert CaptionStyle().style == "highlight" and CaptionStyle(style="slam").accent == "#ffd60a"
    with pytest.raises(ValidationError):
        CaptionStyle(style="rainbow")
    with pytest.raises(ValidationError):
        CaptionStyle(accent="yellow; url(x)")


# --------------------------------------------------------------------------- #
# studio + Help
# --------------------------------------------------------------------------- #
CAP_KEYS = {"vx.capStyle", "vx.capAccent", "vx.capGate", "vx.capReport", "vx.capTimed", "vx.capMoved", "vx.capFixed",
            "vx.cs.box", "vx.cs.highlight", "vx.cs.oneword", "vx.cs.slam", "vx.cs.topline", "vx.cs.box.d",
            "vx.cs.highlight.d", "vx.cs.oneword.d", "vx.cs.slam.d", "vx.cs.topline.d"}


def test_caption_strings_exist_in_all_five_languages_with_the_same_placeholders():
    import re
    import shutil
    from pathlib import Path

    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    from tests.test_i18n_register import _dump

    tables = _dump(Path(__file__).resolve().parents[1])
    missing = [(L, k) for L in ("en", "ro", "el", "fr", "de") for k in sorted(CAP_KEYS)
               if not str((tables.get(L, {}).get(k) or {}).get("v") or "").strip()]
    assert not missing, missing
    for k in CAP_KEYS:
        want = sorted(re.findall(r"\{\w+\}", tables["en"][k]["v"]))
        for L in ("ro", "el", "fr", "de"):
            assert sorted(re.findall(r"\{\w+\}", tables[L][k]["v"])) == want, (L, k)


def test_the_video_extension_offers_every_style_and_reads_the_report():
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "adpilot/api/static/ext/30-video.js").read_text()
    assert "var CAP_STYLES = ['box', 'highlight', 'oneword', 'slam', 'topline']" in src
    assert "cs.style = id" in src and "cs.accent = acc.value" in src
    assert "o.captions" in src and "vx.capMoved" in src
    assert ".innerHTML" not in src and "insertAdjacentHTML" not in src


def test_help_describes_the_styles_and_the_check_in_every_language():
    from adpilot import help_center as hc
    from adpilot import kb

    for L in ("en", "ro", "el", "fr", "de"):
        html = hc.article("video", L, kb.facts(L))
        for key in ("vx.capStyle", "vx.cs.box", "vx.cs.highlight", "vx.cs.oneword", "vx.cs.slam", "vx.cs.topline"):
            assert kb.label(L, key) in html, (L, key)
        assert "ElevenLabs" not in html and "eleven" not in html.lower()
