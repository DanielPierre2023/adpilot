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

TEXT_ROLES = ("kicker", "headline", "subhead", "cta", "domain", "wordmark")
STYLE_FIELDS = ("color", "font_family", "font_weight", "letter_case", "background", "opacity", "fill",
                "fill_end", "plate")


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


# --------------------------------------------------------------------------- #
# layout
# --------------------------------------------------------------------------- #
def layout(c: Concept, p: Placement, doc_id: str):
    """One placement of a concept as a CreativeDoc (not saved)."""
    from ..creative_doc import (Background, CreativeDoc, CtaLayer, LogoLayer, SafeZone, ShapeLayer,
                                TextLayer)

    W, H = p.width, p.height
    u = math.sqrt(W * H) / 1080.0
    st, sr, sb, sl = p.safe
    m = round(0.062 * min(W, H))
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
                 + (kick.height + g_kh if kick else 0))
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
        layers.append(TextLayer(id="headline", role="headline", text=c.headline[:1000], font_family=c.head_family,
                                font_weight=700, font_size=round(head.size, 1), min_font_size=round(head_min, 1),
                                max_lines=3, line_height=lh_head, color=head_c, align=align,
                                **_box(cx, max(top_limit, y), cw, head.height, W, H), z=4))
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
    bgd = doc.background
    c.background_asset_id, c.background_prompt = bgd.asset_id, bgd.prompt
    c.background_provider, c.background_seed = bgd.provider, bgd.seed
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
        if "text" in ch and role in ("kicker", "headline", "subhead", "cta", "domain"):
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
