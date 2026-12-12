"""Creative documents (see adpilot/creative_doc.py), scoped to the caller's account.

* ``GET  /creatives/{id}``           — the current document (viewer+).
* ``PUT  /creatives/{id}``           — save a new version (editor+). Body: the document
  (``kind`` image|video; ``id`` must match the path or be omitted). Optional query
  ``expected_version`` -> 409 if the document moved on since the editor loaded it.
* ``GET  /creatives/{id}/versions``  — version history, newest first (viewer+).
* ``POST /creatives/{id}/render``    — render an image document to PNG, store it in
  the account's gallery and return ``{image_id, url, version}`` (editor+). Free.

Another account's document is always 404.
"""
from __future__ import annotations

from typing import Optional

from fastapi import Body, Depends, HTTPException
from pydantic import ValidationError

from .. import creative_doc as cd
from .deps import check_brand_access, current_account_id, new_router, require_role

router = new_router(tags=["creatives"])


def _get(doc_id: str, aid: str, user: dict) -> dict:
    rec = cd.get_doc(doc_id, aid)
    if not rec:
        raise HTTPException(404, "unknown creative")
    check_brand_access(user, rec.get("brand"))
    return rec


@router.get("/creatives/{doc_id}")
def creative_get(doc_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    return _get(doc_id, aid, _r)


@router.put("/creatives/{doc_id}")
def creative_put(doc_id: str, body: dict = Body(...), expected_version: Optional[int] = None,
                 _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    data = dict(body or {})
    if data.get("id") not in (None, doc_id):
        raise HTTPException(400, "document id does not match the path")
    data["id"] = doc_id
    data.pop("accountId", None)          # ownership is decided server-side
    prev = cd.get_doc(doc_id, aid)
    if prev:                             # a client-restricted member edits its clients' work only
        check_brand_access(_r, prev.get("brand"))
    check_brand_access(_r, data.get("brand"))
    try:
        doc = cd.parse_doc(data)
    except ValidationError as e:
        raise HTTPException(422, [{"loc": err["loc"], "msg": err["msg"]} for err in e.errors()[:20]])
    try:
        return cd.save_doc(doc, aid, expected_version=expected_version)
    except cd.VersionConflict as e:
        raise HTTPException(409, {"detail": "the creative changed since you opened it",
                                  "current_version": e.current})
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/creatives/{doc_id}/versions")
def creative_versions(doc_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    _get(doc_id, aid, _r)
    return {"id": doc_id, "versions": cd.list_versions(doc_id, aid)}


@router.post("/creatives/{doc_id}/render")
def creative_render(doc_id: str, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from .. import gallery

    rec = _get(doc_id, aid, _r)
    doc = cd.parse_doc(rec)
    if not isinstance(doc, cd.CreativeDoc):
        raise HTTPException(400, "only image creatives render to PNG")
    png = cd.render_png(doc, aid)
    saved = gallery.save(png, account_id=aid)
    if not saved:
        raise HTTPException(500, "could not store the rendered image")
    return {"image_id": saved[0], "url": saved[1], "version": rec.get("version")}
