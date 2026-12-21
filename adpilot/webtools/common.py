"""Shared controls for the opt-in web tools."""

import json
import os
import time
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import Field, field_validator

from ..brand import export
from ..intelligence.features import Strict
from ..store import get_store


def setting(name):
    try:
        value = json.loads(os.getenv(name, "{}"))
        if isinstance(value, dict):
            return value
    except ValueError:
        pass
    return {}


def enabled(aid, tool):
    tools = setting("ADPILOT_WEB_TOOLS").get(aid)
    return isinstance(tools, list) and tool in tools


def require(aid, tool):
    if not enabled(aid, tool):
        raise HTTPException(404, "web tool unavailable")


def commit(aid, rows, *, expires=None):
    if not get_store().control_commit(aid, rows, expires=expires):
        raise HTTPException(409, "record changed, reload before retrying")


def reserve(aid, kind, limit):
    from ..api.tool_control import row

    key = "webquota." + kind + datetime.now(timezone.utc).strftime(".%Y%m%d")
    store = get_store()
    for _ in range(5):
        old = store.control_read(aid, key)
        count = old.get("used", 0)
        if count >= limit:
            raise HTTPException(429, "daily request allowance exhausted")
        if store.control_commit(aid, [row(key, old, {"used": count + 1})]):
            return
    raise HTTPException(429, "busy, retry later")


class Source(Strict):
    brand: str = Field(min_length=1, max_length=200)
    origin: str = Field(min_length=9, max_length=300)
    path: str = Field("/", max_length=512)
    rights_confirmed: bool

    @field_validator("rights_confirmed")
    @classmethod
    def attested(cls, v):
        if not v:
            raise ValueError("confirm rights first")
        return v

    @field_validator("path")
    @classmethod
    def path_only(cls, v):
        if not export.valid_path(v) or "//" in v:
            raise ValueError("plain origin-relative path required")
        return v


def approved(aid, brand):
    origin, _ = export.origin_for(aid, brand.url)
    # Wildcard grants from the legacy export service do not authorize a browser.
    allowed = setting("ADPILOT_EXPORT_ORIGINS").get(aid)
    if not isinstance(allowed, list) or origin not in allowed:
        raise HTTPException(403, "verify this account's origin")
    return origin


def verify(aid, brand, source):
    if approved(aid, brand) != source.origin:
        raise HTTPException(403, "origin mismatch")


def read_page(aid, brand, source):
    verify(aid, brand, source)
    deadline = time.monotonic() + 12
    export.check_robots(source.origin, [source.path], deadline)
    html = export.fetch(source.origin + source.path, deadline)
    verify(aid, brand, source)
    return html
