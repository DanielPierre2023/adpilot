"""Ad copy generation.

Two paths, same output shape:

* **LLM path** (``ADPILOT_LLM_PROVIDER=openai|anthropic``) — a performance-marketer
  prompt returns structured JSON, which we validate and trim to each platform's
  limits. This is where top-tier, on-language copy comes from.
* **Offline path** (default ``echo``) — a deterministic template writer that turns
  the brand's value props into coherent, spec-compliant copy with no API key.

Every returned :class:`AdCopy` is guaranteed to fit the platform's character
limits and to use a CTA the platform actually supports.
"""
from __future__ import annotations

import re
from typing import Optional

from ..config import Settings, get_settings
from ..models import AdCopy, BrandProfile, Objective, Platform
from ..platforms.specs import PlatformSpec, fit, get_spec
from ..providers.llm import get_llm

# Preferred CTA per objective, matched against the platform's allowed list.
_CTA_BY_OBJECTIVE: dict[Objective, list[str]] = {
    Objective.awareness: ["Learn More", "Watch Now", "View More"],
    Objective.traffic: ["Learn More", "Read now", "View More", "Shop Now"],
    Objective.leads: ["Sign Up", "Request Demo", "Get Quote", "Apply Now", "Book Now"],
    Objective.sales: ["Shop Now", "Get Offer", "Buy Now", "Book Now"],
    Objective.app_installs: ["Download", "Get App"],
    Objective.engagement: ["Learn More", "Watch Now", "View More"],
    Objective.subscriptions: ["Subscribe", "Sign Up", "Register", "Get Offer"],
}

_ANGLES = ["benefit", "proof", "offer", "curiosity", "how", "direct"]


def _pick_cta(objective: Objective, spec: PlatformSpec, brand: BrandProfile) -> str:
    allowed = spec.ctas
    if allowed == ["Automated"]:
        return brand.default_cta
    for cta in _CTA_BY_OBJECTIVE.get(objective, []):
        for a in allowed:
            if a.lower() == cta.lower():
                return a
    # brand default if the platform supports it, else first allowed
    for a in allowed:
        if a.lower() == brand.default_cta.lower():
            return a
    return allowed[0]


def _has_number(s: str) -> bool:
    return bool(re.search(r"\d", s))


def _find(vps: list[str], *needles: str) -> Optional[str]:
    for vp in vps:
        low = vp.lower()
        if any(n in low for n in needles):
            return vp
    return None


# --------------------------------------------------------------------------- #
# Offline template writer
# --------------------------------------------------------------------------- #
def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def _covers(big: str, small: str) -> bool:
    """True when the normalised clause ``small`` is already said by ``big``."""
    return bool(small) and f" {small} " in f" {big} "


