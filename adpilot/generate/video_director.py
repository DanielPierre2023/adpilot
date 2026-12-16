"""The video creative director — the high-end video track (Phase 5).

Video is a first-class output here, not a by-product of the image track. A spot is
built from the same brand map (brand, voice, the chosen section/category, its
destination and language) AND, when the user has something specific in mind, from
a short brief they give it. Everything is synthesised into one **master generation
prompt** for the video model — shot by shot — with the logo, captions and a CTA
end-card composited on top. Native language throughout.

It runs as four prompts (see the plan doc):
  1. Video brief & intake   — concept, format, and the user's own input
  2. Storyboard             — beats and shots
  3. Master generation prompt — the single highest-level prompt the model makes
  4. Video QA               — the gate (wrong language / wrong end-card = block)

``direct_video`` orchestrates them with an LLM when one is available, and a
deterministic fallback otherwise, so it never raises and always returns a usable
spec. Rendering an actual MP4 is a separate step (a text-to-video provider, or the
template renderer in ``generate.video`` as the always-available default).
"""
from __future__ import annotations

from typing import Any, Optional

from ..models import BrandProfile, Platform
from .compliance import check_destination, check_language, destination_warning

# Default aspect ratio per platform placement.
_ASPECT = {
    "meta": "9:16", "tiktok": "9:16", "google": "16:9",
    "linkedin": "1:1", "x": "1:1", "reddit": "1:1", "amazon": "1:1",
}

# ---- the prompts (systems): the council, per stage ------------------------ #
def _council(*roles, task: str, language: str = "", platform=None, story: str = "video") -> str:
    from ..specialists import council

    return council(*roles, language=language or None, task=task, story=story, platform=platform)


VIDEO_BRIEF_SYSTEM = _council(
    "brand", "strategy", "social", "film",
    task=("Decide a spot from a brand-map target and, where given, the user's own brief, which OVERRIDES "
          "your defaults. Never contradict the brand's voice or the destination's objective. The hook must "
          "work with sound off; captions are always on; the language is the target's."))
STORYBOARD_SYSTEM = _council(
    "film", "copy",
    task=("Break a spot into 3-6 beats that deliver the arc within the duration — one message per beat, a "
          "tension, a turn, a relief — the last beat the CTA end-card with the destination. Text stays on "
          "long enough to read."))
MASTER_SYSTEM = _council(
    "film", "art",
    task=("Write the single highest-level generation prompt for text-to-video models (Veo / Sora / "
          "Kling-class) that produces the footage — per shot, model-ready: one action, one camera move, one "
          "light, a real lens — then the assembly spec. The model makes CLEAN footage only: no on-screen "
          "text, no logos, no UI, no watermark; every brand element and all text is composited in post."))
VIDEO_QA_SYSTEM = _council(
    "critic", "linguist",
    task="Broadcast QC and localisation review. Wrong language or a wrong end-card destination is an automatic block.")


def oneshot_system(language: str = "en", platform=None) -> str:
    """The council for the one-call spot direction; cache-stable per language and platform."""
    return _council(
        "brand", "strategy", "social", "copy", "linguist", "art", "film", "critic",
        language=language, platform=platform,
        task=("In a SINGLE pass produce the brief, the storyboard and the master generation prompt for a "
              "short ad, from a brand-map target and the user's own brief (which overrides your defaults). "
              "The spot is a story: a hook in the first second, a tension the viewer knows, a turn the "
              "product makes, a relief, and a payoff that earns the CTA — one idea, one protagonist, one "
              "place. The hook works with sound off; captions are always on; voice-over lines are written "
              "for the ear; the language is the target's; the model makes CLEAN footage (no text, logos or "
              "UI) with all branding composited in post; the last beat is the CTA end-card with the "
              "destination."))


# One-shot system: the brief, storyboard and master prompt in a SINGLE LLM call.
# The staged prompts above stay exposed for inspection, but generation uses this
# so /video makes ONE model call (not three) and can't exceed the edge time limit.
ONESHOT_SYSTEM = oneshot_system()


def _norm_brief(user_brief: Any) -> dict:
    """Accept a dict or a free string of the user's wishes for THIS spot."""
    if not user_brief:
        return {}
    if isinstance(user_brief, str):
        return {"message": user_brief.strip()}
    if isinstance(user_brief, dict):
        return {k: v for k, v in user_brief.items() if v}
    return {}


