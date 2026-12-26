"""When consecutive bilabial stops meet, a closure is not extra voiced time."""
import unittest

from adpilot.twin import timing
from adpilot.video.captions import segments


class RomanianClosures(unittest.TestCase):
    def test_six_quiet_bins_do_not_consume_the_voiced_search_budget(self):
        # 20 ms bins. The final nasal runs through 2.10 s. A clear second
        # release follows at 2.22 s, 120 ms after the end of that sound.
        sound = ([0]*12 + [1600]*26 + [0]*4 + [1600]*7 + [0]*23 + [1600]*11
                 + [0]*4 + [1600]*18 + [0]*6 + [1600]*19 + [0] + [1600]*9
                 + [0]*2 + [1600]*12 + [0]*14)
        line = "Bună dimineața! Mă plimb prin Micro 3."
        words = timing.align(line, sound, language="ro-RO")
        self.assertEqual([w.start for w in words], [.24, .48, 1.44, 1.74, 2.22, 2.38, 2.84])
        self.assertEqual(words[3].end, 2.10)
        cues, used = segments([dict(text=line, start=0, end=3.35)], "highlight",
                              timed={line: words}, language="ro")
        self.assertEqual(used, 1)
        self.assertEqual([c.words[c.hi] for c in cues], line.split())
        self.assertEqual([round(c.start * 30) for c in cues[4:]], [67, 71, 85])
        self.assertFalse(cues[4].hi_group)
        self.assertEqual(cues[-1].words, ["Micro", "3."])
        self.assertEqual(timing.align(line, sound, language="en")[4].start, 1.98)

    def test_extension_requires_a_single_forward_closure_after_continuous_voice(self):
        def cut(quiet):
            levels = [0 if i in quiet else 1200 for i in range(60)]
            active = [i for i, v in enumerate(levels) if v]
            cuts = [0, active.index(15), len(active)]
            timing._snap_ro_lip_stops(["timp", "pentru"], active, cuts, levels, 100)
            return active[cuts[1]]
        self.assertEqual(cut(range(21, 27)), 27)
        self.assertEqual(cut(range(25, 32)), 32)
        self.assertEqual(cut(range(26, 33)), 15)
        self.assertEqual(cut(range(21, 29)), 15)
        self.assertEqual(cut([16, *range(21, 27)]), 15)
        self.assertEqual(cut([*range(21, 27), 30]), 15)
