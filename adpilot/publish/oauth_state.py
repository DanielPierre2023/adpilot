"""OAuth ``state`` for every social connect flow: signed, single-use, bound to the
user AND account that started it, with optional PKCE.

    st = issue(network, account_id, user_id, redirect_uri, pkce=True)
    # -> {"state": "...", "code_challenge": "..." | None, "code_challenge_method": "S256" | None}
    rec = consume(st_value, network, account_id, user_id)
    # -> {"network", "redirectUri", "codeVerifier" (plaintext) | None, ...} or None

The state value is ``<nonce>.<mac>``: ``mac`` = HMAC-SHA256 over
``nonce|network|account|user`` with a key derived from ADPILOT_AUTH_SECRET, so a state
minted for one user/account/network is rejected for any other before the store is
even read. The record (collection ``oauth_states``, stored under the STARTING
account, rid = sha256(nonce)) holds the PKCE verifier sealed with crypto.seal and
is deleted on first use; it expires after :data:`TTL` seconds. A connection-swap
CSRF (attacker sends the victim their own callback URL) fails because the
victim's session user/account differ from the ones the state was minted for.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from typing import Optional

COLLECTION = "oauth_states"
TTL = 600.0  # 10 minutes


def _store():
    from ..store import get_store

    return get_store()


def _key() -> bytes:
    from ..auth import _secret

    return hmac.new(_secret(), b"adpilot-oauth-state-v1", hashlib.sha256).digest()


def _mac(nonce: str, network: str, account: str, user: str) -> str:
    msg = f"{nonce}|{network}|{account}|{user}".encode("utf-8")
    return base64.urlsafe_b64encode(hmac.new(_key(), msg, hashlib.sha256).digest()[:18]).decode().rstrip("=")


def _rid(nonce: str) -> str:
    return hashlib.sha256(nonce.encode("utf-8")).hexdigest()[:40]


def _norm(v: Optional[str], default: str = "") -> str:
    return (v or "").strip().lower() or default


def issue(network: str, account_id: Optional[str], user_id: Optional[str],
          redirect_uri: str = "", *, pkce: bool = False, extra: Optional[dict] = None) -> dict:
    from .. import crypto

    net, acct, user = _norm(network), _norm(account_id, "default"), (user_id or "").strip()
    nonce = secrets.token_urlsafe(24)
    out: dict = {"state": f"{nonce}.{_mac(nonce, net, acct, user)}",
                 "code_challenge": None, "code_challenge_method": None}
    rec: dict = {"network": net, "userId": user, "redirectUri": redirect_uri, "ts": time.time(),
                 **(extra or {})}
    if pkce:
        verifier = secrets.token_urlsafe(64)[:96]
        out["code_challenge"] = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
        out["code_challenge_method"] = "S256"
        rec["codeVerifier"] = crypto.seal(verifier, f"{acct}:oauth:{net}")
    _store().put_record(COLLECTION, _rid(nonce), rec, acct)
    return out


def consume(state: str, network: str, account_id: Optional[str], user_id: Optional[str]) -> Optional[dict]:
    """The state's record if it is genuine, unexpired, unused and was issued to this
    network + account + user; else None. A matching state is deleted (single use)."""
    from .. import crypto

    if not state or "." not in state or len(state) > 200:
        return None
    nonce, mac = state.rsplit(".", 1)
    net, acct, user = _norm(network), _norm(account_id, "default"), (user_id or "").strip()
    try:
        want = _mac(nonce, net, acct, user)
    except Exception:
        return None
    if not hmac.compare_digest(mac, want):
        return None
    s = _store()
    rid = _rid(nonce)
    rec = s.get_record(COLLECTION, rid, acct)
    if not rec:
        return None
    if not s.delete_record(COLLECTION, rid, acct):     # a concurrent callback used it first
        return None
    if time.time() - float(rec.get("ts") or 0) >= TTL or rec.get("network") != net:
        return None
    if rec.get("codeVerifier"):
        try:
            rec["codeVerifier"] = crypto.open(rec["codeVerifier"], f"{acct}:oauth:{net}")
        except crypto.CryptoError:
            return None
    else:
        rec["codeVerifier"] = None
    return rec


def purge_expired(limit: int = 500) -> int:
    """Delete expired states across accounts (call from a periodic job). Returns count."""
    s = _store()
    n = 0
    now = time.time()
    for rec in s.list_all_records(COLLECTION, limit=limit):
        if now - float(rec.get("ts") or 0) >= TTL:
            if s.delete_record(COLLECTION, rec["id"], rec.get("accountId")):
                n += 1
    return n
