"""Comment-to-DM flows: "comment GUIDE and I'll send it to you".

The convention every creator uses to turn a post's comments into conversations: a
post invites a keyword, the brand answers each matching comment in public ("sent,
check your DMs") and sends the person a private message with the link, the code or
the booking page. AdPilot runs it on the posts it publishes to Facebook Pages and
Instagram professional accounts, from the same scheduler tick that sends the posts.

A FLOW (collection ``dm_flows``, one record per flow, tenant-scoped) says: which
connection, which post (an AdPilot post id, or every post published through that
connection in the last {WATCH_DAYS} days), up to {MAX_KEYWORDS} keywords matched
case- and accent-insensitively ({{mention}} in a public reply becomes the commenter's
handle), the offer (guide, link, code, booking, waitlist), the link and code, three
to six public replies used in rotation, the private message and its button. Every
step has default copy in the brand's language (EN/RO/EL/FR/DE) that the user edits.

Meta's side (``publish/graph.py``):

* comments on a Page post: ``GET /POST/comments`` (``pages_read_user_content``);
  on an Instagram post: ``GET /MEDIA/comments`` (``instagram_manage_comments``);
* public reply: ``POST /COMMENT/comments`` (Page, ``pages_manage_engagement``),
  ``POST /COMMENT/replies`` (Instagram, ``instagram_manage_comments``);
* private reply, once per comment within seven days: ``POST /PAGE/messages`` or
  ``POST /IG-USER/messages`` with ``recipient={"comment_id": ...}``
  (``pages_messaging``, ``instagram_manage_messages``). A Facebook private reply can
  carry a button (button template); Instagram private replies are text, so the link
  goes in the text there.

Those permissions are NOT part of a publish connection: ``capabilities()`` reads the
scopes the user granted (recorded at connect) and says per connection what the flow
can do and which permission is missing; the platform app asks for them only with
``META_DM_SCOPES=1`` (``meta.dm_scopes()``), so the status also says whether this
platform can grant them at all. A flow that hits a permission error is paused with
the permission named (``status: needs_permission``). The runner (``run_due``) is
polled, not webhook-driven: it checks each enabled flow at most every
{POLL_INTERVAL_S} seconds, at most {MAX_COMMENTS} comments a check, remembers the
comments it handled, never answers the Page's own comments, and keeps counts
(matched, replied, messaged, failed). Multi-step conversations (an email gate, a
follow-up when the person does not open the link) need Meta's messaging webhooks and
are not part of this.
"""
from __future__ import annotations

import logging
import re
import secrets
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Optional

from . import graph

_log = logging.getLogger("adpilot.publish.comment_dm")

COLLECTION = "dm_flows"
POSTS = "posts"
MAX_KEYWORDS = 5
WATCH_DAYS = 14
POLL_INTERVAL_S = 15 * 60
MAX_COMMENTS = 50
MAX_FLOWS_PER_RUN = 20
SEEN_CAP = 500
LIMITS = {"message": 640, "button": 20, "name": 60, "reply": {"instagram": 2200, "meta": 8000}, "mention_cost": 31}
OFFERS = ("guide", "link", "code", "booking", "waitlist")
LINK_MODES = ("button", "text")
# every note code check()/keyword_notes() can emit (the studio has a sentence for each)
NOTE_CODES = ('button_empty', 'button_long', 'code_missing', 'dm_empty', 'dm_long', 'ig_link_mobile', 'ig_text_link', 'keyword_contains', 'keyword_short', 'keyword_symbols', 'no_keyword', 'platform', 'reply_empty', 'reply_long', 'reply_placeholder', 'url_bad', 'url_missing', 'url_not_in_text')
PLATFORMS = ("meta", "instagram")
MIN_REPLIES, MAX_REPLIES = 1, 6
LANGS = ("en", "ro", "el", "fr", "de")
_WORD = re.compile(r"[^\W_]+", re.U)
_URLISH = re.compile(r"https?://\S+|\bwww\.\S+\.\S+", re.I)
_PLACEHOLDER = re.compile(r"\{\{\s*([^}]*?)\s*\}\}")
_INFLECTIONS = {"s", "es", "ed", "d", "ing", "er", "ers", "i", "ii", "le", "uri", "urile", "en", "er", "n"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).isoformat(timespec="seconds")


def _store():
    from ..store import get_store

    return get_store()


# --------------------------------------------------------------------------- #
# Keywords
# --------------------------------------------------------------------------- #
def fold(s: str) -> str:
    """Case- and accent-insensitive form, the way comment keyword matching works."""
    t = unicodedata.normalize("NFD", str(s or ""))
    return "".join(ch for ch in t if not unicodedata.combining(ch)).lower().strip()


