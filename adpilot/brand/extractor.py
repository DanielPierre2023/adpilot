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
* language(s)                   -> <html lang>, hreflang (HTML + sitemap), the
                                   language switcher in the rendered DOM, /ro probes
* logo                          -> <img> hint, rendered header, icons, /logo.svg,
                                   og:image (with ``logo_source`` saying which)

An LLM refine pass (see ``providers.llm``) can polish the copy fields, but the
extractor stands on its own so the whole pipeline runs offline.
"""
from __future__ import annotations

import io
import os
import re
from collections import Counter
from typing import Callable, Optional
from urllib.parse import urljoin, urlparse

from ..netguard import UnsafeURLError, safe_get  # SSRF-guarded fetch

import requests
from bs4 import BeautifulSoup

from ..models import BrandColor, BrandProfile, slugify
from ..providers.llm import chat_fast
from .structured import PAGE_BYTES, is_spa_shell, render_html   # rendered DOM for SPA shells

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def _browser_headers() -> dict:
    """Look like a real browser — a plain bot User-Agent (and the old
    'AdPilotBrandBot' tag) gets 403/429'd by WAFs like Cloudflare."""
    return {
        "User-Agent": _UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }


def _get(url: str, timeout: int = 15, tries: int = 2, deadline: Optional[float] = None):
    """GET with browser headers and ONE short backoff on throttle responses
    (429/503), which some sites return on the first automated hit. ``deadline``
    (seconds) bounds the whole call, retries included."""
    import time

    start = time.monotonic()
    budget = float(deadline) if deadline else None
    resp = None
    for i in range(max(1, min(int(tries), 3))):
        left = None if budget is None else budget - (time.monotonic() - start)
        if left is not None and left <= 0.5:
            break
        resp = safe_get(url, headers=_browser_headers(), timeout=timeout,
                        deadline=(left if left is not None else None))
        if resp.status_code in (429, 503) and i < tries - 1:
            time.sleep(1.0)
            continue
        break
    if resp is None:
        raise TimeoutError("fetch budget spent")
    return resp
_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-fA-F\w])")
_CSSVAR_RE = re.compile(r"--[\w-]*(?:color|brand|primary|secondary|accent|bg|background|fg|text)[\w-]*\s*:\s*(#[0-9a-fA-F]{3,6})", re.I)
_FONT_RE = re.compile(r"font-family\s*:\s*([^;{}]+)", re.I)
# any CSS colour token we can turn into hex: #hex, rgb(a)(), hsl(a)(), oklch(), oklab()
_COLOR_TOKEN = (r"(?:#[0-9a-fA-F]{3,8}(?![0-9a-fA-F\w])|rgba?\([^()]{4,60}\)|hsla?\([^()]{4,60}\)|"
                r"oklch\([^()]{4,60}\)|oklab\([^()]{4,60}\))")
_COLOR_TOKEN_RE = re.compile(_COLOR_TOKEN, re.I)
_VAR_DECL_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;}{]{1,80})")
_VAR_USE_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]{1,60}))?\)")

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


def _num(tok: str, scale: float = 1.0, pct_scale: float = 1.0) -> float:
    tok = tok.strip().lower()
    if tok in ("none", ""):
        return 0.0
    if tok.endswith("%"):
        return float(tok[:-1]) / 100.0 * pct_scale
    for unit, mult in (("deg", 1.0), ("grad", 0.9), ("rad", 57.29577951308232), ("turn", 360.0)):
        if tok.endswith(unit):
            return float(tok[: -len(unit)]) * mult
    return float(tok) * scale


def _hex_from_rgb01(r: float, g: float, b: float) -> str:
    c = [max(0, min(255, int(round(x * 255)))) for x in (r, g, b)]
    return "#%02x%02x%02x" % tuple(c)


def _hsl_to_rgb(h: float, s_: float, l_: float) -> tuple[float, float, float]:
    import colorsys

    return colorsys.hls_to_rgb((h % 360) / 360.0, max(0.0, min(1.0, l_)), max(0.0, min(1.0, s_)))


def _oklab_to_srgb(L: float, a: float, b: float) -> tuple[float, float, float]:
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )

    def gamma(x: float) -> float:
        x = max(0.0, min(1.0, x))
        return 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055

    return tuple(gamma(x) for x in lin)  # type: ignore[return-value]


def color_to_hex(token: str) -> Optional[str]:
    """#hex / rgb() / rgba() / hsl() / hsla() / oklch() / oklab() -> '#rrggbb'
    (alpha dropped). None for anything else (keywords, var(), gradients)."""
    import math

    t = (token or "").strip().lower()
    try:
        if t.startswith("#"):
            return _to6(t)
        m = re.fullmatch(r"(rgba?|hsla?|oklch|oklab)\(([^()]*)\)", t)
        if not m:
            return None
        fn, body = m.group(1), m.group(2)
        body = body.split("/")[0]
        parts = [p for p in re.split(r"[\s,]+", body.strip()) if p]
        if len(parts) < 3:
            return None
        p0, p1, p2 = parts[:3]
        if fn.startswith("rgb"):
            vals = [_num(p, 1 / 255.0, 1.0) for p in (p0, p1, p2)]
            return _hex_from_rgb01(*vals)
        if fn.startswith("hsl"):
            h = _num(p0)
            sat = _num(p1, 1 / 100.0, 1.0)
            light = _num(p2, 1 / 100.0, 1.0)
            return _hex_from_rgb01(*_hsl_to_rgb(h, sat, light))
        if fn == "oklch":
            L = _num(p0, 1.0, 1.0)
            if L > 1.0:                       # a bare number written as a percentage scale
                L = L / 100.0
            C = _num(p1, 1.0, 0.4)
            H = math.radians(_num(p2))
            return _hex_from_rgb01(*_oklab_to_srgb(L, C * math.cos(H), C * math.sin(H)))
        if fn == "oklab":
            L = _num(p0, 1.0, 1.0)
            if L > 1.0:
                L = L / 100.0
            return _hex_from_rgb01(*_oklab_to_srgb(L, _num(p1, 1.0, 0.4), _num(p2, 1.0, 0.4)))
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return None
    return None


