"""LinkedIn company pages: organic posts through the versioned Posts API.

Checked against Microsoft Learn on 2026-12-11 (Community Management docs, moniker
li-lms-2026-11):

* OAuth 2.0 authorization code (confidential client, no PKCE for web apps):
  ``https://www.linkedin.com/oauth/v2/authorization`` / ``.../accessToken``. Access
  tokens last 60 days; refresh tokens are issued to apps with programmatic refresh.
* Scopes: ``w_organization_social`` (post as a page; the member must be ADMINISTRATOR,
  CONTENT_ADMINISTRATOR or DIRECT_SPONSORED_CONTENT_POSTER) and ``r_organization_admin``
  (``GET /rest/organizationAcls?q=roleAssignee`` and organization lookup).
* Every ``/rest`` call sends ``LinkedIn-Version: YYYYMM`` (``LINKEDIN_API_VERSION``,
  default :data:`DEFAULT_VERSION`) and ``X-Restli-Protocol-Version: 2.0.0``.
* Posts: ``POST /rest/posts`` → 201, post URN in the ``x-restli-id`` header.
  Images: ``POST /rest/images?action=initializeUpload`` then ``PUT`` the bytes to the
  returned ``uploadUrl``. Videos: ``POST /rest/videos?action=initializeUpload`` with
  ``fileSizeBytes``, ``PUT`` each part of ``uploadInstructions`` (collect ``ETag``s),
  ``POST /rest/videos?action=finalizeUpload``, then wait until the video is
  ``AVAILABLE``. 2-20 images become an organic ``multiImage`` post.
* ``commentary`` uses LinkedIn's "little" text format: reserved characters are escaped
  (hashtags are kept).
"""
from __future__ import annotations

import os
import re
import time
from typing import Optional
from urllib.parse import quote

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, sleep, video_cap

API = "https://api.linkedin.com/rest"
DEFAULT_VERSION = "202611"
POST_ROLES = ("ADMINISTRATOR", "CONTENT_ADMINISTRATOR", "DIRECT_SPONSORED_CONTENT_POSTER")
_LITTLE_RESERVED = re.compile(r"([\\|{}@\[\]()<>*_~])")

_CODES = {
    "ACCESS_DENIED": ("permission", "LinkedIn refused: your LinkedIn account must be an admin or content admin "
                                    "of this page, and the app needs the w_organization_social permission"),
    "TOO_MANY_REQUESTS": ("rate", "LinkedIn rate limit reached; the post will be retried later"),
    "EMPTY_ACCESS_TOKEN": ("auth", "LinkedIn connection expired; reconnect LinkedIn"),
}


def escape_little(text: str) -> str:
    """Escape LinkedIn "little" reserved characters (``#`` stays a hashtag)."""
    return _LITTLE_RESERVED.sub(r"\\\1", text or "")


