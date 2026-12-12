"""Media references in publish requests: parse, authorise, inspect, and sign.

A publish request names its media by reference. Accepted forms:

* the account's own media, as the studio shows it: ``/gallery/<id>``,
  ``/gallery/<id>.png``, ``/video/file/<id>``, or a bare id with ``type`` (also as an
  absolute URL on ``ADPILOT_PUBLIC_ORIGIN``, which is ownership-checked the same way);
* an external ``https://`` URL (the NETWORK downloads it; AdPilot never fetches it,
  so no SSRF surface here, and it cannot be dimension-checked).

Own media must belong to the caller's account (``gallery.can_access``); anything
else is refused before it is queued. When a post goes out, own media is turned into
a signed, expiring public URL (``media_urls.sign`` + ``absolute``) that the network
downloads. Instagram accepts JPEG only, so IG images are signed as kind ``jpeg``
(served transcoded by ``GET /m/jpeg/<id>``).

:func:`inspect` reads width/height (Pillow) for images and duration/size for MP4s
(from the ``mvhd``/``tkhd`` boxes, no ffprobe needed) for the spec checks in
``publish/specs.py``.
"""
from __future__ import annotations

import io
import re
import struct
from dataclasses import asdict, dataclass
from typing import Optional
from urllib.parse import urlparse

TYPES = ("image", "video")
SIGNED_TTL = 2 * 24 * 3600          # networks fetch within minutes; IG containers live 24 h
_OWN_RE = re.compile(r"^/(gallery|video/file|m/(?:image|video|jpeg))/([A-Za-z0-9_-]{8,128})(?:\.(?:png|mp4))?(?:\?.*)?$")


class MediaError(ValueError):
    """A media reference that is malformed or not the caller's."""


@dataclass
class MediaRef:
    type: str                         # image | video
    media_id: Optional[str] = None    # own media
    url: Optional[str] = None         # external https URL
    alt: str = ""
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None
    bytes: Optional[int] = None

    @property
    def aspect(self) -> Optional[float]:
        if self.width and self.height:
            return self.width / self.height
        return None

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v not in (None, "")}

    @classmethod
    def from_dict(cls, d: dict) -> "MediaRef":
        return cls(**{k: d.get(k) for k in ("type", "media_id", "url", "alt", "width", "height",
                                            "duration", "bytes") if d.get(k) is not None})


def _is_own_origin(u) -> bool:
    """Whether a parsed https URL points at this app's public origin."""
    from .. import media_urls

    origin = media_urls.public_origin()
    if not origin:
        return False
    o = urlparse(origin)
    return (u.hostname or "").lower() == (o.hostname or "").lower() and (u.port or 443) == (o.port or 443)


def parse(ref, type_hint: Optional[str] = None, alt: str = "") -> MediaRef:
    """A :class:`MediaRef` from a string or ``{"type", "url"|"id", "alt"}``."""
    if isinstance(ref, dict):
        type_hint = ref.get("type") or type_hint
        alt = ref.get("alt") or alt
        ref = ref.get("url") or ref.get("id") or ref.get("media_id") or ""
    s = str(ref or "").strip()
    if not s or len(s) > 2048:
        raise MediaError("empty or oversized media reference")
    alt = str(alt or "")[:1000]
    m = _OWN_RE.match(s)
    if m:
        kind = "video" if m.group(1) in ("video/file", "m/video") or s.endswith(".mp4") else "image"
        return MediaRef(type=type_hint if type_hint in TYPES else kind, media_id=m.group(2), alt=alt)
    if re.fullmatch(r"[A-Za-z0-9_-]{8,128}", s):
        if type_hint not in TYPES:
            raise MediaError("a bare media id needs a type (image or video)")
        return MediaRef(type=type_hint, media_id=s, alt=alt)
    u = urlparse(s)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise MediaError("media must be your own AdPilot media or an https:// URL")
    # An absolute URL on this app's own public origin names own media: it is checked
    # for ownership like the relative form, never accepted as an "external" URL.
    m = _OWN_RE.match((u.path or "") + (f"?{u.query}" if u.query else "")) if _is_own_origin(u) else None
    if m:
        kind = "video" if m.group(1) in ("video/file", "m/video") or u.path.endswith(".mp4") else "image"
        return MediaRef(type=type_hint if type_hint in TYPES else kind, media_id=m.group(2), alt=alt)
    if type_hint not in TYPES:
        path = u.path.lower()
        type_hint = "video" if path.endswith((".mp4", ".mov")) else "image"
    return MediaRef(type=type_hint, url=s, alt=alt)


def authorize(ref: MediaRef, account_id: str) -> None:
    """Refuse own-media references that the account may not use."""
    if ref.media_id is None:
        return
    from .. import gallery

    if not gallery.can_access(ref.media_id, account_id):
        raise MediaError("that media does not belong to this workspace")


def load_bytes(ref: MediaRef) -> Optional[bytes]:
    if ref.media_id is None:
        return None
    from .. import gallery

    return gallery.load_video(ref.media_id) if ref.type == "video" else gallery.load_image(ref.media_id)


def inspect(ref: MediaRef) -> MediaRef:
    """Fill width/height/duration/bytes for own media (best effort, never raises)."""
    data = None
    try:
        data = load_bytes(ref)
    except Exception:
        data = None
    if not data:
        return ref
    ref.bytes = len(data)
    if ref.type == "image":
        try:
            from PIL import Image

            with Image.open(io.BytesIO(data)) as im:
                ref.width, ref.height = im.size
        except Exception:
            pass
    else:
        info = mp4_info(data)
        ref.duration = info.get("duration")
        ref.width = info.get("width") or ref.width
        ref.height = info.get("height") or ref.height
    return ref


def public_url(ref: MediaRef, *, jpeg: bool = False, ttl: int = SIGNED_TTL) -> str:
    """The URL the network downloads: external URLs as given, own media signed."""
    if ref.url:
        return ref.url
    from .. import media_urls

    kind = "video" if ref.type == "video" else ("jpeg" if jpeg else "image")
    return media_urls.absolute(media_urls.sign(ref.media_id, kind=kind, ttl=ttl))


# --------------------------------------------------------------------------- #
# MP4 box reader (duration + display size), enough for spec checks
# --------------------------------------------------------------------------- #
_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}


def _boxes(data: bytes, start: int, end: int):
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return
            size = struct.unpack(">Q", data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return
        yield typ, i + hdr, i + size
        i += size


def mp4_info(data: bytes) -> dict:
    """``{"duration": seconds, "width": px, "height": px}`` from an MP4/MOV (or {})."""
    out: dict = {}
    try:
        for typ, s, e in _boxes(data, 0, len(data)):
            if typ != b"moov":
                continue
            for t2, s2, e2 in _boxes(data, s, e):
                if t2 == b"mvhd":
                    ver = data[s2]
                    if ver == 1:
                        ts, dur = struct.unpack(">IQ", data[s2 + 20:s2 + 32])
                    else:
                        ts, dur = struct.unpack(">II", data[s2 + 12:s2 + 20])
                    if ts:
                        out["duration"] = round(dur / ts, 3)
                elif t2 == b"trak" and "width" not in out:
                    for t3, s3, e3 in _boxes(data, s2, e2):
                        if t3 == b"tkhd" and e3 - s3 >= 84:
                            w, h = struct.unpack(">II", data[e3 - 8:e3])
                            if w and h:
                                out["width"], out["height"] = w >> 16, h >> 16
            break
    except Exception:
        return out
    return out
