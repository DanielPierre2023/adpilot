"""The "find out more" line.

A post that carries media cannot show a link card: Facebook's ``/photos`` and ``/videos``
endpoints have no ``link`` field, Instagram captions take no link at all, LinkedIn and X
image posts drop the card. So the website link goes INTO the caption, on its own line,
behind a short call to action in the brand's language (EN/RO/EL/FR/DE). The link is the
variant's landing page, else the brand's default landing page, else the brand's site.

The line is never added twice (the caption already naming the link's host counts as
"has it"), never when it would push the caption over the network's limit, and never to
a post without media (a text post carries the link as a proper link card instead).
"""
from __future__ import annotations

import hashlib
from typing import Optional
from urllib.parse import urlparse

LINES: dict[str, list[str]] = {
    "en": ["👉 Find out more: {url}", "👉 The full story is here: {url}", "👉 Read on at {url}"],
    "ro": ["👉 Află mai multe aici: {url}", "👉 Povestea completă, pe {url}", "👉 Citește mai departe: {url}"],
    "el": ["👉 Μάθετε περισσότερα εδώ: {url}", "👉 Όλη η ιστορία εδώ: {url}", "👉 Διαβάστε περισσότερα: {url}"],
    "fr": ["👉 Pour en savoir plus : {url}", "👉 Toute l'histoire ici : {url}", "👉 La suite sur {url}"],
    "de": ["👉 Mehr dazu hier: {url}", "👉 Die ganze Geschichte: {url}", "👉 Weiterlesen auf {url}"],
}


def _host(url: str) -> str:
    try:
        h = (urlparse(url.strip()).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _is_http(url: Optional[str]) -> bool:
    if not url:
        return False
    try:
        u = urlparse(url.strip())
    except ValueError:
        return False
    return u.scheme in ("http", "https") and bool(u.hostname) and not u.username and not u.password


def language_of(brand) -> str:
    """The brand's primary language code when a line exists for it, else ``en``."""
    langs = getattr(brand, "languages", None) or []
    code = (str(langs[0]) if langs else "en").split("-")[0].lower()
    return code if code in LINES else "en"


def link_for(link: Optional[str], brand) -> Optional[str]:
    """The link the line points at: the given one, else the brand's landing page/site."""
    for cand in (link, getattr(brand, "default_landing_url", None), getattr(brand, "url", None)):
        if _is_http(cand):
            return str(cand).strip()
    return None


def has_link(caption: str, link: str) -> bool:
    host = _host(link)
    return bool(host) and host in (caption or "").lower()


def line(link: str, language: str) -> str:
    """One of the language's lines, picked by the link so a brand always gets the same one."""
    opts = LINES.get(language) or LINES["en"]
    i = int(hashlib.sha256(link.encode("utf-8")).hexdigest(), 16) % len(opts)
    return opts[i].format(url=link)


def apply(caption: Optional[str], link: Optional[str], language: str = "en", *,
          caption_max: Optional[int] = None) -> str:
    """``caption`` with the line appended; unchanged when there is no usable link, the
    caption already names the link's host, or the limit would be exceeded."""
    cap = str(caption or "")
    if not _is_http(link):
        return cap
    link = str(link).strip()
    if has_link(cap, link):
        return cap
    body = cap.rstrip()
    out = f"{body}\n\n{line(link, language)}" if body else line(link, language)
    if caption_max and len(out) > caption_max:
        return cap
    return out
