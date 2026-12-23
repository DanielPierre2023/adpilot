import unittest

import numpy as np

from adpilot.twin.local_sync import Anchor, RATE, acoustics, select, synthesize, track


class LocalSync(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.frames = np.repeat(rng.integers(30, 200, (1, 100, 120, 3), dtype=np.uint8), 30, axis=0)
        self.frames[10:20, 60:66, 52:68] = 0
        self.anchor = Anchor(60, 60, 20)
        self.pcm = np.zeros(RATE)
        self.pcm[5400:10500] = np.sin(np.arange(5100) * .1) * .4

    def test_silence_closes_and_preserves_everything_outside_lips(self):
        target = np.roll(self.pcm, 4300)
        out, path = synthesize(self.frames, self.pcm, target, self.anchor)
        np.testing.assert_array_equal(out[:, :52], self.frames[:, :52])
        np.testing.assert_array_equal(out[:, :, :40], self.frames[:, :, :40])
        np.testing.assert_array_equal(out[12], self.frames[0])
        self.assertEqual(path[12], 0)
        self.assertTrue(10 <= path[22] < 20)
        self.assertEqual(out[22, 61, 60, 0], 0)
        self.assertEqual(len(path), 30)

    def test_tracks_translation(self):
        moving = np.stack([np.roll(self.frames[0], k, axis=1) for k in range(5)])
        self.assertEqual(track(moving, self.anchor), [(60+k, 60) for k in range(5)])

    def test_duration_changes(self):
        out, path = synthesize(self.frames, self.pcm, self.pcm[:12000], self.anchor)
        self.assertEqual(len(out), 22)
        self.assertTrue((path < 30).all())

    def test_reject_unsafe_reference(self):
        for anchor in (Anchor(2, 60, 20), Anchor(60, 60, 8)):
            with self.assertRaises(ValueError):
                track(self.frames, anchor)
        with self.assertRaisesRegex(ValueError, "tracking"):
            track(np.zeros_like(self.frames), self.anchor)

    def test_invalid_sound(self):
        for pcm in (np.zeros(RATE), np.full(RATE, np.nan), self.pcm[:900]):
            with self.assertRaises(ValueError):
                acoustics(pcm, 30)
        with self.assertRaises(ValueError):
            acoustics(self.pcm, 301)

    def test_no_audio_only_substitution(self):
        data = acoustics(self.pcm, 30)
        with self.assertRaises(ValueError):
            select(data, data, self.frames[:5], 20)
