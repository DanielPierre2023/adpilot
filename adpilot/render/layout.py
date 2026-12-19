"""Layout engine: one concept (background + copy) -> a CreativeDoc per placement.

A :class:`Concept` holds what an ad SAYS and how the brand LOOKS (overlay copy, CTA,
destination domain, logo, background image, fonts, palette). :func:`layout` turns it
into a :class:`~adpilot.creative_doc.CreativeDoc` for one placement with
constraint-based positions:

* everything (logo, copy, CTA) lives inside the placement's safe area — the design
  margin plus the network UI insets (Stories/Reels/TikTok);
* the copy block is built **bottom-up** from measured blocks: CTA row at the bottom,
  then subhead, headline and kicker above it, each measured with the real fonts. If
  the block does not fit, the subhead loses lines, then the kicker goes, then the
  headline shrinks (down to its minimum size) — text is never silently cut; the
  renderer reports if a last-resort ellipsis is needed;
* wide canvases (>= 1.45:1) use a side column with a horizontal scrim; tall and square
  ones use a full-width bottom block with a bottom scrim and a top wash for the logo;
* right-to-left copy mirrors the layout (column, alignment, logo side).

That is the ``photo_hero`` composition. Two more turn an ad into a designed poster
rather than "a photo with a headline overlay" (``Concept.composition``):

* ``poster`` — brand-colour canvas, the photo in a framed card on one side (or above,
  on tall canvases) and the type on the other: logo top-left, kicker, badge pill,
  headline with its accent phrase, subhead, solid CTA button, domain bottom-left;
* ``typographic`` — no image: the same type stack at display size on the canvas.

Both sit on a 44 px grid (scaled with the canvas width), keep body text at 4.5:1
contrast, and fit copy by shrinking the headline to a floor, then shortening the
subhead. A ``badge`` ("FREE · 29 PAGES") renders as an accent pill under the kicker;
a ``highlight`` phrase of the headline is set in the accent colour (wrap-aware, via
a ``headline_hl`` companion layer the renderer understands — see engine.py).

Every generated layer carries a ``role``; all placements of one concept share a
``concept_id``. :func:`relayout` re-runs the layout after an edit (new text, font,
colour) while keeping layers the user positioned by hand (``auto_layout=False``) and
layers the user added (no role) exactly where they are.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Optional

from . import fonts
from . import text as T
from .placements import Placement

TEXT_ROLES = ("kicker", "headline", "subhead", "cta", "domain", "wordmark", "badge", "highlight")
STYLE_FIELDS = ("color", "font_family", "font_weight", "letter_case", "background", "opacity", "fill",
                "fill_end", "plate")
COMPOSITIONS = ("photo_hero", "poster", "typographic")
BADGE_MAX = 24


@dataclass
class Concept:
    concept_id: str
    brand: str = ""
    language: str = ""
    kicker: str = ""
    headline: str = ""
    subhead: str = ""
    cta: str = "Learn more"
    domain: str = ""
    brand_name: str = ""
    logo_asset_id: Optional[str] = None
    background_asset_id: Optional[str] = None
    background_prompt: str = ""
    background_provider: str = ""
    background_seed: Optional[int] = None
    head_family: str = "Poppins"
    body_family: str = "Inter"
    accent: str = "#0f766e"
    base: str = "#0f2a38"          # brand base colour: canvas without photo, scrim tint
    base2: str = "#091a23"
    fg: str = "#ffffff"
    mute: str = "#dfe3e8"
    styles: dict = field(default_factory=dict)       # role -> style overrides (from edits)
    badge: str = ""                                   # offer / format fact: "FREE · 29 PAGES", "-30%", "NEW"
    highlight: str = ""                               # exact substring of the headline set in the accent colour
    composition: str = "photo_hero"                   # photo_hero | poster | typographic
    margin_percent: int | None = None  # optional promoted brand spacing


def composition_of(value: Optional[str], photo: bool) -> str:
    """The composition to lay out: unknown values fall back to photo_hero; a poster
    without a photo is a typographic ad."""
    v = (value or "").strip().lower()
    if v not in COMPOSITIONS:
        v = "photo_hero"
    if v == "poster" and not photo:
        v = "typographic"
    return v


# --------------------------------------------------------------------------- #
# colour helpers
# --------------------------------------------------------------------------- #
def _rgb(h: str) -> tuple[int, int, int]:
    h = (h or "#000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(c, a: Optional[int] = None) -> str:
    s = "#%02x%02x%02x" % tuple(int(max(0, min(255, v))) for v in c[:3])
    return s + ("%02x" % a if a is not None else "")


def _mix(a, b, t: float):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _lum(c) -> float:
    from .engine import rel_luminance

    return rel_luminance(c)


def _contrast(a, b) -> float:
    from .engine import contrast_ratio

    return contrast_ratio(_lum(a), _lum(b))


def legible(color: str, on: str, ratio: float = 4.5) -> str:
    """``color`` pushed towards white (on a dark canvas) or black (on a light one)
    until it contrasts at least ``ratio``:1 with ``on``. Hue is kept as long as possible."""
    c, bg = _rgb(color), _rgb(on)
    target = (255, 255, 255) if _lum(bg) < 0.4 else (0, 0, 0)
    t = 0.0
    while _contrast(c, bg) < ratio and t < 1.0:
        t = min(1.0, t + 0.08)
        c = _mix(_rgb(color), target, t)
    return _hex(c)


def palette_from_brand(brand) -> dict:
    """accent / base / base2 / fg / mute from a BrandProfile's colour roles."""
    roles = {c.role: c.hex for c in (getattr(brand, "colors", None) or [])}
    colourful = [c.hex for c in (getattr(brand, "colors", None) or [])
                 if c.role in ("primary", "secondary", "accent")]
    accent = roles.get("accent") or roles.get("primary") or (colourful[0] if colourful else "#d9a441")
    base = _rgb(roles.get("bg") or roles.get("primary") or "#0f2a38")
    try:
        accent_rgb = _rgb(accent)
    except Exception:
        accent_rgb = _rgb("#d9a441")
    if _lum(base) > 0.55:                         # light brand: light canvas, dark text
        fg, mute, base2 = (20, 24, 28), (80, 90, 100), _mix(base, (0, 0, 0), 0.06)
    else:
        fg = _rgb(roles.get("fg") or "#f5f1ea")
        if _lum(fg) < 0.45:
            fg = (245, 241, 234)
        mute, base2 = _mix(fg, base, 0.40), _mix(base, (0, 0, 0), 0.35)
    return {"accent": _hex(accent_rgb), "base": _hex(base), "base2": _hex(base2),
            "fg": _hex(fg), "mute": _hex(mute)}


