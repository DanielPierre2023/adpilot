"""adpilot/company.py: the single source of the operator's identity on public pages."""
from __future__ import annotations

import pytest

from adpilot import company


def test_owner_provided_facts_are_exact():
    assert company.NAME == "ADD Individual Solutions Ltd"
    assert company.REGISTRATION_NO == "HE 439793"
    assert company.VAT_NO == "CY10439793M"
    assert company.EMAIL == "contact@add-individual-solutions.com"
    assert company.DATA_HOSTING["region"] == "eu-west-1"


def test_registered_office_is_the_owner_provided_address():
    # provided and confirmed by the owner (2026-12-12)
    assert company.REGISTERED_OFFICE == "Sunset Valley, 7081 Pyla, Cyprus"
    assert company.registered_office("en") == "Sunset Valley, 7081 Pyla, Cyprus"
    assert company.public_facts()["registered_office"] == company.REGISTERED_OFFICE
    assert company.office_parts() == {"streetAddress": "Sunset Valley", "postalCode": "7081",
                                      "addressLocality": "Pyla"}


def test_registered_office_falls_back_when_unset(monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", None)
    assert company.registered_office("en") == "to be published"
    assert company.registered_office("de") == "wird veröffentlicht"


def test_registered_office_renders_when_set(monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "1 Example Street, 1000 Nicosia, Cyprus")
    lines = dict(company.legal_notice_lines("fr"))
    assert lines["Siège social"] == "1 Example Street, 1000 Nicosia, Cyprus"


@pytest.mark.parametrize("lang", company.LOCALES)
def test_legal_notice_lines_per_locale(lang):
    lines = company.legal_notice_lines(lang)
    values = [v for _, v in lines]
    assert values[0] == company.NAME
    assert company.REGISTRATION_NO in values and company.VAT_NO in values and company.EMAIL in values
    assert all(v for v in values)
    # every locale has every label and both withdrawal labels
    assert set(company.LABELS[lang]) == set(company.LABELS["en"])
    assert company.WITHDRAW_LABEL[lang] and company.CONFIRM_WITHDRAWAL_LABEL[lang]
    assert company.LEGAL_FORM[lang]


def test_unknown_locale_falls_back_to_english():
    assert company.legal_notice_lines("xx") == company.legal_notice_lines("en")


def test_withdrawal_labels_match_the_official_journal_wording():
    # Directive (EU) 2023/2673 Art. 1(3) (new CRD Art. 11a), per language version
    assert company.WITHDRAW_LABEL["en"].lower() == "withdraw from contract here"
    assert company.WITHDRAW_LABEL["de"] == "Vertrag widerrufen"
    assert company.WITHDRAW_LABEL["fr"].lower() == "renoncer au contrat ici"
    assert company.WITHDRAW_LABEL["ro"].lower() == "retrageți-vă din contract aici"
    assert company.WITHDRAW_LABEL["el"] == "Πατήστε εδώ για υπαναχώρηση"
