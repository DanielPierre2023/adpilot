"""One horizontal anchor for a presenter shot, with every prior exclusion kept."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from adpilot.video import assemble as av, captions


class CaptionMotion(unittest.TestCase):
    def setUp(self):
        self.make_cards()

    def make_cards(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.files = []
        self.segments = []
        for i, width in enumerate((124, 106, 69)):
            path = Path(tmp.name) / f"card{i}.png"
            image = Image.new("RGBA", (270, 480))
            image.paste((50, 210, 220, 200), (117-width//2, 219, 117-width//2+width, 246))
            image.save(path)
            self.files.append(str(path))
            self.segments.append(captions.Segment(i, i+.8, ["test"]))
        self.window = (0, 3, [(0, 45, 270, 218), (0, 284, 270, 480)])
        self.original = self.bounds()

    def bounds(self):
        result = []
        for path in self.files:
            with Image.open(path) as image:
                result.append(image.getbbox())
        return result

    def align(self, frames):
        with patch.object(av.subprocess, "check_output", return_value=frames.tobytes()):
            av._align_presenter_cards("fitted.mp4", 270, 480, self.window, self.segments, self.files)

    def test_motion_changes_only_horizontal_anchor_for_all_widths(self):
        # A late object moving over either edge of a centred caption.
        for x, side, expected in ((46, 0, 6), (19, 2, 228)):
            with self.subTest(x=x):
                self.make_cards()
                frames = np.zeros((18, 160, 90), dtype=np.uint8)
                frames[13:16, 73:82, x:x+12] = 220
                self.align(frames)
                for previous, shifted in zip(self.original, self.bounds()):
                    self.assertEqual(shifted[side], expected)
                    self.assertEqual(shifted[1::2], previous[1::2])
                    self.assertEqual(shifted[2]-shifted[0], previous[2]-previous[0])

    def test_uniform_motion_low_contrast_and_no_motion_stay_centered(self):
        for level, stop in ((255, 90), (8, 55), (0, 55)):
            frames = np.zeros((18, 160, 90), dtype=np.uint8)
            frames[4:8, :, 0:stop] = level
            self.align(frames)
            self.assertEqual(self.bounds(), self.original)

    def test_missing_probe_keeps_every_original(self):
        for error in (subprocess.TimeoutExpired("ffmpeg", 30), OSError()):
            with patch.object(av.subprocess, "check_output", side_effect=error):
                av._align_presenter_cards("fitted.mp4", 270, 480, self.window, self.segments, self.files)
            self.assertEqual(self.bounds(), self.original)
        self.align(np.zeros((1, 160, 90), dtype=np.uint8))
        self.assertEqual(self.bounds(), self.original)

    def test_skip_missing_face_tight_face_or_cross_scene_caption(self):
        with patch.object(av, "_quiet_caption_edge") as choose:
            for window in ((0, 3, []), (0, 3, [(0, 0, 270, 220), (0, 280, 270, 480)]),
                           (0, 2.4, self.window[2])):
                av._align_presenter_cards("fitted.mp4", 270, 480, window, self.segments, self.files)
            choose.assert_not_called()
        self.assertEqual(self.bounds(), self.original)

    def test_existing_presenter_only_needs_a_composition_refresh(self):
        import hashlib
        import json
        from adpilot.twin import scripts

        rec = dict(language="ro-RO", captionStyle="highlight", aspects=["9:16"], rung="standard")
        sc = dict(text="Bună!", direction="desk", render=dict(videoId="clip", audioId="voice"))
        rec["scenes"] = [sc]
        sc["render"]["hash"] = scripts.scene_hash(rec, sc, {})
        old = ["ro-caption-v2", [["Bună!", "clip", "voice", None]], "highlight", ["9:16"], "ro-RO"]
        rec["compositionHash"] = hashlib.sha256(json.dumps(old, ensure_ascii=False).encode()).hexdigest()
        self.assertTrue(scripts._refresh_captions(rec))
        self.assertTrue(scripts._matches(rec, sc, {}))
        rec["compositionHash"] = scripts._composition(rec)
        self.assertFalse(scripts._refresh_captions(rec))
        self.assertFalse(scripts._refresh_captions(dict(rec, language="en")))
