"""Decoded checks on several Romanian presenter scenes at fractional-second joins."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from adpilot.video import assemble as av, captions


class PresenterJoins(unittest.TestCase):
    def test_audio_and_visible_captions_keep_the_same_frame_after_each_join(self):
        # Distinct waveforms expose swapped lines or missing sound. The 101-frame
        # interval has an exact sample count but no whole millisecond duration.
        with tempfile.TemporaryDirectory() as folder:
            self.check_timeline(Path(folder))

    def check_timeline(self, work):
        rate = 24000
        length = 101 / av.FPS
        reference = []
        scenes = []
        lines = []
        rng = np.random.default_rng(413)
        for i in range(4):
            path = work / f"take-{i}.wav"
            pcm = np.zeros(80400, dtype="<i2")
            pcm[6000:22500] = rng.integers(-4500, 4500, size=16500)
            pcm[35000:73000] = rng.integers(-4500, 4500, size=38000)
            reference.append(pcm)
            with wave.open(str(path), "wb") as stream:
                stream.setparams((1, 2, rate, 0, "NONE", "NONE"))
                stream.writeframes(pcm.tobytes())
            words = [captions.Word("Bună!", .24, .96), captions.Word("Mâine.", 1.44, 3.04)]
            scenes.append(av.SceneInput(duration=length, presenter=True, voice_delay=0,
                                        voiceover_path=str(path), words=words, color="#101010"))
            lines.append(dict(start=i*length, end=(i+1)*length, text="Bună! Mâine."))
        spot = av.SpotInput(scenes=scenes, kit=av.BrandKit(name="", watermark=False),
                            language="ro-RO", captions=lines, caption_style={"style": "highlight"})
        target = work / "talk.mp4"
        with patch.object(av, "dims", return_value=(270, 480)), patch.object(av, "_run", wraps=av._run) as commands:
            info = av.assemble(spot, str(work), str(target))
        self.assertEqual(info["captions"]["timed"], 4)
        cmd = next(c.args[0] for c in commands.call_args_list if c.args[0][-1] == str(target))
        self.assertEqual(cmd.count("-filter_complex"), 2)
        self.assertIn("adelay=161600S|161600S", cmd[cmd.index("-map")-1])

        def decode(*params):
            return subprocess.check_output([av.ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                                            "-i", str(target), *params, "pipe:1"], timeout=45)

        raw = decode("-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le")
        audio = np.frombuffer(raw, "<i2")
        rgb = decode("-an", "-pix_fmt", "rgb24", "-f", "rawvideo")
        pixels = np.frombuffer(rgb, "u1").reshape(-1, 480, 270, 3)
        self.assertEqual(len(pixels), 404)
        for i, original in enumerate(reference):
            start = 80800 * i
            part = audio[start:start+len(original)]
            self.assertGreater(np.corrcoef(original, part)[0, 1], .85)
            frames = pixels[101*i:101*(i+1)]
            r, g, b = frames.transpose(3, 0, 1, 2)
            active = ((r > 180) & (g > 145) & (b < 100)).sum((1, 2)) > 8
            self.assertEqual(np.flatnonzero(active).tolist(), [*range(7, 29), *range(43, 91)])
