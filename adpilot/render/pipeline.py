"""Generation glue: one ad concept -> linked CreativeDocs (one per placement) + PNGs.

Used by ``POST /generate``. For every concept the director produced:

1. the raw AI background (if any) is stored as its own gallery asset — text is never
   baked into it (prompts demand "no text"; copy lives in layers);
2. a :class:`~adpilot.render.layout.Concept` is built from the overlay copy, the
   brand's palette, fonts and logo;
3. for each requested placement a CreativeDoc is laid out, saved (versioned, tenant
   records) and rendered to PNG in the account's gallery;
4. a ``creative_concepts/<concept_id>`` record ties the docs to the post copy, so one
   edit (``POST /creatives/{concept_id}/apply``) updates every placement.
"""
from __future__ import annotations

import base64
import io
import logging
import secrets
from typing import Optional

from . import fonts
from .layout import Concept, layout, palette_from_brand
from .placements import Placement

_log = logging.getLogger("adpilot.render.pipeline")

CONCEPTS = "creative_concepts"
NO_TEXT = ("Absolutely no text, words, letters, numbers, logos, signage or watermarks anywhere in "
           "the image; leave clean negative space for the headline.")


def no_text_prompt(prompt: str) -> str:
    """Make sure an image prompt forbids baked-in text (layers carry the copy)."""
    p = (prompt or "").strip()
    low = p.lower()
    if "no text" in low and ("logo" in low or "watermark" in low):
        return p
    return (p + " " + NO_TEXT).strip()


def new_concept_id() -> str:
    return "k" + secrets.token_hex(8)


def _domain(url: Optional[str]) -> str:
    if not url:
        return ""
    from urllib.parse import urlparse

    try:
        n = urlparse(url if "//" in url else "//" + url).netloc or ""
    except Exception:
        return ""
    return n[4:] if n.startswith("www.") else n


def overlay_texts(brand, copy) -> tuple[str, str, str]:
    """(kicker, headline, subhead) for the image: the director's overlay lines, else
    sensible fallbacks from the copy and brand."""
    ov = (getattr(copy, "extra", None) or {}).get("overlay_lines")
    k = h = s = ""
    if isinstance(ov, dict):
        k, h, s = (str(ov.get(x) or "").strip() for x in ("kicker", "headline", "subhead"))
    if not k:
        k = " · ".join(str(p) for p in (brand.products or brand.keywords or [])[:3]) or (brand.tagline or "")
    h = h or copy.headline or brand.name
    s = s or copy.primary_text or copy.description or ""
    return k[:120], h[:300], s[:400]


def overlay_design(copy) -> tuple[str, str, str]:
    """(badge, highlight, composition) from the director's on-image brief
    (``extra.overlay_lines``); defaults keep the classic photo_hero look."""
    ov = (getattr(copy, "extra", None) or {}).get("overlay_lines")
    if not isinstance(ov, dict):
        return "", "", "photo_hero"
    badge = " ".join(str(ov.get("badge") or "").split())[:24]
    highlight = " ".join(str(ov.get("highlight") or "").split())[:120]
    comp = str(ov.get("composition") or "photo_hero").strip().lower()
    return badge, highlight, comp if comp in ("photo_hero", "poster", "typographic") else "photo_hero"


def watermark_for(account_id: Optional[str]) -> bool:
    """Plans with ``watermark`` (Free) get one burned in at render time."""
    try:
        from .. import accounts, entitlements

        acct = accounts.get_account(account_id or "default")
        if not acct:
            return False
        return bool(entitlements.plan(acct.get("plan"))["watermark"])
    except Exception:
        return False


def store_background(photo: Optional[bytes], account_id: str) -> Optional[str]:
    """Save the raw AI photo (as PNG, bounded) to the account's gallery."""
    if not photo:
        return None
    from PIL import Image

    from .. import gallery

    try:
        im = Image.open(io.BytesIO(photo))
        if im.width * im.height > 40_000_000:
            return None
        im = im.convert("RGB")
        im.thumbnail((2560, 2560))
        buf = io.BytesIO()
        im.save(buf, "PNG", compress_level=3)
        # EU AI Act Art. 50(2): the stored raw AI photo is marked on its own (the
        # re-encode above dropped any marking the provider wrote)
        from ..shield.provenance import mark_bytes

        saved = gallery.save(mark_bytes(buf.getvalue(), source="trainedAlgorithmicMedia"), account_id=account_id)
        return saved[0] if saved else None
    except Exception as e:
        _log.warning("background not stored: %s", type(e).__name__)
        return None


