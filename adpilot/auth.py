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
import os
import secrets
import time
import uuid
from typing import Optional

from . import users

ROLES = ("viewer", "member", "editor", "owner")
# Within an account: viewer < member < owner. (editor kept as a member-equivalent
# alias for backward compatibility with older records/tests.)
_RANK = {"viewer": 0, "member": 1, "editor": 1, "owner": 2}

# Capability permissions an account owner can grant a member.
PERMISSIONS = ("campaigns.manage", "campaigns.view", "tokens.add", "billing.plan", "members.manage")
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
_SECRET_CACHE: Optional[bytes] = None


def _reset_secret_cache() -> None:
    global _SECRET_CACHE
    _SECRET_CACHE = None


def _secret() -> bytes:
    """Stable server signing secret. Read from the store/env, generated + stored
    once if absent (so tokens survive restarts without a manual env var). Cached
    in-process so token verify doesn't hit the store on every request."""
    global _SECRET_CACHE
    if _SECRET_CACHE is not None:
        return _SECRET_CACHE
    ev = os.environ.get(_SECRET_KEY)
    if ev:
        _SECRET_CACHE = ev.encode("utf-8")
        return _SECRET_CACHE
    try:
        v = users._store().get_setting(_SECRET_KEY)
        if v:
            _SECRET_CACHE = v.encode("utf-8")
            return _SECRET_CACHE
    except Exception:
        pass
    new = secrets.token_hex(32)
    try:
        users._store().set_setting(_SECRET_KEY, new)
    except Exception:
        pass
    _SECRET_CACHE = new.encode("utf-8")
    return _SECRET_CACHE


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user: dict) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": user["id"], "email": user["email"], "role": user.get("role"),
               "name": user.get("name"), "platformAdmin": bool(user.get("platformAdmin")),
               "accountId": user.get("accountId"), "iat": now, "exp": now + _TOKEN_TTL}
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


def is_platform_admin(user: Optional[dict]) -> bool:
    return bool((user or {}).get("platformAdmin"))


def has_permission(user: Optional[dict], perm: str) -> bool:
    """Whether a user may perform `perm`. Platform admins and account owners can do
    everything within their scope; a member needs the permission granted explicitly."""
    u = user or {}
    if u.get("platformAdmin") or u.get("role") == "owner":
        return True
    return perm in (u.get("permissions") or [])


# --------------------------------------------------------------------------- #
# Sign-up / login
# --------------------------------------------------------------------------- #
class AuthError(ValueError):
    pass


def signup_open() -> bool:
    """Whether new (non-owner) sign-ups are accepted. Set ADPILOT_OPEN_SIGNUP=false
    to close them (e.g. an invite-only or internal deployment)."""
    return os.environ.get("ADPILOT_OPEN_SIGNUP", "true").strip().lower() not in ("0", "false", "no", "off")


def signup(email: str, password: str, name: Optional[str] = None, *, setup_token: str = "") -> dict:
    email = (email or "").strip().lower()
    if "@" not in email or len(email) < 5:
        raise AuthError("enter a valid email")
    if not password or len(password) < 8:
        raise AuthError("password must be at least 8 characters")
    if users.get_user(email):
        raise AuthError("an account with that email already exists")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    display = (name or email.split("@")[0]).strip()
    first = users.count_users() == 0
    if first:
        # The very first account is the PLATFORM ADMIN (the operator, e.g. ADD). It
        # oversees every account and never carries a subscription. The optional setup
        # token guards this bootstrap window so a random visitor can't claim the
        # platform: set ADPILOT_SETUP_TOKEN and the first signup must present it.
        want = os.environ.get("ADPILOT_SETUP_TOKEN", "").strip()
        if want and (setup_token or "").strip() != want:
            raise AuthError("a setup token is required to create the platform admin account")
        rec = {
            "id": uuid.uuid4().hex[:16],
            "email": email,
            "name": display,
            "role": "owner",
            "platformAdmin": True,
            "accountId": None,
            "permissions": [],
            "password": hash_password(password),
            "created_at": now,
        }
        return users.save_user(rec)

    # Every later public signup is a NEW CUSTOMER: an account owner with their own
    # tenant + a trial subscription. (Teammates are invited from inside an account,
    # not created through public signup.)
    if not signup_open():
        raise AuthError("sign-ups are closed")
    from . import accounts

    uid = uuid.uuid4().hex[:16]
    account_id = uuid.uuid4().hex[:16]
    accounts.create_tenant(account_id, name=f"{display}'s workspace", owner_user_id=uid)
    accounts.get_or_create(account_id)  # creates the trial subscription for the new tenant
    rec = {
        "id": uid,
        "email": email,
        "name": display,
        "role": "owner",          # owner OF THEIR OWN account (not the platform)
        "platformAdmin": False,
        "accountId": account_id,
        "permissions": [],
        "password": hash_password(password),
        "created_at": now,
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
