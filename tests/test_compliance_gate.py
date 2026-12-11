"""The compliance gate (Phase 4): wrong destination / wrong language = block."""
from __future__ import annotations

from adpilot.generate.compliance import check_destination, check_language, gate
from adpilot.models import AdCopy, BrandProfile, Platform


def _brand():
    return BrandProfile(slug="tt", name="Transilvania Times",
                        url="https://transilvaniatimes.com", languages=["ro"])


def _copy(headline, primary, lang="ro", cta="Subscribe"):
    return AdCopy(platform=Platform.meta, headline=headline, primary_text=primary,
                  cta=cta, language=lang)


def test_blocks_english_on_romanian():
    g = gate(_brand(), _copy("Subscribe to the news today",
                             "Get the best local news for free, join now"),
             objective="subscriptions",
             link="https://transilvaniatimes.com/newsletter", language="ro")
    assert g["verdict"] == "block"
    assert any("English" in b for b in g["blocks"])


def test_passes_native_romanian():
    g = gate(_brand(), _copy("Abonează-te la buletinul nostru",
                             "Primește știri locale în fiecare zi, gratuit"),
             objective="subscriptions",
             link="https://transilvaniatimes.com/newsletter", language="ro")
    assert g["verdict"] != "block"
    assert g["blocks"] == []


def test_blocks_homepage_for_conversion():
    # the brand map has a real action page for this objective -> homepage is a block
    brand = _brand()
    brand.targets = [{"objective": "subscriptions",
                      "destination_url": "https://transilvaniatimes.com/newsletter"}]
    g = gate(brand, _copy("Abonează-te acum", "Știri locale, gratuit, în fiecare zi"),
             objective="subscriptions", link="https://transilvaniatimes.com", language="ro")
    assert g["verdict"] == "block"
    assert any("homepage" in b and "/newsletter" in b for b in g["blocks"])


def test_homepage_without_better_page_is_a_warning():
    g = gate(_brand(), _copy("Abonează-te acum", "Știri locale, gratuit, în fiecare zi"),
             objective="subscriptions", link="https://transilvaniatimes.com", language="ro")
    assert g["verdict"] == "revise"
    assert not g["blocks"]
    assert any("homepage" in i for i in g["issues"])


def test_homepage_marked_as_action_page_passes():
    brand = _brand()
    brand.homepage_is_action_page = True
    g = gate(brand, _copy("Abonează-te acum", "Știri locale, gratuit, în fiecare zi"),
             objective="subscriptions", link="https://transilvaniatimes.com", language="ro")
    assert not any("homepage" in x for x in g["blocks"] + g["issues"])


def test_fragment_or_query_on_root_is_an_action_page():
    assert check_destination("sales", "https://x.com/#order") is None
    assert check_destination("leads", "https://x.com/?form=contact") is None
    assert check_destination("sales", None) is not None


def test_awareness_homepage_is_fine():
    assert check_destination("awareness", "https://x.com") is None
    assert check_destination("traffic", "https://x.com") is None


def test_check_language_known_and_unknown():
    assert check_language("Abonnieren Sie unsere täglichen Nachrichten kostenlos", "de") is None
    assert check_language("Subscribe to our daily news for free today and read more", "de")
    # English target never flagged
    assert check_language("Subscribe for free today", "en") is None


def test_check_destination_missing_link():
    assert check_destination("sales", None) is not None