# --------------------------------------------------------------------------- #
# measurement helpers
# --------------------------------------------------------------------------- #
def _measure_block(text: str, *, family: str, bold: bool, width: float, size: float, min_size: float,
                   max_lines: int, line_height: float, language: str, case: str = "none",
                   max_h: Optional[float] = None) -> T.Fitted:
    label = T.prepare(T.apply_case(text, case, language), family, bold).text
    box_h = max_h if max_h is not None else max(1, max_lines) * size * line_height + 1
    return T.fit(label, family=family, bold=bold, box_w=width, box_h=box_h, size=size,
                 min_size=min_size, line_height=line_height, max_lines=max_lines, language=language)


def _n(v: float, total: float) -> float:
    return max(0.0, min(1.0, v / total))


def _box(x: float, y: float, w: float, h: float, W: int, H: int) -> dict:
    """Normalised box; rounded outward by a pixel so measured text always fits."""
    x0, y0 = math.floor(x), math.floor(y)
    x1, y1 = math.ceil(x + w), math.ceil(y + h + 1)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    return {"x": _n(x0, W), "y": _n(y0, H), "w": _n(max(1, x1 - x0), W), "h": _n(max(1, y1 - y0), H)}


def _unorphan(f: Optional[T.Fitted], *, family: str, width: float, max_h: Optional[float], min_size: float,
              max_lines: int, line_height: float, lang: str) -> Optional[T.Fitted]:
    """A headline with a lone short word on a line (an orphan) reads badly. Shrink a
    little (at most 12 %) when that removes a line; otherwise keep it as it is."""
    if f is None or f.shaper is None or len(f.lines) < 2 or f.truncated:
        return f
    lone = [ln for ln in f.lines if " " not in ln.strip() and f.shaper.measure(ln) < 0.45 * width]
    if not lone:
        return f
    floor = max(int(min_size), int(f.size * 0.88))
    for sz in range(f.size - 1, floor - 1, -1):
        box_h = max_h if max_h is not None else max_lines * sz * line_height + 1
        g = T.fit(f.text, family=family, bold=True, box_w=width, box_h=box_h, size=sz, min_size=sz,
                  line_height=line_height, max_lines=max_lines, language=lang)
        if not g.truncated and not g.forced_break and len(g.lines) < len(f.lines):
            return g
    return f


def _pill_width(label: str, *, family: str, size: float, h: float, lang: str) -> float:
    """Width of a CTA/badge pill: the label at ``size`` plus the renderer's padding."""
    sh = T.Shaper(family, True, int(round(size)), lang)
    return sh.measure(T.prepare(label, family, True).text) + 2 * max(4, int(h * 0.42)) + 4


def _badge_label(text: str, lang: str) -> str:
    return T.apply_case(" ".join((text or "").split())[:BADGE_MAX], "upper", lang)


def _badge_layer(c: Concept, *, x: float, y: float, h: float, max_w: float, size: float, W: int, H: int,
                 lang: str, rtl: bool, canvas: str, z: int = 6):
    """The offer pill: accent background, auto-contrast label, fully rounded. When the
    accent melts into the canvas the pill is drawn in the foreground colour instead."""
    from ..creative_doc import CtaLayer
    from .engine import readable_on

    label = _badge_label(c.badge, lang)
    if not label:
        return None, 0.0
    bgc = c.accent if _contrast(_rgb(c.accent), _rgb(canvas)) >= 1.6 else c.fg
    w = min(max_w, _pill_width(label, family=c.body_family, size=size, h=h, lang=lang))
    bx = x if not rtl else x + max_w - w
    la = CtaLayer(id="badge", role="badge", text=label[:80], background=bgc, color=_hex(readable_on(_rgb(bgc))),
                  font_family=c.body_family, font_weight=700, font_size=round(size, 1),
                  min_font_size=round(size * 0.7, 1), max_lines=1, radius=0.5, align="center", valign="middle",
                  letter_case="upper", **_box(bx, y, w, h, W, H), z=z)
    return la, w


