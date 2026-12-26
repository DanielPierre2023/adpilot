"""Small, offline regression cases for the Twin caption timeline."""
from unittest.mock import patch

import pytest

from adpilot.video import captions as c


def _words(text, times):
    return [c.Word(token, a, b) for token, a, b in zip(text.split(), times, times[1:])]


@pytest.mark.parametrize("missing", range(5))
@pytest.mark.parametrize("frames", [120, 121])
def test_one_missing_alignment_does_not_borrow_a_neighbours_final_bin(missing, frames):
    text = "Bună tuturor! Mă duc în Micro 3. Vă invit la o întâlnire."
    caps, timed = [], {}
    for i in range(5):
        start = i * frames / 30
        cap = dict(text=text.replace(" ", "  "), start=round(start, 2), end=round((i+1)*frames/30, 2))
        caps.append(cap)
        if i != missing:
            # At 121 frames the final 20 ms bin straddles the next cut.
            times = [start + .12 + .3*j for j in range(12)] + [start + 4.04]
            timed[text, cap["start"]] = timed[text] = _words(text, times)
    out, used = c.segments(caps, "highlight", timed=timed, language="ro")
    assert used == 4
    for i, cap in enumerate(caps):
        local = [s for s in out if cap["start"] <= s.start < cap["end"]]
        assert [s.words[s.hi] for s in local] == text.split()
        assert local[-1].end <= cap["end"]
        expected = cap["start"] if i == missing else i * frames / 30 + .12
        assert local[0].start == pytest.approx(expected)


def test_invalid_or_stale_alignment_is_estimated_but_not_counted():
    text = "Bună ziua"
    caps = [dict(start=3, end=4, text=text)]
    for words in (_words("Bună seara", [3, 3.5, 4]), _words(text, [.1, .2, .4]),
                  _words(text, [3, 3.4, 3.4])):
        out, used = c.segments(caps, "highlight", timed={text: words})
        assert used == 0
        assert [s.words[s.hi] for s in out] == text.split()
        assert out[0].start == 3
    # Valid speech entirely beyond the end card must not be pulled forward.
    out, _ = c.segments(caps, "highlight", timed={text: _words(text, [3.7, 3.8, 4])}, body_end=3.5)
    assert not out


def test_unique_manual_caption_preserves_delayed_voice_timing():
    text = "Fresh coffee"
    words = _words(text, [.3, .7, 1.2])
    out, used = c.segments([dict(start=.1, end=2, text=text)], "highlight",
                           timed={text: words, (text, 0): words}, language="en")
    assert used == 1
    assert [s.start for s in out] == [.3, .7]


@pytest.mark.parametrize("name", ["Micro 3.", "micro 3.", "„Micro 3.”"])
def test_numbered_place_keeps_one_card_and_two_spoken_times_across_a_pause(name):
    text = "Mă duc în " + name
    words = _words(text, [.1, .3, .6, .9, 1.8, 2.1])
    words[-2].end = 1.35
    out, used = c.segments([dict(text=text, start=0, end=2.2)], "highlight",
                           timed={text: words}, language="ro-RO")
    assert used == 1
    assert out[-2].words == out[-1].words == name.split()
    assert [s.hi for s in out[-2:]] == [0, 1]
    assert out[-2].end == 1.35
    assert out[-1].start == 1.8


def test_rapid_function_words_share_the_light_but_retain_individual_times():
    text = "Vă invit la o masă."
    times = [.2, .33, .57, .67, .85, 1.25]
    caps = [dict(text=text, start=0, end=1.3)]
    timed = {text: _words(text, times)}
    ro, _ = c.segments(caps, "highlight", timed=timed, language="ro_RO")
    assert [s.start for s in ro] == times[:-1]
    assert [s.words[s.hi] for s in ro] == text.split()
    assert [s.hi_group for s in ro] == [(0, 1), (0, 1), (2, 3), (2, 3), ()]
    for style, language in (("highlight", "en"), ("oneword", "ro")):
        other, _ = c.segments(caps, style, timed=timed, language=language)
        assert not any(s.hi_group for s in other)
    timed[text][0].end = .24
    ro, _ = c.segments(caps, "highlight", timed=timed, language="ro")
    assert not ro[0].hi_group


def test_hand_exclusion_moves_only_overlapping_captions():
    positions = []

    def position(w, h, seg, style, *, aspect, avoid, report):
        x, y, moved = c.place(w, h, 300, 75, aspect=aspect, position="bottom", avoid=avoid)
        positions.append((y, moved))

    caps = [dict(start=i, end=i+1, text="Bună!") for i in range(3)]
    hands = (0, 1110, 1080, 1350)
    with patch.object(c, "render", side_effect=position):
        c.plan(caps, {"style": "box"}, 1080, 1920, aspect="9:16", body_end=3, headline=False,
               avoid_windows=[(1, 2, [hands]), (.5, .5, [hands])])
    assert [moved for y, moved in positions] == [False, True, False]
    assert positions[0] == positions[2]
    assert positions[1][0] + 75 <= hands[1] < positions[0][0]


def test_ffconcat_quantizes_absolute_boundaries_without_accumulating_drift(tmp_path):
    path = tmp_path / "captions.txt"
    segs = [c.Segment(i/100, (i+1)/100, ["a"]) for i in range(500)]
    segs.append(c.Segment(5.2, 5.3, ["b"]))
    c.write_overlay_list(segs, ["a.png"]*500 + ["b.png"], "off.png", 5.5, str(path), fps=30)
    lines = path.read_text().splitlines()
    durations = [round(30 * float(line.split()[1])) for line in lines if line.startswith("duration ")]
    assert durations == [1]*150 + [6, 3, 6]
    assert lines.count("option framerate 30") == len(durations) + 1


def test_unique_manual_crop_does_not_repeat_elapsed_words():
    text = "Here we go"
    words = [c.Word("Here", .15, .42), c.Word("we", .55, .65), c.Word("go", .75, .95)]
    out, used = c.segments([dict(start=.48, end=1.5, text=text)], "highlight",
                           timed={text: words, (text, 0): words}, language="en")
    assert used == 1
    assert [(s.words[s.hi], s.start) for s in out] == [("we", .55), ("go", .75)]
