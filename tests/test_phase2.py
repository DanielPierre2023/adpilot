"""Phase 2 — creative director, compliance, and business extraction.

Offline / fixture-based so they run with no API key and no network: the director
is exercised on its offline fallback, and the business extractor on a local HTML
fixture. Live LLM quality is verified on the deployed app.
"""
from bs4 import BeautifulSoup

from adpilot.brand.extractor import _find_legal_links, _jsonld_org, _socials_from
from adpilot.generate.compliance import check_copy, summarize
from adpilot.generate.director import direct_campaign
from adpilot.models import AdCopy, BrandColor, BrandProfile, Objective, Platform


def _brand() -> BrandProfile:
    return BrandProfile(
        slug="cyprus-lifestyle", name="Cyprus Lifestyle", url="https://example.test",
        tagline="The island, in full colour",
        description="A curated guide to property, culture and life in Cyprus.",
        audience="people considering a move to Cyprus",
        tone=["calm", "editorial", "premium"],
        value_props=["Independent property guides", "A weekly letter read by thousands",
                     "Relocation help from locals", "Culture, food and places"],
        products=["Digital magazine", "Property & relocation guides", "The Saturday Letter"],
        colors=[BrandColor(hex="#0E7490", role="primary"), BrandColor(hex="#C2905A", role="accent")],
        default_cta="Subscribe",
    )


def test_director_offline_produces_distinct_concepts():
    c = direct_campaign(_brand(), Platform.meta, Objective.subscriptions, n=6,
                        category="Property & relocation guides", router=None)
    assert len(c) == 6
    assert len({x["angle"] for x in c}) >= 4            # distinct angles
    assert [x["variant"] for x in c] == list("ABCDEF")  # labelled A..F
    for x in c:
        assert x["headline"] and x["primary_text"] and x["cta"]
        assert x["scene"] and x["image_prompt"]
        assert "no text" in x["image_prompt"].lower()   # type kept OUT of the image
        assert x["funnel_role"]


def test_director_respects_platform_cta():
    # LinkedIn doesn't allow "Subscribe"; the director must pick an allowed CTA.
    c = direct_campaign(_brand(), Platform.linkedin, Objective.traffic, n=2, router=None)
    from adpilot.platforms.specs import get_spec
    allowed = get_spec(Platform.linkedin).ctas
    for x in c:
        assert x["cta"] in allowed


def test_compliance_flags_banned_claims():
    bad = AdCopy(platform=Platform.meta, headline="Guaranteed #1 results",
                 primary_text="100% risk-free — cure it instantly. Best in the world!",
                 cta="Subscribe", variant="A")
    w = check_copy(_brand(), bad)
    assert any("guarantee" in x for x in w)
    assert any("risk" in x for x in w)
    assert len(w) >= 3
    assert summarize(w) and summarize([]) is None


def test_compliance_passes_clean_copy():
    clean = AdCopy(platform=Platform.meta, headline="The island, in full colour",
                   primary_text="Property, culture and life in Cyprus — one considered read a week.",
                   cta="Subscribe", variant="B")
    assert check_copy(_brand(), clean) == []


_FIXTURE = """<!doctype html><html lang="en"><head>
<title>Acme Cyprus Ltd — Home</title><meta property="og:site_name" content="Acme Cyprus">
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"Organization","name":"Acme Cyprus",
 "legalName":"Acme Cyprus Ltd","email":"hello@acme-cyprus.com","telephone":"+357 22 123456",
 "vatID":"CY10123456X","address":{"@type":"PostalAddress","streetAddress":"12 Makarios Ave",
 "postalCode":"1065","addressLocality":"Nicosia","addressCountry":"CY"}}
</script></head><body><footer>
<a href="/privacy-policy">Privacy Policy</a><a href="/terms">Terms &amp; Conditions</a>
<a href="/cookies">Cookie Settings</a><a href="/impressum">Impressum</a><a href="/contact">Contact</a>
<a href="https://www.facebook.com/acmecyprus">Facebook</a>
<a href="https://instagram.com/acmecyprus?ref=footer">Instagram</a>
<a href="https://twitter.com/intent/tweet?url=x">Share</a>
</footer></body></html>"""


def test_business_jsonld_and_links():
    soup = BeautifulSoup(_FIXTURE, "html.parser")
    org = _jsonld_org(soup)
    assert org["legal_name"] == "Acme Cyprus Ltd"
    assert org["email"] == "hello@acme-cyprus.com"
    assert org["vat_id"] == "CY10123456X"
    assert org["address_parts"]["city"] == "Nicosia"

    links = _find_legal_links(soup, "https://acme-cyprus.com")
    for k in ("privacy", "terms", "cookies", "imprint", "contact"):
        assert k in links
    assert links["privacy"].endswith("/privacy-policy")

    socials = _socials_from(soup)
    assert socials["facebook"].endswith("/acmecyprus")
    assert "instagram" in socials
    assert "x" not in socials  # the share/intent link is skipped