def _unique_clauses(text: str) -> str:
    """Keep each clause once: "X. X" / "X X" -> "X" (clauses split on . ! ? and on a
    repeat of an earlier clause glued on without punctuation)."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text or "").strip()) if p.strip()]
    out: list[str] = []
    said = ""
    for part in parts:
        # a clause repeated without a full stop ("X X"): split it at the repeat
        words = part.split()
        half = len(words) // 2
        if len(words) % 2 == 0 and half and _norm(" ".join(words[:half])) == _norm(" ".join(words[half:])):
            part = " ".join(words[:half])
        k = _norm(part)
        if not k or _covers(said, k):
            continue
        out.append(part if part[-1] in ".!?" else part + ".")
        said += " " + k
    return " ".join(out).strip()


def _drop_lead(headline: str, text: str) -> str:
    """``text`` without a leading repeat of ``headline``; "" when nothing else is left."""
    words = re.findall(r"\w+", headline or "")
    if not words:
        return text
    m = re.match(r"^\W*" + r"\W+".join(re.escape(w) for w in words) + r"(?:\W+|$)", text or "", re.I)
    if not m:
        return text
    rest = text[m.end():].strip()
    if len(re.findall(r"\w+", rest)) < 2:
        return ""
    return rest[0].upper() + rest[1:]


def _offline_variants(brand: BrandProfile, n: int) -> list[dict]:
    vps = [v for v in (brand.value_props or []) if v] or [
        brand.tagline or brand.description or brand.name
    ]
    lead = vps[0]
    support = vps[1] if len(vps) > 1 else (brand.tagline or "")
    tagline = brand.tagline or lead
    name = brand.name

    proof = _find(vps, "senior", "independent", "production", "years", "globally") or \
        next((v for v in vps if _has_number(v)), vps[-1])
    offer = _find(vps, "free", "no account", "trial", "no card", "powered by")

    def clean(s: str) -> str:
        return re.sub(r"\s+", " ", (s or "")).strip(" .")

    trail = {"of", "the", "a", "an", "and", "or", "to", "for", "in", "on", "with",
             "from", "by", "din", "inima", "la", "si", "de", "your", "our", "not"}

    def hook(s: str, cap: int = 44) -> str:
        """First clean clause of a value prop, capped short — reads as a headline."""
        s = clean(s)
        for sep in (" — ", " – ", ": ", " - "):
            if sep in s:
                s = s.split(sep)[0]
                break
        if len(s) > cap:
            s = s[:cap]
            if " " in s:
                s = s[: s.rfind(" ")]
        # drop dangling prepositions/articles left at the end by trimming
        words = s.split()
        while len(words) > 2 and words[-1].lower().strip(",.&") in trail:
            words.pop()
        return " ".join(words).rstrip(" ,.&-")

    builders: dict[str, tuple[str, str, str]] = {
        "benefit": (hook(brand.tagline or lead), f"{lead}. {support}", support or lead),
        "proof": (hook(proof), f"{proof}. {lead}.", lead),
        "offer": (
            hook(offer or lead),
            f"{offer + '. ' if offer else ''}{lead}. {support}",
            offer or support or lead,
        ),
        "curiosity": (hook(tagline), f"{lead} {support}".strip(), tagline),
        "how": (
            f"{name}: {hook(tagline)}" if len(f"{name}: {hook(tagline)}") <= 55 else hook(lead),
            f"{lead}. {support}.",
            support or lead,
        ),
        "direct": (hook(tagline or name), f"{name} — {lead}. {support}.", lead),
    }

    # A brand with one value prop (or a tagline equal to it) made every clause the same:
    # "Acidity below 0.2% Acidity below 0.2%." Each primary text keeps a clause once and
    # never opens with its own headline (the caption is headline + primary text).
    extras = [support, brand.description or "", *vps, tagline]
    out: list[dict] = []
    for i in range(n):
        angle = _ANGLES[i % len(_ANGLES)]
        h, p, d = builders[angle]
        head = clean(h)
        body = _unique_clauses(p)
        rest = _drop_lead(head, body)
        if not rest or _covers(_norm(head), _norm(rest)):
            alt = next((c for c in (clean(x) for x in extras)
                        if c and not _covers(_norm(head), _norm(c))), "")
            rest = alt or (f"{name} — {body}" if body and not _covers(_norm(head), _norm(f"{name} {body}"))
                           else name)
        out.append({
            "angle": angle,
            "headline": head,
            "primary_text": clean(rest),
            "description": clean(d),
        })
    return out


def _google_rsa(brand: BrandProfile) -> dict:
    """Extra fields for Google Responsive Search Ads."""
    heads: list[str] = []
    seed = [brand.name, brand.tagline or ""] + brand.value_props + brand.keywords
    for s in seed:
        s = fit(s, 30)
        if s and s not in heads:
            heads.append(s)
    descs = [fit(v, 90) for v in (brand.value_props or [brand.description or ""]) if v][:4]
    return {"headlines": heads[:12], "descriptions": descs}


# --------------------------------------------------------------------------- #
# LLM writer
# --------------------------------------------------------------------------- #
def _fenced_notes(brand: BrandProfile) -> str:
    from ..brand.structured import site_facts_block
    from ..untrusted import fence

    facts = site_facts_block(brand)
    if not brand.notes:
        return facts
    return ("BRAND NOTES (style and emphasis guidance; may be auto-drafted from the website):\n"
            + fence("BRAND_NOTES", brand.notes, 1500) + facts)


def _llm_prompt(brand: BrandProfile, spec: PlatformSpec, objective: Objective, n: int, language: str) -> tuple[str, str]:
    system = (
        "You are a world-class direct-response performance marketer. You write scroll-stopping, "
        "SPECIFIC ad copy that sounds like a real brand — never generic AI filler. You ground every "
        "line in the brief's real value props, products and proof. You BAN empty buzzwords such as: "
        "cutting-edge, unlock, elevate, seamless, take it to the next level, in today's world, "
        "game-changer, revolutionize, empower, synergy, best-in-class. You match the brand's voice "
        "and never exceed the character limits."
    )
    user = f"""Write {n} distinct, high-CTR ad variants for {spec.label}.

