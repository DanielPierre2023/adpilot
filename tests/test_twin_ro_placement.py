"""Use measured framing ranges, not any private footage."""
from types import SimpleNamespace
import pytest
from adpilot.video import assemble, captions


@pytest.mark.parametrize("face,mode", [
    ((0, .42), "cafe"), ((0, .49), "podcast"), ((.12, .42), "desk"), ((.08, .36), "wide"),
])
def test_presenter_captions_fit_between_chin_and_hand_band(face, mode):
    frame = SimpleNamespace(size=(160, 284))
    boxes = assemble._presenter_zones(1080, 1920, frame, face, "9:16", mode)
    assert len(boxes) == 2
    seg = captions.Segment(0, .4, ["Mă", "plimb", "prin"], 0)
    image = captions.render(1080, 1920, seg, dict(style="highlight", language="ro"),
                            aspect="9:16", avoid=boxes)
    bounds = image.getbbox()
    assert bounds[1] >= boxes[0][3]
    assert bounds[3] <= boxes[1][1]


def test_full_length_presenter_keeps_the_torso_clear():
    frame = SimpleNamespace(size=(160, 284))
    boxes = assemble._presenter_zones(1080, 1920, frame, (.08, .21), "9:16", "wide")
    assert len(boxes) == 2
    assert boxes[1] == (0, boxes[0][3], 1080, int(.59 * 1920))
    for words in (["Mă", "plimb", "prin"], ["Bună", "dimineața!"], ["Micro", "3."]):
        seg = captions.Segment(0, .4, words, 0)
        image = captions.render(1080, 1920, seg, dict(style="highlight", language="ro"),
                                aspect="9:16", avoid=boxes)
        bounds = image.getbbox()
        assert bounds[1] >= boxes[1][3] and bounds[3] <= .70 * 1920
        assert not any(captions._overlaps(bounds, b) for b in boxes)
    # A wider source receives blur fill. Keep the existing fitted layout.
    fitted = SimpleNamespace(size=(160, 214))
    assert len(assemble._presenter_zones(1080, 1920, fitted, (.08, .21), "9:16", "wide")) == 1


def test_face_priority_and_fitted_frame():
    zones = assemble._presenter_zones
    wide = SimpleNamespace(size=(160, 90))
    assert not zones(1080, 1920, wide, None, "9:16", "desk")
    assert len(zones(1080, 1920, wide, (.1, .4), "9:16", "desk")) == 1
    assert len(zones(1600, 900, wide, (.1, .4), "16:9", "desk")) == 1
    vertical = SimpleNamespace(size=(160, 284))
    assert len(zones(1080, 1920, vertical, (.1, .46), "9:16", "close")) == 1


def test_tall_caption_preserves_face_before_optional_gesture_space():
    boxes = assemble._presenter_zones(1080, 1920, SimpleNamespace(size=(160, 284)),
                                      (.1, .51), "9:16", "cafe")
    assert len(boxes) == 2
    for pos in ("top", "center", "bottom"):
        _, y, _ = captions.place(1080, 1920, 600, 157, aspect="9:16", position=pos, avoid=boxes)
        assert y >= boxes[0][3]