def parse_keywords(raw, limit: int = MAX_KEYWORDS) -> list[str]:
    """Comma- or newline-separated keywords (or a list), trimmed, deduplicated case- and
    accent-insensitively, at most ``limit``."""
    parts = raw if isinstance(raw, (list, tuple)) else re.split(r"[,\n]", str(raw or ""))
    seen, out = set(), []
    for p in parts:
        k = " ".join(str(p or "").split()).strip()
        if not k:
            continue
        f = fold(k)
        if f in seen:
            continue
        seen.add(f)
        out.append(k[:40])
    return out[:limit]


def matches(text: str, keywords: list[str]) -> Optional[str]:
    """The first keyword found in ``text`` (accent- and case-insensitive, anywhere in a
    word, like Meta's own keyword automation); None when nothing matches. Without
    keywords every comment matches."""
    t = fold(text)
    if not t.strip():
        return None
    if not keywords:
        return "*"
    for k in keywords:
        f = fold(k)
        if f and f in t:
            return k
    return None


def keyword_notes(keywords: list[str]) -> list[dict]:
    """What can go wrong with these keywords: too short to be safe, one containing
    another. ``{level, code, keyword, other?}`` for the UI to word."""
    notes = []
    if not keywords:
        return [{"level": "info", "code": "no_keyword"}]
    folded = [fold(k) for k in keywords]
    for i, k in enumerate(folded):
        if not _WORD.search(k):
            notes.append({"level": "error", "code": "keyword_symbols", "keyword": keywords[i]})
        elif len(k) <= 3:
            notes.append({"level": "warn", "code": "keyword_short", "keyword": keywords[i]})
        for j, other in enumerate(folded):
            if i != j and other != k and k in other:
                notes.append({"level": "info", "code": "keyword_contains", "keyword": keywords[j], "other": keywords[i]})
    return notes


def reply_length(s: str) -> int:
    """A public reply's length with {{mention}} counted as a typical handle."""
    n = len(_PLACEHOLDER.findall(s or ""))
    return len(_PLACEHOLDER.sub("", s or "")) + n * LIMITS["mention_cost"]


