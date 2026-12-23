"""Regression cases for numbered names in Romanian captions."""
import unittest

from adpilot.video.captions import Word, phrases, segments


class NumberedCaptions(unittest.TestCase):
    def test_micro_highlights_keep_recorded_times(self):
        text = "Mă plimb prin Micro 3."
        starts = [1.56, 1.82, 2.08, 2.4, 2.93]
        words = [Word(t, s, e) for t, s, e in zip(text.split(), starts, starts[1:] + [3.18])]
        result, used = segments([dict(text=text, start=1.5, end=3.2)], "highlight", timed={text: words})
        self.assertEqual(used, 1)
        self.assertEqual([(s.words[s.hi], s.start) for s in result], list(zip(text.split(), starts)))
        for s in result[-2:]:
            self.assertEqual(s.words, ["Micro", "3."])

    def test_limits_and_pauses(self):
        words = [Word("prin", 0, .2), Word("Micro", .2, .5), Word("3.", .55, .8)]
        self.assertEqual(phrases(words, 4, 11), [words[:1], words[1:]])
        self.assertEqual(phrases(words, 1, 24), [[w] for w in words])
        self.assertEqual(phrases(words, 4, 6), [[w] for w in words])
        words[-1] = Word("3.", .9, 1.2)
        self.assertEqual(phrases(words, 4, 24), [words[:2], words[2:]])
