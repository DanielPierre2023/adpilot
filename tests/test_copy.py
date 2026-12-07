from adpilot.generate.copy import generate_copy_for_platform
from adpilot.models import BrandColor, BrandProfile, Objective, Platform
from adpilot.platforms.specs import get_spec


def _brand() -> BrandProfile:
    return BrandProfile(
        slug="demo", name="Demo Co", url="https://demo.example",
        tagline="Ship AI that works",
        description="We build production AI systems for teams.",
        audience="CTOs and founders",
        tone=["expert", "premium"],
        value_props=[
            "Production-grade AI — not prototypes",
            "Senior engineers who ship, end to end",
            "Free 30-minute strategy call",
        ],
        products=["AI development", "Consulting"],
        keywords=["ai", "llm", "consulting"],
        colors=[BrandColor(hex="#6366F1", role="primary")],
        default_cta="Book a call",
    )


def test_offline_copy_respects_limits_and_count():
    b = _brand()
    for platform in (Platform.meta, Platform.linkedin, Platform.google, Platform.tiktok):
        spec = get_spec(platform)
        copies = generate_copy_for_platform(b, platform, Objective.leads, n_variants=3, language="en")
        assert len(copies) == 3
        variants = {c.variant for c in copies}
        assert variants == {"A", "B", "C"}
        for c in copies:
            if spec.copy.headline:
                assert len(c.headline) <= spec.copy.headline
            if spec.copy.primary_text:
                assert len(c.primary_text) <= spec.copy.primary_text
            if spec.copy.description and c.description:
                assert len(c.description) <= spec.copy.description


def test_cta_is_platform_valid():
    b = _brand()
    spec = get_spec(Platform.meta)
    for c in generate_copy_for_platform(b, Platform.meta, Objective.leads, n_variants=2):
        assert c.cta in spec.ctas


def test_google_rsa_extra_fields():
    b = _brand()
    copies = generate_copy_for_platform(b, Platform.google, Objective.traffic, n_variants=1)
    extra = copies[0].extra
    assert extra.get("headlines") and extra.get("descriptions")
    assert all(len(h) <= 30 for h in extra["headlines"])
    assert all(len(d) <= 90 for d in extra["descriptions"])
