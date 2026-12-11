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

import json
import secrets
import time
from typing import Optional
from urllib.parse import urlencode

from ..meta_graph import dialog_base, graph_base

# Pages + publishing + Instagram content publishing. The user grants these on the dialog.
SCOPES = ("pages_show_list,pages_manage_posts,pages_read_engagement,business_management,"
          "instagram_basic,instagram_content_publish")

_APP_ID_KEY = "__meta_app_id__"
_APP_SECRET_KEY = "__meta_app_secret__"
_STATE_PREFIX = "__oauth_state__"
_STATE_TTL = 600.0  # 10 minutes


def _store():
    from ..store import get_store

    return get_store()


# -- app config (the platform's Meta app) ---------------------------------- #
# The Meta app belongs to the PLATFORM, not to a customer: META_APP_ID / META_APP_SECRET
# from the environment are authoritative. A value stored via the platform-admin-only
# /connections/facebook/config route is a fallback for deployments without the env vars.
def get_config() -> dict:
    import os

    env_id = (os.environ.get("META_APP_ID") or "").strip()
    env_secret = (os.environ.get("META_APP_SECRET") or "").strip()
    if env_id and env_secret:
        return {"app_id": env_id, "app_secret": env_secret, "source": "env"}
    s = _store()
    return {"app_id": (s.get_setting(_APP_ID_KEY) or ""),
            "app_secret": (s.get_setting(_APP_SECRET_KEY) or ""), "source": "store"}


def set_config(app_id: Optional[str], app_secret: Optional[str]) -> dict:
    s = _store()
    if app_id is not None:
        s.set_setting(_APP_ID_KEY, (app_id or "").strip())
    if app_secret:  # only overwrite the secret when a new one is actually provided
        s.set_setting(_APP_SECRET_KEY, app_secret.strip())
    return public_config()


def public_config() -> dict:
    """Safe view (platform admin) — the App Secret is never included."""
    cfg = get_config()
    return {"configured": bool(cfg["app_id"] and cfg["app_secret"]),
            "app_id": cfg["app_id"] or None, "source": cfg["source"]}


# -- CSRF state ------------------------------------------------------------- #
def new_state(account_id: Optional[str] = None) -> str:
    """A one-time CSRF state bound to the account that started the connect flow."""
    from .connections import scope

    st = secrets.token_urlsafe(24)
    _store().set_setting(_STATE_PREFIX + st,
                         json.dumps({"ts": time.time(), "account": scope(account_id)}))
    return st


def check_state(state: str) -> bool:
    return consume_state(state) is not None


def consume_state(state: str) -> Optional[str]:
    """Validate and consume ``state``; the account it was issued for, else None."""
    if not state:
        return None
    key = _STATE_PREFIX + state
    val = _store().get_setting(key)
    try:
        _store().delete_setting(key)
    except Exception:
        pass
    if not val:
        return None
    try:
        rec = json.loads(val) if isinstance(val, str) else val
        if (time.time() - float(rec.get("ts", 0))) >= _STATE_TTL:
            return None
        return (rec.get("account") or "").strip().lower() or "default"
    except Exception:
        return None


# -- OAuth URL -------------------------------------------------------------- #
def auth_url(redirect_uri: str) -> str:
    cfg = get_config()
    if not cfg["app_id"]:
        raise RuntimeError("Meta App ID is not configured")
    q = urlencode({
        "client_id": cfg["app_id"],
        "redirect_uri": redirect_uri,
        "state": new_state(),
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