# --------------------------------------------------------------------------- #
# Copy in five languages
# --------------------------------------------------------------------------- #
_T = {
    "en": {
        "noun": {"guide": "guide", "link": "link", "code": "discount code", "booking": "booking link", "waitlist": "waitlist"},
        "button": {"guide": "Get the guide", "link": "Open the link", "code": "Shop now", "booking": "Book a time", "waitlist": "Join the list"},
        "replies": ["Sent! Check your DMs {{mention}} 📩", "Just sent it over {{mention}}. Not in your inbox? Look in Message Requests.",
                    "{{mention}} check your DMs, it's waiting there 👀"],
        "lead_button": {"guide": "Here's the {thing} you asked for. Tap the button below to open it.",
                        "link": "Here's the {thing} you asked about. Tap the button below to open it.",
                        "code": "Your code: {code}\nUse it at checkout. Tap the button below to shop.",
                        "booking": "Here's where to book the {thing}. Tap the button below and grab any open slot.",
                        "waitlist": "Here's your spot on the {thing}. Tap the button below to join."},
        "lead_text": {"guide": "Here's the {thing} you asked for: {link}", "link": "Here's the {thing} you asked about: {link}",
                      "code": "Your code: {code}\nUse it at checkout here: {link}",
                      "booking": "Here's where to book the {thing}: {link}\nGrab any open slot that suits you.",
                      "waitlist": "Here's your spot on the {thing}: {link}"},
        "question": {"guide": "Which part are you starting with? Reply and tell me.", "link": "Any questions before you take a look? Just reply here.",
                     "code": "Not sure which one to pick? Reply and I can help.", "booking": "Unsure which option is right? Reply and ask.",
                     "waitlist": "Got questions about it? Reply here any time."},
        "name": "Comment {kw}: {thing}", "name_plain": "Comment to DM: {thing}",
    },
    "ro": {
        "noun": {"guide": "ghid", "link": "link", "code": "cod de reducere", "booking": "link de programare", "waitlist": "listă de așteptare"},
        "button": {"guide": "Ia ghidul", "link": "Deschide linkul", "code": "Cumpără acum", "booking": "Programează-te", "waitlist": "Intră pe listă"},
        "replies": ["Trimis! Verifică-ți mesajele {{mention}} 📩", "Ți l-am trimis {{mention}}. Nu-l vezi? Uită-te la Cereri de mesaje.",
                    "{{mention}} verifică-ți mesajele, te așteaptă acolo 👀"],
        "lead_button": {"guide": "Iată {thing} pe care l-ai cerut. Apasă butonul de mai jos ca să-l deschizi.",
                        "link": "Iată {thing} despre care ai întrebat. Apasă butonul de mai jos ca să-l deschizi.",
                        "code": "Codul tău: {code}\nFolosește-l la plată. Apasă butonul de mai jos ca să cumperi.",
                        "booking": "Aici te programezi pentru {thing}. Apasă butonul de mai jos și alege un interval liber.",
                        "waitlist": "Iată locul tău pe {thing}. Apasă butonul de mai jos ca să intri."},
        "lead_text": {"guide": "Iată {thing} pe care l-ai cerut: {link}", "link": "Iată {thing} despre care ai întrebat: {link}",
                      "code": "Codul tău: {code}\nFolosește-l la plată aici: {link}",
                      "booking": "Aici te programezi pentru {thing}: {link}\nAlege orice interval liber îți convine.",
                      "waitlist": "Iată locul tău pe {thing}: {link}"},
        "question": {"guide": "Cu ce parte începi? Răspunde-mi aici.", "link": "Ai întrebări înainte să te uiți? Răspunde aici.",
                     "code": "Nu știi ce să alegi? Răspunde și te ajut.", "booking": "Nu știi ce opțiune ți se potrivește? Întreabă-mă aici.",
                     "waitlist": "Ai întrebări? Răspunde aici oricând."},
        "name": "Comentariu {kw}: {thing}", "name_plain": "Comentariu către mesaj: {thing}",
    },
    "el": {
        "noun": {"guide": "οδηγός", "link": "σύνδεσμος", "code": "κωδικός έκπτωσης", "booking": "σύνδεσμος κράτησης", "waitlist": "λίστα αναμονής"},
        "button": {"guide": "Πάρε τον οδηγό", "link": "Άνοιξε τον σύνδεσμο", "code": "Αγόρασε τώρα", "booking": "Κλείσε ώρα", "waitlist": "Μπες στη λίστα"},
        "replies": ["Στάλθηκε! Δες τα μηνύματά σου {{mention}} 📩", "Μόλις σου το έστειλα {{mention}}. Δεν το βλέπεις; Κοίτα στα Αιτήματα μηνυμάτων.",
                    "{{mention}} δες τα μηνύματά σου, σε περιμένει εκεί 👀"],
        "lead_button": {"guide": "Ορίστε ο {thing} που ζήτησες. Πάτα το κουμπί από κάτω για να τον ανοίξεις.",
                        "link": "Ορίστε ο {thing} που ρώτησες. Πάτα το κουμπί από κάτω για να τον ανοίξεις.",
                        "code": "Ο κωδικός σου: {code}\nΧρησιμοποίησέ τον στο ταμείο. Πάτα το κουμπί από κάτω για να ψωνίσεις.",
                        "booking": "Εδώ κλείνεις {thing}. Πάτα το κουμπί από κάτω και διάλεξε μια ελεύθερη ώρα.",
                        "waitlist": "Ορίστε η θέση σου στη {thing}. Πάτα το κουμπί από κάτω για να μπεις."},
        "lead_text": {"guide": "Ορίστε ο {thing} που ζήτησες: {link}", "link": "Ορίστε ο {thing} που ρώτησες: {link}",
                      "code": "Ο κωδικός σου: {code}\nΧρησιμοποίησέ τον στο ταμείο εδώ: {link}",
                      "booking": "Εδώ κλείνεις {thing}: {link}\nΔιάλεξε όποια ελεύθερη ώρα σε βολεύει.",
                      "waitlist": "Ορίστε η θέση σου στη {thing}: {link}"},
        "question": {"guide": "Από πού θα ξεκινήσεις; Απάντησέ μου εδώ.", "link": "Έχεις απορίες πριν το δεις; Απάντησε εδώ.",
                     "code": "Δεν ξέρεις τι να διαλέξεις; Απάντησε και θα βοηθήσω.", "booking": "Δεν ξέρεις ποια επιλογή σου ταιριάζει; Ρώτησέ με εδώ.",
                     "waitlist": "Έχεις απορίες; Απάντησε εδώ όποτε θες."},
        "name": "Σχόλιο {kw}: {thing}", "name_plain": "Σχόλιο προς μήνυμα: {thing}",
    },
    "fr": {
        "noun": {"guide": "guide", "link": "lien", "code": "code de réduction", "booking": "lien de réservation", "waitlist": "liste d'attente"},
        "button": {"guide": "Recevoir le guide", "link": "Ouvrir le lien", "code": "Acheter", "booking": "Réserver un créneau", "waitlist": "Rejoindre la liste"},
        "replies": ["Envoyé ! Regarde tes messages {{mention}} 📩", "Je viens de te l'envoyer {{mention}}. Rien dans ta boîte ? Regarde dans les Invitations.",
                    "{{mention}} regarde tes messages, ça t'attend 👀"],
        "lead_button": {"guide": "Voici le {thing} que tu as demandé. Appuie sur le bouton ci-dessous pour l'ouvrir.",
                        "link": "Voici le {thing} dont tu parlais. Appuie sur le bouton ci-dessous pour l'ouvrir.",
                        "code": "Ton code : {code}\nUtilise-le au paiement. Appuie sur le bouton ci-dessous pour acheter.",
                        "booking": "Voici où réserver le {thing}. Appuie sur le bouton ci-dessous et choisis un créneau libre.",
                        "waitlist": "Voici ta place sur la {thing}. Appuie sur le bouton ci-dessous pour t'inscrire."},
        "lead_text": {"guide": "Voici le {thing} que tu as demandé : {link}", "link": "Voici le {thing} dont tu parlais : {link}",
                      "code": "Ton code : {code}\nUtilise-le au paiement ici : {link}",
                      "booking": "Voici où réserver le {thing} : {link}\nChoisis le créneau libre qui t'arrange.",
                      "waitlist": "Voici ta place sur la {thing} : {link}"},
        "question": {"guide": "Par quelle partie commences-tu ? Réponds-moi ici.", "link": "Des questions avant d'y jeter un œil ? Réponds ici.",
                     "code": "Tu hésites ? Réponds et je t'aide à choisir.", "booking": "Tu ne sais pas quelle option choisir ? Demande-moi ici.",
                     "waitlist": "Des questions ? Réponds ici quand tu veux."},
        "name": "Commentaire {kw} : {thing}", "name_plain": "Commentaire vers message : {thing}",
    },
    "de": {
        "noun": {"guide": "Guide", "link": "Link", "code": "Rabattcode", "booking": "Buchungslink", "waitlist": "Warteliste"},
        "button": {"guide": "Guide holen", "link": "Link öffnen", "code": "Jetzt shoppen", "booking": "Termin buchen", "waitlist": "Auf die Liste"},
        "replies": ["Gesendet! Schau in deine Nachrichten {{mention}} 📩", "Gerade geschickt {{mention}}. Nichts im Posteingang? Schau unter Nachrichtenanfragen.",
                    "{{mention}} schau in deine Nachrichten, da wartet es 👀"],
        "lead_button": {"guide": "Hier ist der {thing}, den du wolltest. Tippe unten auf den Button, um ihn zu öffnen.",
                        "link": "Hier ist der {thing}, nach dem du gefragt hast. Tippe unten auf den Button, um ihn zu öffnen.",
                        "code": "Dein Code: {code}\nLöse ihn an der Kasse ein. Tippe unten auf den Button zum Shoppen.",
                        "booking": "Hier buchst du den {thing}. Tippe unten auf den Button und such dir einen freien Termin aus.",
                        "waitlist": "Hier ist dein Platz auf der {thing}. Tippe unten auf den Button, um dich einzutragen."},
        "lead_text": {"guide": "Hier ist der {thing}, den du wolltest: {link}", "link": "Hier ist der {thing}, nach dem du gefragt hast: {link}",
                      "code": "Dein Code: {code}\nLöse ihn hier an der Kasse ein: {link}",
                      "booking": "Hier buchst du den {thing}: {link}\nSuch dir einen freien Termin aus, der dir passt.",
                      "waitlist": "Hier ist dein Platz auf der {thing}: {link}"},
        "question": {"guide": "Womit fängst du an? Antworte mir hier.", "link": "Noch Fragen, bevor du reinschaust? Antworte einfach hier.",
                     "code": "Unsicher, was du nimmst? Antworte und ich helfe.", "booking": "Unsicher, welche Option passt? Frag mich hier.",
                     "waitlist": "Fragen dazu? Antworte hier, wann du willst."},
        "name": "Kommentar {kw}: {thing}", "name_plain": "Kommentar zu Nachricht: {thing}",
    },
}
assert set(_T) == set(LANGS)


