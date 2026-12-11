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
    (r"\b(?:totally|completely|absolutely|100\s*%)\s+free\b|\bfree\s+(?:money|cash|iphone|gift\s+cards?)\b",
     "'free' framed as a giveaway — platforms scrutinise this"),
    (r"(?<![\w#])#\s?1(?!\d)|\bno\.\s?1(?!\d)|\bnr\.?\s?1(?!\d)|\bnumber\s+one\b",
     "unverified '#1' superlative"),
    (r"\bbest\s+in\s+the\s+world\b|\bworld'?s\s+(best|leading)\b", "unverified superlative"),
    (r"\bcheapest\b|\blowest\s+price\b", "price superlative — hard to substantiate"),
    (r"\binstant(ly)?\s+(results|cash|weight)\b", "'instant results' claim"),
]

# Meta's personal-attributes policy: ads may not assert or imply a person's
# health, finances, religion, sexuality, ethnicity, criminal record, etc.
_PERSONAL_ATTRS = re.compile(
    r"\b(?:are|r)\s+you\s+(?:still\s+)?(?:struggling|suffering|dealing|living|battling|coping)\s+with\b|"
    r"\b(?:are|r)\s+you\s+(?:in\s+debt|broke|bankrupt|overweight|obese|depressed|anxious|diabetic|"
    r"pregnant|divorced|single|gay|lesbian|christian|muslim|jewish|unemployed|disabled|an?\s+addict)\b|"
    r"\bdo\s+you\s+(?:have|suffer\s+from)\s+(?:diabetes|depression|anxiety|cancer|debt|bad\s+credit|"
    r"acne|hair\s+loss|erectile|adhd|herpes|hiv)\b|"
    r"\b(?:your|ur)\s+(?:debts?|diagnosis|disability|religion|sexual\s+orientation|ethnicity|"
    r"criminal\s+record|bad\s+credit|bankruptcy)\b", re.I)

# Likely special ad categories (must be declared on Meta/Google) and restricted verticals.
_SPECIAL_CATEGORY: list[tuple[str, str]] = [
    (r"\b(?:loan|loans|mortgage|credit\s+card|refinanc\w*|line\s+of\s+credit|bnpl|buy\s+now,?\s+pay\s+later)\b",
     "credit"),
    (r"\b(?:for\s+rent|apartments?\s+for|homes?\s+for\s+sale|real\s+estate\s+listing|rental\s+listing)\b",
     "housing"),
    (r"\b(?:we'?re\s+hiring|job\s+openings?|now\s+hiring|apply\s+for\s+this\s+job|vacanc(?:y|ies))\b",
     "employment"),
    (r"\b(?:vote|election|candidate|ballot|referendum)\b", "social issues, elections or politics"),
]
_RESTRICTED: list[tuple[str, str]] = [
    (r"\b(?:beer|wine|vodka|whisk(?:e)?y|gin|rum|liquor|cocktails?|alcohol)\b", "alcohol"),
    (r"\b(?:casino|betting|bet\s+now|poker|slots|sportsbook|jackpot|gambling)\b", "gambling"),
    (r"\b(?:crypto|bitcoin|ethereum|nft|token\s+sale|airdrop|defi)\b", "crypto"),
    (r"\b(?:prescription|rx|pharmacy|weight[\s-]?loss\s+(?:pill|drug|injection)|semaglutide|ozempic)\b",
     "pharmaceuticals / weight loss"),
    (r"\bbefore\s+(?:and|&)\s+after\b", "before-and-after imagery or claims"),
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

    if _PERSONAL_ATTRS.search(joined):
        warnings.append("asserts a personal attribute of the viewer (Meta personal-attributes policy)")
    for pat, cat in _SPECIAL_CATEGORY:
        if re.search(pat, low):
            warnings.append(f"likely special ad category ({cat}): declare it when publishing")
    for pat, cat in _RESTRICTED:
        if re.search(pat, low):
            warnings.append(f"restricted vertical ({cat}): check platform rules and targeting limits")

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

_NATIVE_MARKERS.update({
    "pl": {"się", "dla", "jest", "teraz", "darmowy", "nasz", "nasze", "twój", "codziennie", "zamów"},
    "tr": {"ve", "için", "bir", "ile", "şimdi", "ücretsiz", "daha", "bugün", "abone", "haberler"},
    "sv": {"och", "för", "med", "gratis", "nu", "vår", "dagligen", "prenumerera"},
})

_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)