def _highlight_layer(c: Concept, head, fitted: T.Fitted, *, x: float, y: float, w: float, color: str,
                     W: int, H: int, lang: str, rtl: bool):
    """Companion text layer ``headline_hl`` (role ``highlight``) for the accent phrase.
    The renderer paints the phrase in the companion's colour inside the headline
    itself (wrap-aware); the companion's box marks where the phrase starts, so an
    editor preview that knows nothing of the convention still lands it roughly right.
    None when the phrase is not in the headline, or for right-to-left copy."""
    from ..creative_doc import TextLayer

    phrase = " ".join((c.highlight or "").split())
    if not phrase or rtl or fitted is None or fitted.shaper is None or not fitted.lines:
        return None
    label = T.prepare(T.apply_case(phrase, head.letter_case, lang), head.font_family, True).text
    segs = T.locate(fitted.lines, fitted.text, label)
    if not segs:
        return None
    i, (a, b) = min(segs.items())
    sh, line = fitted.shaper, fitted.lines[i]
    lw = sh.measure(line)
    lx = x + (w - lw) / 2 if head.align == "center" else (x + w - lw if head.align == "right" else x)
    hx = lx + sh.measure(line[:a])
    hw = sh.measure(line[a:b]) if len(segs) == 1 else max(1.0, x + w - hx)
    lh = fitted.size * fitted.line_height
    return TextLayer(id=head.id + "_hl", role="highlight", text=phrase[:1000], font_family=head.font_family,
                     font_weight=head.font_weight, font_size=head.font_size, min_font_size=head.min_font_size,
                     max_lines=1, line_height=head.line_height, color=color, align="left",
                     **_box(hx, y + i * lh, hw + 2, lh, W, H), z=head.z + 1)


