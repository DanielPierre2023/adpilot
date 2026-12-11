"""Google Business Profile: "What's new" local posts on a business location.

Checked against developers.google.com/my-business on 2026-12-11:

* Google OAuth (see ``google.py``) with the ``business.manage`` scope. The Business
  Profile APIs are gated: the Google Cloud project must be approved for "Business
  Profile API access" (application form) before any call succeeds; until then calls
  answer 403 / quota 0.
* Locations: ``GET mybusinessaccountmanagement.googleapis.com/v1/accounts`` then
  ``GET mybusinessbusinessinformation.googleapis.com/v1/{account}/locations
  ?readMask=name,title``. A connection = one location, stored as
  ``accounts/{a}/locations/{l}``.
* Posts: ``POST mybusiness.googleapis.com/v4/accounts/{a}/locations/{l}/localPosts``
  with ``languageCode``, ``summary`` (<= 1500 characters), ``topicType=STANDARD``,
  ``callToAction`` {``actionType`` BOOK | ORDER | SHOP | LEARN_MORE | SIGN_UP | CALL,
  ``url``} and ``media`` [{``mediaFormat: PHOTO``, ``sourceUrl``}] (``sourceUrl`` is the
  only supported media field; Google downloads the photo). Videos are not supported in
  local posts.
"""
from __future__ import annotations

import re

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from ._common import MB, NetworkError, _clip
from .google import GoogleConnector

ACCOUNTS = "https://mybusinessaccountmanagement.googleapis.com/v1/accounts"
INFO = "https://mybusinessbusinessinformation.googleapis.com/v1"
POSTS = "https://mybusiness.googleapis.com/v4"
CTAS = ("BOOK", "ORDER", "SHOP", "LEARN_MORE", "SIGN_UP", "CALL")
_LOC_RE = re.compile(r"^accounts/\d+/locations/\d+$")
_POST_RE = re.compile(r"^accounts/\d+/locations/\d+/localPosts/[A-Za-z0-9_-]+$")


class GoogleBusinessConnector(GoogleConnector):
    name = "google_business"
    display = "Google Business Profile"
    scopes = ("https://www.googleapis.com/auth/business.manage",)
    supports = {"organic_image": True, "organic_video": False, "carousel": False, "story": False,
                "reel": False, "paid": False}
    api_hosts = ("mybusinessaccountmanagement.googleapis.com", "mybusinessbusinessinformation.googleapis.com",
                 "mybusiness.googleapis.com", "oauth2.googleapis.com")
    max_targets = 50
    glyph = "G"
    brand_color = "#1A73E8"
    target_label = "Business location"
    docs_url = "https://developers.google.com/my-business/content/posts-data"

    def media_requirements(self) -> dict:
        return {"label": "Google Business Profile", "caption_max": 1500, "formats": ["post"],
                "image_types": ["jpg", "png"], "image_max_bytes": 5 * MB, "image_min_px": 250,
                "media_required": False}

    def list_targets(self, token: TokenSet) -> list[Target]:
        acc = self._check(self.http.request("GET", ACCOUNTS, headers=self._auth(token.access_token),
                                            params={"pageSize": 20}))
        out: list[Target] = []
        for a in (acc.get("accounts") or [])[:10]:
            aname = str(a.get("name") or "")
            if not re.fullmatch(r"accounts/\d+", aname):
                continue
            d = self._check(self.http.request("GET", f"{INFO}/{aname}/locations",
                                              headers=self._auth(token.access_token),
                                              params={"readMask": "name,title", "pageSize": 100}))
            for loc in d.get("locations") or []:
                lname = str(loc.get("name") or "")
                if re.fullmatch(r"locations/\d+", lname):
                    out.append(Target(id=f"{aname}/{lname}", name=loc.get("title") or "", kind="location",
                                      extra={"username": a.get("accountName")}))
        return out

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        if not _LOC_RE.match(str(target.id)):
            raise NetworkError("permanent", "the Google Business Profile connection has no location; reconnect")
        media = self.media_list(payload)
        if any(m["type"] == "video" for m in media):
            raise NetworkError("permanent", "Google Business Profile posts support photos only")
        if len(media) > 1:
            raise NetworkError("permanent", "a Google Business Profile post takes one photo")
        x = payload.extra or {}
        summary = _clip((payload.caption or "").strip(), 1500)
        if not summary:
            raise NetworkError("permanent", "a Google Business Profile post needs text")
        body: dict = {"languageCode": str(x.get("language") or "en")[:10], "summary": summary,
                      "topicType": "STANDARD"}
        cta = str(x.get("cta") or "LEARN_MORE").upper()
        if cta == "CALL":
            body["callToAction"] = {"actionType": "CALL"}
        elif payload.link and payload.link.startswith(("https://", "http://")):
            body["callToAction"] = {"actionType": cta if cta in CTAS else "LEARN_MORE", "url": payload.link}
        if media:
            url = media[0]["url"]
            if not url.startswith("https://"):
                raise NetworkError("permanent", "Google needs a public https:// photo address "
                                                "(set ADPILOT_PUBLIC_ORIGIN)")
            body["media"] = [{"mediaFormat": "PHOTO", "sourceUrl": url}]
        d = self._check(self.http.request("POST", f"{POSTS}/{target.id}/localPosts", headers=self._auth(token),
                                          json=body), ok=(200, 201))
        name = str(d.get("name") or "")
        if not name:
            raise NetworkError("transient", "Google accepted the post but returned no id")
        if d.get("state") == "REJECTED":
            raise NetworkError("permanent", "Google rejected the post under its content policy")
        return PublishResult(ok=True, remote_id=name, permalink=d.get("searchUrl") or None,
                             raw={"post": name, "state": d.get("state")})

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        if not _POST_RE.match(str(remote_id or "")):
            return False
        resp = self.http.request("DELETE", f"{POSTS}/{remote_id}", headers=self._auth(token))
        return resp.status_code in (200, 204, 404)


GOOGLE_BUSINESS = register(GoogleBusinessConnector())
