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
    left = max(0, int(exp) - int(time.time()))
    return Response(content=data, media_type="video/mp4" if kind == "video" else "image/png",
                    headers={"Cache-Control": f"public, max-age={min(left, 3600)}",
                             "X-Robots-Tag": "noindex"})