# --------------------------------------------------------------------------- #
# layout
# --------------------------------------------------------------------------- #
def layout(c: Concept, p: Placement, doc_id: str):
    """One placement of a concept as a CreativeDoc (not saved)."""
    from ..creative_doc import (Background, CreativeDoc, CtaLayer, LogoLayer, SafeZone, ShapeLayer,
                                TextLayer)

    comp = composition_of(c.composition, bool(c.background_asset_id))
    if comp != "photo_hero":
        return _layout_poster(c, p, doc_id, comp)
    W, H = p.width, p.height
    u = math.sqrt(W * H) / 1080.0
    st, sr, sb, sl = p.safe
    m = round((c.margin_percent / 100 if c.margin_percent else 0.062) * min(W, H))
    L, R = max(m, sl * W + m * 0.5), W - max(m, sr * W + m * 0.5)
    Tp, B = max(m, st * H + m * 0.35), H - max(m, sb * H + m * 0.35)
    rtl = fonts.text_direction(" ".join([c.headline, c.subhead, c.kicker])) == "rtl"
    split = W / H >= 1.45
    photo = bool(c.background_asset_id)
    lang = c.language or ""
    side = "right" if rtl else "left"
    layers: list = []

    # -- background treatment ------------------------------------------------ #
    scrim_rgb = _mix(_rgb(c.base), (0, 0, 0), 0.45)
    if photo:
        if split:
            sw = 0.78
            start, end = _hex(scrim_rgb, 238), _hex(scrim_rgb, 0)
            layers.append(ShapeLayer(id="scrim", role="scrim", x=0 if not rtl else 1 - sw, y=0, w=sw, h=1,
                                     fill=start if not rtl else end, fill_end=end if not rtl else start,
                                     gradient="horizontal", ease=1.0 if not rtl else 1.0, z=1))
        else:
            top = 0.34 if H / W > 1.5 else 0.30
            layers.append(ShapeLayer(id="scrim", role="scrim", x=0, y=top, w=1, h=1 - top,
                                     fill=_hex(scrim_rgb, 0), fill_end=_hex(scrim_rgb, 240),
                                     gradient="vertical", ease=0.8, z=1))
            layers.append(ShapeLayer(id="wash", role="wash", x=0, y=0, w=1, h=max(0.16, (Tp + 150 * u) / H),
                                     fill="#00000070", fill_end="#00000000", gradient="vertical", z=1))
        bg = Background(asset_id=c.background_asset_id, prompt=c.background_prompt[:4000],
                        provider=c.background_provider[:64], seed=c.background_seed, color=c.base)
        head_c, sub_c = "#ffffff", "#e3e7ec"
        kick_c = _hex(_mix(_rgb(c.accent), (255, 255, 255), 0.25))
        if _lum(_rgb(kick_c)) < 0.3:
            kick_c = "#ffffff"
        dom_c = "#ffffffd9"
    else:
        bg = Background(color=c.base)
        layers.append(ShapeLayer(id="bg_gradient", role="bg_gradient", x=0, y=0, w=1, h=1, fill=c.base,
                                 fill_end=c.base2, gradient="vertical", z=0))
        layers.append(ShapeLayer(id="glow", role="glow", shape="ellipse", x=0.52 if not rtl else 0.0,
                                 y=0.55, w=0.66, h=0.66 * W / H if not split else 0.9, fill=c.accent,
                                 opacity=0.22, blur=0.25, z=0))
        head_c, sub_c, kick_c, dom_c = c.fg, c.mute, c.accent, c.mute
        from .engine import contrast_ratio

        if contrast_ratio(_lum(_rgb(c.accent)), _lum(_rgb(c.base))) < 2.5:
            kick_c = c.fg

    # -- column ---------------------------------------------------------------- #
    if split:
        cw = (R - L) * 0.56
        cx = L if not rtl else R - cw
    else:
        cw, cx = R - L, L

    # -- logo / wordmark (top) ------------------------------------------------ #
    logo_h = min(104 * u, 0.085 * H) if not split else min(84 * u, 0.13 * H)
    logo_w = min(cw * 0.5, logo_h * 4.2)
    lx = cx if not rtl else cx + cw - logo_w
    if c.logo_asset_id:
        layers.append(LogoLayer(id="logo", role="logo", asset_id=c.logo_asset_id, align=side,
                                **_box(lx, Tp, logo_w, logo_h, W, H), z=5))
        top_limit = Tp + logo_h + 26 * u
    else:
        wm_size = 34 * u
        wm = _measure_block(c.brand_name or c.brand or "", family=c.head_family, bold=True, width=cw * 0.7,
                            size=wm_size, min_size=wm_size * 0.6, max_lines=1, line_height=1.2,
                            language=lang)
        layers.append(TextLayer(id="wordmark", role="wordmark", text=(c.brand_name or c.brand or "")[:120],
                                font_family=c.head_family, font_weight=700, font_size=round(wm.size, 1),
                                min_font_size=round(wm_size * 0.6, 1), max_lines=1, line_height=1.2,
                                color=head_c, align=side, **_box(cx, Tp, cw * 0.7, wm.height, W, H), z=5))
        top_limit = Tp + max(wm.height, wm_size * 1.2) + 26 * u

    # -- CTA row (bottom) ----------------------------------------------------- #
    cta_h = (74 if not split else 66) * u
    cta_size = 28 * u
    cta_label = (c.cta or "Learn more").strip()[:80]
    sh = T.Shaper(c.body_family, True, int(round(cta_size)), lang)
    pad = cta_h * 0.42
    cta_w = min(cw * 0.75, max(cw * 0.26, sh.measure(T.prepare(cta_label, c.body_family, True).text) + 2 * pad + 2))
    y = B - cta_h
    ctx = cx if not rtl else cx + cw - cta_w
    cta_bg = c.accent
    from .engine import readable_on

    cta_fg = _hex(readable_on(_rgb(cta_bg)))
    layers.append(CtaLayer(id="cta", role="cta", text=cta_label, background=cta_bg, color=cta_fg,
                           font_family=c.body_family, font_weight=600, font_size=round(cta_size, 1),
                           min_font_size=round(cta_size * 0.6, 1), max_lines=1, radius=0.22, align="center",
                           valign="middle", **_box(ctx, y, cta_w, cta_h, W, H), z=6))
    dom = (c.domain or "").strip()
    room = cw - cta_w - 22 * u
    if dom and room >= cw * 0.22:
        dsize = 25 * u
        d = _measure_block(dom, family=c.body_family, bold=True, width=room, size=dsize, min_size=dsize * 0.7,
                           max_lines=1, line_height=1.2, language="")
        if not d.truncated and not d.forced_break:
            dx = cx + cta_w + 22 * u if not rtl else cx
            layers.append(TextLayer(id="domain", role="domain", text=dom[:120], font_family=c.body_family,
                                    font_weight=600, font_size=round(d.size, 1), min_font_size=round(dsize * 0.7, 1),
                                    max_lines=1, line_height=1.2, color=dom_c, align=side, valign="middle",
                                    direction="ltr", **_box(dx, y, room, cta_h, W, H), z=6))
    y -= 30 * u

    # -- copy block, bottom-up --------------------------------------------------- #
    avail = y - top_limit
    head_size = 72 * u * (1.06 if H / W > 1.5 else 1.0)
    head_min = max(14.0, head_size * 0.5)
    sub_size, sub_min = 31 * u, max(12.0, 22 * u)
    kick_size = 24 * u
    g_kh, g_hs = 12 * u, 16 * u
    lh_head, lh_sub = 1.12, 1.3
    badge_h = 44 * u if c.badge.strip() else 0.0            # the offer pill sits under the kicker
    g_bh = 14 * u if badge_h else 0.0

    def blocks(sub_lines: int, with_kicker: bool, head_box: Optional[float] = None):
        sub = _measure_block(c.subhead, family=c.body_family, bold=False, width=cw, size=sub_size,
                             min_size=sub_min, max_lines=sub_lines, line_height=lh_sub,
                             language=lang) if c.subhead and sub_lines else None
        kick = _measure_block(c.kicker, family=c.body_family, bold=True, width=cw, size=kick_size,
                              min_size=kick_size * 0.7, max_lines=1, line_height=1.2, language=lang,
                              case="upper") if c.kicker and with_kicker else None
        head = _measure_block(c.headline, family=c.head_family, bold=True, width=cw, size=head_size,
                              min_size=head_min, max_lines=3, line_height=lh_head, language=lang,
                              max_h=head_box) if c.headline else None
        total = ((head.height if head else 0) + (sub.height + g_hs if sub else 0)
                 + (kick.height + g_kh if kick else 0) + badge_h + g_bh)
        return head, sub, kick, total

    plan = None
    for sub_lines, with_kicker in ((3, True), (2, True), (2, False), (1, False), (0, False)):
        if split and sub_lines == 3:
            continue
        head, sub, kick, total = blocks(sub_lines, with_kicker)
        if total <= avail:
            plan = (head, sub, kick)
            break
    if plan is None:                                    # squeeze the headline into what is left
        head, sub, kick, _ = blocks(0, False, head_box=max(head_min * lh_head, avail))
        plan = (head, None, None)
    head, sub, kick = plan
    align = side
    if sub:
        y -= sub.height
        layers.append(TextLayer(id="subhead", role="subhead", text=c.subhead[:1000], font_family=c.body_family,
                                font_weight=400, font_size=round(sub.size, 1), min_font_size=round(sub_min, 1),
                                max_lines=len(sub.lines), line_height=lh_sub, color=sub_c, align=align,
                                **_box(cx, y, cw, sub.height, W, H), z=4))
        y -= g_hs
    if head:
        y -= head.height
        hy = max(top_limit, y)
        head_la = TextLayer(id="headline", role="headline", text=c.headline[:1000], font_family=c.head_family,
                            font_weight=700, font_size=round(head.size, 1), min_font_size=round(head_min, 1),
                            max_lines=3, line_height=lh_head, color=head_c, align=align,
                            **_box(cx, hy, cw, head.height, W, H), z=4)
        layers.append(head_la)
        hl = _highlight_layer(c, head_la, head, x=cx, y=hy, w=cw, color=legible(c.accent, _hex(scrim_rgb) if photo
                              else c.base, 3.0), W=W, H=H, lang=lang, rtl=rtl)
        if hl is not None:
            layers.append(hl)
    if badge_h:
        y -= g_bh + badge_h
        badge, _bw = _badge_layer(c, x=cx, y=y, h=badge_h, max_w=cw, size=20 * u, W=W, H=H, lang=lang, rtl=rtl,
                                  canvas=_hex(scrim_rgb) if photo else c.base)
        if badge is not None:
            layers.append(badge)
    if kick:
        y -= g_kh + kick.height
        layers.append(TextLayer(id="kicker", role="kicker", text=c.kicker[:1000], font_family=c.body_family,
                                font_weight=600, font_size=round(kick.size, 1), min_font_size=round(kick_size * 0.7, 1),
                                max_lines=1, line_height=1.2, color=kick_c, align=align, letter_case="upper",
                                **_box(cx, y, cw, kick.height, W, H), z=4))

    # role style overrides carried from edits
    out = []
    for la in layers:
        ov = {k: v for k, v in (c.styles.get(la.role) or {}).items() if k in type(la).model_fields}
        out.append(la.model_copy(update=ov) if ov else la)
    return CreativeDoc(id=doc_id, brand=c.brand[:80], placement=p.key, width=W, height=H,
                       concept_id=c.concept_id, language=lang, background=bg, layers=out,
                       safe_zone=SafeZone(top=st, right=sr, bottom=sb, left=sl))


