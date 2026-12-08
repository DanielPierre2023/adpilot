"""The AI creative director — Phase 2.

This is what makes the output agency-grade rather than form-filled. Given a brand
(optionally narrowed to one category / product) it does the thinking a creative
director + performance marketer would:

1. picks N **distinct angles** (benefit, proof, offer, curiosity, FOMO, how-to,
   seasonal) and each one's funnel role;
2. for each angle writes the ad copy AND **invents a concrete, on-brand photo
   scene** — setting, subject, mood, composition, brand colours as accents —
   then writes a model-ready image prompt for it. Text is kept OUT of the image
   (models render baked-in type badly; the headline/logo/CTA are composed on
   top afterwards).

One LLM pass per platform returns the whole campaign. With no LLM key it falls
back to the offline template writer plus a templated scene, so generation never
breaks — the live quality simply steps up when a key is present.
"""
from __future__ import annotations

from typing import Optional

from ..models import BrandProfile, Objective, Platform
from ..platforms.specs import PlatformSpec, fit, get_spec
from ..providers.base import extract_json  # noqa: F401  (kept for callers/tests)
from .copy import _ANGLES, _offline_variants, _pick_cta

# Each angle's role in the funnel — surfaced in the UI so a campaign reads as a
# considered set (awareness -> consideration -> conversion), not random variants.
FUNNEL_ROLE: dict[str, str] = {
    "benefit": "Awareness — lead with the outcome",
    "proof": "Consideration — credibility & social proof",
    "offer": "Conversion — the offer / promo",
    "curiosity": "Awareness — pattern interrupt",
    "how": "Consideration — teach how it works",
    "direct": "Conversion — direct response",
    "fomo": "Conversion — urgency / scarcity",
    "seasonal": "Awareness — timely / seasonal",
}

# A richer angle rotation than copy._ANGLES for bigger campaigns (4–6 variants).
_DIRECTOR_ANGLES = ["benefit", "proof", "offer", "curiosity", "how", "fomo"]


DIRECTOR_SYSTEM = (
    "You are an award-winning creative director and direct-response performance "
    "marketer running a campaign for a paying client. You think in CONCEPTS, not "
    "fields: for each ad you decide the strategic angle, write copy that sounds "
    "like a real brand, and art-direct a specific photograph a studio could shoot. "
    "You are concrete and grounded in the brief — never generic AI filler, never "
    "clichés (banned: cutting-edge, unlock, elevate, seamless, next level, "
    "game-changer, revolutionize, empower, synergy, best-in-class, in today's "
    "world). You keep every ad on-brand and within the platform's limits, and you "
    "keep ALL words OUT of the image prompt because the headline, logo and CTA are "
    "added on top afterwards."
)


def _director_user_prompt(
    brand: BrandProfile,
    spec: PlatformSpec,
    objective: Objective,
    n: int,
    language: str,
    category: Optional[str],
    category_brief: Optional[str],
) -> str:
    focus_line = ""
    if category:
        focus_line = (
            f"\nCAMPAIGN FOCUS: this campaign is specifically for '{category}' — "
            f"make every angle, scene and line about THIS, not the brand in general."
        )
    brief_block = ""
    if category_brief:
        brief_block = f"\nWHAT THIS SECTION'S OWN PAGE SAYS (ground the campaign in this):\n\"\"\"\n{category_brief[:2500]}\n\"\"\"\n"

    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""

    return f"""Create a {n}-ad campaign for {spec.label}.{focus_line}

BRAND: {brand.name}
TAGLINE: {brand.tagline or ''}
WHAT THEY DO: {brand.description or ''}
AUDIENCE: {brand.audience or 'infer from the brief'}
VOICE / TONE: {', '.join(brand.tone) or 'confident, specific, human'}
REAL VALUE PROPS: {' | '.join(brand.value_props) or '(use the description)'}
PRODUCTS / SECTIONS: {', '.join(brand.products) or ''}
BRAND COLOURS: primary {primary or 'n/a'}, accent {accent or 'n/a'} (use only as subtle environmental accents in scenes)
OBJECTIVE: {objective.value}
LANGUAGE: write ALL copy natively in '{language}'.{('  COPYWRITER NOTES (follow): ' + brand.notes) if brand.notes else ''}
{brief_block}
Design a campaign of {n} ads. Each ad MUST use a DIFFERENT strategic angle from:
benefit, proof, offer, curiosity, how-to, FOMO, seasonal. For each ad:
- Decide the angle and its funnel role (awareness / consideration / conversion).
- Write copy grounded in the real value props — concrete to THIS {('section' if category else 'brand')}, one idea per ad, the customer's outcome first.
- Art-direct ONE photograph: the scene (setting, subject, action), the mood, the composition, the lighting. On-brand and realistic — something a commercial shoot would produce. Brand colours only as subtle accents.
- Then write 'image_prompt': a single vivid paragraph a photo model can render, describing that scene in detail. Photorealistic, high-end commercial photography, generous negative space for text overlay. ABSOLUTELY NO text, words, letters, logos or watermarks in the image.

Hard limits: headline <= {spec.copy.headline or 60} chars, primary_text <= {spec.copy.primary_text or 200}, description <= {spec.copy.description or 90}.
Allowed CTAs only: {', '.join(spec.ctas)}.

Return ONLY JSON:
{{"concepts":[{{"angle":"benefit","funnel_role":"awareness","headline":"","primary_text":"","description":"","cta":"","scene":"one-line art-direction summary","image_prompt":"the full photo prompt, no text in image","hashtags":["#x","#y"]}}]}}"""


