"""Editable creative documents — the contract between generation, the editor and rendering.

A generated creative is no longer just a flat PNG: it is a :class:`CreativeDoc` (a
background plus positioned layers) or a :class:`VideoDoc` (scenes, captions, audio,
end card). Editors change the document; renderers turn it into pixels.

Coordinates are NORMALISED to the canvas (``x, y, w, h`` in 0..1, origin top-left),
so one document renders at any size. ``font_size`` is in pixels at the document's
own ``width x height``. Colours are ``#rgb``, ``#rrggbb`` or ``#rrggbbaa``.

Storage (tenant records, adpilot/store/records.py):

* ``creative_docs/<id>`` — the current document (``kind`` image|video), owned by the
  account that saved it; ``accountId`` is always set server-side, never from input.
* ``creative_doc_versions/<id>.v<n>`` — every saved version (history). Version
  numbers come from an atomic counter, so concurrent saves never share a number;
  ``save_doc(..., expected_version=n)`` rejects a stale editor with VersionConflict.

API::

    doc = CreativeDoc(id="c1", brand="acme", placement="meta_feed", width=1080, height=1350,
                      layers=[TextLayer(id="h", text="Hello", x=.1, y=.1, w=.8, h=.2)])
    saved = save_doc(doc, account_id)            # -> dict with version 1
    get_doc("c1", account_id); list_versions("c1", account_id)
    png = render_png(parse_doc(saved), account_id)  # bytes (Pillow, existing composer fonts)

Security: URLs in documents are only ever ``https://`` or same-origin paths (never
``javascript:``/``data:``); the renderer NEVER fetches a URL (no SSRF) — it draws
only gallery assets referenced by ``asset_id`` that the account may access.
"""
from __future__ import annotations

import io
import logging
import re
from typing import Annotated, Literal, Optional, Union

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

_log = logging.getLogger("adpilot.creative_doc")

DOCS = "creative_docs"
VERSIONS = "creative_doc_versions"
SEQ = "creative_doc_seq"

_ID = r"^[A-Za-z0-9_-]{1,64}$"
_ASSET = r"^[A-Za-z0-9_-]{8,128}$"
_COLOR = r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"
_FONT = r"^[A-Za-z0-9 _-]{1,64}$"
MAX_LAYERS = 100
MAX_SCENES = 60
MAX_CAPTIONS = 500
MAX_SIDE = 4096
MAX_PIXELS = 4096 * 4096        # render memory bound (RGBA ~ 64 MB)


class VersionConflict(Exception):
    """The document changed since the editor loaded it (HTTP 409)."""

    def __init__(self, current: int):
        super().__init__(f"document is at version {current}")
        self.current = current


def _safe_url(v: Optional[str]) -> Optional[str]:
    if v in (None, ""):
        return None
    v = str(v).strip()
    if len(v) > 2048 or any(ch in v for ch in "\r\n\t\\ \"'<>"):
        raise ValueError("invalid url")
    if v.startswith("https://") or (v.startswith("/") and not v.startswith("//")):
        return v
    raise ValueError("url must be https:// or a same-origin path")


SafeUrl = Annotated[Optional[str], AfterValidator(_safe_url)]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=4000)


Norm = Annotated[float, Field(ge=0.0, le=1.0)]


class Crop(_M):
    x: Norm = 0.0
    y: Norm = 0.0
    w: Norm = 1.0
    h: Norm = 1.0


class Background(_M):
    asset_id: Optional[str] = Field(None, pattern=_ASSET)
    url: SafeUrl = None
    prompt: str = Field("", max_length=4000)
    provider: str = Field("", max_length=64)
    seed: Optional[int] = None
    crop: Optional[Crop] = None
    color: Optional[str] = Field(None, pattern=_COLOR)


class _Layer(_M):
    id: str = Field(pattern=_ID)
    x: Norm = 0.0
    y: Norm = 0.0
    w: Norm = 1.0
    h: Norm = 1.0
    rotation: float = Field(0.0, ge=-360.0, le=360.0)
    z: int = Field(0, ge=-1000, le=1000)
    opacity: Norm = 1.0
    locked: bool = False


class _Typo(_M):
    font_family: str = Field("Inter", pattern=_FONT)
    font_weight: int = Field(400, ge=100, le=900)
    font_size: float = Field(48.0, ge=4.0, le=1000.0)
    color: str = Field("#111111", pattern=_COLOR)
    align: Literal["left", "center", "right"] = "left"


class TextLayer(_Layer, _Typo):
    type: Literal["text"] = "text"
    text: str = Field("", max_length=1000)


class ImageLayer(_Layer):
    type: Literal["image"] = "image"
    asset_id: Optional[str] = Field(None, pattern=_ASSET)
    url: SafeUrl = None
    fit: Literal["cover", "contain"] = "cover"