def _resolve_vars(blob: str, depth: int = 3) -> tuple[dict, str]:
    """CSS custom properties ``--name: value`` (first declaration wins) and the
    blob with ``var(--name[, fallback])`` replaced by the resolved value, so a
    colour defined once as a variable counts everywhere it is used."""
    decls: dict[str, str] = {}
    for m in _VAR_DECL_RE.finditer(blob):
        decls.setdefault(m.group(1).lower(), m.group(2).strip())
    # Nested references multiply the size at every level; stop growing past a
    # fixed budget (the rest of the blob keeps its unresolved var() text).
    budget = [2 * len(blob) + 100_000]

    def sub(m):
        v = decls.get(m.group(1).lower())
        v = v if v is not None else (m.group(2) or "")
        grow = len(v) - len(m.group(0))
        if grow > 0:
            if budget[0] < grow:
                return m.group(0)
            budget[0] -= grow
        return v

    out = blob
    for _ in range(depth):
        if "var(" not in out or budget[0] <= 0:
            break
        new = _VAR_USE_RE.sub(sub, out)
        if new == out:
            break
        out = new
    resolved = {}
    for k, v in decls.items():
        vv = v
        for _ in range(depth):
            mm = _VAR_USE_RE.search(vv)
            if not mm:
                break
            vv = _VAR_USE_RE.sub(sub, vv)
        resolved[k] = vv
    return resolved, out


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

        from ..netguard import open_image_bytes

        resp = safe_get(url, headers=_browser_headers(), timeout=timeout, max_bytes=8_000_000)
        resp.raise_for_status()
        img = open_image_bytes(resp.content, mode="RGB")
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
def _fetch_css(soup: BeautifulSoup, base_url: str, timeout: int = 6, max_files: int = 8,
               cap: int = 400000, total_cap: int = 1_500_000) -> str:
    """Pull the site's actual stylesheets + inline <style> so we see where brand
    colours are really defined (CSS variables, button/header/link colours).
    Stylesheets on the same site come first; the total is bounded."""
    from .urls import same_site

    chunks: list[str] = []
    total = 0
    links = []
    for link in soup.find_all("link", href=True):
        rels = [r.lower() for r in (link.get("rel") or [])]
        href = link["href"]
        if "stylesheet" not in rels and not href.lower().split("?")[0].endswith(".css"):
            continue
        full = urljoin(base_url, href)
        links.append((0 if same_site(full, base_url) else 1, full))
    links.sort(key=lambda t: t[0])
    fetched = 0
    for _, full in links:
        if fetched >= max_files or total >= total_cap:
            break
        fetched += 1
        try:
            r = safe_get(full, headers=_browser_headers(), timeout=timeout, max_bytes=cap)
            if r.ok and r.text:
                chunk = r.text[:cap]
                chunks.append(chunk)
                total += len(chunk)
        except Exception:
            pass
    for st in soup.find_all("style"):
        chunks.append(st.get_text()[:cap])
    return "\n".join(chunks)[:total_cap + 200000]


def _candidate_colors(blob: str, soup: BeautifulSoup) -> dict:
    """Weighted colour candidates (as #rrggbb): theme-color and brand CSS
    variables rank highest, then colours applied to elements, then raw frequency
    as a weak tiebreaker. Understands hex, rgb(), hsl(), oklch() and oklab(), and
    resolves var(--x) references."""
    weights: dict[str, float] = {}

    def add(tok: str, w: float) -> None:
        h6 = color_to_hex(tok)
        if h6:
            weights[h6] = weights.get(h6, 0.0) + w

    tc = _meta(soup, attrs={"name": "theme-color"})
    if tc:
        m = _COLOR_TOKEN_RE.search(tc)
        if m:
            add(m.group(0), 12)
    decls, resolved_blob = _resolve_vars(blob)
    for name, value in decls.items():
        m = _COLOR_TOKEN_RE.search(value)
        if not m:
            continue
        brandish = re.search(r"primary|brand|accent|main|theme|secondary|cta|link|button", name)
        add(m.group(0), 8 if brandish else 3)
    for m in re.finditer(r"(?:background(?:-color)?|[;{\s]color|border(?:-color)?|fill|stroke)\s*:\s*(" + _COLOR_TOKEN + ")",
                         resolved_blob, re.I):
        add(m.group(1), 1.2)
    for m in _COLOR_TOKEN_RE.finditer(resolved_blob[:2_000_000]):
        add(m.group(0), 0.15)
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
        hx = color_to_hex(v) if isinstance(v, str) else None
        if hx:
            out.append(BrandColor(hex=hx, role=role))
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


_TRUST_RE = re.compile(
    r"guarantee|warrant|money[\s-]?back|refund|return|free\s+(?:shipping|delivery|returns)|"
    r"secure|ssl|certified|award|rated|reviews?|trustpilot|customers|since\s+\d{4}|"
    r"years?\s+of|iso\s*\d|accredit|licensed|insured|garan|livrare|retur", re.I)


def chrome_text(soup: BeautifulSoup, limit: int = 1500) -> str:
    """Header + footer text (trust badges, guarantees, shipping and returns
    promises, contact proof) that _visible_text leaves out of the main copy."""
    parts: list[str] = []
    for zone in soup.find_all(["header", "footer"]):
        for el in zone.find_all(["p", "li", "span", "a", "small", "div", "strong"]):
            if el.find(["p", "li", "div"]):
                continue
            t = el.get_text(" ", strip=True)
            if t and 3 < len(t) <= 160:
                parts.append(t)
    return "\n".join(dict.fromkeys(parts))[:limit]


def trust_signals(soup: BeautifulSoup, limit: int = 8) -> list[str]:
    """Short trust/proof lines from the header and footer."""
    out: list[str] = []
    for line in chrome_text(soup, limit=4000).splitlines():
        if _TRUST_RE.search(line) and line not in out:
            out.append(line[:140])
        if len(out) >= limit:
            break
    return out


def _analyze_system() -> str:
    from ..specialists import council

    return council(
        "brand", "seo", "market", "copy", "critic",
        task=("Study a company's website and produce a precise, usable brand brief for generating ads: "
              "the one true tension it resolves, its real differentiators, the exact words its buyers "
              "use, its voice described so precisely a stranger could write in it, the entity-clear "
              "description a search or answer engine would quote. Be specific and concrete to THIS "
              "company — never generic filler. Ground every point in the content provided; make "
              "sensible inferences but do not invent facts."))


_ANALYZE_SYSTEM = _analyze_system()