def _scene_for(brand: BrandProfile, angle: str, headline: str, category: Optional[str]) -> str:
    """Offline fallback: a concrete-ish scene line per angle (no LLM)."""
    subject = category or (brand.products[0] if brand.products else brand.name)
    moods = {
        "benefit": "aspirational, bright, the outcome in use",
        "proof": "authentic, documentary, real people / real detail",
        "offer": "clean product-hero on a simple set",
        "curiosity": "an intriguing, slightly unexpected composition",
        "how": "a clear step / process shown simply",
        "fomo": "lively, in-the-moment, a scene you'd want to be in",
        "seasonal": "seasonal setting, warm natural light",
        "direct": "confident hero shot, strong focal point",
    }
    return f"{subject}: {moods.get(angle, moods['direct'])}"


def _fallback_image_prompt(brand: BrandProfile, scene: str, tone: str) -> str:
    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""
    return (
        f"Professional, photorealistic advertising photograph for {brand.name}. "
        f"Scene: {scene}. "
        f"High-end commercial photography, natural lighting, clean composition with "
        f"generous negative space, shallow depth of field. "
        f"Brand colours {primary} and {accent} present as subtle environmental accents. "
        f"Mood: {tone}. Absolutely no text, words, letters, logos or watermarks in the image."
    )


def _offline_concepts(
    brand: BrandProfile,
    spec: PlatformSpec,
    objective: Objective,
    n: int,
    language: str,
    category: Optional[str],
) -> list[dict]:
    rows = _offline_variants(brand, n)
    tone = ", ".join(brand.tone[:4]) if brand.tone else "premium, trustworthy, modern"
    concepts: list[dict] = []
    for i, r in enumerate(rows):
        angle = r.get("angle") or _DIRECTOR_ANGLES[i % len(_DIRECTOR_ANGLES)]
        scene = _scene_for(brand, angle, r.get("headline", ""), category)
        concepts.append({
            "angle": angle,
            "funnel_role": FUNNEL_ROLE.get(angle, ""),
            "headline": r.get("headline", ""),
            "primary_text": r.get("primary_text", ""),
            "description": r.get("description", ""),
            "cta": None,  # filled by the caller's _pick_cta
            "scene": scene,
            "image_prompt": _fallback_image_prompt(brand, scene, tone),
            "hashtags": [],
        })
    return concepts


def direct_campaign(
    brand: BrandProfile,
    platform: Platform,
    objective: Objective,
    n: int = 4,
    language: str = "en",
    *,
    category: Optional[str] = None,
    category_brief: Optional[str] = None,
    router=None,
) -> list[dict]:
    """Return N campaign concepts for one platform. Each concept is a dict with:
    angle, funnel_role, headline, primary_text, description, cta, scene,
    image_prompt, hashtags, and 'source' ('llm'|'offline'). Never raises — on any
    LLM problem it returns the offline campaign."""
    spec = get_spec(platform)
    default_cta = _pick_cta(objective, spec, brand)

    concepts: list[dict] = []
    source = "offline"
    provider = None
    if router is not None:
        try:
            user = _director_user_prompt(brand, spec, objective, n, language, category, category_brief)
            data = router.chat_json(DIRECTOR_SYSTEM, user, max_tokens=2600)
            raw = data.get("concepts", data) if isinstance(data, dict) else data
            if isinstance(raw, list) and raw:
                concepts = [c for c in raw if isinstance(c, dict)][:n]
                source = "llm"
                provider = getattr(router, "name", None)
        except Exception:
            concepts = []

    if not concepts:
        concepts = _offline_concepts(brand, spec, objective, n, language, category)
        source = "offline"

    # Normalise: trim to spec limits, keep CTA allowed, fill scene/prompt gaps.
    tone = ", ".join(brand.tone[:4]) if brand.tone else "premium, trustworthy, modern"
    out: list[dict] = []
    for i, c in enumerate(concepts):
        angle = (c.get("angle") or _DIRECTOR_ANGLES[i % len(_DIRECTOR_ANGLES)]).strip().lower()
        headline = fit(c.get("headline", ""), spec.copy.headline or 60) or brand.name
        primary = fit(c.get("primary_text", ""), spec.copy.primary_text or 200) or (brand.tagline or brand.name)
        desc = fit(c.get("description", ""), spec.copy.description or 90) or None
        cta = c.get("cta") or default_cta
        if spec.ctas != ["Automated"] and cta not in spec.ctas:
            cta = default_cta
        scene = (c.get("scene") or _scene_for(brand, angle, headline, category)).strip()
        image_prompt = (c.get("image_prompt") or "").strip() or _fallback_image_prompt(brand, scene, tone)
        hashtags = [str(h).strip() for h in (c.get("hashtags") or []) if str(h).strip()][:8]
        out.append({
            "angle": angle,
            "funnel_role": c.get("funnel_role") or FUNNEL_ROLE.get(angle, ""),
            "headline": headline,
            "primary_text": primary,
            "description": desc,
            "cta": cta,
            "scene": scene,
            "image_prompt": image_prompt,
            "hashtags": hashtags,
            "variant": chr(ord("A") + i),
            "source": source,
            "llm_provider": provider,
        })
    return out