class LogoLayer(_Layer):
    type: Literal["logo"] = "logo"
    asset_id: Optional[str] = Field(None, pattern=_ASSET)
    url: SafeUrl = None


class CtaLayer(_Layer, _Typo):
    type: Literal["cta"] = "cta"
    text: str = Field("Learn more", max_length=80)
    background: str = Field("#0f766e", pattern=_COLOR)
    radius: Norm = 0.25
    href: SafeUrl = None


class ShapeLayer(_Layer):
    type: Literal["shape"] = "shape"
    shape: Literal["rect", "ellipse"] = "rect"
    fill: str = Field("#000000", pattern=_COLOR)
    radius: Norm = 0.0


Layer = Annotated[Union[TextLayer, ImageLayer, LogoLayer, CtaLayer, ShapeLayer], Field(discriminator="type")]


class SafeZone(_M):
    top: Norm = 0.0
    right: Norm = 0.0
    bottom: Norm = 0.0
    left: Norm = 0.0


class _DocBase(_M):
    id: str = Field(pattern=_ID)
    accountId: Optional[str] = Field(None, max_length=64)    # set by the server on save
    brand: str = Field("", max_length=80)
    version: int = Field(0, ge=0)
    parent_id: Optional[str] = Field(None, pattern=_ID)


class CreativeDoc(_DocBase):
    kind: Literal["image"] = "image"
    placement: str = Field("", max_length=64)
    width: int = Field(1080, ge=16, le=MAX_SIDE)
    height: int = Field(1350, ge=16, le=MAX_SIDE)
    background: Background = Field(default_factory=Background)
    layers: list[Layer] = Field(default_factory=list, max_length=MAX_LAYERS)
    safe_zone: SafeZone = Field(default_factory=SafeZone)

    @model_validator(mode="after")
    def _unique_layer_ids(self):
        if self.width * self.height > MAX_PIXELS:
            raise ValueError("canvas too large")
        ids = [layer.id for layer in self.layers]
        if len(ids) != len(set(ids)):
            raise ValueError("layer ids must be unique")
        return self


class Scene(_M):
    asset_id: Optional[str] = Field(None, pattern=_ASSET)
    url: SafeUrl = None
    duration: float = Field(3.0, gt=0.0, le=60.0)
    overlays: list[Layer] = Field(default_factory=list, max_length=20)
    transition: Literal["cut", "fade", "slide", "zoom"] = "cut"
    prompt: str = Field("", max_length=4000)
    # --- video editing (adpilot/video): all optional, older documents stay valid ---
    sid: Optional[str] = Field(None, pattern=_ID)              # stable scene id (reorder-safe)
    text: str = Field("", max_length=300)                     # on-screen text, native language
    voiceover: str = Field("", max_length=600)                # this scene's voice-over line
    source: Literal["generated", "image", "color"] = "generated"   # AI shot | still (asset_id) | brand colour
    trim_start: float = Field(0.0, ge=0.0, le=60.0)           # seconds into the source clip
    color: Optional[str] = Field(None, pattern=_COLOR)
    regenerate: bool = False                                   # editor asks for a fresh shot
    # server-owned (set by the renderer; ignored from the editor)
    clip_id: Optional[str] = Field(None, pattern=_ASSET)
    clip_hash: Optional[str] = Field(None, max_length=64)
    clip_duration: Optional[float] = Field(None, ge=0.0, le=120.0)
    clip_engine: str = Field("", max_length=32)


class Caption(_M):
    start: float = Field(ge=0.0, le=600.0)
    end: float = Field(gt=0.0, le=600.0)
    text: str = Field(max_length=300)

    @model_validator(mode="after")
    def _order(self):
        if self.end <= self.start:
            raise ValueError("caption end must be after start")
        return self


class Audio(_M):
    music_url: SafeUrl = None
    voiceover_text: str = Field("", max_length=4000)
    voice: str = Field("", max_length=64)
    music_track: str = Field("", pattern=r"^[a-z0-9_-]{0,32}$")   # bundled track id; "" = none
    music_volume: float = Field(0.22, ge=0.0, le=1.0)


class EndCard(_M):
    headline: str = Field("", max_length=200)
    cta: str = Field("", max_length=80)
    logo_asset_id: Optional[str] = Field(None, pattern=_ASSET)
    duration: float = Field(2.0, ge=0.0, le=10.0)
    url: SafeUrl = None                                        # shown on the card (display only)
    background: Optional[str] = Field(None, pattern=_COLOR)


class CaptionStyle(_M):
    enabled: bool = True
    position: Literal["top", "center", "bottom"] = "bottom"
    font_family: str = Field("Inter", pattern=_FONT)
    color: str = Field("#ffffff", pattern=_COLOR)
    background: str = Field("#000000b3", pattern=_COLOR)
    size: float = Field(1.0, ge=0.5, le=2.0)                  # relative to the default size


