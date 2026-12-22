"""Appearance management. Only accept decoded image pixels, never remote URLs."""
import base64
import io
import secrets
import time

from PIL import Image, ImageOps

from .. import gallery
from ..store.records import MAX_LIMIT, PLATFORM
from . import motion
from . import LOOKS_MAX, TWINS, _put, clean, face_image_id, pl, scripts


def normalize(data):
    try:
        header, payload = data.split(",", 1)
        if header not in {"data:image/" + t + ";base64" for t in ("png", "jpeg", "webp")} or len(payload) > 12_000_000:
            raise ValueError
        with Image.open(io.BytesIO(base64.b64decode(payload, validate=True)), formats=["PNG", "JPEG", "WEBP"]) as im:
            if min(im.size) < 256 or im.width * im.height > 16_000_000 or getattr(im, "is_animated", False):
                raise ValueError
            frame = ImageOps.exif_transpose(im).convert("RGBA")
            frame.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            if not frame.getbbox():
                raise ValueError
            buf = io.BytesIO()
            frame.info.clear()
            frame.save(buf, "PNG")
            return buf.getvalue()
    except (ValueError, OSError, Image.DecompressionBombError, SyntaxError) as e:
        raise ValueError("Use a still PNG, JPEG or WebP, at least 256 px per side and up to 16 MP.") from e


def idle(aid, rec):
    rows = pl._store().list_records(scripts.SCRIPTS, aid, where={"twinId": rec["id"], "status": "rendering"}, limit=1)
    if rows or rec.get("status") == "checking" or (rec.get("voice") or {}).get("status") == "cloning" or any(
        x.get("status", "ready") not in ("ready", "failed") for x in rec.get("looks", [])
    ):
        raise ValueError("Wait for active work on this twin to finish.")


def change(aid, rec, action, image="", name="", selected=None, authorized=False, video_id=None):
    idle(aid, rec)
    tid = rec["id"]
    old = rec.get("portraitId")
    if action == "default":
        if not selected or not face_image_id(rec, selected) or not pl._owned(selected, aid):
            raise ValueError("Choose an available appearance.")
        rec["defaultLookId"] = selected
    elif action == "remove":
        if not old:
            return rec
        if not pl._owned(old, aid):
            raise ValueError("Cannot verify ownership.")
        rows = pl._store().list_records(TWINS, aid, limit=MAX_LIMIT)
        if len(rows) >= MAX_LIMIT or any(
            x.get("status") != "deleted" and (
                (x["id"] != tid and x.get("portraitId") == old)
                or any(lk.get("imageId") == old for lk in x.get("looks", []))
            ) for x in rows
        ):
            raise ValueError("This photo may be shared. Replace the other references first.")
        # Keep ownership intact on a storage failure so the deletion can be retried.
        store = pl._store()
        if not gallery.delete_local(old) and not store.delete_media([old]):
            raise ValueError("Storage did not confirm removal. Please retry.")
        rec.update(portraitId=None, portraitUrl=None)
        rec = _put(rec, tid, aid)
        store.delete_record(gallery.MEDIA_COLLECTION, old, aid)
        store.delete_record(gallery.OWNER_COLLECTION, old, PLATFORM)
        return rec
    elif action in ("replace", "import", "motion"):
        if not authorized:
            raise ValueError("Confirm permission to use this image with this identity and voice.")
        looks = rec.setdefault("looks", [])
        if action != "replace" and (rec.get("status") != "ready" or
                                  sum(x.get("status") != "failed" for x in looks) >= LOOKS_MAX):
            raise ValueError("Verify the twin and check its appearance limit.")
        movie, pixels = motion.prepare(aid, video_id) if action == "motion" else (None, normalize(image))
        saved = gallery.save(pixels, account_id=aid)
        if not saved or not pl._owned(saved[0], aid):
            raise ValueError("Image storage unavailable.")
        mid, url = saved
        clip = gallery.save_video(movie, account_id=aid, durable=True) if movie else None
        if movie and (not clip or not pl._owned(clip[0], aid)):
            gallery.erase_media([mid], aid)
            raise ValueError("Movie storage unavailable.")
        if action == "replace":
            rec.update(portraitId=mid, portraitUrl=url, portraitAttestedAt=time.time())
        else:
            looks.append(dict(id="lk" + secrets.token_hex(6), imageId=mid, url=url, status="ready",
                              prompt=clean(name, 80) or "Imported", imported=True, motionId=clip[0] if clip else None, attestedAt=time.time()))
        try:
            return _put(rec, tid, aid)
        except Exception:
            gallery.erase_media([mid, clip[0]] if clip else [mid], aid)
            raise
    else:
        raise ValueError("Unknown action.")
    return _put(rec, tid, aid)