def _lang(language: Optional[str]) -> str:
    code = (language or "en").split("-")[0].lower()
    return code if code in _T else "en"


def draft(settings: dict, language: Optional[str] = None) -> dict:
    """Default copy for every step from ``settings`` (offer, name, url, code, keywords,
    link_mode): three public replies, the private message, its button and a flow name."""
    t = _T[_lang(language)]
    offer = settings.get("offer") if settings.get("offer") in OFFERS else "guide"
    thing = " ".join(str(settings.get("name") or "").split()).strip() or t["noun"][offer]
    kws = parse_keywords(settings.get("keywords") or [])
    kw = kws[0].upper() if kws else ""
    link = str(settings.get("url") or "").strip() or "https://…"
    code = str(settings.get("code") or "").strip().upper() or "CODE"
    as_text = settings.get("link_mode") == "text"
    lead = (t["lead_text"] if as_text else t["lead_button"])[offer].format(thing=thing, link=link, code=code)
    name = (t["name"].format(kw=kw, thing=thing) if kw else t["name_plain"].format(thing=thing))[:LIMITS["name"]]
    return {"replies": list(t["replies"]), "dm_message": f"{lead}\n\n{t['question'][offer]}",
            "dm_button": t["button"][offer][:LIMITS["button"]], "name": name, "language": _lang(language)}


