import unittest

from adpilot.twin.timing import align


class RomanianBoundary(unittest.TestCase):
    def test_release_after_a_prolonged_vowel(self):
        for n in (22, 23, 24):
            audio = [5000]*n + [0]*3 + [5000]*(36-n)
            for suffix in ("", ".", ",", "!"):
                text = "Micro 3" + suffix
                first, second = align(text, audio, language="ro-RO")
                self.assertEqual((first.start, first.end), (0, n/50))
                self.assertEqual((second.start, second.end), ((n+3)/50, .78))
                self.assertEqual(second.text, "3" + suffix)
                self.assertEqual(align(text, audio, language="en")[1].start, .38)

    def test_preserve_correct_and_uncertain_boundaries(self):
        for audio in ([5000]*36, [5000]*20 + [0]*3 + [5000]*16,
                      [5000]*23 + [0] + [5000]*13, [5000]*24 + [0]*15 + [5000]*12,
                      [5000]*24 + [0]*3 + [400]*12):
            self.assertEqual(align("Micro 3", audio), align("Micro 3", audio, language="ro"))

    def test_no_guessing_other_tokens(self):
        audio = [5000]*24 + [0]*3 + [5000]*12
        for text in ("Micro 30", "Micro 3,5", "Micro 3-lea", "Micro. 3", "Sector 3", "Micro 2"):
            self.assertEqual(align(text, audio), align(text, audio, language="ro"))
