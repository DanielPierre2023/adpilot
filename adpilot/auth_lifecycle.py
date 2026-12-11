"""Account lifecycle: password change and reset, sign-out everywhere, team invites.

One-time tokens (:func:`issue_token` / :func:`redeem_token`)
------------------------------------------------------------
A token is 32 random bytes (``secrets.token_urlsafe``). Only its SHA-256 hash is
stored (collection ``auth_tokens`` under the platform account) with its purpose,
subject and expiry, so a store reader cannot use a pending token. Redemption is
single-use and race-safe: an atomic counter claim (``auth_token_use``) lets exactly
one caller through. Tokens travel in the URL *fragment* (``/app#reset=…``,
``/app#invite=…``): the fragment never reaches the server, its logs or a Referer
header; the studio posts it in a JSON body.

Password reset
--------------
``request_reset(email)`` always answers the same way (no account enumeration) and
is rate limited per address and per email. The link is valid for 30 minutes.
``reset_password(token, password)`` sets the password and revokes every session.

Invites
-------
An owner invites an email address with a set of permissions
(``invite(...)``). The seat limit counts members plus pending invites. Nothing is
created for the address until the invitee accepts and chooses their own password
(``accept_invite``), so nobody can pre-claim someone else's email. An address that
already has an AdPilot login cannot be invited (one workspace per login today).

Email links are built from ``ADPILOT_PUBLIC_ORIGIN`` only (never the request Host,
which a caller controls). In production without it, links are not sent.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

_log = logging.getLogger("adpilot.auth_lifecycle")

TOKENS = "auth_tokens"
TOKEN_USE = "auth_token_use"
INVITES = "invites"
RESET_TTL_S = 30 * 60
INVITE_TTL_S = 7 * 24 * 3600
INVITE_ROLES = ("member", "viewer")


class LifecycleError(Exception):
    def __init__(self, detail: str, status_code: int = 400, code: str = ""):
        super().__init__(detail)
        self.detail, self.status_code, self.code = detail, status_code, code


def _store():
    from .store import get_store

    return get_store()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm_email(e: str) -> str:
    return (e or "").strip().lower()


def _valid_email(e: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,63}", e or ""))


# --------------------------------------------------------------------------- #
# links
# --------------------------------------------------------------------------- #
def public_origin() -> Optional[str]:
    o = (os.environ.get("ADPILOT_PUBLIC_ORIGIN") or "").strip().rstrip("/")
    if o.startswith(("https://", "http://")):
        return o
    return None


def link(fragment_key: str, token: str, dev_base: Optional[str] = None) -> Optional[str]:
    """``<origin>/app#<key>=<token>``. Outside production, ``dev_base`` (the request's
    own base URL) is accepted when ADPILOT_PUBLIC_ORIGIN is unset."""
    origin = public_origin()
    if not origin:
        from .auth import is_production

        if is_production() or not dev_base:
            return None
        origin = dev_base.rstrip("/")
    return f"{origin}/app#{fragment_key}={token}"


# --------------------------------------------------------------------------- #
# one-time tokens
# --------------------------------------------------------------------------- #
def _token_rid(token: str) -> str:
    return "t_" + hashlib.sha256(("adpilot-tok:" + (token or "")).encode()).hexdigest()[:48]


def issue_token(purpose: str, subject: dict, ttl_s: int) -> str:
    from .store.records import PLATFORM

    token = secrets.token_urlsafe(32)
    _store().put_record(TOKENS, _token_rid(token),
                        {"purpose": purpose, "subject": subject, "exp": time.time() + ttl_s,
                         "createdAt": _now_iso()}, PLATFORM)
    return token


def peek_token(token: str, purpose: str) -> Optional[dict]:
    """The token's record if it is valid for ``purpose`` and unexpired (not consumed)."""
    from .store.records import PLATFORM

    if not token or len(token) > 200 or not re.fullmatch(r"[A-Za-z0-9_-]+", token):
        return None
    rec = _store().get_record(TOKENS, _token_rid(token), PLATFORM)
    if not rec or rec.get("purpose") != purpose or float(rec.get("exp") or 0) < time.time():
        return None
    used = _store().get_counters(TOKEN_USE, _token_rid(token), PLATFORM) or {}
    if int(used.get("n", 0) or 0) > 0:
        return None
    return rec