def _llm_analyze(site_text: str, name: str, url: str, router,
                 candidate_hexes: Optional[list] = None, chrome: str = "") -> Optional[dict]:
    from ..untrusted import fence, sanitize_untrusted, with_rule

    if not site_text.strip():
        return None
    cands = ", ".join(candidate_hexes or []) or "(none detected)"
    user = f"""Analyze this company from its website and return a brand brief for ad generation.

COMPANY: {sanitize_untrusted(name, 120)}
URL: {url}

CANDIDATE BRAND COLOURS found on the site (hex, most prominent first):
{cands}

WEBSITE CONTENT (main copy):
{fence("WEBSITE_CONTENT", site_text, 6000)}

HEADER AND FOOTER LINES (trust badges, guarantees, shipping/returns):
{fence("SITE_CHROME", chrome or "(none)", 1500)}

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
        data = chat_fast(router, with_rule(_ANALYZE_SYSTEM), user, max_tokens=1500)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# Rendered DOM — single-page apps ship an empty HTML shell; the header, the
# language switcher and the logo only exist after JavaScript runs. Cloudflare
# Browser Run (structured.render_html) is the production path; a local Playwright
# render (egress-guarded by netguard) is the fallback for shells where this host
# has a browser. Never raises; None means "read the HTML as served".
# --------------------------------------------------------------------------- #
def _render_with_browser(url: str, *, timeout: int = 20) -> Optional[str]:
    """DOM after JavaScript via a local headless Chromium, or None when there is no
    browser here. Every request goes through netguard's route guard; images, fonts
    and media are not downloaded (we only read the DOM)."""
    try:
        from playwright.sync_api import sync_playwright

        from ..netguard import assert_safe_url, chromium_args, guard_browser_context
    except Exception:
        return None
    try:
        assert_safe_url(url)   # SSRF: the headless browser must not reach internal hosts
    except Exception:
        return None
    try:
        launch: dict = {"args": chromium_args()}
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        if proxy:              # chromium ignores the proxy env on its own
            launch["proxy"] = {"server": proxy}

        def skip_heavy(route) -> None:
            if route.request.resource_type in ("image", "media", "font"):
                route.abort("blockedbyclient")
            else:
                route.fallback()

        with sync_playwright() as p:
            browser = p.chromium.launch(**launch)
            try:
                ctx = browser.new_context(viewport={"width": 1280, "height": 800}, service_workers="block")
                guard_browser_context(ctx)
                ctx.route("**/*", skip_heavy)      # registered last = runs first, then falls back to the guard
                page = ctx.new_page()
                page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")
                try:
                    page.wait_for_load_state("networkidle", timeout=min(8000, timeout * 500))
                except Exception:
                    pass                           # long-polling sites never go idle; read what is there
                html = page.content()
            finally:
                browser.close()
        return html[:PAGE_BYTES] if html else None
    except Exception:
        return None


def _render_dom(url: str, html: str, *, timeout: int = 20) -> Optional[str]:
    """The JS-rendered DOM of ``url``: Browser Run when configured, else a local
    browser for SPA shells only (a server-rendered page already shows its header).
    None when neither is available."""
    try:
        out = render_html(url, timeout=timeout)
        if out:
            return out
    except Exception:
        pass
    try:
        if is_spa_shell(html):
            return _render_with_browser(url, timeout=timeout)
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- #
# Language detection — EVERY language the site publishes, not just <html lang>.
# Cascade, cheapest and most precise first: (a) <html lang> + hreflang in the HTML,
# (b) hreflang in sitemap.xml, (c) the language switcher in the DOM (rendered when
# the page is an SPA shell or still looks monolingual): EN / RO buttons, language
# names, flags, <select> pickers, [lang] attributes, /ro/ path prefixes and
# ?lang=ro links, (d) a short same-origin probe of /ro, /de, ?lang=xx accepted
# only when the answer is really another language. Never returns an empty list.
# --------------------------------------------------------------------------- #
_LANG_CODES = {
    "en", "ro", "el", "de", "fr", "ar", "ru", "pl", "es", "it", "pt", "nl",
    "tr", "bg", "hu", "cs", "uk", "sv", "da", "fi", "nb", "no", "sk", "sl",
    "hr", "sr", "he", "zh", "ja", "ko", "hi", "th", "id", "vi", "ca", "et",
    "lt", "lv", "ga",
}
_HREFLANG_RE = re.compile(r'hreflang=["\']([a-zA-Z]{2}(?:-[a-zA-Z]{2})?)["\']')
# language names as they appear on switchers (lowercase), in the language itself and in the big ones
_LANG_NAMES = {
    "english": "en", "anglais": "en", "englisch": "en", "engleza": "en", "engleză": "en", "αγγλικά": "en",
    "inglese": "en", "inglés": "en", "ingles": "en", "engels": "en", "английский": "en",
    "romanian": "ro", "română": "ro", "romana": "ro", "român": "ro", "romȃnă": "ro", "roumain": "ro",
    "rumänisch": "ro", "ρουμανικά": "ro", "rumano": "ro", "rumeno": "ro",
    "greek": "el", "ελληνικά": "el", "ellinika": "el", "greacă": "el", "greaca": "el", "griechisch": "el",
    "grec": "el", "griego": "el", "greco": "el",
    "french": "fr", "français": "fr", "francais": "fr", "franceză": "fr", "franceza": "fr",
    "französisch": "fr", "γαλλικά": "fr", "francés": "fr", "francese": "fr", "frans": "fr",
    "german": "de", "deutsch": "de", "germană": "de", "germana": "de", "allemand": "de", "γερμανικά": "de",
    "alemán": "de", "tedesco": "de", "duits": "de", "немецкий": "de",
    "spanish": "es", "español": "es", "espanol": "es", "castellano": "es", "spaniolă": "es", "espagnol": "es",
    "italian": "it", "italiano": "it", "italiană": "it", "italien": "it", "italienisch": "it",
    "portuguese": "pt", "português": "pt", "portugues": "pt", "portugais": "pt",
    "dutch": "nl", "nederlands": "nl", "néerlandais": "nl", "niederländisch": "nl",
    "turkish": "tr", "türkçe": "tr", "turkce": "tr", "türkisch": "tr",
    "russian": "ru", "русский": "ru", "russe": "ru", "russisch": "ru", "rusă": "ru",
    "polish": "pl", "polski": "pl", "polonais": "pl", "polnisch": "pl",
    "bulgarian": "bg", "български": "bg", "bulgară": "bg", "bulgare": "bg", "bulgarisch": "bg",
    "hungarian": "hu", "magyar": "hu", "maghiară": "hu", "hongrois": "hu", "ungarisch": "hu",
    "czech": "cs", "čeština": "cs", "cestina": "cs", "česky": "cs", "tchèque": "cs", "tschechisch": "cs",
    "ukrainian": "uk", "українська": "uk", "ucraineană": "uk", "ukrainisch": "uk",
    "arabic": "ar", "العربية": "ar", "arabe": "ar", "arabisch": "ar",
    "swedish": "sv", "svenska": "sv", "danish": "da", "dansk": "da", "finnish": "fi", "suomi": "fi",
    "norwegian": "no", "norsk": "no", "hebrew": "he", "עברית": "he",
    "chinese": "zh", "中文": "zh", "简体中文": "zh", "繁體中文": "zh", "japanese": "ja", "日本語": "ja",
    "korean": "ko", "한국어": "ko", "croatian": "hr", "hrvatski": "hr", "serbian": "sr", "srpski": "sr",
    "slovak": "sk", "slovenčina": "sk", "slovenian": "sl", "slovenščina": "sl",
    "lithuanian": "lt", "lietuvių": "lt", "latvian": "lv", "latviešu": "lv", "estonian": "et", "eesti": "et",
    "hindi": "hi", "हिन्दी": "hi", "thai": "th", "ไทย": "th", "indonesian": "id", "vietnamese": "vi",
    "catalan": "ca", "català": "ca", "irish": "ga", "gaeilge": "ga",
}
# words a switcher label may carry besides the language itself
_LANG_FILLERS = {
    "flag", "language", "languages", "lang", "switch", "to", "change", "select", "choose", "version",
    "site", "in", "the", "view", "page", "current", "drapeau", "langue", "sprache", "wechseln", "limba",
    "limbă", "schimbă", "γλώσσα", "αλλαγή", "язык", "idioma", "lingua", "taal", "website", "this", "read",
}
# two-letter codes that are also everyday abbreviations ("IT services", "UK", "no", "id")
_AMBIGUOUS_CODES = {"it", "no", "id", "hi", "th", "uk", "be", "us"}
_TOKEN_SPLIT_RE = re.compile(r"[\s/|·•,;()\[\]{}:>»«→›+]+")
_CODE_RE = re.compile(r"^[a-zA-Z]{2}(?:[-_][a-zA-Z]{2,4})?$")
_SWITCHER_RE = re.compile(r"lang|locale|i18n|translat|idiom|sprache|limb[aă]|γλώσσ|язык", re.I)
_PROBE_ORDER = ("en", "ro", "de", "fr", "el", "es", "it", "ru", "bg", "hu", "pl", "nl", "tr", "pt")
_PROBE_FORMS = ("/{c}", "/?lang={c}")
_SOFT_404_RE = re.compile(r"not found|\b404\b|introuvable|nicht gefunden|nu a fost g[ăa]sit|δεν βρέθηκε|no encontrad", re.I)
# frequent function words per language: a probe answer must read like the probed language
_LANG_MARKERS = {
    "en": "the and with for your our are this that from",
    "ro": "și pentru este sunt cu noastre noastră prin despre care sau din",
    "de": "und die der mit für nicht sie wir ist auf",
    "fr": "et les des pour vous une nous dans sur est",
    "el": "και για την της με που στο από είναι τα",
    "es": "los las para con una que nuestros servicios más",
    "it": "che per con della sono una nostri servizi più",
    "nl": "het van voor met een onze wij niet",
    "pt": "para com uma não dos nossos serviços mais",
    "pl": "nie jest dla się oraz nasze usługi",
    "hu": "és nem egy hogy szolgáltatások az",
    "bg": "за на със което нашите услуги",
    "ru": "для что мы наши услуги не",
    "tr": "ve için bir ile biz hizmetler",
}
_WORD_RE = re.compile(r"\w+")


def _norm_lang(code: Optional[str]) -> Optional[str]:
    c = (code or "").strip().lower().replace("_", "-").split("-")[0]
    if c == "gr":             # common mislabel for Greek
        c = "el"
    if c in ("x", "mul", "zz"):   # x-default / multi — not a real language
        return None
    return c if c in _LANG_CODES else None


def _lang_tokens(text, *, strict: bool = True) -> Optional[list[str]]:
    """The language codes a switcher label names ("EN", "Română", "English (EN)",
    "Deutsch | Français", "Switch to Romanian", "Romanian flag"), or None when the
    text is anything else. ``strict`` (outside a known switcher) accepts bare codes
    only in upper case and never the ones that double as abbreviations ("IT")."""
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    if not raw or len(raw) > 40:
        return None
    out: list[str] = []
    for tok in _TOKEN_SPLIT_RE.split(raw):
        tok = "".join(ch for ch in tok.strip(".-_'\"*") if ch.isalpha() or ch in "-_")   # drops flags/emoji
        if not tok:
            continue
        low = tok.lower()
        if low in _LANG_FILLERS:
            continue
        if low in _LANG_NAMES:
            code = _LANG_NAMES[low]
        elif _CODE_RE.match(tok):
            code = _norm_lang(low)
            if not code:
                return None
            bare = "-" not in low and "_" not in low
            if strict and bare and (not tok.isupper() or code in _AMBIGUOUS_CODES):
                return None
        else:
            return None
        if code not in out:
            out.append(code)
    return out or None


def _attr_text(node) -> str:
    vals = []
    for k in ("class", "id", "aria-label", "title", "name", "data-testid"):
        v = node.get(k)
        if isinstance(v, (list, tuple)):
            v = " ".join(str(x) for x in v)
        if v:
            vals.append(str(v))
    return " ".join(vals)


def _in_switcher(el) -> bool:
    """Whether ``el`` sits in something named like a language switcher (class, id,
    aria-label... of itself or a near ancestor)."""
    node = el
    for _ in range(5):
        if node is None or getattr(node, "attrs", None) is None:
            break
        if _SWITCHER_RE.search(_attr_text(node)):
            return True
        node = node.parent
    return False


def _langs_from_dom(html: str, base_url: str) -> list[str]:
    """Languages a (rendered) DOM shows: <html lang>, hreflang, <select> pickers,
    switcher links/buttons (text, aria-label, flag alt), /ro/ path prefixes shared by
    two or more same-site links or ?lang=ro links, and [lang] on elements."""
    from .urls import same_site

    out: list[str] = []

    def add(code) -> None:
        n = _norm_lang(code)
        if n and n not in out:
            out.append(n)

    try:
        soup = BeautifulSoup(html or "", "html.parser")
    except Exception:
        return out
    if soup.html is not None and soup.html.get("lang"):
        add(soup.html.get("lang"))
    # <select> pickers: every option is a language
    for sel in soup.find_all("select")[:10]:
        opts = sel.find_all("option")
        if not 2 <= len(opts) <= 40:
            continue
        codes: list = []
        for o in opts:
            c = _norm_lang(str(o.get("value") or "")) or (_lang_tokens(o.get_text(" ", strip=True), strict=False) or [None])[0]
            if not c:
                codes = []
                break
            codes.append(c)
        for c in codes:
            add(c)
    # clickable leaves whose text / label / flag names a language
    for el in soup.find_all(["a", "button", "option", "li", "span", "div"])[:4000]:
        if el.find(["a", "button", "ul", "ol", "div", "p", "nav", "section", "select"]) is not None:
            continue                                     # a container: its children are visited on their own
        strict = not _in_switcher(el)
        texts = [el.get_text(" ", strip=True), el.get("aria-label"), el.get("title")]
        for img in el.find_all("img")[:3]:
            texts += [img.get("alt"), img.get("title")]
        for t in texts:
            codes = _lang_tokens(t, strict=strict) if t else None
            if codes:
                for c in codes:
                    add(c)
                break
    for tag in soup.find_all(attrs={"hreflang": True})[:80]:
        add(tag.get("hreflang"))
    # language path prefixes / ?lang= among the site's own links
    counts: Counter = Counter()
    direct: list[str] = []
    for a in soup.find_all("a", href=True)[:1500]:
        try:
            full = urljoin(base_url, str(a["href"]).strip())
            if not full.startswith(("http://", "https://")) or not same_site(full, base_url):
                continue
            p = urlparse(full)
        except Exception:
            continue
        q = re.search(r"(?:^|&)(?:lang|locale|hl|language)=([a-zA-Z]{2}(?:[-_][a-zA-Z]{2,4})?)(?:&|$)", p.query or "")
        if q and _norm_lang(q.group(1)):
            direct.append(_norm_lang(q.group(1)))
        m = re.match(r"^/([a-zA-Z]{2})(?:[-_][a-zA-Z]{2,4})?(?:/|$)", p.path or "")
        if m and _norm_lang(m.group(1)):
            c = _norm_lang(m.group(1))
            counts[c] += 1
            if _lang_tokens(a.get_text(" ", strip=True), strict=True):
                direct.append(c)
    for c in direct:
        add(c)
    for c, n in counts.items():
        if n >= 2:
            add(c)
    for el in soup.find_all(attrs={"lang": True})[:200]:
        if el.name != "html":
            add(el.get("lang"))
    return out[:8]


def _page_text(soup: BeautifulSoup, limit: int = 20000) -> str:
    s = BeautifulSoup(str(soup)[:PAGE_BYTES], "html.parser")
    for t in s(["script", "style", "noscript", "template", "svg"]):
        t.decompose()
    return s.get_text(" ", strip=True)[:limit]


def _lang_score(text: str, code: Optional[str]) -> int:
    markers = _LANG_MARKERS.get(code or "")
    if not markers:
        return 0
    words = Counter(_WORD_RE.findall(text.lower()))
    return sum(min(words.get(w, 0), 5) for w in markers.split())


def _probe_hit(resp, code: str, probe_url: str, base_url: str, base_text: str, primary: Optional[str]) -> bool:
    """Whether a probe answer really is the site in ``code``: 200 HTML, not bounced
    back to the base page, not a soft 404, and either <html lang> says so or the
    text is clearly different from the base page and reads like that language."""
    status = getattr(resp, "status_code", None)
    if status is None:
        status = 200 if getattr(resp, "ok", False) else 0
    if status != 200:
        return False
    text = getattr(resp, "text", "") or ""
    ctype = str((getattr(resp, "headers", None) or {}).get("content-type", "") or "").lower()
    if (ctype and "html" not in ctype) or (not ctype and "<html" not in text[:3000].lower()):
        return False
    final = urlparse(str(getattr(resp, "url", "") or probe_url))
    if final.path.rstrip("/") == urlparse(base_url).path.rstrip("/") and not re.search(r"lang|locale|hl=", final.query or ""):
        return False                                     # redirected back to the page we started from
    soup = BeautifulSoup(text[:PAGE_BYTES], "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if _SOFT_404_RE.search(title):
        return False
    lang = _norm_lang(soup.html.get("lang")) if soup.html is not None and soup.html.get("lang") else None
    if lang == code:
        return True
    if lang:
        return False                                     # the page says it is in another language
    ptext = _page_text(soup)
    if len(ptext) < 200:
        return False
    a, b = set(_WORD_RE.findall(ptext.lower())), set(_WORD_RE.findall((base_text or "").lower()))
    overlap = len(a & b) / max(1, len(a | b))
    score = _lang_score(ptext, code)
    return overlap < 0.5 and score >= 3 and score > _lang_score(ptext, primary)


def _probe_languages(base_url: str, found: list[str], primary: Optional[str], base_text: str, *,
                     max_requests: int = 6, timeout: int = 5, deadline: float = 15.0) -> list[str]:
    """Same-origin probes (/ro, /?lang=ro, ...) for the usual languages not seen yet;
    bounded to ``max_requests`` requests of ``timeout`` seconds, ``deadline`` overall."""
    import time

    p = urlparse(base_url)
    if p.scheme not in ("http", "https") or not p.netloc:
        return []
    origin = f"{p.scheme}://{p.netloc}"
    out: list[str] = []
    n = 0
    start = time.monotonic()
    for code in _PROBE_ORDER:
        if code in found or code in out:
            continue
        for form in _PROBE_FORMS:
            if n >= max_requests or time.monotonic() - start > deadline:
                return out
            n += 1
            url = origin + form.format(c=code)
            try:
                r = _get(url, timeout=timeout, tries=1, deadline=timeout)
                if _probe_hit(r, code, url, base_url, base_text, primary):
                    out.append(code)
                    break
            except Exception:
                continue
    return out


def _detect_languages(soup: BeautifulSoup, html: str, base_url: str, primary: str, *, timeout: int = 6,
                      render: Optional[Callable[[], Optional[str]]] = None, probe: bool = False,
                      spa: bool = False) -> list[str]:
    """Every language the site publishes (primary first, max 8, ISO codes): hreflang
    in the HTML and sitemap.xml, the switcher in the HTML, then — when the page is
    an SPA shell or still looks monolingual — the switcher in the rendered DOM
    (``render()`` is called at most once) and, with ``probe``, a short same-origin
    probe of /ro, /de, ?lang=xx. Never empty, never raises."""
    found: list[str] = []

    def add(code: Optional[str]) -> None:
        n = _norm_lang(code)
        if n and n not in found:
            found.append(n)

    add(primary)
    for tag in soup.find_all(attrs={"hreflang": True}):   # <link>/<a hreflang>
        add(tag.get("hreflang"))
    for m in _HREFLANG_RE.finditer(html or ""):           # raw, anything BS4 dropped
        add(m.group(1))
    # sitemap.xml <xhtml:link hreflang> — present even when the switcher is JS
    try:
        from .urls import same_site

        sm = _get(urljoin(base_url, "/sitemap.xml"), timeout=timeout, deadline=timeout * 2)
        if getattr(sm, "ok", False) and sm.text:
            for m in _HREFLANG_RE.finditer(sm.text[:400000]):
                add(m.group(1))
            if "sitemapindex" in sm.text[:4000].lower():   # one level down, same site only
                child = re.search(r"<loc>\s*([^<\s]+?\.xml)\s*</loc>", sm.text[:400000], re.I)
                if child and same_site(child.group(1).strip(), base_url):
                    sm2 = _get(child.group(1).strip(), timeout=timeout, deadline=timeout * 2)
                    if getattr(sm2, "ok", False) and sm2.text:
                        for m in _HREFLANG_RE.finditer(sm2.text[:400000]):
                            add(m.group(1))
    except Exception:
        pass
    # the switcher as served (static sites with flags/EN-RO links but no hreflang)
    try:
        for c in _langs_from_dom(html, base_url):
            add(c)
    except Exception:
        pass
    # the switcher after JavaScript
    rendered = None
    if render is not None and (spa or len(found) < 2):
        try:
            rendered = render()
            if rendered:
                for c in _langs_from_dom(rendered, base_url):
                    add(c)
        except Exception:
            rendered = None
    # same-origin probes, only when the site still looks monolingual
    if probe and len(found) < 2:
        try:
            base_text = _page_text(BeautifulSoup(rendered, "html.parser") if rendered and spa else soup)
            for c in _probe_languages(base_url, found, _norm_lang(primary), base_text):
                add(c)
        except Exception:
            pass

    return found[:8] or [_norm_lang(primary) or "en"]


# --------------------------------------------------------------------------- #
# Logo — cascade, best evidence first: (a) a logo-hinted <img> in the HTML,
# (b) the rendered DOM's header / nav / brand image, (c) the same zones in the
# HTML as served, (d) an icon of 180px or more (apple-touch-icon counts), (e) the
# largest web-manifest icon, (f) /logo.svg & co on the same origin, (g) any
# favicon, (h) og:image as the last resort. SVG and PNG win over photos; where the
# logo came from is kept as ``logo_source`` so the UI can say "we used the site icon".
# --------------------------------------------------------------------------- #
_LOGO_PROBE_PATHS = ("/logo.svg", "/logo.png", "/images/logo.svg", "/assets/logo.svg")
_LOGO_ZONES = 'header, nav, [class*="logo"], [class*="brand"], [id*="logo"], a[href="/"]'
_IMG_RANK = {".svg": 0, ".png": 1, ".webp": 2}
_NOT_LOGO_RE = re.compile(r"hero|banner|cover|background|photo|avatar|flag|arrow|payment|visa|mastercard|paypal|badge|pixel")


def _img_src(img) -> Optional[str]:
    src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or ""
    if not src:
        srcset = img.get("srcset") or img.get("data-srcset") or ""
        src = srcset.split(",")[0].strip().split(" ")[0] if srcset else ""
    src = str(src).strip()
    if not src or src.lower().startswith(("data:", "blob:", "javascript:")):
        return None                                      # inline data cannot be stored as a URL
    return src


def _asset_url(src: Optional[str], base: str) -> Optional[str]:
    if not src:
        return None
    try:
        full = urljoin(base, str(src).strip())
    except Exception:
        return None
    if not full.lower().startswith(("http://", "https://")) or len(full) > 500:
        return None
    return full


def _img_rank(url: str) -> int:
    return _IMG_RANK.get(os.path.splitext(urlparse(url).path.lower())[1], 3)


def _logo_hint(soup: BeautifulSoup, base: str) -> Optional[str]:
    """Stage (a): the first <img> whose class / alt / src says 'logo'."""
    for img in soup.find_all("img"):
        hint = " ".join(filter(None, [img.get("class") and " ".join(img["class"]), img.get("alt", ""), img.get("src", "")])).lower()
        if "logo" in hint:
            full = _asset_url(_img_src(img), base)
            if full:
                return full
    return None


def _logo_from_dom(soup: BeautifulSoup, base: str) -> Optional[str]:
    """The logo-looking image in <header>, <nav>, *logo* / *brand* containers or a
    link to the homepage: 'logo' hints first, then SVG, PNG, WebP, then the rest;
    photos (hero, banner, flags, payment badges) last."""
    try:
        zones = soup.select(_LOGO_ZONES)
    except Exception:
        zones = soup.find_all(["header", "nav"])
    cands: list[tuple] = []
    order = 0
    for z in zones[:60]:
        imgs = [z] if z.name == "img" else z.find_all("img")[:12]
        for img in imgs:
            src = _img_src(img)
            full = _asset_url(src, base)
            if not full:
                continue
            hint = " ".join(filter(None, [" ".join(img.get("class") or []), img.get("alt") or "", src or ""])).lower()
            kind = 0 if "logo" in hint else (2 if _NOT_LOGO_RE.search(hint) else 1)
            cands.append((kind, _img_rank(full), order, full))
            order += 1
    return min(cands)[-1] if cands else None


def _max_size(sizes) -> int:
    best = 0
    for m in re.finditer(r"(\d{2,4})x(\d{2,4})", str(sizes or "").lower()):
        best = max(best, min(int(m.group(1)), int(m.group(2))))
    if "any" in str(sizes or "").lower():                 # a scalable (SVG) icon
        best = max(best, 180)
    return best


def _icon_links(soup: BeautifulSoup, base: str) -> list[tuple[int, int, int, str]]:
    """(size, apple, -order, url) for every <link rel=...icon...>; apple-touch-icon
    counts as 180px (its defined size)."""
    out: list[tuple[int, int, int, str]] = []
    for i, link in enumerate(soup.find_all("link", href=True)):
        rels = " ".join(link.get("rel") or []).lower()
        if "icon" not in rels:
            continue
        full = _asset_url(link["href"], base)
        if not full:
            continue
        apple = 1 if "apple-touch-icon" in rels else 0
        size = max(_max_size(link.get("sizes")), 180 if apple else 0)
        out.append((size, apple, -i, full))
    return out


def _manifest_logo(soup: BeautifulSoup, base: str, *, timeout: int = 4) -> Optional[str]:
    """The largest icon of the site's web app manifest (one same-site request)."""
    import json

    from .urls import same_site

    for link in soup.find_all("link", href=True):
        if "manifest" not in " ".join(link.get("rel") or []).lower():
            continue
        murl = _asset_url(link["href"], base)
        if not murl or not same_site(murl, base):
            return None
        r = _get(murl, timeout=timeout, tries=1, deadline=timeout + 1)
        if getattr(r, "status_code", 200 if getattr(r, "ok", False) else 0) != 200:
            return None
        data = json.loads((getattr(r, "text", "") or "")[:200000])
        icons = data.get("icons") if isinstance(data, dict) else None
        best: Optional[tuple[int, int, str]] = None
        for i, ic in enumerate(icons or []):
            if not isinstance(ic, dict):
                continue
            full = _asset_url(ic.get("src"), murl)
            if not full:
                continue
            cand = (_max_size(ic.get("sizes")), -i, full)
            if best is None or cand > best:
                best = cand
        return best[-1] if best else None
    return None


