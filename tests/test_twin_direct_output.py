"""Private-media-free checks for short presenter renders."""
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from adpilot.twin import scripts
from adpilot.video import assemble as av, captions


class DirectOutput(unittest.TestCase):
    def setUp(self):
        self.scene = av.SceneInput(1., kind="clip", presenter=True, path="test.mp4")
        self.spot = av.SpotInput([self.scene], av.BrandKit())

    def test_compositing_and_capacity_guards(self):
        self.assertTrue(av._direct_presenters(self.spot))
        for kit in [av.BrandKit(watermark=True), av.BrandKit(name="Test"), av.BrandKit(logo_png=b"logo")]:
            self.assertFalse(av._direct_presenters(replace(self.spot, kit=kit)))
        for change in (dict(transition="fade"), dict(text="Title"), dict(presenter=False),
                       dict(duration=31.), dict(duration=.51), dict(kind="image")):
            self.assertFalse(av._direct_presenters(replace(self.spot, scenes=[replace(self.scene, **change)])))
        for change in (dict(scenes=[]), dict(scenes=[self.scene]*6), dict(end_card={"duration": 1}),
                       dict(quality="4k")):
            self.assertFalse(av._direct_presenters(replace(self.spot, **change)))

    def test_directed_romanian_pause(self):
        for direction in scripts.DIRECTIONS:
            scene = {"direction": direction}
            prompt = scripts._talk_prompt(scene, "ro-RO")
            self.assertIn("silence", prompt)
            self.assertIn("vowel", prompt)
            self.assertIn("m, b and p", prompt)
            self.assertNotIn("silent nods", scripts._talk_prompt(scene, "en"))
        self.assertIn("hands at rest", scripts._talk_prompt({}, "ro"))

    def test_absolute_caption_clock(self):
        with tempfile.TemporaryDirectory() as wd:
            path = Path(wd)/"words.txt"
            segs = [captions.Segment(i/100, (i+1)/100, ["a"]) for i in range(500)]
            captions.write_overlay_list(segs, ["a.png"]*500, "blank.png", 5., str(path), fps=30)
            lines = path.read_text().splitlines()
            durations = [float(line.split()[1]) for line in lines if line.startswith("duration ")]
            self.assertEqual(len(durations), 150)
            self.assertAlmostEqual(sum(durations), 5., places=3)

    def test_real_cuts_padding_and_mixed_aspects(self):
        with tempfile.TemporaryDirectory() as wd:
            binary = av.ffmpeg_exe()
            def ff(*args):
                return subprocess.check_output([binary, "-v", "error", *args], timeout=45)
            scenes = []
            for i, color in enumerate(["red", "blue", "green"]):
                path = str(Path(wd)/f"{i}.mp4")
                size = "180x320" if not i else "320x180"
                ff("-f", "lavfi", "-i", f"color={color}:s={size}:r=25:d=0.4", "-c:v", "libx264", path)
                scenes.append(replace(self.scene, path=path, duration=(15+i)/30))
            out = str(Path(wd)/"out.mp4")
            beats = []
            av.assemble(replace(self.spot, scenes=scenes), wd, out, on_step=lambda: beats.append(1))
            self.assertEqual(len(beats), 5)
            self.assertFalse((Path(wd)/"body.mp4").exists())
            raw = ff("-i", out, "-vf", "crop=16:16,scale=1:1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
            self.assertEqual(len(raw), 48*3)
            channels = [max(range(3), key=lambda k: raw[i+k]) for i in range(0, len(raw), 3)]
            self.assertEqual(channels, [0]*15+[2]*16+[1]*17)
            self.assertTrue(av.has_audio(out))

    def test_caption_frames_in_ffmpeg(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as wd:
            blank, lit, manifest = [str(Path(wd)/name) for name in ("off.png", "lit.png", "caps.txt")]
            for path, level in [(blank, 0), (lit, 255)]:
                Image.new("RGB", (4, 4), (level,)*3).save(path)
            segs = [captions.Segment(i/30, (i+2)/30, ["Mă"]) for i in [8, 17, 44, 53, 87]]
            captions.write_overlay_list(segs, [lit]*5, blank, 3., manifest, fps=30)
            raw = subprocess.check_output([av.ffmpeg_exe(), "-v", "error", "-f", "concat",
                                           "-safe", "0", "-i", manifest, "-vf", "fps=30",
                                           "-pix_fmt", "gray", "-f", "rawvideo", "-"], timeout=20)
            self.assertEqual([i for i, pixel in enumerate(raw[::16]) if pixel > 128],
                             [8, 9, 17, 18, 44, 45, 53, 54, 87, 88])