def redeem_token(token: str, purpose: str) -> dict:
    """Consume a token exactly once. Raises LifecycleError when invalid or used."""
    from .store.records import PLATFORM

    rec = peek_token(token, purpose)
    if not rec:
        raise LifecycleError("this link is invalid or has expired — ask for a new one", 400, "token_invalid")
    n = _store().add_counter(TOKEN_USE, _token_rid(token), "n", 1, PLATFORM)
    if int(n) != 1:
        raise LifecycleError("this link has already been used", 400, "token_used")
    try:
        _store().delete_record(TOKENS, _token_rid(token), PLATFORM)
    except Exception:
        pass
    return rec


# --------------------------------------------------------------------------- #
# passwords and sessions
# --------------------------------------------------------------------------- #
def _set_password(rec: dict, password: str) -> dict:
    from . import auth, users

    auth.check_password_policy(password)
    out = users.save_user({**rec, "password": auth.hash_password(password)})
    auth.revoke_sessions(rec["id"])
    return out


def change_password(user: dict, current: str, new: str) -> dict:
    from . import auth, users

    rec = users.get_user_by_id(user.get("id"))
    if not rec:
        raise LifecycleError("sign in again", 401)
    if not auth.verify_password(current or "", rec.get("password", "")):
        raise LifecycleError("your current password isn't right", 400, "bad_password")
    if current == new:
        raise LifecycleError("choose a password you haven't used here", 400)
    try:
        return _set_password(rec, new)
    except auth.AuthError as e:
        raise LifecycleError(str(e))


def request_reset(email: str, ip: str, dev_base: Optional[str] = None) -> dict:
    """Email a reset link when the address has an account. The answer is identical
    either way. Rate limited (per IP and per address)."""
    from . import email as _email, ratelimit, users

    e = _norm_email(email)
    generic = {"ok": True, "detail": "If that email has an account, a reset link is on its way."}
    if not _valid_email(e):
        return generic
    if not ratelimit.allow(f"pwreset-ip:{ip}", 5, 600) or not ratelimit.allow(f"pwreset-email:{e}", 3, 3600):
        raise LifecycleError("too many reset requests — try again later", 429, "rate_limited")
    rec = users.get_user(e)
    if not rec:
        return generic
    token = issue_token("reset", {"uid": rec["id"]}, RESET_TTL_S)
    url = link("reset", token, dev_base)
    if not url:
        _log.error("password reset not sent: ADPILOT_PUBLIC_ORIGIN is not set")
        return generic
    _email.send(rec["email"], "Reset your AdPilot password",
                "Someone (hopefully you) asked to reset the password of your AdPilot account.\n\n"
                f"Choose a new password here (the link works once, for 30 minutes):\n{url}\n\n"
                "If you didn't ask for this, ignore this email — your password stays the same.",
                idempotency_key="reset-" + _token_rid(token))
    return generic


def reset_password(token: str, password: str) -> None:
    from . import auth, users

    try:
        auth.check_password_policy(password)
    except auth.AuthError as e:
        raise LifecycleError(str(e))
    rec = redeem_token(token, "reset")
    user = users.get_user_by_id((rec.get("subject") or {}).get("uid"))
    if not user:
        raise LifecycleError("this link is invalid or has expired — ask for a new one", 400, "token_invalid")
    _set_password(user, password)


# --------------------------------------------------------------------------- #
# invites
# --------------------------------------------------------------------------- #
def _invite_public(rec: dict) -> dict:
    return {k: rec.get(k) for k in ("id", "email", "role", "permissions", "status", "createdAt",
                                     "expiresAt", "invitedBy")}


def list_invites(account_id: str) -> list[dict]:
    now = time.time()
    out = []
    for r in _store().list_records(INVITES, account_id, limit=200):
        if r.get("status") == "pending" and float(r.get("exp") or 0) < now:
            r = {**r, "status": "expired"}
        out.append(_invite_public(r))
    return out


def _pending_count(account_id: str) -> int:
    now = time.time()
    return len([r for r in _store().list_records(INVITES, account_id, where={"status": "pending"}, limit=1000)
                if float(r.get("exp") or 0) >= now])