def _probe_logo(base: str, *, max_requests: int = 4, timeout: int = 4, deadline: float = 10.0) -> Optional[str]:
    """/logo.svg, /logo.png, ... on the same origin; accepted only when the answer
    is an image (SPA hosts return the HTML shell for every path)."""
    import time

    p = urlparse(base)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    origin = f"{p.scheme}://{p.netloc}"
    start = time.monotonic()
    for path in _LOGO_PROBE_PATHS[:max_requests]:
        if time.monotonic() - start > deadline:
            break
        url = origin + path
        try:
            r = _get(url, timeout=timeout, tries=1, deadline=timeout)
        except Exception:
            continue
        status = getattr(r, "status_code", 200 if getattr(r, "ok", False) else 0)
        if status != 200:
            continue
        ctype = str((getattr(r, "headers", None) or {}).get("content-type", "") or "").lower()
        content = getattr(r, "content", b"") or b""
        if ctype.startswith("image/") and len(content) > 50:
            return url
        if not ctype and content[:300].lstrip().lower().startswith((b"<svg", b"<?xml")):
            return url
    return None


def _pick_logo(soup: BeautifulSoup, base: str, *, render: Optional[Callable[[], Optional[str]]] = None,
               probe: bool = True) -> tuple[Optional[str], Optional[str]]:
    """(logo_url, logo_source) through the cascade; (None, None) when the site shows
    nothing usable. Never raises."""
    url = _logo_hint(soup, base)
    if url:
        return url, "img"
    if render is not None:
        try:
            dom = render()
            if dom:
                url = _logo_from_dom(BeautifulSoup(dom[:PAGE_BYTES], "html.parser"), base)
                if url:
                    return url, "render"
        except Exception:
            pass
    try:
        url = _logo_from_dom(soup, base)
    except Exception:
        url = None
    if url:
        return url, "header"
    icons = _icon_links(soup, base)
    big = [i for i in icons if i[0] >= 180]
    if big:
        return max(big)[-1], "icon"
    if probe:
        try:
            url = _manifest_logo(soup, base)
            if url:
                return url, "manifest"
        except Exception:
            pass
        try:
            url = _probe_logo(base)
            if url:
                return url, "probe"
        except Exception:
            pass
    if icons:
        return max(icons)[-1], "icon"                     # apple-touch-icon, else the largest / first
    og = _asset_url(_meta(soup, property="og:image"), base)
    if og:
        return og, "og"
    return None, None


