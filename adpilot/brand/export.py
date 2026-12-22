"""Read-only, same-origin product projection for attested brand sites."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from .. import netguard
from . import structured

BOT = "AdPilotExport"
PATH = re.compile(r"/(?!/)[A-Za-z0-9._~/-]{0,511}")
MAX_ROWS = 200


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rights_confirmed: StrictBool
    origin: str | None = Field(None, max_length=512)
    paths: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("rights_confirmed")
    @classmethod
    def attested(cls, v):
        if not v:
            raise ValueError("confirm site rights first")
        return v

    @field_validator("paths")
    @classmethod
    def paths_only(cls, v):
        if any(not valid_path(p) for p in v):
            raise ValueError("plain origin-relative paths only")
        return v


def valid_path(p):
    return PATH.fullmatch(p) and not {".", ".."}.intersection(p.split("/"))


def origin_for(aid, url):
    try:
        split = urlsplit(str(url))
        origin = f"https://{split.netloc.lower()}"
        approved = json.loads(os.getenv("ADPILOT_EXPORT_ORIGINS", "{}"))
        allowed = approved.get(aid or "default", approved.get("*", []))
        if (
            split.scheme == "https"
            and split.hostname
            and split.username is None
            and split.port in (None, 443)
            and isinstance(allowed, list)
            and origin in allowed
        ):
            return origin, split.path or "/"
    except (ValueError, TypeError, AttributeError):
        pass
    raise HTTPException(403, "site origin not authorized")


def fetch(url, deadline, robots=False):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise HTTPException(504, "site read timed out")
    try:
        response = netguard.safe_get(
            url,
            headers={"User-Agent": BOT + "/1.0"},
            follow_redirects=False,
            max_bytes=256000 if robots else 1500000,
            timeout=min(5, remaining),
            deadline=remaining,
        )
        if robots and response.status_code == 404:
            return ""
        if response.status_code != 200:
            raise HTTPException(403, "site access denied or unavailable")
        return response.text
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "site read failed") from None


def candidates(html, url):
    soup = BeautifulSoup(html, "html.parser")
    nodes = [
        n
        for n in structured.jsonld_nodes(soup)
        if structured._types(n)
        & {"product", "individualproduct", "productgroup", "service"}
    ]
    if nodes:
        for node in nodes:
            if not structured._text(node.get("name"), 160):
                yield None, "missing_name"
            else:
                yield structured._product_from_jsonld(node, url, url), "invalid_product"
    else:
        for item in structured.page_intel(html, url)["products"]:
            yield item, "invalid_product"


def check_robots(origin, paths, deadline):
    rules = fetch(origin + "/robots.txt", deadline, True)
    robot = RobotFileParser()
    robot.parse(rules.splitlines())
    # urllib does not implement wildcard path matching or all crawl directives.
    # Fail closed for unsupported rules instead of guessing at the site's intent.
    if (
        re.search(r"(?im)^\s*(?:disallow|allow)\s*:[^#\n]*[\*$]", rules)
        or robot.crawl_delay(BOT)
        or robot.request_rate(BOT)
        or any(not robot.can_fetch(BOT, origin + p) for p in paths)
    ):
        raise HTTPException(403, "robots policy requires stopping")


def project(aid, brand, url, req):
    origin, path = origin_for(aid, url)
    if req.origin is not None and req.origin != origin:
        raise HTTPException(409, "authorized origin changed")
    paths = list(dict.fromkeys(req.paths or [path]))
    if any(not valid_path(p) for p in paths):
        raise HTTPException(422, "supply a plain site path")
    deadline = time.monotonic() + 15
    check_robots(origin, paths, deadline)
    records, rejections, seen = [], [], set()
    for path in paths:
        origin_for(aid, url)
        source = origin + path
        html = fetch(source, deadline)
        origin_for(aid, url)
        for pos, (item, reason) in enumerate(candidates(html, source), 1):
            if len(records) + len(rejections) >= MAX_ROWS:
                raise HTTPException(413, "too many products, narrow the selection")
            if item:
                identity = (
                    ["sku", item["sku"]]
                    if item.get("sku")
                    else ["url", item.get("url"), item["name"].casefold()]
                )
                key = hashlib.sha256(
                    json.dumps([aid, brand, origin, identity]).encode()
                ).hexdigest()
                if key not in seen:
                    seen.add(key)
                    fields = {
                        k: item[k]
                        for k in ("name", "sku", "price", "currency", "availability")
                        if item.get(k) is not None
                    }
                    provenance = {
                        k: {
                            "source_url": source,
                            "format": item.get("source", "structured"),
                            "candidate": pos,
                            "field": k,
                        }
                        for k in fields
                    }
                    records.append(
                        {"id": key, "fields": fields, "provenance": provenance}
                    )
                    continue
                reason = "duplicate"
            rejections.append(dict(source_url=source, candidate=pos, reason=reason))
    return dict(
        schema_version=1,
        brand=brand,
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        sources=[origin + p for p in paths],
        records=records,
        rejections=rejections,
        counts=dict(
            inputs=len(records) + len(rejections),
            accepted=len(records),
            rejected=len(rejections),
        ),
    )
