"""Brand extraction: turn a URL into a :class:`BrandProfile`.

This is AdPilot's version of "drop in your website, we learn your brand". It is
deliberately rule-based (fast, free, deterministic, no API key) and covers the
signals that actually matter for ad generation:

* name / tagline / description  -> from <title>, og:*, meta description
* colours                       -> theme-color, CSS variables, hex frequency,
                                   and (optionally) the dominant colour of the
                                   og:image sampled with Pillow
* fonts                         -> Google Fonts links + font-family declarations
* value props / products        -> H1/H2 headings and nav labels
* language                       -> <html lang>

An LLM refine pass (see ``providers.llm``) can polish the copy fields, but the
extractor stands on its own so the whole pipeline runs offline.
"""
from __future__ import annotations

import io
import re
from collections import Counter
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from ..models import BrandColor, BrandProfile, slugify

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 AdPilotBrandBot/1.0"
)
_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_CSSVAR_RE = re.compile(r"--[\w-]*(?:color|brand|primary|secondary|accent|bg|background|fg|text)[\w-]*\s*:\s*(#[0-9a-fA-F]{3,6})", re.I)
_FONT_RE = re.compile(r"font-family\s*:\s*([^;{}]+)", re.I)

_STOP = set(
    "the a an and or of to for in on with your you our we is are be this that "
    "home about contact more read all new get make your it as at by from".split()
)


# --------------------------------------------------------------------------- #
# Colour helpers
# --------------------------------------------------------------------------- #
def _to6(h: str) -> str:
    h = h.lstrip("#").lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h


