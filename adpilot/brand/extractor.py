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
    if len(h) == 8:            # #rrggbbaa -> drop alpha
        h = h[:6]
    elif len(h) == 4:          # #rgba -> #rrggbb
        h = "".join(c * 2 for c in h[:3])
    elif len(h) == 3:          # #rgb -> #rrggbb
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or any(c not in "0123456789abcdef" for c in h):
        raise ValueError(f"bad hex colour: {h!r}")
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
# Stronger colour extraction — read the real design system, not raw frequency
# --------------------------------------------------------------------------- #
def _fetch_css(soup: BeautifulSoup, base_url: str, timeout: int = 6, max_files: int = 4, cap: int = 180000) -> str:
    """Pull the site's actual stylesheets + inline <style> so we see where brand
    colours are really defined (CSS variables, button/header/link colours)."""
    chunks: list[str] = []
    for link in soup.find_all("link", href=True):
        rels = [r.lower() for r in (link.get("rel") or [])]
        href = link["href"]
        if "stylesheet" not in rels and not href.lower().split("?")[0].endswith(".css"):
            continue
        try:
            r = requests.get(urljoin(base_url, href), headers={"User-Agent": _UA}, timeout=timeout)
            if r.ok and r.text:
                chunks.append(r.text[:cap])
        except Exception:
            pass
        if len(chunks) >= max_files:
            break
    for st in soup.find_all("style"):
        chunks.append(st.get_text()[:cap])
    return "\n".join(chunks)


