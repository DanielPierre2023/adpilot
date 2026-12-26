"""Basic-only portrait fitting on synthetic stills. No personal data or model downloads."""
import subprocess
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageOps
import unittest

from adpilot.twin import basic_fit
from adpilot.video import assemble, captions


def observation(mode):
    face = [.38, .11, .55, .22] if mode == "wide" else [.37, .19, .62, .38]
    return dict(face=face, mode=mode, visible_hands=0 if mode == "close" else 2, confidence=.88)


def trial(mode="desk", *, size=(400, 544), output=(1080, 1920), frame=None):
    if frame is None:
        frame = Image.new("RGB", (160, round(160 * size[1] / size[0])))
    with patch.object(basic_fit.framing, "analyze", return_value=observation(mode)):
        return basic_fit.plan(*output, *size, frame, None, mode)


def _check_geometry_and_caption_slots(mode, source):
    W, H = 1080, 1920
    p = trial(mode, size=source)
    assert p is not None
    assert 0 <= p.x <= source[0] - p.w
    assert p.w >= .82 * source[0]
    assert p.sh == source[1] and p.sh - p.lower - p.upper >= .92 * p.sh
    assert all(v >= 0 and v % 2 == 0 for v in (p.w, p.x, p.upper, p.lower, p.add_top, p.add_bottom))
    assert abs(p.sh + p.add_top + p.add_bottom - p.w*H/W) <= 1
    assert ("maskedclamp" in p.filter()) == (source[1] < 720)
    assert "boxblur" not in p.filter()
    for words in (["Bună", "dimineața!"], ["Mă", "plimb", "prin"], ["Micro", "3."]):
        seg = captions.Segment(0, .4, words, 0)
        box = captions.render(W, H, seg, dict(style="highlight", language="ro"),
                              aspect="9:16", avoid=p.zones).getbbox()
        assert not any(captions._overlaps(box, exclusion) for exclusion in p.zones)
        low, high = {"wide": (.61, .70), "desk": (.43, .535), "cafe": (.43, .56),
                     "podcast": (.52, .61), "close": (.42, .70)}[mode]
        assert low*H <= box[1] < box[3] <= high*H


def _check_tabletop_margin_mirrors_with_the_picture():
    a = np.zeros((218, 160, 3), dtype=np.uint8)
    a[116:168:2, :14] = 128
    still = Image.fromarray(a)
    left = trial(frame=still)
    right = trial(frame=ImageOps.mirror(still))
    assert left.x < right.x
    assert left.x + right.x + left.w == 400
    assert trial(frame=still) == left


def _check_unsupported_geometry_skips_detection(args):
    with patch.object(basic_fit.framing, "analyze") as measure:
        assert basic_fit.plan(*args, Image.new("RGB", (160, 218)), None, "desk") is None
        measure.assert_not_called()


def _check_unknown_or_unsafe_pose_preserves_previous_layout(bad):
    result = observation("desk") | bad if bad else bad
    with patch.object(basic_fit.framing, "analyze", return_value=result):
        assert basic_fit.plan(1080, 1920, 400, 544, Image.new("RGB", (160, 218)), None, "desk") is None


def _check_bundled_ffmpeg_preserves_timeline_and_only_one_copy_of_each_mark():
    # A head and shoes near the top and bottom must not reappear in the margins.
    p = trial("wide", output=(360, 640))
    src = np.zeros((3, 544, 400), dtype=np.uint8)
    src[:, 30:65, 165:240] = 245
    src[:, 500:528, 165:240] = 245
    src[:, 200:235, 182:220] = np.array([45, 98, 186])[:, None, None]
    raw = subprocess.run(
        [assemble.ffmpeg_exe(), "-nostdin", "-v", "error", "-filter_complex_threads", "1",
         "-f", "rawvideo", "-s", "400x544", "-pix_fmt", "gray", "-i", "-",
         "-filter_complex", p.filter(), "-map", "[fit]", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        input=src.tobytes(), capture_output=True, timeout=30, check=True,
    ).stdout
    imgs = np.frombuffer(raw, np.uint8).reshape(3, 640, 360)
    assert (imgs[:, :40] < 10).all() and (imgs[:, -30:] < 10).all()
    for line in imgs[:, :, 180]:
        assert np.count_nonzero(np.diff((line > 220).astype(int)) == 1) == 2
    assert np.allclose(imgs[:, 250, 180], [45, 98, 186], atol=2)

class BasicPortraitFit(unittest.TestCase):
    def test_geometry_and_caption_slots(self):
        for mode in ("desk", "cafe", "podcast", "wide", "close"):
            for source in ((400, 544), (320, 512), (768, 1024)):
                with self.subTest(mode=mode, source=source):
                    _check_geometry_and_caption_slots(mode, source)

    def test_mirrored_tabletop(self):
        _check_tabletop_margin_mirrors_with_the_picture()

    def test_unsupported_geometry(self):
        for args in [
            (1920, 1080, 400, 544), (1080, 1920, 544, 400), (1080, 1920, 401, 544),
            (1080, 1920, 1080, 1920), (1080, 1920, 0, 0), (1080, 1920, "400", 544),
        ]:
            with self.subTest(args=args):
                _check_unsupported_geometry_skips_detection(args)

    def test_uncertain_pose(self):
        for bad in [
            None, {}, {"mode": "default"}, {"mode": "wide"}, {"confidence": .2},
            {"visible_hands": 0}, {"face": None}, {"face": [.02, .2, .36, .5]},
            {"face": [.35, .08, .68, .47]}, {"face": [.35, .2, .68, float("nan")]},
            {"face": [.35, .3, .64, .62]},
        ]:
            with self.subTest(bad=bad):
                _check_unknown_or_unsafe_pose_preserves_previous_layout(bad)

    def test_real_filter(self):
        _check_bundled_ffmpeg_preserves_timeline_and_only_one_copy_of_each_mark()
