"""One bounded FIFO per tenant. A single atomic ledger prevents cancellation races."""

import hmac
import secrets
import time
from typing import Literal
from fastapi import HTTPException, Request
from pydantic import Field
from .. import accounts, users, auth, clients
from ..config import load_brands
from ..intelligence.features import Strict
from ..store import get_store
from .common import Source, setting, require, verify, read_page, commit

QUEUE = "web.browser.v1"


class Run(Source):
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,90}$")
    recipe: Literal["layout-v1"] = "layout-v1"


class Metrics(Strict):
    width: Literal[390, 1440]
    overflow: bool
    headings: int = Field(ge=0, le=100000)
    missing_alt: int = Field(ge=0, le=100000)
    main: bool
    title: bool


class Lease(Strict):
    id: str = Field(pattern=r"^br[a-f0-9]{32}$")
    token: str = Field(pattern=r"^[a-f0-9]{64}$")


class Finish(Lease):
    checks: list[Metrics] | None = Field(None, min_length=2, max_length=2)


def worker_key(aid):
    key = setting("ADPILOT_BROWSER_KEYS").get(aid)
    return (
        key
        if aid
        and isinstance(key, str)
        and len(key) >= 32
        and key.isascii()
        and key.isprintable()
        and key.strip() == key
        else ""
    )


def authenticate(request: Request):
    aid = request.headers.get("X-Web-Account", "")
    secret = worker_key(aid)
    if not secret or not hmac.compare_digest(
        secret.encode(), request.headers.get("X-Web-Token", "").encode()
    ):
        raise HTTPException(403, "worker credentials required")
    require(aid, "browser")
    return aid


def load(aid):
    rec = get_store().control_read(aid, QUEUE)
    items = rec.get("items", [])
    for item in items:
        if item["status"] in ("queued", "running") and time.time() >= item["expires"]:
            item["status"] = "expired"
    return rec, items


def save(aid, rec, items, *, expires=None):
    from ..api.tool_control import row

    commit(aid, [row(QUEUE, rec, {"items": items})], expires=expires)


def public(item):
    return {
        k: item[k] for k in ("id", "brand", "status", "created", "checks", "recipe")
    }


def find(items, rid):
    for item in items:
        if item["id"] == rid:
            return item
    raise HTTPException(404, "unknown run")


def start(aid, brand, actor, req, *, pilot_user=None):
    from ..api.tool_control import digest

    verify(aid, brand, req)
    if not worker_key(aid) and pilot_user is None:
        raise HTTPException(503, "worker unconfigured")
    rec, items = load(aid)
    rid = "br" + digest([aid, actor, req.request_id])[:32]
    for item in items:
        if item["id"] == rid:
            if item["source"] != req.model_dump():
                raise HTTPException(409, "request changed")
            return public(item)
    pending = [x for x in items if x["status"] in ("queued", "running")]
    if len(pending) >= 8:
        raise HTTPException(429, "browser queue full")
    if len(items) >= 50:
        items.remove(next(x for x in items if x not in pending))
    now = time.time()
    job = dict(
        id=rid,
        actor=actor,
        source=req.model_dump(),
        brand=req.brand,
        status="queued",
        created=now,
        expires=now + 300,
        checks=[],
        recipe=req.recipe,
    )
    items.append(job)
    if pilot_user is not None:
        from .cloud_browser import enqueue

        return enqueue(aid, pilot_user, job, rec, items)
    save(aid, rec, items)
    return public(job)


def cancel(aid, rid, actor):
    rec, items = load(aid)
    item = find(items, rid)
    if item["actor"] != actor["id"] and actor["role"] != "owner":
        raise HTTPException(403, "only author or owner may cancel")
    if item["status"] in ("queued", "running"):
        item["status"] = "cancelled"
        save(aid, rec, items, expires=item["expires"])
    return public(item)


def eligible(aid, item):
    user = users.get_user_by_id(item["actor"])
    if (
        not user
        or accounts.current_account_id(user) != aid
        or not auth.role_at_least(user.get("role"), "editor")
        or not clients.brand_allowed(user, item["brand"])
    ):
        raise HTTPException(403, "actor no longer authorized")
    try:
        accounts.assert_active(accounts.get_or_create(aid))
    except accounts.AccountInactive:
        raise HTTPException(403, "inactive account") from None
    b = load_brands(account_id=aid).get(item["brand"])
    if not b:
        raise HTTPException(404, "brand removed")
    verify(aid, b, Run(**item["source"]))
    return b


def leased(aid, req):
    from ..api.tool_control import digest

    rec, items = load(aid)
    item = find(items, req.id)
    if item["status"] != "running" or not hmac.compare_digest(
        item["lease"], digest(req.token)
    ):
        raise HTTPException(409, "lease inactive")
    return rec, items, item


def check_lease(aid, req):
    _, _, item = leased(aid, req)
    eligible(aid, item)
    # Re-read after the account and brand lookups to observe cancellation.
    leased(aid, req)


def claim(aid):
    from ..api.tool_control import digest

    rec, items = load(aid)
    item = next(
        (x for x in items if x["status"] == "queued" and not x.get("pilot")), None
    )
    if not item:
        return {"job": None}
    lease = Lease(id=item["id"], token=secrets.token_hex(32))
    item.update(status="running", lease=digest(lease.token), expires=time.time() + 75)
    save(aid, rec, items, expires=min(item["created"] + 300, item["expires"]))
    try:
        page = read_page(aid, eligible(aid, item), Run(**item["source"]))
        if len(page.encode()) > 1500000:
            raise ValueError()
        check_lease(aid, lease)
    except Exception:
        finish(aid, Finish(**lease.model_dump(), checks=None))
        return {"job": None}
    return {"job": lease.model_dump(), "html": page}


def finish(aid, req):
    # Another operator may be adding a different run to the same FIFO.
    for attempt in range(3):
        try:
            return _finish(aid, req)
        except HTTPException as exc:
            if exc.status_code != 409 or attempt == 2:
                raise


def _finish(aid, req):
    rec, items, item = leased(aid, req)
    if req.checks is not None:
        eligible(aid, item)
        if [m.width for m in req.checks] != [390, 1440]:
            raise HTTPException(422, "invalid viewports")
        item["checks"] = [m.model_dump() for m in req.checks]
    item["status"] = "completed" if req.checks else "failed"
    save(aid, rec, items, expires=item["expires"])
    return public(item)