def build_concept(brand, copy, *, concept_id: str, language: str, link: Optional[str],
                  background_id: Optional[str], logo_id: Optional[str], prompt: str = "",
                  provider: str = "") -> Concept:
    kicker, headline, subhead = overlay_texts(brand, copy)
    badge, highlight, composition = overlay_design(copy)
    declared = getattr(brand, "fonts", None)
    try:                                      # the brand's own Google Fonts, cached once
        from . import webfonts

        webfonts.ensure_families(declared, limit=2)
    except Exception:
        pass
    head_f, body_f = fonts.brand_families(declared)
    pal = palette_from_brand(brand)
    return Concept(
        concept_id=concept_id, brand=brand.slug, language=language or "",
        kicker=kicker, headline=headline, subhead=subhead,
        cta=(copy.cta or getattr(brand, "default_cta", None) or "Learn more")[:80],
        domain=_domain(link or getattr(brand, "default_landing_url", None) or brand.url),
        brand_name=brand.name or brand.slug, logo_asset_id=logo_id,
        background_asset_id=background_id, background_prompt=prompt or "",
        background_provider=provider or "", head_family=head_f, body_family=body_f,
        accent=pal["accent"], base=pal["base"], base2=pal["base2"], fg=pal["fg"], mute=pal["mute"],
        badge=badge, highlight=highlight if highlight in headline else "", composition=composition,
    )


def render_placements(concept: Concept, placements: list[Placement], account_id: str, *,
                      watermark: Optional[bool] = None) -> list[dict]:
    """Lay out, save and render the concept for each placement."""
    from .. import creative_doc as cd
    from .. import gallery

    wm = watermark_for(account_id) if watermark is None else watermark
    out = []
    for p in placements:
        doc_id = f"{concept.concept_id}-{p.key}"[:64]
        doc = cd.parse_doc(layout(concept, p, doc_id).model_dump(mode="json"))     # re-validate
        saved = cd.save_doc(doc, account_id)
        res = cd.render(cd.parse_doc(saved), account_id, watermark=wm)
        stored = gallery.save(res.png, account_id=account_id)
        out.append({"placement": p.key, "ratio": p.ratio, "width": p.width, "height": p.height,
                    "creative_doc_id": doc_id, "version": saved.get("version"),
                    "image_id": stored[0] if stored else None, "image_url": stored[1] if stored else None,
                    "warnings": res.warnings, "png": res.png})
    return out


def save_concept(account_id: str, concept: Concept, *, creatives: list[dict], copy, platform: str,
                 variant_id: str, objective: str = "", link: Optional[str] = None,
                 image_meta: Optional[dict] = None) -> dict:
    from ..store import get_store

    rec = {
        "brand": concept.brand, "platform": platform, "variant_id": variant_id[:128],
        "language": concept.language, "objective": objective, "link": (link or "")[:2048],
        "copy": {"headline": copy.headline, "primary_text": copy.primary_text,
                 "description": copy.description or "", "cta": copy.cta,
                 "hashtags": list((copy.extra or {}).get("hashtags") or [])[:30]},
        "docs": [{"placement": c["placement"], "id": c["creative_doc_id"], "version": c.get("version"),
                  "image_id": c.get("image_id"), "image_url": c.get("image_url")} for c in creatives],
        "background_id": concept.background_asset_id, "logo_id": concept.logo_asset_id,
        "image": dict(image_meta or {}),
    }
    return get_store().put_record(CONCEPTS, concept.concept_id, rec, account_id)


def data_uri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def refresh_variant(variant: dict, account_id: Optional[str]) -> dict:
    """Bring a stored variant (campaign history) up to date with edits applied through
    ``POST /creatives/{concept_id}/apply``: post copy, hashtags, overlay lines and the
    latest render of every linked placement. Variants without a concept, or whose
    concept belongs to another account, are returned unchanged."""
    import re

    ac = variant.get("ad_copy") if isinstance(variant, dict) else None
    x = (ac or {}).get("extra") or {}
    cid = x.get("concept_id")
    if not ac or not cid or not re.match(r"^[A-Za-z0-9_-]{1,64}$", str(cid)):
        return variant
    try:
        from ..store import get_store

        rec = get_store().get_record(CONCEPTS, str(cid), account_id or "default")
    except Exception:
        rec = None
    if not rec:
        return variant
    cp = rec.get("copy") or {}
    for k in ("headline", "primary_text", "description", "cta"):
        if cp.get(k):
            ac[k] = cp[k]
    if isinstance(cp.get("hashtags"), list):
        x["hashtags"] = cp["hashtags"]
    if isinstance(rec.get("overlay"), dict):
        x["overlay_lines"] = rec["overlay"]
    docs = {d.get("id"): d for d in rec.get("docs") or [] if isinstance(d, dict)}
    for c in x.get("creatives") or []:
        d = docs.get(c.get("creative_doc_id"))
        if d and d.get("image_url"):
            c.update(image_id=d.get("image_id"), image_url=d["image_url"], version=d.get("version"))
    prim = docs.get(x.get("creative_doc_id"))
    if prim and prim.get("image_url"):
        x["image_id"], x["image_url"] = prim.get("image_id"), prim["image_url"]
        x.pop("image", None)
    if rec.get("qa"):
        x["qa_edit"] = rec["qa"]
    ac["extra"] = x
    return variant