def check(flow: dict) -> list[dict]:
    """Problems with a flow's settings and copy: ``{level: error|warn|info, code, step,
    n?}``. A flow with an error cannot be saved."""
    notes = []
    plat = flow.get("platform") or ""
    if plat not in PLATFORMS:
        notes.append({"level": "error", "code": "platform", "step": "where"})
    kws = parse_keywords(flow.get("keywords") or [])
    notes += [{**n, "step": "keywords"} for n in keyword_notes(kws)]
    replies = [str(r) for r in (flow.get("replies") or []) if str(r).strip()]
    if flow.get("public_reply", True):
        if not replies:
            notes.append({"level": "error", "code": "reply_empty", "step": "reply"})
        cap = LIMITS["reply"].get(plat, 2200)
        for i, r in enumerate(replies[:MAX_REPLIES]):
            if reply_length(r) > cap:
                notes.append({"level": "error", "code": "reply_long", "step": "reply", "n": i + 1, "limit": cap})
            bad = [m for m in _PLACEHOLDER.findall(r) if m.strip() != "mention"]
            if bad:
                notes.append({"level": "error", "code": "reply_placeholder", "step": "reply", "n": i + 1, "value": bad[0][:40]})
    msg = str(flow.get("dm_message") or "").strip()
    if not msg:
        notes.append({"level": "error", "code": "dm_empty", "step": "dm"})
    elif len(msg) > LIMITS["message"]:
        notes.append({"level": "error", "code": "dm_long", "step": "dm", "n": len(msg) - LIMITS["message"], "limit": LIMITS["message"]})
    url = str(flow.get("url") or "").strip()
    mode = flow.get("link_mode") or "button"
    if url and not _is_http(url):
        notes.append({"level": "error", "code": "url_bad", "step": "dm"})
    if mode == "button":
        btn = str(flow.get("dm_button") or "").strip()
        if not btn:
            notes.append({"level": "error", "code": "button_empty", "step": "dm"})
        elif len(btn) > LIMITS["button"]:
            notes.append({"level": "error", "code": "button_long", "step": "dm", "n": len(btn) - LIMITS["button"], "limit": LIMITS["button"]})
        if not url:
            notes.append({"level": "error", "code": "url_missing", "step": "dm"})
        if plat == "instagram":
            notes.append({"level": "info", "code": "ig_text_link", "step": "dm"})
    else:
        if url and url not in msg:
            notes.append({"level": "warn", "code": "url_not_in_text", "step": "dm"})
        if _URLISH.search(msg) and plat == "instagram":
            notes.append({"level": "info", "code": "ig_link_mobile", "step": "dm"})
    if flow.get("offer") == "code" and not str(flow.get("code") or "").strip():
        notes.append({"level": "warn", "code": "code_missing", "step": "dm"})
    return notes


def _is_http(u: str) -> bool:
    return bool(re.match(r"^https?://[^\s/]+\.[^\s/]+", u or "", re.I))


# --------------------------------------------------------------------------- #
# Capabilities: what the connection's granted scopes allow
# --------------------------------------------------------------------------- #
NEED = {
    "meta": {"read": ("pages_read_user_content",), "reply": ("pages_manage_engagement",), "dm": ("pages_messaging",)},
    "instagram": {"read": ("instagram_manage_comments",), "reply": ("instagram_manage_comments",),
                  "dm": ("instagram_manage_messages", "pages_messaging")},
}


