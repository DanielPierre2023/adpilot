"""The Facebook LINK POST: the picture with the link card under it (domain, headline,
description) and a button, the unit every agency publishes for a campaign.

Facts (Meta Graph API v27, Page Feed reference, checked 2026-12-17):

* ``POST /{page}/feed`` with ``link`` publishes a link page post: Facebook renders a
  link card under the message (picture, domain, title, description). A PHOTO post
  (``/{page}/photos``) never shows a card or a button, whatever its caption says.
* ``picture`` (the card picture), ``name`` (headline) and ``description`` override the
  card ("custom link page post") only when the posting Page OWNS the link: the link's
  domain is verified for the Page's business in Meta Business Manager (Brand Safety
  and Suitability, Domains). Ownership is read on the URL node:
  ``GET /?id=<url>&fields=ownership_permissions{can_customize_link_posts}`` and the
  reference says to call it before posting a new link (it also scrapes the page).
  Without ownership the custom fields are refused, so they are only sent when the
  check says yes; the card then shows the website's own preview picture and title.
* ``call_to_action`` ``{"type": T, "value": {"link": url}}`` adds the button.

``cta_type`` maps the ad's button label (EN/RO/EL/FR/DE) or the campaign objective to
a Facebook button type; ``build`` makes the card fields; ``can_customize`` asks
Facebook whether the Page may customise the card (cached an hour per Page + domain
for the studio preview, never for the publish itself, which asks every time).
"""
from __future__ import annotations

import logging
import re
import threading
import time
from typing import Optional

from . import graph
from .link_line import _host, _is_http

_log = logging.getLogger("adpilot.publish.link_card")

NAME_MAX = 100
DESCRIPTION_MAX = 200
DEFAULT_TYPE = "LEARN_MORE"

# Facebook button types organic link page posts take, by the words of the ad's label.
# Longer, more specific phrases first; a label that matches nothing is "Learn more".
_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("SUBSCRIBE", ("subscribe", "abonează", "aboneaza", "abonare", "εγγραφείτε στο", "συνδρομ",
                   "abonnez", "abonne", "abonnier", "abo ")),
    ("SIGN_UP", ("sign up", "signup", "register", "join", "înscrie", "inscrie", "înregistr", "inregistr",
                 "creează cont", "εγγραφ", "εγγραφείτε", "inscrivez", "inscris", "rejoignez", "anmeld",
                 "registrier", "jetzt mitmachen", "konto erstellen")),
    ("SHOP_NOW", ("shop", "buy", "order", "purchase", "cumpără", "cumpara", "comandă", "comanda", "magazin",
                  "αγορ", "παραγγ", "achet", "command", "boutique", "kauf", "bestell", "shoppen")),
    ("DOWNLOAD", ("download", "descarcă", "descarca", "κατεβάσ", "κατέβασ", "λήψη", "télécharg", "telecharg",
                  "herunterlad", "download")),
    ("BOOK_TRAVEL", ("book", "reserve", "rezervă", "rezerva", "programează", "programeaza", "κράτηση", "κλείσ",
                     "réserv", "reserv", "buch", "termin")),
    ("GET_QUOTE", ("quote", "estimate", "ofertă", "oferta", "deviz", "προσφορά", "devis", "angebot")),
    ("WATCH_MORE", ("watch", "urmărește", "urmareste", "vizionează", "δείτε το βίντεο", "παρακολουθ", "regard",
                    "visionn", "ansehen", "anschauen", "schau")),
]
_OBJECTIVE_TYPE = {"subscriptions": "SUBSCRIBE", "app_installs": "DOWNLOAD", "sales": "SHOP_NOW",
                   "leads": "SIGN_UP", "traffic": "LEARN_MORE", "awareness": "LEARN_MORE",
                   "engagement": "LEARN_MORE"}
TYPES = ("LEARN_MORE", "SIGN_UP", "SHOP_NOW", "SUBSCRIBE", "DOWNLOAD", "BOOK_TRAVEL", "GET_QUOTE", "WATCH_MORE")
_WS = re.compile(r"\s+")
# a keyword matches at the start of a word only ("order" never matches "anfordern")
_PATTERNS = [(typ, re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w.strip()) for w in words) + ")", re.I))
             for typ, words in _KEYWORDS]


def cta_type(cta: Optional[str] = None, objective: Optional[str] = None) -> str:
    """The Facebook button type for the ad's own label (any of the five studio
    languages), else for the campaign objective, else LEARN_MORE."""
    label = _WS.sub(" ", str(cta or "")).strip().lower()
    if label:
        for typ, pat in _PATTERNS:
            if pat.search(label):
                return typ
    return _OBJECTIVE_TYPE.get(str(objective or "").strip().lower(), DEFAULT_TYPE)


