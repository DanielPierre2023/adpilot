"""Terms / privacy consent captured at signup (GDPR art. 7: demonstrable consent).

The versions in force come from ``ADPILOT_TERMS_VERSION`` / ``ADPILOT_PRIVACY_VERSION``
(default :data:`DEFAULT_VERSION`). A signup carries consent either in its body
(``{"accept_terms": true}``) or through the short-lived signed ``adpilot_consent``
cookie that ``POST /auth/consent`` sets when the person ticks the box (the studio
extension does this, so the core sign-up form does not need to change).

What is stored (collection ``consents`` under the platform account, one record per
user): the accepted terms and privacy versions, when, and how (``body`` | ``cookie``).
No IP address is stored.

``required()``: ``ADPILOT_REQUIRE_CONSENT`` = ``1`` / ``0``; by default on in production.
The first (platform-admin) signup is never blocked by it.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from datetime import datetime, timezone
from typing import Optional

COLLECTION = "consents"
COOKIE = "adpilot_consent"
COOKIE_TTL_S = 60 * 60
DEFAULT_VERSION = "2026-12-11"


def versions() -> dict:
    return {"terms": (os.environ.get("ADPILOT_TERMS_VERSION") or DEFAULT_VERSION).strip()[:40],
            "privacy": (os.environ.get("ADPILOT_PRIVACY_VERSION") or DEFAULT_VERSION).strip()[:40]}


def required() -> bool:
    v = (os.environ.get("ADPILOT_REQUIRE_CONSENT") or "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    try:
        from .auth import is_production

        return is_production()
    except Exception:
        return True


def _key() -> bytes:
    from .auth import _secret

    return hashlib.sha256(b"adpilot-consent:" + _secret()).digest()


def make_cookie() -> str:
    v = versions()
    body = f"{v['terms']}|{v['privacy']}|{int(time.time())}"
    sig = hmac.new(_key(), body.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(body.encode()).decode().rstrip("=") + "." + \
        base64.urlsafe_b64encode(sig).decode().rstrip("=")


def read_cookie(value: Optional[str]) -> Optional[dict]:
    """The consent a valid, unexpired cookie records for the CURRENT versions."""
    try:
        b64, sig64 = (value or "").split(".", 1)
        body = base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)).decode()
        sig = base64.urlsafe_b64decode(sig64 + "=" * (-len(sig64) % 4))
        if not hmac.compare_digest(sig, hmac.new(_key(), body.encode(), hashlib.sha256).digest()):
            return None
        terms, privacy, ts = body.split("|")
        if time.time() - int(ts) > COOKIE_TTL_S:
            return None
        v = versions()
        if terms != v["terms"] or privacy != v["privacy"]:
            return None
        return {"terms": terms, "privacy": privacy, "via": "cookie"}
    except Exception:
        return None


def from_signup(payload: dict, cookie_value: Optional[str]) -> Optional[dict]:
    """The consent a signup request carries, or None."""
    p = payload or {}
    if p.get("accept_terms") is True or p.get("consent") is True:
        return {**versions(), "via": "body"}
    return read_cookie(cookie_value)


def record(uid: str, consent: dict) -> dict:
    from .store import get_store
    from .store.records import PLATFORM

    rec = {"terms": str(consent.get("terms") or versions()["terms"])[:40],
           "privacy": str(consent.get("privacy") or versions()["privacy"])[:40],
           "via": str(consent.get("via") or "body")[:10],
           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    import re

    rid = "u_" + re.sub(r"[^A-Za-z0-9_-]", "", str(uid))[:100]
    return get_store().put_record(COLLECTION, rid, rec, PLATFORM)


def get(uid: str) -> Optional[dict]:
    from .store import get_store
    from .store.records import PLATFORM
    import re

    return get_store().get_record(COLLECTION, "u_" + re.sub(r"[^A-Za-z0-9_-]", "", str(uid))[:100], PLATFORM)
