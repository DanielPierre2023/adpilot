"""Brand design tokens. Only revision-checked, validated promotions reach generation."""

from __future__ import annotations

from hashlib import sha256
from typing import Annotated, Literal

from fastapi import HTTPException
from PIL import ImageColor
from pydantic import Field

from .features import Strict
from ..render import engine, placements
from ..render.layout import Concept, layout
from ..render.pipeline import data_uri
from ..store import get_store
from .features import enabled

Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
LICENSE = {
    "Inter": "OFL-Inter.txt",
    "Poppins": "OFL-Poppins.txt",
    "Noto Sans": "OFL-Noto.txt",
}


class Tokens(Strict):
    background: Color = "#102d3a"
    foreground: Color = "#ffffff"
    accent: Color = "#a7efce"
    family: Literal["Inter", "Poppins", "Noto Sans"] = "Inter"
    margin_percent: int = Field(7, ge=4, le=12)


class Sample(Strict):
    tokens: Tokens
    headline: str = Field(min_length=1, max_length=300)
    cta: str = Field("Learn more", min_length=1, max_length=80)


class Promote(Sample):
    expected_version: int = Field(ge=0)


class Restore(Strict):
    expected_version: int = Field(ge=1)
    from_version: int = Field(ge=1)


def key(slug):
    return "design" + sha256(slug.encode()).hexdigest()


def describe(tokens):
    return dict(
        tokens=tokens.model_dump(),
        license="SIL Open Font License 1.1",
        license_file="adpilot/assets/fonts/licenses/" + LICENSE[tokens.family],
        fallback="Noto Sans",
    )


def active(aid, slug):
    state = get_store().control_read(aid, key(slug))
    return dict(
        version=state.get("seq", 0), **describe(Tokens(**state.get("tokens", {})))
    )


def apply(concept, tokens):
    concept.base = concept.base2 = tokens.background
    concept.accent = tokens.accent
    concept.fg = concept.mute = tokens.foreground
    concept.head_family = concept.body_family = tokens.family
    concept.margin_percent = tokens.margin_percent


def apply_active(concept, aid):
    if enabled(aid, "design"):
        state = get_store().control_read(aid, key(concept.brand))
        if state:
            apply(concept, Tokens(**state["tokens"]))


def preview(sample):
    t = sample.tokens
    bg = engine.rel_luminance(ImageColor.getrgb(t.background))
    contrast = engine.contrast_ratio(
        bg, engine.rel_luminance(ImageColor.getrgb(t.foreground))
    )
    accent = engine.contrast_ratio(
        bg, engine.rel_luminance(ImageColor.getrgb(t.accent))
    )
    issues = []
    if contrast < 4.5:
        issues.append("text_contrast")
    if accent < 3:
        issues.append("accent_contrast")
    if not sample.headline.strip() or not sample.cta.strip():
        issues.append("blank_copy")
    concept = Concept("token-preview", headline=sample.headline, cta=sample.cta)
    apply(concept, t)
    images = []
    for fmt in ("square", "portrait"):
        doc = layout(concept, placements.get(fmt), "preview-" + fmt)
        result = engine.render(doc)
        for warning in result.warnings:
            if warning["code"] in (
                "text_overflow",
                "text_truncated",
                "missing_glyphs",
                "emoji_removed",
            ):
                issues.append(fmt + "." + warning["code"])
        for role, original in (("headline", sample.headline), ("cta", sample.cta)):
            actual = next(
                (
                    getattr(layer, "text", "")
                    for layer in doc.layers
                    if layer.role == role
                ),
                "",
            )
            if (
                " ".join(actual.split()).casefold()
                != " ".join(original.split()).casefold()
            ):
                issues.append(fmt + "." + role + "_shortened")
        images.append(
            {"placement": fmt, "url": data_uri(result.png), **result.summary()}
        )
    return dict(
        **describe(t),
        contrast=round(contrast, 2),
        accent_contrast=round(accent, 2),
        issues=sorted(set(issues)),
        can_promote=not issues,
        previews=images,
    )


def promote(aid, slug, user, request):
    from ..api.tool_control import row

    store = get_store()
    rid = key(slug)
    state = store.control_read(aid, rid)
    version = state.get("seq", 0)
    if version != request.expected_version:
        raise HTTPException(409, "design version changed")
    source = None
    if isinstance(request, Restore):
        source = request.from_version
        old = store.control_read(aid, f"{rid}.{source}")
        if not old:
            raise HTTPException(404, "unknown design version")
        request = Sample.model_validate(old["sample"])
    checked = preview(request)
    if not checked["can_promote"]:
        raise HTTPException(422, {"issues": checked["issues"]})
    values = {
        "tokens": request.tokens.model_dump(),
        "sample": request.model_dump(exclude={"expected_version"}),
        "actor": user["id"],
        "restored_from": source,
        "brand": slug,
    }
    if not store.control_commit(
        aid, [row(rid, state, values), row(f"{rid}.{version + 1}", {}, values)]
    ):
        raise HTTPException(409, "design version changed")
    return dict(version=version + 1, **describe(request.tokens))
