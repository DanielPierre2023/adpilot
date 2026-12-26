"""Offline Basic contact timing. All acoustic fixtures are synthetic."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from adpilot.twin import basic_contacts as cues
from adpilot.video.captions import Word


def _voice(onset, murmur, gain=1):
    """Short voiced attack, optional low-only murmur, then strong formants."""
    t = np.arange(8000) / 8000
    tone = np.sin(2 * np.pi * 160 * (t - onset))
    formant = np.sin(2 * np.pi * 640 * (t - onset))
    active = (t >= onset) & (t < onset + .30)
    return (gain * active * (5000*tone + (t >= onset+murmur)*6000*formant)).astype("<i2")


class BasicContacts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "narration.mp3"

    def audio(self, samples):
        # Scene assembly stores the original data under an .mp3 suffix even
        # when this particular recording is lossless.
        with wave.open(str(self.path), "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", "NONE"))
            w.writeframes(samples.astype("<i2").tobytes())
        return self.path

    def test_contact_follows_measured_onset_and_respects_pause(self):
        for onset, scale in ((.23, .4), (.48, .9)):
            with self.subTest(onset=onset):
                path = self.audio(_voice(onset, .08, scale))
                words = [Word("„Mâine!”", onset-.01, onset+.30)]
                target, = cues.plan(path, words, language="RO_ro")
                self.assertEqual((target.index, target.sound), (0, "m"))
                self.assertLessEqual(target.start, onset)
                self.assertTrue(onset < target.center < target.end < onset+.08)
                self.assertEqual(words[0].start, onset-.01)
                self.assertEqual(cues.plan(path, [Word("Masa", 0., .20)]), [])

    def test_prevoiced_b_and_unvoiced_stop(self):
        short = self.audio(_voice(.3, 0))
        for word in ("Plan", "Bine"):
            target, = cues.plan(short, [Word(word, .30, .60)])
            self.assertTrue(.20 <= target.start < target.center < target.end < .30)
        self.assertEqual(cues.plan(short, [Word("Mai", .3, .60)]), [])
        voiced = self.audio(_voice(.30, .08))
        b, = cues.plan(voiced, [Word("Bilete", .3, .60)])
        self.assertTrue(b.start <= .30 < b.end < .38)
        self.assertEqual(cues.plan(voiced, [Word("Peste", .3, .60)]), [])

    def test_connected_murmur_cannot_steal_preceding_word(self):
        path = self.audio(_voice(.40, .15))
        words = [Word("un", .30, .46), Word("minut", .46, .70)]
        m, = cues.plan(path, words, language="ro-RO")
        self.assertEqual(m.index, 1)
        self.assertTrue(.44 <= m.start < m.center < m.end <= .55)

    def test_no_contact_from_noise_hum_or_click(self):
        rng = np.random.default_rng(42)
        voice = _voice(.3, .08)
        for signal in (np.zeros(8000), np.full(8000, 5000),
                       2000*rng.standard_normal(8000), 4000*np.sin(np.arange(8000)*.62)):
            x = voice.copy()
            x[3040:] = signal[3040:]
            self.assertEqual(cues.plan(self.audio(x), [Word("Mama", .3, .6)]), [])
            x[:3040] = 0
            self.assertEqual(cues.plan(self.audio(x), [Word("Parc", .38, .6)]), [])
        click = np.zeros(8000)
        click[2400] = 32000
        self.assertEqual(cues.plan(self.audio(click), [Word("Pot", .3, .6)]), [])

    def test_bad_timing_wrong_locale_and_ineligible_words_never_decode(self):
        path = self.audio(_voice(.3, .08))
        with patch.object(cues.subprocess, "run") as decode:
            for words in ([], [Word("Munte", -.01, .5)], [Word("Munte", .3, float("nan"))],
                          [Word("Munte", .3, .6), Word("Munte", .5, .8)],
                          [Word("Munte", .2, 602.)], [Word("Munte", .2, .5)]*4097,
                          [Word("Aici", .3, .6)], [Word("BMW", .3, .6)],
                          [Word("P1", .3, .6)], [Word("B.", .3, .6)], [None]):
                self.assertEqual(cues.plan(path, words), [])
            for locale in ("en", "rom", "", None):
                self.assertEqual(cues.plan(path, [Word("Munte", .3, .6)], language=locale), [])
            decode.assert_not_called()

    def test_decoder_issues_leave_input_unchanged(self):
        words = [Word("Mâine", .3, .6)]
        self.assertEqual(cues.plan(self.path, words), [])
        self.path.write_bytes(b"not audio")
        self.assertEqual(cues.plan(self.path, words), [])
        for error in (OSError(), subprocess.TimeoutExpired("ffmpeg", 60)):
            with patch.object(cues.subprocess, "run", side_effect=error):
                self.assertEqual(cues.plan(self.path, words), [])
        self.assertEqual(self.path.read_bytes(), b"not audio")

    def test_missing_tail_and_unresolved_overlap(self):
        path = self.audio(_voice(.3, .08))
        self.assertEqual(cues.plan(path, [Word("Mere", .3, 1.1)]), [])
        with patch.object(cues, "_voiced", return_value=[(28, 36)]), \
                patch.object(cues, "_stop", return_value=[(22, 28)]):
            self.assertEqual(cues.plan(path, [Word("Bine", .3, .60)]), [])
