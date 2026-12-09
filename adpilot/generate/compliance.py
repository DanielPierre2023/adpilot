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


# --------------------------------------------------------------------------- #
# The gate (Phase 4) — a hard pass/revise/block before a creative ships.
#
# Two failures are AUTOMATIC BLOCKS, because they are the exact things that made
# the last batch unacceptable:
#   * a conversion ad (subscribe / donate / buy / lead) whose button points at the
#     HOMEPAGE instead of the real action page;
#   * copy written in the WRONG LANGUAGE (English on a Romanian paper).
# Everything else (banned claims, buzzwords, length) is a non-blocking "revise".
# --------------------------------------------------------------------------- #
from urllib.parse import urlparse  # noqa: E402

_CONVERSION = {"subscriptions", "donations", "sales", "leads", "app_installs"}

# English function/marker words — a strong signal the copy is in English.
_EN_MARKERS = {
    "the", "and", "your", "you", "our", "for", "with", "free", "subscribe", "now",
    "read", "news", "get", "more", "join", "today", "best", "new", "to", "of", "is",
    "we", "are", "sign", "up", "donate", "support", "learn", "discover",
}
# Native markers for the languages AdPilot most often sees — presence of these
# confirms the copy really is in that language (so we don't false-positive).
# Native markers chosen to be DISTINCTIVE — words with diacritics or that are not
# also English words — so an English sentence doesn't accidentally look native.
_NATIVE_MARKERS: dict[str, set] = {
    "ro": {"și", "în", "pentru", "abonează", "aboneaza", "gratuit", "știri", "ziar",
           "nostru", "tău", "acum", "citește", "fiecare", "ziua"},
    "de": {"und", "die", "der", "das", "für", "mit", "jetzt", "kostenlos",
           "ihr", "abonnieren", "unsere", "täglich"},
    "es": {"el", "los", "para", "gratis", "ahora", "noticias",
           "suscríbete", "más", "nuestro", "diario"},
    "fr": {"et", "le", "les", "pour", "avec", "gratuit", "maintenant",
           "abonnez", "votre", "notre", "quotidien"},
    "it": {"il", "per", "gratis", "ora", "notizie", "abbonati",
           "tuo", "più", "nostro", "quotidiano"},
    "pt": {"os", "para", "grátis", "agora", "notícias",
           "assine", "seu", "nosso", "diário"},
    "nl": {"het", "voor", "gratis", "nieuws", "abonneer",
           "uw", "onze", "dagelijks"},
}

_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def _words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text or "")]


def check_language(text: str, lang: Optional[str]) -> Optional[str]:
    """Return a block message if `text` is clearly NOT in `lang`, else None.

    Conservative: only fires when the target language is non-English and the copy
    reads as English with no native-language markers at all."""
    base = (lang or "en").split("-")[0].lower()
    if base == "en" or not text:
        return None
    words = _words(text)
    if len(words) < 3:
        return None
    native = _NATIVE_MARKERS.get(base)
    native_hits = sum(1 for w in words if native and w in native)
    en_hits = sum(1 for w in words if w in _EN_MARKERS)
    if native is not None:
        # we know this language's markers: English if none appear, or if English
        # markers clearly dominate the few native ones (one stray cognate).
        if native_hits == 0 and en_hits >= 2:
            return f"copy appears to be in English, not '{base}'"
        if en_hits >= 5 and en_hits >= 3 * max(1, native_hits):
            return f"copy appears to be in English, not '{base}'"
        return None
    # unknown language: weaker heuristic — mostly English function words
    ratio = en_hits / max(1, len(words))
    if en_hits >= 4 and ratio >= 0.28:
        return f"copy appears to be in English, not '{base}'"
    return None


def _host(url: Optional[str]) -> str:
    try:
        netloc = urlparse(url).netloc.lower() if url else ""
        return netloc[4:] if netloc.startswith("www.") else netloc   # strip the prefix, not a char set
    except Exception:
        return ""


def _is_homepage(link: Optional[str], brand_url: Optional[str]) -> bool:
    """True if `link` is the site root (no real path), i.e. not a section/action page."""
    if not link:
        return True
    try:
        p = urlparse(link if "//" in link else "https://" + link)
        if p.path.strip("/") in ("", "index.html", "home"):
            return True
    except Exception:
        return True
    return False


def check_destination(objective: Optional[str], link: Optional[str],
                      brand_url: Optional[str] = None) -> Optional[str]:
    """Return a block message if a conversion objective points at the homepage
    (or has no link at all), else None."""
    obj = (objective or "").lower()
    if obj not in _CONVERSION:
        return None
    if not link:
        return f"a '{obj}' ad has no destination link"
    if _is_homepage(link, brand_url):
        return f"a '{obj}' ad points at the homepage, not its action page"
    return None


def gate(
    brand: BrandProfile,
    copy: AdCopy,
    *,
    objective: Optional[str] = None,
    link: Optional[str] = None,
    language: Optional[str] = None,
) -> dict:
    """Pass / revise / block one creative BEFORE it ships.

    Returns {"verdict": "pass"|"revise"|"block", "blocks": [...], "issues": [...]}.
    A block means a wrong destination or the wrong language — the creative must
    not go out. 'revise' collects the softer claim/voice/length warnings."""
    lang = language or copy.language
    text = " ".join(filter(None, [copy.headline, copy.primary_text, copy.description,
                                   *(str(v) for v in (copy.extra.get("overlay_lines") or {}).values())]))
    blocks: list[str] = []
    d = check_destination(objective, link, brand.url)
    if d:
        blocks.append(d)
    lg = check_language(text, lang)
    if lg:
        blocks.append(lg)

    issues = check_copy(brand, copy)
    verdict = "block" if blocks else ("revise" if issues else "pass")
    return {"verdict": verdict, "blocks": blocks, "issues": issues}
