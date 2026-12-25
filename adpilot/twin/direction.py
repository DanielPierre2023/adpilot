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


def prompt(sc: dict, language: str, twin: dict | None = None) -> str:
    """Return an empty string for the existing non-Romanian default performance."""
    ro = re.match(r"ro(?:[-_]|$)", language or "", re.I)
    if not ro and sc.get("direction") not in DIRECTIONS:
        return ""
    framing = mode(sc, twin)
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
