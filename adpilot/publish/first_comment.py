"""The first comment: the link behind the ad's own call to action.

A published photo or video post shows no link card and no button (``link_line.py``
puts the website into the caption for that reason). The other half of the convention
every agency follows is the FIRST COMMENT: the brand comments on its own post with
the call to action and the link, so the link sits right under the picture or video,
at the top of the comments, where the reader looks next. On Instagram, where a
caption link is not clickable, this is where the link lives.

The call to action is the ad's own button label when it has one ("Construiește acum",
"Subscribe"), else a phrase for the campaign objective in the brand's language
(EN/RO/EL/FR/DE): subscriptions → "Sign up here", sales → "Buy now", leads → "Get in
touch", anything else → "Find out more". Meta posts it through ``POST /{post}/comments``
right after the post is live (``publish/meta.py``); a scheduled post cannot be
commented on before it goes out, so it gets none.
"""
from __future__ import annotations

import re
from typing import Optional

from .link_line import LINES, _is_http

PHRASES: dict[str, dict[str, str]] = {
    "en": {"signup": "Sign up here", "buy": "Buy now", "lead": "Get in touch", "default": "Find out more"},
    "ro": {"signup": "Înscrie-te aici", "buy": "Cumpără acum", "lead": "Scrie-ne", "default": "Află mai multe"},
    "el": {"signup": "Εγγραφείτε εδώ", "buy": "Αγοράστε τώρα", "lead": "Επικοινωνήστε μαζί μας",
           "default": "Μάθετε περισσότερα"},
    "fr": {"signup": "Inscrivez-vous ici", "buy": "Achetez maintenant", "lead": "Contactez-nous",
           "default": "En savoir plus"},
    "de": {"signup": "Hier anmelden", "buy": "Jetzt kaufen", "lead": "Kontakt aufnehmen", "default": "Mehr erfahren"},
}
assert set(PHRASES) == set(LINES)

OBJECTIVE_KIND = {"subscriptions": "signup", "app_installs": "signup", "sales": "buy",
                  "leads": "lead", "traffic": "default", "awareness": "default", "engagement": "default"}
POINTER = "👉"
MAX_CTA = 60
_URLISH = re.compile(r"https?://|www\.|\.[a-z]{2,}(/|$)", re.I)


def kind_for(objective: Optional[str]) -> str:
    return OBJECTIVE_KIND.get(str(objective or "").strip().lower(), "default")


def phrase(language: str, *, cta: Optional[str] = None, objective: Optional[str] = None) -> str:
    """The ad's own button label when it is a short, plain phrase (no link in it), else
    the objective's phrase in ``language`` (``en`` when the language has none)."""
    label = " ".join(str(cta or "").split()).strip(" .!:")
    if 2 <= len(label) <= MAX_CTA and not _URLISH.search(label):
        return label
    table = PHRASES.get((language or "en").split("-")[0].lower()) or PHRASES["en"]
    return table[kind_for(objective)]


def text(link: Optional[str], language: str, *, cta: Optional[str] = None,
         objective: Optional[str] = None) -> Optional[str]:
    """The comment, or None without a usable http(s) link."""
    if not _is_http(link):
        return None
    return f"{phrase(language, cta=cta, objective=objective)} {POINTER} {str(link).strip()}"
