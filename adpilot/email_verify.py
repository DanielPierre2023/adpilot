"""Email verification by a 6-digit code (free-plan abuse control, BIL-19).

A signed-in user asks for a code (:func:`start`); it is emailed and only its salted
hash is stored, for 30 minutes and at most 5 attempts. Typing it back
(:func:`confirm`) marks the account verified (free accounts have one seat, so this
is the owner). Free-plan generation on the house keys requires a verified
account (entitlements.reserve) when :func:`required` is true. No token ever goes
into a URL: the code is typed into the studio.

Storage (tenant records): ``email_verification``/``account`` (verified flag),
``email_verification``/``code_<user id>`` (hash, salt, expiry) and the counter
``email_verify_attempts``/``code_<user id>``.

``ADPILOT_REQUIRE_EMAIL_VERIFICATION``: ``1`` on, ``0`` off; default on in
production when an email provider is configured (adpilot/email.py: Resend or
SMTP), off in development. Without a provider no code could ever arrive, so the
default does not lock every Free account out of generation; set ``1`` to force it.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from typing import Optional

_log = logging.getLogger("adpilot.email_verify")

COLL = "email_verification"
ATTEMPTS = "email_verify_attempts"
ACCOUNT_RID = "account"
CODE_TTL_S = 30 * 60
MAX_ATTEMPTS = 5
SENDS_PER_WINDOW = 3            # per user per 10 minutes
_UID_RE = re.compile(r"[^A-Za-z0-9_-]")


class VerifyError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def required() -> bool:
    v = (os.environ.get("ADPILOT_REQUIRE_EMAIL_VERIFICATION") or "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    try:
        from .auth import is_production

        if not is_production():
            return False
    except Exception:
        pass
    from . import email

    if email.provider() == "log":
        _warn_no_provider()
        return False
    return True


_WARNED = {"no_provider": False}


def _warn_no_provider() -> None:
    if not _WARNED["no_provider"]:
        _WARNED["no_provider"] = True
        _log.warning("email verification is off: no email provider is configured "
                     "(set RESEND_API_KEY or SMTP_HOST, or ADPILOT_REQUIRE_EMAIL_VERIFICATION=1)")


def _store():
    from .store import get_store

    return get_store()


def _norm(aid: Optional[str]) -> str:
    return (aid or "").strip().lower() or "default"


def _code_rid(user: dict) -> str:
    return "code_" + _UID_RE.sub("", str(user.get("id") or ""))[:64]


def is_verified(account_id: Optional[str]) -> bool:
    aid = _norm(account_id)
    if aid == "default":
        return True
    rec = _store().get_record(COLL, ACCOUNT_RID, aid)
    return bool((rec or {}).get("verified"))


def status(account_id: Optional[str]) -> dict:
    try:
        ok = is_verified(account_id)
    except Exception:
        ok = False
    return {"verified": ok, "required": required()}


def _hash(code: str, salt: str) -> str:
    return hashlib.sha256((salt + ":" + code).encode()).hexdigest()


def start(account_id: Optional[str], user: Optional[dict]) -> dict:
    """Email a fresh code to the signed-in user. Rate limited per user."""
    from . import email, ratelimit

    aid = _norm(account_id)
    if not user or not user.get("id") or not user.get("email") or user.get("bootstrap"):
        raise VerifyError("sign in to verify your email", 401)
    if is_verified(aid):
        return {"sent": False, "verified": True}
    if not ratelimit.allow(f"verify-email:{user['id']}", SENDS_PER_WINDOW, 600):
        raise VerifyError("too many codes requested — try again in a few minutes", 429)
    code = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(8)
    s = _store()
    s.put_record(COLL, _code_rid(user), {"hash": _hash(code, salt), "salt": salt,
                                          "expires": time.time() + CODE_TTL_S, "email": user["email"]}, aid)
    s.set_counter(ATTEMPTS, _code_rid(user), "n", 0, aid)
    sent = email.send(user["email"], "Your AdPilot verification code",
                      f"Your AdPilot verification code is {code}.\n\nIt expires in 30 minutes. "
                      "If you didn't ask for it, ignore this email.")
    return {"sent": bool(sent), "verified": False, "expires_in": CODE_TTL_S}


def confirm(account_id: Optional[str], user: Optional[dict], code: str) -> dict:
    aid = _norm(account_id)
    if not user or not user.get("id") or user.get("bootstrap"):
        raise VerifyError("sign in to verify your email", 401)
    code = re.sub(r"\D", "", str(code or ""))
    if len(code) != 6:
        raise VerifyError("enter the 6-digit code from the email")
    s = _store()
    rid = _code_rid(user)
    rec = s.get_record(COLL, rid, aid)
    if not rec or float(rec.get("expires") or 0) < time.time():
        raise VerifyError("that code has expired — request a new one")
    n = s.add_counter(ATTEMPTS, rid, "n", 1, aid)
    if n > MAX_ATTEMPTS:
        raise VerifyError("too many attempts — request a new code", 429)
    if not hmac.compare_digest(_hash(code, rec.get("salt", "")), rec.get("hash", "")):
        raise VerifyError("that code isn't right")
    s.delete_record(COLL, rid, aid)
    s.put_record(COLL, ACCOUNT_RID, {"verified": True, "email": rec.get("email"), "userId": user["id"],
                                     "verifiedAt": int(time.time())}, aid)
    return {"verified": True}