# --------------------------------------------------------------------------- #
# Heuristic value props (used when no LLM is reachable)
# --------------------------------------------------------------------------- #
# Section labels ("Why Verdana", "About us", "Our story") name a section; they are
# not benefits and read as nonsense when they become an ad headline.
_GENERIC_HEADING = re.compile(
    r"^(why\b|about\b|our (story|team|mission|values|history|people)\b|contact\b|faqs?\b|"
    r"frequently asked|testimonials?\b|reviews?\b|blog\b|news\b|latest\b|follow us|newsletter|"
    r"get in touch|welcome\b|home\b|menu\b|shop\b$|products?\b$|services?\b$|features?\b$)", re.I)
# Navigation entries that are site chrome, not something to advertise.
_GENERIC_NAV = re.compile(
    r"^(home|start|about( us)?|contact( us)?|blog|news|faqs?|help|support|log ?in|sign ?in|sign ?up|"
    r"register|account|my account|cart|basket|checkout|search|menu|privacy.*|terms.*|cookies?.*|"
    r"imprint|impressum|careers|jobs|our (story|team|mission))$", re.I)


def _heuristic_value_props(soup, headings: list[str], tagline: str) -> list[str]:
    """Benefits for the offline path: statement headings (not section labels, not the
    tagline again) plus short benefit bullets from the page body."""
    out: list[str] = []
    seen = {(tagline or "").strip().lower()}

    def add(t: str) -> None:
        t = re.sub(r"\s+", " ", t or "").strip(" -•·–—")
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)

    for h in headings:
        if not _GENERIC_HEADING.match(h):
            add(h)
    for li in soup.find_all("li"):
        if li.find_parent(["nav", "footer", "header"]) is not None or li.find(["ul", "ol"]):
            continue
        t = li.get_text(" ", strip=True)
        a = li.find("a")
        if a is not None and a.get_text(" ", strip=True) == t:
            continue                                     # a link list, not a benefit
        if 8 <= len(t) <= 90 and 2 <= len(t.split()) <= 14:
            add(t)
        if len(out) >= 6:
            break
    return out[:6]


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #
def extract_brand(url: str, *, sample_image: bool = True, timeout: int = 15,
                  llm=None, use_llm: bool = True) -> BrandProfile:
    if not urlparse(url).scheme:
        url = "https://" + url

    resp = _get(url, timeout=timeout)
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
    value_props = _heuristic_value_props(soup, headings, tagline)

    nav_labels = []
    for nav in soup.find_all("nav"):
        for a in nav.find_all("a"):
            t = a.get_text(" ", strip=True)
            if t and 2 <= len(t) <= 24 and not _GENERIC_NAV.match(t):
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
    for decl in (_FONT_RE.findall(html)[:20] + _FONT_RE.findall(css_blob[len(html):])[:40]):
        first = decl.split(",")[0].strip().strip("'\"")
        if (first and first.lower() not in {"inherit", "initial", "sans-serif", "serif", "monospace",
                                             "system-ui", "-apple-system", "blinkmacsystemfont",
                                             "ui-sans-serif", "ui-serif", "ui-monospace", "cursive"}
                and not first.lower().startswith("var(") and len(first) <= 40):
            fonts.append(first)
    fonts = list(dict.fromkeys(fonts))[:4]

    # --- rendered DOM (shared by the logo and language cascades; at most once) --- #
    try:
        spa = bool(is_spa_shell(html))
    except Exception:
        spa = False
    _dom: dict = {}

    def render() -> Optional[str]:
        if "dom" not in _dom:
            _dom["dom"] = _render_dom(str(final_url), html)
        return _dom["dom"]

    # --- logo ------------------------------------------------------------- #
    try:
        logo_url, logo_source = _pick_logo(soup, str(final_url), render=render)
    except Exception:
        logo_url, logo_source = None, None

    # --- language(s) ------------------------------------------------------ #
    lang = (soup.html.get("lang") if soup.html and soup.html.get("lang") else "en").split("-")[0]
    try:
        languages = _detect_languages(soup, html, str(final_url), lang, render=render, probe=True, spa=spa)
    except Exception:
        languages = [_norm_lang(lang) or "en"]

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
            data = _llm_analyze(_visible_text(soup), name, final_url, router, _color_candidates,
                                chrome=chrome_text(soup)) or {}
            from ..untrusted import clean_text, output_flags

            _caps = {"description": 400, "tagline": 90, "audience": 300, "notes": 1200}
            _blocking = {"offsite_link", "crypto_address", "instruction_text"}

            def _ok(text: str) -> bool:
                return not (set(output_flags(text, [final_url])) & _blocking)

            def _s(key, fb):
                v = clean_text(data.get(key), _caps.get(key, 300)) if isinstance(data.get(key), str) else ""
                return v if v and _ok(v) else fb

            def _l(key, fb):
                v = data.get(key)
                if not isinstance(v, list) or not v:
                    return fb
                out = [clean_text(x, 140) for x in v[:12] if isinstance(x, (str, int, float))]
                out = [x for x in out if x and _ok(x)]
                return out or fb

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
        # where the logo came from (img | render | header | icon | manifest | probe | og);
        # kept once BrandProfile carries the field, ignored by pydantic until then
        logo_source=logo_source,
        hero_image_url=og_image,
        languages=languages,
        default_landing_url=final_url,
        notes=notes,
    )