class LinkedInConnector(OAuth2Connector):
    name = "linkedin"
    display = "LinkedIn"
    scopes = ("r_organization_admin", "w_organization_social")
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
                "reel": False, "paid": False}
    uses_pkce = False
    authorize_endpoint = "https://www.linkedin.com/oauth/v2/authorization"
    token_endpoint = "https://www.linkedin.com/oauth/v2/accessToken"
    client_id_env = "LINKEDIN_CLIENT_ID"
    client_secret_env = "LINKEDIN_CLIENT_SECRET"
    api_hosts = ("api.linkedin.com", "www.linkedin.com")
    upload_domains = ("linkedin.com", "licdn.com")
    refresh_margin_s = 3 * 24 * 3600
    glyph = "in"
    brand_color = "#0A66C2"
    target_label = "Company page"
    docs_url = "https://learn.microsoft.com/linkedin/marketing/community-management/shares/posts-api"

    # -- helpers --------------------------------------------------------- #
    @staticmethod
    def version() -> str:
        v = (os.environ.get("LINKEDIN_API_VERSION") or "").strip()
        return v if re.fullmatch(r"20\d{4}", v) else DEFAULT_VERSION

    def _headers(self, token: str, **extra) -> dict:
        return {"Authorization": f"Bearer {token}", "LinkedIn-Version": self.version(),
                "X-Restli-Protocol-Version": "2.0.0", **extra}

    def _call(self, method: str, url: str, token: str, ok=(200, 201, 204), **kw):
        resp = self.http.request(method, url, headers=self._headers(token, **kw.pop("headers", {})), **kw)
        if resp.status_code not in ok:
            body = json_of(resp)
            raise self.fail(resp, _CODES, code=str(body.get("code") or ""),
                            detail=body.get("message"))
        return resp

    def media_requirements(self) -> dict:
        return {"label": "LinkedIn page", "caption_max": 3000, "formats": ["post", "carousel"],
                "carousel": {"min": 2, "max": 20, "types": ["image"]},
                "image_types": ["jpg", "png", "gif"], "image_max_bytes": 36 * MB,
                "video_types": ["mp4"], "video_min_s": 3, "video_max_s": 30 * 60,
                "video_max_bytes": 500 * MB, "media_required": False}

    # -- targets --------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        resp = self._call("GET", f"{API}/organizationAcls", token.access_token,
                          params={"q": "roleAssignee", "state": "APPROVED", "count": 100})
        out: list[Target] = []
        seen = set()
        for el in json_of(resp).get("elements") or []:
            org = el.get("organization") or el.get("organizationTarget") or ""
            if el.get("role") not in POST_ROLES or el.get("state", "APPROVED") != "APPROVED":
                continue
            if not str(org).startswith("urn:li:organization:") or org in seen:
                continue
            seen.add(org)
            name, vanity = self._org_name(token.access_token, org)
            out.append(Target(id=org, name=name or org.rsplit(":", 1)[-1], kind="organization",
                              extra={"username": vanity, "role": el.get("role")}))
        return out

    def _org_name(self, token: str, org_urn: str) -> tuple:
        oid = org_urn.rsplit(":", 1)[-1]
        if not oid.isdigit():
            return "", None
        try:
            resp = self._call("GET", f"{API}/organizations/{oid}", token)
        except NetworkError:
            return "", None
        d = json_of(resp)
        return str(d.get("localizedName") or ""), d.get("vanityName")

    # -- uploads --------------------------------------------------------- #
    def _upload_image(self, token: str, owner: str, url: str) -> str:
        req = self.media_requirements()
        m = _media.load(url, kind="image", max_bytes=req["image_max_bytes"], display=self.display)
        resp = self._call("POST", f"{API}/images", token, params={"action": "initializeUpload"},
                          json={"initializeUploadRequest": {"owner": owner}})
        v = json_of(resp).get("value") or {}
        if not v.get("uploadUrl") or not v.get("image"):
            raise NetworkError("transient", "LinkedIn did not return an image upload slot")
        up = self.http.request("PUT", v["uploadUrl"], upload=True, timeout=120, content=m.data,
                               headers={"Authorization": f"Bearer {token}", "Content-Type": m.mime})
        if up.status_code not in (200, 201):
            raise self.fail(up, detail="image upload failed")
        return v["image"]

    def _upload_video(self, token: str, owner: str, url: str, budget_s: float) -> str:
        req = self.media_requirements()
        m = _media.load(url, kind="video", max_bytes=min(req["video_max_bytes"], video_cap()),
                        display=self.display)
        resp = self._call("POST", f"{API}/videos", token, params={"action": "initializeUpload"},
                          json={"initializeUploadRequest": {"owner": owner, "fileSizeBytes": m.size,
                                                            "uploadCaptions": False, "uploadThumbnail": False}})
        v = json_of(resp).get("value") or {}
        video = v.get("video")
        parts = v.get("uploadInstructions") or []
        if not video or not parts:
            raise NetworkError("transient", "LinkedIn did not return a video upload slot")
        etags = []
        for p in parts:
            first, last = int(p.get("firstByte", 0)), int(p.get("lastByte", m.size - 1))
            if first < 0 or last >= m.size or last < first:
                raise NetworkError("permanent", "LinkedIn returned an invalid upload range")
            up = self.http.request("PUT", p.get("uploadUrl") or "", upload=True, timeout=300,
                                   content=m.data[first:last + 1],
                                   headers={"Content-Type": "application/octet-stream"})
            if up.status_code not in (200, 201):
                raise self.fail(up, detail="video upload failed")
            etags.append(up.headers.get("etag") or "")
        self._call("POST", f"{API}/videos", token, params={"action": "finalizeUpload"},
                   json={"finalizeUploadRequest": {"video": video, "uploadToken": v.get("uploadToken") or "",
                                                   "uploadedPartIds": etags}})
        self._wait_video(token, video, budget_s)
        return video

    def _wait_video(self, token: str, video: str, budget_s: float) -> None:
        deadline = time.time() + budget_s
        while True:
            d = json_of(self._call("GET", f"{API}/videos/{quote(video, safe='')}", token))
            st = d.get("status")
            if st == "AVAILABLE":
                return
            if st == "PROCESSING_FAILED":
                raise NetworkError("permanent", "LinkedIn could not process the video "
                                                f"({_clip(d.get('processingFailureReason') or 'unknown reason', 120)})")
            if time.time() >= deadline:
                raise NetworkError("transient", "LinkedIn is still processing the video; the post will be retried")
            sleep(3)

    # -- posting --------------------------------------------------------- #
    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        author = target.id
        if not author.startswith(("urn:li:organization:", "urn:li:person:")):
            raise NetworkError("permanent", "the LinkedIn connection has no page; reconnect LinkedIn")
        media = self.media_list(payload)
        text = escape_little(self.caption_with_link(payload, 3000))
        body: dict = {"author": author, "commentary": text, "visibility": "PUBLIC",
                      "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                                       "thirdPartyDistributionChannels": []},
                      "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
        videos = [m for m in media if m["type"] == "video"]
        images = [m for m in media if m["type"] == "image"]
        if videos and (len(videos) > 1 or images):
            raise NetworkError("permanent", "LinkedIn posts take one video, or 1-20 images, not a mix")
        if videos:
            urn = self._upload_video(token, author, videos[0]["url"], self.poll_budget(payload))
            title = _clip((payload.extra or {}).get("title") or payload.caption or "Video", 200)
            body["content"] = {"media": {"id": urn, "title": title}}
        elif len(images) == 1:
            urn = self._upload_image(token, author, images[0]["url"])
            body["content"] = {"media": {"id": urn, "altText": _clip(images[0].get("alt") or "", 4086)}}
        elif images:
            if len(images) > 20:
                raise NetworkError("permanent", "LinkedIn multi-image posts take at most 20 images")
            ids = [{"id": self._upload_image(token, author, m["url"]),
                    "altText": _clip(m.get("alt") or "", 4086)} for m in images]
            body["content"] = {"multiImage": {"images": ids}}
        elif not text:
            raise NetworkError("permanent", "a LinkedIn post needs text or media")
        resp = self._call("POST", f"{API}/posts", token, json=body, ok=(201,))
        urn = resp.headers.get("x-restli-id") or json_of(resp).get("id")
        if not urn:
            raise NetworkError("transient", "LinkedIn accepted the post but returned no id")
        return PublishResult(ok=True, remote_id=urn,
                             permalink=f"https://www.linkedin.com/feed/update/{urn}/",
                             raw={"post": urn})

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        resp = self.http.request("DELETE", f"{API}/posts/{quote(remote_id, safe='')}",
                                 headers=self._headers(token, **{"X-RestLi-Method": "DELETE"}))
        return resp.status_code in (200, 204, 404)


LINKEDIN = register(LinkedInConnector())
