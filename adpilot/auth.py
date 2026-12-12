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
PERMISSIONS = ("campaigns.manage", "campaigns.view", "tokens.add", "billing.plan", "members.manage",
               # agency track: BYO keys / engines, live ad spend, client workspaces + approvals
               "keys.manage", "ads.spend", "clients.manage")
_PBKDF2_ITERS = 600_000          # OWASP 2023 for PBKDF2-HMAC-SHA256; older hashes are upgraded on login
_MAX_PASSWORD_LEN = 256
_TOKEN_TTL = 7 * 24 * 3600  # 7 days (revocable: see session_version)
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


def needs_rehash(stored: str) -> bool:
    """True when a stored hash uses fewer iterations than today's setting."""
    try:
        algo, iters, _s, _h = (stored or "").split("$")
        return algo != "pbkdf2_sha256" or int(iters) < _PBKDF2_ITERS
    except Exception:
        return True


# A fixed hash verified for unknown emails, so a sign-in takes the same time
# whether or not the account exists (no user-enumeration timing oracle).
_DUMMY_HASH = "pbkdf2_sha256$%d$%s$%s" % (_PBKDF2_ITERS, "00" * 16, "00" * 32)


def check_password_policy(password: str) -> None:
    if not password or len(password) < 8:
        raise AuthError("password must be at least 8 characters")
    if len(password) > _MAX_PASSWORD_LEN:
        raise AuthError(f"password must be at most {_MAX_PASSWORD_LEN} characters")


# --------------------------------------------------------------------------- #
# Session revocation: a per-user session version. Every token carries the version
# current when it was issued ("sv"); bumping the version (sign out everywhere,
# password change or reset, role change) invalidates every older token at once.
# The version is an atomic store counter (collection ``user_sessions`` under the
# platform account), cached in-process for SESSION_CACHE_S seconds, so another
# container instance honours a revocation within that time.
# --------------------------------------------------------------------------- #
SESSIONS_COLLECTION = "user_sessions"
_SV_CACHE: dict[str, tuple[int, float]] = {}


def _sv_cache_s() -> float:
    try:
        return max(0.0, float(os.environ.get("ADPILOT_SESSION_CACHE_S", "5") or 5))
    except ValueError:
        return 5.0


def session_version(uid: str, *, fresh: bool = False) -> int:
    """The user's current session version (0 until first revoked). Store errors raise."""
    uid = str(uid or "")
    hit = _SV_CACHE.get(uid)
    if hit and not fresh and time.time() - hit[1] < _sv_cache_s():
        return hit[0]
    from .store import get_store
    from .store.records import PLATFORM

    v = int((get_store().get_counters(SESSIONS_COLLECTION, _sv_rid(uid), PLATFORM) or {}).get("v", 0) or 0)
    _SV_CACHE[uid] = (v, time.time())
    return v


def _sv_rid(uid: str) -> str:
    import re as _re

    return "u_" + (_re.sub(r"[^A-Za-z0-9_-]", "", uid)[:100] or "none")


def revoke_sessions(uid: str) -> int:
    """Invalidate every session token issued to ``uid`` so far. Returns the new version."""
    from .store import get_store
    from .store.records import PLATFORM

    v = int(get_store().add_counter(SESSIONS_COLLECTION, _sv_rid(uid), "v", 1, PLATFORM))
    _SV_CACHE[str(uid)] = (v, time.time())
    return v


def _reset_session_cache() -> None:
    _SV_CACHE.clear()


# --------------------------------------------------------------------------- #
# Session tokens (stateless, HMAC-signed — an HS256 JWT)
#
# The signing key comes ONLY from the ADPILOT_AUTH_SECRET environment variable. It is
# never read from or written to the data store (a store reader must not be able to mint
# sessions). In production (ADPILOT_ENV=production, or the Convex store) no session is
# issued without it. Local dev / tests get a generated key persisted to a 0600 file in
# the data dir (stable across restarts), or a per-process key if that file can't be
# written.
# --------------------------------------------------------------------------- #
_ISSUER = "adpilot"
_AUDIENCE = "adpilot-session"
_MIN_SECRET_LEN = 32
_DEV_SECRET_CACHE: Optional[bytes] = None


class AuthConfigError(RuntimeError):
    """The server can't sign/verify sessions (no signing secret in production)."""


def _reset_secret_cache() -> None:
    global _DEV_SECRET_CACHE
    _DEV_SECRET_CACHE = None


def is_production() -> bool:
    """Production = ADPILOT_ENV=production, or the Convex store unless ADPILOT_ENV
    explicitly names a non-production environment."""
    env = os.environ.get("ADPILOT_ENV", "").strip().lower()
    if env in ("production", "prod"):
        return True
    if env in ("development", "dev", "test", "testing", "local"):
        return False
    try:
        from .config import get_settings

        return (get_settings().store_backend or "").strip().lower() == "convex"
    except Exception:
        return False


def _dev_secret() -> bytes:
    global _DEV_SECRET_CACHE
    if _DEV_SECRET_CACHE is not None:
        return _DEV_SECRET_CACHE
    val: Optional[str] = None
    try:
        from .config import get_settings

        path = get_settings().data_dir / ".auth_secret"
        if path.exists():
            val = path.read_text(encoding="utf-8").strip() or None
        if not val:
            val = secrets.token_hex(32)
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(val)
    except Exception:
        val = val or secrets.token_hex(32)       # per-process fallback
    _DEV_SECRET_CACHE = val.encode("utf-8")
    return _DEV_SECRET_CACHE


