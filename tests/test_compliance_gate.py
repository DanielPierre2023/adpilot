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
    g = gate(_brand(), _copy("Abonează-te acum", "Știri locale, gratuit, în fiecare zi"),
             objective="subscriptions", link="https://transilvaniatimes.com", language="ro")
    assert g["verdict"] == "block"
    assert any("homepage" in b for b in g["blocks"])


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
