import unittest

import numpy as np

from adpilot.twin.ro_ctc import words
from adpilot.twin.ro_motion import predict, blend, penalty
from scripts.twin_quality import lag_ms, blockers, missing, LOOKS, MODELS


class NeuralLab(unittest.TestCase):
    def test_ctc(self):
        alphabet = "_mictreo|aș"
        trace = "mi_cro_|_trei"
        logits = np.eye(len(alphabet))[[alphabet.index(c) for c in trace]]
        a, b = words("Micro 3.", logits, alphabet, 1.3)
        self.assertEqual((a.text, b.text), ("Micro", "3."))
        self.assertAlmostEqual(b.start, .9)
        self.assertAlmostEqual(b.end, 1.3)
        with self.assertRaises(ValueError):
            words("Micro 3.", logits*0, alphabet, 1.3)
        with self.assertRaises(ValueError):
            words("aa", logits[:2], alphabet, .5)

    def test_fit(self):
        x = np.repeat(np.linspace(-1, 1, 60)[:, None], 12, 1)
        labels = (x[:, :1]+1)/2
        y = predict(x, x, labels)
        self.assertLess(np.mean(abs(y-labels)), .1)
        np.testing.assert_array_equal(y, predict(x, x, labels))
        with self.assertRaises(ValueError):
            penalty(x, x, np.zeros((60, 40, 40, 3)), 20)

    def test_blend(self):
        frame = np.zeros((120, 120, 3), np.uint8)
        donor = np.full((60, 60, 3), 255, np.uint8)
        blend(frame, donor, 60, 60, 30)
        self.assertGreater(frame[60, 60, 0], 200)
        self.assertFalse(frame[:40].any())
        self.assertFalse(frame[:, 90:].any())
        with self.assertRaises(ValueError):
            blend(frame, donor, 10, 10, 30)

    def test_offset(self):
        pcm = np.random.default_rng(42).normal(size=16000)
        self.assertEqual(lag_ms(pcm, np.roll(pcm, 320)), 20)
        with self.assertRaises(ValueError):
            lag_ms(pcm, pcm[::-1])

    def test_incomplete(self):
        self.assertEqual(len(missing({})), 35)
        rows = {(m, look): {"median_lip_ms": float("nan"), "detail_ratio": .2}
                for m in MODELS for look in LOOKS}
        for key in ["detail_ratio", "median_lip_ms", "staging", "blind_preference"]:
            self.assertIn("cafe/"+key, blockers(rows))
