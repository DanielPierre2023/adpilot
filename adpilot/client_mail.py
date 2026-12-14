"""Emails to an agency's clients: the review request and its one reminder.

Plain text, five languages (``en``/``ro``/``el``/``fr``/``de``; RO, EL and DE in the
formal register, like every message a client of an agency receives). The review link
goes in the body only — never in a subject, a log line or an idempotency key.
"""
from __future__ import annotations

from typing import Optional

from .legal_texts import norm_lang

_T: dict[str, dict[str, str]] = {
    "en": {
        "req.subject": "{brand}: {n} item(s) to review",
        "req.body": ("Hello,\n\n{sender} has prepared {n} item(s) for {brand} and asks for your review.\n\n"
                     "Open the review page, look at each item, leave comments where you want changes, "
                     "then approve or request changes:\n\n{url}\n\n"
                     "The link is valid for {hours} hours and works without an account. "
                     "Nothing goes live before you approve it.\n\n{sign}"),
        "rem.subject": "Reminder — {brand}: {n} item(s) still waiting for your review",
        "rem.body": ("Hello,\n\n{n} item(s) for {brand} are still waiting for your decision. "
                     "They are published only after your approval.\n\n{url}\n\n"
                     "The link is valid for {hours} hours.\n\n{sign}"),
        "sign": "{sender}",
    },
    "ro": {
        "req.subject": "{brand}: {n} material(e) de verificat",
        "req.body": ("Bună ziua,\n\n{sender} a pregătit {n} material(e) pentru {brand} și vă roagă să le verificați.\n\n"
                     "Deschideți pagina de verificare, parcurgeți fiecare material, lăsați comentarii acolo unde "
                     "doriți modificări, apoi aprobați sau solicitați modificări:\n\n{url}\n\n"
                     "Linkul este valabil {hours} de ore și nu necesită cont. "
                     "Nimic nu este publicat înainte de aprobarea dumneavoastră.\n\n{sign}"),
        "rem.subject": "Memento — {brand}: {n} material(e) așteaptă încă verificarea dumneavoastră",
        "rem.body": ("Bună ziua,\n\n{n} material(e) pentru {brand} așteaptă încă decizia dumneavoastră. "
                     "Ele sunt publicate doar după aprobarea dumneavoastră.\n\n{url}\n\n"
                     "Linkul este valabil {hours} de ore.\n\n{sign}"),
        "sign": "{sender}",
    },
    "el": {
        "req.subject": "{brand}: {n} στοιχείο(-α) προς έλεγχο",
        "req.body": ("Αξιότιμε/-η κύριε/κυρία,\n\n{sender} ετοίμασε {n} στοιχείο(-α) για το {brand} και ζητά τον έλεγχό σας.\n\n"
                     "Ανοίξτε τη σελίδα ελέγχου, δείτε κάθε στοιχείο, αφήστε σχόλια όπου θέλετε αλλαγές και "
                     "στη συνέχεια εγκρίνετε ή ζητήστε αλλαγές:\n\n{url}\n\n"
                     "Ο σύνδεσμος ισχύει για {hours} ώρες και δεν απαιτεί λογαριασμό. "
                     "Τίποτα δεν δημοσιεύεται πριν από την έγκρισή σας.\n\n{sign}"),
        "rem.subject": "Υπενθύμιση — {brand}: {n} στοιχείο(-α) περιμένουν ακόμη τον έλεγχό σας",
        "rem.body": ("Αξιότιμε/-η κύριε/κυρία,\n\n{n} στοιχείο(-α) για το {brand} περιμένουν ακόμη την απόφασή σας. "
                     "Δημοσιεύονται μόνο μετά την έγκρισή σας.\n\n{url}\n\n"
                     "Ο σύνδεσμος ισχύει για {hours} ώρες.\n\n{sign}"),
        "sign": "{sender}",
    },
    "fr": {
        "req.subject": "{brand} : {n} élément(s) à valider",
        "req.body": ("Bonjour,\n\n{sender} a préparé {n} élément(s) pour {brand} et vous demande de les valider.\n\n"
                     "Ouvrez la page de validation, examinez chaque élément, laissez des commentaires là où vous "
                     "souhaitez des modifications, puis approuvez ou demandez des modifications :\n\n{url}\n\n"
                     "Le lien est valable {hours} heures et ne nécessite pas de compte. "
                     "Rien n'est publié avant votre approbation.\n\n{sign}"),
        "rem.subject": "Rappel — {brand} : {n} élément(s) attendent encore votre validation",
        "rem.body": ("Bonjour,\n\n{n} élément(s) pour {brand} attendent encore votre décision. "
                     "Ils ne sont publiés qu'après votre approbation.\n\n{url}\n\n"
                     "Le lien est valable {hours} heures.\n\n{sign}"),
        "sign": "{sender}",
    },
    "de": {
        "req.subject": "{brand}: {n} Element(e) zur Freigabe",
        "req.body": ("Guten Tag,\n\n{sender} hat {n} Element(e) für {brand} vorbereitet und bittet Sie um Ihre Prüfung.\n\n"
                     "Öffnen Sie die Prüfseite, sehen Sie sich jedes Element an, hinterlassen Sie Kommentare, wo Sie "
                     "Änderungen wünschen, und geben Sie dann frei oder fordern Sie Änderungen an:\n\n{url}\n\n"
                     "Der Link ist {hours} Stunden gültig und erfordert kein Konto. "
                     "Nichts wird vor Ihrer Freigabe veröffentlicht.\n\n{sign}"),
        "rem.subject": "Erinnerung — {brand}: {n} Element(e) warten noch auf Ihre Freigabe",
        "rem.body": ("Guten Tag,\n\n{n} Element(e) für {brand} warten noch auf Ihre Entscheidung. "
                     "Sie werden erst nach Ihrer Freigabe veröffentlicht.\n\n{url}\n\n"
                     "Der Link ist {hours} Stunden gültig.\n\n{sign}"),
        "sign": "{sender}",
    },
}
LANGS = tuple(_T)


def _t(lang: str, key: str, **kw) -> str:
    return (_T[lang].get(key) or _T["en"][key]).format(**kw)


def _render(lang: Optional[str], prefix: str, *, sender: str, brand: str, items: int, hours: int,
            url: str) -> tuple[str, str]:
    lang = norm_lang(lang)
    kw = {"sender": sender or "Your agency", "brand": brand, "n": max(1, int(items or 1)),
          "hours": max(1, int(hours or 1)), "url": url}
    sign = _t(lang, "sign", **kw)
    return _t(lang, f"{prefix}.subject", **kw), _t(lang, f"{prefix}.body", sign=sign, **kw)


def review_request(lang: Optional[str], *, sender: str, brand: str, items: int, hours: int,
                   url: str) -> tuple[str, str]:
    """(subject, text) asking the client to review ``items`` items of ``brand``."""
    return _render(lang, "req", sender=sender, brand=brand, items=items, hours=hours, url=url)


def review_reminder(lang: Optional[str], *, sender: str, brand: str, items: int, hours: int,
                    url: str) -> tuple[str, str]:
    """(subject, text) of the one reminder sent when a review is still pending."""
    return _render(lang, "rem", sender=sender, brand=brand, items=items, hours=hours, url=url)


__all__ = ["LANGS", "review_request", "review_reminder"]
