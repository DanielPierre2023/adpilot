"""Authentication — Phase 3 multi-user logins + roles.

Passwords are hashed with PBKDF2-HMAC-SHA256 (a strong, standard KDF from the
Python stdlib) and sessions are stateless signed tokens (an HS256 JWT, also
stdlib HMAC) — the same primitives auth libraries wrap, used correctly: random
per-user salt, high iteration count, constant-time comparison, a strong server
secret, and an expiry. Nothing here invents crypto.

Roles are a simple ladder — viewer < editor < owner:
    viewer  read-only (dashboard, brands, history)
    editor  + generate campaigns, add / edit brands, pull business details
    owner   + API keys, spend cap, and user management

The first person to sign up becomes the owner. Until a first user exists the app
is "bootstrap-open" (no auth required) so the very first visit can create that
owner and so existing API tests keep working.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from typing import Optional

from . import users

ROLES = ("viewer", "editor", "owner")
_RANK = {"viewer": 0, "editor": 1, "owner": 2}
_PBKDF2_ITERS = 210_000
_TOKEN_TTL = 7 * 24 * 3600  # 7 days
COOKIE_NAME = "adpilot_session"
_SECRET_KEY = "ADPILOT_AUTH_SECRET"


# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERS)
    return f"pbkdf2_sha256${_PBKDF2_ITERS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, hash_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Session tokens (stateless, HMAC-signed — an HS256 JWT)
# --------------------------------------------------------------------------- #
def _secret() -> bytes:
    """Stable server signing secret. Read from the store/env, generated + stored
    once if absent (so tokens survive restarts without a manual env var)."""
    try:
        v = users._store().get_setting(_SECRET_KEY)
        if v:
            return v.encode("utf-8")
    except Exception:
        pass
    import os

    ev = os.environ.get(_SECRET_KEY)
    if ev:
        return ev.encode("utf-8")
    new = secrets.token_hex(32)
    try:
        users._store().set_setting(_SECRET_KEY, new)
    except Exception:
        pass
    return new.encode("utf-8")


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user: dict) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": user["id"], "email": user["email"], "role": user["role"],
               "name": user.get("name"), "iat": now, "exp": now + _TOKEN_TTL}
    signing_input = _b64u(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest()
    return signing_input + "." + _b64u(sig)


def parse_token(token: Optional[str]) -> Optional[dict]:
    if not token or token.count(".") != 2:
        return None
    try:
        signing_input, sig_b64 = token.rsplit(".", 1)
        expected = hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64u_dec(sig_b64), expected):
            return None
        payload = json.loads(_b64u_dec(signing_input.split(".", 1)[1]))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# Roles
# --------------------------------------------------------------------------- #
def role_at_least(role: Optional[str], minimum: str) -> bool:
    return _RANK.get(role or "", -1) >= _RANK.get(minimum, 99)


# --------------------------------------------------------------------------- #
# Sign-up / login
# --------------------------------------------------------------------------- #
class AuthError(ValueError):
    pass


def signup(email: str, password: str, name: Optional[str] = None) -> dict:
    email = (email or "").strip().lower()
    if "@" not in email or len(email) < 5:
        raise AuthError("enter a valid email")
    if not password or len(password) < 8:
        raise AuthError("password must be at least 8 characters")
    if users.get_user(email):
        raise AuthError("an account with that email already exists")
    first = users.count_users() == 0
    rec = {
        "id": uuid.uuid4().hex[:16],
        "email": email,
        "name": (name or email.split("@")[0]).strip(),
        "role": "owner" if first else "viewer",   # first user runs the place
        "password": hash_password(password),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    return users.save_user(rec)


def login(email: str, password: str) -> dict:
    rec = users.get_user(email)
    if not rec or not verify_password(password, rec.get("password", "")):
        raise AuthError("wrong email or password")
    return rec


def authenticate_token(token: Optional[str]) -> Optional[dict]:
    """Identify the user behind a session token, re-reading their CURRENT role
    from the store (cached) so a promotion / removal takes effect right away."""
    claims = parse_token(token)
    if not claims:
        return None
    rec = users.get_user_by_id(claims.get("sub"))
    if not rec:
        return None  # user was deleted -> token no longer valid
    return users.public(rec)
