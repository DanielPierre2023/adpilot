"""Threads (Meta): text, image, video and carousel posts through the Threads API.

Checked against developers.facebook.com/docs/threads on 2026-12-11:

* OAuth: consent at ``https://threads.com/oauth/authorize`` (scopes comma-separated),
  code exchange ``POST https://graph.threads.com/oauth/access_token`` (short-lived,
  1 hour, returns ``user_id``), then ``GET https://graph.threads.com/access_token
  ?grant_type=th_exchange_token`` for a 60-day token, refreshed with
  ``GET /refresh_access_token?grant_type=th_refresh_token`` (token at least 24 h old).
* Scopes: ``threads_basic`` (required) and ``threads_content_publish``.
* Posting is two-step: ``POST /v1.0/{user-id}/threads`` creates a container
  (``media_type`` TEXT | IMAGE | VIDEO | CAROUSEL, ``text`` <= 500, ``image_url`` /
  ``video_url`` that Threads downloads, ``link_attachment`` for text posts,
  ``is_carousel_item`` for 2-20 carousel children, ``is_made_with_ai``), we wait until
  ``GET /v1.0/{container}?fields=status`` is ``FINISHED``, then
  ``POST /v1.0/{user-id}/threads_publish?creation_id=``.
* Limit: 250 published posts per profile per rolling 24 hours.

Tokens go in the ``Authorization`` header for API calls; the token-exchange endpoints
take them as query parameters (server to server only; request lines are not logged).
"""
from __future__ import annotations

import time
from typing import Optional

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, sleep

GRAPH = "https://graph.threads.com"
API = f"{GRAPH}/v1.0"

_CODES = {
    "190": ("auth", "Threads connection expired or was revoked; reconnect Threads"),
    "10": ("permission", "Threads refused: the app lacks the publishing permission; reconnect Threads"),
    "200": ("permission", "Threads refused: the app lacks the publishing permission; reconnect Threads"),
    "4": ("rate", "Threads rate limit reached; the post will be retried later"),
    "17": ("rate", "Threads rate limit reached; the post will be retried later"),
    "32": ("rate", "Threads rate limit reached; the post will be retried later"),
    "613": ("rate", "Threads rate limit reached; the post will be retried later"),
}