# Writing system per language (BCP-47 base) for the script check.
_SCRIPT_OF_LANG = {
    "el": "greek", "ru": "cyrillic", "uk": "cyrillic", "bg": "cyrillic", "mk": "cyrillic",
    "be": "cyrillic", "kk": "cyrillic", "sr": "cyrillic|latin",
    "ar": "arabic", "fa": "arabic", "ur": "arabic", "he": "hebrew", "yi": "hebrew",
    "zh": "han", "ja": "han|kana", "ko": "hangul", "hi": "devanagari", "mr": "devanagari",
    "ne": "devanagari", "th": "thai", "ka": "georgian", "hy": "armenian",
}
_LANG_NAME = {"en": "English", "ro": "Romanian", "de": "German", "fr": "French", "es": "Spanish",
              "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish", "tr": "Turkish",
              "sv": "Swedish", "el": "Greek", "ru": "Russian"}


def _script(ch: str) -> str:
    o = ord(ch)
    if o < 0x250 or 0x1E00 <= o <= 0x1EFF:
        return "latin"
    if 0x370 <= o <= 0x3FF or 0x1F00 <= o <= 0x1FFF:
        return "greek"
    if 0x400 <= o <= 0x52F:
        return "cyrillic"
    if 0x590 <= o <= 0x5FF:
        return "hebrew"
    if 0x600 <= o <= 0x6FF or 0x750 <= o <= 0x77F or 0xFB50 <= o <= 0xFEFF:
        return "arabic"
    if 0x900 <= o <= 0x97F:
        return "devanagari"
    if 0xE00 <= o <= 0xE7F:
        return "thai"
    if 0x10A0 <= o <= 0x10FF:
        return "georgian"
    if 0x530 <= o <= 0x58F:
        return "armenian"
    if 0x3040 <= o <= 0x30FF:
        return "kana"
    if 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF:
        return "hangul"
    if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF:
        return "han"
    return "other"


def script_shares(text: str) -> dict:
    counts: dict[str, int] = {}
    for ch in text or "":
        if ch.isalpha():
            sc = _script(ch)
            counts[sc] = counts.get(sc, 0) + 1
    total = sum(counts.values()) or 1
    return {k: v / total for k, v in counts.items()}


def _words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text or "")]


def _marker_hits(words: list[str]) -> dict[str, int]:
    hits = {lang: sum(1 for w in words if w in m) for lang, m in _NATIVE_MARKERS.items()}
    hits["en"] = sum(1 for w in words if w in _EN_MARKERS)
    return hits


def check_language(text: str, lang: Optional[str]) -> Optional[str]:
    """Return a block message if ``text`` is clearly NOT in ``lang``, else None.

    1. Script: Greek, Cyrillic, Arabic, Hebrew, CJK, Hangul, Devanagari, Thai ...
       targets need at least half their letters in that script; Latin-script
       targets are blocked when most letters are in another script.
    2. Latin-script languages (English included): the copy is blocked when it
       has none of the target's marker words while another language's markers
       clearly appear (English copy on a Romanian target, French on German,
       Spanish on English)."""
    base = (lang or "en").split("-")[0].lower()
    if not text:
        return None
    words = _words(text)
    letters = sum(1 for ch in text if ch.isalpha())
    if letters < 8 or len(words) < 3:
        return None
    shares = script_shares(text)
    want = _SCRIPT_OF_LANG.get(base)
    if want:
        share = sum(shares.get(s, 0.0) for s in want.split("|"))
        if share < 0.5:
            main = max(shares, key=shares.get) if shares else "unknown"
            return f"copy is written in {main} script, not in '{base}'"
        return None
    if shares.get("latin", 0.0) < 0.5:
        main = max(shares, key=shares.get) if shares else "unknown"
        return f"copy is written in {main} script, not in '{base}'"

    hits = _marker_hits(words)
    own = hits.get(base, 0)
    others = {k: v for k, v in hits.items() if k != base}
    best_other = max(others, key=others.get) if others else None
    other_hits = others.get(best_other, 0) if best_other else 0
    other_name = _LANG_NAME.get(best_other, best_other or "another language")

    if base == "en":
        # never flag on a single cognate: another language must clearly dominate
        if best_other and other_hits >= 3 and other_hits >= 2 * max(1, own):
            return f"copy appears to be in {other_name}, not English"
        return None
    if base in _NATIVE_MARKERS:
        en = hits["en"]
        if own == 0 and en >= 2 and en >= other_hits:
            return f"copy appears to be in English, not '{base}'"
        if en >= 5 and en >= 3 * max(1, own) and en >= other_hits:
            return f"copy appears to be in English, not '{base}'"
        if own == 0 and best_other and best_other != "en" and other_hits >= 3:
            return f"copy appears to be in {other_name}, not '{base}'"
        return None
    # unknown Latin-script language: weaker heuristic — mostly English function words
    en = hits["en"]
    ratio = en / max(1, len(words))
    if en >= 4 and ratio >= 0.28:
        return f"copy appears to be in English, not '{base}'"
    return None