def _candidate_colors(blob: str, soup: BeautifulSoup) -> dict:
    """Weighted hex candidates: theme-color and brand CSS variables rank highest,
    then colours applied to elements, then raw frequency as a weak tiebreaker."""
    weights: dict[str, float] = {}

    def add(h: str, w: float) -> None:
        try:
            h6 = _to6(h)
        except Exception:
            return
        weights[h6] = weights.get(h6, 0.0) + w

    tc = _meta(soup, attrs={"name": "theme-color"})
    if tc:
        m = _HEX_RE.search(tc)
        if m:
            add(m.group(0), 12)
    for m in re.finditer(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\b", blob):
        name = m.group(1).lower()
        add(m.group(2), 8 if re.search(r"primary|brand|accent|main|theme|secondary|cta|link|button", name) else 3)
    for m in re.finditer(r"(?:background(?:-color)?|[;{]\s*color|border(?:-color)?|fill|stroke)\s*:\s*(#[0-9a-fA-F]{3,8})\b", blob):
        add(m.group(1), 1.2)
    for h in _HEX_RE.findall(blob):
        add(h, 0.15)
    return weights


def _rank_palette(weights: dict, og_color: Optional[str] = None) -> list[BrandColor]:
    items = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    brand = [h for h, _ in items if not _is_greyish(h) and 22 < _luminance(h) < 235]
    primary = brand[0] if brand else (og_color or "#2bb3c0")
    accent = None
    for h in brand[1:]:
        if _to6(h) != _to6(primary) and abs(_luminance(h) - _luminance(primary)) > 8:
            accent = h
            break
    darks = sorted([h for h, _ in items if _luminance(h) < 55], key=_luminance)
    lights = sorted([h for h, _ in items if _luminance(h) > 210], key=_luminance, reverse=True)
    pal = [BrandColor(hex=primary, role="primary")]
    if accent:
        pal.append(BrandColor(hex=accent, role="accent"))
    pal.append(BrandColor(hex=(darks[0] if darks else "#0b1120"), role="bg"))
    pal.append(BrandColor(hex=(lights[0] if lights else "#ffffff"), role="fg"))
    return pal


def _llm_colors(data: dict) -> list[BrandColor]:
    """Turn the LLM's chosen palette into role-tagged BrandColors (validated)."""
    c = data.get("colors") if isinstance(data, dict) else None
    if not isinstance(c, dict):
        return []
    out: list[BrandColor] = []
    for role, key in (("primary", "primary"), ("accent", "accent"), ("bg", "background"), ("fg", "text")):
        v = c.get(key)
        if isinstance(v, str) and _HEX_RE.match(v.strip()):
            out.append(BrandColor(hex=_to6(v.strip()), role=role))
    return out


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #
def _meta(soup: BeautifulSoup, **attrs) -> Optional[str]:
    # allow both _meta(soup, property="og:x") and _meta(soup, attrs={"name": "x"})
    if "attrs" in attrs and isinstance(attrs["attrs"], dict):
        attrs = attrs["attrs"]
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
# LLM marketing analysis — read the site like a strategist, fill rich fields
# --------------------------------------------------------------------------- #
def _visible_text(soup: BeautifulSoup, limit: int = 6000) -> str:
    """Readable content text for the LLM: title, meta, headings, list items, paragraphs."""
    s = BeautifulSoup(str(soup), "html.parser")
    for tag in s(["script", "style", "noscript", "svg", "header", "footer"]):
        tag.decompose()
    parts: list[str] = []
    if s.title and s.title.string:
        parts.append("TITLE: " + s.title.string.strip())
    desc = _meta(s, attrs={"name": "description"}) or _meta(s, property="og:description")
    if desc:
        parts.append("META: " + desc)
    for tag in s.find_all(["h1", "h2", "h3", "li", "p"]):
        t = tag.get_text(" ", strip=True)
        if t and len(t) > 2:
            parts.append(t)
    return "\n".join(dict.fromkeys(parts))[:limit]


_ANALYZE_SYSTEM = (
    "You are a senior brand strategist and direct-response performance marketer. "
    "You study a company's website and produce a precise, usable brand brief for generating ads. "
    "Be specific and concrete to THIS company — never generic filler. Ground every point in the "
    "content provided; make sensible inferences but do not invent facts."
)


def _llm_analyze(site_text: str, name: str, url: str, router,
                 candidate_hexes: Optional[list] = None) -> Optional[dict]:
    if not site_text.strip():
        return None
    cands = ", ".join(candidate_hexes or []) or "(none detected)"
    user = f"""Analyze this company from its website and return a brand brief for ad generation.

COMPANY: {name}
URL: {url}

CANDIDATE BRAND COLOURS found on the site (hex, most prominent first):
{cands}

WEBSITE CONTENT:
\"\"\"
{site_text}
\"\"\"

Return ONLY JSON with exactly these keys:
{{
  "description": "1-2 sentences: what the company actually does and for whom",
  "tagline": "a short brand tagline, <= 8 words",
  "audience": "the ideal customer, specific",
  "tone": ["3-5 adjectives for the brand voice"],
  "value_props": ["4-6 SPECIFIC benefits/differentiators, concrete to this company"],
  "products": ["the real products / services / sections they offer"],
  "keywords": ["6-10 ad-targeting keywords"],
  "notes": "copywriter guidance: what to emphasize, proof points, offers, claims/words to avoid",
  "colors": {{"primary": "#rrggbb", "accent": "#rrggbb", "background": "#rrggbb", "text": "#rrggbb"}}
}}
For "colors": choose the brand's REAL primary and accent from the candidate list (ignore plain grey/black/white that are just UI chrome); "background" should be the brand's dark shade (or its real page background) and "text" a high-contrast colour. Always valid #rrggbb hex."""
    try:
        data = router.chat_json(_ANALYZE_SYSTEM, user, max_tokens=1500)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #
def extract_brand(url: str, *, sample_image: bool = True, timeout: int = 15,
                  llm=None, use_llm: bool = True) -> BrandProfile:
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

    # --- colours (from the real design system: stylesheets, CSS vars, theme) --- #
    css_blob = html + "\n" + _fetch_css(soup, final_url)
    weights = _candidate_colors(css_blob, soup)
    og_image = _meta(soup, property="og:image")
    if og_image:
        og_image = urljoin(final_url, og_image)
    og_color = _dominant_from_image(og_image) if (sample_image and og_image) else None
    if og_color:
        weights[_to6(og_color)] = weights.get(_to6(og_color), 0.0) + 4
    colors = _rank_palette(weights, og_color)
    _color_candidates = [h for h, _ in sorted(weights.items(), key=lambda kv: kv[1], reverse=True)][:12]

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
    if not logo_url:
        # fall back to the apple-touch-icon / favicon — usually the logo mark
        apple = icon = None
        for link in soup.find_all("link", href=True):
            rels = " ".join(link.get("rel") or []).lower()
            if "apple-touch-icon" in rels and not apple:
                apple = link["href"]
            elif ("icon" in rels or "mask-icon" in rels) and not icon:
                icon = link["href"]
        if apple or icon:
            logo_url = urljoin(final_url, apple or icon)

    # --- language --------------------------------------------------------- #
    lang = (soup.html.get("lang") if soup.html and soup.html.get("lang") else "en").split("-")[0]

    keywords = _keywords_from_text([description, tagline] + headings)
    audience: Optional[str] = None
    tone: list[str] = []
    notes: Optional[str] = None

    # --- LLM marketing analysis: rich, company-specific fields ------------- #
    if use_llm:
        try:
            from ..providers.llm import get_llm

            router = llm if llm is not None else get_llm()
        except Exception:
            router = None
        if router is not None:
            data = _llm_analyze(_visible_text(soup), name, final_url, router, _color_candidates) or {}

            def _s(key, fb):
                v = data.get(key)
                return v.strip() if isinstance(v, str) and v.strip() else fb

            def _l(key, fb):
                v = data.get(key)
                return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) and v else fb

            description = _s("description", description)
            tagline = _s("tagline", tagline)
            audience = _s("audience", None)
            tone = _l("tone", [])
            value_props = _l("value_props", value_props)
            products = _l("products", products)
            keywords = _l("keywords", keywords)
            notes = _s("notes", None)
            llm_pal = _llm_colors(data)
            if llm_pal:
                colors = llm_pal

    return BrandProfile(
        slug=slugify(name),
        name=name,
        url=final_url,
        tagline=tagline or None,
        description=description or None,
        audience=audience,
        tone=tone,
        value_props=value_props,
        products=products,
        keywords=keywords,
        colors=colors,
        fonts=fonts,
        logo_url=logo_url,
        hero_image_url=og_image,
        languages=[lang],
        default_landing_url=final_url,
        notes=notes,
    )
