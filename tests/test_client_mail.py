"""Review request / reminder emails to an agency's clients (adpilot/client_mail.py):
five languages, formal register, the link only in the body."""
from __future__ import annotations

import re

import pytest

from adpilot import client_mail

URL = "https://review.agency.test/review#rv1.eyJhIjoiYSJ9.SIGNATURE_TOKEN_abc"
KW = dict(sender="Studio One", brand="Acme Shoes", items=3, hours=168, url=URL)
# RO/EL/DE/FR second-person singular markers that a formal email must not contain
INFORMAL = {
    "ro": re.compile(r"(?<!\w)(?:tu|tău|ta|îți|ți|ești|poți)(?!\w)", re.I),
    "el": re.compile(r"(?<!\w)(?:σου|εσύ|μπορείς|θέλεις)(?!\w)"),
    "de": re.compile(r"\b(?:du|dich|dir|dein\w*|kannst)\b", re.I),
    "fr": re.compile(r"\b(?:tu|toi|tes|ton)\b", re.I),
}


def test_five_languages_are_available():
    assert tuple(client_mail.LANGS) == ("en", "ro", "el", "fr", "de")


@pytest.mark.parametrize("lang", client_mail.LANGS)
@pytest.mark.parametrize("fn", [client_mail.review_request, client_mail.review_reminder])
def test_every_language_puts_the_link_in_the_body_only(lang, fn):
    subject, text = fn(lang, **KW)
    assert subject and text
    assert URL in text and text.count(URL) == 1
    assert "rv1." not in subject and "review#" not in subject and "http" not in subject
    assert "Acme Shoes" in subject and "3" in subject
    assert "Studio One" in text and "168" in text
    assert "{" not in subject and "{" not in text              # every placeholder was filled


@pytest.mark.parametrize("lang", ["ro", "el", "de", "fr"])
def test_client_emails_use_the_formal_register(lang):
    for fn in (client_mail.review_request, client_mail.review_reminder):
        subject, text = fn(lang, **KW)
        assert not INFORMAL[lang].search(subject + "\n" + text), (lang, text)
    if lang == "ro":
        assert "dumneavoastră" in client_mail.review_request("ro", **KW)[1]
    if lang == "de":
        assert "Sie" in client_mail.review_request("de", **KW)[1]


def test_languages_differ_and_unknown_tags_fall_back_to_english():
    subjects = {client_mail.review_request(lang, **KW)[0] for lang in client_mail.LANGS}
    assert len(subjects) == 5
    assert client_mail.review_request("xx", **KW) == client_mail.review_request("en", **KW)
    assert client_mail.review_request("de-AT", **KW) == client_mail.review_request("de", **KW)
    assert client_mail.review_request(None, **KW) == client_mail.review_request("en", **KW)


def test_reminder_is_a_different_message_than_the_request():
    req_s, req_t = client_mail.review_request("en", **KW)
    rem_s, rem_t = client_mail.review_reminder("en", **KW)
    assert rem_s != req_s and rem_t != req_t and rem_s.startswith("Reminder")


def test_empty_sender_and_odd_counts_are_tolerated():
    s, t = client_mail.review_request("en", sender="", brand="B", items=0, hours=0, url=URL)
    assert "Your agency" in t and "1 item" in s and "1 hour" in t
