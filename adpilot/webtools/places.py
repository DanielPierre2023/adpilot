"""Transient Places results. Store only encrypted tenant credentials and usage counters."""

import os
import re
import time
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException
from pydantic import Field, field_validator
from .. import crypto, entitlements
from ..store import get_store
from ..intelligence.features import Strict
from .common import require, reserve, commit, enabled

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


RECORD = "websecret.places"


def _staging():
    return (
        os.getenv("ADPILOT_STAGE") == "staging"
        and os.getenv("ADPILOT_PUBLIC_ORIGIN")
        == "https://adpilot-staging.daniel-dobos.workers.dev"
    )


def _record(aid):
    return get_store().control_read(aid, RECORD)


def _aad(aid):
    return f"places:byok:v1:{aid}"


def configure(aid, data):
    from ..api.tool_control import row

    if _staging():
        raise HTTPException(403, "Managed staging account")
    if type(data) is not dict or type(data.get("revision")) is not int:
        raise HTTPException(400, "Invalid Places settings")
    remove = set(data) == {"revision", "remove"} and data["remove"] is True
    if not remove:
        require(aid, "places")
        if not _quota(aid):
            raise HTTPException(403, "plan lacks Places research")
        if (
            set(data) != {"revision", "key", "accept_billing"}
            or data["accept_billing"] is not True
            or not isinstance(data["key"], str)
            or not re.fullmatch(r"AIza[A-Za-z0-9_-]{35}", data["key"])
        ):
            raise HTTPException(400, "Check the Google API key and billing consent")
    prior = _record(aid)
    if prior.get("seq", 0) != data["revision"]:
        raise HTTPException(409, "Settings changed. Reload before retrying.")
    value = {} if remove else {"sealed": crypto.seal(data["key"], aad=_aad(aid))}
    commit(aid, [row(RECORD, prior, value)])
    return {"configured": not remove, "revision": data["revision"] + 1}


def settings(aid):
    if _staging():
        return None
    record = _record(aid)
    eligible = enabled(aid, "places") and bool(_quota(aid))
    if eligible or record.get("sealed"):
        return {
            "configured": bool(record.get("sealed")),
            "eligible": eligible,
            "revision": record.get("seq", 0),
        }
    return None


def _credential(aid):
    if _staging():
        return os.getenv("ADPILOT_PLACES_KEY", "").strip()
    token = _record(aid).get("sealed")
    if token:
        try:
            return crypto.open(token, aad=_aad(aid))
        except crypto.CryptoError:
            raise HTTPException(503, "Reconnect the workspace Places key") from None
    return ""


def available(aid):
    limit = _quota(aid)
    if not limit:
        return 0
    configured = (
        bool(_credential(aid)) if _staging() else bool(_record(aid).get("sealed"))
    )
    return limit if configured else 0


def sample(aid, req):
    require(aid, "places")
    if aid != "default" or entitlements.plan_of(aid) != "owner":
        raise HTTPException(404, "Sample unavailable")
    item = {
        "place_id": "sample-museum",
        "name": "Example Art Museum",
        "address": "Sample Street, Nicosia (fictional)",
        "url": None,
        "attributions": [],
    }
    if isinstance(req, Lookup):
        match = req.place_id == item["place_id"]
    else:
        match = any(word in req.query.lower() for word in ("museum", "art", "nicosia"))
    return {
        "attribution": "Offline sample · fictional data",
        "results": [item] if match else [],
    }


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
    key = _credential(aid)
    if not key:
        raise HTTPException(503, "Places unavailable")
    reserve(aid, "places", _quota(aid))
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
                if response.status_code in (400, 401, 403):
                    raise HTTPException(
                        502,
                        "Check the workspace key, Places API restrictions and Google billing",
                    )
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
        if not _quota(aid) or key != _credential(aid):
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
