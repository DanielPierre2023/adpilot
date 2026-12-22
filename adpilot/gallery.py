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

Ownership (tenant isolation): every saved image/video gets a ``media`` record under
the owning account (``{kind, mime, bytes, createdAt}``) and a platform-level
``media_owner`` index record (``{owner}``) so the serve routes can answer "whose is
this id?" in one read. ``can_access(media_id, account_id)`` is what /gallery/<id> and
/video/file/<id> enforce: the owner (and the platform admin) only. Media saved before
ownership existed has no owner record; it stays readable by signed-in users until
``scripts/migrate_legacy_media.py`` (``adpilot/media_migrate.py``) has bound it to its
tenant and reports 0 remaining from a scan that read every row (none truncated), or
``ADPILOT_SERVE_LEGACY_MEDIA=0``. Social
platforms that must fetch a file without a session get an HMAC-signed expiring URL
from ``adpilot/media_urls.py`` instead.
"""
from __future__ import annotations

import base64
import os
import re
import secrets as _secrets
from pathlib import Path
from typing import Optional, Tuple

from .store.records import HOUSE_CAST

_ID_RE = re.compile(r"^[0-9a-f]{32}$")
# a media id as it appears in URLs: our 32-hex disk ids or a Convex storage id
MEDIA_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
MEDIA_COLLECTION = "media"
OWNER_COLLECTION = "media_owner"


def clean_id(media_id: object) -> Optional[str]:
    """The bare id (no .png/.mp4 suffix) if it is a well-formed media id, else None."""
    m = str(media_id or "")
    for ext in (".png", ".mp4"):
        if m.endswith(ext):
            m = m[: -len(ext)]
    return m if MEDIA_ID_RE.match(m) else None


def _account(account_id: Optional[str]) -> str:
    if account_id is None:
        from .request_ctx import get_account

        account_id = get_account()
    return (account_id or "").strip().lower() or "default"


def record_owner(media_id: str, kind: str, account_id: Optional[str], size: int = 0) -> None:
    """Record who owns a media id. Best effort: never raises (the bytes are saved)."""
    mid = clean_id(media_id)
    if not mid:
        return
    try:
        from datetime import datetime, timezone

        from .store import get_store
        from .store.records import PLATFORM

        acct = _account(account_id)
        s = get_store()
        s.put_record(MEDIA_COLLECTION, mid, {"kind": kind, "bytes": int(size),
                     "mime": {"video": "video/mp4", "audio": "audio/mpeg"}.get(kind, "image/png"),
                     "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}, acct)
        s.put_record(OWNER_COLLECTION, mid, {"owner": acct, "kind": kind}, PLATFORM)
    except Exception:
        pass


class OwnerLookupError(RuntimeError):
    """The owner index could not be read (store unavailable)."""


def owner_lookup(media_id: str) -> Tuple[bool, Optional[str]]:
    """``(True, owner)`` for owned media, ``(False, None)`` for legacy (unrecorded)
    media. Raises :class:`OwnerLookupError` when the index cannot be read — a failed
    read is never mistaken for "legacy"."""
    mid = clean_id(media_id)
    if not mid:
        return False, None
    try:
        from .store import get_store
        from .store.records import PLATFORM

        rec = get_store().get_record(OWNER_COLLECTION, mid, PLATFORM)
    except Exception as e:
        raise OwnerLookupError(type(e).__name__) from None
    owner = (rec or {}).get("owner")
    return (True, owner) if owner else (False, None)


def owner_of(media_id: str) -> Optional[str]:
    """The owning account of a media id, or None for legacy (unrecorded) media or
    when the index cannot be read."""
    try:
        return owner_lookup(media_id)[1]
    except OwnerLookupError:
        return None


def legacy_media_served() -> bool:
    """Whether media with no owner record is still served to signed-in users.

    Off when ``ADPILOT_SERVE_LEGACY_MEDIA`` is ``0``, and off automatically once the
    legacy media migration (``adpilot/media_migrate.py``) has completed with no
    legacy reference remaining and no collection cut off at the row cap. Otherwise on (the default ``1``), so media saved
    before ownership existed keeps loading until it has been migrated."""
    if os.environ.get("ADPILOT_SERVE_LEGACY_MEDIA", "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    try:
        from . import media_migrate

        st = media_migrate.status(cached=True) or {}
    except Exception:
        return True          # status unreadable: keep the configured behaviour
    # off only after a complete run left nothing AND read every row (no truncated scan)
    return not media_migrate.safe_to_stop_serving(st)


_REF_RE = re.compile(r"^/gallery/([A-Za-z0-9_-]{8,128})(?:\.(?:png|jpe?g|webp))?$")


def ref_id(value: object) -> Optional[str]:
    """The media id behind a gallery reference such as ``/gallery/<id>`` (the form the
    brand kit saves an uploaded logo as), or None for anything else."""
    if not isinstance(value, str):
        return None
    m = _REF_RE.match(value.strip())
    return clean_id(m.group(1)) if m else None


def can_access(media_id: str, account_id: Optional[str], *, platform_admin: bool = False) -> bool:
    if not clean_id(media_id):
        return False
    if platform_admin:
        return True
    try:
        found, owner = owner_lookup(media_id)
    except OwnerLookupError:
        return False         # fail closed: an unreadable index must not make media "legacy"
    if not found:
        return legacy_media_served()
    if owner == HOUSE_CAST:
        return True          # the shared presenter cast's portraits: viewable by every signed-in account
    return owner == _account(account_id)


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


def save(image: object, account_id: Optional[str] = None) -> Optional[Tuple[str, str]]:
    """Persist an image (``data:`` URL or bytes). Returns ``(image_id, url)`` or None
    if the input isn't a usable image or the write fails (never raises).

    Prefers DURABLE storage (Convex file storage) so the picture survives container
    recycling; falls back to local disk only when the store has no durable backend (dev /
    JSON store) or the durable write fails. Either way the browser loads the image through
    our own ``/gallery/<id>`` path, so the storage backend is never exposed."""
    data = _decode(image)
    if not data:
        return None
    sid = _save_durable(data)
    if sid:
        record_owner(sid, "image", account_id, len(data))
        return sid, f"/gallery/{sid}"
    image_id = _secrets.token_hex(16)
    try:
        (_dir() / f"{image_id}.png").write_bytes(data)
    except Exception:
        return None
    record_owner(image_id, "image", account_id, len(data))
    return image_id, f"/gallery/{image_id}.png"


def _save_durable(data: bytes) -> Optional[str]:
    """Store bytes via the active store's durable image storage (if it has one). Returns a
    storage id or None. Never raises."""
    try:
        from .store import get_store

        saver = getattr(get_store(), "save_image", None)
        return saver(data) if saver else None
    except Exception:
        return None


def load_durable(image_id: str) -> Optional[bytes]:
    """Bytes for a durably-stored image id (Convex file storage), or None when this id is
    not a durable one or the store has no durable storage. Never raises."""
    image_id = clean_id(image_id)
    if not image_id:
        return None
    try:
        from .store import get_store

        getter = getattr(get_store(), "get_image", None)
        return getter(image_id) if getter else None
    except Exception:
        return None


def _requires_remote() -> bool:
    from .store import get_store
    return callable(getattr(get_store(), "save_image", None))


def save_video(data: bytes, account_id: Optional[str] = None, *, durable: bool = False) -> Optional[Tuple[str, str]]:
    """Persist MP4 bytes durably (Convex file storage) and return ``(id, url)`` where url
    is the same-origin ``/video/file/<id>``. Falls back to local disk. Never raises."""
    if not data:
        return None
    sid = _save_durable(data)
    if sid:
        record_owner(sid, "video", account_id, len(data))
        return sid, f"/video/file/{sid}"
    if durable and _requires_remote():
        return None
    vid = _secrets.token_hex(16)
    try:
        (_dir() / f"{vid}.mp4").write_bytes(data)
    except Exception:
        return None
    record_owner(vid, "video", account_id, len(data))
    return vid, f"/video/file/{vid}"


def save_audio(data: bytes, account_id: Optional[str] = None, *, protect: bool = False, durable: bool = False) -> Optional[Tuple[str, str]]:
    """Persist audio bytes (MP3) durably for the account; returns ``(id, "")`` (audio has
    no public url: it is read back server-side only, e.g. a twin's reference voice).
    Never raises."""
    if not data:
        return None
    if protect:
        import base64
        from . import crypto
        try:
            sealed = crypto.seal(base64.b64encode(data).decode(), "twin-audio:" + _account(account_id))
        except crypto.CryptoConfigError:
            return None
        data = b"APVOICE1:" + sealed.encode()
    sid = _save_durable(data)
    if sid:
        record_owner(sid, "audio", account_id, len(data))
        return sid, ""
    if durable and _requires_remote():
        return None
    aid_ = _secrets.token_hex(16)
    try:
        (_dir() / f"{aid_}.mp3").write_bytes(data)
    except Exception:
        return None
    record_owner(aid_, "audio", account_id, len(data))
    return aid_, ""


def load_audio(audio_id: str, *, require_protected: bool = False) -> Optional[bytes]:
    """Audio bytes for an id from :func:`save_audio` — durable store first, then local disk."""
    aid_ = clean_id(audio_id)
    if not aid_:
        return None
    d = load_durable(aid_)
    try:
        if d is None:
            p = _dir() / f"{aid_}.mp3"
            d = p.read_bytes() if p.is_file() else None
        if require_protected and not (d and d.startswith(b"APVOICE1:")):
            return None
        if d and d.startswith(b"APVOICE1:"):
            import base64
            from . import crypto
            owner = owner_of(aid_)
            if not owner:
                return None
            return base64.b64decode(crypto.open(d[9:].decode(), "twin-audio:"+owner), validate=True)
        return d
    except Exception:
        return None


def load_video(video_id: str) -> Optional[bytes]:
    """MP4 bytes for a video id — durable store first, then local disk. Never raises."""
    vid = clean_id(video_id)
    if not vid:
        return None
    d = load_durable(vid)
    if d is not None:
        return d
    try:
        p = _dir() / f"{vid}.mp4"
        return p.read_bytes() if p.is_file() else None
    except Exception:
        return None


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


def load_image(image_id: str) -> Optional[bytes]:
    """PNG bytes for an image id — durable store first, then local disk. Never raises."""
    d = load_durable(image_id)
    if d is not None:
        return d
    p = path_for(image_id)
    try:
        return p.read_bytes() if p else None
    except Exception:
        return None


def erase_media(media_ids, account_id: Optional[str]) -> int:
    """Erase media the account owns: the bytes (local file or durable blob), the owner
    index row and the account's media record. Ids the account does not own are skipped.
    Returns how many blobs went. Never raises (a deletion is best effort: the record the
    caller removes is what makes the item disappear from the studio)."""
    from .store import get_store
    from .store.records import PLATFORM

    acct = _account(account_id)
    try:
        s = get_store()
    except Exception:
        return 0
    durable, gone = [], 0
    for m in media_ids or []:
        mid = clean_id(m)
        if not mid:
            continue
        try:
            if not can_access(mid, acct):
                continue
        except Exception:
            continue
        if delete_local(mid):
            gone += 1
        else:
            durable.append(mid)
        for coll, a in ((OWNER_COLLECTION, PLATFORM), (MEDIA_COLLECTION, acct)):
            try:
                s.delete_record(coll, mid, a)
            except Exception:
                pass
    if durable:
        try:
            gone += int(s.delete_media(durable) or 0)
        except Exception:
            pass
    return gone


def delete_local(media_id: str) -> bool:
    """Delete a locally stored image/video file for ``media_id`` (GDPR erasure,
    retention). False when there is no local file (e.g. the media is durable)."""
    mid = clean_id(media_id)
    if not mid:
        return False
    d = _dir()
    removed = False
    for ext in (".png", ".mp4", ".mp3"):
        p = d / f"{mid}{ext}"
        try:
            if p.resolve().parent == d.resolve() and p.is_file():
                p.unlink()
                removed = True
        except Exception:
            pass
    return removed
