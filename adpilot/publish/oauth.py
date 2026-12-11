"""One-click Facebook / Instagram connect (Meta OAuth).

The platform's Meta app (META_APP_ID / META_APP_SECRET env, or an admin-stored fallback).
The user then clicks "Connect with Facebook", authorises on Facebook, and AdPilot
exchanges the returned code for a long-lived **Page access token + Page id** and stores
it as a connection — exactly what ``publishers.py`` posts with. If the Page has a linked
Instagram business account, that is connected too. The App Secret and all tokens stay
on the server and are never returned to the browser.

Live Graph calls happen only in ``exchange_and_connect`` (server-to-server); URL building
and state handling are pure, so they're unit-tested without hitting Facebook.
"""
from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urlencode

from ..meta_graph import dialog_base, graph_base

# Pages + publishing + Instagram content publishing. The user grants these on the dialog.
SCOPES = ("pages_show_list,pages_manage_posts,pages_read_engagement,business_management,"
          "instagram_basic,instagram_content_publish")

_APP_ID_KEY = "__meta_app_id__"
_APP_SECRET_KEY = "__meta_app_secret__"
# httpx logs request URLs at INFO; Graph's token endpoints carry the code and app
# secret in the query string, so keep those lines out of the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)


def _store():
    from ..store import get_store

    return get_store()


# -- app config (the platform's Meta app) ---------------------------------- #
# The Meta app belongs to the PLATFORM, not to a customer: META_APP_ID / META_APP_SECRET
# from the environment are authoritative. A value stored via the platform-admin-only
# /connections/facebook/config route is a fallback for deployments without the env vars.
_SECRET_AAD = "__platform__:meta_app_secret"


def get_config() -> dict:
    import os

    env_id = (os.environ.get("META_APP_ID") or "").strip()
    env_secret = (os.environ.get("META_APP_SECRET") or "").strip()
    if env_id and env_secret:
        return {"app_id": env_id, "app_secret": env_secret, "source": "env"}
    from .. import crypto

    s = _store()
    stored = s.get_setting(_APP_SECRET_KEY) or ""
    try:
        secret = crypto.reveal(stored, _SECRET_AAD) or ""   # legacy plaintext passes through
    except crypto.CryptoError:
        secret = ""
    return {"app_id": (s.get_setting(_APP_ID_KEY) or ""), "app_secret": secret, "source": "store"}


def set_config(app_id: Optional[str], app_secret: Optional[str]) -> dict:
    """Store the fallback Meta app config. The App Secret is sealed (AES-256-GCM)."""
    from .. import crypto

    s = _store()
    if app_id is not None:
        s.set_setting(_APP_ID_KEY, (app_id or "").strip())
    if app_secret:  # only overwrite the secret when a new one is actually provided
        s.set_setting(_APP_SECRET_KEY, crypto.seal(app_secret.strip(), _SECRET_AAD))
    return public_config()


def public_config() -> dict:
    """Safe view (platform admin) — the App Secret is never included."""
    cfg = get_config()
    return {"configured": bool(cfg["app_id"] and cfg["app_secret"]),
            "app_id": cfg["app_id"] or None, "source": cfg["source"]}


# -- CSRF state ------------------------------------------------------------- #
# Delegates to oauth_state (signed, single-use, stored under the starting account).
# The legacy Facebook routes bind the state to the account; the generic
# /connect/{network} routes (routes_connect.py) also bind it to the user.
def new_state(account_id: Optional[str] = None, user_id: Optional[str] = None) -> str:
    """A one-time CSRF state bound to the account (and user) starting the flow."""
    from . import oauth_state
    from .connections import scope

    return oauth_state.issue("facebook", scope(account_id), user_id or "")["state"]


def check_state(state: str, account_id: Optional[str] = None) -> bool:
    return consume_state(state, account_id) is not None


def consume_state(state: str, account_id: Optional[str] = None,
                  user_id: Optional[str] = None) -> Optional[str]:
    """Validate and consume ``state`` for this account (default: the request's);
    the account it was issued for, else None."""
    from . import oauth_state
    from .connections import scope

    acct = scope(account_id)
    rec = oauth_state.consume(state, "facebook", acct, user_id or "")
    return acct if rec is not None else None


# -- OAuth URL -------------------------------------------------------------- #
def auth_url(redirect_uri: str, user_id: Optional[str] = None) -> str:
    cfg = get_config()
    if not cfg["app_id"]:
        raise RuntimeError("Meta App ID is not configured")
    q = urlencode({
        "client_id": cfg["app_id"],
        "redirect_uri": redirect_uri,
        "state": new_state(user_id=user_id),
        "scope": SCOPES,
        "response_type": "code",
    })
    return f"{dialog_base()}/dialog/oauth?{q}"


# -- code -> token -> connection ------------------------------------------- #
def _get_json(url: str, params: dict) -> dict:
    import httpx

    r = httpx.get(url, params=params, timeout=30)
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400:
        msg = ((data.get("error") or {}).get("message")) if isinstance(data, dict) else None
        raise RuntimeError(f"HTTP {r.status_code}: {msg or (r.text or '')[:200]}")
    return data if isinstance(data, dict) else {}


def exchange_and_connect(code: str, redirect_uri: str, account_id: Optional[str] = None) -> dict:
    """Exchange the OAuth ``code`` for a long-lived Page token + id and store the
    connection(s). Returns a short summary. Raises RuntimeError on any failure."""
    cfg = get_config()
    if not (cfg["app_id"] and cfg["app_secret"]):
        raise RuntimeError("Meta app is not configured")
    if not code:
        raise RuntimeError("missing authorization code")

    # 1) code -> short-lived user token
    tok = _get_json(f"{graph_base()}/oauth/access_token", {
        "client_id": cfg["app_id"], "client_secret": cfg["app_secret"],
        "redirect_uri": redirect_uri, "code": code,
    })
    user_token = tok.get("access_token")
    if not user_token:
        raise RuntimeError("Facebook did not return an access token")

    # 2) short-lived -> long-lived user token (best effort)
    try:
        ll = _get_json(f"{graph_base()}/oauth/access_token", {
            "grant_type": "fb_exchange_token", "client_id": cfg["app_id"],
            "client_secret": cfg["app_secret"], "fb_exchange_token": user_token,
        })
        user_token = ll.get("access_token") or user_token
    except Exception:
        pass

    # 3) the user's Pages -> Page access token + id (first page) + linked IG account
    pages = _get_json(f"{graph_base()}/me/accounts", {
        "access_token": user_token,
        "fields": "id,name,access_token,instagram_business_account",
    })
    data = pages.get("data") or []
    if not data:
        raise RuntimeError("no Facebook Pages found for this account")
    page = data[0]
    page_token, page_id = page.get("access_token"), page.get("id")
    if not (page_token and page_id):
        raise RuntimeError("could not read the Page access token")

    from . import connections as _conn

    _conn.save_connection({"platform": "meta", "token": page_token,
                           "target": page_id, "name": page.get("name")}, account_id)
    out: dict = {"facebook": {"page_id": page_id, "name": page.get("name")}, "pages": len(data)}

    iga = (page.get("instagram_business_account") or {}).get("id")
    if iga:
        _conn.save_connection({"platform": "instagram", "token": page_token,
                               "target": iga, "name": page.get("name")}, account_id)
        out["instagram"] = {"ig_id": iga}
    return out