def _rgb(h: str) -> tuple[int, int, int]:
    h = _to6(h).lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _luminance(h: str) -> float:
    r, g, b = _rgb(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _saturation(h: str) -> float:
    r, g, b = (c / 255 for c in _rgb(h))
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == 0:
        return 0.0
    return (mx - mn) / mx


def _is_greyish(h: str) -> bool:
    return _saturation(h) < 0.12


def _dominant_from_image(url: str, timeout: int = 10) -> Optional[str]:
    try:
        from PIL import Image

        resp = requests.get(url, headers={"User-Agent": _UA}, timeout=timeout)
        resp.raise_for_status()
        img = Image.open(io.BytesIO(resp.content)).convert("RGB")
        img = img.resize((80, 80))
        # quantize to a small palette and take the most common non-extreme colour
        q = img.quantize(colors=8, method=Image.Quantize.FASTOCTREE).convert("RGB")
        counts = Counter(q.getdata())
        for (r, g, b), _ in counts.most_common():
            hexv = "#%02x%02x%02x" % (r, g, b)
            if 20 < _luminance(hexv) < 235 and not _is_greyish(hexv):
                return hexv
        # fall back to the single most common colour
        (r, g, b), _ = counts.most_common(1)[0]
        return "#%02x%02x%02x" % (r, g, b)
    except Exception:
        return None


def _assign_palette(hexes: list[str], theme_color: Optional[str], og_color: Optional[str]) -> list[BrandColor]:
    """Turn a bag of candidate hex codes into role-tagged brand colours."""
    uniq: list[str] = []
    seen = set()
    for h in ([theme_color, og_color] + hexes):
        if not h:
            continue
        h6 = _to6(h)
        if h6 not in seen:
            seen.add(h6)
            uniq.append(h6)

    if not uniq:
        return []

    colourful = sorted([h for h in uniq if not _is_greyish(h)], key=_saturation, reverse=True)
    darks = sorted([h for h in uniq if _luminance(h) < 60], key=_luminance)
    lights = sorted([h for h in uniq if _luminance(h) > 200], key=_luminance, reverse=True)

    palette: list[BrandColor] = []
    if colourful:
        palette.append(BrandColor(hex=colourful[0], role="primary"))
    if len(colourful) > 1:
        palette.append(BrandColor(hex=colourful[1], role="secondary"))
    if len(colourful) > 2:
        palette.append(BrandColor(hex=colourful[2], role="accent"))
    palette.append(BrandColor(hex=(darks[0] if darks else "#0b1120"), role="bg"))
    palette.append(BrandColor(hex=(lights[0] if lights else "#ffffff"), role="fg"))
    return palette


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #
def _meta(soup: BeautifulSoup, **attrs) -> Optional[str]:
    tag = soup.find("meta", attrs=attrs)
    if tag and tag.get("content"):
        return tag["content"].strip()
    return None


def _keywords_from_text(texts: list[str], limit: int = 10) -> list[str]:
    words = Counter()
    for t in texts:
        for w in re.findall(r"[a-zA-Z][a-zA-Z\-]{3,}", (t or "").lower()):
            if w not in _STOP:
                words[w] += 1
    return [w for w, _ in words.most_common(limit)]


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #
def extract_brand(url: str, *, sample_image: bool = True, timeout: int = 15) -> BrandProfile:
    if not urlparse(url).scheme:
        url = "https://" + url

    resp = requests.get(url, headers={"User-Agent": _UA}, timeout=timeout)
    resp.raise_for_status()
    final_url = resp.url
    soup = BeautifulSoup(resp.text, "html.parser")
    html = resp.text

    # --- name / tagline / description ------------------------------------- #
    site_name = _meta(soup, property="og:site_name")
    title = (soup.title.string.strip() if soup.title and soup.title.string else "") or ""
    og_title = _meta(soup, property="og:title") or ""
    name = site_name or re.split(r"[|\-–—:]", title)[0].strip() or og_title or urlparse(final_url).netloc

    description = (
        _meta(soup, attrs={"name": "description"})
        or _meta(soup, property="og:description")
        or ""
    )
    h1 = soup.find("h1")
    tagline = (h1.get_text(" ", strip=True) if h1 else "") or og_title

    # --- headings -> value props / products ------------------------------- #
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2"])]
    headings = [h for h in headings if 6 <= len(h) <= 90][:12]
    value_props = headings[:6]

    nav_labels = []
    for nav in soup.find_all("nav"):
        for a in nav.find_all("a"):
            t = a.get_text(" ", strip=True)
            if t and 2 <= len(t) <= 24:
                nav_labels.append(t)
    products = list(dict.fromkeys(nav_labels))[:8]

    # --- colours ---------------------------------------------------------- #
    theme_color = _meta(soup, attrs={"name": "theme-color"})
    cssvar_hexes = _CSSVAR_RE.findall(html)
    all_hexes = Counter(_to6(h) for h in _HEX_RE.findall(html))
    # prefer CSS-variable colours, then most frequent, ignoring pure black/white noise
    ranked = [h for h, _ in all_hexes.most_common(40)]
    candidate_hexes = list(dict.fromkeys([_to6(h) for h in cssvar_hexes] + ranked))

    og_image = _meta(soup, property="og:image")
    if og_image:
        og_image = urljoin(final_url, og_image)
    og_color = _dominant_from_image(og_image) if (sample_image and og_image) else None
    colors = _assign_palette(candidate_hexes, theme_color, og_color)

    # --- fonts ------------------------------------------------------------ #
    fonts: list[str] = []
    for link in soup.find_all("link", href=True):
        if "fonts.googleapis.com" in link["href"]:
            for fam in re.findall(r"family=([^:&]+)", link["href"]):
                fonts.append(fam.replace("+", " "))
    for decl in _FONT_RE.findall(html)[:20]:
        first = decl.split(",")[0].strip().strip("'\"")
        if first and first.lower() not in {"inherit", "sans-serif", "serif", "monospace"}:
            fonts.append(first)
    fonts = list(dict.fromkeys(fonts))[:4]

    # --- logo ------------------------------------------------------------- #
    logo_url = None
    for img in soup.find_all("img"):
        hint = " ".join(filter(None, [img.get("class") and " ".join(img["class"]), img.get("alt", ""), img.get("src", "")])).lower()
        if "logo" in hint and img.get("src"):
            logo_url = urljoin(final_url, img["src"])
            break

    # --- language --------------------------------------------------------- #
    lang = (soup.html.get("lang") if soup.html and soup.html.get("lang") else "en").split("-")[0]

    keywords = _keywords_from_text([description, tagline] + headings)

    return BrandProfile(
        slug=slugify(name),
        name=name,
        url=final_url,
        tagline=tagline or None,
        description=description or None,
        audience=None,
        tone=[],
        value_props=value_props,
        products=products,
        keywords=keywords,
        colors=colors,
        fonts=fonts,
        logo_url=logo_url,
        hero_image_url=og_image,
        languages=[lang],
        default_landing_url=final_url,
    )