def _finish(c: Concept, p: Placement, doc_id: str, bg, layers: list, lang: str):
    from ..creative_doc import CreativeDoc, SafeZone

    st, sr, sb, sl = p.safe
    out = []
    for la in layers:
        ov = {k: v for k, v in (c.styles.get(la.role) or {}).items() if k in type(la).model_fields}
        out.append(la.model_copy(update=ov) if ov else la)
    return CreativeDoc(id=doc_id, brand=c.brand[:80], placement=p.key, width=p.width, height=p.height,
                       concept_id=c.concept_id, language=lang, background=bg, layers=out,
                       safe_zone=SafeZone(top=st, right=sr, bottom=sb, left=sl))


# --------------------------------------------------------------------------- #
# poster / typographic compositions
# --------------------------------------------------------------------------- #
def _layout_poster(c: Concept, p: Placement, doc_id: str, comp: str):
    """``poster``: brand canvas, photo in a framed card, type beside (or below) it.
    ``typographic``: the same type stack alone, at display size.

    Grid ``g`` = 44 px at 1080 wide (scaled with the canvas width, capped on wide
    canvases); outer margin 2g; logo top-left; domain bottom-left. The type stack is
    kicker → badge → headline (accent phrase) → subhead → CTA. Fitting: fewer subhead
    lines, then the headline shrinks to its floor, then the subhead goes."""
    from ..creative_doc import Background, CtaLayer, ImageLayer, LogoLayer, ShapeLayer, TextLayer
    from .engine import readable_on

    W, H = p.width, p.height
    st, sr, sb, sl = p.safe
    s = min(W, H * 1.2) / 1080.0
    g = max(8.0, round(44 * s))
    M = round(c.margin_percent * min(W, H) / 100) if c.margin_percent else 2 * g
    L, R = max(M, sl * W + g), W - max(M, sr * W + g)
    Tp, B = max(M, st * H + g), H - max(M, sb * H + g)
    lang = c.language or ""
    rtl = fonts.text_direction(" ".join([c.headline, c.subhead, c.kicker])) == "rtl"
    side = "right" if rtl else "left"
    photo = comp == "poster"
    wide = W / H >= 1.45
    stacked = H / W > 1.15                      # tall: the card sits above the type
    layers: list = []

    # -- canvas ---------------------------------------------------------------- #
    bg = Background(asset_id=c.background_asset_id if photo else None, prompt=c.background_prompt[:4000] if photo
                    else "", provider=c.background_provider[:64] if photo else "",
                    seed=c.background_seed if photo else None, color=c.base)
    layers.append(ShapeLayer(id="bg_gradient", role="bg_gradient", x=0, y=0, w=1, h=1, fill=c.base,
                             fill_end=c.base2, gradient="vertical", z=0))
    layers.append(ShapeLayer(id="glow", role="glow", shape="ellipse", x=0.55 if not rtl else 0.0,
                             y=0.0 if stacked else 0.45, w=0.7, h=min(1.0, 0.7 * W / H), fill=c.accent,
                             opacity=0.16, blur=0.3, z=0))
    head_c = legible(c.fg, c.base, 4.5)
    sub_c = legible(c.mute, c.base, 4.5)
    dom_c = sub_c
    accent_c = legible(c.accent, c.base, 4.5)       # the accent phrase, rule and kicker all read as text
    kick_c = accent_c

    # -- columns ----------------------------------------------------------------- #
    if stacked:
        cx, cw = L, R - L
    else:
        share = 0.52 if wide else 0.56
        cw = (R - L) * (share if photo else (0.78 if wide else 1.0))
        cx = L if not rtl else R - cw

    # -- logo / wordmark (top, logo side) ------------------------------------------ #
    logo_h = 1.3 * g
    logo_w = min(cw * 0.5, logo_h * 4.2)
    lx = cx if not rtl else cx + cw - logo_w
    if c.logo_asset_id:
        layers.append(LogoLayer(id="logo", role="logo", asset_id=c.logo_asset_id, align=side,
                                **_box(lx, Tp, logo_w, logo_h, W, H), z=5))
        top_limit = Tp + logo_h + g
    else:
        wm_size = 0.8 * g
        wm = _measure_block(c.brand_name or c.brand or "", family=c.head_family, bold=True, width=cw * 0.7,
                            size=wm_size, min_size=wm_size * 0.6, max_lines=1, line_height=1.2, language=lang)
        layers.append(TextLayer(id="wordmark", role="wordmark", text=(c.brand_name or c.brand or "")[:120],
                                font_family=c.head_family, font_weight=700, font_size=round(wm.size, 1),
                                min_font_size=round(wm_size * 0.6, 1), max_lines=1, line_height=1.2,
                                color=head_c, align=side, **_box(cx, Tp, cw * 0.7, wm.height, W, H), z=5))
        top_limit = Tp + max(wm.height, wm_size * 1.2) + g

    # -- domain (bottom, logo side) --------------------------------------------- #
    bottom_limit = B
    dom = (c.domain or "").strip()
    if dom:
        dsize = 0.55 * g
        d = _measure_block(dom, family=c.body_family, bold=True, width=cw, size=dsize, min_size=dsize * 0.7,
                           max_lines=1, line_height=1.2, language="")
        if not d.truncated and not d.forced_break:
            layers.append(TextLayer(id="domain", role="domain", text=dom[:120], font_family=c.body_family,
                                    font_weight=600, font_size=round(d.size, 1), min_font_size=round(dsize * 0.7, 1),
                                    max_lines=1, line_height=1.2, color=dom_c, align=side, direction="ltr",
                                    **_box(cx, B - d.height, cw, d.height, W, H), z=5))
            bottom_limit = B - d.height - g

    # -- photo card: beside the type, or above it on tall canvases -------------------- #
    card = None                                      # (x, y, w, h)
    type_top, type_bottom = top_limit, bottom_limit
    card_gap = 1.25 * g
    if photo and stacked:
        ch = (bottom_limit - top_limit) * 0.30       # provisional (type first); grows into what the type leaves
        card = (L, top_limit, R - L, ch)
        type_top = top_limit + ch + card_gap
    elif photo:
        cxr = L + (R - L) * (0.56 if wide else 0.60)
        if rtl:
            card = (L, top_limit, (R - L) * (0.44 if wide else 0.40) - g, bottom_limit - top_limit)
        else:
            card = (cxr, top_limit, R - cxr, bottom_limit - top_limit)

    def card_layers(kx: float, ky: float, kw: float, kh: float) -> list:
        f = 0.5 * g                                   # the frame (mat) around the photo
        radius = min(1.0, 2 * (0.6 * g) / max(1.0, min(kw, kh)))
        return [
            ShapeLayer(id="card_shadow", role="card_shadow", x=_n(kx + 0.3 * g, W), y=_n(ky + 0.7 * g, H),
                       w=_n(max(1.0, kw - 0.6 * g), W), h=_n(max(1.0, kh - 0.4 * g), H), fill="#000000",
                       opacity=0.55, radius=radius, blur=0.08, z=2),
            ShapeLayer(id="card", role="card", fill=_hex(_mix(_rgb(c.base), _rgb(c.fg), 0.12)), radius=radius,
                       **_box(kx, ky, kw, kh - 1, W, H), z=3),
            ImageLayer(id="photo", role="photo", asset_id=c.background_asset_id, fit="cover",
                       **_box(kx + f, ky + f, kw - 2 * f, kh - 2 * f - 1, W, H), z=4),
        ]

    # -- type stack ------------------------------------------------------------------ #
    head_size = (84 if wide else 96) * s if photo else (96 if wide else 112) * s
    narrow = photo and not stacked                        # the type shares the width with the card
    head_min = max(14.0, head_size * (0.42 if narrow else 0.5))
    head_lines = 6 if narrow else (3 if photo else 4)
    sub_size, sub_min = 30 * s, max(12.0, 22 * s)
    kick_size, badge_size, badge_h = 22 * s, 20 * s, g
    cta_h, cta_size = 1.6 * g, 26 * s
    lh_head, lh_sub = 1.08, 1.3
    rule_h = max(3.0, round(6 * s))
    g_rk, g_kb, g_bh, g_hs, g_sc = 0.5 * g, 0.5 * g, 0.75 * g, 0.6 * g, 1.1 * g
    sub_max = 3 if stacked and not photo else 2
    has_badge = bool(_badge_label(c.badge, lang))
    cta_label = (c.cta or "Learn more").strip()[:80]
    cta_w = min(cw, max(cw * 0.3, _pill_width(cta_label, family=c.body_family, size=cta_size, h=cta_h, lang=lang)))
    avail = type_bottom - type_top

    def blocks(sub_lines: int, with_kicker: bool, head_box: Optional[float] = None):
        sub = _measure_block(c.subhead, family=c.body_family, bold=False, width=cw, size=sub_size,
                             min_size=sub_min, max_lines=sub_lines, line_height=lh_sub,
                             language=lang) if c.subhead and sub_lines else None
        kick = _measure_block(c.kicker, family=c.body_family, bold=True, width=cw, size=kick_size,
                              min_size=kick_size * 0.7, max_lines=1, line_height=1.2, language=lang,
                              case="upper") if c.kicker and with_kicker else None
        head = _measure_block(c.headline, family=c.head_family, bold=True, width=cw, size=head_size,
                              min_size=head_min, max_lines=head_lines, line_height=lh_head, language=lang,
                              max_h=head_box) if c.headline else None
        head = _unorphan(head, family=c.head_family, width=cw, max_h=head_box, min_size=head_min,
                         max_lines=head_lines, line_height=lh_head, lang=lang)
        total = (rule_h + g_rk + (head.height if head else 0) + (sub.height + g_hs if sub else 0)
                 + (kick.height + g_kb if kick else 0) + (badge_h + g_bh if has_badge else 0) + g_sc + cta_h)
        cut = any(b is not None and (b.truncated or b.forced_break) for b in (head, sub))
        return head, sub, kick, total, total <= avail and not cut

    # 1. the subhead loses lines; 2. the headline shrinks (to its floor) with the subhead
    # at the most lines that fit; 3. the subhead goes; 4. the kicker goes.
    plan = None
    for sub_lines in range(sub_max, 0, -1):
        head, sub, kick, total, ok = blocks(sub_lines, True)
        if ok:
            plan = (head, sub, kick, total)
            break
    if plan is None:
        for sub_lines, with_kicker in [(n, True) for n in range(sub_max, -1, -1)] + [(0, False)]:
            head, sub, kick, total, ok = blocks(sub_lines, with_kicker)
            spare = avail - (total - (head.height if head else 0))
            head, sub, kick, total, ok = blocks(sub_lines, with_kicker, head_box=max(head_min * lh_head, spare))
            if ok:
                plan = (head, sub, kick, total)
                break
        if plan is None:
            plan = (head, sub, kick, total)
    head, sub, kick, total = plan
    if card and stacked:                                  # the card takes what the type stack leaves
        kx, ky, kw, _kh = card
        room = bottom_limit - top_limit
        kh = min(room * 0.58, room - total - card_gap)
        if kh >= room * 0.2:
            card = (kx, ky, kw, kh)
            type_top = top_limit + kh + card_gap
        else:                                             # the copy needs it all: no room for a card
            card, type_top = None, top_limit
    if card:
        layers.extend(card_layers(*card))
    y = type_top if stacked else type_top + max(0.0, (avail - total) / 2)
    if stacked:                                           # bottom-up: the CTA sits just above the domain
        y = max(type_top, type_bottom - total)
    align = side

    layers.append(ShapeLayer(id="rule", role="rule", fill=accent_c, **_box(cx if not rtl else cx + cw - 2 * g, y,
                                                                          2 * g, rule_h, W, H), z=4))
    y += rule_h + g_rk
    if kick:
        layers.append(TextLayer(id="kicker", role="kicker", text=c.kicker[:1000], font_family=c.body_family,
                                font_weight=600, font_size=round(kick.size, 1), min_font_size=round(kick_size * 0.7, 1),
                                max_lines=1, line_height=1.2, color=kick_c, align=align, letter_case="upper",
                                **_box(cx, y, cw, kick.height, W, H), z=5))
        y += kick.height + g_kb
    if has_badge:
        badge, _bw = _badge_layer(c, x=cx, y=y, h=badge_h, max_w=cw, size=badge_size, W=W, H=H, lang=lang, rtl=rtl,
                                  canvas=c.base)
        if badge is not None:
            layers.append(badge)
        y += badge_h + g_bh
    if head:
        head_la = TextLayer(id="headline", role="headline", text=c.headline[:1000], font_family=c.head_family,
                            font_weight=700, font_size=round(head.size, 1), min_font_size=round(head_min, 1),
                            max_lines=head_lines, line_height=lh_head, color=head_c, align=align,
                            **_box(cx, y, cw, head.height, W, H), z=5)
        layers.append(head_la)
        hl = _highlight_layer(c, head_la, head, x=cx, y=y, w=cw, color=accent_c, W=W, H=H, lang=lang, rtl=rtl)
        if hl is not None:
            layers.append(hl)
        y += head.height
    if sub:
        y += g_hs
        layers.append(TextLayer(id="subhead", role="subhead", text=c.subhead[:1000], font_family=c.body_family,
                                font_weight=400, font_size=round(sub.size, 1), min_font_size=round(sub_min, 1),
                                max_lines=len(sub.lines), line_height=lh_sub, color=sub_c, align=align,
                                **_box(cx, y, cw, sub.height, W, H), z=5))
        y += sub.height
    y += g_sc
    y = min(y, type_bottom - cta_h)
    ctx = cx if not rtl else cx + cw - cta_w
    cta_fg = _hex(readable_on(_rgb(c.accent)))
    layers.append(CtaLayer(id="cta", role="cta", text=cta_label, background=c.accent, color=cta_fg,
                           font_family=c.body_family, font_weight=700, font_size=round(cta_size, 1),
                           min_font_size=round(cta_size * 0.6, 1), max_lines=1, radius=0.3, align="center",
                           valign="middle", **_box(ctx, y, cta_w, cta_h, W, H), z=6))
    return _finish(c, p, doc_id, bg, layers, lang)


