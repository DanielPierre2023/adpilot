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

# Use the selected model, not the requested price tier. The catalogue allows
# operators to replace the model on a tier. Never forward a scene's free text.
_AVATAR_IV = "heygen/avatar-iv"
_OMNI = "bytedance/omni-human-2.0"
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

# On a short line Avatar IV repeated the same two-handed lift in four
# settings even at low expressiveness. Anchor the visible limbs before
# specifying a single source of emphasis. Keep longer performances intact.
_SHORT = {
    _AVATAR_IV: {
        "wide": "Feet planted, both arms hanging loosely throughout. One small nod, shoulders level.",
        "desk": "Both forearms stay supported on the desk, fingers resting beside the papers. One small nod.",
        "cafe": "Both hands stay on the table beside the stationary cup. Emphasize once with the eyebrows.",
        "podcast": "Both forearms remain supported. Hold the gaze toward the fixed microphone. One subtle nod.",
    },
    _OMNI: {
        "wide": "Keep the face forward and sharp. Feet planted. One gradual open-palm gesture at waist height.",
        "desk": "Keep the head steady, forearms on the desk and objects still. A small eyebrow lift once.",
        "cafe": "Keep the cup still. Fingers stay on the table. Use the eyes for emphasis.",
    },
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


def mode(sc: dict, twin: dict | None = None) -> str:
    """A manual choice wins. An absent look ID means the original reference image."""
    choice = sc.get("direction")
    if choice in DIRECTIONS:
        return choice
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


def restrained(sc: dict, language: str, twin: dict | None = None, *, model: str = "") -> bool:
    """Reduce recurrent beats on Avatar IV without damping close-up expressions."""
    return model == _AVATAR_IV and _romanian(language) and mode(sc, twin) in _IV_MOVEMENT


def cache_key(sc: dict, language: str, twin: dict | None = None, *, model: str = "") -> str:
    """Keep the original keys for unaffected languages, models and undirected shots."""
    cue = prompt(sc, language, twin, model=model)
    if _romanian(language) and model in (_AVATAR_IV, _OMNI):
        intensity = "low" if restrained(sc, language, twin, model=model) else "default"
        return f"{model}|{intensity}|{cue}"
    return cue


def _performance(text: str, framing: str, model: str) -> str:
    # Describe the motion at sound boundaries. A prescribed time delay would
    # move good releases and cannot restore a missed vowel.
    short = _SHORT.get(model, {}).get(framing)
    if short and 0 < len(text.split()) <= 10:
        cues = [short, "Match the Romanian recording. Keep the mouth visible."]
        if re.match(r"[^\w]*[bmp]", text, re.I):
            cues.append("Keep lips gently together through opening silence.")
        cues.append("Articulate short unstressed syllables clearly. Rest the jaw in silence.")
        if re.search(r"[bp]\s+[bp][^\W\d_]", text, re.I):
            cues.append("For adjacent stops across words, show a distinct release into the next vowel.")
        return " ".join(cues)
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
    cues.append(movement.get(framing, DIRECTIONS.get(framing, _DEFAULT)))
    return " ".join(cues)


def prompt(sc: dict, language: str, twin: dict | None = None, *, model: str = "") -> str:
    """Return an empty string for the existing non-Romanian default performance."""
    ro = _romanian(language)
    if not ro and sc.get("direction") not in DIRECTIONS:
        return ""
    framing = mode(sc, twin)
    if ro and model in (_AVATAR_IV, _OMNI):
        return _performance(sc.get("text") or "", framing, model)
    movement = DIRECTIONS.get(framing, _DEFAULT)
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
