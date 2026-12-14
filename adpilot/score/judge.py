"""Hook strength and offer clarity.

With an LLM: one structured call (``JudgeReply``, validated) that also proposes a
shorter headline and primary text. Without one, or when the reply fails validation, a
deterministic heuristic scores the same two things so a score is always returned.
"""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from ..llm_tasks import ask_json, fence

CTA_VERBS = re.compile(
    r"\b(shop|buy|order|get|try|start|book|join|subscribe|sign up|download|install|learn more|discover|"
    r"see|claim|reserve|apply|donate|register|contact|call|visit|read|watch|explore|"
    r"cumpără|comandă|abonează|descoperă|află|kaufen|bestellen|jetzt|entdecken|achetez|découvrir|"
    r"commander|réservez|αγόρασε|δες|ανακάλυψε|compra|scopri|descubre)\b", re.I)
_OFFER = re.compile(r"(\d+\s*%|[€$£]\s?\d|\d\s?(€|eur|lei|ron|zł|kč|ft|kr)\b|\bfree (trial|shipping|delivery)\b|"
                    r"\b(save|discount|off|sale|bundle|deal|trial|bonus|gratis|reducere|rabatt|remise|"
                    r"έκπτωση|sconto|descuento)\b)", re.I)
_POWER = re.compile(r"\b(new|now|today|finally|secret|why|how|stop|never|save|free|proven|only|"
                    r"nou|acum|neu|jetzt|nouveau|maintenant|νέο|τώρα)\b", re.I)


class JudgeReply(BaseModel):
    model_config = ConfigDict(extra="ignore")
    hook: int = Field(ge=0, le=10)
    offer: int = Field(ge=0, le=10)
    hook_note: str = Field("", max_length=300)
    offer_note: str = Field("", max_length=300)
    shorter_headline: str = Field("", max_length=120)
    shorter_primary: str = Field("", max_length=300)


SCHEMA = {
    "type": "object",
    "properties": {
        "hook": {"type": "integer"}, "offer": {"type": "integer"},
        "hook_note": {"type": "string"}, "offer_note": {"type": "string"},
        "shorter_headline": {"type": "string"}, "shorter_primary": {"type": "string"},
    },
    "required": ["hook", "offer", "hook_note", "offer_note", "shorter_headline", "shorter_primary"],
    "additionalProperties": False,
}

def system_for(language: str = "en") -> str:
    from ..specialists import council

    return council(
        "critic", "copy", "social", "linguist", language=language,
        task=("Review paid-social ad copy as the strictest performance-creative reviewer. Score:\n"
              "- hook (0-10): does the first line stop the scroll with something specific, concrete and relevant "
              "(a number, a sharp benefit, tension, a question the audience has)? Generic or brand-first openers "
              "score low; a line any brand in the category could run scores at most 6.\n"
              "- offer (0-10): after reading, does the viewer know exactly what they get, the price/saving or terms "
              "if any, and what to do next?\n"
              "Also write a shorter headline (max 6 words) and a shorter primary text (max 125 characters) in the "
              "SAME language as the ad, keeping every factual claim and any disclaimer unchanged. "
              'Reply with JSON: {"hook","offer","hook_note","offer_note","shorter_headline","shorter_primary"}.'))


SYSTEM = system_for()


def heuristic(headline: str, primary: str, cta: str, brand_name: str = "") -> dict:
    head, body = (headline or "").strip(), (primary or "").strip()
    words = head.split()
    hook = 5
    if re.search(r"\d", head):
        hook += 2
    if "?" in head or re.match(r"^(you|your)\b", head, re.I):
        hook += 1
    if words and len(words) <= 8:
        hook += 1
    if len(words) > 12:
        hook -= 2
    if _POWER.search(head):
        hook += 1
    if brand_name and head.lower().startswith(brand_name.lower()):
        hook -= 2
    if not head:
        hook = 1
    offer = 3
    if _OFFER.search(head + " " + body):
        offer += 4
    if CTA_VERBS.search(cta or "") or CTA_VERBS.search(body):
        offer += 2
    if body and len(body) <= 125:
        offer += 1
    return {"hook": max(0, min(10, hook)), "offer": max(0, min(10, offer)), "source": "heuristic",
            "hook_note": "", "offer_note": "", "shorter_headline": "", "shorter_primary": ""}


def judge(headline: str, primary: str, cta: str, *, language: str = "en", brand_name: str = "",
          router=None) -> dict:
    if router is not None:
        user = ("Ad to review (language: %s):\n" % (language or "en")) + fence(
            "AD_COPY", f"Headline: {headline}\nPrimary text: {primary}\nCTA: {cta}", 1500)
        reply: Optional[JudgeReply] = ask_json(router, system_for(language), user, JudgeReply, max_tokens=700,
                                               schema=SCHEMA)
        if reply is not None:
            return {**reply.model_dump(), "source": "llm"}
    return heuristic(headline, primary, cta, brand_name)


def shorten(text: str, max_chars: int) -> str:
    """Cut ``text`` to ``max_chars`` at a sentence, clause or word boundary (no ellipsis)."""
    t = re.sub(r"\s+", " ", text or "").strip()
    if len(t) <= max_chars:
        return t
    cut = t[:max_chars + 1]
    for sep in (". ", "! ", "? ", "; ", " — ", " - ", ", "):
        i = cut.rfind(sep)
        if i >= max_chars * 0.5:
            return cut[:i + (1 if sep.strip() in ".!?" else 0)].strip()
    i = cut.rfind(" ")
    return (cut[:i] if i > 0 else t[:max_chars]).rstrip(",;:—- ")
