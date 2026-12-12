"""The operator of AdPilot: one source for every public statement of who we are.

Every public page (footer, legal notice, terms, privacy, checkout text, emails) reads
the company facts from here, so they cannot drift apart. The values were provided by
the owner; never edit them from memory or from another document.

Legal bases for what a page must show (see ARCHITECTURE.md, "Public site & EU
compliance"): e-Commerce Directive 2000/31/EC Art. 5(1) (name, geographic address,
e-mail, trade register and number, VAT number) and the Cyprus Companies Law Cap. 113
s. 103(1A) (name, registration number, private/public status, registered office).

``REGISTERED_OFFICE`` is ``None`` until the owner provides the address. While it is
``None`` the pages show the localized "to be published" text in that one place
(:func:`registered_office`) and nothing else is invented. To publish the address, set
it here as one string, e.g. ``"Street 1, 1234 Nicosia, Cyprus"`` (the format the
Registrar of Companies holds), and run the tests.
"""
from __future__ import annotations

from typing import Optional

NAME = "ADD Individual Solutions Ltd"
REGISTRATION_NO = "HE 439793"
VAT_NO = "CY10439793M"
EMAIL = "contact@add-individual-solutions.com"
COUNTRY = "CY"                      # ISO 3166-1: Republic of Cyprus
# Registered office (street, postcode, city). Not yet provided by the owner in the
# brief this site is built from: keep None until the owner confirms it in writing,
# never a guess. The pages then show the localized "to be published" text for this
# line only.
REGISTERED_OFFICE: Optional[str] = None
# Where customer data is hosted (the Convex deployment region).
DATA_HOSTING = {"provider": "Convex", "region": "eu-west-1", "location": "Ireland (EU)"}

LOCALES = ("en", "ro", "el", "fr", "de")

# Legal form, as registered (Cap. 113: a private company limited by shares).
LEGAL_FORM = {
    "en": "Private company limited by shares, registered in the Republic of Cyprus (Registrar of Companies)",
    "ro": "Societate privată cu răspundere limitată prin acțiuni, înregistrată în Republica Cipru (Registrul Societăților)",
    "el": "Ιδιωτική εταιρεία περιορισμένης ευθύνης με μετοχές, εγγεγραμμένη στην Κυπριακή Δημοκρατία (Έφορος Εταιρειών)",
    "fr": "Société privée à responsabilité limitée par actions, immatriculée en République de Chypre (Registre des sociétés)",
    "de": "Private Kapitalgesellschaft mit beschränkter Haftung, eingetragen in der Republik Zypern (Handelsregister)",
}

LABELS = {
    "en": {"reg": "Registration no.", "vat": "VAT no.", "office": "Registered office", "email": "Email",
           "office_pending": "to be published"},
    "ro": {"reg": "Nr. de înregistrare", "vat": "Cod de TVA", "office": "Sediul social", "email": "E-mail",
           "office_pending": "va fi publicat"},
    "el": {"reg": "Αριθμός εγγραφής", "vat": "Αριθμός ΦΠΑ", "office": "Εγγεγραμμένο γραφείο",
           "email": "Ηλεκτρονικό ταχυδρομείο", "office_pending": "θα δημοσιευθεί"},
    "fr": {"reg": "Numéro d'immatriculation", "vat": "Numéro de TVA", "office": "Siège social", "email": "E-mail",
           "office_pending": "à publier"},
    "de": {"reg": "Registernummer", "vat": "USt-IdNr.", "office": "Eingetragener Sitz", "email": "E-Mail",
           "office_pending": "wird veröffentlicht"},
}

# The withdrawal function (Consumer Rights Directive 2011/83/EU Art. 11a, inserted by
# Directive (EU) 2023/2673). Labels are the wording of the Official Journal text in
# each language (EUR-Lex CELEX 32023L2673, Art. 1(3), read 2026-12-12): the function
# is labelled "withdraw from contract here" and the confirmation button "confirm
# withdrawal" (or an unambiguous equivalent).
WITHDRAW_LABEL = {
    "en": "Withdraw from contract here",
    "ro": "Retrageți-vă din contract aici",
    "el": "Πατήστε εδώ για υπαναχώρηση",
    "fr": "Renoncer au contrat ici",
    "de": "Vertrag widerrufen",
}
CONFIRM_WITHDRAWAL_LABEL = {
    "en": "Confirm withdrawal",
    "ro": "Confirmați retragerea",
    "el": "Επιβεβαίωση υπαναχώρησης",
    "fr": "Confirmer la rétractation",
    "de": "Widerruf bestätigen",
}


def _lang(lang: str) -> str:
    return lang if lang in LOCALES else "en"


def registered_office(lang: str = "en") -> str:
    """The registered office, or the localized "to be published" text while it is unset."""
    return REGISTERED_OFFICE or LABELS[_lang(lang)]["office_pending"]


def office_parts() -> dict:
    """The registered office split for schema.org ``PostalAddress``: ``streetAddress``,
    ``postalCode`` and ``addressLocality`` when the address is written as
    ``"Street 1, 1234 City, Cyprus"`` (the format above). Empty while it is unset;
    a part that cannot be recognised stays in ``streetAddress``, nothing is guessed."""
    import re

    if not REGISTERED_OFFICE:
        return {}
    parts = [p.strip() for p in REGISTERED_OFFICE.split(",") if p.strip()]
    if parts and parts[-1].lower() in ("cyprus", "republic of cyprus"):
        parts = parts[:-1]
    out: dict = {}
    for i in range(len(parts) - 1, 0, -1):
        m = re.match(r"^(\d{4})\s+(\S.*)$", parts[i])
        if m:
            out = {"postalCode": m.group(1), "addressLocality": m.group(2)}
            parts = parts[:i] + parts[i + 1:]
            break
    if parts:
        out = {"streetAddress": ", ".join(parts), **out}
    return out


def legal_notice_lines(lang: str = "en") -> list[tuple[str, str]]:
    """The provider-identification lines for ``lang`` as ``(label, value)`` pairs, in
    display order. The first pair has an empty label (the company name). Plain text:
    the caller escapes them."""
    lang = _lang(lang)
    lb = LABELS[lang]
    return [
        ("", NAME),
        ("", LEGAL_FORM[lang]),
        (lb["reg"], REGISTRATION_NO),
        (lb["vat"], VAT_NO),
        (lb["office"], registered_office(lang)),
        (lb["email"], EMAIL),
    ]


def public_facts() -> dict:
    """The facts as JSON (for GET /plans and other public endpoints)."""
    return {"name": NAME, "registration_no": REGISTRATION_NO, "vat_no": VAT_NO, "email": EMAIL,
            "country": COUNTRY, "registered_office": REGISTERED_OFFICE}
