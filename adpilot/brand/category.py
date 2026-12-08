"""Category / product depth — Phase 2.

When you generate for one of a brand's sections (Cyprus Lifestyle -> Property,
Escapes, The Saturday Letter), the creative director should read THAT section's
own page, not just the homepage. This finds the on-site page whose link best
matches the chosen category and returns a short readable brief from it.

Best-effort and cached: a miss (no matching link, page won't load) just returns
None and the director falls back to the brand-level brief, so generation never
blocks on it.
"""
from __future__ import annotations

import re
import time
from typing import Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .extractor import _get, _visible_text

_STOP = set(
    "the a an and or of to for in on with your you our we is are be this that "
    "home about more read all new get make it as at by from guides guide amp".split()
)

# url -> (expires_at, brief)
_cache: dict[str, tuple[float, Optional[str]]] = {}
_TTL = 1800.0  # 30 min


def _tokens(s: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]{3,}", (s or "").lower()) if w not in _STOP}


def _best_link(soup: BeautifulSoup, base_url: str, category: str) -> Optional[str]:
    """The href whose link text / path best overlaps the category label."""
    want = _tokens(category)
    if not want:
        return None
    best, best_score = None, 0.0
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.lower().startswith(("mailto:", "tel:", "#", "javascript:")):
            continue
        text = a.get_text(" ", strip=True) or ""
        hay = _tokens(text) | _tokens(href.replace("/", " ").replace("-", " "))
        if not hay:
            continue
        overlap = len(want & hay)
        if not overlap:
            continue
        # score: how much of the category label the link covers, text slightly
        # favoured over a path-only match.
        score = overlap / len(want) + (0.15 if _tokens(text) & want else 0.0)
        if score > best_score:
            best, best_score = urljoin(base_url, href), score
    # require a real match (at least half the label's words, or a strong single hit)
    return best if best_score >= 0.5 else None


def category_brief(brand_url: Optional[str], category: Optional[str], *, timeout: int = 12) -> Optional[str]:
    """Readable text from the brand's own page for `category`, or None.

    `category == 'Brand'` (the whole-brand tab) returns None on purpose — there's
    no single sub-page to read."""
    if not brand_url or not category or category.strip().lower() in ("", "brand"):
        return None
    if not urlparse(brand_url).scheme:
        brand_url = "https://" + brand_url

    ck = f"{brand_url}::{category}".lower()
    hit = _cache.get(ck)
    if hit and hit[0] > time.time():
        return hit[1]

    brief: Optional[str] = None
    try:
        resp = _get(brand_url, timeout=timeout)
        resp.raise_for_status()
        home = BeautifulSoup(resp.text, "html.parser")
        target = _best_link(home, str(resp.url), category)
        if target and target.rstrip("/") != str(resp.url).rstrip("/"):
            r = _get(target, timeout=timeout)
            if r.ok:
                brief = _visible_text(BeautifulSoup(r.text, "html.parser"), limit=3000)
        if not brief:
            # no dedicated page — fall back to the homepage text, still better
            # than nothing for grounding the category copy.
            brief = _visible_text(home, limit=2000)
    except Exception:
        brief = None

    _cache[ck] = (time.time() + _TTL, brief)
    return brief


_url_cache: dict[str, tuple[float, Optional[str]]] = {}


def category_url(brand_url: Optional[str], category: Optional[str], *, timeout: int = 12) -> Optional[str]:
    """The on-site URL for `category` (so an ad links to that section / newsletter),
    or None. Cached; never raises."""
    if not brand_url or not category or category.strip().lower() in ("", "brand"):
        return None
    if not urlparse(brand_url).scheme:
        brand_url = "https://" + brand_url
    ck = f"{brand_url}::{category}".lower()
    hit = _url_cache.get(ck)
    if hit and hit[0] > time.time():
        return hit[1]
    url = None
    try:
        resp = _get(brand_url, timeout=timeout)
        resp.raise_for_status()
        url = _best_link(BeautifulSoup(resp.text, "html.parser"), str(resp.url), category)
    except Exception:
        url = None
    _url_cache[ck] = (time.time() + _TTL, url)
    return url
