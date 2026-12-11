"""Media bytes for networks that need an upload (LinkedIn, X, YouTube, TikTok file
upload, Pinterest video) instead of fetching a URL themselves.

``load(url, kind=..., max_bytes=...)`` resolves, in order:

1. **AdPilot's own signed media URL** — ``<ADPILOT_PUBLIC_ORIGIN>/m/<kind>/<id>?exp=&sig=``
   (or the same path without the origin). The HMAC is verified with
   ``media_urls.verify`` and the bytes are read straight from the gallery; no HTTP
   request is made. A forged, expired or re-pointed URL is refused.
2. **Any other https URL** — fetched through ``netguard.safe_get`` (public hosts only,
   redirects re-validated), streamed with a hard byte cap.

Unsigned own paths (``/gallery/<id>``) are refused: the publish layer turns own media
into signed URLs, and a bare id carries no proof of which workspace owns it.

``is_own_signed(url)`` tells TikTok whether a URL is on the (verified) public origin.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlparse

from ._common import MB, NetworkError

_SIGNED_RE = re.compile(r"^/m/(image|video|jpeg)/([A-Za-z0-9_-]{8,128})$")
_OWN_UNSIGNED_RE = re.compile(r"^/(gallery|video/file)/")


@dataclass
class Media:
    data: bytes
    mime: str
    kind: str                     # image | video

    @property
    def size(self) -> int:
        return len(self.data)

    @property
    def ext(self) -> str:
        return {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp",
                "video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}.get(self.mime, "bin")


def sniff(data: bytes) -> Optional[str]:
    """The MIME type from magic bytes (the only types we upload), else None."""
    h = data[:16]
    if h.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if h.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if h[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
        return "image/webp"
    if h[4:8] == b"ftyp":
        return "video/quicktime" if h[8:10] == b"qt" else "video/mp4"
    if h.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    return None


def _origin() -> str:
    from ...media_urls import public_origin

    return public_origin().rstrip("/")


def _own_signed(url: str):
    """``(kind, media_id, exp, sig)`` when ``url`` is an AdPilot signed media URL."""
    p = urlparse(url)
    if p.scheme or p.netloc:
        origin = _origin()
        if not origin or f"{p.scheme}://{p.netloc}".lower() != origin.lower():
            return None
    m = _SIGNED_RE.match(p.path or "")
    if not m:
        return None
    q = parse_qs(p.query or "")
    return m.group(1), m.group(2), (q.get("exp") or [""])[0], (q.get("sig") or [""])[0]


def is_own_signed(url: str) -> bool:
    return bool(url and urlparse(url).scheme == "https" and _own_signed(url))


def _verify(kind: str, mid: str, exp: str, sig: str) -> bool:
    from ... import media_urls

    # kind "jpeg" (an Instagram rendition) verifies only where media_urls knows that kind
    return bool(media_urls.verify(kind, mid, exp, sig))


def _check(data: bytes, kind: str, max_bytes: int, display: str) -> Media:
    if not data:
        raise NetworkError("permanent", "the media file is empty or missing")
    if len(data) > max_bytes:
        raise NetworkError("permanent", f"the {kind} is too large for {display} "
                                        f"({len(data) // MB} MB; limit {max_bytes // MB} MB)")
    mime = sniff(data)
    if not mime or not mime.startswith(kind + "/"):
        raise NetworkError("permanent", f"the media is not a supported {kind} file")
    return Media(data=data, mime=mime, kind=kind)


def load(url: str, *, kind: str, max_bytes: int, display: str = "the network") -> Media:
    """The bytes of ``url`` as a :class:`Media` (see module doc). Raises
    :class:`NetworkError` (``permanent``) when the media is unusable."""
    if not url or len(url) > 4096:
        raise NetworkError("permanent", "no media to upload")
    own = _own_signed(url)
    if own:
        skind, mid, exp, sig = own
        if not _verify(skind, mid, exp, sig):
            raise NetworkError("permanent", "the media link has expired or is invalid; publish again")
        from ... import gallery

        data = gallery.load_video(mid) if skind == "video" else gallery.load_image(mid)
        if skind == "jpeg" and data is None:
            data = gallery.load_image(mid)
        return _check(data or b"", kind, max_bytes, display)
    p = urlparse(url)
    if _OWN_UNSIGNED_RE.match(p.path or "") and not p.netloc:
        raise NetworkError("permanent", "own media must be published through a signed media link")
    if p.scheme != "https":
        raise NetworkError("permanent", "media must be an https:// URL")
    from ... import netguard

    try:
        resp = netguard.safe_get(url, timeout=60, stream=True,
                                 headers={"User-Agent": "AdPilot-media-fetch/1.0"})
    except netguard.UnsafeURLError:
        raise NetworkError("permanent", "the media URL points at a non-public address") from None
    except Exception as e:
        raise NetworkError("transient", f"could not download the media ({type(e).__name__})") from None
    try:
        if resp.status_code >= 400:
            raise NetworkError("permanent", f"the media URL answered HTTP {resp.status_code}")
        declared = resp.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > max_bytes:
            raise NetworkError("permanent", f"the {kind} is too large for {display}")
        buf = bytearray()
        for chunk in resp.iter_content(chunk_size=256 * 1024):
            buf.extend(chunk)
            if len(buf) > max_bytes:
                raise NetworkError("permanent", f"the {kind} is too large for {display}")
        return _check(bytes(buf), kind, max_bytes, display)
    finally:
        try:
            resp.close()
        except Exception:
            pass