def invite(account_id: str, inviter: dict, email: str, permissions: list, role: str = "member",
           dev_base: Optional[str] = None) -> dict:
    from . import auth, email as _email, entitlements, ratelimit, users

    e = _norm_email(email)
    if not _valid_email(e):
        raise LifecycleError("enter a valid email")
    role = role if role in INVITE_ROLES else "member"
    perms = [p for p in (permissions or []) if p in auth.PERMISSIONS]
    if users.get_user(e):
        raise LifecycleError("that email already has an AdPilot login, so it can't join a second workspace yet",
                             409, "email_in_use")
    if not ratelimit.allow(f"invite:{account_id}", 20, 3600):
        raise LifecycleError("too many invites in the last hour — try again later", 429, "rate_limited")
    members = len(users.list_users(account_id))
    entitlements.check_seat_limit(account_id, members + _pending_count(account_id))
    for r in _store().list_records(INVITES, account_id, where={"email": e, "status": "pending"}, limit=50):
        _store().put_record(INVITES, r["id"], {**r, "status": "replaced"}, account_id)
    iid = uuid.uuid4().hex[:16]
    token = issue_token("invite", {"accountId": account_id, "inviteId": iid}, INVITE_TTL_S)
    rec = _store().put_record(INVITES, iid, {"email": e, "role": role, "permissions": perms, "status": "pending",
                                             "createdAt": _now_iso(), "exp": time.time() + INVITE_TTL_S,
                                             "expiresAt": datetime.fromtimestamp(time.time() + INVITE_TTL_S,
                                                                                 tz=timezone.utc).isoformat(timespec="seconds"),
                                             "invitedBy": inviter.get("id"),
                                             "tokenRid": _token_rid(token)}, account_id)
    url = link("invite", token, dev_base)
    sent = False
    if url:
        from . import accounts

        ws = accounts.tenant_name(account_id) if account_id != "default" else "AdPilot"
        who = inviter.get("name") or inviter.get("email") or "A teammate"
        sent = _email.send(e, f"{who} invited you to {ws} on AdPilot",
                           f"{who} invited you to join the workspace \"{ws}\" on AdPilot.\n\n"
                           f"Accept and choose your password here (valid for 7 days):\n{url}\n\n"
                           "If you weren't expecting this, you can ignore it.",
                           idempotency_key="invite-" + iid)
    else:
        _log.error("invite email not sent: ADPILOT_PUBLIC_ORIGIN is not set")
    return {**_invite_public(rec), "email_sent": bool(sent)}


def revoke_invite(account_id: str, invite_id: str) -> bool:
    from .store.records import PLATFORM

    rec = _store().get_record(INVITES, invite_id, account_id)
    if not rec:
        return False
    _store().put_record(INVITES, invite_id, {**rec, "status": "revoked"}, account_id)
    if rec.get("tokenRid"):
        try:
            _store().delete_record(TOKENS, rec["tokenRid"], PLATFORM)
        except Exception:
            pass
    return True


def preview_invite(token: str) -> dict:
    from . import accounts

    rec = peek_token(token, "invite")
    sub = (rec or {}).get("subject") or {}
    inv = _store().get_record(INVITES, sub.get("inviteId", "x"), sub.get("accountId")) if rec else None
    if not inv or inv.get("status") != "pending":
        raise LifecycleError("this invite is invalid or has expired — ask for a new one", 400, "token_invalid")
    return {"email": inv.get("email"), "workspace": accounts.tenant_name(sub["accountId"]),
            "role": inv.get("role")}


def accept_invite(token: str, password: str, name: Optional[str] = None) -> dict:
    """Create the invitee's login in the inviting account. Returns the user record."""
    from . import auth, entitlements, users

    try:
        auth.check_password_policy(password)
    except auth.AuthError as e:
        raise LifecycleError(str(e))
    peek = peek_token(token, "invite")
    sub = (peek or {}).get("subject") or {}
    aid = sub.get("accountId")
    inv = _store().get_record(INVITES, sub.get("inviteId", "x"), aid) if peek else None
    if not inv or inv.get("status") != "pending":
        raise LifecycleError("this invite is invalid or has expired — ask for a new one", 400, "token_invalid")
    if users.get_user(inv["email"]):
        raise LifecycleError("that email already has an AdPilot login — sign in instead", 409, "email_in_use")
    entitlements.check_seat_limit(aid, len(users.list_users(aid)))
    redeem_token(token, "invite")
    display = (name or "").strip()[:80] or inv["email"].split("@")[0]
    rec = users.save_user({
        "id": uuid.uuid4().hex[:16], "email": inv["email"], "name": display,
        "role": inv.get("role") or "member", "platformAdmin": False, "accountId": aid,
        "permissions": list(inv.get("permissions") or []),
        "password": auth.hash_password(password),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })
    _store().put_record(INVITES, inv["id"], {**inv, "status": "accepted", "acceptedAt": _now_iso(),
                                             "userId": rec["id"]}, aid)
    return rec
