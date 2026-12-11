"""Optional TOTP two-factor sign-in (RFC 6238), mandatory for platform admins.

* :func:`totp` is a small RFC 6238 implementation (HMAC-SHA1, 30 s steps, 6 digits),
  checked against the RFC's test vectors in the test suite.
* Enrolment is two-step: :func:`begin` stores a new secret (sealed with
  ``crypto.seal``, bound to the user) as *pending*; :func:`activate` turns it on
  only after the person proves their app produces a valid code. Activation returns
  ten one-time recovery codes; only their SHA-256 hashes are stored.
* :func:`verify` accepts the current step ±1, and never the same step twice for a
  user (replay protection through an atomic counter), or an unused recovery code.
* Storage: collection ``mfa`` under the platform account, one record per user.

``enforced_for_admins()``: ``ADPILOT_REQUIRE_ADMIN_MFA`` = ``1`` / ``0``; by default on
in production. When on, platform-admin routes need a session that passed TOTP.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import struct
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

COLLECTION = "mfa"
STEPS_COLLECTION = "mfa_steps"
STEP_S = 30
DIGITS = 6
ISSUER = "AdPilot"
RECOVERY_CODES = 10


class MfaError(ValueError):
    pass


def enforced_for_admins() -> bool:
    v = (os.environ.get("ADPILOT_REQUIRE_ADMIN_MFA") or "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    try:
        from .auth import is_production

        return is_production()
    except Exception:
        return True


# --------------------------------------------------------------------------- #
# RFC 4226 / 6238
# --------------------------------------------------------------------------- #
def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _key(secret_b32: str) -> bytes:
    s = re.sub(r"[\s-]", "", secret_b32 or "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key: bytes, counter: int, digits: int = DIGITS, digest=hashlib.sha1) -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), digest).digest()
    off = mac[-1] & 0x0F
    code = (struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


def totp(secret_b32: str, at: Optional[float] = None, digits: int = DIGITS) -> str:
    return hotp(_key(secret_b32), int((time.time() if at is None else at) // STEP_S), digits)


def provisioning_uri(secret_b32: str, account_name: str) -> str:
    label = quote(f"{ISSUER}:{account_name}", safe="@:")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={ISSUER}&algorithm=SHA1&digits={DIGITS}&period={STEP_S}"


# --------------------------------------------------------------------------- #
# storage
# --------------------------------------------------------------------------- #
def _rid(uid: str) -> str:
    return "u_" + re.sub(r"[^A-Za-z0-9_-]", "", str(uid or ""))[:100]


def _aad(uid: str) -> str:
    return f"__platform__:mfa:{uid}"


def _store():
    from .store import get_store

    return get_store()


def _get(uid: str) -> Optional[dict]:
    from .store.records import PLATFORM

    return _store().get_record(COLLECTION, _rid(uid), PLATFORM)


def _put(uid: str, rec: dict) -> dict:
    from .store.records import PLATFORM

    return _store().put_record(COLLECTION, _rid(uid), rec, PLATFORM)


def _secret_of(uid: str, rec: dict, field: str = "secret") -> Optional[str]:
    from . import crypto

    v = rec.get(field)
    if not v:
        return None
    return crypto.reveal(v, _aad(uid))


def status(uid: str) -> dict:
    rec = _get(uid) or {}
    return {"enabled": bool(rec.get("enabled")),
            "pending": bool(rec.get("pending")),
            "recovery_codes_left": len([h for h in (rec.get("recovery") or []) if h])}


def is_enabled(uid: str) -> bool:
    try:
        return bool((_get(uid) or {}).get("enabled"))
    except Exception:
        raise


def begin(uid: str, email: str) -> dict:
    """Start (or restart) enrolment: a fresh pending secret. An already-enabled
    factor stays in force until the new one is activated."""
    from . import crypto

    rec = _get(uid) or {}
    sec = new_secret()
    rec["pending"] = crypto.seal(sec, _aad(uid))
    rec["pendingAt"] = int(time.time())
    _put(uid, rec)
    return {"secret": sec, "otpauth_uri": provisioning_uri(sec, email or uid), "period": STEP_S, "digits": DIGITS}


def _hash_code(code: str) -> str:
    return hashlib.sha256(("adpilot-recovery:" + re.sub(r"[\s-]", "", code or "").lower()).encode()).hexdigest()


def activate(uid: str, code: str) -> dict:
    rec = _get(uid) or {}
    sec = _secret_of(uid, rec, "pending")
    if not sec or time.time() - float(rec.get("pendingAt") or 0) > 15 * 60:
        raise MfaError("start the authenticator setup again")
    if not _check_totp(uid, sec, code):
        raise MfaError("that code isn't right — check the time on your phone and try again")
    codes = [secrets.token_hex(5) for _ in range(RECOVERY_CODES)]
    rec.update({"secret": rec["pending"], "pending": None, "pendingAt": None, "enabled": True,
                "recovery": [_hash_code(c) for c in codes],
                "enabledAt": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    _put(uid, rec)
    return {"enabled": True, "recovery_codes": [c[:5] + "-" + c[5:] for c in codes]}


def disable(uid: str) -> None:
    _put(uid, {"enabled": False, "secret": None, "pending": None, "recovery": []})


def _check_totp(uid: str, secret_b32: str, code: str) -> bool:
    code = re.sub(r"\D", "", str(code or ""))
    if len(code) != DIGITS:
        return False
    now_step = int(time.time() // STEP_S)
    key = _key(secret_b32)
    for step in (now_step - 1, now_step, now_step + 1):
        if hmac.compare_digest(hotp(key, step), code):
            return _claim_step(uid, step)
    return False


def _claim(rid: str) -> bool:
    """Atomically claim a one-time value: True for the first caller only."""
    from .store.records import PLATFORM

    try:
        return int(_store().add_counter(STEPS_COLLECTION, rid, "n", 1, PLATFORM)) == 1
    except Exception:
        return False


def _claim_step(uid: str, step: int) -> bool:
    """A TOTP time step can be used once per user (replay protection)."""
    return _claim(f"{_rid(uid)}.s{int(step)}")


def verify(uid: str, code: str) -> bool:
    """A sign-in second factor: a TOTP code, or an unused recovery code (consumed)."""
    rec = _get(uid) or {}
    if not rec.get("enabled"):
        return False
    sec = _secret_of(uid, rec)
    raw = str(code or "").strip()
    if sec and re.fullmatch(r"\d{6}", re.sub(r"\s", "", raw)):
        return _check_totp(uid, sec, raw)
    h = _hash_code(raw)
    rec_codes = list(rec.get("recovery") or [])
    for i, stored in enumerate(rec_codes):
        if stored and hmac.compare_digest(stored, h):
            if not _claim(f"{_rid(uid)}.r{stored[:24]}"):
                return False             # used concurrently
            rec_codes[i] = ""
            rec["recovery"] = rec_codes
            _put(uid, rec)
            return True
    return False
