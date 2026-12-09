"""Persist generated ad images so past campaigns keep their pictures.

Background: ``/generate`` returns each composed image inline as a ``data:`` URL and
then STRIPPED it before saving the campaign to history — so nothing was ever stored
and the dashboard's recent campaigns had no pictures ("where are the pictures?").

This module writes each generated image to a small on-disk gallery keyed by a random
128-bit id; the API serves it back at ``/gallery/<id>.png`` and the saved campaign
keeps the ``image_url`` (only the heavy base64 blob is dropped).

Location: ``ADPILOT_GALLERY_DIR`` if set, else ``<ADPILOT_DATA_DIR or ./data>/gallery``.
For a horizontally-scaled / stateless deploy, point that at a shared volume, or swap
the ``save``/``path_for`` pair for an R2 (S3) client — the call sites only use those two.
"""
from __future__ import annotations

import base64
import os
import re
import secrets as _secrets
from pathlib import Path
from typing import Optional, Tuple

_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def _dir() -> Path:
    base = os.environ.get("ADPILOT_GALLERY_DIR")
    if not base:
        base = os.path.join(os.environ.get("ADPILOT_DATA_DIR", "data"), "gallery")
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _decode(image: object) -> Optional[bytes]:
    """Accept a ``data:`` URL string or raw bytes; return the image bytes or None."""
    if isinstance(image, (bytes, bytearray)):
        return bytes(image)
    if isinstance(image, str) and image.startswith("data:") and "," in image:
        try:
            return base64.b64decode(image.split(",", 1)[1])
        except Exception:
            return None
    return None


def save(image: object) -> Optional[Tuple[str, str]]:
    """Persist an image (``data:`` URL or bytes). Returns ``(image_id, url)`` or None
    if the input isn't a usable image or the write fails (never raises)."""
    data = _decode(image)
    if not data:
        return None
    image_id = _secrets.token_hex(16)
    try:
        (_dir() / f"{image_id}.png").write_bytes(data)
    except Exception:
        return None
    return image_id, f"/gallery/{image_id}.png"


def path_for(image_id: str) -> Optional[Path]:
    """Resolve an image id to its file, rejecting anything that isn't a clean 32-hex
    id (no path traversal, no extension tricks). Returns None if missing/invalid."""
    image_id = (image_id or "")
    if image_id.endswith(".png"):
        image_id = image_id[:-4]
    if not _ID_RE.match(image_id):
        return None
    d = _dir()
    p = d / f"{image_id}.png"
    try:
        if p.resolve().parent != d.resolve():  # defence in depth
            return None
    except Exception:
        return None
    return p if p.is_file() else None
