"""ADDIS AI Skill Library v1. Pure functions. Supply one brand's records per call."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime, timezone

VERSION = "1.0.0"
_PLACEHOLDERS = {
    "tbd", "todo", "tbc", "pending", "none", "null", "unknown", "na", "nil",
    "placeholder", "test", "example", "unverified", "notavailable", "nosource",
    "decompletat", "necunoscut", "inasteptare", "folgt", "offen", "avenir",
}


def usable_reference(value: str) -> bool:
    folded = unicodedata.normalize("NFKD", value).casefold()
    key = "".join(c for c in folded if c.isalnum())
    return len(key) >= 3 and key not in _PLACEHOLDERS and not re.fullmatch(r"x+|0+", key)


def product_key(name: str) -> str:
    """An exact name within the current brand and revision, never a global lookup."""
    return hashlib.sha256(name.encode()).hexdigest() if name else ""


def select_claims(records, product="", market="", *, today=None):
    """Match explicit scope only. A source reference is an attestation, not proof."""
    today = today or datetime.now(timezone.utc).date()
    selected = []
    for c in records:
        if not usable_reference(c.get("evidence", "")):
            continue
        if c.get("product", "") != product or c.get("market") and c["market"] != market:
            continue
        try:
            if c.get("valid_until") and date.fromisoformat(c["valid_until"]) < today:
                continue
        except (ValueError, TypeError):
            continue
        selected.append(c)
    return selected


def current_draft(draft, memory):
    """Recheck the original snapshot at assisted handoff, even on the same day."""
    saved = draft["evidence"]
    inputs = draft["inputs"]
    product = inputs.get("product", "")
    return (
        saved.get("library") == VERSION
        and saved.get("product_key") == product_key(product)
        and memory["version"] == saved["memory_version"]
        and saved["approved_claims"] == select_claims(
            memory["approved_claims"], product, inputs.get("market", "")
        )
    )


AUDIENCE = (
    "Audience. Without a draft, rank segments by situation, trigger, objection, language and "
    "budget using SITE FACTS, PROFILE and memory. With copy or a script, label this a simulation. "
    "Read in order as a newcomer, a sceptic and a price-sensitive buyer. For each quote the first "
    "point of confusion, the benefit recalled and one specific edit. Use timestamps only if supplied. "
    "Flag missing proof. Never predict conversion rates. End with a controlled A/B test and its metric."
)

COMPETITORS = (
    "Compare the RADAR scan, SITE FACTS and named competitors in memory. Attribute each observed "
    "offer, price or hook to its source. Report launches or changes only with two dated observations "
    "of the same product, currency and market. Separate inference from fact. If no scan exists, "
    "explain how to run Competitor radar. Identify an underserved audience and propose one original "
    "positioning test supported by the brand's evidence. Never copy creative or invent figures."
)
