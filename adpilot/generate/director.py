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
    "You are a top 0.1% creative director and direct-response performance marketer "
    "running a campaign for a paying client. You think in CONCEPTS, not fields: for "
    "each ad you pick a distinct strategic angle and its funnel role (hook, consider "
    "or convert), choose the creative FORMAT that angle deserves, write copy that "
    "sounds like a real native speaker of the brief's language, decide the exact "
    "short words to burn onto the image, and art-direct a specific photograph a "
    "studio could shoot. You are concrete and grounded in the brief — never generic "
    "AI filler, never clichés (banned: cutting-edge, unlock, elevate, seamless, next "
    "level, game-changer, revolutionize, empower, synergy, best-in-class, in today's "
    "world). You keep every ad on-brand, true to the destination's objective, and "
    "within the platform's limits, and you keep ALL words OUT of the image prompt "
    "because the headline, logo and CTA are composited on top afterwards."
)

# Creative formats the director may choose per concept.
_FORMATS = ["single_image", "carousel", "short_video", "story", "screenshot"]
# Funnel roles, in ladder order.
_ROLES = ["hook", "consider", "convert"]
_ROLE_FOR_ANGLE = {
    "benefit": "hook", "curiosity": "hook", "seasonal": "hook",
    "proof": "consider", "how": "consider",
    "offer": "convert", "direct": "convert", "fomo": "convert",
}


def _director_user_prompt(
    brand: BrandProfile,
    spec: PlatformSpec,
    objective: Objective,
    n: int,
    language: str,
    category: Optional[str],
    category_brief: Optional[str],
    target: Optional[dict] = None,
) -> str:
    focus_line = ""
    target_block = ""
    if target:
        voice = target.get("voice") or {}
        vadj = ", ".join(voice.get("adjectives", []) or []) if isinstance(voice, dict) else ""
        proof = " | ".join(target.get("proof_points", []) or [])
        focus_line = (
            f"\nCAMPAIGN TARGET: '{target.get('label', category or 'the brand')}' — "
            f"make every angle, scene and line about THIS target, not the brand in general."
        )
        target_block = f"""
TARGET PURPOSE: {target.get('purpose', '')}
TARGET OBJECTIVE: {target.get('objective', objective.value)}  (write the campaign to drive this)
DESTINATION (the ad's button goes here): {target.get('destination_url', '')}
BUTTON / CTA: {target.get('cta', '')}
THIS SECTION'S VOICE: {vadj or 'match the brand voice'}{(' — do: ' + voice.get('do')) if isinstance(voice, dict) and voice.get('do') else ''}{(' — avoid: ' + voice.get('dont')) if isinstance(voice, dict) and voice.get('dont') else ''}
PROOF POINTS (use, do not invent): {proof or '(none captured — stay truthful)'}
"""
    elif category:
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

    obj_val = (target.get("objective") if target else None) or objective.value
    unit = "target" if target else ("section" if category else "brand")

    return f"""Create a {n}-ad campaign for {spec.label}.{focus_line}
{target_block}
BRAND: {brand.name}
TAGLINE: {brand.tagline or ''}
WHAT THEY DO: {brand.description or ''}
AUDIENCE: {(target or {}).get('audience') or brand.audience or 'infer from the brief'}
VOICE / TONE: {', '.join(brand.tone) or 'confident, specific, human'}
REAL VALUE PROPS: {' | '.join(brand.value_props) or '(use the description)'}
PRODUCTS / SECTIONS: {', '.join(brand.products) or ''}
BRAND COLOURS: primary {primary or 'n/a'}, accent {accent or 'n/a'} (use only as subtle environmental accents in scenes)
OBJECTIVE: {obj_val}
LANGUAGE: write ALL copy — including the words burned onto the image — natively in '{language}'. Never leave English in a non-English campaign.{('  COPYWRITER NOTES (follow): ' + brand.notes) if brand.notes else ''}
{brief_block}
Design a campaign of {n} ads that ladders across the funnel. Each ad MUST use a DIFFERENT strategic angle from: benefit, proof, offer, curiosity, how-to, FOMO, seasonal. Across the set include at least one hook, one consider and one convert. For each ad:
- Decide the angle and its funnel_role (one of: hook, consider, convert).
- Choose the creative 'format' for this angle: single_image, carousel, short_video, story, or screenshot (a real product/section screenshot framed as the creative). Pick what the angle deserves — not the same for every ad.
- Write copy grounded in the real value props — concrete to THIS {unit}, one idea per ad, the customer's outcome first.
- Write 'overlay_lines': the exact short words to burn onto the image — {{"kicker": "2-3 words", "headline": "the hook, glanceable", "subhead": "one supporting line"}} — in '{language}'.
- Art-direct ONE photograph and write 'image_prompt': a single vivid paragraph a photo model can render — photorealistic, high-end commercial photography, generous negative space for text overlay. ABSOLUTELY NO text, words, letters, logos or watermarks in the image.

Hard limits: headline <= {spec.copy.headline or 60} chars, primary_text <= {spec.copy.primary_text or 200}, description <= {spec.copy.description or 90}.
Allowed CTAs only: {', '.join(spec.ctas)}.

Return ONLY JSON:
{{"concepts":[{{"angle":"benefit","funnel_role":"hook","format":"single_image","headline":"","primary_text":"","description":"","cta":"","overlay_lines":{{"kicker":"","headline":"","subhead":""}},"scene":"one-line art-direction summary","image_prompt":"the full photo prompt, no text in image","hashtags":["#x","#y"]}}]}}"""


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
        # rotate formats a little so an offline set isn't monotonous
        fmt = ["single_image", "single_image", "carousel", "short_video", "story", "single_image"][i % 6]
        concepts.append({
            "angle": angle,
            "funnel_role": _ROLE_FOR_ANGLE.get(angle, "hook"),
            "format": fmt,
            "headline": r.get("headline", ""),
            "primary_text": r.get("primary_text", ""),
            "description": r.get("description", ""),
            "cta": None,  # filled by the caller's _pick_cta
            "overlay_lines": {},
            "scene": scene,
            "image_prompt": _fallback_image_prompt(brand, scene, tone),
            "hashtags": [],
        })
    return concepts