def _host(url: Optional[str]) -> str:
    try:
        netloc = urlparse(url).netloc.lower() if url else ""
        return netloc[4:] if netloc.startswith("www.") else netloc   # strip the prefix, not a char set
    except Exception:
        return ""


def _is_homepage(link: Optional[str], brand_url: Optional[str] = None) -> bool:
    """True if ``link`` is the site root (no real path), i.e. not a section or
    action page. A fragment or query on the root (``/#contact``,
    ``/?page=signup``) points at a specific place and is not the homepage."""
    if not link:
        return True
    try:
        p = urlparse(link if "//" in link else "https://" + link)
    except Exception:
        return True
    if p.fragment.strip() or p.query.strip():
        return False
    from ..brand.urls import is_homepage

    return is_homepage(p.geturl())


_OBJ_FAMILY = {"subscriptions": "subscriptions", "leads": "leads", "sales": "sales",
               "donations": "donations", "app_installs": "app_installs"}


def better_action_page(brand: Optional[BrandProfile], objective: Optional[str]) -> Optional[str]:
    """A mapped, non-homepage destination for this objective, if the brand map
    has one."""
    if brand is None:
        return None
    obj = (objective or "").lower()
    for t in brand.targets or []:
        if not isinstance(t, dict):
            continue
        dest = t.get("destination_url")
        if (str(t.get("objective", "")).lower() == obj and dest and not _is_homepage(dest)
                and "destination_invalid" not in (t.get("risk_flags") or [])):
            return dest
    return None


def check_destination(objective: Optional[str], link: Optional[str],
                      brand_url: Optional[str] = None, *,
                      brand: Optional[BrandProfile] = None) -> Optional[str]:
    """Return a BLOCK message for a conversion ad with no link, or one that
    points at the homepage while the brand map has a real action page for the
    objective. A homepage link with no better page known is a soft warning
    (see :func:`destination_warning`), not a block: single-page sites convert
    on the homepage."""
    obj = (objective or "").lower()
    if obj not in _CONVERSION:
        return None
    if not link:
        return f"a '{obj}' ad has no destination link"
    if _is_homepage(link, brand_url) and not getattr(brand, "homepage_is_action_page", False):
        better = better_action_page(brand, obj)
        if better:
            return f"a '{obj}' ad points at the homepage; the brand map's action page is {better}"
    return None


def destination_warning(objective: Optional[str], link: Optional[str],
                        brand: Optional[BrandProfile] = None) -> Optional[str]:
    obj = (objective or "").lower()
    if obj not in _CONVERSION or not link or not _is_homepage(link):
        return None
    if brand is not None and (getattr(brand, "homepage_is_action_page", False) or better_action_page(brand, obj)):
        return None
    return (f"a '{obj}' ad points at the homepage — link the page where people act, or mark the "
            "homepage as the action page in the brand settings")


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
    d = check_destination(objective, link, brand.url, brand=brand)
    if d:
        blocks.append(d)
    lg = check_language(text, lang)
    if lg:
        blocks.append(lg)

    issues = check_copy(brand, copy)
    dw = destination_warning(objective, link, brand)
    if dw:
        issues.append(dw)
    verdict = "block" if blocks else ("revise" if issues else "pass")
    return {"verdict": verdict, "blocks": blocks, "issues": issues}
