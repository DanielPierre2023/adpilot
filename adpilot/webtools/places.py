"""Transient Places results. Only per-account request counts reach storage."""

import os
import re
import time
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException
from pydantic import Field, field_validator
from .. import entitlements
from ..intelligence.features import Strict
from .common import require, reserve

BASE = "https://places.googleapis.com/v1/places"
FIELDS = ("id", "displayName", "formattedAddress", "googleMapsUri", "attributions")
ID = r"^[A-Za-z0-9_-]{1,255}$"
PLANS = {"business": 25, "agency": 100, "agency_pro": 200, "enterprise": 400}


class Search(Strict):
    query: str = Field(min_length=2, max_length=180)
    limit: int = Field(5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def check(cls, value):
        if len(value.strip()) < 2 or not value.isprintable():
            raise ValueError("invalid query")
        return value.strip()


class Lookup(Strict):
    place_id: str = Field(pattern=ID)


def _quota(aid):
    plan = entitlements.plan_of(aid)
    if aid == "default" and plan == "owner":
        return PLANS["enterprise"]
    return PLANS.get(plan, 0)


def available(aid):
    return (
        _quota(aid)
        if os.getenv("ADPILOT_PLACES_KEY", "").strip()
        else 0
    )


def https(value, maps=False):
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        u = urlsplit(value)
        if (
            u.scheme == "https"
            and u.hostname
            and not u.username
            and (
                not maps
                or u.hostname
                in {"maps.google.com", "www.google.com", "maps.app.goo.gl"}
            )
        ):
            return value
    except ValueError:
        pass
    return None


def project(item):
    if not isinstance(item, dict) or not re.fullmatch(ID, item.get("id", "")):
        raise ValueError()
    attrs = []
    for a in item.get("attributions", []):
        if not isinstance(a.get("provider"), str):
            raise ValueError()
        attrs.append({"provider": a["provider"], "url": https(a.get("providerUri"))})
    name = item.get("displayName", {}).get("text", "")
    address = item.get("formattedAddress", "")
    if not isinstance(name, str) or not isinstance(address, str):
        raise ValueError()
    return dict(
        place_id=item["id"],
        name=name,
        address=address,
        url=https(item.get("googleMapsUri"), True),
        attributions=attrs,
    )


def request(aid, req):
    require(aid, "places")
    if not _quota(aid):
        raise HTTPException(403, "plan lacks Places research")
    key = os.getenv("ADPILOT_PLACES_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Places unavailable")
    reserve(aid, "places", available(aid))
    search = isinstance(req, Search)
    headers = {
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": ",".join(("places." if search else "") + f for f in FIELDS),
    }
    url = BASE + (":searchText" if search else "/" + req.place_id)
    body = {"json": {"textQuery": req.query, "pageSize": req.limit}} if search else {}
    deadline = time.monotonic() + 12
    try:
        with httpx.Client(
            timeout=httpx.Timeout(6, connect=3), follow_redirects=False, trust_env=False
        ) as client:
            with client.stream(
                "POST" if search else "GET", url, headers=headers, **body
            ) as response:
                if response.status_code == 429:
                    raise HTTPException(429, "Places quota reached")
                if response.status_code == 404:
                    raise HTTPException(404, "place not found")
                if response.status_code != 200:
                    raise HTTPException(502, "Places request failed")
                data = bytearray()
                for chunk in response.iter_bytes():
                    if time.monotonic() >= deadline:
                        raise HTTPException(504, "Places timed out")
                    data.extend(chunk)
                    if len(data) > 262144:
                        raise ValueError()
        require(aid, "places")
        if not available(aid):
            raise HTTPException(403, "Places access changed")
        import json

        doc = json.loads(data)
        items = doc.get("places", []) if search else [doc]
        if not isinstance(items, list) or len(items) > (req.limit if search else 1):
            raise ValueError()
        results = [project(i) for i in items]
        if not search and results[0]["place_id"] != req.place_id:
            raise ValueError()
        return dict(attribution="Google Maps", results=results)
    except httpx.TimeoutException:
        raise HTTPException(504, "Places timed out") from None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, RecursionError):
        raise HTTPException(502, "invalid or unavailable Places response") from None