_ANGLE_ALIASES = {"how-to": "how", "howto": "how", "how_to": "how", "urgency": "fomo"}


def _norm_angle(value, i: int) -> str:
    """Clamp a model-supplied angle to the known set (it is shown in the UI and used
    as a lookup key); anything else becomes the rotation's angle for this slot."""
    a = str(value or "").strip().lower()
    a = _ANGLE_ALIASES.get(a, a)
    return a if a in FUNNEL_ROLE else _DIRECTOR_ANGLES[i % len(_DIRECTOR_ANGLES)]


def _norm_role(value: str, angle: str) -> str:
    """Normalise a funnel role to one of hook | consider | convert."""
    v = (value or "").strip().lower()
    for r in _ROLES:
        if r in v:
            return r
    # map older 'awareness/consideration/conversion' words
    if "aware" in v:
        return "hook"
    if "consider" in v:
        return "consider"
    if "conver" in v:
        return "convert"
    return _ROLE_FOR_ANGLE.get(angle, "hook")


def _norm_format(value: str) -> str:
    v = (value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"image": "single_image", "photo": "single_image", "static": "single_image",
               "video": "short_video", "reel": "short_video", "stories": "story"}
    v = aliases.get(v, v)
    return v if v in _FORMATS else "single_image"


def _overlay_from(c: dict, headline: str, primary: str, brand: BrandProfile) -> dict:
    ov = c.get("overlay_lines") if isinstance(c.get("overlay_lines"), dict) else {}
    kicker = str(ov.get("kicker", "")).strip() or (brand.name if len(brand.name) <= 18 else "")
    oheadline = str(ov.get("headline", "")).strip() or headline
    subhead = str(ov.get("subhead", "")).strip() or fit(primary, 60)
    return {"kicker": kicker[:24], "headline": fit(oheadline, 48), "subhead": fit(subhead, 64)}


def direct_campaign(
    brand: BrandProfile,
    platform: Platform,
    objective: Objective,
    n: int = 4,
    language: str = "en",
    *,
    category: Optional[str] = None,
    category_brief: Optional[str] = None,
    target: Optional[dict] = None,
    router=None,
) -> list[dict]:
    """Return N campaign concepts for one platform. Each concept is a dict with:
    angle, funnel_role (hook|consider|convert), format, headline, primary_text,
    description, cta, overlay_lines, scene, image_prompt, hashtags, and 'source'
    ('llm'|'offline'). Never raises — on any LLM problem it returns the offline
    campaign. When `target` (a brand-map row) is given, the whole campaign is
    written for that target's objective, voice, proof and destination."""
    spec = get_spec(platform)
    # a target carries its own CTA/objective; honour them
    if target and target.get("objective"):
        try:
            objective = Objective(target["objective"])
        except Exception:
            pass
    default_cta = (target or {}).get("cta") or _pick_cta(objective, spec, brand)

    concepts: list[dict] = []
    source = "offline"
    provider = None
    if router is not None:
        try:
            user = _director_user_prompt(brand, spec, objective, n, language, category, category_brief, target)
            data = router.chat_json(DIRECTOR_SYSTEM, user, max_tokens=3000)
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
        angle = _norm_angle(c.get("angle"), i)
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
            "funnel_role": _norm_role(c.get("funnel_role", ""), angle),
            "format": _norm_format(c.get("format", "")),
            "headline": headline,
            "primary_text": primary,
            "description": desc,
            "cta": cta,
            "overlay_lines": _overlay_from(c, headline, primary, brand),
            "scene": scene,
            "image_prompt": image_prompt,
            "hashtags": hashtags,
            "variant": chr(ord("A") + i),
            "source": source,
            "llm_provider": provider,
        })
    return out