def _target_fields(brand: BrandProfile, target: Optional[dict], objective, language):
    t = target or {}
    label = t.get("label") or brand.name
    obj = (t.get("objective") or (objective.value if hasattr(objective, "value") else objective) or "awareness")
    dest = t.get("destination_url") or brand.default_landing_url or brand.url
    cta = t.get("cta") or brand.default_cta or "Learn more"
    lang = language or (t.get("languages") or brand.languages or ["en"])[0]
    voice = t.get("voice") or {}
    proof = t.get("proof_points") or brand.value_props or []
    audience = t.get("audience") or brand.audience or ""
    return label, obj, dest, cta, lang, voice, proof, audience


# --------------------------------------------------------------------------- #
# Prompt builders (exposed so the prompts are real and inspectable)
# --------------------------------------------------------------------------- #
def video_brief_prompt(brand, target, platform, objective, language, user_brief, aspect, duration) -> str:
    label, obj, dest, cta, lang, voice, proof, audience = _target_fields(brand, target, objective, language)
    ub = _norm_brief(user_brief)
    ub_block = "\n".join(f"  {k}: {v}" for k, v in ub.items()) or "  (none — derive everything from the brand map)"
    vadj = ", ".join(voice.get("adjectives", []) or []) if isinstance(voice, dict) else ""
    return f"""Decide the spot.

BRAND: {brand.name}
TARGET: {label}  (purpose: {(target or {}).get('purpose','')})
OBJECTIVE: {obj}
DESTINATION (end-card links here): {dest}
BUTTON / CTA: {cta}
VOICE: {vadj or ', '.join(brand.tone) or 'brand voice'}
AUDIENCE: {audience}
PROOF POINTS (use, don't invent): {' | '.join(proof) or '(none)'}
LANGUAGE (captions + any VO): {lang}
PLATFORM: {platform}  ASPECT: {aspect}  DURATION: {duration}s

USER BRIEF for THIS spot (OVERRIDES defaults where given):
{ub_block}

Return ONLY JSON:
{{"concept":"one-line idea","format":{{"aspect":"{aspect}","duration_s":{duration},"platform_cut":"{platform}"}},
"arc":["hook","value","proof","cta"],"pace":"calm|punchy|cinematic","footage_plan":"generated|user_supplied|site_screenshots|mixed",
"music":"genre, tempo, where it swells","language":"{lang}","must_say":["lines carried from the user brief, verbatim"],
"end_card":{{"cta_label":"{cta}","destination_url":"{dest}"}}}}"""


def storyboard_prompt(brief: dict, brand) -> str:
    return f"""Break this spot into 3-6 beats.

BRIEF: {brief}

Return ONLY JSON:
{{"beats":[{{"t_start":0,"t_end":2,"scene":"what we see","shot":"framing + camera move","on_screen_text":"native, glanceable","voiceover":"native line or empty","branding":"logo / lower-third / end-card"}}]}}
The LAST beat is the CTA end-card ({brief.get('end_card')}): its on_screen_text is the closing line ONLY (a promise or the tagline). Never write the button label or the link into it: the button and the domain are drawn on the card separately. All on_screen_text and voiceover in '{brief.get('language','en')}'."""


def master_prompt_prompt(brief: dict, storyboard: dict, brand) -> str:
    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""
    return f"""Write the master generation prompt.

BRAND COLOURS: primary {primary}, accent {accent}. LOGO is composited in post.
BRIEF: {brief}
STORYBOARD: {storyboard}

Return ONLY JSON:
{{"shots":[{{"prompt":"subject, setting, action, camera motion, lens, lighting, mood, colour, realism, negative space for text","duration_s":2,"aspect":"{brief.get('format',{}).get('aspect','9:16')}","negatives":"NO text, NO logos, NO UI, NO watermark","continuity":"what carries from the previous shot"}}],
"assembly":{{"order":"shot order","transitions":"cuts/dissolves","music":"{brief.get('music','')}","caption_burn_in":"{brief.get('language','en')}","branded_intro_outro":"logo bumpers","end_card":{brief.get('end_card')}}}}}
The model makes CLEAN footage only — no text/logos/UI in any shot."""


