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
