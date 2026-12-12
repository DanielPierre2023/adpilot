"""Signed public media URLs: ``GET /m/{kind}/{media_id}?exp=&sig=`` (see media_urls.py).

Public path (no session): the HMAC signature and expiry ARE the authorization. Used by
social platforms that download the creative themselves.
"""
from __future__ import annotations

import time

from fastapi import Depends, HTTPException
from fastapi.responses import Response

from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["media"])
register_public_path("/m/")


@router.get("/m/{kind}/{media_id}")
def signed_media(kind: str, media_id: str, exp: str = "", sig: str = "",
                 _u=Depends(optional_user)):
    from .. import gallery, media_urls

    if not media_urls.verify(kind, media_id, exp, sig):
        raise HTTPException(404, "not found")
    data = gallery.load_video(media_id) if kind == "video" else gallery.load_image(media_id)
    if data is None:
        raise HTTPException(404, "not found")
    media_type = "video/mp4" if kind == "video" else "image/png"
    if kind == "jpeg":                     # Instagram accepts JPEG only
        data = _to_jpeg(data)
        if data is None:
            raise HTTPException(404, "not found")
        media_type = "image/jpeg"
    left = max(0, int(exp) - int(time.time()))
    return Response(content=data, media_type=media_type,
                    headers={"Cache-Control": f"public, max-age={min(left, 3600)}",
                             "X-Robots-Tag": "noindex"})


JPEG_MAX_WIDTH = 1440               # Instagram's maximum image width


def _to_jpeg(data: bytes):
    """Re-encode an image as sRGB JPEG (quality 92), at most ``JPEG_MAX_WIDTH`` px wide
    (Instagram scales wider images down anyway, and this keeps 4K renders well under
    its 8 MB limit), or None if unreadable."""
    import io

    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as im:
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            if im.width > JPEG_MAX_WIDTH:
                im = im.resize((JPEG_MAX_WIDTH, max(1, round(im.height * JPEG_MAX_WIDTH / im.width))),
                               Image.LANCZOS)
            out = io.BytesIO()
            im.save(out, format="JPEG", quality=92, optimize=True)
            return out.getvalue()
    except Exception:
        return None