def capabilities(conn: dict) -> dict:
    """``{connection_id, platform, can_read, can_reply, can_dm, missing: [...], platform_ready,
    usable}`` from the scopes recorded on the connection. ``platform_ready`` says whether
    this platform's Meta app asks for the messaging permissions at all (the operator's
    switch); when it does not, reconnecting cannot help yet."""
    from . import meta as _meta

    plat = str(conn.get("platform") or "")
    need = NEED.get(plat)
    granted = set(conn.get("scopes") or [])
    if not need:
        return {"connection_id": conn.get("id"), "platform": plat, "can_read": False, "can_reply": False, "can_dm": False,
                "missing": [], "platform_ready": False, "usable": False, "reason": "network"}
    missing = [s for group in ("read", "reply", "dm") for s in need[group] if s not in granted]
    missing = list(dict.fromkeys(missing))
    out = {"connection_id": conn.get("id"), "platform": plat, "name": conn.get("name") or conn.get("username"),
           "can_read": all(s in granted for s in need["read"]), "can_reply": all(s in granted for s in need["reply"]),
           "can_dm": all(s in granted for s in need["dm"]), "missing": missing,
           "platform_ready": bool(_meta.dm_scopes()), "connected": bool(conn.get("token")) and conn.get("status") != "needs_reconnect"}
    out["usable"] = out["connected"] and out["can_read"] and out["can_dm"]
    out["reason"] = None if out["usable"] else ("not_connected" if not out["connected"] else
                                                 ("reconnect" if out["platform_ready"] else "platform"))
    return out


# --------------------------------------------------------------------------- #
# Flow records
# --------------------------------------------------------------------------- #
FIELDS = ("brand", "connection_id", "platform", "post_id", "name", "offer_name", "keywords", "offer", "url", "code",
          "link_mode", "public_reply", "replies", "dm_message", "dm_button", "enabled", "language")


def new_id() -> str:
    return "dmf_" + secrets.token_urlsafe(9).replace("-", "a").replace("_", "b")


def normalize(body: dict, conn: dict, language: str) -> dict:
    """A clean flow record from user input (defaults filled from ``draft``). ``offer_name``
    is what the person receives ("the Mouflon guide"); ``name`` is the flow's title."""
    plat = str(conn.get("platform") or "")
    kws = parse_keywords(body.get("keywords") or [])
    base = {"platform": plat, "offer": body.get("offer") if body.get("offer") in OFFERS else "guide",
            "name": str(body.get("offer_name") or "").strip()[:LIMITS["name"]], "url": str(body.get("url") or "").strip()[:2048],
            "code": str(body.get("code") or "").strip()[:40], "keywords": kws,
            "link_mode": body.get("link_mode") if body.get("link_mode") in LINK_MODES else "button"}
    d = draft(base, language)
    replies = [str(r).strip()[:LIMITS["reply"]["meta"]] for r in (body.get("replies") or []) if str(r).strip()][:MAX_REPLIES]
    return {**base, "brand": str(body.get("brand") or ""), "connection_id": str(conn.get("id") or ""),
            "post_id": (str(body.get("post_id") or "").strip() or None), "offer_name": base["name"],
            "name": str(body.get("name") or "").strip()[:120] or d["name"], "public_reply": bool(body.get("public_reply", True)),
            "replies": replies or d["replies"], "dm_message": (str(body.get("dm_message") or "").strip() or d["dm_message"])[:2000],
            "dm_button": (str(body.get("dm_button") or "").strip() or d["dm_button"])[:60],
            "enabled": bool(body.get("enabled", True)), "language": _lang(language)}


def list_flows(account_id: str, brand: Optional[str] = None) -> list[dict]:
    rows = _store().list_records(COLLECTION, account_id, where={"brand": brand} if brand else None, limit=500)
    return [public(r) for r in rows]


def get_flow(fid: str, account_id: str) -> Optional[dict]:
    return _store().get_record(COLLECTION, fid, account_id)


def save_flow(rec: dict, account_id: str) -> dict:
    rec = {k: v for k, v in rec.items() if k not in ("accountId", "updatedAt")}
    fid = rec.get("id") or new_id()
    rec.setdefault("created_at", _iso())
    rec.setdefault("status", "active" if rec.get("enabled", True) else "paused")
    rec.setdefault("stats", {"checked": 0, "comments": 0, "matched": 0, "replied": 0, "messaged": 0, "failed": 0})
    rec.setdefault("seen", {})
    out = _store().put_record(COLLECTION, fid, rec, account_id)
    return out


def delete_flow(fid: str, account_id: str) -> bool:
    return bool(_store().delete_record(COLLECTION, fid, account_id))


def public(rec: Optional[dict]) -> Optional[dict]:
    """A flow for the browser: everything but the seen-comment memory."""
    if not rec:
        return None
    out = {k: v for k, v in rec.items() if k not in ("seen", "accountId")}
    out["seen_count"] = len(rec.get("seen") or {})
    return out


# --------------------------------------------------------------------------- #
# The runner
# --------------------------------------------------------------------------- #
class _Permission(Exception):
    def __init__(self, scope: str, detail: str):
        super().__init__(detail)
        self.scope = scope


