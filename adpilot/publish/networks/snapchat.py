"""Snapchat: Stories and Spotlight videos on a Public Profile (Snap Public Profile API).

Checked on 2026-12-12 against Snap's developer documentation:

* Get started / access: https://developers.snap.com/marketing-api/Public-Profile-API/GetStarted
  "The Public Profile API is currently allowlist only": Snap allowlists the OAuth client
  id on request. AdPilot treats the network as partner-gated: until the owner sets
  ``SNAPCHAT_PUBLIC_PROFILE_APPROVED=1`` (after Snap confirmed the allowlisting) the
  studio shows "Needs Snap partner approval" and the network neither connects nor
  posts. A non-allowlisted app, or a Snapchat account that is not Owner/Admin of the
  profile, gets ``403 AUTHORIZATION_PERMISSION_DENIED``, reported the same way.
* OAuth 2.0: https://developers.snap.com/marketing-api/Ads-API/authentication
  Consent at ``https://accounts.snapchat.com/login/oauth2/authorize`` (the Snap
  accounts login that Snap Kit's Login Kit web flow also uses) with scope
  ``snapchat-profile-api``; tokens at ``https://accounts.snapchat.com/login/oauth2/access_token``
  with ``client_id`` + ``client_secret`` in the form body and ``redirect_uri`` on the
  code exchange. Access tokens last 3600 s; refresh with ``grant_type=refresh_token``.
  The OAuth app must be created in Snap Business Manager (Business Details); Snap warns
  that a Developer Portal (Snap Kit) client id does not work with this API. Snap
  documents no PKCE, so none is sent; the ``state`` is AdPilot's signed, single-use
  state (publish/oauth_state.py).
* Profiles: https://developers.snap.com/marketing-api/Public-Profile-API/Profiles
  ``GET https://businessapi.snapchat.com/v1/public_profiles/my_profile`` returns the
  profile the token may manage (the connection target).
* Media and posting: https://developers.snap.com/marketing-api/Public-Profile-API/ProfileAssetManagement
  1. encrypt the file with AES-256-CBC (random 32-byte key, 16-byte IV);
  2. ``POST /v1/public_profiles/{id}/media`` ``{type: IMAGE|VIDEO, name, key, iv}``
     (key and IV base64) -> ``media_id``, ``add_path``, ``finalize_path``;
  3. multipart ``POST {add_path}`` ``action=ADD``, ``part_number`` (1-35), ``file`` in
     parts of at most 32 MB (files up to 1 GB), then ``action=FINALIZE``;
  4. ``POST /v1/public_profiles/{id}/stories`` ``{media_id, link?}`` (image, or MP4
     video of 5-300 s; no id in the answer) or ``POST .../spotlights``
     ``{media_id, description (<= 160 chars), locale, link?}`` (MP4 video of 5-300 s)
     -> ``spotlight_id``; ``DELETE .../spotlights/{id}`` removes a Spotlight.
  A media object expires after 24 h (``MEDIA_EXPIRED``: upload again on retry);
  ``MEDIA_POSTING_ALREADY_IN_PROGRESS`` means the first request is still posting.

Formats: a ``post`` or ``story`` becomes a Story (image or video); a ``reel`` becomes a
Spotlight (video only). The post option ``locale`` (e.g. ``fr_FR``; default
``SNAPCHAT_DEFAULT_LOCALE`` or ``en_US``) is sent with Spotlights. Saved Stories,
captions drawn on the Snap and link-sticker placement are not used.
"""
from __future__ import annotations

import base64
import os
import re
import time
from typing import Optional

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, video_cap

API = "https://businessapi.snapchat.com"
ACCOUNTS = "https://accounts.snapchat.com/login/oauth2"
PART = 32 * MB
MAX_PARTS = 35
SPOTLIGHT_DESC_MAX = 160

_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_PATH_RE = re.compile(r"^/(?:[a-z]{2}/)?v1/public_profiles/[0-9a-fA-F-]{36}/media/[0-9a-fA-F-]{36}/multipart-upload$")
_LOCALE_RE = re.compile(r"^[a-z]{2}_[A-Z]{2}$")
_SPOT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,200}$")