class VideoDoc(_DocBase):
    kind: Literal["video"] = "video"
    aspect: Literal["9:16", "1:1", "4:5", "16:9"] = "9:16"
    duration: float = Field(15.0, gt=0.0, le=180.0)
    scenes: list[Scene] = Field(default_factory=list, max_length=MAX_SCENES)
    captions: list[Caption] = Field(default_factory=list, max_length=MAX_CAPTIONS)
    audio: Audio = Field(default_factory=Audio)
    end_card: Optional[EndCard] = None
    # --- video editing (adpilot/video) ---
    language: str = Field("en", pattern=r"^[a-z]{2,3}(?:-[A-Za-z]{2,4})?$")
    quality: Literal["motion", "draft", "standard", "premium", "4k"] = "standard"
    engine: str = Field("", pattern=r"^[a-z0-9_-]{0,32}$")    # preferred provider ("" = account default)
    outputs: list[Literal["9:16", "1:1", "4:5", "16:9"]] = Field(default_factory=list, max_length=4)
    caption_style: CaptionStyle = Field(default_factory=CaptionStyle)
    title: str = Field("", max_length=120)

    @model_validator(mode="after")
    def _fits(self):
        if sum(s.duration for s in self.scenes) > self.duration + 0.01:
            raise ValueError("scenes are longer than the video")
        if any(c.end > self.duration + 0.01 for c in self.captions):
            raise ValueError("a caption ends after the video")
        return self


AnyDoc = Annotated[Union[CreativeDoc, VideoDoc], Field(discriminator="kind")]


class _Envelope(BaseModel):
    doc: AnyDoc


def parse_doc(data: dict) -> Union[CreativeDoc, VideoDoc]:
    """Validate a stored or submitted document (``kind`` picks the model; default image)."""
    data = {k: v for k, v in dict(data or {}).items() if k != "updatedAt"}
    data.setdefault("kind", "image")
    return _Envelope.model_validate({"doc": data}).doc


# --------------------------------------------------------------------------- #
# Storage with version history
# --------------------------------------------------------------------------- #
def _store():
    from .store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from .store.records import norm_account

    return norm_account(account_id)


def get_doc(doc_id: str, account_id: Optional[str]) -> Optional[dict]:
    from .store.records import RecordError

    if not re.match(_ID, doc_id or ""):
        return None
    try:
        return _store().get_record(DOCS, doc_id, _acct(account_id))
    except RecordError:
        return None


def save_doc(doc: Union[CreativeDoc, VideoDoc], account_id: Optional[str], *,
             expected_version: Optional[int] = None) -> dict:
    """Save a new version of ``doc`` for ``account_id``; returns the stored dict."""
    aid = _acct(account_id)
    s = _store()
    current = s.get_record(DOCS, doc.id, aid)
    cur_v = int((current or {}).get("version") or 0)
    if expected_version is not None and int(expected_version) != cur_v:
        raise VersionConflict(cur_v)
    if current and current.get("kind", "image") != doc.kind:
        raise ValueError(f"document {doc.id!r} is a {current.get('kind', 'image')} document")
    version = int(s.add_counter(SEQ, doc.id, "version", 1, aid))
    if version <= cur_v:                     # counter lost/reset: never reuse a number
        version = int(s.add_counter(SEQ, doc.id, "version", cur_v + 1 - version, aid))
    data = doc.model_dump(mode="json")
    data.update(version=version, accountId=aid)
    s.put_record(VERSIONS, f"{doc.id}.v{version}", {**data, "docId": doc.id}, aid)
    return s.put_record(DOCS, doc.id, data, aid)


def list_versions(doc_id: str, account_id: Optional[str], limit: int = 50) -> list[dict]:
    """Version summaries (newest first): ``{version, updatedAt, parent_id}``."""
    if not re.match(_ID, doc_id or ""):
        return []
    rows = _store().list_records(VERSIONS, _acct(account_id), where={"docId": doc_id}, limit=500)
    rows.sort(key=lambda r: int(r.get("version") or 0), reverse=True)
    return [{"version": r.get("version"), "updatedAt": r.get("updatedAt"), "parent_id": r.get("parent_id")}
            for r in rows[:max(1, min(500, limit))]]


def get_version(doc_id: str, version: int, account_id: Optional[str]) -> Optional[dict]:
    if not re.match(_ID, doc_id or ""):
        return None
    return _store().get_record(VERSIONS, f"{doc_id}.v{int(version)}", _acct(account_id))


# --------------------------------------------------------------------------- #
# Rendering (stub on the existing Pillow composer)
# --------------------------------------------------------------------------- #
_FONT_FILES = {
    ("poppins", True): "Poppins-Bold.ttf", ("poppins", False): "Poppins-Bold.ttf",
    ("inter", True): "Inter-SemiBold.otf", ("inter", False): "Inter-Regular.otf",
}


