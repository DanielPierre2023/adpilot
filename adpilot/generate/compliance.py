"""Brand-voice + banned-claims check — Phase 2.

A fast, deterministic review pass over generated copy. It catches the things that
get ads rejected or make a brand look cheap: unprovable absolute claims
(guaranteed, 100%, risk-free), regulated health/finance promises, naked
superlatives (#1, best in the world), empty AI buzzwords, and over-limit text. It
does NOT rewrite — it flags, so the UI can show a badge and you decide.

`check_copy` returns a list of short human-readable warnings (empty = clean).
It needs no API key; an optional LLM voice-check can be layered on later.
"""
from __future__ import annotations

import re
from typing import Optional

from ..models import AdCopy, BrandProfile
from ..platforms.specs import get_spec

# (pattern, message). Patterns are matched case-insensitively on the full copy.
_BANNED: list[tuple[str, str]] = [
    (r"\bguarantee(d|s)?\b", "unprovable guarantee"),
    (r"\b100\s*%\b", "absolute '100%' claim"),
    (r"\brisk[\s-]?free\b", "'risk-free' claim"),
    (r"\bno\s+risk\b", "'no risk' claim"),
    (r"\bcure(s|d)?\b", "health 'cure' claim"),
    (r"\bmiracle\b", "'miracle' claim"),
    (r"\b(lose|burn)\s+(weight|fat)\b", "regulated weight-loss claim"),
    (r"\bclinically\s+proven\b", "'clinically proven' — needs evidence"),
    (r"\b(get\s+rich|double\s+your\s+money|guaranteed\s+returns)\b", "financial-returns claim"),
    (r"\bfree\b", "'free' — only if it truly is (platform scrutiny)"),
    (r"\b#?\s*1\b|\bnumber\s+one\b", "unverified '#1' superlative"),
    (r"\bbest\s+in\s+the\s+world\b|\bworld'?s\s+(best|leading)\b", "unverified superlative"),
    (r"\bcheapest\b|\blowest\s+price\b", "price superlative — hard to substantiate"),
    (r"\binstant(ly)?\s+(results|cash|weight)\b", "'instant results' claim"),
]

# empty buzzwords the brief explicitly bans — a quality (not legal) flag.
_BUZZWORDS = [
    "cutting-edge", "unlock", "elevate", "seamless", "next level", "game-changer",
    "game changer", "revolutionize", "revolutionise", "empower", "synergy",
    "best-in-class", "in today's world", "take it to the next level",
]


def _texts(copy: AdCopy) -> list[tuple[str, str]]:
    return [
        ("headline", copy.headline or ""),
        ("primary text", copy.primary_text or ""),
        ("description", copy.description or ""),
    ]


def check_copy(brand: BrandProfile, copy: AdCopy) -> list[str]:
    """Short warnings for one ad (empty list = clean)."""
    warnings: list[str] = []
    joined = " ".join(t for _, t in _texts(copy))
    low = joined.lower()

    for pat, msg in _BANNED:
        if re.search(pat, low):
            if msg not in warnings:
                warnings.append(msg)

    for bw in _BUZZWORDS:
        if bw in low:
            warnings.append(f"empty buzzword: '{bw}'")

    # character limits per the platform spec
    try:
        spec = get_spec(copy.platform)
        limits = {
            "headline": spec.copy.headline or 60,
            "primary text": spec.copy.primary_text or 200,
            "description": spec.copy.description or 90,
        }
        for field, text in _texts(copy):
            cap = limits.get(field)
            if cap and len(text) > cap:
                warnings.append(f"{field} over limit ({len(text)}/{cap})")
    except Exception:
        pass

    # light brand-voice signal: a brand that lists calm/premium tone shouldn't shout
    if brand.tone:
        tl = " ".join(brand.tone).lower()
        calm = any(w in tl for w in ("calm", "premium", "refined", "elegant", "understated", "trustworthy", "editorial"))
        shouty = joined.count("!") >= 2 or re.search(r"\b[A-Z]{5,}\b", joined)
        if calm and shouty:
            warnings.append("tone mismatch: loud copy vs. a calm/premium brand voice")

    # dedupe, keep order
    seen, out = set(), []
    for w in warnings:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def summarize(warnings: list[str]) -> Optional[str]:
    if not warnings:
        return None
    return f"{len(warnings)} to review: " + "; ".join(warnings[:3]) + ("…" if len(warnings) > 3 else "")
