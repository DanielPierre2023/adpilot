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


def test_offline_copy_never_repeats_a_clause_or_opens_with_its_headline():
    """Regression: a brand whose tagline equals its only value prop produced
    'Acidity below 0.2% Acidity below 0.2%.' and captions that repeated the headline."""
    import re

    from adpilot.generate.copy import _drop_lead, _offline_variants, _unique_clauses
    from adpilot.models import BrandProfile

    assert _unique_clauses("Acidity below 0.2% Acidity below 0.2%.") == "Acidity below 0.2%."
    assert _unique_clauses("A b. A b. C d") == "A b. C d."
    assert _drop_lead("Acidity below 0.2%", "Acidity below 0.2%. Single-estate, traceable") == "Single-estate, traceable"
    assert _drop_lead("Acidity below 0.2", "Acidity below 0.25 bar today") == "Acidity below 0.25 bar today"
    assert _drop_lead("Fresh", "Fresh") == ""

    def clauses(t):
        return [re.sub(r"\W+", " ", c.lower()).strip() for c in re.split(r"(?<=[.!?])\s+|\s+—\s+", t) if c.strip()]

    for vps, tag in [(["Acidity below 0.2%"], "Acidity below 0.2%"), (["Acidity below 0.2%"], ""),
                     (["Acidity below 0.2%", "Single-estate, traceable to the tree"], "Acidity below 0.2%"),
                     (["Acidity below 0.2%", "Cold-pressed within 4 hours"], "Single-estate olive oil")]:
        b = BrandProfile(slug="verdana", name="Verdana", url="https://verdana.example", value_props=vps, tagline=tag)
        for r in _offline_variants(b, 6):
            p = r["primary_text"]
            assert "Acidity below 0.2% Acidity" not in p and "0.2%. Acidity below 0.2%" not in p, p
            cs = clauses(p)
            assert len(cs) == len(set(cs)), p                          # no clause twice
            h = re.sub(r"\W+", " ", r["headline"].lower()).strip()
            assert not (re.sub(r"\W+", " ", p.lower()).strip() + " ").startswith(h + " "), (r["headline"], p)
