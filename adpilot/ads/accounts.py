"""Per-account ad-account connections (replaces the operator's env ad credentials).

Each account connects ITS OWN ad accounts. A connection is the record
``ad_connections/<network>`` of the account::

    {network, token (sealed, aad "<account>:ads:<network>"), scopes, connectedBy,
     connectedAt, adAccounts[{id, name, currency, status, timezone}],
     pages[{id, name, instagram_id}], pixels[{id, name}],
     selected{ad_account_id, page_id, instagram_id, pixel_id, currency}}

The token is never returned by the API (``public()`` drops it).

**Meta** connects through the generic OAuth routes as network ``meta_ads``
(``GET /connect/meta_ads/start``, owner only), asking for ``ads_management``,
``ads_read``, ``business_management``, ``pages_show_list``, ``pages_read_engagement``.
After the callback the owner picks the ad account, Page and pixel from the lists
fetched from ``/me/adaccounts``, ``/me/accounts`` and ``/act_<id>/adspixels``.

**TikTok** (advertiser_id), **Google Ads** (customer_id + the platform developer token)
and **LinkedIn** (sponsored ad account) have the same record structure and picker
fields (``NETWORKS``); their OAuth apps are not wired yet (``oauth: False``), so they
show as "not available" and a launch on them is refused.
"""
from __future__ import annotations

import re
import time
from typing import Optional
from urllib.parse import urlencode

from ..publish.base import ConnectorError, NetworkConnector, PostPayload, PublishResult, Target, TokenSet, register

COLLECTION = "ad_connections"

# network -> what a tenant connection holds (structure shared by every ad network)
NETWORKS: dict = {
    "meta": {"display": "Meta Ads", "connector": "meta_ads", "oauth": True,
             "scopes": ("ads_management", "ads_read", "business_management", "pages_show_list",
                        "pages_read_engagement"),
             "pick": ("ad_account_id", "page_id", "pixel_id", "instagram_id"),
             "required": ("ad_account_id", "page_id")},
    "tiktok": {"display": "TikTok Ads", "connector": "tiktok_ads", "oauth": False,
               "scopes": ("ad.management", "reporting"), "pick": ("advertiser_id",),
               "required": ("advertiser_id",)},
    "google": {"display": "Google Ads", "connector": "google_ads", "oauth": False,
               "scopes": ("https://www.googleapis.com/auth/adwords",), "pick": ("customer_id", "login_customer_id"),
               "required": ("customer_id",)},
    "linkedin": {"display": "LinkedIn Ads", "connector": "linkedin_ads", "oauth": False,
                 "scopes": ("r_ads", "rw_ads", "r_ads_reporting"), "pick": ("ad_account_id", "org_urn"),
                 "required": ("ad_account_id",)},
}
_ID = re.compile(r"^[A-Za-z0-9_:.-]{1,64}$")


class AdAccountError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from ..store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def _aad(aid: str, network: str) -> str:
    return f"{aid}:ads:{network}"


def get(account_id: Optional[str], network: str) -> Optional[dict]:
    if network not in NETWORKS:
        return None
    try:
        return _store().get_record(COLLECTION, network, _aid(account_id))
    except Exception:
        return None


def token(account_id: Optional[str], network: str) -> Optional[str]:
    from .. import crypto

    rec = get(account_id, network)
    if not rec or not rec.get("token"):
        return None
    return crypto.reveal(rec["token"], _aad(_aid(account_id), network))


def save(account_id: Optional[str], network: str, *, access_token: str, assets: dict, scopes=(),
         actor_id: str = "", expires_at: Optional[float] = None) -> dict:
    from .. import crypto

    aid = _aid(account_id)
    prev = get(aid, network) or {}
    rec = {"network": network, "token": crypto.seal(access_token, _aad(aid, network)),
           "scopes": list(scopes), "connectedBy": actor_id[:64], "connectedAt": time.time(),
           "expiresAt": expires_at, **assets, "selected": dict(prev.get("selected") or {})}
    # keep a previous selection only if it is still available
    sel = rec["selected"]
    if sel.get("ad_account_id") and sel["ad_account_id"] not in {a["id"] for a in rec.get("adAccounts") or []}:
        rec["selected"] = {}
    return _store().put_record(COLLECTION, network, rec, aid)


def disconnect(account_id: Optional[str], network: str) -> bool:
    try:
        return bool(_store().delete_record(COLLECTION, network, _aid(account_id)))
    except Exception:
        return False


