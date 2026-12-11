"""YouTube (Shorts and regular uploads) through the YouTube Data API v3.

Checked against developers.google.com/youtube/v3 on 2026-12-11 (videos resource,
videos.insert, resumable uploads):

* Google OAuth (see ``google.py``) with scopes ``youtube.upload`` (insert) and
  ``youtube.readonly`` (``channels.list?mine=true`` to name the channel).
* Resumable upload: ``POST https://www.googleapis.com/upload/youtube/v3/videos
  ?uploadType=resumable&part=snippet,status`` with the metadata JSON and
  ``X-Upload-Content-Length`` / ``X-Upload-Content-Type``; the ``Location`` header is
  the session URI; ``PUT`` the bytes there → the video resource.
* ``snippet.title`` <= 100 and ``description`` <= 5000 characters, neither may contain
  ``<`` or ``>``. ``status.privacyStatus`` public | unlisted | private;
  ``status.publishAt`` (private, never published) schedules natively;
  ``status.selfDeclaredMadeForKids``; ``status.containsSyntheticMedia`` discloses
  realistic altered or synthetic content (on for AdPilot media unless the post sets
  ``extra["ai_generated"] = False``).
* Shorts: a vertical or square video up to 3 minutes; ``#Shorts`` is added to the title
  for the ``reel``/``short`` formats.
* Quota: ``videos.insert`` costs 1600 of the default 10,000 daily units (about six
  uploads a day per Google Cloud project) until a quota increase is granted. Uploads
  from an API project that has not passed YouTube's compliance audit are locked to
  private.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, _clip, json_of, video_cap
from .google import GoogleConnector

API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
_ANGLE = re.compile(r"[<>]")
PRIVACY = ("public", "unlisted", "private")


class YouTubeConnector(GoogleConnector):
    name = "youtube"
    display = "YouTube"
    scopes = ("https://www.googleapis.com/auth/youtube.upload",
              "https://www.googleapis.com/auth/youtube.readonly")
    supports = {"organic_image": False, "organic_video": True, "carousel": False, "story": False,
                "reel": True, "paid": False}
    api_hosts = ("www.googleapis.com", "oauth2.googleapis.com", "youtube.googleapis.com")
    upload_domains = ("googleapis.com",)
    glyph = "▶"
    brand_color = "#FF0000"
    target_label = "Channel"
    docs_url = "https://developers.google.com/youtube/v3/docs/videos/insert"

    def media_requirements(self) -> dict:
        return {"label": "YouTube", "caption_max": 5000, "title_max": 100, "formats": ["reel", "post"],
                "video_types": ["mp4", "mov", "webm"], "short_max_s": 180, "short_aspect": "9:16 or 1:1",
                "video_max_bytes": 256 * 1024 * MB, "media_required": True, "requires": ["video"]}

    def list_targets(self, token: TokenSet) -> list[Target]:
        d = self._check(self.http.request("GET", f"{API}/channels", headers=self._auth(token.access_token),
                                          params={"part": "snippet", "mine": "true", "maxResults": 50}))
        out = []
        for ch in d.get("items") or []:
            sn = ch.get("snippet") or {}
            if ch.get("id"):
                out.append(Target(id=str(ch["id"]), name=sn.get("title") or "", kind="channel",
                                  extra={"username": sn.get("customUrl")}))
        return out

    @staticmethod
    def metadata(payload: PostPayload, ai: bool, now: float | None = None) -> tuple[dict, bool]:
        x = payload.extra or {}
        caption = _ANGLE.sub("", payload.caption or "").strip()
        title = _ANGLE.sub("", str(x.get("title") or caption.split("\n", 1)[0] or "Video")).strip() or "Video"
        shorts = payload.format in ("reel", "short", "story") or bool(x.get("shorts"))
        if shorts and "#shorts" not in title.lower():
            title = _clip(title, 100 - len(" #Shorts")) + " #Shorts"
        desc = caption
        if payload.link and payload.link not in desc:
            desc = (desc + "\n\n" + _ANGLE.sub("", payload.link)).strip()
        privacy = str(x.get("privacy_status") or "public").lower()
        if privacy not in PRIVACY:
            privacy = "public"
        status: dict = {"privacyStatus": privacy, "selfDeclaredMadeForKids": bool(x.get("made_for_kids", False)),
                        "containsSyntheticMedia": bool(ai), "embeddable": True, "publicStatsViewable": True}
        scheduled = False
        now = time.time() if now is None else now
        if payload.scheduled_unix and payload.scheduled_unix > now + 120 and privacy == "public":
            status["privacyStatus"] = "private"
            status["publishAt"] = datetime.fromtimestamp(payload.scheduled_unix, tz=timezone.utc) \
                .isoformat(timespec="seconds").replace("+00:00", "Z")
            scheduled = True
        snippet = {"title": _clip(title, 100), "description": desc[:5000],
                   "categoryId": str(x.get("category_id") or "22")}
        tags = [t.lstrip("#") for t in re.findall(r"#(\w+)", caption)][:15]
        if tags:
            snippet["tags"] = tags
        return {"snippet": snippet, "status": status}, scheduled

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        media = self.media_list(payload)
        videos = [m for m in media if m["type"] == "video"]
        if len(videos) != 1 or len(media) != 1:
            raise NetworkError("permanent", "a YouTube post needs exactly one video")
        m = _media.load(videos[0]["url"], kind="video", max_bytes=video_cap(), display=self.display)
        meta, scheduled = self.metadata(payload, self.ai_generated(payload))
        init = self.http.request("POST", UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"},
                                 json=meta, headers={**self._auth(token), "X-Upload-Content-Length": str(m.size),
                                                     "X-Upload-Content-Type": m.mime})
        self._check(init, ok=(200, 201))
        session = init.headers.get("location") or ""
        if not session:
            raise NetworkError("transient", "YouTube did not open an upload session")
        up = self.http.request("PUT", session, upload=True, timeout=600, content=m.data,
                               headers={**self._auth(token), "Content-Type": m.mime})
        v = self._check(up, ok=(200, 201))
        vid = str(v.get("id") or "")
        if not vid:
            raise NetworkError("transient", "YouTube accepted the upload but returned no video id")
        if (v.get("status") or {}).get("uploadStatus") in ("rejected", "failed"):
            why = (v.get("status") or {}).get("rejectionReason") or (v.get("status") or {}).get("failureReason")
            raise NetworkError("permanent", f"YouTube rejected the video ({_clip(why or 'unknown', 80)})")
        is_short = "#shorts" in meta["snippet"]["title"].lower()
        link = f"https://www.youtube.com/shorts/{vid}" if is_short else f"https://www.youtube.com/watch?v={vid}"
        return PublishResult(ok=True, remote_id=vid, permalink=link, scheduled=scheduled,
                             raw={"post": vid, "privacy": meta["status"]["privacyStatus"]})

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", str(remote_id or "")):
            return False
        resp = self.http.request("DELETE", f"{API}/videos", params={"id": remote_id}, headers=self._auth(token))
        return resp.status_code in (204, 404)


YOUTUBE = register(YouTubeConnector())
