"""TikTok: direct posting of videos and photo posts through the Content Posting API.

Checked against developers.tiktok.com on 2026-12-11 (Content Posting API: Direct Post
reference, Photo Post reference, Query Creator Info, Media Transfer Guide):

* Login Kit OAuth 2.0: ``https://www.tiktok.com/v2/auth/authorize/`` (``client_key``,
  comma-separated ``scope``), token ``POST https://open.tiktokapis.com/v2/oauth/token/``
  (form body with ``client_key`` + ``client_secret``). Access tokens last 24 h, refresh
  tokens 365 days; refresh with ``grant_type=refresh_token``.
* Scopes: ``user.info.basic``, ``video.publish`` (direct post).
* Before every post: ``POST /v2/post/publish/creator_info/query/`` (20/min per token)
  for the privacy options, interaction settings and max video duration. The privacy
  level sent must be one of ``privacy_level_options``.
* Video: ``POST /v2/post/publish/video/init/`` (6/min per token) with ``post_info``
  {title <= 2200, privacy_level, disable_comment/duet/stitch, brand_content_toggle,
  brand_organic_toggle, is_aigc} and ``source_info`` ``PULL_FROM_URL`` (URL prefix /
  domain verified in the TikTok developer portal) or ``FILE_UPLOAD`` (chunks of 5-64 MB,
  ``total_chunk_count = floor(size / chunk_size)``, the last chunk takes the remainder,
  files up to 64 MB in one chunk; ``PUT`` with ``Content-Range``).
* Photos: ``POST /v2/post/publish/content/init/`` with ``media_type=PHOTO``,
  ``post_mode=DIRECT_POST``, ``PULL_FROM_URL`` only, 1-35 JPEG/WebP images, title <= 90,
  description <= 4000, top-level ``is_aigc``.
* Status: ``POST /v2/post/publish/status/fetch/`` until ``PUBLISH_COMPLETE`` or ``FAILED``.
* Until TikTok audits the app, every post must be private (``SELF_ONLY``).

The AI-generated label (``is_aigc``) is on for AdPilot media unless the post sets
``extra["ai_generated"] = False``. ``brand_organic_toggle`` (promoting your own
business) defaults on; ``brand_content_toggle`` (a paid partnership) is off unless set.
"""
from __future__ import annotations

import os
import time
from typing import Optional

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import (MB, NetworkError, OAuth2Connector, Window, _clip, _truthy, json_of, sleep,
                      token_key, video_cap)

API = "https://open.tiktokapis.com/v2"
PRIVACY = ("PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")
SINGLE_CHUNK_MAX = 64 * MB
CHUNK = 10 * MB
INIT_WINDOW = Window(6, 60)
INFO_WINDOW = Window(20, 60)

_CODES = {
    "access_token_invalid": ("auth", "TikTok connection expired or was revoked; reconnect TikTok"),
    "scope_not_authorized": ("auth", "TikTok was connected without posting permission; reconnect TikTok "
                                     "and allow posting"),
    "spam_risk_too_many_posts": ("rate", "this TikTok account reached its daily post limit; try again tomorrow"),
    "spam_risk_user_banned_from_posting": ("permission", "TikTok has blocked this account from posting"),
    "reached_active_user_cap": ("rate", "AdPilot's TikTok app reached today's publishing quota; "
                                        "the post will be retried"),
    "unaudited_client_can_only_post_to_private_accounts": (
        "permission", "until TikTok approves AdPilot's app, TikTok posts can only be private: "
                      "choose 'Only me' as the audience"),
    "url_ownership_unverified": ("permanent", "the media address is not verified with TikTok "
                                              "(verify the AdPilot domain in the TikTok developer portal)"),
    "privacy_level_option_mismatch": ("permanent", "that TikTok audience is not available for this account"),
    "rate_limit_exceeded": ("rate", "TikTok rate limit reached; the post will be retried shortly"),
    "invalid_param": ("permanent", "TikTok rejected the post settings"),
}
_FAIL_REASONS = {
    "file_format_check_failed": "the video format is not supported (use MP4/H.264)",
    "duration_check_failed": "the video is too long or too short for this account",
    "frame_rate_check_failed": "the video frame rate must be 23-60 fps",
    "picture_size_check_failed": "the picture size is not supported (360-4096 px, max 1080p for photos)",
    "video_pull_failed": "TikTok could not download the video",
    "photo_pull_failed": "TikTok could not download the photo",
    "publish_cancelled": "the post was cancelled",
    "auth_removed": "the TikTok connection was removed; reconnect TikTok",
    "spam_risk_too_many_posts": "this TikTok account reached its daily post limit",
    "spam_risk_user_banned_from_posting": "TikTok has blocked this account from posting",
}


