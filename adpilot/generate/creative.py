"""Image-creative rendering.

Turns a brand + copy into a real PNG ad by rendering a responsive HTML template
(``templates/ad.html.j2``) in headless Chromium at the platform's exact pixel
size. This needs no external image API — colours, layout and type come from the
brand profile — so it works fully offline. If an AI image provider is configured,
a generated hero image is composited behind the template.

Design rules baked in:
* light-background brands (editorial) get a tasteful light layout with dark text;
* dark-background brands get a deep gradient with an accent glow;
* text colour is always chosen for contrast against its surface;
* headline size scales to the format and clamps lines so copy never overflows.
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import re

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from ..config import get_settings
from ..models import BrandProfile, CreativeFormat
from ..platforms.specs import get_spec
from ..providers.images import get_image_provider

_TEMPLATE_DIR = Path(__file__).parent / "templates"
# autoescape is ON for every template (select_autoescape matched only *.html, so the
# "ad.html.j2" template was rendered unescaped). Values that go into the <style> block
# are validated below and passed as Markup, because entities aren't decoded in CSS.
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=True,
)
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_FONT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,59}$")


def _safe_hex(value: str, default: str) -> str:
    v = (value or "").strip()
    return v.lower() if _HEX_RE.match(v) else default


# --------------------------------------------------------------------------- #
# Colour helpers
# --------------------------------------------------------------------------- #
def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)


def _lum(h: str) -> float:
    r, g, b = _rgb(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _mix(h1: str, h2: str, t: float) -> str:
    a, b = _rgb(h1), _rgb(h2)
    return _hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def _rgba(h: str, alpha: float) -> str:
    r, g, b = _rgb(h)
    return f"rgba({r},{g},{b},{alpha})"


def _contrast(h: str) -> str:
    return "#0b1120" if _lum(h) > 140 else "#ffffff"


# --------------------------------------------------------------------------- #
# Context builder
# --------------------------------------------------------------------------- #
def _sizes(fmt: CreativeFormat, w: int, h: int) -> dict:
    m = min(w, h)
    if fmt == CreativeFormat.landscape:
        headline_px, lines = round(h * 0.135), 3
    elif fmt == CreativeFormat.story:
        headline_px, lines = round(w * 0.092), 5
    else:  # square / portrait
        headline_px, lines = round(w * 0.082), 4
    headline_px = max(34, min(headline_px, 132))
    return {
        "pad": round(m * 0.075),
        "brand_px": max(22, round(m * 0.036)),
        "kicker_px": max(14, round(m * 0.026)),
        "headline_px": headline_px,
        "headline_lines": lines,
        "subhead_px": max(16, round(headline_px * 0.40)),
        "cta_px": max(18, round(m * 0.032)),
    }


def _font_bits(brand: BrandProfile) -> tuple[str, str]:
    editorial = any(t in ("editorial", "sophisticated", "understated") for t in brand.tone)
    fam = (brand.fonts[0] if brand.fonts else "").strip()
    if fam and _FONT_RE.match(fam):
        link = "https://fonts.googleapis.com/css2?family=" + fam.replace(" ", "+") + ":wght@400;600;700;800&display=swap"
        stack = f"'{fam}', " + ("Georgia, serif" if editorial else "'Helvetica Neue', Arial, sans-serif")
        return stack, link
    if editorial:
        link = "https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,600&family=Inter:wght@400;600&display=swap"
        return "'Fraunces', Georgia, serif", link
    link = "https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap"
    return "'Inter', 'Helvetica Neue', Arial, sans-serif", link


def build_context(
    brand: BrandProfile,
    fmt: CreativeFormat,
    w: int,
    h: int,
    headline: str,
    subhead: Optional[str],
    cta: str,
    kicker: Optional[str] = None,
    hero_uri: Optional[str] = None,
) -> dict:
    bg, fg = _safe_hex(brand.bg_color, "#0b1120"), _safe_hex(brand.fg_color, "#ffffff")
    primary = _safe_hex(brand.primary_color, "#0f172a")
    accent = _safe_hex(brand.accent_color, primary)
    light = _lum(bg) > 175 and not hero_uri
    font_family, font_link = _font_bits(brand)

    if hero_uri:
        text, muted, glow = "#ffffff", "rgba(255,255,255,0.80)", False
        surface = _mix(bg, "#000000", 0.2)
        accent_col, cta_bg = accent, accent
    elif light:
        text = fg if _lum(fg) < 110 else "#161311"
        muted = _rgba(text, 0.60)
        surface = f"linear-gradient(140deg, {bg} 0%, {_mix(primary, bg, 0.12)} 100%)"
        glow = False
        accent_col, cta_bg = primary, primary
    else:
        text, muted = "#ffffff", "rgba(255,255,255,0.74)"
        surface = f"linear-gradient(140deg, {_mix(bg, '#000000', 0.25)} 0%, {_mix(primary, bg, 0.30)} 125%)"
        glow = True
        accent_col, cta_bg = accent, accent

    domain = urlparse(brand.url).netloc.replace("www.", "")
    if kicker is None:
        kicker = (brand.tagline or "").strip()
        if len(kicker) > 32:
            kicker = brand.products[0] if brand.products else ""

    return {
        "w": w, "h": h, "s": _sizes(fmt, w, h),
        "surface": surface, "text": text, "muted": muted,
        "accent": accent_col, "primary": primary, "glow": glow,
        "cta_bg": cta_bg, "cta_text": _contrast(cta_bg),
        # font_family is a validated family name + constant fallbacks (see _font_bits)
        "font_family": Markup(font_family), "font_link": font_link,
        "brand_name": brand.name, "logo_uri": None,
        "kicker": kicker, "headline": headline, "subhead": subhead,
        "cta": cta, "domain": domain, "hero_uri": hero_uri,
    }


def maybe_hero(brand: BrandProfile, prompt: str, w: int, h: int) -> Optional[str]:
    """Return a data-URI hero image if an AI image provider is configured."""
    provider = get_image_provider()
    if provider.name == "none":
        return None
    data = provider.generate(prompt, w, h)
    if not data:
        return None
    return "data:image/png;base64," + base64.b64encode(data).decode()


# --------------------------------------------------------------------------- #
# Renderer
# --------------------------------------------------------------------------- #
class CreativeRenderer:
    """Reusable headless-Chromium renderer. Use as a context manager."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None

    def __enter__(self) -> "CreativeRenderer":
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(
            args=["--no-sandbox", "--force-color-profile=srgb", "--hide-scrollbars"]
        )
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        try:
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        finally:
            self._browser = None
            self._pw = None

    def render_html(self, html: str, out_path: str, w: int, h: int) -> str:
        if self._browser is None:
            raise RuntimeError("Renderer must be used inside a `with CreativeRenderer() as r:` block")
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        page = self._browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        page.set_default_timeout(8000)
        try:
            page.set_content(html, wait_until="domcontentloaded")
            page.wait_for_timeout(400)  # let webfonts swap in
            page.screenshot(path=out_path, clip={"x": 0, "y": 0, "width": w, "height": h})
        finally:
            page.close()
        return out_path

    def render(
        self,
        brand: BrandProfile,
        fmt: CreativeFormat,
        headline: str,
        subhead: Optional[str],
        cta: str,
        out_path: str,
        kicker: Optional[str] = None,
        hero_uri: Optional[str] = None,
        platform=None,
    ) -> str:
        w, h = get_spec_size(brand, fmt, platform)
        ctx = build_context(brand, fmt, w, h, headline, subhead, cta, kicker, hero_uri)
        html = _env.get_template("ad.html.j2").render(**ctx)
        return self.render_html(html, out_path, w, h)


def get_spec_size(brand: BrandProfile, fmt: CreativeFormat, platform=None) -> tuple[int, int]:
    """Canonical size for a format. Uses Meta sizes as the neutral default."""
    from ..models import Platform

    spec = get_spec(platform or Platform.meta)
    return spec.size(fmt)
