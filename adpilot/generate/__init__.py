"""Generation orchestration: brand + request -> a full :class:`AdSet`.

``generate_adset`` ties the three generators together:
    copy   (generate.copy)      -> per-platform, per-variant text
    image  (generate.creative)  -> a PNG per (variant x format), sized per platform
    video  (generate.video)     -> an optional MP4 per platform

It manages a single headless-browser instance for the whole batch, so rendering
dozens of creatives stays fast.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..config import Settings, get_settings
from ..models import AdRequest, AdSet, AdVariant, BrandProfile, Creative
from ..platforms.specs import fit, get_spec
from .copy import generate_copy
from .creative import CreativeRenderer, maybe_hero
from .video import render_template_video, scenes_from_copy


def _pick_subhead(brand, copy) -> Optional[str]:
    """A richer subhead for the visual — distinct from the headline, not the
    platform-truncated description field."""
    hl = (copy.headline or "").lower().strip(" .")
    for cand in [*brand.value_props, brand.tagline, copy.primary_text, copy.description]:
        if not cand:
            continue
        cl = cand.lower().strip(" .")
        if cl and cl not in hl and hl not in cl:
            return fit(cand, 78)
    return fit(copy.primary_text or brand.tagline or "", 78) or None


def _creative_for(brand, platform, fmt, copy, renderer, out_dir) -> Creative:
    spec = get_spec(platform)
    w, h = spec.size(fmt)
    subhead = _pick_subhead(brand, copy)
    hero = maybe_hero(brand, f"{brand.name} ad background, {', '.join(brand.tone)}, no text", w, h)
    path = Path(out_dir) / f"{platform.value}_{fmt.value}_{copy.variant}.png"
    renderer.render(
        brand, fmt, headline=copy.headline, subhead=subhead, cta=copy.cta,
        out_path=str(path), hero_uri=hero, platform=platform,
    )
    if hero:
        _mark_file(path)
        copy.extra["image_source"] = "ai"
    return Creative(
        format=fmt, width=w, height=h, headline=copy.headline,
        subhead=subhead, cta=copy.cta, image_path=str(path), template="gradient",
    )


def _mark_file(path) -> None:
    """EU AI Act Art. 50(2): a creative rendered on an AI-generated hero image carries
    the IPTC digital source type (compositeSynthetic) in its XMP."""
    from ..shield import provenance

    try:
        p = Path(path)
        data = p.read_bytes()
        marked = provenance.mark_bytes(data, source="compositeSynthetic")
        if marked != data:
            p.write_bytes(marked)
    except OSError:
        pass


def generate_adset(
    brand: BrandProfile,
    request: AdRequest,
    renderer: Optional[CreativeRenderer] = None,
    settings: Optional[Settings] = None,
    llm=None,
) -> AdSet:
    settings = settings or get_settings()
    copies = generate_copy(
        brand, request.platforms, request.objective, request.n_variants, request.language, settings, llm
    )
    out_dir = Path(settings.out_dir) / brand.slug
    out_dir.mkdir(parents=True, exist_ok=True)

    need_render = request.want_images or request.want_video
    owns_renderer = need_render and renderer is None
    if owns_renderer:
        renderer = CreativeRenderer().__enter__()

    adset = AdSet(brand=brand.slug, objective=request.objective)
    try:
        for platform in request.platforms:
            spec = get_spec(platform)
            for i, copy in enumerate(copies[platform]):
                variant = AdVariant(
                    id=f"{brand.slug}-{platform.value}-{copy.variant}",
                    platform=platform, objective=request.objective, ad_copy=copy,
                )
                if request.want_images:
                    formats = request.formats or spec.preferred_formats[:1]
                    for fmt in formats:
                        variant.creatives.append(
                            _creative_for(brand, platform, fmt, copy, renderer, out_dir)
                        )
                # one video per platform (from the first variant) to control cost
                if request.want_video and spec.supports_video and i == 0:
                    vid_path = out_dir / f"{platform.value}_video_{copy.variant}.mp4"
                    try:
                        render_template_video(
                            brand, scenes_from_copy(brand, copy), str(vid_path),
                            renderer=renderer,
                        )
                        variant.creatives.append(
                            Creative(
                                format=request.formats[0] if request.formats else spec.preferred_formats[0],
                                width=0, height=0, headline=copy.headline, subhead=copy.description,
                                cta=copy.cta, video_path=str(vid_path), template="video",
                            )
                        )
                    except Exception as e:  # video is best-effort; never fail the whole batch
                        variant.ad_copy.extra["video_error"] = str(e)[:200]
                from ..shield import provenance

                variant.ad_copy.extra["provenance"] = provenance.variant_record(
                    text_ai=copy.extra.get("source") == "llm", image_ai=copy.extra.get("image_source") == "ai",
                    created=adset.created_at)
                adset.variants.append(variant)
    finally:
        if owns_renderer:
            renderer.__exit__(None, None, None)
    return adset