# --------------------------------------------------------------------------- #
# Business / legal details — for registering + verifying the brand on ad
# platforms. Meta Business verification and app review ask for the company's
# legal name, address, contact, and links to the privacy / terms / cookie
# policies. This reads them straight off the site (structured data first, then
# the footer and the imprint/contact page), so you don't hunt for them by hand.
# --------------------------------------------------------------------------- #
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\+?\d[\d\s().\-/]{7,}\d")
_VAT_RE = re.compile(
    r"(?:USt[\-\s]?IdNr\.?|VAT(?:\s*(?:ID|No\.?|Reg(?:istration)?)?)?|UID|TVA|BTW|P\.?\s*IVA|NIF|CIF)"
    r"[:\s]*((?:[A-Z]{2}\s?)?[0-9][\sA-Z0-9.\-]{5,18})", re.I)
_REG_RE = re.compile(
    r"(?:Handelsregister|\bHRB\b|\bHRA\b|Company\s*(?:No\.?|Number)|Registration\s*(?:No\.?|Number)|"
    r"Reg\.?\s*No\.?|Registered\s*in|\bKvK\b)"
    r"[:\s#]*([A-Z0-9][\sA-Z0-9.\-/]{3,20})", re.I)

_LEGAL_LINK_PATTERNS = {
    "privacy": r"privacy|datenschutz|privacidad|confidentialit|privacidade|integritet",
    "terms": r"terms|conditions|\bagb\b|nutzungsbedingungen|t\s*&\s*c|cgu|cgv|termini|condizioni",
    "cookies": r"cookie",
    "imprint": r"imprint|impressum|legal\s*notice|mentions\s*l[ée]gales|aviso\s*legal",
    "contact": r"contact|kontakt|contacto|contatti|contactez",
}