def oneshot_prompt(brand, target, platform, objective, language, user_brief, aspect, duration) -> str:
    """Brief + storyboard + master prompt in ONE prompt (one model call)."""
    label, obj, dest, cta, lang, voice, proof, audience = _target_fields(brand, target, objective, language)
    ub = _norm_brief(user_brief)
    ub_block = "\n".join(f"  {k}: {v}" for k, v in ub.items()) or "  (none — derive from the brand map)"
    vadj = ", ".join(voice.get("adjectives", []) or []) if isinstance(voice, dict) else ""
    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""
    return f"""Design a {duration}s {aspect} video ad for {platform}, in ONE pass.

BRAND: {brand.name}   VOICE: {vadj or ', '.join(brand.tone) or 'brand voice'}
TARGET: {label}  (purpose: {(target or {}).get('purpose','')})
OBJECTIVE: {obj}   DESTINATION (end-card links here): {dest}   CTA: {cta}
PROOF POINTS (use, don't invent): {' | '.join(proof) or '(none)'}
LANGUAGE (captions + any voiceover): {lang}
BRAND COLOURS: primary {primary}, accent {accent} (composited in post; the model makes clean footage)

USER BRIEF for THIS spot (OVERRIDES defaults where given):
{ub_block}

Return ONLY JSON with exactly three keys:
{{
  "brief": {{"concept":"one line","format":{{"aspect":"{aspect}","duration_s":{duration},"platform_cut":"{platform}"}},"arc":["hook","value","proof","cta"],"pace":"calm|punchy|cinematic","footage_plan":"generated|user_supplied|site_screenshots|mixed","music":"genre, tempo, where it swells","language":"{lang}","must_say":["lines from the user brief, verbatim"],"end_card":{{"cta_label":"{cta}","destination_url":"{dest}"}}}},
  "storyboard": {{"beats":[{{"t_start":0,"t_end":3,"scene":"what we see","shot":"framing + camera move","on_screen_text":"native, glanceable","voiceover":"native line or empty","branding":"logo / lower-third / end-card"}}]}},
  "master_prompt": {{"shots":[{{"prompt":"subject, setting, action, camera motion, lens, lighting, mood, colour, realism, negative space; NO text/logos/UI","duration_s":3,"aspect":"{aspect}","negatives":"NO on-screen text, NO logos, NO UI, NO watermark","continuity":"what carries from the previous shot"}}],"assembly":{{"order":"shots then the composited end-card","transitions":"clean cuts + one dissolve","music":"bed","caption_burn_in":"{lang}","branded_intro_outro":"logo bump","end_card":{{"cta_label":"{cta}","destination_url":"{dest}"}}}}}}
}}
3-6 beats; the last beat is the CTA end-card. All on_screen_text and voiceover in '{lang}'. Shots exclude the end-card (it is composited in post).
The concept must be a story nobody else could tell: name the protagonist, the tension, the turn and the relief in "concept"; every beat's scene is a specific moment (who, where, what happens), never a mood; voiceover lines are short spoken breaths; on_screen_text is glanceable and carries the idea with sound off."""


# --------------------------------------------------------------------------- #
# Offline fallbacks (deterministic, no LLM)
# --------------------------------------------------------------------------- #
def _offline_brief(brand, target, platform, obj, dest, cta, lang, proof, aspect, duration, ub) -> dict:
    must = []
    if ub.get("must_say"):
        must = [ub["must_say"]] if isinstance(ub["must_say"], str) else list(ub["must_say"])
    elif ub.get("message"):
        must = [ub["message"]]
    return {
        "concept": ub.get("message") or f"A {duration}s spot that drives {obj} for {(target or {}).get('label', brand.name)}.",
        "format": {"aspect": aspect, "duration_s": duration, "platform_cut": str(platform)},
        "arc": ["hook", "value", "proof", "cta"],
        "pace": ub.get("mood") or ("punchy" if str(platform) in ("tiktok", "meta") else "cinematic"),
        "footage_plan": "generated" if not ub.get("feature") else "mixed",
        "music": "uplifting, moderate tempo, swells on the CTA",
        "language": lang,
        "must_say": must,
        "end_card": {"cta_label": cta, "destination_url": dest},
        "source": "offline",
    }


