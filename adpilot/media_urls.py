"""Signed, expiring public URLs for media — how a social platform (Instagram, TikTok,
LinkedIn, Pinterest ...) fetches an image or video it must download itself, without
a session and without making the media public.

    path = sign(media_id, kind="image", ttl=3600)   # "/m/image/<id>?exp=<unix>&sig=<mac>"
    url  = absolute(path)                           # "https://<public origin>/m/image/..."
    ok   = verify(kind, media_id, exp, sig)         # constant-time, rejects expired

``sig`` = base64url(HMAC-SHA256(key, "kind|id|exp"))[:32] where ``key`` is derived
from ADPILOT_AUTH_SECRET (label "adpilot-media-url-v1"), so URLs can't be forged or
re-pointed to another id/kind and stop working at ``exp``. The route
``GET /m/{kind}/{media_id}`` (adpilot/api/routes_media.py, a registered public path)
serves the bytes. Only sign ids the caller is allowed to access
(``gallery.can_access``) — a signed URL is a bearer capability until it expires.
TTL is capped at :data:`MAX_TTL` (7 days).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from typing import Optional

KINDS = ("image", "video", "jpeg")   # jpeg: an image served as JPEG (Instagram)
DEFAULT_TTL = 3600
MAX_TTL = 7 * 24 * 3600


def _key() -> bytes:
    from .auth import _secret

    return hmac.new(_secret(), b"adpilot-media-url-v1", hashlib.sha256).digest()


def _mac(kind: str, media_id: str, exp: int) -> str:
    msg = f"{kind}|{media_id}|{int(exp)}".encode("utf-8")
    return base64.urlsafe_b64encode(hmac.new(_key(), msg, hashlib.sha256).digest()).decode().rstrip("=")[:32]


def sign(media_id: str, kind: str = "image", ttl: int = DEFAULT_TTL, now: Optional[float] = None) -> str:
    from .gallery import clean_id

    mid = clean_id(media_id)
    if not mid:
        raise ValueError("invalid media id")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    ttl = max(1, min(MAX_TTL, int(ttl)))
    exp = int((now if now is not None else time.time()) + ttl)
    return f"/m/{kind}/{mid}?exp={exp}&sig={_mac(kind, mid, exp)}"


def verify(kind: str, media_id: str, exp, sig: str, now: Optional[float] = None) -> bool:
    from .gallery import clean_id

    mid = clean_id(media_id)
    if not mid or kind not in KINDS or not sig:
        return False
    try:
        exp_i = int(exp)
    except (TypeError, ValueError):
        return False
    if exp_i < (now if now is not None else time.time()):
        return False
    if exp_i - (now if now is not None else time.time()) > MAX_TTL + 60:
        return False
    try:
        return hmac.compare_digest(str(sig), _mac(kind, mid, exp_i))
    except Exception:
        return False


def public_origin() -> str:
    po = (os.environ.get("ADPILOT_PUBLIC_ORIGIN", "") or "").strip()
    if po:
        return (po if "://" in po else "https://" + po).rstrip("/")
    for a in (os.environ.get("ADPILOT_ALLOWED_ORIGINS", "") or "").split(","):
        a = a.strip()
        if a:
            return (a if "://" in a else "https://" + a).rstrip("/")
    return ""


def absolute(path: str, origin: Optional[str] = None) -> str:
    """An absolute https URL for a signed path (social platforms need one)."""
    base = (origin or public_origin()).rstrip("/")
    if not base:
        raise RuntimeError("ADPILOT_PUBLIC_ORIGIN is not set: cannot build a public media URL")
    return base + path
