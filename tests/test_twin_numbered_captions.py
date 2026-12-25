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

    def test_missing_alignment_on_repeated_line(self):
        line = "Micro 3."
        second = [Word("Micro", 2.3, 2.8), Word("3.", 2.9, 3.2)]
        caps = [dict(text=line, start=i, end=i+2) for i in (0, 2, 4)]
        out, used = segments(caps, "highlight", timed={line: second, (line, 2): second})
        self.assertEqual(used, 1)
        self.assertEqual([x.words[x.hi] for x in out], line.split()*3)
        self.assertEqual([x.start for x in out[2:4]], [2.3, 2.9])
        self.assertLessEqual(out[1].end, 2)
        self.assertGreaterEqual(out[4].start, 4)