def public(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    return {"network": rec.get("network"), "connectedAt": rec.get("connectedAt"),
            "scopes": rec.get("scopes") or [], "adAccounts": rec.get("adAccounts") or [],
            "pages": rec.get("pages") or [], "pixels": rec.get("pixels") or [],
            "selected": rec.get("selected") or {}, "ready": ready(rec)}


def ready(rec: Optional[dict]) -> bool:
    if not rec:
        return False
    spec = NETWORKS.get(rec.get("network") or "", {})
    sel = rec.get("selected") or {}
    return bool(rec.get("token")) and all(sel.get(k) for k in spec.get("required", ()))


def overview(account_id: Optional[str]) -> list:
    from .. import entitlements as ent

    paid = set(ent.plan(ent.plan_of(_aid(account_id)))["paid_networks"])
    out = []
    for net, spec in NETWORKS.items():
        out.append({"network": net, "display": spec["display"], "available": bool(spec["oauth"]),
                    "in_plan": net in paid, "connect": f"/connect/{spec['connector']}/start" if spec["oauth"] else None,
                    "connection": public(get(account_id, net))})
    return out


def select(account_id: Optional[str], network: str, choice: dict) -> dict:
    """Pick the ad account / Page / pixel from the lists fetched at connect time."""
    aid = _aid(account_id)
    rec = get(aid, network)
    if not rec:
        raise AdAccountError(f"connect {NETWORKS.get(network, {}).get('display', network)} first", 404)
    rec = dict(rec)
    sel = dict(rec.get("selected") or {})
    if network == "meta":
        if "ad_account_id" in choice:
            acct = next((a for a in rec.get("adAccounts") or [] if a["id"] == choice["ad_account_id"]), None)
            if not acct:
                raise AdAccountError("pick one of your ad accounts")
            if acct.get("status") not in (1, "1", "ACTIVE", None):
                raise AdAccountError("that ad account is not active in Meta")
            if sel.get("ad_account_id") != acct["id"]:
                sel.pop("pixel_id", None)
                rec["pixels"] = _meta_pixels(aid, acct["id"])
            sel["ad_account_id"], sel["currency"] = acct["id"], acct.get("currency") or "EUR"
        if "page_id" in choice:
            page = next((p for p in rec.get("pages") or [] if p["id"] == choice["page_id"]), None)
            if not page:
                raise AdAccountError("pick one of your Facebook Pages")
            sel["page_id"] = page["id"]
            sel["instagram_id"] = page.get("instagram_id") or ""
        if "pixel_id" in choice:
            pid = choice.get("pixel_id") or ""
            if pid and pid not in {p["id"] for p in rec.get("pixels") or []}:
                raise AdAccountError("pick one of the pixels of this ad account")
            sel["pixel_id"] = pid
    else:
        spec = NETWORKS.get(network)
        if not spec:
            raise AdAccountError("unknown ad network", 404)
        for k in spec["pick"]:
            if k in choice:
                v = str(choice.get(k) or "")
                if v and not _ID.match(v):
                    raise AdAccountError(f"bad {k}")
                sel[k] = v
    rec["selected"] = sel
    return _store().put_record(COLLECTION, network, {k: v for k, v in rec.items()
                                                     if k not in ("id", "accountId", "updatedAt")}, aid)


def publisher_credentials(account_id: Optional[str], network: str) -> Optional[dict]:
    """Credentials for platforms/<network>.py built from THIS account's connection, or
    None when the account has no ready connection for the network."""
    rec = get(account_id, network)
    if not ready(rec):
        return None
    sel = rec.get("selected") or {}
    creds = {k: v for k, v in sel.items() if v}
    creds["access_token"] = token(account_id, network) or ""
    if not creds["access_token"]:
        return None
    if network == "google":
        import os

        creds["developer_token"] = os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN", "")
    return creds


# --------------------------------------------------------------------------- #
# Meta Ads connector (OAuth on the generic /connect routes)
# --------------------------------------------------------------------------- #
def _graph_get(path: str, params: dict, access_token: str) -> dict:
    import httpx

    from ..meta_graph import graph_base

    r = httpx.get(f"{graph_base()}/{path}", params=params, headers={"Authorization": f"Bearer {access_token}"},
                  timeout=30)
    if r.status_code >= 400:
        raise ConnectorError(f"Meta refused the request ({r.status_code})")
    return r.json()


def _meta_pixels(aid: str, ad_account_id: str) -> list:
    tok = token(aid, "meta")
    if not tok or not re.fullmatch(r"act_\d{1,32}", ad_account_id or ""):
        return []
    try:
        data = _graph_get(f"{ad_account_id}/adspixels", {"fields": "id,name", "limit": 50}, tok)
    except ConnectorError:
        return []
    return [{"id": str(p["id"]), "name": str(p.get("name") or "")[:120]} for p in data.get("data") or [] if p.get("id")]


class MetaAdsConnector(NetworkConnector):
    name = "meta_ads"
    display = "Meta Ads"
    scopes = NETWORKS["meta"]["scopes"]
    supports = {"paid": True}
    uses_pkce = False

    def _config(self) -> dict:
        from ..publish import oauth

        return oauth.get_config()

    def is_configured(self) -> bool:
        cfg = self._config()
        return bool(cfg.get("app_id") and cfg.get("app_secret"))

    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        from ..meta_graph import dialog_base

        cfg = self._config()
        if not cfg.get("app_id"):
            raise ConnectorError("Meta App ID is not configured")
        q = urlencode({"client_id": cfg["app_id"], "redirect_uri": redirect_uri, "state": state,
                       "scope": ",".join(self.scopes), "response_type": "code"})
        return f"{dialog_base()}/dialog/oauth?{q}"

    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        from ..meta_graph import graph_base
        from ..publish import oauth

        cfg = self._config()
        if not (cfg.get("app_id") and cfg.get("app_secret")):
            raise ConnectorError("Meta app is not configured")
        if not code:
            raise ConnectorError("missing authorization code")
        tok = oauth._get_json(f"{graph_base()}/oauth/access_token", {
            "client_id": cfg["app_id"], "client_secret": cfg["app_secret"],
            "redirect_uri": redirect_uri, "code": code})
        user_token = tok.get("access_token")
        if not user_token:
            raise ConnectorError("Facebook did not return an access token")
        expires = None
        try:                                   # short-lived -> long-lived (about 60 days)
            ll = oauth._get_json(f"{graph_base()}/oauth/access_token", {
                "grant_type": "fb_exchange_token", "client_id": cfg["app_id"],
                "client_secret": cfg["app_secret"], "fb_exchange_token": user_token})
            user_token = ll.get("access_token") or user_token
            if ll.get("expires_in"):
                expires = time.time() + float(ll["expires_in"])
        except Exception:
            pass
        return TokenSet(access_token=user_token, scopes=self.scopes, expires_at=expires)

    def list_targets(self, token: TokenSet) -> list[Target]:
        data = _graph_get("me/adaccounts", {"fields": "id,account_id,name,currency,account_status,timezone_name",
                                            "limit": 100}, token.access_token)
        return [Target(id=str(a["id"]), name=str(a.get("name") or "")[:120], kind="ad_account",
                       extra={"currency": a.get("currency"), "status": a.get("account_status"),
                              "timezone": a.get("timezone_name")})
                for a in data.get("data") or [] if str(a.get("id", "")).startswith("act_")]

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        accts = self.list_targets(token)
        if not accts:
            raise ConnectorError("no Meta ad accounts found for this login")
        pages = _graph_get("me/accounts", {"fields": "id,name,instagram_business_account", "limit": 100},
                           token.access_token)
        assets = {"adAccounts": [{"id": a.id, "name": a.name, "currency": (a.extra.get("currency") or "EUR"),
                                  "status": a.extra.get("status"), "timezone": a.extra.get("timezone")}
                                 for a in accts],
                  "pages": [{"id": str(p["id"]), "name": str(p.get("name") or "")[:120],
                             "instagram_id": str((p.get("instagram_business_account") or {}).get("id") or "")}
                            for p in pages.get("data") or [] if p.get("id")],
                  "pixels": []}
        save(account_id, "meta", access_token=token.access_token, assets=assets, scopes=token.scopes,
             expires_at=token.expires_at)
        aid = _aid(account_id)
        if len(accts) == 1:                    # one ad account: preselect it (and the only Page)
            choice = {"ad_account_id": accts[0].id}
            if len(assets["pages"]) == 1:
                choice["page_id"] = assets["pages"][0]["id"]
            try:
                select(aid, "meta", choice)
            except AdAccountError:
                pass
        return {"meta_ads": {"ad_accounts": len(accts), "pages": len(assets["pages"])}}

    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        return PublishResult(ok=False, error="meta_ads is for paid campaigns; use /ads/launch")


META_ADS = register(MetaAdsConnector())