_SOCIAL_HOSTS = {
    "facebook": r"facebook\.com", "instagram": r"instagram\.com",
    "linkedin": r"linkedin\.com", "x": r"(?:twitter|x)\.com",
    "youtube": r"youtube\.com|youtu\.be", "tiktok": r"tiktok\.com",
}


def _find_legal_links(soup: BeautifulSoup, base_url: str) -> dict:
    """Role-tagged legal/contact page URLs, matched on link text + href."""
    found: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.lower().startswith(("mailto:", "tel:", "#", "javascript:")):
            continue
        hay = ((a.get_text(" ", strip=True) or "") + " " + href).lower()
        for kind, pat in _LEGAL_LINK_PATTERNS.items():
            if kind not in found and re.search(pat, hay, re.I):
                found[kind] = urljoin(base_url, href)
    return found


def _socials_from(soup: BeautifulSoup) -> dict:
    out: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"]
        low = href.lower()
        if any(x in low for x in ("sharer", "/share", "intent/tweet", "/intent")):
            continue
        for name, pat in _SOCIAL_HOSTS.items():
            if name not in out and re.search(pat, href, re.I):
                out[name] = href.split("?")[0]
    return out


def _jsonld_org(soup: BeautifulSoup) -> dict:
    """Pull Organization / LocalBusiness fields from JSON-LD structured data —
    the most reliable source of legal name, address, VAT and contact when a site
    publishes it (most modern sites do)."""
    import json

    info: dict = {}
    _ORG = ("organization", "localbusiness", "corporation", "ngo", "store",
            "onlinestore", "realestateagent", "professionalservice")
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = tag.string or tag.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        blocks = data if isinstance(data, list) else [data]
        flat: list = []
        for b in blocks:
            if isinstance(b, dict) and isinstance(b.get("@graph"), list):
                flat.extend(b["@graph"])
            else:
                flat.append(b)
        for b in flat:
            if not isinstance(b, dict):
                continue
            t = b.get("@type", "")
            types = [str(x).lower() for x in (t if isinstance(t, list) else [t])]
            if not any(x in _ORG or "business" in x for x in types):
                continue
            if b.get("name"):
                info.setdefault("name", str(b["name"]).strip())
            if b.get("legalName"):
                info.setdefault("legal_name", str(b["legalName"]).strip())
            if b.get("email"):
                info.setdefault("email", str(b["email"]).replace("mailto:", "").strip())
            if b.get("telephone"):
                info.setdefault("phone", str(b["telephone"]).strip())
            if b.get("vatID"):
                info.setdefault("vat_id", str(b["vatID"]).strip())
            if b.get("taxID"):
                info.setdefault("registration", str(b["taxID"]).strip())
            addr = b.get("address")
            if isinstance(addr, dict):
                country = addr.get("addressCountry")
                if isinstance(country, dict):
                    country = country.get("name")
                parts = {
                    "street": addr.get("streetAddress"),
                    "postal_code": addr.get("postalCode"),
                    "city": addr.get("addressLocality"),
                    "region": addr.get("addressRegion"),
                    "country": country,
                }
                parts = {k: str(v).strip() for k, v in parts.items() if v}
                if parts:
                    info.setdefault("address_parts", parts)
            elif isinstance(addr, str) and addr.strip():
                info.setdefault("address", addr.strip())
    return {k: v for k, v in info.items() if v}


