"""Optional transport header for supervised agents against one pinned staging origin."""

import os
import re


def staging_headers(origin):
    password = os.environ.get("ADPILOT_STAGING_ACCESS")
    if not password:
        return {}
    if (
        origin != os.environ.get("ADPILOT_STAGING_ORIGIN")
        or not re.fullmatch(
            r"https://adpilot-staging\.[a-z0-9-]+\.workers\.dev", origin
        )
        or not re.fullmatch(r"[a-f0-9]{64}", password)
    ):
        raise ValueError("Check staging origin and access")
    return {"X-Staging-Access": password}


def staging_index_matches(revision):
    """Check the packaged index without exposing symbols or granting user access."""
    from .intelligence import code_map

    if not isinstance(revision, str) or not re.fullmatch("[a-f0-9]{40}", revision):
        return False
    try:
        index = code_map._load(code_map.ARTIFACT.stat().st_mtime_ns)
        symbol = "adpilot.api.routes_intel.intel_export"
        return (
            index["repository"] == code_map.REPO
            and index["commit"] == revision
            and index["symbols"][symbol]["symbol"] == symbol
            and index["symbols"][symbol]["path"] == "adpilot/api/routes_intel.py"
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def staging_config_proofs(env):
    """Authenticated readiness only. Never return bindings or hash low-entropy values directly."""
    import hashlib
    import hmac

    key = env.get("ADPILOT_CRON_SECRET", "").encode()
    if not key:
        return {}
    fields = (
        "TOOL_CONTROL",
        "TOOL_CATALOG",
        "INTEL_EXPORT",
        "EXPORT_ORIGINS",
        "INTELLIGENCE",
        "INTELLIGENCE_TOOLS",
        "WEB_TOOLS",
        "PRIVATE_TOOLS",
        "PLACES_KEY",
        "BROWSER_KEYS",
        "CODE_MAP_ACL",
    )
    return {
        name: hmac.digest(
            key,
            (
                "staging/config/v1/" + name + "/" + env.get("ADPILOT_" + name, "")
            ).encode(),
            hashlib.sha256,
        ).hex()
        for name in fields
    }
