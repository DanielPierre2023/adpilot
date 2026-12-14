"""``GET /help/api/articles?lang=xx`` — the help center as structured JSON for the
studio's Help view (static/ext/95-help.js).

Public like ``/help`` itself (no session needed, nothing personal in the answer): the
same articles in the same language, rendered by :func:`adpilot.help_center.payload`
with the studio labels already substituted, as runs of plain text the studio renders
with ``textContent`` (never HTML). Cached for a few minutes per language — the content
only changes with a deploy or a catalog change.
"""
from __future__ import annotations

from fastapi import Depends, Request
from fastapi.responses import JSONResponse

from .. import help_center, public_site
from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["help"])
PATH = "/help/api/articles"
register_public_path(PATH)
_CACHE = "public, max-age=300"


@router.get(PATH)
def help_articles(request: Request, _u=Depends(optional_user)):
    """The help articles in the visitor's language (``?lang=`` or ``Accept-Language``)."""
    lang, _explicit = public_site.pick_lang(request)
    lang = public_site.content_lang("/help", lang)
    return JSONResponse(help_center.payload(lang), headers={"Cache-Control": _CACHE, "Vary": "Accept-Language",
                                                            "X-Content-Type-Options": "nosniff"})
