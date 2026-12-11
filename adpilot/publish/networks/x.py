"""X (Twitter): posts through API v2 with media upload v2.

Checked against docs.x.com on 2026-12-11:

* OAuth 2.0 authorization code with PKCE (required): authorize at
  ``https://x.com/i/oauth2/authorize``, token at ``https://api.x.com/2/oauth2/token``.
  AdPilot is a confidential client (Basic auth with the client id + secret). Access
  tokens last 2 hours; ``offline.access`` gives a refresh token, which ROTATES on every
  refresh (``tokens.ensure_fresh`` serialises refreshes per connection).
* Scopes: ``tweet.read tweet.write users.read media offline.access`` (``media`` is the
  current name of the deprecated ``media.write`` alias).
* Media upload v2 (chunked): ``POST /2/media/upload/initialize`` (JSON ``media_type``,
  ``total_bytes``, ``media_category``), ``POST /2/media/upload/{id}/append`` (multipart
  ``segment_index`` + ``media``, segments up to 8 MB; we send 4 MB),
  ``POST /2/media/upload/{id}/finalize``, then poll
  ``GET /2/media/upload?command=STATUS&media_id=`` while ``processing_info.state`` is
  pending / in_progress.
* Post: ``POST /2/tweets`` ``{"text", "media": {"media_ids": [...]}}``: up to 4 images
  or 1 video / GIF.
* Text: 280 weighted characters (URLs count 23). The caption is shortened to fit and
  the link is kept whole.
"""
from __future__ import annotations

import re
import time
import unicodedata

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, sleep, video_cap

API = "https://api.x.com/2"
SEGMENT = 4 * MB
_URL_RE = re.compile(r"https?://\S+")

_CODES = {
    "duplicate": ("permanent", "X rejected the post as a duplicate of a recent post"),
    "credits": ("permission", "AdPilot's X API usage allowance is exhausted; posting to X resumes once it is "
                              "topped up"),
    "not_enrolled": ("permission", "AdPilot's X app is not enrolled for this API; the platform owner must fix "
                                   "the X developer project"),
}


def weighted_len(text: str) -> int:
    """X's weighted length: URLs count 23, wide (CJK, emoji) characters count 2."""
    n = 0
    pos = 0
    for m in _URL_RE.finditer(text):
        n += _weigh(text[pos:m.start()]) + 23
        pos = m.end()
    return n + _weigh(text[pos:])


def _weigh(s: str) -> int:
    n = 0
    for ch in s:
        cp = ord(ch)
        light = (cp <= 0x10FF or 0x2000 <= cp <= 0x200D or 0x2010 <= cp <= 0x201F or 0x2032 <= cp <= 0x2037)
        n += 1 if light and unicodedata.east_asian_width(ch) not in ("W", "F") else 2
    return n


def fit_text(caption: str, link: str | None, limit: int = 280) -> str:
    caption = (caption or "").strip()
    tail = ""
    if link and link not in caption:
        tail = "\n\n" + link
    if weighted_len(caption + tail) <= limit:
        return caption + tail
    budget = limit - weighted_len(tail) - _weigh("…")
    out = ""
    for ch in caption:                  # at most ~280 iterations: every character weighs >= 1
        if weighted_len(out + ch) > budget:
            break
        out += ch
    return (out.rstrip() + "…" + tail).strip()