class ThreadsConnector(OAuth2Connector):
    name = "threads"
    display = "Threads"
    scopes = ("threads_basic", "threads_content_publish")
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
                "reel": False, "paid": False}
    uses_pkce = False
    authorize_endpoint = "https://threads.com/oauth/authorize"
    token_endpoint = f"{GRAPH}/oauth/access_token"
    client_id_env = "THREADS_APP_ID"
    client_secret_env = "THREADS_APP_SECRET"
    scope_sep = ","
    api_hosts = ("graph.threads.com",)
    refresh_margin_s = 7 * 24 * 3600
    glyph = "@"
    brand_color = "#101010"
    target_label = "Profile"
    docs_url = "https://developers.facebook.com/docs/threads/posts"

    def media_requirements(self) -> dict:
        return {"label": "Threads", "caption_max": 500, "formats": ["post", "carousel"],
                "carousel": {"min": 2, "max": 20, "types": ["image", "video"]},
                "image_types": ["jpg", "png"], "image_max_bytes": 8 * MB,
                "video_types": ["mp4", "mov"], "video_max_s": 300, "video_max_bytes": 1024 * MB,
                "media_required": False, "daily_limit": 250}

    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _check(self, resp, ok=(200, 201)) -> dict:
        d = json_of(resp)
        if resp.status_code in ok and not d.get("error"):
            return d
        err = d.get("error") if isinstance(d.get("error"), dict) else {}
        raise self.fail(resp, _CODES, code=str(err.get("code") or ""),
                        detail=err.get("error_user_msg") or err.get("message"))

    # -- OAuth ------------------------------------------------------------ #
    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        from ..base import ConnectorError

        short = super().exchange_code(code, redirect_uri, code_verifier)
        try:
            d = self._check(self.http.request("GET", f"{GRAPH}/access_token", params={
                "grant_type": "th_exchange_token", "client_secret": self.client_secret(),
                "access_token": short.access_token}))
            long = self.token_from(d, prev=short)
        except NetworkError as e:
            raise ConnectorError(e.message) from None
        return long

    def refresh(self, token: TokenSet) -> TokenSet:
        d = self._check(self.http.request("GET", f"{GRAPH}/refresh_access_token", params={
            "grant_type": "th_refresh_token", "access_token": token.access_token}))
        return self.token_from(d, prev=token)

    # -- targets ---------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        d = self._check(self.http.request("GET", f"{API}/me", headers=self._auth(token.access_token),
                                          params={"fields": "id,username,name"}))
        uid = str(d.get("id") or (token.extra or {}).get("user_id") or "")
        if not uid.isdigit():
            return []
        return [Target(id=uid, name=d.get("name") or d.get("username") or "", kind="profile",
                       extra={"username": d.get("username")})]

    # -- posting ---------------------------------------------------------- #
    def _container(self, token: str, user: str, fields: dict) -> str:
        d = self._check(self.http.request("POST", f"{API}/{user}/threads", headers=self._auth(token),
                                          data={k: (str(v).lower() if isinstance(v, bool) else str(v))
                                                for k, v in fields.items()}))
        cid = str(d.get("id") or "")
        if not cid.isdigit():
            raise NetworkError("transient", "Threads did not return a container id")
        return cid

    def _wait(self, token: str, cid: str, deadline: float) -> None:
        while True:
            d = self._check(self.http.request("GET", f"{API}/{cid}", headers=self._auth(token),
                                              params={"fields": "status,error_message"}))
            st = d.get("status")
            if st in ("FINISHED", "PUBLISHED"):
                return
            if st in ("ERROR", "EXPIRED"):
                raise NetworkError("permanent", "Threads could not process the media "
                                                f"({_clip(d.get('error_message') or st, 120)})")
            if time.time() >= deadline:
                raise NetworkError("transient", "Threads is still processing the media; the post will be retried")
            sleep(3)

    @staticmethod
    def _public(url: str) -> str:
        if not url.startswith("https://"):
            raise NetworkError("permanent", "Threads needs public https:// media addresses (set ADPILOT_PUBLIC_ORIGIN)")
        return url

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        user = str(target.id)
        if not user.isdigit():
            raise NetworkError("permanent", "the Threads connection has no profile; reconnect Threads")
        media = self.media_list(payload)
        deadline = time.time() + self.poll_budget(payload)
        ai = self.ai_generated(payload) and bool(media)
        caption = (payload.caption or "").strip()
        if not media:
            text = _clip(caption, 500)
            if not text and not payload.link:
                raise NetworkError("permanent", "a Threads post needs text or media")
            fields: dict = {"media_type": "TEXT", "text": text or payload.link}
            if payload.link:
                fields["link_attachment"] = payload.link
            cid = self._container(token, user, fields)
        elif len(media) == 1:
            m = media[0]
            fields = {"media_type": "VIDEO" if m["type"] == "video" else "IMAGE",
                      ("video_url" if m["type"] == "video" else "image_url"): self._public(m["url"]),
                      "text": _clip(self.caption_with_link(payload), 500)}
            if m.get("alt") and m["type"] == "image":
                fields["alt_text"] = _clip(m["alt"], 1000)
            if ai:
                fields["is_made_with_ai"] = True
            cid = self._container(token, user, fields)
        else:
            if len(media) > 20:
                raise NetworkError("permanent", "a Threads carousel takes 2-20 items")
            children = []
            for m in media:
                children.append(self._container(token, user, {
                    "media_type": "VIDEO" if m["type"] == "video" else "IMAGE",
                    ("video_url" if m["type"] == "video" else "image_url"): self._public(m["url"]),
                    "is_carousel_item": True}))
            for ch in children:
                self._wait(token, ch, deadline)
            fields = {"media_type": "CAROUSEL", "children": ",".join(children),
                      "text": _clip(self.caption_with_link(payload), 500)}
            if ai:
                fields["is_made_with_ai"] = True
            cid = self._container(token, user, fields)
        self._wait(token, cid, deadline)
        d = self._check(self.http.request("POST", f"{API}/{user}/threads_publish", headers=self._auth(token),
                                          data={"creation_id": cid}))
        pid = str(d.get("id") or "")
        if not pid:
            raise NetworkError("transient", "Threads accepted the post but returned no id")
        link = None
        try:
            link = self._check(self.http.request("GET", f"{API}/{pid}", headers=self._auth(token),
                                                 params={"fields": "permalink"})).get("permalink")
        except NetworkError:
            pass
        return PublishResult(ok=True, remote_id=pid, permalink=link, raw={"post": pid, "container": cid})


THREADS = register(ThreadsConnector())
