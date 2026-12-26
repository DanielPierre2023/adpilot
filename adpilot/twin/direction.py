"""Fixed performance cues for Twin Studio. Never forward a look description or script."""
import re
import unicodedata


DIRECTIONS = {
    "close": "Keep the original close-up and chin level. Let the eyes and a subtle expression "
             "carry emphasis. Keep hands outside the crop.",
    "wide": "Keep the feet planted. If a hand is visible, use one small open-palm gesture "
            "on a stressed phrase, below the chin, then bring it back to rest.",
    "podcast": "Keep the microphone fixed and clear of the lips. Give a small nod at a phrase "
               "boundary and a slight wrist gesture if the hand is visible.",
    "desk": "Leave objects on the desk in place. If hands are visible, lift one palm slightly "
            "on an emphasis and settle it back on the desk.",
    "cafe": "Leave cups and tableware in place. If a free hand is visible, make one small "
            "conversational gesture beside the cup, then relax.",
}
_DEFAULT = ("Give a small nod at a phrase boundary. If a free hand is visible, make one "
            "gentle gesture on an emphasis and return it to rest without moving props.")
_NEUTRAL = "Use subtle facial expression only. Keep the existing pose and surroundings still."

# Operators may change the model on any tier. Never forward a scene's free text.
_AVATAR_IV = "heygen/avatar-iv"
_OMNI = "bytedance/omni-human-2.0"
_FAST = "wavespeed-ai/infinitetalk-fast"
_FAST_MOVEMENT = {
    "desk": "Rest both forearms on the desk. Keep objects fixed. If a hand is visible, "
            "turn the wrist once at desk level with the palm facing down.",
    "cafe": "Keep the cup and tableware fixed. Rest the hands beside them. Keep the "
            "head upright and use a slight eyebrow lift for emphasis.",
    "wide": "Keep the chin level and feet planted. If visible, open one hand slightly "
            "near the hip while the other arm rests at the side.",
    "podcast": "Keep the microphone fixed and lips clear of it. Maintain the original "
               "gaze and head angle. If visible, turn one wrist slightly near the table.",
    "close": "Maintain the original close-up. Keep the chin steady and hands outside "
             "the crop. Let the eyes carry emphasis.",
}
_IV_MOVEMENT = {
    "wide": "Keep feet planted and upper arms loose at the sides. If visible, turn one palm "
            "slightly outward at hip level in one slow open-palm gesture. Ease back smoothly.",
    "desk": "Leave desk objects fixed. Support both forearms. Turn one visible palm up "
            "slightly once, settle it on the desk and keep the other hand quiet.",
    "cafe": "Leave cups and tableware fixed. If a free hand is visible, allow a single small "
            "wrist turn beside the cup. Keep both elbows supported.",
    "podcast": "Keep the microphone fixed and lips clear of it. Maintain the original gaze "
               "direction. Give one slight nod between phrases with both forearms settled.",
}
_OMNI_MOVEMENT = {
    "wide": "Keep the feet planted and chin level. Maintain clear facial articulation at this "
            "distance. Give one slow open-palm gesture near the waist if a hand is visible.",
    "cafe": "Leave cups and tableware fixed. Keep the chin steady while speaking. Let one "
            "visible wrist turn slightly beside the cup, then settle.",
    "podcast": "Keep the microphone fixed and the mouth clear of it. Keep the head steady "
               "through each phrase. Give one small nod during a pause.",
}

# Only infer from framing or setting cues. Clothing and 'Imported' say nothing about the crop.
_CUES = (
    ("close", r"\b(?:prim[ -]?plan|close[ -]?up|headshot)\b"),
    ("podcast", r"\b(?:podcast|microfon|microphone)\b"),
    ("desk", r"\b(?:pupitru|news ?desk|anchor desk)\b"),
    ("cafe", r"\b(?:cafe|cafenea|coffee shop)\b"),
    ("wide", r"\b(?:full[ -]body|wide shot|plan larg|corp intreg|din cap pana in picioare)\b"),
    ("close", r"\b(?:portret|portrait)\b"),
)


def pinned(sc: dict, twin: dict | None = None) -> str | None:
    """Only trust a server-side snapshot for this exact appearance."""
    record = (sc.get("render") or {}).get("framing")
    if not isinstance(record, dict) or record.get("mode") not in (*DIRECTIONS, "default"):
        return None
    image_id = sc.get("lookId") or (twin or {}).get("portraitId") or sc.get("portraitRef")
    if not image_id or record.get("imageId") != image_id:
        return None
    return record["mode"]


def mode(sc: dict, twin: dict | None = None) -> str:
    """A manual choice wins. An absent look ID means the original reference image."""
    choice = sc.get("direction")
    if choice in DIRECTIONS:
        return choice
    recorded = pinned(sc, twin)
    if recorded is not None:
        return recorded
    look_id = sc.get("lookId")
    if look_id and twin:
        for look in twin.get("looks") or []:
            if look.get("imageId") != look_id or (look.get("status") or "ready") != "ready":
                continue
            label = unicodedata.normalize("NFKD", (look.get("prompt") or "").casefold())
            label = "".join(c for c in label if not unicodedata.combining(c))
            for key, pattern in _CUES:
                if re.search(pattern, label):
                    return key
            break
    return "default"


