"""Pinterest: image, carousel and video Pins on a board through API v5.

Checked on 2026-12-11 against developers.pinterest.com (authentication guide) and
Pinterest's published OpenAPI description (github.com/pinterest/api-description, v5):

* OAuth 2.0: consent at ``https://www.pinterest.com/oauth/``; token at
  ``https://api.pinterest.com/v5/oauth/token`` with HTTP Basic client auth. Access tokens
  last 30 days; refresh tokens are "continuous" (60 days, renewed on every refresh).
* Scopes: ``boards:read``, ``pins:read``, ``pins:write``, ``user_accounts:read``.
* Targets are boards (``GET /v5/boards``); a connection = one board.
* ``POST /v5/pins`` with ``board_id``, ``title`` (<= 100), ``description`` (<= 800),
  ``link`` (<= 2048), ``alt_text`` (<= 500), ``ai_disclosures`` and ``media_source``:
  ``image_url`` (Pinterest downloads it), ``multiple_image_urls`` (2-5 images), or
  ``video_id``. Videos: ``POST /v5/media`` → ``upload_url`` + ``upload_parameters``;
  multipart POST of the file to that S3 URL; poll ``GET /v5/media/{id}`` until
  ``succeeded``; then create the Pin with ``cover_image_key_frame_time`` (seconds).
* Trial-access apps create Pins visible only to the app owner until Pinterest grants
  Standard access.
"""
from __future__ import annotations

import time

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, sleep, video_cap

API = "https://api.pinterest.com/v5"

# Pinterest errors are {"code": <int>, "message": ...}; HTTP status decides the kind
_CODES: dict = {}


