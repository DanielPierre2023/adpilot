"""Full-length and mixed-aspect presenter framing on vertical output."""
import unittest

from PIL import Image

from adpilot.video import assemble as av, captions


class WidePresenter(unittest.TestCase):
    def test_torso_reserved_only_with_matching_face_and_framing(self):
        full = Image.new("RGB", (160, 284))
        fitted = Image.new("RGB", (160, 214))
        face = (.10, .206)
        boxes = av._presenter_zones(1080, 1920, full, face, "9:16", "wide")
        self.assertEqual(boxes[1], (0, boxes[0][3], 1080, int(.59*1920)))
        self.assertEqual(len(av._presenter_zones(1080, 1920, fitted, face, "9:16", "wide")), 1)
        self.assertEqual(len(av._presenter_zones(1080, 1920, full, face, "9:16", "close")), 1)
        self.assertEqual(len(av._presenter_zones(1080, 1350, full, face, "4:5", "wide")), 1)
        self.assertEqual(av._presenter_zones(1080, 1920, full, None, "9:16", "wide"), [])
        for movement, projected in (("desk", face), ("wide", (.17, .41))):
            zones = av._presenter_zones(1080, 1920, full, projected, "9:16", movement)
            self.assertEqual(zones[1], (0, int(.59*1920), 1080, 1920))

    def test_one_and_two_line_cards_fit_under_torso(self):
        for quality in ("draft", "standard", "4k"):
            w, h = av.dims("9:16", quality)
            boxes = av._presenter_zones(w, h, Image.new("RGB", (160, 284)), (.10, .206), "9:16", "wide")
            for words in (["Bună", "dimineața!"], ["Cumpărături", "importante", "acum"]):
                seg = captions.Segment(0, 1, words, hi=0)
                image = captions.render(w, h, seg, {"style": "highlight", "language": "ro"},
                                        aspect="9:16", avoid=boxes)
                area = image.getbbox()
                self.assertGreaterEqual(area[1], .59*h - 1)
                self.assertLessEqual(area[3], .70*h)
                self.assertFalse(any(captions._overlaps(area, zone) for zone in boxes))