def _romanian(language: str) -> bool:
    return bool(re.match(r"ro(?:[-_]|$)", language or "", re.I))


def basic_fast(rung: str, model: str) -> bool:
    """Only enable the Basic treatment for the verified tier and provider pair."""
    return rung == "economy" and model == _FAST


def basic_romanian(language: str, rung: str, model: str) -> bool:
    return _romanian(language) and basic_fast(rung, model)


def restrained(sc: dict, language: str, twin: dict | None = None, *, model: str = "") -> bool:
    """Reduce recurrent beats on Avatar IV without damping close-up expressions."""
    return model == _AVATAR_IV and _romanian(language) and mode(sc, twin) in _IV_MOVEMENT


def cache_key(sc: dict, language: str, twin: dict | None = None, *, model: str = "", rung: str = "") -> str:
    """Keep the original keys for unaffected languages, models and undirected shots."""
    cue = prompt(sc, language, twin, model=model, rung=rung)
    if basic_romanian(language, rung, model):
        return f"{model}|{cue}"
    if _romanian(language) and model in (_AVATAR_IV, _OMNI):
        intensity = "low" if restrained(sc, language, twin, model=model) else "default"
        return f"{model}|{intensity}|{cue}"
    return cue


def _performance(text: str, framing: str, model: str, fallback: str = _DEFAULT) -> str:
    # Describe the motion at sound boundaries. A prescribed time delay would
    # move good releases and cannot restore a missed vowel.
    cues = ["Speak Romanian in sync with the supplied recording."]
    if re.match(r"[^\w]*[bmp]", text, re.I):
        cues.append("Begin with lips gently together. Hold through opening silence. "
                    "Open into the first vowel at its sound.")
    if model == _OMNI:
        cues.append("Show each vowel clearly, including short unstressed syllables. "
                    "Close both lips briefly for m, b and p. Reopen for the following vowel.")
        movement = _OMNI_MOVEMENT
    else:
        cues.append("Time brief lip contact for m, b and p to the voice. Sustain each vowel "
                    "until its sound ends. Let the face carry the emphasis.")
        movement = _IV_MOVEMENT
    if re.search(r"[bp]\s+[bp][^\W\d_]", text, re.I):
        cues.append("Where stop sounds meet across words, release into the next syllable "
                    "before closing the lips again.")
    cues.append("Relax the jaw during pauses. Keep the mouth visible and face sharp. "
                "Keep the camera steady. Preserve identity, framing, lighting and background. "
                "Move only visible limbs.")
    cues.append(movement.get(framing, DIRECTIONS.get(framing, fallback)))
    return " ".join(cues)


def _basic_performance(text: str, framing: str) -> str:
    """Select fixed sound cues. Never embed raw text, pose labels or timings."""
    cues = ["Speak Romanian in sync with the recording. Keep the lips visible and in focus."]
    if re.match(r"[^\w]*[bmp]", text, re.I):
        cues.append("Begin with lips gently together through the opening silence.")
    if re.search(r"\w\W+m[^\W\d_]", text, re.I):
        cues.append("At a word beginning with m, bring both lips fully together for the hum, "
                    "then open into the vowel, even in connected speech.")
    if re.search(r"[bp]\s+[bp][^\W\d_]", text, re.I):
        cues.append("For adjacent stops across words, keep lip contact until the audible "
                    "release and articulate the next syllable distinctly.")
    cues.extend(("Close the lips briefly on m, b and p. Show each vowel, including short ones. "
                 "Relax the jaw during pauses. Keep the camera, identity, lighting and framing stable.",
                 _FAST_MOVEMENT.get(framing, _NEUTRAL)))
    return " ".join(cues)


def prompt(sc: dict, language: str, twin: dict | None = None, *, model: str = "", rung: str = "") -> str:
    """Keep the original default when there is no manual or recorded choice."""
    ro = _romanian(language)
    recorded = pinned(sc, twin)
    if not ro and sc.get("direction") not in DIRECTIONS and recorded is None:
        return ""
    framing = mode(sc, twin)
    if basic_romanian(language, rung, model):
        return _basic_performance(sc.get("text") or "", framing)
    fallback = _NEUTRAL if recorded == "default" else _DEFAULT
    if ro and model in (_AVATAR_IV, _OMNI):
        return _performance(sc.get("text") or "", framing, model, fallback)
    movement = DIRECTIONS.get(framing, fallback)
    speech = ""
    if ro:
        speech = "Speak Romanian. "
        if re.match(r"[^\w]*[bmp]", sc.get("text") or "", re.I):
            speech += ("Start with lips gently together before the first consonant. "
                       "Release in time with the following sound. ")
        speech += ("Touch both lips briefly for m, b and p. Sustain vowels through their sound. "
                   "Relax the jaw during pauses without anticipating the next word. ")
    return (speech + "Follow the supplied audio precisely. Keep the mouth visible and face sharp. "
            "Keep the camera steady and preserve identity, framing, lighting and background. "
            "Only move limbs already visible in the shot. " + movement)