def _clip(text: Optional[str], n: int) -> str:
    s = _WS.sub(" ", str(text or "")).strip()
    if len(s) <= n:
        return s
    cut = s[: n - 1]
    if " " in cut[n // 2:]:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:-") + "…"


def _paragraphs(caption: Optional[str]) -> list[str]:
    parts = [p.strip() for p in re.split(r"\n\s*\n|\n", str(caption or ""))]
    return [p for p in parts if p and not p.lstrip().startswith("#") and not p.lstrip().startswith("👉")]


def build(link: Optional[str], brand, *, caption: str = "", headline: Optional[str] = None,
          description: Optional[str] = None, cta: Optional[str] = None,
          objective: Optional[str] = None) -> Optional[dict]:
    """The card: ``{"link", "domain", "name", "description", "cta_type"}``, or None
    without an http(s) link. The headline is the ad's headline, else the caption's
    first line, else the brand name; the description the given one, else the caption's
    second paragraph, else the brand tagline."""
    if not _is_http(link):
        return None
    paras = _paragraphs(caption)
    name = _clip(headline or (paras[0] if paras else "") or getattr(brand, "name", "") or _host(link), NAME_MAX)
    desc = _clip(description or (paras[1] if len(paras) > 1 else "") or getattr(brand, "tagline", "") or "",
                 DESCRIPTION_MAX)
    return {"link": str(link).strip(), "domain": _host(str(link)), "name": name, "description": desc,
            "cta_type": cta_type(cta, objective)}


# --------------------------------------------------------------------------- #
# Link ownership (domain verified for the Page's business)
# --------------------------------------------------------------------------- #
_TTL_S = 3600
_cache: dict = {}
_lock = threading.Lock()


def _ask(link: str, token: str) -> tuple[Optional[bool], str]:
    try:
        res = graph.get_root(token, id=str(link).strip(), fields="ownership_permissions{can_customize_link_posts}")
    except graph.GraphError as e:
        _log.info("link ownership check failed: %s", str(e)[:120])
        return None, str(e)[:200]
    perms = res.get("ownership_permissions") if isinstance(res, dict) else None
    if not isinstance(perms, dict) or "can_customize_link_posts" not in perms:
        return False, "Facebook returned no ownership permissions for this link"
    if perms.get("can_customize_link_posts"):
        return True, ""
    return False, "Facebook says this Page does not own the link's domain"


_RESCRAPE_S = 600
_rescraped: dict = {}


def ask_ownership(link: str, token: str, *, rescrape: bool = False) -> tuple[Optional[bool], str]:
    """Ask Facebook whether the Page behind ``token`` may customise the card of
    ``link`` (picture, headline, description): ``(True, "")``, ``(False, why)`` or
    ``(None, why)`` when Facebook could not be asked (network, token). This is also the
    pre-scrape the reference asks for before a new link is posted.

    With ``rescrape`` a "no" is not taken at face value: Facebook's copy of the link
    may predate the domain verification, so the URL is re-scraped once
    (``POST /?id=<url>&scrape=true``, at most every ten minutes per link) and the
    question is asked again."""
    if not _is_http(link) or not token:
        return None, "no link or no Page token"
    val, why = _ask(link, token)
    if val is not False or not rescrape:
        return val, why
    key = str(link).strip()
    now = time.time()
    with _lock:
        if _rescraped.get(key, 0) > now - _RESCRAPE_S:
            return val, why
        _rescraped[key] = now
        if len(_rescraped) > 2000:
            for k in [k for k, t in _rescraped.items() if t <= now - _RESCRAPE_S][:1000]:
                _rescraped.pop(k, None)
    try:
        graph.post_root(token, id=key, scrape="true")
    except graph.GraphError as e:
        _log.info("link re-scrape failed: %s", str(e)[:120])
        return val, why
    again, why2 = _ask(link, token)
    return (again, why2) if again is not None else (val, why)


def can_customize(link: str, token: str) -> Optional[bool]:
    return ask_ownership(link, token)[0]


def can_customize_cached(link: str, token: str, page: str) -> tuple[Optional[bool], str]:
    """``ask_ownership`` remembered for an hour per Page and domain, but only when
    the answer is yes: a verified domain stays verified, while "not verified" is the
    state the user is busy changing in Business Manager, so it is asked again on every
    preview (debounced by the studio) and the first preview after verifying is right."""
    key = (str(page), _host(str(link or "")))
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and hit[1] > now:
            return hit[0], ""
    val, why = ask_ownership(link, token)
    if val is True:
        with _lock:
            _cache[key] = (val, now + _TTL_S)
            if len(_cache) > 2000:
                for k in [k for k, v in _cache.items() if v[1] <= now][:1000]:
                    _cache.pop(k, None)
    return val, why


def forget() -> None:
    with _lock:
        _cache.clear()
        _rescraped.clear()