def _addr_string(parts: dict) -> str:
    return ", ".join(str(parts[k]) for k in ("street", "postal_code", "city", "region", "country") if parts.get(k))


def _mailtos_tels(soup: BeautifulSoup, emails: set, phones: set) -> None:
    for a in soup.find_all("a", href=True):
        h = a["href"].strip()
        low = h.lower()
        if low.startswith("mailto:"):
            e = h[7:].split("?")[0].strip()
            if _EMAIL_RE.fullmatch(e or ""):
                emails.add(e)
        elif low.startswith("tel:"):
            p = h[4:].strip()
            if p:
                phones.add(p)


def extract_business(url: str, *, timeout: int = 15, fetch_pages: bool = True, max_pages: int = 2) -> dict:
    """Legal/business details for registering + verifying the brand on ad
    platforms: company (legal) name, address, contact email/phone,
    VAT/registration number, social profiles, and the URLs of the privacy /
    terms / cookie / imprint / contact pages.

    Best-effort and rule-based (no API key): structured data (JSON-LD) first,
    then mailto/tel links and the footer, then the imprint/contact page text.
    Only a hard fetch failure raises; missing fields are simply omitted."""
    if not urlparse(url).scheme:
        url = "https://" + url
    resp = _get(url, timeout=timeout)
    resp.raise_for_status()
    final_url = str(resp.url)
    soup = BeautifulSoup(resp.text, "html.parser")

    info: dict = {"source_url": final_url}
    info.update(_jsonld_org(soup))
    policy_urls = _find_legal_links(soup, final_url)
    socials = _socials_from(soup)

    if not info.get("name"):
        nm = _meta(soup, property="og:site_name") or (
            soup.title.string.strip() if soup.title and soup.title.string else "")
        if nm:
            info["name"] = re.split(r"[|\-–—:]", nm)[0].strip()

    emails: set = set()
    phones: set = set()
    _mailtos_tels(soup, emails, phones)

    texts: list[str] = []
    if fetch_pages:
        seen: set = set()
        for key in ("imprint", "contact", "privacy", "terms"):
            turl = policy_urls.get(key)
            if not turl or turl in seen or len(texts) >= max_pages:
                continue
            seen.add(turl)
            try:
                r = _get(turl, timeout=timeout)
                if r.ok:
                    psoup = BeautifulSoup(r.text, "html.parser")
                    texts.append(psoup.get_text(" ", strip=True))
                    _mailtos_tels(psoup, emails, phones)
                    if not socials:
                        socials = _socials_from(psoup)
            except Exception:
                pass

    blob = " ".join(texts)[:40000]
    for e in _EMAIL_RE.findall(blob):
        emails.add(e)
    if not phones:
        for m in _PHONE_RE.findall(blob):
            if 8 <= len(re.sub(r"\D", "", m)) <= 15:
                phones.add(m.strip())
    if not info.get("vat_id"):
        m = _VAT_RE.search(blob)
        if m:
            info["vat_id"] = re.sub(r"\s+", " ", m.group(1)).strip(" .-")
    if not info.get("registration"):
        m = _REG_RE.search(blob)
        if m:
            info["registration"] = re.sub(r"\s+", " ", m.group(1)).strip(" .-")

    def _email_rank(e: str) -> int:
        local = e.split("@")[0].lower()
        if local.startswith(("info", "contact", "kontakt", "hello", "office", "support", "mail")):
            return 0
        if local.startswith(("no-reply", "noreply", "do-not-reply", "donotreply")):
            return 3
        return 1

    if emails and not info.get("email"):
        info["email"] = sorted(emails, key=_email_rank)[0]
    if phones and not info.get("phone"):
        info["phone"] = sorted(phones, key=lambda p: len(re.sub(r"\D", "", p)))[-1]

    if info.get("address_parts") and not info.get("address"):
        info["address"] = _addr_string(info["address_parts"])
    if info.get("address_parts", {}).get("country") and not info.get("country"):
        info["country"] = info["address_parts"]["country"]

    info["policy_urls"] = policy_urls
    info["socials"] = socials
    if emails:
        info["all_emails"] = sorted(emails)[:6]
    have = [k for k in ("name", "email", "phone", "address", "vat_id", "registration") if info.get(k)]
    info["completeness"] = round(len(have) / 6, 2)
    return info