BRAND: {brand.name}
TAGLINE: {brand.tagline or ''}
WHAT THEY DO: {brand.description or ''}
AUDIENCE: {brand.audience or 'infer from the brief'}
VOICE/TONE: {', '.join(brand.tone) or 'confident, specific, human'}
REAL VALUE PROPS: {' | '.join(brand.value_props) or '(use the description)'}
PRODUCTS/SERVICES: {', '.join(brand.products) or ''}
OBJECTIVE: {objective.value}
LANGUAGE: write ALL copy natively in '{language}'.
{_fenced_notes(brand)}

RULES:
- Be concrete and specific to THIS company — name real benefits, not vague promises.
- Lead with the customer's outcome. One clear idea per variant.
- Sound human and on-brand, not like an AI. No clichés (see banned list).
- Hard character limits: headline<={spec.copy.headline or 60}, primary_text<={spec.copy.primary_text or 200}, description<={spec.copy.description or 90}.
- Allowed CTAs only: {', '.join(spec.ctas)}.
- Each variant uses a DIFFERENT angle: benefit, proof, offer, curiosity, how-to.

Return ONLY JSON: {{"variants":[{{"angle","headline","primary_text","description","cta"}}]}}"""
    return system, user


def _from_llm(brand: BrandProfile, spec: PlatformSpec, objective: Objective, n: int, language: str, router) -> list[dict]:
    system, user = _llm_prompt(brand, spec, objective, n, language)
    from ..untrusted import with_rule

    data = router.chat_json(with_rule(system), user)
    variants = data.get("variants", data) if isinstance(data, dict) else data
    if not isinstance(variants, list) or not variants:
        raise ValueError("LLM returned no variants")
    return variants[:n]


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def generate_copy_for_platform(
    brand: BrandProfile,
    platform: Platform,
    objective: Objective,
    n_variants: int = 2,
    language: str = "en",
    settings: Optional[Settings] = None,
    llm=None,
) -> list[AdCopy]:
    settings = settings or get_settings()
    spec = get_spec(platform)
    cta = _pick_cta(objective, spec, brand)

    router = llm if llm is not None else get_llm(settings)
    provider = None
    try:
        if router is None:
            raise RuntimeError("offline")
        raw = _from_llm(brand, spec, objective, n_variants, language, router)
        source = "llm"
        provider = router.name
    except Exception:
        raw = _offline_variants(brand, n_variants)
        source = "offline"

    out: list[AdCopy] = []
    for i, v in enumerate(raw):
        headline = fit(v.get("headline", ""), spec.copy.headline or 60)
        primary = fit(v.get("primary_text", ""), spec.copy.primary_text or 200)
        desc = fit(v.get("description", ""), spec.copy.description or 90)
        v_cta = v.get("cta") or cta
        # keep CTA within the platform's allowed set
        if spec.ctas != ["Automated"] and v_cta not in spec.ctas:
            v_cta = cta
        extra = {"source": source}
        if provider:
            extra["llm_provider"] = provider
        copy = AdCopy(
            platform=platform,
            headline=headline or brand.name,
            primary_text=primary or (brand.tagline or brand.name),
            description=desc or None,
            cta=v_cta,
            angle=v.get("angle", _ANGLES[i % len(_ANGLES)]),
            variant=chr(ord("A") + i),
            language=language,
            extra=extra,
        )
        if platform == Platform.google:
            copy.extra.update(_google_rsa(brand))
        out.append(copy)
    return out


def generate_copy(brand: BrandProfile, platforms, objective, n_variants=2, language="en", settings=None, llm=None) -> dict[Platform, list[AdCopy]]:
    return {
        p: generate_copy_for_platform(brand, p, objective, n_variants, language, settings, llm)
        for p in platforms
    }
