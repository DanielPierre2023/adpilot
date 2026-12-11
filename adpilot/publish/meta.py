"""The Meta (Facebook Pages) connector on the NetworkConnector contract.

OAuth (consent dialog, code exchange, long-lived token, Page token lookup) and Page
posting. Instagram rides on the same Meta login and is a separate track; this
connector stores the linked Instagram business account id as an ``instagram``
connection, exactly as before. HTTP goes only to graph.facebook.com
(``meta_graph.graph_base``) through ``oauth._get_json`` / ``publishers._http_post_form``.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlencode

from ..meta_graph import dialog_base, graph_base
from .base import ConnectorError, NetworkConnector, PostPayload, PublishResult, Target, TokenSet, register


class MetaConnector(NetworkConnector):
    name = "meta"
    display = "Facebook"
    scopes = ("pages_show_list", "pages_manage_posts", "pages_read_engagement", "business_management",
              "instagram_basic", "instagram_content_publish")
    supports = {"organic_image": True, "organic_video": False, "carousel": False, "story": False,
                "reel": False, "paid": True}
    uses_pkce = False          # Facebook Login's confidential-client flow (app secret)

    # -- config ---------------------------------------------------------- #
    def _config(self) -> dict:
        from . import oauth

        return oauth.get_config()

    def is_configured(self) -> bool:
        cfg = self._config()
        return bool(cfg.get("app_id") and cfg.get("app_secret"))

    def media_requirements(self) -> dict:
        return {"image": {"formats": ["jpg", "png"], "max_bytes": 4 * 1024 * 1024}}

    # -- OAuth ----------------------------------------------------------- #
    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        cfg = self._config()
        if not cfg.get("app_id"):
            raise ConnectorError("Meta App ID is not configured")
        q = urlencode({"client_id": cfg["app_id"], "redirect_uri": redirect_uri, "state": state,
                       "scope": ",".join(self.scopes), "response_type": "code"})
        return f"{dialog_base()}/dialog/oauth?{q}"

    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        from . import oauth

        cfg = self._config()
        if not (cfg.get("app_id") and cfg.get("app_secret")):
            raise ConnectorError("Meta app is not configured")
        if not code:
            raise ConnectorError("missing authorization code")
        tok = oauth._get_json(f"{graph_base()}/oauth/access_token", {
            "client_id": cfg["app_id"], "client_secret": cfg["app_secret"],
            "redirect_uri": redirect_uri, "code": code,
        })
        user_token = tok.get("access_token")
        if not user_token:
            raise ConnectorError("Facebook did not return an access token")
        try:                                   # short-lived -> long-lived (best effort)
            ll = oauth._get_json(f"{graph_base()}/oauth/access_token", {
                "grant_type": "fb_exchange_token", "client_id": cfg["app_id"],
                "client_secret": cfg["app_secret"], "fb_exchange_token": user_token,
            })
            user_token = ll.get("access_token") or user_token
        except Exception:
            pass
        return TokenSet(access_token=user_token, scopes=self.scopes)

    def list_targets(self, token: TokenSet) -> list[Target]:
        from . import oauth

        pages = oauth._get_json(f"{graph_base()}/me/accounts", {
            "access_token": token.access_token,
            "fields": "id,name,access_token,instagram_business_account",
        })
        out = []
        for p in pages.get("data") or []:
            if p.get("id") and p.get("access_token"):
                out.append(Target(id=str(p["id"]), name=p.get("name") or "", kind="page",
                                  token=p["access_token"],
                                  extra={"instagram_id": (p.get("instagram_business_account") or {}).get("id")}))
        return out

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        from . import connections

        targets = self.list_targets(token)
        if not targets:
            raise ConnectorError("no Facebook Pages found for this account")
        page = targets[0]
        connections.save_connection({"platform": "meta", "token": page.token, "target": page.id,
                                     "name": page.name}, account_id)
        out: dict = {"facebook": {"page_id": page.id, "name": page.name}, "pages": len(targets)}
        iga = page.extra.get("instagram_id")
        if iga:
            connections.save_connection({"platform": "instagram", "token": page.token, "target": iga,
                                         "name": page.name}, account_id)
            out["instagram"] = {"ig_id": iga}
        return out

    # -- posting --------------------------------------------------------- #
    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        """A Page feed post (link post with ``link``) or a photo post (``image_url``).
        Future-dated posts are held by Facebook (``published=false`` +
        ``scheduled_publish_time``)."""
        from . import publishers

        if not token or not target.id:
            return PublishResult(ok=False, error="no token/page", raw={"needs_connect": True})
        data: dict = {"access_token": token}
        if payload.scheduled_unix:
            data["published"] = "false"
            data["scheduled_publish_time"] = payload.scheduled_unix
        if payload.image_url and str(payload.image_url).startswith("http"):
            url = f"{graph_base()}/{target.id}/photos"
            data["url"] = payload.image_url
            if payload.caption:
                data["caption"] = payload.caption
        else:
            url = f"{graph_base()}/{target.id}/feed"
            if payload.caption:
                data["message"] = payload.caption
            if payload.link:
                data["link"] = payload.link
        res = publishers._http_post_form(url, data)
        post_id = res.get("id") or res.get("post_id")
        permalink = f"https://www.facebook.com/{post_id}" if post_id else None
        return PublishResult(ok=bool(post_id), remote_id=post_id, permalink=permalink,
                             scheduled=bool(payload.scheduled_unix), raw=res)

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        import httpx

        r = httpx.request("DELETE", f"{graph_base()}/{remote_id}", data={"access_token": token}, timeout=30)
        return r.status_code < 400


META = register(MetaConnector())