def _secret() -> bytes:
    ev = (os.environ.get(_SECRET_KEY) or "").strip()
    if ev:
        if len(ev) < _MIN_SECRET_LEN and is_production():
            raise AuthConfigError(f"{_SECRET_KEY} must be at least {_MIN_SECRET_LEN} characters")
        return ev.encode("utf-8")
    if is_production():
        raise AuthConfigError(f"{_SECRET_KEY} is not set; sessions are disabled in production")
    return _dev_secret()


def sessions_available() -> bool:
    """Whether the server can issue sessions right now (signing key present)."""
    try:
        _secret()
        return True
    except AuthConfigError:
        return False


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user: dict, *, mfa: bool = False) -> str:
    """A signed session token. ``mfa`` records that this sign-in passed a second
    factor (TOTP); platform-admin routes require it when MFA is enforced."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    try:
        sv = session_version(user["id"], fresh=True)
    except Exception:            # store down: an sv of 0 only ever makes the token weaker-than-current
        sv = 0
    payload = {"iss": _ISSUER, "aud": _AUDIENCE,
               "sub": user["id"], "email": user["email"], "role": user.get("role"),
               "name": user.get("name"), "platformAdmin": bool(user.get("platformAdmin")),
               "accountId": user.get("accountId"), "iat": now, "exp": now + _TOKEN_TTL,
               "sv": sv, "mfa": bool(mfa)}
    signing_input = _b64u(json.dumps(header, separators=(",", ":")).encode()) + "." + \
        _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest()
    return signing_input + "." + _b64u(sig)


def parse_token(token: Optional[str]) -> Optional[dict]:
    """Verify a session token. Checks, in order: shape, header alg == HS256 (no
    'none'/other algs), HMAC signature (constant time), issuer, audience, expiry."""
    if not token or not isinstance(token, str) or token.count(".") != 2 or len(token) > 4096:
        return None
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64u_dec(header_b64))
        if not isinstance(header, dict) or header.get("alg") != "HS256" or header.get("typ", "JWT") != "JWT":
            return None
        expected = hmac.new(_secret(), f"{header_b64}.{payload_b64}".encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64u_dec(sig_b64), expected):
            return None
        payload = json.loads(_b64u_dec(payload_b64))
        if not isinstance(payload, dict):
            return None
        if payload.get("iss") != _ISSUER or payload.get("aud") != _AUDIENCE:
            return None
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


def signup(email: str, password: str, name: Optional[str] = None, *, setup_token: str = "",
           consent: Optional[dict] = None) -> dict:
    """Create a user. ``consent`` is the terms/privacy acceptance captured at signup
    ({"terms": version, "privacy": version, "at": iso}); it is stored on the user
    record when given (see adpilot/consent.py for when it is required)."""
    email = (email or "").strip().lower()
    if "@" not in email or len(email) < 5 or len(email) > 254:
        raise AuthError("enter a valid email")
    check_password_policy(password)
    if users.get_user(email):
        raise AuthError("an account with that email already exists")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    display = (name or email.split("@")[0]).strip()
    state = users.bootstrap_state()
    want = os.environ.get("ADPILOT_SETUP_TOKEN", "").strip()
    token_ok = bool(want) and hmac.compare_digest((setup_token or "").strip().encode(), want.encode())
    # "sealed" = setup completed once but the users table is now empty: only the
    # operator's setup token can re-create the platform admin (never a random signup).
    first = state == "open" or (state == "sealed" and token_ok)
    if first:
        # The very first account is the PLATFORM ADMIN (the operator, e.g. ADD). It
        # oversees every account and never carries a subscription. The optional setup
        # token guards this bootstrap window so a random visitor can't claim the
        # platform: set ADPILOT_SETUP_TOKEN and the first signup must present it.
        if want and not token_ok:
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
        return _with_consent(users.save_user(rec), consent)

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
    return _with_consent(users.save_user(rec), consent)


def _with_consent(rec: dict, consent: Optional[dict]) -> dict:
    if consent:
        try:
            from . import consent as _consent

            _consent.record(rec["id"], consent)
        except Exception as e:   # the account exists; never fail signup on the audit write
            import logging

            logging.getLogger("adpilot.auth").error("consent record failed for a new user: %s", type(e).__name__)
    return rec


def login(email: str, password: str) -> dict:
    """Check a password. Unknown emails cost the same as known ones (a dummy hash is
    verified), and hashes made with fewer iterations are upgraded on success."""
    if len(password or "") > _MAX_PASSWORD_LEN:
        raise AuthError("wrong email or password")
    rec = users.get_user(email)
    if not rec:
        verify_password(password or "", _DUMMY_HASH)
        raise AuthError("wrong email or password")
    if not verify_password(password or "", rec.get("password", "")):
        raise AuthError("wrong email or password")
    if needs_rehash(rec.get("password", "")):
        try:
            rec = users.save_user({**rec, "password": hash_password(password)})
        except Exception:        # keep the sign-in; the upgrade is retried next time
            pass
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
    if int(claims.get("sv", 0) or 0) != session_version(rec["id"]):
        return None  # signed out everywhere / password changed since this token was issued
    out = users.public(rec)
    out["mfa"] = bool(claims.get("mfa"))
    return out