class XConnector(OAuth2Connector):
    name = "x"
    display = "X"
    scopes = ("tweet.read", "tweet.write", "users.read", "media", "offline.access")
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
                "reel": False, "paid": False}
    uses_pkce = True
    authorize_endpoint = "https://x.com/i/oauth2/authorize"
    token_endpoint = "https://api.x.com/2/oauth2/token"
    client_id_env = "X_CLIENT_ID"
    client_secret_env = "X_CLIENT_SECRET"
    token_auth = "basic"
    api_hosts = ("api.x.com",)
    refresh_margin_s = 10 * 60
    short_label = "X"
    glyph = "X"
    brand_color = "#0F1419"
    target_label = "Profile"
    docs_url = "https://docs.x.com/x-api/posts/create-post"

    def media_requirements(self) -> dict:
        return {"label": "X", "caption_max": 280, "formats": ["post", "carousel"],
                "carousel": {"min": 2, "max": 4, "types": ["image"]},
                "image_types": ["jpg", "png", "webp", "gif"], "image_max_bytes": 5 * MB,
                "gif_max_bytes": 15 * MB, "video_types": ["mp4", "mov"], "video_min_s": 0.5,
                "video_max_s": 140, "video_max_bytes": 512 * MB, "media_required": False}

    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _check(self, resp, ok=(200, 201, 202, 204)):
        if resp.status_code in ok:
            return json_of(resp)
        d = json_of(resp)
        detail = d.get("detail") or ((d.get("errors") or [{}])[0] or {}).get("message") or d.get("title") or ""
        low = str(detail).lower() + " " + str(d.get("type") or "").lower() + " " + str(d.get("title") or "").lower()
        code = ""
        if "duplicate" in low:
            code = "duplicate"
        elif resp.status_code == 402 or "credit" in low:
            code = "credits"
        elif "client-not-enrolled" in low or "not enrolled" in low:
            code = "not_enrolled"
        raise self.fail(resp, _CODES, code=code, detail=detail)

    # -- targets ---------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        d = self._check(self.http.request("GET", f"{API}/users/me", headers=self._auth(token.access_token)))
        u = d.get("data") or {}
        if not u.get("id"):
            return []
        return [Target(id=str(u["id"]), name=u.get("name") or u.get("username") or "", kind="profile",
                       extra={"username": u.get("username")})]

    # -- media ------------------------------------------------------------ #
    def upload(self, token: str, url: str, kind: str, budget_s: float) -> str:
        req = self.media_requirements()
        cap = min(req["video_max_bytes"], video_cap()) if kind == "video" else req["gif_max_bytes"]
        m = _media.load(url, kind=kind, max_bytes=cap, display=self.display)
        if kind == "image" and m.mime != "image/gif" and m.size > req["image_max_bytes"]:
            raise NetworkError("permanent", "X images must be 5 MB or smaller")
        category = "tweet_video" if kind == "video" else ("tweet_gif" if m.mime == "image/gif" else "tweet_image")
        d = self._check(self.http.request("POST", f"{API}/media/upload/initialize", headers=self._auth(token),
                                          json={"media_type": m.mime, "total_bytes": m.size,
                                                "media_category": category}))
        mid = str((d.get("data") or {}).get("id") or "")
        if not mid.isdigit():
            raise NetworkError("transient", "X did not return a media id")
        for i, start in enumerate(range(0, m.size, SEGMENT)):
            self._check(self.http.request("POST", f"{API}/media/upload/{mid}/append", headers=self._auth(token),
                                          timeout=120, data={"segment_index": str(i)},
                                          files={"media": ("chunk", m.data[start:start + SEGMENT],
                                                           "application/octet-stream")}))
        d = self._check(self.http.request("POST", f"{API}/media/upload/{mid}/finalize", headers=self._auth(token)))
        info = (d.get("data") or {}).get("processing_info")
        deadline = time.time() + budget_s
        while info and info.get("state") in ("pending", "in_progress"):
            if time.time() >= deadline:
                raise NetworkError("transient", "X is still processing the media; the post will be retried")
            sleep(max(1, min(10, int(info.get("check_after_secs") or 2))))
            d = self._check(self.http.request("GET", f"{API}/media/upload", headers=self._auth(token),
                                              params={"command": "STATUS", "media_id": mid}))
            info = (d.get("data") or {}).get("processing_info")
        if info and info.get("state") == "failed":
            err = (info.get("error") or {}).get("message") or "unknown reason"
            raise NetworkError("permanent", f"X could not process the media ({_clip(err, 120)})")
        return mid

    # -- posting ---------------------------------------------------------- #
    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        media = self.media_list(payload)
        videos = [m for m in media if m["type"] == "video"]
        images = [m for m in media if m["type"] == "image"]
        if videos and (len(videos) > 1 or images):
            raise NetworkError("permanent", "an X post takes one video, or up to 4 images")
        if len(images) > 4:
            raise NetworkError("permanent", "an X post takes at most 4 images")
        text = fit_text(payload.caption, payload.link)
        if not text and not media:
            raise NetworkError("permanent", "an X post needs text or media")
        budget = self.poll_budget(payload)
        ids = [self.upload(token, m["url"], m["type"], budget) for m in (videos or images)]
        body: dict = {"text": text} if text else {}       # X takes text, media or both
        if ids:
            body["media"] = {"media_ids": ids}
        d = self._check(self.http.request("POST", f"{API}/tweets", headers=self._auth(token), json=body), ok=(200, 201))
        tid = str((d.get("data") or {}).get("id") or "")
        if not tid:
            return self.accepted_without_id()
        return PublishResult(ok=True, remote_id=tid, permalink=f"https://x.com/i/web/status/{tid}",
                             raw={"post": tid})

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        if not str(remote_id).isdigit():
            return False
        resp = self.http.request("DELETE", f"{API}/tweets/{remote_id}", headers=self._auth(token))
        return resp.status_code in (200, 404) and (resp.status_code == 404 or
                                                    bool((json_of(resp).get("data") or {}).get("deleted")))


X = register(XConnector())