def _offline_storyboard(brief, brand, target, proof) -> dict:
    dur = int(brief.get("format", {}).get("duration_s", 15))
    lang = brief.get("language", "en")
    label = (target or {}).get("label", brand.name)
    p0 = proof[0] if proof else (brand.tagline or brand.name)
    p1 = proof[1] if len(proof) > 1 else (brand.description or "")
    cta = brief.get("end_card", {}).get("cta_label", brand.default_cta)
    # four beats across the duration
    qs = max(2, dur // 4)
    beats = [
        {"t_start": 0, "t_end": qs, "scene": f"{brand.name} — a striking opening image for {label}",
         "shot": "slow push-in, shallow depth of field", "on_screen_text": (brief.get("must_say") or [p0])[0],
         "voiceover": "", "branding": "small wordmark, lower corner"},
        {"t_start": qs, "t_end": 2 * qs, "scene": f"the value of {label} shown in use",
         "shot": "handheld, warm natural light", "on_screen_text": p0, "voiceover": "", "branding": "lower-third"},
        {"t_start": 2 * qs, "t_end": 3 * qs, "scene": "a proof moment — a real detail the audience trusts",
         "shot": "static macro, crisp", "on_screen_text": (p1 or p0), "voiceover": "", "branding": "none"},
        {"t_start": 3 * qs, "t_end": dur, "scene": "CTA end-card on brand colours",
         "shot": "static, logo centred", "on_screen_text": cta, "voiceover": "",
         "branding": f"logo + end-card: {cta} -> {brief.get('end_card', {}).get('destination_url')}"},
    ]
    return {"beats": beats, "language": lang, "source": "offline"}


def _offline_master(brief, storyboard, brand) -> dict:
    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary = accent = ""
    tone = ", ".join(brand.tone[:4]) if brand.tone else "premium, cinematic, trustworthy"
    aspect = brief.get("format", {}).get("aspect", "9:16")
    shots = []
    beats = storyboard.get("beats", [])[:-1] or storyboard.get("beats", [])  # end-card isn't a generated shot
    for i, b in enumerate(beats):
        shots.append({
            "prompt": (f"Photorealistic, high-end commercial footage for {brand.name}. "
                       f"Scene: {b.get('scene','')}. {b.get('shot','')}. Mood: {tone}. "
                       f"Brand colours {primary} and {accent} as subtle environmental accents. "
                       f"Generous negative space for text. "
                       f"Absolutely no text, words, letters, logos, UI or watermarks."),
            "duration_s": max(1, int(b.get("t_end", 2)) - int(b.get("t_start", 0))),
            "aspect": aspect,
            "negatives": "NO on-screen text, NO logos, NO UI, NO watermark",
            "continuity": "consistent subject, location and colour grade" if i else "establishing shot",
        })
    return {
        "shots": shots,
        "assembly": {
            "order": "shots in sequence, then the composited end-card",
            "transitions": "clean cuts, one soft dissolve into the end-card",
            "music": brief.get("music", ""),
            "caption_burn_in": brief.get("language", "en"),
            "branded_intro_outro": "short logo bump at the end",
            "end_card": brief.get("end_card", {}),
        },
        "source": "offline",
    }


def _scenes_from_storyboard(storyboard: dict, brand) -> list[dict]:
    """Map the storyboard to the template renderer's scene format (fallback MP4)."""
    scenes = []
    for b in storyboard.get("beats", []):
        scenes.append({
            "kicker": "", "headline": (b.get("on_screen_text") or "")[:60],
            "subhead": None, "cta": "" if "end-card" not in (b.get("branding") or "") else
            storyboard.get("beats", [{}])[-1].get("on_screen_text", brand.default_cta),
        })
    return scenes or [{"kicker": "", "headline": brand.name, "subhead": brand.tagline, "cta": brand.default_cta}]


def _video_qa(brief, storyboard, master, brand, objective: Optional[str] = None) -> dict:
    """Run the hard checks: language of on-screen text + end-card destination."""
    lang = brief.get("language", "en")
    end = brief.get("end_card", {})
    obj = None
    # infer objective family from the end-card CTA for the destination check
    text = " ".join(b.get("on_screen_text", "") for b in storyboard.get("beats", []))
    blocks = []
    # destination: the end-card must not be the homepage for a conversion spot
    # the requested objective wins when it is a conversion objective; otherwise
    # infer one from the end-card CTA (a model-written brief cannot relax this)
    conversion = {"subscriptions", "donations", "sales", "leads", "app_installs"}
    obj = objective if objective in conversion else (
        "subscriptions" if any(w in (end.get("cta_label", "").lower())
                               for w in ("subscrib", "abonea")) else
        ("donations" if "donat" in end.get("cta_label", "").lower() or "doneaz" in end.get("cta_label", "").lower()
         else ("sales" if any(w in end.get("cta_label", "").lower() for w in ("shop", "buy", "order")) else "traffic")))
    dcheck = check_destination(obj, end.get("destination_url"), brand.url, brand=brand)
    if dcheck:
        blocks.append(dcheck)
    issues = []
    dwarn = destination_warning(obj, end.get("destination_url"), brand)
    if dwarn:
        issues.append(dwarn)
    lcheck = check_language(text, lang)
    if lcheck:
        blocks.append(lcheck)
    verdict = "block" if blocks else ("revise" if issues else "pass")
    return {"verdict": verdict, "blocks": blocks, "issues": issues,
            "checks": {"language": lang, "end_card": end.get("destination_url"),
                       "shots": len(master.get("shots", []))}}


# --------------------------------------------------------------------------- #
# Orchestrator
# --------------------------------------------------------------------------- #
def direct_video(
    brand: BrandProfile,
    *,
    target: Optional[dict] = None,
    platform: Platform = Platform.meta,
    objective=None,
    language: Optional[str] = None,
    user_brief: Any = None,
    duration: int = 15,
    aspect: Optional[str] = None,
    router=None,
) -> dict:
    """Produce the full video spec: brief, storyboard, master_prompt, qa, and a
    `scenes` list ready for the template renderer. Never raises."""
    pval = platform.value if hasattr(platform, "value") else str(platform)
    aspect = aspect or _ASPECT.get(pval, "9:16")
    label, obj, dest, cta, lang, voice, proof, audience = _target_fields(brand, target, objective, language)
    ub = _norm_brief(user_brief)

    brief: Optional[dict] = None
    storyboard: Optional[dict] = None
    master: Optional[dict] = None
    source = "offline"

    if router is not None:
        try:
            # ONE model call for all three stages, so /video can't exceed the
            # worker/edge time limit (the three-call chain could run past it).
            from ..untrusted import with_rule

            data = router.chat_json(
                with_rule(oneshot_system(lang, pval)),
                oneshot_prompt(brand, target, pval, objective, lang, user_brief, aspect, duration),
                max_tokens=2600,
            )
            if isinstance(data, dict):
                b = data.get("brief")
                if isinstance(b, dict) and b.get("concept"):
                    brief = b
                    brief.setdefault("end_card", {"cta_label": cta, "destination_url": dest})
                    brief.setdefault("language", lang)
                sb = data.get("storyboard")
                if isinstance(sb, dict) and isinstance(sb.get("beats"), list) and sb["beats"]:
                    storyboard = sb
                mp = data.get("master_prompt")
                if isinstance(mp, dict) and isinstance(mp.get("shots"), list) and mp["shots"]:
                    master = mp
                if brief and storyboard and master:
                    source = "llm"
        except Exception:
            brief = storyboard = master = None

    if brief is None:
        brief = _offline_brief(brand, target, pval, obj, dest, cta, lang, proof, aspect, duration, ub)
    if storyboard is None:
        storyboard = _offline_storyboard(brief, brand, target, proof)
    if master is None:
        master = _offline_master(brief, storyboard, brand)

    qa = _video_qa(brief, storyboard, master, brand, obj)
    return {
        "brief": brief,
        "storyboard": storyboard,
        "master_prompt": master,
        "qa": qa,
        "scenes": _scenes_from_storyboard(storyboard, brand),
        "source": source,
        "target": (target or {}).get("label", "brand"),
        "language": lang,
        "platform": pval,
        "aspect": aspect,
        "duration_s": duration,
    }
