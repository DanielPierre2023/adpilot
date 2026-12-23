import unittest

import numpy as np

from adpilot.twin.ro_phones import Phone, estimate, guidance, shape_cost, sounds


class PhoneTrial(unittest.TestCase):
    def test_spelling_and_number(self):
        self.assertEqual(sounds("Ştiinţă"), tuple("știință"))
        self.assertEqual(sounds("3."), tuple("trei"))
        self.assertEqual(sounds("Micro"), tuple("mikro"))
        self.assertEqual(sounds("chip"), tuple("kip"))
        self.assertEqual(sounds("câmp"), tuple("kîmp"))
        with self.assertRaises(ValueError):
            sounds("123")

    def test_stop_location_follows_audio(self):
        for delay in (.20, .45):
            t = np.arange(16000)/16000
            pcm = np.sin(2*np.pi*600*t)*((t >= delay) & (t < delay+.32))
            phones = estimate(pcm, "Pa")
            self.assertEqual([x.sound for x in phones], ["p", "a"])
            self.assertTrue(phones[0].supported)
            self.assertAlmostEqual(phones[0].end/100, delay, delta=.04)
            self.assertEqual(phones[0].end, phones[1].start)

    def test_internal_closures_and_unsupported_sounds(self):
        phones = [Phone(0,"a",0,10,True), Phone(0,"m",10,16,True),
                  Phone(0,"p",16,20,False), Phone(1,"o",20,30,True)]
        mask, vowels = guidance(phones, 9)
        np.testing.assert_array_equal(np.flatnonzero(mask), [3,4])
        self.assertFalse(vowels[mask].any())
        self.assertGreater(vowels[1,0], .9)
        self.assertGreater(vowels[7,1], .9)

    def test_recorded_aperture_preference(self):
        lips = np.full((3, 20, 40), 160.)
        lips[1,4:15,4:36] = 30
        lips[2,4:15,13:27] = 30
        cost = shape_cost(lips, np.eye(2))
        self.assertEqual(cost[0].argmin(), 1)
        self.assertEqual(cost[1].argmin(), 2)
        self.assertFalse(shape_cost(lips[:1], np.eye(2)).any())

    def test_invalid_or_unalignable_audio(self):
        for pcm in (np.zeros(16000), np.full(16000, np.nan), np.ones(160001)):
            with self.assertRaises(ValueError):
                estimate(pcm, "A")
        t = np.sin(np.arange(16000)*.3)
        for text in ("", None, "a"*400):
            with self.assertRaises(ValueError):
                estimate(t, text)

    def test_alignment_is_monotone_and_target_length_preserved(self):
        from adpilot.twin.local_sync import Anchor, synthesize
        t = np.arange(16000)/16000
        pcm = np.sin(2*np.pi*600*t)*((t >= .2) & (t < .45) | (t > .54) & (t < .82))
        phones = estimate(pcm, "Pa pa")
        self.assertEqual([p.word for p in phones], [0,0,1,1])
        self.assertTrue(all(x.end <= y.start for x,y in zip(phones,phones[1:])))
        closed, vowels = guidance(phones, 30)
        frame = np.random.default_rng(42).integers(20, 200, (1,100,120,3), dtype=np.uint8)
        frames = np.repeat(frame, 30, axis=0)
        frames[6:14,60:65,52:68] = 0
        out, path = synthesize(frames, pcm, pcm, Anchor(60,60,20), closures=closed, vowels=vowels)
        self.assertEqual(len(path), 30)
        self.assertTrue(closed.any())
        np.testing.assert_array_equal(out[closed], np.repeat(frame, closed.sum(), axis=0))
        np.testing.assert_array_equal(out[:,:35], frames[:,:35])
        with self.assertRaises(ValueError):
            synthesize(frames, pcm, pcm, Anchor(60,60,20), vowels=vowels[:-1])
