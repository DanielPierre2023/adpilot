from adpilot.models import CreativeFormat, Platform
from adpilot.platforms.specs import PLATFORM_SPECS, fit, get_spec


def test_every_platform_has_sizes_and_ctas():
    for platform, spec in PLATFORM_SPECS.items():
        assert spec.sizes, f"{platform} has no sizes"
        assert spec.ctas, f"{platform} has no CTAs"
        for (w, h) in spec.sizes.values():
            assert w > 0 and h > 0


def test_size_falls_back_to_preferred():
    spec = get_spec(Platform.tiktok)
    # tiktok has no landscape size -> falls back, never raises
    w, h = spec.size(CreativeFormat.landscape)
    assert w > 0 and h > 0


def test_fit_trims_on_word_boundary():
    assert fit("hello world this is long", 11) == "hello world"
    assert fit("nochangehere", 100) == "nochangehere"
    assert fit("", 10) == ""
    assert len(fit("a b c d e f g h i j k", 5)) <= 5
