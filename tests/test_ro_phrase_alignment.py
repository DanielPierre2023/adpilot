"""Reproduce pause and stop patterns with synthetic 20 ms peak levels."""

from adpilot.twin.timing import align


def test_faint_breath_does_not_trigger_the_next_phrase():
    for burst in ([350] * 3, [300, 0, 350], [350] * 4):
        levels = [5000] * 42 + [0] * 3 + burst + [0] * 3 + [5000] * 42
        first, second = align("Bine. Stați.", levels, language="ro-RO")
        assert first.end == .84
        assert second.start == (48 + len(burst)) / 50
        assert align("Bine. Stați.", levels, language="en")[1].start == .90


def test_preserve_clear_attacks_soft_syllables_and_utterance_edges():
    for middle in ([0] * 3 + [5000] * 3 + [0] * 3,
                   [0] * 3 + [350] * 5 + [0] * 3,
                   [0] * 8 + [350] * 3,
                   [0] * 2 + [350] * 3 + [0] * 2):
        levels = [350] * 3 + [5000] * 42 + middle + [5000] * 42 + [350] * 3
        words = align("Bine. Stați.", levels, language="ro")
        assert words == align("Bine. Stați.", levels)
        assert words[0].start == 0
        assert words[-1].end == len(levels) / 50


def test_number_follows_a_long_vowel_and_a_clear_release():
    for gap in (7, 8, 9, 10):
        levels = [5000] * 32 + [0] * gap + [5000] * 13
        name, number = align("Aleea 3.", levels, language="ro")
        assert name.end == .64
        assert number.start == (32 + gap) / 50
        assert number.text == "3."


def test_no_extended_search_for_uncertain_or_nonfinal_release():
    for levels in ([5000] * 32 + [0] * 8 + [5000] * 7,
                   [5000] * 32 + [0] * 8 + [350] * 13,
                   [5000] * 32 + [0] * 11 + [5000] * 13):
        assert align("Aleea 3.", levels, language="ro") == align("Aleea 3.", levels)
    levels = [5000] * 32 + [0] * 8 + [5000] * 13
    for text in ("Aleea 3. Mergem?", "Aleea 30.", "Aleea 3,5"):
        assert align(text, levels, language="ro") == align(text, levels)