_PARTNER = "Needs Snap partner approval: Snap must allowlist AdPilot's app for the Public Profile API"
_CODES = {
    "AUTHORIZATION_PERMISSION_DENIED": (
        "permission", "Snapchat refused: the Snapchat account must be Owner or Admin of this Public Profile, "
                      "and AdPilot's app must be approved by Snap (Snap partner approval)"),
    "MEDIA_EXPIRED": ("transient", "Snapchat's upload expired; the post will be uploaded again"),
    "MEDIA_INVALID": ("permanent", "Snapchat refused the media (photos at most 4320x7680 px; MP4 video only)"),
    "VALIDATION_ERROR_INVALID_LINK": ("permanent", "Snapchat needs a full http:// or https:// link"),
    "VALIDATION_ERROR_INVALID_SPOTLIGHT_LINK": ("permanent", "Snapchat needs a full http:// or https:// link"),
    "VALIDATION_ERROR_LINK_NOT_ACCEPTED": ("permanent", "Snapchat did not accept the link; use another link "
                                                        "or post without it"),
    "VALIDATION_ERROR_OVERLAY_REQUIRES_VERTICAL_VIDEO": (
        "permanent", "a Snapchat video with a link must be vertical (9:16); post it without the link"),
}


def encrypt(data: bytes) -> tuple:
    """``(ciphertext, key, iv)``: AES-256-CBC with PKCS#7 padding (what ``openssl enc
    -aes-256-cbc`` produces), a fresh random key and IV per file."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key, iv = os.urandom(32), os.urandom(16)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(data) + padder.finalize()
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return enc.update(padded) + enc.finalize(), key, iv


class _AlreadyPosting(Exception):
    """Snap is still posting this media from an earlier request: not an error."""


class SnapchatConnector(OAuth2Connector):
    name = "snapchat"
    display = "Snapchat"
    scopes = ("snapchat-profile-api",)
    supports = {"organic_image": True, "organic_video": True, "carousel": False, "story": True,
                "reel": True, "paid": False}
    uses_pkce = False                       # not documented by Snap; state is checked by oauth_state
    authorize_endpoint = f"{ACCOUNTS}/authorize"
    token_endpoint = f"{ACCOUNTS}/access_token"
    client_id_env = "SNAPCHAT_CLIENT_ID"
    client_secret_env = "SNAPCHAT_CLIENT_SECRET"
    api_hosts = ("businessapi.snapchat.com", "accounts.snapchat.com")
    refresh_margin_s = 10 * 60
    max_targets = 1
    short_label = "SC"
    glyph = "S"
    brand_color = "#FFFC00"
    target_label = "Public Profile"
    docs_url = "https://developers.snap.com/marketing-api/Public-Profile-API/ProfileAssetManagement"
    approval_env = "SNAPCHAT_PUBLIC_PROFILE_APPROVED"
    approval_note = _PARTNER

    def media_requirements(self) -> dict:
        lim = {"min_s": 5, "max_s": 300, "max_bytes": 1024 * MB}
        return {"label": "Snapchat", "caption_max": SPOTLIGHT_DESC_MAX, "formats": ["story", "reel"],
                "story": dict(lim), "reel": dict(lim), "image_types": ["jpg", "png"],
                "image_max_bytes": 20 * MB, "image_max_px": [4320, 7680], "video_types": ["mp4"],
                "video_min_s": 5, "video_max_s": 300, "video_max_bytes": 1024 * MB,
                "recommended_aspect": "9:16", "media_required": True, "options": ["locale"]}

    # -- helpers --------------------------------------------------------- #
    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _check(self, resp, ok=(200, 201)) -> dict:
        d = json_of(resp)
        status = str(d.get("request_status") or "").upper()
        if resp.status_code in ok and status != "ERROR":
            return d
        code = str(d.get("error_code") or "")
        if code == "MEDIA_POSTING_ALREADY_IN_PROGRESS":
            raise _AlreadyPosting()
        if resp.status_code == 403 and not code:
            code = "AUTHORIZATION_PERMISSION_DENIED"
        if code.startswith("VALIDATION_ERROR") and code not in _CODES:
            msg = d.get("display_message") or code.replace("_", " ").lower()
            raise NetworkError("permanent", f"Snapchat refused the post ({_clip(msg, 160)})",
                               status=resp.status_code, code=code)
        raise self.fail(resp, _CODES, code=code, detail=d.get("display_message"))

    # -- targets --------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        d = self._check(self.http.request("GET", f"{API}/v1/public_profiles/my_profile",
                                          headers=self._auth(token.access_token)))
        p = d.get("public_profile") or {}
        pid = str(p.get("id") or "")
        if not _UUID_RE.fullmatch(pid):
            return []
        return [Target(id=pid, name=str(p.get("display_name") or p.get("snap_user_name") or ""),
                       kind="public_profile", extra={"username": p.get("snap_user_name")})]

    # -- uploads --------------------------------------------------------- #
    def _path_url(self, path: str, media_id: str) -> str:
        if not isinstance(path, str) or not _PATH_RE.fullmatch(path) or media_id not in path:
            raise NetworkError("permanent", "Snapchat returned an unusable upload address")
        return API + path

    def _upload(self, token: str, pid: str, m: _media.Media) -> str:
        """Encrypt, register and upload ``m``; returns the media id."""
        blob, key, iv = encrypt(m.data)
        parts = [blob[i:i + PART] for i in range(0, len(blob), PART)]
        if len(parts) > MAX_PARTS:
            raise NetworkError("permanent", "the video is too large for Snapchat (1 GB at most)")
        d = self._check(self.http.request(
            "POST", f"{API}/v1/public_profiles/{pid}/media", headers=self._auth(token),
            json={"type": "VIDEO" if m.kind == "video" else "IMAGE", "name": f"adpilot-{int(time.time())}",
                  "key": base64.b64encode(key).decode("ascii"), "iv": base64.b64encode(iv).decode("ascii")}))
        mid = str(d.get("media_id") or "")
        if not _UUID_RE.fullmatch(mid):
            raise NetworkError("transient", "Snapchat did not return a media upload slot")
        add_url = self._path_url(d.get("add_path"), mid)
        fin_url = self._path_url(d.get("finalize_path") or d.get("add_path"), mid)
        for i, part in enumerate(parts, start=1):
            self._check(self.http.request("POST", add_url, headers=self._auth(token), timeout=300,
                                          files={"action": (None, "ADD"), "part_number": (None, str(i)),
                                                 "file": (f"adpilot.{m.ext}.part{i}", part,
                                                          "application/octet-stream")}))
        self._check(self.http.request("POST", fin_url, headers=self._auth(token), timeout=120,
                                      files={"action": (None, "FINALIZE")}))
        return mid

    # -- posting --------------------------------------------------------- #
    @staticmethod
    def locale(payload: PostPayload) -> str:
        for cand in ((payload.extra or {}).get("locale"), os.environ.get("SNAPCHAT_DEFAULT_LOCALE")):
            c = str(cand or "").strip().replace("-", "_")
            if len(c) == 5:
                c = c[:2].lower() + "_" + c[3:].upper()
            if _LOCALE_RE.fullmatch(c):
                return c
        return "en_US"

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        pid = str(target.id)
        if not _UUID_RE.fullmatch(pid):
            raise NetworkError("permanent", "the Snapchat connection has no Public Profile; reconnect Snapchat")
        media = self.media_list(payload)
        if len(media) != 1:
            raise NetworkError("permanent", "a Snapchat Story or Spotlight takes exactly one image or video")
        item = media[0]
        spotlight = (payload.format or "").lower() in ("reel", "spotlight")
        if spotlight and item["type"] != "video":
            raise NetworkError("permanent", "a Spotlight needs a video (MP4, 5-300 s)")
        req = self.media_requirements()
        if item["type"] == "video":
            m = _media.load(item["url"], kind="video", max_bytes=min(req["video_max_bytes"], video_cap()),
                            display=self.display)
            if m.mime != "video/mp4":
                raise NetworkError("permanent", "Snapchat takes MP4 videos only")
        else:
            m = _media.load(item["url"], kind="image", max_bytes=req["image_max_bytes"], display=self.display)
            if m.mime not in ("image/jpeg", "image/png"):
                raise NetworkError("permanent", "Snapchat takes JPEG or PNG images")
        mid = self._upload(token, pid, m)
        body: dict = {"media_id": mid}
        if payload.link and str(payload.link).startswith(("https://", "http://")):
            body["link"] = str(payload.link)[:2048]
        try:
            if spotlight:
                body.update(description=_clip(payload.caption or "", SPOTLIGHT_DESC_MAX),
                            locale=self.locale(payload))
                d = self._check(self.http.request("POST", f"{API}/v1/public_profiles/{pid}/spotlights",
                                                  headers=self._auth(token), json=body))
                sid = str(d.get("spotlight_id") or "")
                if not sid:
                    return self.accepted_without_id("Spotlight")
                return PublishResult(ok=True, remote_id=sid, raw={"post": sid, "kind": "spotlight",
                                                                  "media_id": mid})
            self._check(self.http.request("POST", f"{API}/v1/public_profiles/{pid}/stories",
                                          headers=self._auth(token), json=body))
        except _AlreadyPosting:
            res = self.accepted_without_id("Snap")
            res.raw["state"] = "processing"
            return res
        # a Story answers without an id: it is live on the profile for 24 hours
        res = self.accepted_without_id("Story")
        res.raw.update({"kind": "story", "media_id": mid})
        return res

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        if not _UUID_RE.fullmatch(str(target.id)) or not _SPOT_ID_RE.fullmatch(str(remote_id or "")):
            return False                         # only Spotlights have an id and a delete endpoint
        resp = self.http.request("DELETE", f"{API}/v1/public_profiles/{target.id}/spotlights/{remote_id}",
                                 headers=self._auth(token))
        return resp.status_code in (200, 204, 404)


SNAPCHAT = register(SnapchatConnector())
