"""Platform-policy risk of an ad's text.

Combines:

* the networks' common ad-policy traps — unprovable absolute claims, "before/after"
  framing, and asserting or implying a viewer's personal attributes (Meta's personal
  attributes policy: health, finances, religion, sexual orientation, age, ...);
* the brand's own banned words and mandatory disclaimers (Brand Memory);
* the EU regulated-claims packs for the ad's categories and market (shield/rules.py).

``assess(text, ...)`` returns ``{"score": 0..100, "issues": [...], "disclaimers": [...],
"blocked": bool, "categories": [...]}``; each issue has ``id, severity, message`` and
optionally ``fix``.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from ..shield import rules

_PENALTY = {"high": 35, "medium": 15, "low": 5}

_ATTR = (r"(depressed|depression|anxious|overweight|obese|fat|diabetic|bald(ing)?|infertile|pregnant|"
         r"gay|lesbian|bisexual|trans(gender)?|christian|muslim|jewish|hindu|catholic|atheist|"
         r"single|divorced|in debt|broke|bankrupt|unemployed|poor|low[- ]income|"
         r"over \d{2}|under \d{2}|\d{2}\+? years old|old|senior|disabled|sick|ill)")
_GENERIC = (
    ("policy.personal_attributes",
     re.compile(r"\b(are you|you're|you are|feeling)\b[^.!?]{0,25}\b" + _ATTR + r"\b", re.I),
     "high", "Asserts or implies the viewer's personal attributes (networks reject this)."),
    ("policy.personal_attributes_targeting",
     re.compile(r"\b(other|meet|for)\s+(single|christian|muslim|jewish|gay|lesbian|divorced|senior)s?\b"
                r"[^.!?]{0,20}\b(near you|in your area|like you)\b", re.I),
     "high", "Implies knowledge of the viewer's personal attributes or location."),
    ("policy.before_after",
     re.compile(r"\bbefore\s*(and|&|/|-|vs\.?)?\s*after\b|\bvorher[- /]nachher\b|\bavant[- /]apr[eè]s\b|"
                r"\b[iî]nainte [sș]i dup[aă]\b", re.I),
     "medium", "Before/after framing is restricted for health, weight-loss and cosmetic ads."),
    ("policy.absolute_claim",
     re.compile(r"\bguarantee(d|s)?\b|\b100\s*%\s*(effective|safe|natural|guaranteed)\b|\brisk[- ]?free\b|"
                r"\bmiracle\b|\binstant(ly)?\s+results?\b", re.I),
     "medium", "Unprovable absolute claim (guaranteed, risk-free, miracle)."),
    ("policy.superlative",
     re.compile(r"\b(#\s?1|number one|world'?s (best|leading)|best in the world|cheapest|lowest price)\b", re.I),
     "low", "Unverified superlative: keep proof ready or soften it."),
    ("policy.sensational",
     re.compile(r"\b(shocking|you won'?t believe|doctors hate|one weird trick)\b", re.I),
     "medium", "Sensational or clickbait phrasing (low-quality ad signal)."),
)


def _contains_word(low: str, word: str) -> bool:
    w = word.lower().strip()
    if not w:
        return False
    if re.match(r"^\w.*\w$|^\w$", w):
        return re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low) is not None
    return w in low


def assess(text: str, *, banned_words: Iterable[str] = (), disclaimers: Iterable[str] = (),
           categories: Iterable[str] = (), market: str = "", language: str = "en") -> dict:
    low = (text or "").lower()
    issues: list[dict] = []
    for iid, rx, sev, msg in _GENERIC:
        if rx.search(text or ""):
            issues.append({"id": iid, "severity": sev, "message": msg, "category": "platform"})
    hits = sorted({w for w in banned_words or () if _contains_word(low, w)})
    if hits:
        issues.append({"id": "brand.banned_words", "severity": "high", "category": "brand",
                       "message": "Uses words the brand banned: " + ", ".join(hits[:8]),
                       "fix": "remove_banned", "words": hits})
    reg = rules.check(text or "", categories=categories, market=market, language=language,
                      extra_disclaimers=disclaimers)
    issues += reg["issues"]
    score = 100
    for i in issues:
        score -= _PENALTY.get(i.get("severity"), 5)
    if reg["blocked"]:
        score = 0
    return {"score": max(0, score), "issues": issues, "disclaimers": reg["disclaimers"],
            "blocked": reg["blocked"], "categories": reg["categories"], "market": reg["market"]}


def remove_words(text: str, words: Iterable[str]) -> str:
    out = text or ""
    for w in words or ():
        w = (w or "").strip()
        if not w:
            continue
        out = re.sub(r"(?<!\w)" + re.escape(w) + r"(?!\w)", "", out, flags=re.I)
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"\s+([,.!?])", r"\1", out)).strip()


def market_disclaimers(memory, market: str) -> list[str]:
    if memory is None:
        return []
    m = rules.norm_market(market)
    return [d.text for d in memory.disclaimers if not d.markets or not m or m in d.markets]


def summary(result: dict) -> Optional[str]:
    if not result["issues"]:
        return None
    return "; ".join(i["message"] for i in result["issues"][:3])
