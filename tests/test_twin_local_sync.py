import unittest

import numpy as np

from adpilot.twin.local_sync import Anchor, RATE, acoustics, romanian_closures, select, synthesize, track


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

    def test_small_acoustic_variations_do_not_cause_repeated_cuts(self):
        # Repeated switches to a distant unit would cost more than staying local.
        patches = np.full((20, 40, 40, 3), 100, dtype=np.uint8)
        src = np.zeros((20, 1))
        src[10:] = 4
        dst = np.array([[0.], [4.]] * 5)
        path = select((src, np.ones(20)), (dst, np.ones(10)), patches, 20)
        self.assertTrue(np.all(np.abs(np.diff(path)) <= 2))

    def test_strong_change_and_pause_override_continuity(self):
        patches = np.full((20, 40, 40, 3), 100, dtype=np.uint8)
        src = np.zeros((20, 1))
        src[10:] = 20
        dst = np.repeat([[0.], [20.], [0.]], 4, axis=0)
        energy = np.ones(12)
        energy[8:] = 0
        path = select((src, np.ones(20)), (dst, energy), patches, 20)
        self.assertTrue(np.all(path[:4] < 10))
        self.assertTrue(np.all(path[4:8] >= 10))
        self.assertTrue(np.all(path[8:] == 0))

    def test_no_audio_only_substitution(self):
        data = acoustics(self.pcm, 30)
        with self.assertRaises(ValueError):
            select(data, data, self.frames[:5], 20)

    def test_ro_stop_precedes_release_and_ignores_other_initials(self):
        for text in ("Bună!", "plimb", "„Pâine”"):
            cues = romanian_closures(self.pcm, text)
            np.testing.assert_array_equal(np.flatnonzero(cues), [8, 9])
        for text in ("Apă", "Trei", "Șapte", "România", "3"):
            self.assertFalse(romanian_closures(self.pcm, text).any())

    def test_ro_nasal_with_acoustic_support(self):
        samples = np.arange(RATE) / RATE
        pcm = np.zeros(RATE)
        pcm[3200:4800] = .15*np.sin(2*np.pi*160*samples[3200:4800])
        pcm[4800:9600] = .55*np.sin(2*np.pi*900*samples[4800:9600])
        np.testing.assert_array_equal(np.flatnonzero(romanian_closures(pcm, "Mă")), [5, 6])
        pcm[3200:4800] = .15*np.sin(2*np.pi*900*samples[3200:4800])
        self.assertFalse(romanian_closures(pcm, "Mă").any())

    def test_ro_uncertain_or_invalid_input(self):
        self.assertFalse(romanian_closures(np.zeros(RATE), "Mă plimb").any())
        self.assertFalse(romanian_closures(np.ones(RATE)*.5, "Bine").any())
        for text in ("", " " * 4, "a"*2049):
            with self.assertRaises(ValueError):
                romanian_closures(self.pcm, text)

    def test_closure_mask_is_optional_and_frame_local(self):
        baseline, path = synthesize(self.frames, self.pcm, self.pcm, self.anchor)
        mask = np.zeros(30, dtype=bool)
        plain, plain_path = synthesize(self.frames, self.pcm, self.pcm, self.anchor, closures=mask)
        np.testing.assert_array_equal(path, plain_path)
        np.testing.assert_array_equal(baseline, plain)
        mask[14:16] = True
        out, _ = synthesize(self.frames, self.pcm, self.pcm, self.anchor, closures=mask)
        np.testing.assert_array_equal(out[14:16], self.frames[:2])
        self.assertEqual(out[18, 61, 60, 0], 0)
        for bad in (mask[:-1], mask.astype(int)):
            with self.assertRaisesRegex(ValueError, "boolean"):
                synthesize(self.frames, self.pcm, self.pcm, self.anchor, closures=bad)

    def test_voiced_stop_requires_sustained_valley_and_strong_release(self):
        pcm = np.sin(np.arange(RATE)*.3)*.4
        pcm[:1067] *= .17
        np.testing.assert_array_equal(np.flatnonzero(romanian_closures(pcm, "Ba")), [0, 1])
        self.assertFalse(romanian_closures(pcm, "Pa").any())
        pcm[:533] *= 3
        self.assertFalse(romanian_closures(pcm, "Ba").any())

    def test_subframe_voiced_release_and_unvoiced_rejection(self):
        from adpilot.twin.local_sync import _fine_contact
        t = np.arange(RATE) / RATE
        pcm = np.sin(2*np.pi*200*t)
        pcm[7360:8000] *= .32
        self.assertEqual(_fine_contact(pcm, .56, .8, 'b', .3), 15)
        self.assertIsNone(_fine_contact(pcm, .56, .8, 'p', .3))
        pcm = np.sin(2*np.pi*1200*t)
        pcm[7360:8000] *= .32
        self.assertIsNone(_fine_contact(pcm, .56, .8, 'b', .3))

    def test_fine_stop_is_bounded_and_unambiguous(self):
        from adpilot.twin.local_sync import _fine_contact
        pcm = np.sin(2*np.pi*500*np.arange(RATE)/RATE)
        pcm[7040:8000] = 0
        self.assertEqual(_fine_contact(pcm, .55, .8, 'p', .3), 15)
        self.assertIsNone(_fine_contact(pcm, .55, .8, 'p', .5))
        pcm[9280:10240] = 0
        self.assertIsNone(_fine_contact(pcm, .55, .8, 'p', .3))
        self.assertIsNone(_fine_contact(np.zeros(RATE), .55, .8, 'p', .3))
