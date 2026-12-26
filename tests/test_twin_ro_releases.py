"""Regression cases for word timing across two consecutive Romanian lip stops."""
import unittest

from adpilot.twin import timing
from adpilot.video.captions import segments


class RomanianStops(unittest.TestCase):
    def test_plimb_prin_and_number_have_their_own_highlights(self):
        # Synthetic 20 ms bins with a long voiced nasal, a brief stop,
        # then continuous speech across the following word boundary.
        speech = ([0]*14 + [1600]*43 + [0]*28 + [1600]*9 + [0]*5 + [1600]*18
                  + [0]*3 + [1600]*19 + [0]*3 + [1600]*8 + [0]*4 + [1600]*11)
        line = "Bună dimineața! Mă plimb prin Micro 3."
        words = timing.align(line, speech, language="ro-RO")
        self.assertEqual([w.text for w in words], line.split())
        self.assertEqual([w.start for w in words[2:]], [1.7, 1.98, 2.40, 2.56, 3.08])
        card, used = segments([{"text": line, "start": 0, "end": 3.6}], "highlight",
                              timed={line: words}, language="ro")
        self.assertEqual(used, 1)
        self.assertEqual([s.words[s.hi] for s in card], line.split())
        self.assertEqual(round(card[4].start * 30), 72)
        self.assertFalse(card[4].hi_group)
        self.assertEqual(card[-1].words, ["Micro", "3."])
        self.assertEqual(timing.align(line, speech, language="en")[4].start, 2.22)

    def test_only_a_single_clear_release_can_move_the_cut(self):
        def cut(silence, tokens=("timp", "pentru"), low=0):
            levels = [1200 if i not in silence else 0 for i in range(50)]
            active = [i for i, v in enumerate(levels) if v]
            cuts = [0, 15, len(active)]
            for i in range(20, 23):
                if low:
                    levels[i] = low
            timing._snap_ro_lip_stops(tokens, active, cuts, levels, 100)
            return active[cuts[1]]
        self.assertEqual(cut([17, 18, 19]), 20)
        self.assertEqual(cut([17, 18, 19], low=120), 15)
        self.assertEqual(cut([17, 18, 19], ("timp", "liber")), 15)
        self.assertEqual(cut([17, 18, 19], ("timp.", "Pentru")), 15)
        self.assertEqual(cut([17]), 15)
        self.assertEqual(cut([10, 11, 21, 22]), 17)
        self.assertEqual(cut([15, 16, 22, 23]), 17)
        self.assertEqual(cut([30, 31, 32]), 15)