def _font_for(family: str, weight: int, size: float):
    from .generate.compose import _font

    bold = weight >= 600
    name = _FONT_FILES.get(((family or "").strip().lower(), bold)) or _FONT_FILES[("inter", bold)]
    return _font(name, max(4, int(round(size))))


def _rgba(hex_: str, opacity: float = 1.0) -> tuple:
    h = (hex_ or "#000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = int(h[6:8], 16) if len(h) == 8 else 255
    return (r, g, b, int(a * max(0.0, min(1.0, opacity))))


def _asset(asset_id: Optional[str], account_id: str):
    """A gallery image the account may use, as a Pillow RGBA image (never a URL fetch)."""
    from PIL import Image

    from . import gallery

    if not asset_id or not gallery.can_access(asset_id, account_id):
        return None
    data = gallery.load_image(asset_id)
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        if im.width * im.height > 40_000_000:
            return None
        return im.convert("RGBA")
    except Exception:
        return None


def _fit(im, w: int, h: int, mode: str):
    from PIL import ImageOps

    if mode == "contain":
        return ImageOps.contain(im, (max(1, w), max(1, h)))
    return ImageOps.fit(im, (max(1, w), max(1, h)))


def render_png(doc: CreativeDoc, account_id: Optional[str] = None) -> bytes:
    """Render an image document to PNG bytes at ``doc.width x doc.height``. Layers draw
    in ``z`` order (ties keep list order). Text wraps inside its box; image and logo
    layers draw gallery assets only. A stub: no kerning/effects, rotation applies to
    image-like layers only."""
    from PIL import Image, ImageDraw

    if not isinstance(doc, CreativeDoc):
        raise ValueError("render_png renders image documents")
    aid = _acct(account_id or doc.accountId)
    W, H = doc.width, doc.height
    canvas = Image.new("RGBA", (W, H), _rgba(doc.background.color or "#f4f7f9"))
    bg = _asset(doc.background.asset_id, aid)
    if bg is not None:
        c = doc.background.crop
        if c:
            bx, by = int(c.x * bg.width), int(c.y * bg.height)
            bg = bg.crop((bx, by, max(bx + 1, bx + int(c.w * bg.width)), max(by + 1, by + int(c.h * bg.height))))
        canvas.alpha_composite(_fit(bg, W, H, "cover"))

    for layer in sorted(doc.layers, key=lambda la: la.z):
        x, y, w, h = int(layer.x * W), int(layer.y * H), max(1, int(layer.w * W)), max(1, int(layer.h * H))
        tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        if isinstance(layer, ShapeLayer):
            fill = _rgba(layer.fill, layer.opacity)
            if layer.shape == "ellipse":
                d.ellipse((0, 0, w - 1, h - 1), fill=fill)
            else:
                d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(layer.radius * min(w, h) / 2), fill=fill)
        elif isinstance(layer, (ImageLayer, LogoLayer)):
            im = _asset(layer.asset_id, aid)
            if im is None:
                continue
            im = _fit(im, w, h, getattr(layer, "fit", "contain") if isinstance(layer, ImageLayer) else "contain")
            if layer.opacity < 1:
                im.putalpha(im.getchannel("A").point(lambda a: int(a * layer.opacity)))
            tile.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
        elif isinstance(layer, (TextLayer, CtaLayer)):
            if isinstance(layer, CtaLayer):
                d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(layer.radius * min(w, h)),
                                    fill=_rgba(layer.background, layer.opacity))
            font = _font_for(layer.font_family, layer.font_weight, layer.font_size)
            from .generate.compose import _wrap

            lines = _wrap(d, layer.text, font, w) if layer.text else []
            lh = int(layer.font_size * 1.2)
            ty = (h - lh * len(lines)) // 2 if isinstance(layer, CtaLayer) else 0
            align = "center" if isinstance(layer, CtaLayer) else layer.align
            for line in lines:
                tw = d.textlength(line, font=font)
                tx = (w - tw) / 2 if align == "center" else (w - tw if align == "right" else 0)
                d.text((tx, ty), line, font=font, fill=_rgba(layer.color, layer.opacity))
                ty += lh
        if layer.rotation:
            tile = tile.rotate(-layer.rotation, expand=True, resample=Image.BICUBIC)
            x -= (tile.width - w) // 2
            y -= (tile.height - h) // 2
        # composite only the part of the layer that lies on the canvas
        left, top = max(0, -x), max(0, -y)
        right, bottom = min(tile.width, W - x), min(tile.height, H - y)
        if right > left and bottom > top:
            canvas.alpha_composite(tile.crop((left, top, right, bottom)), (x + left, y + top))
    out = io.BytesIO()
    canvas.convert("RGB").save(out, "PNG", optimize=True)
    return out.getvalue()