class PinterestConnector(OAuth2Connector):
    name = "pinterest"
    display = "Pinterest"
    scopes = ("boards:read", "pins:read", "pins:write", "user_accounts:read")
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
                "reel": False, "paid": False}
    uses_pkce = False
    authorize_endpoint = "https://www.pinterest.com/oauth/"
    token_endpoint = "https://api.pinterest.com/v5/oauth/token"
    client_id_env = "PINTEREST_APP_ID"
    client_secret_env = "PINTEREST_APP_SECRET"
    token_auth = "basic"
    scope_sep = ","
    api_hosts = ("api.pinterest.com",)
    upload_domains = ("pinterest-media-upload.s3-accelerate.amazonaws.com",)
    refresh_margin_s = 2 * 24 * 3600
    max_targets = 50
    glyph = "P"
    brand_color = "#E60023"
    target_label = "Board"
    docs_url = "https://developers.pinterest.com/docs/api/v5/pins-create/"

    def media_requirements(self) -> dict:
        return {"label": "Pinterest", "caption_max": 800, "title_max": 100, "formats": ["post", "carousel"],
                "carousel": {"min": 2, "max": 5, "types": ["image"]}, "recommended_aspect": "2:3",
                "image_types": ["jpg", "png", "webp"], "image_max_bytes": 20 * MB,
                "video_types": ["mp4", "mov"], "video_min_s": 4, "video_max_s": 15 * 60,
                "video_max_bytes": 2048 * MB, "media_required": True}

    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _check(self, resp, ok=(200, 201)):
        if resp.status_code in ok:
            return json_of(resp)
        d = json_of(resp)
        raise self.fail(resp, _CODES, code=str(d.get("code") if d.get("code") is not None else ""),
                        detail=d.get("message"))

    # -- targets ---------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        user = self._check(self.http.request("GET", f"{API}/user_account", headers=self._auth(token.access_token)))
        username = user.get("username")
        out: list[Target] = []
        bookmark = None
        for _ in range(5):                       # up to 500 boards
            params = {"page_size": 100}
            if bookmark:
                params["bookmark"] = bookmark
            d = self._check(self.http.request("GET", f"{API}/boards", headers=self._auth(token.access_token),
                                              params=params))
            for b in d.get("items") or []:
                if str(b.get("id") or "").isdigit():
                    out.append(Target(id=str(b["id"]), name=b.get("name") or "", kind="board",
                                      extra={"username": username, "privacy": b.get("privacy")}))
            bookmark = d.get("bookmark")
            if not bookmark:
                break
        return out

    # -- posting ---------------------------------------------------------- #
    @staticmethod
    def _public_url(url: str) -> str:
        if not url.startswith("https://"):
            raise NetworkError("permanent", "Pinterest needs a public https:// image address "
                                            "(set ADPILOT_PUBLIC_ORIGIN)")
        return url

    def _upload_video(self, token: str, url: str, budget_s: float) -> str:
        m = _media.load(url, kind="video", max_bytes=min(2048 * MB, video_cap()), display=self.display)
        reg = self._check(self.http.request("POST", f"{API}/media", headers=self._auth(token),
                                            json={"media_type": "video"}))
        mid, up_url = str(reg.get("media_id") or ""), reg.get("upload_url") or ""
        params = reg.get("upload_parameters") or {}
        if not mid.isdigit() or not up_url:
            raise NetworkError("transient", "Pinterest did not return a video upload slot")
        fields = {str(k): str(v) for k, v in params.items()}
        up = self.http.request("POST", up_url, upload=True, timeout=300, data=fields,
                               files={"file": ("video." + m.ext, m.data, m.mime)})
        if up.status_code not in (200, 201, 204):
            raise self.fail(up, detail="video upload failed")
        deadline = time.time() + budget_s
        while True:
            st = self._check(self.http.request("GET", f"{API}/media/{mid}", headers=self._auth(token)))
            status = st.get("status")
            if status == "succeeded":
                return mid
            if status == "failed":
                raise NetworkError("permanent", "Pinterest could not process the video")
            if time.time() >= deadline:
                raise NetworkError("transient", "Pinterest is still processing the video; the post will be retried")
            sleep(3)

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        if not str(target.id).isdigit():
            raise NetworkError("permanent", "the Pinterest connection has no board; reconnect Pinterest")
        media = self.media_list(payload)
        videos = [m for m in media if m["type"] == "video"]
        images = [m for m in media if m["type"] == "image"]
        if not media:
            raise NetworkError("permanent", "a Pin needs an image or a video")
        if videos and (len(videos) > 1 or images):
            raise NetworkError("permanent", "a Pin takes one video, or 1-5 images")
        x = payload.extra or {}
        caption = (payload.caption or "").strip()
        title = _clip(x.get("title") or caption.split("\n", 1)[0], 100)
        body: dict = {"board_id": str(target.id), "title": title, "description": _clip(caption, 800)}
        if payload.link and payload.link.startswith(("https://", "http://")):
            body["link"] = payload.link[:2048]
        if self.ai_generated(payload):
            body["ai_disclosures"] = {"values": ["AI_MODIFIED"]}
        if videos:
            mid = self._upload_video(token, videos[0]["url"], self.poll_budget(payload))
            src: dict = {"source_type": "video_id", "media_id": mid}
            if x.get("cover_image_url") and str(x["cover_image_url"]).startswith("https://"):
                src["cover_image_url"] = x["cover_image_url"]
            else:
                src["cover_image_key_frame_time"] = int(x.get("cover_image_key_frame_time") or 1)
            body["media_source"] = src
        elif len(images) == 1:
            body["media_source"] = {"source_type": "image_url", "url": self._public_url(images[0]["url"])}
            if images[0].get("alt"):
                body["alt_text"] = _clip(images[0]["alt"], 500)
        else:
            if len(images) > 5:
                raise NetworkError("permanent", "a carousel Pin takes 2-5 images")
            body["media_source"] = {"source_type": "multiple_image_urls",
                                    "items": [{"url": self._public_url(m["url"]), "title": title,
                                               "description": _clip(caption, 500),
                                               **({"link": body["link"]} if body.get("link") else {})}
                                              for m in images]}
        d = self._check(self.http.request("POST", f"{API}/pins", headers=self._auth(token), json=body))
        pid = str(d.get("id") or "")
        if not pid:
            raise NetworkError("transient", "Pinterest accepted the Pin but returned no id")
        return PublishResult(ok=True, remote_id=pid, permalink=f"https://www.pinterest.com/pin/{pid}/",
                             raw={"post": pid})

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        if not str(remote_id).isdigit():
            return False
        resp = self.http.request("DELETE", f"{API}/pins/{remote_id}", headers=self._auth(token))
        return resp.status_code in (204, 404)


PINTEREST = register(PinterestConnector())
