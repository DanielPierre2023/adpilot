"""Optional visible "AI-generated" label on published captions (per brand, default off).

Why it is optional: EU AI Act Art. 50(2) obliges AdPilot, the provider, to mark
generated content in a machine-readable way. That is always done (shield/provenance.py
embeds IPTC XMP in pictures and videos, API/MCP responses and exports carry a
provenance record, and the networks' own AI flags are set where they exist). A
VISIBLE disclosure is the deployer's duty under Art. 50(4): the customer who publishes
must disclose deep fakes (realistic people, places or events that did not happen) and
AI text published to inform the public on matters of public interest, unless a person
reviewed it and takes editorial responsibility. Whether a given ad needs it is the
customer's call, so the label is a per-brand switch (``BrandProfile.ai_label``, off by
default) and the caption is never changed while it is off.

When it is on, the label is appended to every caption AdPilot queues for that brand
(the publish sheet, Publish all and the API's ``schedule_post``), once, on its own
line. ``ai_label_text`` replaces the default wording (for the ad language, or a
house style); otherwise the default for the brand's first language is used, in
English when that language has no default here.
"""
from __future__ import annotations

import re
from typing import Optional

MAX_TEXT = 60

DEFAULT_TEXT = {
    "en": "AI-generated",
    "ro": "Generat cu AI",
    "el": "Δημιουργήθηκε με τεχνητή νοημοσύνη",
    "fr": "Généré par IA",
    "de": "KI-generiert",
}

_CTRL = re.compile(r"[\x00-\x1f\x7f  ]")


def clean_text(text: Optional[str]) -> str:
    """A custom label as stored: one line, no control characters, at most 60 chars."""
    s = _CTRL.sub(" ", str(text or "")).strip()
    return re.sub(r"\s{2,}", " ", s)[:MAX_TEXT]


def enabled(brand) -> bool:
    return bool(getattr(brand, "ai_label", False))


def text_for(brand) -> str:
    custom = clean_text(getattr(brand, "ai_label_text", None))
    if custom:
        return custom
    langs = list(getattr(brand, "languages", None) or [])
    lang = (str(langs[0]).lower()[:2] if langs else "en")
    return DEFAULT_TEXT.get(lang, DEFAULT_TEXT["en"])


def apply(caption: Optional[str], brand) -> str:
    """``caption`` with the brand's label appended on its own line when the brand has
    switched it on; unchanged otherwise, and never added twice."""
    cap = str(caption or "")
    if brand is None or not enabled(brand):
        return cap
    label = text_for(brand)
    if not label:
        return cap
    body = cap.rstrip()
    if body.endswith(label):
        return cap
    return f"{body}\n\n{label}" if body else label
