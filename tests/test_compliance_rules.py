"""Compliance gate: script-aware language check, claim rules, policy hints."""
from __future__ import annotations

from adpilot.generate.compliance import check_copy, check_language
from adpilot.models import AdCopy, BrandProfile, Platform


def _brand():
    return BrandProfile(slug="b", name="Brand", url="https://brand.example", languages=["en"])


def _copy(headline, primary="", lang="en"):
    return AdCopy(platform=Platform.meta, headline=headline, primary_text=primary,
                  cta="Learn more", language=lang)


def _issues(headline, primary=""):
    return check_copy(_brand(), _copy(headline, primary))


# ---- language -------------------------------------------------------------

def test_greek_target_rejects_latin_copy():
    assert check_language("Subscribe to our daily news today", "el")
    assert check_language("Εγγραφείτε στα καθημερινά νέα μας σήμερα", "el") is None


def test_latin_target_rejects_other_script():
    msg = check_language("Подпишитесь на наши ежедневные новости", "de")
    assert msg and "cyrillic" in msg
    assert check_language("Εγγραφείτε στα καθημερινά νέα μας σήμερα", "en")


def test_cjk_and_arabic_targets():
    assert check_language("每天阅读我们的本地新闻，立即订阅", "zh") is None
    assert check_language("Read our local news every single day", "ja")
    assert check_language("اشترك في نشرتنا الإخبارية اليومية الآن", "ar") is None


def test_english_target_rejects_french_copy():
    msg = check_language("Découvrez nos nouvelles offres pour vous et votre famille avec nous", "en")
    assert msg and "French" in msg


def test_english_target_tolerates_a_cognate():
    assert check_language("Subscribe for free today", "en") is None
    assert check_language("Fresh pasta and pesto, made daily in our kitchen", "en") is None


def test_german_target_rejects_french_copy():
    assert check_language("Découvrez nos offres pour vous et votre famille dans la ville", "de")


def test_polish_marker_set():
    assert check_language("Zamów teraz nasz darmowy katalog dla domu, to jest proste", "pl") is None
    assert check_language("Order now and get our free catalogue for your home", "pl")


# ---- claims ---------------------------------------------------------------

def test_hash_one_rule_does_not_fire_on_plain_digit_one():
    assert not any("#1" in i for i in _issues("Buy 1 get 1 half price", "Pack of 1 litre"))
    assert not any("#1" in i for i in _issues("Version 2.1 is here"))


def test_hash_one_rule_fires_on_claims():
    assert any("#1" in i for i in _issues("The #1 coffee in town"))
    assert any("#1" in i for i in _issues("Voted No. 1 bakery"))
    assert any("#1" in i for i in _issues("The number one choice"))
    assert not any("#1" in i for i in _issues("Room #12 is ready"))


def test_free_only_flags_giveaway_framing():
    assert not any("free" in i for i in _issues("Free delivery over 50 EUR"))
    assert any("free" in i for i in _issues("Get it totally free"))
    assert any("free" in i for i in _issues("Claim your free money now"))


def test_personal_attributes_flagged():
    assert any("personal attribute" in i for i in _issues("Are you struggling with debt?"))
    assert any("personal attribute" in i for i in _issues("Do you have diabetes?"))
    assert not any("personal attribute" in i for i in _issues("People with diabetes trust our app"))


def test_special_category_and_restricted_hints():
    iss = _issues("Low-rate loans for your next project")
    assert any("special ad category (credit)" in i for i in iss)
    iss = _issues("Craft beer tasting every Friday")
    assert any("restricted vertical (alcohol)" in i for i in iss)
    assert not any("restricted" in i or "special ad" in i for i in _issues("Fresh bread daily"))
