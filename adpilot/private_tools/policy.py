"""Explicit tenant allowlist. Retain disabled keys with an empty list for cleanup."""

import os
import json
import re


def pilots():
    try:
        data = json.loads(os.getenv("ADPILOT_PRIVATE_TOOLS", "{}"))
        if isinstance(data, dict):
            return {
                k: v
                for k, v in data.items()
                if isinstance(v, list) and re.fullmatch("[a-z0-9_-]{1,64}", k)
            }
    except (ValueError, TypeError):
        pass
    return {}


def enabled(aid, kind):
    return kind in pilots().get(aid, [])
