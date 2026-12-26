"""No provider, private media or credentials required."""
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

from adpilot.twin import romanian as ro


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.s = np.random.default_rng(42).uniform(200, 4000, 900)

    def test_spelling(self):
        self.assertEqual(ro.normalize_speech("Ţară şi S\u0327tiinţă"), "Țară și Știință")

    def test_static_padding(self):
        for frames in [0, 1, 2, 4, 6, 12, 20]:
            shifted = np.pad(self.s, (frames, 0))
            self.assertEqual(ro.estimate_trim(self.s, shifted), frames/50 if frames > 2 else 0)

    def test_unsafe_offsets(self):
        for track in [self.s[6:], np.pad(self.s, (24, 0))]:
            with self.assertRaises(ro.Rejected):
                ro.estimate_trim(self.s, track)

    def test_silent_video_or_unrelated_track_is_not_shifted(self):
        for track in [np.array([]), np.zeros_like(self.s), self.s[::-1]]:
            self.assertEqual(ro.estimate_trim(self.s, track), 0)

    def test_drift(self):
        track = self.s.copy()
        track[-300:] = self.s[-308:-8]
        with self.assertRaises(ro.Rejected):
            ro.estimate_trim(self.s, track)
        with self.assertRaises(ro.Rejected):
            ro.verify_scene(self.s, track)

    def test_interior_loss(self):
        track = self.s.copy()
        track[250:300] = 0
        with self.assertRaises(ro.Rejected):
            ro.verify_scene(self.s, track)

    def test_wrong_take_with_similar_speech_and_pause_boundaries(self):
        master = self.s[:180].copy()
        other = self.s[300:480].copy()
        for levels in (master, other):
            levels[:10] = levels[60:75] = levels[-10:] = 0
        self.assertIsNone(ro.offset(master, other))
        with self.assertRaises(ro.Rejected):
            ro.verify_scene(master, other)

    def test_interior_substitution_between_delay_windows(self):
        track = self.s.copy()
        track[205:345] = self.s[600:740]
        with self.assertRaises(ro.Rejected):
            ro.verify_scene(self.s, track)

    def test_half_bin_encoded_audio_and_constant_level(self):
        # A scene cut between bins splits the energy over adjacent frames.
        track = np.sqrt(.5*(self.s**2 + np.roll(self.s, 1)**2))
        ro.verify_scene(self.s, .69*track)
        ro.verify_scene(np.full(200, 200.), np.full(200, 150.))

    def test_scene_boundaries(self):
        scenes = [(self.s, 18.033333), (self.s[::-1], 18)]
        with patch.object(ro, "levels", return_value=np.r_[self.s, 0, 0, self.s[::-1]]):
            ro.verify_export("clip", scenes)
        with patch.object(ro, "levels", return_value=np.r_[self.s, np.zeros(900)]):
            with self.assertRaises(ro.Rejected):
                ro.verify_export("clip", scenes)

    def test_real_aac_and_short_video(self):
        with tempfile.TemporaryDirectory() as wd:
            audio = str(Path(wd)/"source.wav")
            video = str(Path(wd)/"scene.mp4")
            with wave.open(audio, "wb") as w:
                w.setparams((1, 2, 8000, 0, "NONE", ""))
                samples = np.tile(np.sin(np.arange(160)*np.pi/8), 300)
                w.writeframes((samples*np.repeat(self.s[:300], 160)).astype("<i2").tobytes())
            speech = ro.levels(audio)
            for duration, padding in [(6.12, .12), (5.5, .12), (6.12, 0), (6.12, .35)]:
                subprocess.run([ro.ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"testsrc2=s=96x96:d={duration-padding}:r=30", "-i", audio,
                                "-vf", f"tpad=start_mode=clone:start_duration={padding}",
                                "-af", "adelay=120:all=1", "-c:v", "libx264", "-c:a", "aac",
                                "-ar", "48000", video], check=True, timeout=30)
                if padding != .12:
                    self.assertEqual(ro.scene_trim(video, speech, 6), 0.)
                elif duration > 6:
                    self.assertEqual(ro.scene_trim(video, speech, 6), .12)
                else:
                    with self.assertRaises(ro.Rejected):
                        ro.scene_trim(video, speech, 6)
                with self.assertRaises(ro.Rejected):
                    ro.verify_export(video, [(speech, 6)])


def test_untrimmed_picture_ends_during_speech_or_after_it(tmp_path):
    """The container soundtrack can outlast the video stream."""
    video = str(tmp_path / "short.mp4")
    subprocess.run([ro.ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc2=s=96x96:d=1:r=24", "-f", "lavfi", "-i",
                    "anullsrc=r=8000:cl=mono:d=2", "-c:v", "libx264", "-c:a", "aac",
                    video], check=True, timeout=30)
    speech = np.ones(100) * 800
    with np.testing.assert_raises(ro.Rejected):
        ro.scene_trim(video, speech, 2)
    speech[50:] = 0
    speech[-1] = 1000  # isolated click after the last word
    assert ro.scene_trim(video, speech, 2) == 0.
