from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

from adpilot.demo_clips import moments, render


class DemoTests(unittest.TestCase):
    def test_caption_search(self):
        s = "1\r\n00:00:01,120 --> 00:00:02,410\r\n<i>Ședință</i> cu echipa\r\n\r\n2\r\n00:00:03,000 --> 00:00:05,000\r\nContract"
        self.assertEqual(list(moments(s, "echipa sedinta")), [
            dict(start_ms=1120, end_ms=2410, text="Ședință cu echipa")])
        self.assertFalse(list(moments(s, "echipa contract")))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg needed")
    def test_render(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d)/"input.mp4", Path(d)/"demo.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:size=160x90:rate=30",
                            "-f", "lavfi", "-i", "anullsrc", "-t", "2", "-c:v", "libx264", "-c:a", "aac",
                            "-metadata", "title=private", str(src)], check=True)
            plan = {"clips": [[1000, 1500], [0, 500]], "masks": [[0, 0, 60, 60]]}
            for invalid in [dict(plan, masks=[[120, 0, 50, 20]]), dict(plan, clips=[[0, 9999]]), {"clips": []}]:
                with self.assertRaises(ValueError):
                    render(src, invalid, dst)
            render(src, plan, dst)
            probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                                                        "-of", "json", str(dst)]))
            self.assertEqual([s["codec_type"] for s in probe["streams"]], ["video"])
            self.assertNotIn("private", json.dumps(probe))
            self.assertAlmostEqual(float(probe["format"]["duration"]), 1, places=1)
            raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(dst),
                                           "-f", "rawvideo", "-pix_fmt", "gray", "-"])
            self.assertEqual(len(raw), 30*160*90)
            for i in range(0, len(raw), 160*90):
                self.assertLess(raw[i+20], 8)
                self.assertGreater(raw[i+120], 245)
            with self.assertRaises(ValueError):
                render(src, plan, dst)