# --------------------------------------------------------------------------- #
# edits
# --------------------------------------------------------------------------- #
def placement_of(doc) -> Placement:
    from .placements import get

    base = get(doc.placement)
    sz = doc.safe_zone
    return Placement(doc.placement or (base.key if base else "custom"),
                     base.label if base else "Custom", base.ratio if base else "",
                     doc.width, doc.height, (sz.top, sz.right, sz.bottom, sz.left))


def concept_from_doc(doc) -> Concept:
    """Rebuild the concept from a laid-out document (texts and styles by role)."""
    by = {la.role: la for la in doc.layers if getattr(la, "role", None)}
    c = Concept(concept_id=doc.concept_id or doc.id, brand=doc.brand, language=doc.language)
    for role in ("kicker", "headline", "subhead", "cta", "domain"):
        if role in by:
            setattr(c, role, by[role].text)
    if "wordmark" in by:
        c.brand_name = by["wordmark"].text
    if "logo" in by:
        c.logo_asset_id = by["logo"].asset_id
    if "badge" in by:
        c.badge = by["badge"].text
    if "highlight" in by and by["highlight"].text and by["highlight"].text in c.headline:
        c.highlight = by["highlight"].text
    if "rule" in by:                                  # the poster/typographic type stack's mark
        c.composition = "poster" if "photo" in by else "typographic"
    bgd = doc.background
    c.background_asset_id, c.background_prompt = bgd.asset_id, bgd.prompt
    c.background_provider, c.background_seed = bgd.provider, bgd.seed
    if "photo" in by and by["photo"].asset_id:
        c.background_asset_id = by["photo"].asset_id
    if bgd.color:
        c.base = bgd.color[:7]
    if "bg_gradient" in by and by["bg_gradient"].fill_end:
        c.base, c.base2 = by["bg_gradient"].fill[:7], by["bg_gradient"].fill_end[:7]
    if "headline" in by:
        c.head_family = by["headline"].font_family
    elif "wordmark" in by:
        c.head_family = by["wordmark"].font_family
    for role in ("subhead", "cta", "kicker"):
        if role in by:
            c.body_family = by[role].font_family
            break
    if "cta" in by:
        c.accent = by["cta"].background[:7]
    # keep every role's current look (colours, fonts, case) through a relayout
    for role, la in by.items():
        c.styles[role] = {k: getattr(la, k) for k in STYLE_FIELDS if hasattr(la, k)}
    return c