class TikTokConnector(OAuth2Connector):
    name = "tiktok"
    display = "TikTok"
    scopes = ("user.info.basic", "video.publish")
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
                "reel": True, "paid": False}
    uses_pkce = False
    authorize_endpoint = "https://www.tiktok.com/v2/auth/authorize/"
    token_endpoint = "https://open.tiktokapis.com/v2/oauth/token/"
    client_id_env = "TIKTOK_CLIENT_KEY"
    client_secret_env = "TIKTOK_CLIENT_SECRET"
    client_id_param = "client_key"
    scope_sep = ","
    api_hosts = ("open.tiktokapis.com",)
    upload_domains = ("tiktokapis.com",)
    refresh_margin_s = 30 * 60
    short_label = "TT"
    glyph = "♪"
    brand_color = "#000000"
    target_label = "Creator account"
    docs_url = "https://developers.tiktok.com/doc/content-posting-api-get-started"

    def media_requirements(self) -> dict:
        return {"label": "TikTok", "caption_max": 2200, "formats": ["post", "reel", "carousel"],
                "carousel": {"min": 1, "max": 35, "types": ["image"]},
                "image_types": ["jpg", "webp"], "image_max_bytes": 20 * MB, "image_max_px": 1080,
                "video_types": ["mp4", "webm", "mov"], "video_min_s": 3, "video_max_s": 600,
                "video_max_bytes": 4096 * MB, "video_px": [360, 4096], "media_required": True,
                "requires": ["privacy_level"]}

    # -- API helpers ------------------------------------------------------ #
    def _post(self, path: str, token: str, body: dict, *, window: Optional[Window] = None) -> dict:
        if window is not None:
            wait = window.take(token_key(token))
            if wait:
                raise NetworkError("rate", "TikTok allows only a few posts per minute; the post will be retried",
                                   retry_after=wait)
        resp = self.http.request("POST", f"{API}{path}", json=body,
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json; charset=UTF-8"})
        d = json_of(resp)
        err = d.get("error") if isinstance(d.get("error"), dict) else {}
        code = str(err.get("code") or ("" if resp.status_code < 400 else "http_error"))
        if resp.status_code >= 400 or (code and code != "ok"):
            raise self.fail(resp, _CODES, code=code, detail=err.get("message"))
        return d.get("data") or {}

    def creator_info(self, token: str) -> dict:
        return self._post("/post/publish/creator_info/query/", token, {}, window=INFO_WINDOW)

    # -- targets ---------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        info = self.creator_info(token.access_token)
        open_id = (token.extra or {}).get("open_id") or info.get("creator_username") or ""
        if not open_id:
            return []
        return [Target(id=str(open_id), name=info.get("creator_nickname") or info.get("creator_username") or "",
                       kind="creator", extra={"username": info.get("creator_username")})]

    # -- posting ---------------------------------------------------------- #
    @staticmethod
    def choose_privacy(options: list, wanted: Optional[str]) -> str:
        opts = [o for o in (options or []) if o in PRIVACY]
        if not opts:
            raise NetworkError("permission", "TikTok offers no audience for this account right now")
        if wanted:
            if wanted not in opts:
                raise NetworkError("permanent", f"the TikTok audience {wanted} is not available for this "
                                                f"account (choose one of: {', '.join(opts)})")
            return wanted
        for cand in (os.environ.get("TIKTOK_DEFAULT_PRIVACY"), "PUBLIC_TO_EVERYONE"):
            if cand and cand in opts:
                return cand
        return opts[0]

    def _pull_url(self, url: str, photo: bool = False) -> Optional[str]:
        """A URL TikTok may pull: only AdPilot's own signed URLs, and only once the
        public origin is verified with TikTok (``TIKTOK_PULL_FROM_URL=1``)."""
        if not _truthy(os.environ.get("TIKTOK_PULL_FROM_URL", "")) or not _media.is_own_signed(url):
            return None
        if not photo:
            return url
        from urllib.parse import parse_qs, urlparse

        from ... import media_urls

        p = urlparse(url)
        kind, mid = p.path.split("/")[2], p.path.split("/")[3]
        if kind == "jpeg":
            return url
        if "jpeg" not in getattr(media_urls, "KINDS", ()):
            return None
        q = parse_qs(p.query)
        if not media_urls.verify(kind, mid, (q.get("exp") or [""])[0], (q.get("sig") or [""])[0]):
            return None
        return media_urls.absolute(media_urls.sign(mid, "jpeg", ttl=2 * 24 * 3600))

    def _flags(self, payload: PostPayload, info: dict) -> dict:
        x = payload.extra or {}
        branded = _truthy(x.get("brand_content_toggle", False))
        return {"brand_content_toggle": branded,
                "brand_organic_toggle": _truthy(x.get("brand_organic_toggle", True)),
                "disable_comment": bool(info.get("comment_disabled")) or _truthy(x.get("disable_comment", False))}

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        media = self.media_list(payload)
        videos = [m for m in media if m["type"] == "video"]
        images = [m for m in media if m["type"] == "image"]
        if not media:
            raise NetworkError("permanent", "a TikTok post needs a video or photos")
        if videos and (len(videos) > 1 or images):
            raise NetworkError("permanent", "a TikTok post takes one video, or 1-35 photos")
        info = self.creator_info(token)
        x = payload.extra or {}
        privacy = self.choose_privacy(info.get("privacy_level_options") or [], x.get("privacy_level"))
        flags = self._flags(payload, info)
        if flags["brand_content_toggle"] and privacy == "SELF_ONLY":
            raise NetworkError("permanent", "branded-content TikTok posts cannot be private")
        if videos:
            pid = self._init_video(token, payload, info, privacy, flags, videos[0]["url"])
        else:
            pid = self._init_photos(token, payload, privacy, flags, images)
        return self._await(token, pid, target, self.poll_budget(payload))

    def _init_video(self, token, payload, info, privacy, flags, url) -> str:
        x = payload.extra or {}
        post_info = {"title": self.caption_with_link(payload, 2200), "privacy_level": privacy,
                     "disable_duet": bool(info.get("duet_disabled")) or _truthy(x.get("disable_duet", False)),
                     "disable_stitch": bool(info.get("stitch_disabled")) or _truthy(x.get("disable_stitch", False)),
                     "is_aigc": self.ai_generated(payload), **flags}
        if str(x.get("video_cover_timestamp_ms", "")).isdigit():
            post_info["video_cover_timestamp_ms"] = int(x["video_cover_timestamp_ms"])
        pull = self._pull_url(url)
        if pull:
            d = self._post("/post/publish/video/init/", token,
                           {"post_info": post_info, "source_info": {"source": "PULL_FROM_URL", "video_url": pull}},
                           window=INIT_WINDOW)
            return self._pid(d)
        m = _media.load(url, kind="video", max_bytes=min(4096 * MB, video_cap()), display=self.display)
        chunk, count = plan_chunks(m.size)
        d = self._post("/post/publish/video/init/", token,
                       {"post_info": post_info,
                        "source_info": {"source": "FILE_UPLOAD", "video_size": m.size, "chunk_size": chunk,
                                        "total_chunk_count": count}}, window=INIT_WINDOW)
        pid, upload_url = self._pid(d), d.get("upload_url") or ""
        for i in range(count):
            first = i * chunk
            last = m.size - 1 if i == count - 1 else first + chunk - 1
            up = self.http.request("PUT", upload_url, upload=True, timeout=300, content=m.data[first:last + 1],
                                   headers={"Content-Type": m.mime, "Content-Range": f"bytes {first}-{last}/{m.size}"})
            if up.status_code not in (200, 201, 206):
                raise self.fail(up, detail=f"upload of part {i + 1}/{count} failed")
        return pid

    def _init_photos(self, token, payload, privacy, flags, images) -> str:
        if len(images) > 35:
            raise NetworkError("permanent", "a TikTok photo post takes at most 35 photos")
        urls = []
        for m in images:
            u = self._pull_url(m["url"], photo=True)
            if not u:
                raise NetworkError("permanent", "TikTok photo posts need AdPilot's own JPEG media on a domain "
                                                "verified with TikTok (TIKTOK_PULL_FROM_URL)")
            urls.append(u)
        x = payload.extra or {}
        title = _clip(x.get("title") or (payload.caption or "").split("\n", 1)[0], 90)
        body = {"media_type": "PHOTO", "post_mode": "DIRECT_POST",
                "post_info": {"title": title, "description": self.caption_with_link(payload, 4000),
                              "privacy_level": privacy, "auto_add_music": _truthy(x.get("auto_add_music", True)),
                              **flags},
                "source_info": {"source": "PULL_FROM_URL", "photo_images": urls,
                                "photo_cover_index": min(int(x.get("photo_cover_index") or 0), len(urls) - 1)},
                "is_aigc": self.ai_generated(payload)}
        return self._pid(self._post("/post/publish/content/init/", token, body, window=INIT_WINDOW))

    @staticmethod
    def _pid(d: dict) -> str:
        pid = d.get("publish_id")
        if not pid:
            raise NetworkError("transient", "TikTok did not return a publish id")
        return str(pid)

    def _await(self, token: str, pid: str, target: Target, budget_s: float) -> PublishResult:
        deadline = time.time() + budget_s
        while True:
            d = self._post("/post/publish/status/fetch/", token, {"publish_id": pid})
            st = d.get("status")
            if st == "PUBLISH_COMPLETE":
                ids = d.get("publicaly_available_post_id") or d.get("publicly_available_post_id") or []
                post_id = str(ids[0]) if ids else None
                user = (target.extra or {}).get("username")
                link = f"https://www.tiktok.com/@{user}/video/{post_id}" if post_id and user else None
                return PublishResult(ok=True, remote_id=post_id or pid, permalink=link,
                                     raw={"publish_id": pid, "state": "complete"})
            if st == "FAILED":
                reason = str(d.get("fail_reason") or "")
                raise NetworkError("permanent", "TikTok could not publish the post: "
                                   + _FAIL_REASONS.get(reason, _clip(reason or "unknown reason", 120)),
                                   code=reason or None)
            if time.time() >= deadline:
                # accepted and still processing on TikTok's side: it publishes on its own
                return PublishResult(ok=True, remote_id=pid, raw={"publish_id": pid, "state": "processing"})
            sleep(3)


def plan_chunks(size: int) -> tuple:
    """``(chunk_size, total_chunk_count)`` per TikTok's media transfer rules."""
    if size <= 0:
        raise NetworkError("permanent", "the video file is empty")
    if size <= SINGLE_CHUNK_MAX:
        return size, 1
    count = size // CHUNK
    if count > 1000:
        raise NetworkError("permanent", "the video is too large for TikTok")
    return CHUNK, count


TIKTOK = register(TikTokConnector())
