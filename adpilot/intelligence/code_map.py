"""Exact-repository ACL plus the caller's platform-admin and MFA guard."""

import json
import os
from pathlib import Path
from functools import lru_cache

from fastapi import HTTPException

REPO = "DanielPierre2023/adpilot"
ARTIFACT = Path(__file__).with_name("symbols.json")


def authorized(user):
    try:
        acl = json.loads(os.getenv("ADPILOT_CODE_MAP_ACL", "{}"))
        allowed = acl.get(REPO, [])
        return (
            isinstance(allowed, list)
            and bool(user.get("id"))
            and user["id"] != "bootstrap"
            and user["id"] in allowed
        )
    except (ValueError, TypeError, AttributeError):
        return False


@lru_cache(maxsize=1)
def _load(stamp):
    return json.loads(ARTIFACT.read_text(encoding="utf-8"))


def lookup(user, query, revision):
    if not authorized(user):
        raise HTTPException(403, "engineering access required")
    try:
        data = _load(ARTIFACT.stat().st_mtime_ns)
        if data["repository"] != REPO:
            raise ValueError()
        symbols = data["symbols"]
        sha = data["commit"]
    except (OSError, ValueError, KeyError):
        raise HTTPException(503, "CI index unavailable") from None
    if not query.strip():
        raise HTTPException(422, "enter a symbol")

    def ref(name):
        item = symbols[name]
        url = f"https://github.com/{REPO}/blob/{sha}/{item['path']}#L{item['start']}-L{item['end']}"
        return {
            "symbol": name,
            "url": url,
            "path": item["path"],
            "start": item["start"],
            "end": item["end"],
        }

    q = query.strip().casefold()
    names = sorted(
        (n for n in symbols if q in n.casefold()),
        key=lambda n: (n.casefold() != q, n.split(".")[-1].casefold() != q, n),
    )
    results = []
    for n in names[:15]:
        item = symbols[n]
        results.append(
            {
                **ref(n),
                "kind": item["kind"],
                "calls": [ref(c) for c in item["calls"][:30]],
                "callers": [ref(c) for c in item["callers"][:30]],
                "call_count": len(item["calls"]),
                "caller_count": len(item["callers"]),
            }
        )
    return {
        "repository": REPO,
        "commit": sha,
        "ci_run": data["run"],
        "total": len(names),
        "freshness": "unknown"
        if not revision
        else "current"
        if revision == sha
        else "stale",
        "results": results,
    }
