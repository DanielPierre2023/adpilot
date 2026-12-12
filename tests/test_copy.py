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


# --------------------------------------------------------------------------- #
# Thin brands: one value prop, or none (offline writer)
# --------------------------------------------------------------------------- #
import re as _re  # noqa: E402

import pytest  # noqa: E402


def _n(s):
    return _re.sub(r"\W+", " ", (s or "").lower()).strip()


def _one_prop_brand():
    return BrandProfile(
        slug="verdana", name="Verdana", url="https://verdana.example",
        value_props=["Acidity below 0.2%"], tagline="Acidity below 0.2%",
        products=["Extra virgin olive oil", "Olive soap"], audience="home cooks",
        site_intel={"currency": "EUR",
                    "featured_products": [{"name": "Koroneiki 500 ml", "price": 12.5},
                                          {"name": "Gift box", "price": 40}],
                    "offers": ["Free shipping over €50"], "guarantees": ["30-day returns"],
                    "rating": {"value": 4.8, "count": 212}},
    )


def _assert_varied(rows, brand_name):
    heads = [_n(r["headline"]) for r in rows]
    bodies = [_n(r["primary_text"]) for r in rows]
    assert len(set(heads)) == len(heads), heads                     # no headline twice
    assert len(set(bodies)) == len(bodies), bodies                  # no body twice
    assert len({r["angle"] for r in rows}) == len(rows)             # every angle once
    nn = _n(brand_name)
    for r in rows:
        h, b = _n(r["headline"]), _n(r["primary_text"])
        assert h and b, r
        assert len(_re.findall(rf"\b{_re.escape(nn)}\b", h)) <= 1, r  # never "Zeta: Zeta"
        rest = f" {b} ".replace(f" {nn} ", " ").strip()
        assert rest and f" {rest} " not in f" {h} ", r                 # body says more than headline + name
        assert not (b + " ").startswith(h + " "), r


@pytest.mark.parametrize("lang", ["en", "ro", "el", "fr", "de"])
def test_one_prop_brand_uses_its_other_facts_for_varied_copy(lang):
    """Regression: a brand with a single value prop got the same headline on every angle
    and '<brand> — <prop>' bodies. The offline writer now uses the brand's products and
    prices, offers, rating, guarantees and audience, worded in the reader's language."""
    from adpilot.generate.copy import _offline_variants

    rows = _offline_variants(_one_prop_brand(), 6, lang)
    _assert_varied(rows, "Verdana")
    text = " ".join(r["headline"] + " " + r["primary_text"] for r in rows)
    price = {"en": "€12.50"}.get(lang, "12,50 €")
    rating = "4.8/5" if lang == "en" else "4,8/5"
    used = [f for f in (price, rating, "Free shipping over €50", "30-day returns", "home cooks", "Gift box") if f in text]
    assert len(used) >= 5, (used, text)                     # the brand's other facts carry the set
    assert price in text and rating in text, text           # localised price and rating
    assert not any(_n(r["primary_text"]) == _n("Verdana — Acidity below 0.2%") for r in rows)


@pytest.mark.parametrize("lang,word", [("en", "Choose"), ("ro", "Alegeți"), ("el", "Επιλέξτε"),
                                       ("fr", "Choisissez"), ("de", "Wählen Sie")])
def test_zero_prop_brand_gets_distinct_lines_in_its_language(lang, word):
    """A brand with nothing but a name used to produce 'Zeta' / 'Zeta — Zeta' six times."""
    from adpilot.generate.copy import _offline_variants

    b = BrandProfile(slug="zeta", name="Zeta", url="https://zeta.example")
    rows = _offline_variants(b, 6, lang)
    _assert_varied(rows, "Zeta")
    assert any(word in r["headline"] for r in rows), rows
    assert not any(_n(r["primary_text"]) in ("zeta", "zeta zeta", "zeta zeta zeta") for r in rows)


@pytest.mark.parametrize("lang", ["en", "fr", "de"])
def test_one_prop_brand_without_site_facts_still_varies(lang):
    from adpilot.generate.copy import _offline_variants

    b = BrandProfile(slug="zeta", name="Zeta", url="https://zeta.example", value_props=["Handmade leather bags"])
    rows = _offline_variants(b, 6, lang)
    _assert_varied(rows, "Zeta")
    assert sum("Handmade leather bags" in (r["headline"] + r["primary_text"]) for r in rows) >= 3


def test_offline_copy_follows_the_requested_language_end_to_end():
    b = BrandProfile(slug="zeta", name="Zeta", url="https://zeta.example")
    for lang, word in (("de", "Sie"), ("fr", "Zeta")):
        copies = generate_copy_for_platform(b, Platform.meta, Objective.traffic, n_variants=4, language=lang)
        assert len({c.headline for c in copies}) == 4
        assert all(c.extra["source"] == "offline" for c in copies)
    de = generate_copy_for_platform(b, Platform.meta, Objective.traffic, n_variants=4, language="de")
    assert any("Sie" in (c.headline + c.primary_text) for c in de)


def test_offline_price_format():
    from adpilot.generate.copy import _price

    assert _price(12.5, "EUR", "en") == "€12.50" and _price(40, "EUR", "de") == "40 €"
    assert _price(9.99, "RON", "ro") == "9,99 RON" and _price(None, "EUR", "en") == "" and _price(0, "EUR", "en") == ""