def _posts_for(flow: dict, account_id: str, now: datetime) -> list[dict]:
    """The live posts this flow watches: the one named, or every post published
    through the flow's connection in the last WATCH_DAYS days (newest first, 10 at most)."""
    s = _store()
    if flow.get("post_id"):
        p = s.get_record(POSTS, str(flow["post_id"]), account_id)
        return [p] if p and p.get("remote_id") and p.get("status") == "posted" else []
    rows = s.list_records(POSTS, account_id, where={"connection_id": flow.get("connection_id"), "status": "posted"}, limit=50)
    since = now - timedelta(days=WATCH_DAYS)
    out = []
    for r in rows:
        if not r.get("remote_id"):
            continue
        from .scheduler import _parse

        at = _parse(r.get("posted_at") or r.get("scheduled_for"))
        if at and at < since:
            continue
        out.append(r)
    return out[:10]


def _media_id(post: dict) -> str:
    """The id Graph wants for the comments edge: a Page post id (``PAGE_POST``) or the
    Instagram media id (the connector stores the media id as remote_id)."""
    return str(post.get("remote_id") or "")


def _comments(platform: str, post: dict, token: str, since: Optional[str]) -> list[dict]:
    mid = _media_id(post)
    if not mid:
        return []
    if platform == "instagram":
        res = graph.get(f"{mid}/comments", token, fields="id,text,username,timestamp,from", limit=MAX_COMMENTS)
        rows = [{"id": c.get("id"), "text": c.get("text") or "", "handle": c.get("username") or "",
                 "from_id": str((c.get("from") or {}).get("id") or ""), "at": c.get("timestamp")} for c in res.get("data") or []]
    else:
        params = {"fields": "id,message,from,created_time", "filter": "toplevel", "order": "reverse_chronological",
                  "limit": MAX_COMMENTS}
        if since:
            params["since"] = since
        res = graph.get(f"{mid}/comments", token, **params)
        rows = [{"id": c.get("id"), "text": c.get("message") or "", "handle": (c.get("from") or {}).get("name") or "",
                 "from_id": str((c.get("from") or {}).get("id") or ""), "at": c.get("created_time")} for c in res.get("data") or []]
    return [r for r in rows if r.get("id")]


def _reply(platform: str, comment_id: str, token: str, text: str) -> dict:
    if platform == "instagram":
        return graph.post(f"{comment_id}/replies", token, message=text[:2200])
    return graph.post(f"{comment_id}/comments", token, message=text[:8000])


def _private_reply(platform: str, target: str, comment_id: str, token: str, flow: dict) -> dict:
    """One private message to the commenter. Facebook gets a button template when the
    flow has a link button; Instagram gets text with the link in it."""
    import json as _json

    text = str(flow.get("dm_message") or "")[:LIMITS["message"]]
    url = str(flow.get("url") or "").strip()
    if platform == "meta" and flow.get("link_mode", "button") == "button" and _is_http(url):
        message = {"attachment": {"type": "template", "payload": {
            "template_type": "button", "text": text,
            "buttons": [{"type": "web_url", "url": url, "title": str(flow.get("dm_button") or "Open")[:LIMITS["button"]]}]}}}
    else:
        if _is_http(url) and url not in text and flow.get("link_mode", "button") == "button":
            text = f"{text}\n\n{url}"[:LIMITS["message"] + 2048]
        message = {"text": text}
    return graph.post(f"{target}/messages", token, recipient=_json.dumps({"comment_id": comment_id}),
                      message=_json.dumps(message), messaging_type="RESPONSE")


def _mention(platform: str, c: dict) -> str:
    h = str(c.get("handle") or "").strip()
    if platform == "instagram":
        return f"@{h}" if h and not h.startswith("@") else h
    return h


def _permission_error(e: graph.GraphError, step: str, platform: str) -> Optional[_Permission]:
    if e.kind in ("permission", "auth") or e.code in (10, 200, 230, 3) or "permission" in str(e).lower():
        return _Permission(", ".join(NEED[platform][step]), str(e)[:200])
    return None