def apply_edits(c: Concept, edits: dict) -> Concept:
    """``edits`` = {role: {"text": ..., "color": ..., "font_family": ..., ...}}."""
    c = replace(c, styles={k: dict(v) for k, v in c.styles.items()})
    for role, ch in (edits or {}).items():
        ch = dict(ch or {})
        if "text" in ch and role in ("kicker", "headline", "subhead", "cta", "domain", "badge", "highlight"):
            setattr(c, role, str(ch.pop("text") or ""))
        elif "text" in ch and role == "wordmark":
            c.brand_name = str(ch.pop("text") or "")
        ch.pop("text", None)
        if role == "headline" and ch.get("font_family"):
            c.head_family = ch["font_family"]
        if role in ("subhead",) and ch.get("font_family"):
            c.body_family = ch["font_family"]
        if role == "cta" and ch.get("background"):
            c.accent = ch["background"]
        if ch:
            c.styles.setdefault(role, {}).update(ch)
    return c


def relayout(doc, edits: Optional[dict] = None):
    """Apply ``edits`` and lay the document out again. Layers placed by hand
    (``auto_layout=False``) and user-added layers (no role) keep their geometry; a
    hand-placed text layer still receives a text edit for its role."""
    c = apply_edits(concept_from_doc(doc), edits or {})
    fresh = layout(c, placement_of(doc), doc.id)
    keep = {la.role: la for la in doc.layers if la.role and not la.auto_layout}
    layers = []
    for la in fresh.layers:
        old = keep.get(la.role)
        if old is None:
            layers.append(la)
            continue
        upd = {k: v for k, v in (edits or {}).get(la.role, {}).items() if k in type(old).model_fields}
        layers.append(old.model_copy(update=upd))
    layers += [la for la in doc.layers if not la.role]
    ids = set()
    uniq = []
    for la in layers:
        if la.id in ids:
            continue
        ids.add(la.id)
        uniq.append(la)
    return fresh.model_copy(update={"layers": uniq, "version": doc.version, "parent_id": doc.parent_id,
                                    "accountId": doc.accountId, "brand": doc.brand,
                                    "background": doc.background if not edits or "background" not in edits
                                    else fresh.background})