def run_flow(flow: dict, account_id: str, *, now: Optional[datetime] = None, force: bool = False) -> dict:
    """Check one flow: read new comments on its posts, answer the matching ones. Returns
    the updated record. Never raises."""
    from . import connections as _conn

    now = now or _now()
    stats = dict(flow.get("stats") or {})
    seen = dict(flow.get("seen") or {})
    conn = _conn.get_by_id(str(flow.get("connection_id") or ""), account_id)
    changes: dict = {"last_checked": _iso(now)}
    if not conn or not conn.get("token"):
        changes.update(status="needs_reconnect", last_error="the account is no longer connected")
        return save_flow({**flow, **changes, "stats": stats, "seen": seen}, account_id)
    plat = str(conn.get("platform") or "")
    token, target = conn["token"], str(conn.get("target") or "")
    stats["checked"] = int(stats.get("checked") or 0) + 1
    kws = list(flow.get("keywords") or [])
    replies = [r for r in (flow.get("replies") or []) if str(r).strip()]
    handled = 0
    try:
        for post in _posts_for(flow, account_id, now):
            since = None if force else flow.get("since", {}).get(str(post.get("id")))
            try:
                comments = _comments(plat, post, token, since)
            except graph.GraphError as e:
                pe = _permission_error(e, "read", plat)
                if pe:
                    raise pe
                raise
            newest = None
            for c in comments:
                cid = str(c["id"])
                if cid in seen or (target and c.get("from_id") == target):
                    continue
                stats["comments"] = int(stats.get("comments") or 0) + 1
                hit = matches(c.get("text") or "", kws)
                seen[cid] = _iso(now)
                if newest is None:
                    newest = c.get("at")
                if not hit:
                    continue
                stats["matched"] = int(stats.get("matched") or 0) + 1
                if flow.get("public_reply", True) and replies:
                    text = replies[(int(stats["matched"]) - 1) % len(replies)]
                    text = _PLACEHOLDER.sub(_mention(plat, c), text)
                    try:
                        _reply(plat, cid, token, text)
                        stats["replied"] = int(stats.get("replied") or 0) + 1
                    except graph.GraphError as e:
                        pe = _permission_error(e, "reply", plat)
                        if pe:
                            raise pe
                        stats["failed"] = int(stats.get("failed") or 0) + 1
                        changes["last_error"] = str(e)[:200]
                try:
                    _private_reply(plat, target, cid, token, flow)
                    stats["messaged"] = int(stats.get("messaged") or 0) + 1
                except graph.GraphError as e:
                    pe = _permission_error(e, "dm", plat)
                    if pe:
                        raise pe
                    stats["failed"] = int(stats.get("failed") or 0) + 1
                    changes["last_error"] = str(e)[:200]
                handled += 1
                if handled >= MAX_COMMENTS:
                    break
            if newest and plat == "meta":
                changes.setdefault("since", dict(flow.get("since") or {}))[str(post.get("id"))] = newest
            if handled >= MAX_COMMENTS:
                break
        changes.setdefault("status", "active" if flow.get("enabled", True) else "paused")
        if "last_error" not in changes:
            changes["last_error"] = None
    except _Permission as pe:
        changes.update(status="needs_permission", missing_permission=pe.scope, last_error=str(pe))
    except graph.GraphError as e:
        changes.update(last_error=str(e)[:200])
    except Exception as e:                                   # network: try again next tick
        _log.warning("comment-to-dm flow %s: %s", flow.get("id"), type(e).__name__)
        changes.update(last_error=f"could not reach the network ({type(e).__name__})")
    if len(seen) > SEEN_CAP:                                  # keep the newest
        seen = dict(sorted(seen.items(), key=lambda kv: kv[1])[-SEEN_CAP:])
    return save_flow({**flow, **changes, "stats": stats, "seen": seen}, account_id)


def run_due(now: Optional[datetime] = None, *, limit: int = MAX_FLOWS_PER_RUN, deadline: Optional[float] = None) -> dict:
    """The cron entry (``POST /publish/run-due``): check the enabled flows not checked in
    POLL_INTERVAL_S, across accounts, at most ``limit`` a run."""
    now = now or _now()
    out = {"checked": 0, "matched": 0, "messaged": 0, "paused": 0}
    try:
        rows = _store().list_all_records(COLLECTION, where={"enabled": True}, limit=1000)
    except Exception as e:
        _log.warning("comment-to-dm flows unavailable: %s", type(e).__name__)
        return out
    from .scheduler import _parse

    for r in rows:
        if out["checked"] >= limit or (deadline is not None and time.time() >= deadline):
            break
        if r.get("status") in ("needs_permission", "needs_reconnect"):
            out["paused"] += 1
            continue
        last = _parse(r.get("last_checked"))
        if last and (now - last).total_seconds() < POLL_INTERVAL_S:
            continue
        before = dict(r.get("stats") or {})
        after = run_flow(r, r.get("accountId") or "default", now=now)
        st = after.get("stats") or {}
        out["checked"] += 1
        out["matched"] += int(st.get("matched") or 0) - int(before.get("matched") or 0)
        out["messaged"] += int(st.get("messaged") or 0) - int(before.get("messaged") or 0)
        if after.get("status") == "needs_permission":
            out["paused"] += 1
    return out
