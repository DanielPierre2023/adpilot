"""Reddit: organic image, video, link and text posts to the user's profile or a subreddit.

Checked on 2026-12-12 against Reddit's own documentation:

* Data API rules and rate limits (Reddit Help, "Reddit Data API Wiki"):
  https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki
  OAuth is required, the User-Agent must be unique and descriptive
  (``<platform>:<app ID>:<version> (by /u/<name>)``), and free access is limited to 100
  queries per minute per OAuth client id, averaged over 10 minutes. Every response
  carries ``X-Ratelimit-Used``, ``X-Ratelimit-Remaining`` and ``X-Ratelimit-Reset``
  (seconds to the end of the window, NOT an epoch).
* Responsible Builder Policy:
  https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy
  "You must request access and get explicit approval before accessing any Reddit data
  through our API"; commercial use needs written approval. AdPilot therefore treats
  Reddit as partner-gated: until the owner sets ``REDDIT_API_APPROVED=1`` the network
  shows "Needs Reddit API approval" and neither connects nor posts.
* OAuth 2.0 (code flow): https://github.com/reddit-archive/reddit/wiki/OAuth2
  Consent at ``https://www.reddit.com/api/v1/authorize`` with ``duration=permanent``
  (so a refresh token is issued) and space-separated scopes; tokens at
  ``https://www.reddit.com/api/v1/access_token`` with HTTP Basic client auth. Access
  tokens last one hour; the refresh token does not rotate. API calls go to
  ``https://oauth.reddit.com``. Reddit documents no PKCE, so none is sent; the
  ``state`` is AdPilot's signed, single-use state (publish/oauth_state.py).
* Scopes: ``identity`` (``GET /api/v1/me``), ``submit`` (``POST /api/submit``,
  ``/api/media/asset.json``, ``/api/v1/{sr}/post_requirements``), ``read``.
* Submitting: https://github.com/reddit-archive/reddit/wiki/API:-submit and the live
  reference https://www.reddit.com/dev/api#POST_api_submit (``kind`` link | self |
  image | video, ``title`` <= 300 characters, ``sr``, ``url``, ``text``,
  ``flair_id``/``flair_text``, ``nsfw``, ``spoiler``, ``api_type=json``).
* Media posts: Reddit's upload endpoint is not in the published reference. AdPilot
  follows the flow of the maintained reference client PRAW
  (https://github.com/praw-dev/praw, ``praw/models/media.py`` ``PostMedia._upload``):
  ``POST /api/media/asset.json`` ``{filepath, mimetype}`` returns an upload lease
  (``args.action`` + ``args.fields``) for Reddit's S3 bucket; the file is POSTed there
  as multipart with those fields; the post is submitted with ``kind=image`` (or
  ``video`` plus a ``video_poster_url``) and ``url=<action>/<key>``. Reddit then
  processes the media and answers with a websocket URL instead of a post id, so a
  media post is reported as accepted without an id.

Targets: the connection posts to the user's own profile (``u_<name>``). A post may
choose a subreddit with the post option ``subreddit`` (and ``flair_id`` /
``flair_text`` when the subreddit requires a flair: a subreddit whose
``post_requirements`` say ``is_flair_required`` is refused with a clear error before
anything is uploaded). NSFW and spoiler are always sent off.
"""
from __future__ import annotations

import io
import os
import re
from typing import Optional

from ..base import PostPayload, PublishResult, Target, TokenSet, register
from . import _media
from ._common import MB, NetworkError, OAuth2Connector, _clip, json_of, video_cap

API = "https://oauth.reddit.com"
WWW = "https://www.reddit.com"
UPLOAD_HOST = "reddit-uploaded-media.s3-accelerate.amazonaws.com"
TITLE_MAX = 300
BODY_MAX = 40000
DEFAULT_UA = "web:adpilot-publisher:v1.0"

_PROFILE_RE = re.compile(r"^u_[A-Za-z0-9_-]{3,20}$")
_SUBREDDIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_]{1,20}$")
_FLAIR_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
_UA_RE = re.compile(r"^[\x20-\x7e]{8,200}$")
_WAIT_RE = re.compile(r"(\d+)\s*(second|minute|hour)", re.I)

# Reddit's ``json.errors`` codes -> (kind, user message); ``{sr}`` is the subreddit
_ERRORS = {
    "RATELIMIT": ("rate", "Reddit is limiting how often this account can post; the post will be retried"),
    "SUBMIT_VALIDATION_FLAIR_REQUIRED": ("permanent", "r/{sr} requires a post flair: choose one "
                                                      "(post option flair_id) and publish again"),
    "SUBREDDIT_NOEXIST": ("permanent", "r/{sr} does not exist"),
    "SUBREDDIT_NOTALLOWED": ("permanent", "this Reddit account is not allowed to post in r/{sr}"),
    "SUBREDDIT_REQUIRED": ("permanent", "choose a subreddit or the profile to post to"),
    "BAD_SR_NAME": ("permanent", "that is not a valid subreddit name"),
    "NO_LINKS": ("permanent", "r/{sr} does not allow link posts"),
    "NO_SELFS": ("permanent", "r/{sr} does not allow text posts"),
    "NO_IMAGES": ("permanent", "r/{sr} does not allow image posts"),
    "NO_VIDEOS": ("permanent", "r/{sr} does not allow video posts"),
    "DOMAIN_BANNED": ("permanent", "r/{sr} does not allow links to that website"),
    "TOO_LONG": ("permanent", "the Reddit title or text is too long"),
    "NO_TEXT": ("permanent", "a Reddit post needs a title"),
    "BAD_URL": ("permanent", "Reddit refused the link"),
    "USER_REQUIRED": ("auth", "Reddit connection expired or was revoked; reconnect Reddit"),
    "INVALID_FLAIR": ("permanent", "that flair does not exist in r/{sr}"),
}


def retry_after(resp) -> Optional[int]:
    """Seconds to wait from Reddit's headers (``Retry-After``, else ``X-Ratelimit-Reset``,
    which counts seconds to the end of the window)."""
    for h in ("retry-after", "x-ratelimit-reset"):
        v = str(resp.headers.get(h) or "").strip()
        try:
            if v:
                return max(1, int(float(v) + 0.999))
        except ValueError:
            continue
    return None


def wait_from_message(msg: str) -> Optional[int]:
    """``you are doing that too much. try again in 9 minutes.`` -> 540."""
    m = _WAIT_RE.search(msg or "")
    if not m:
        return None
    n = int(m.group(1))
    return n * {"second": 1, "minute": 60, "hour": 3600}[m.group(2).lower()]


def split_caption(caption: str, title: Optional[str] = None) -> tuple:
    """``(title, body)``: the headline (the first paragraph, or ``title``) and the rest."""
    text = (caption or "").strip()
    if title and str(title).strip():
        t = " ".join(str(title).split())
        body = text
    else:
        first, _, rest = text.partition("\n\n")
        if "\n" in first:
            first, _, more = first.partition("\n")
            rest = (more + ("\n\n" + rest if rest else "")).strip()
        t, body = " ".join(first.split()), rest.strip()
    if len(t) > TITLE_MAX:
        t = t[: TITLE_MAX - 1].rstrip() + "…"
    if len(body) > BODY_MAX:
        body = body[: BODY_MAX - 1].rstrip() + "…"
    return t, body


def plain_poster() -> bytes:
    """A neutral 1280x720 PNG for a video post without a cover image (Reddit requires a
    ``video_poster_url``; it shows until the video is played)."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (1280, 720), (15, 23, 42)).save(buf, format="PNG")
    return buf.getvalue()


class RedditConnector(OAuth2Connector):
    name = "reddit"
    display = "Reddit"
    scopes = ("identity", "submit", "read")
    supports = {"organic_image": True, "organic_video": True, "carousel": False, "story": False,
                "reel": False, "paid": False}
    uses_pkce = False                       # not documented by Reddit; state is checked by oauth_state
    authorize_endpoint = f"{WWW}/api/v1/authorize"
    token_endpoint = f"{WWW}/api/v1/access_token"
    client_id_env = "REDDIT_CLIENT_ID"
    client_secret_env = "REDDIT_CLIENT_SECRET"
    token_auth = "basic"
    extra_auth_params = {"duration": "permanent"}
    api_hosts = ("oauth.reddit.com", "www.reddit.com")
    upload_domains = (UPLOAD_HOST,)
    refresh_margin_s = 10 * 60
    short_label = "RD"
    glyph = "r/"
    brand_color = "#FF4500"
    target_label = "Profile"
    docs_url = "https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki"
    approval_env = "REDDIT_API_APPROVED"
    approval_note = "Needs Reddit API approval: Reddit must approve AdPilot's app before it can post"

    # -- configuration --------------------------------------------------- #
    def request_headers(self) -> dict:
        ua = (os.environ.get("REDDIT_USER_AGENT") or "").strip()
        return {"User-Agent": ua if _UA_RE.fullmatch(ua) else DEFAULT_UA}

    def media_requirements(self) -> dict:
        return {"label": "Reddit", "caption_max": BODY_MAX, "title_max": TITLE_MAX, "formats": ["post"],
                "image_types": ["jpg", "png", "gif"], "image_max_bytes": 20 * MB,
                "video_types": ["mp4", "mov"], "video_max_s": 15 * 60, "video_max_bytes": 1024 * MB,
                "media_required": False, "options": ["subreddit", "flair_id", "flair_text", "title"]}

    # -- helpers --------------------------------------------------------- #
    def _auth(self, token: str) -> dict:
        return {"Authorization": f"bearer {token}"}

    def _fail(self, resp, *, sr: str = "", detail: Optional[str] = None) -> NetworkError:
        err = self.fail(resp, detail=detail)
        if err.kind == "rate":
            err.retry_after = retry_after(resp) or err.retry_after or 60
        if resp.status_code == 403 and sr and not sr.startswith("u_"):
            # a subreddit that is private, banned or bans this account: not a sign-in problem
            err.kind = "permanent"
            err.message = f"Reddit refused the post in r/{sr}: the subreddit is private or this account " \
                          "may not post there"
        return err

    def _get(self, path: str, token: str, **kw) -> dict:
        resp = self.http.request("GET", f"{API}{path}", headers=self._auth(token), **kw)
        if resp.status_code != 200:
            raise self._fail(resp)
        return json_of(resp)

    # -- targets --------------------------------------------------------- #
    def list_targets(self, token: TokenSet) -> list[Target]:
        me = self._get("/api/v1/me", token.access_token)
        name = str(me.get("name") or "")
        if not _PROFILE_RE.fullmatch("u_" + name):
            return []
        return [Target(id=f"u_{name}", name=f"u/{name}", kind="profile", extra={"username": name})]

    # -- subreddit rules ------------------------------------------------- #
    def requirements(self, token: str, sr: str) -> dict:
        """The subreddit's ``post_requirements`` (``{}`` for a profile)."""
        if sr.startswith("u_"):
            return {}
        resp = self.http.request("GET", f"{API}/api/v1/{sr}/post_requirements", headers=self._auth(token))
        if resp.status_code == 404:
            raise NetworkError("permanent", f"r/{sr} does not exist", status=404, code="SUBREDDIT_NOEXIST")
        if resp.status_code != 200:
            raise self._fail(resp, sr=sr)
        return json_of(resp)

    @staticmethod
    def check_rules(sr: str, rules: dict, title: str, body: str, flair_id: str) -> None:
        if rules.get("is_flair_required") and not flair_id:
            raise NetworkError("permanent", f"r/{sr} requires a post flair: choose one (post option "
                                            "flair_id) and publish again", code="flair_required")
        lo, hi = rules.get("title_text_min_length"), rules.get("title_text_max_length")
        if isinstance(lo, int) and len(title) < lo:
            raise NetworkError("permanent", f"r/{sr} needs a title of at least {lo} characters",
                               code="title_too_short")
        if isinstance(hi, int) and hi and len(title) > hi:
            raise NetworkError("permanent", f"r/{sr} allows titles of at most {hi} characters",
                               code="title_too_long")
        if rules.get("body_restriction_policy") == "required" and not body:
            raise NetworkError("permanent", f"r/{sr} requires body text", code="body_required")

    # -- uploads --------------------------------------------------------- #
    def _upload(self, token: str, m: _media.Media) -> str:
        """Upload ``m`` to Reddit's media bucket; returns the URL to submit."""
        lease = self.http.request("POST", f"{API}/api/media/asset.json", headers=self._auth(token),
                                  data={"filepath": f"adpilot.{m.ext}", "mimetype": m.mime})
        if lease.status_code != 200:
            raise self._fail(lease, detail="media upload was refused")
        args = json_of(lease).get("args") or {}
        action = str(args.get("action") or "")
        fields = {str(f.get("name")): str(f.get("value") or "") for f in (args.get("fields") or [])
                  if isinstance(f, dict) and f.get("name")}
        if action.startswith("//"):
            action = "https:" + action
        if not action or not fields.get("key"):
            raise NetworkError("transient", "Reddit did not return a media upload slot")
        up = self.http.request("POST", action, upload=True, timeout=300, data=fields,
                               files={"file": (f"adpilot.{m.ext}", m.data, m.mime)})
        if up.status_code not in (200, 201, 204):
            raise NetworkError("permanent" if up.status_code in (400, 413) else "transient",
                               "Reddit's media storage refused the file" + (
                                   " (too large)" if b"EntityTooLarge" in (up.content or b"") else ""),
                               status=up.status_code)
        return f"{action.rstrip('/')}/{fields['key']}"

    def _poster(self, token: str, payload: PostPayload) -> str:
        url = str((payload.extra or {}).get("video_poster_url") or "")
        if url:
            img = _media.load(url, kind="image", max_bytes=20 * MB, display=self.display)
        else:
            img = _media.Media(data=plain_poster(), mime="image/png", kind="image")
        return self._upload(token, img)

    # -- posting --------------------------------------------------------- #
    def _subreddit(self, target: Target, payload: PostPayload) -> str:
        if not _PROFILE_RE.fullmatch(str(target.id)):
            raise NetworkError("permanent", "the Reddit connection has no profile; reconnect Reddit")
        sr = str((payload.extra or {}).get("subreddit") or "").strip()
        sr = re.sub(r"^/?r/", "", sr).strip("/")
        if not sr:
            return str(target.id)
        if not _SUBREDDIT_RE.fullmatch(sr):
            raise NetworkError("permanent", "that is not a valid subreddit name", code="BAD_SR_NAME")
        return sr

    def _publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        sr = self._subreddit(target, payload)
        x = payload.extra or {}
        title, body = split_caption(payload.caption, x.get("title"))
        if not title:
            raise NetworkError("permanent", "a Reddit post needs a title (the headline)", code="NO_TEXT")
        flair_id = str(x.get("flair_id") or "").strip()
        if flair_id and not _FLAIR_ID_RE.fullmatch(flair_id):
            raise NetworkError("permanent", "that Reddit flair id is not valid", code="INVALID_FLAIR")
        media = self.media_list(payload)
        videos = [m for m in media if m["type"] == "video"]
        images = [m for m in media if m["type"] == "image"]
        if len(media) > 1:
            raise NetworkError("permanent", "a Reddit post here takes one image or one video")
        self.check_rules(sr, self.requirements(token, sr), title, body, flair_id)
        data = {"api_type": "json", "sr": sr, "title": title, "nsfw": "false", "spoiler": "false",
                "sendreplies": "true", "resubmit": "true", "validate_on_submit": "true"}
        if flair_id:
            data["flair_id"] = flair_id
            if x.get("flair_text"):
                data["flair_text"] = _clip(x["flair_text"], 64)
        req = self.media_requirements()
        if videos:
            v = _media.load(videos[0]["url"], kind="video", max_bytes=min(req["video_max_bytes"], video_cap()),
                            display=self.display)
            data.update(kind="video", url=self._upload(token, v), video_poster_url=self._poster(token, payload))
        elif images:
            img = _media.load(images[0]["url"], kind="image", max_bytes=req["image_max_bytes"],
                              display=self.display)
            data.update(kind="image", url=self._upload(token, img))
        elif payload.link and str(payload.link).startswith(("https://", "http://")):
            data.update(kind="link", url=str(payload.link)[:2048])        # the fallback: a link post
        else:
            data["kind"] = "self"
        if body:
            data["text"] = body
        return self._submit(token, sr, data)

    def _submit(self, token: str, sr: str, data: dict) -> PublishResult:
        resp = self.http.request("POST", f"{API}/api/submit", headers=self._auth(token), data=data)
        if resp.status_code != 200:
            raise self._fail(resp, sr=sr)
        j = json_of(resp).get("json") or {}
        errors = [e for e in (j.get("errors") or []) if isinstance(e, (list, tuple)) and e]
        if errors:
            code = str(errors[0][0] or "")
            text = str(errors[0][1] if len(errors[0]) > 1 else "")
            kind, msg = _ERRORS.get(code, ("permanent", "Reddit refused the post" + (
                f" ({_clip(text, 160)})" if text else "")))
            wait = wait_from_message(text) if code == "RATELIMIT" else None
            raise NetworkError(kind, msg.replace("{sr}", sr), code=code or None,
                               retry_after=(wait or 600) if kind == "rate" else None)
        d = j.get("data") or {}
        name = str(d.get("name") or "")
        if name.startswith("t3_"):
            link = str(d.get("url") or "")
            return PublishResult(ok=True, remote_id=name,
                                 permalink=link if link.startswith("https://www.reddit.com/") else None,
                                 raw={"post": name, "subreddit": sr})
        # image / video: Reddit processes the media and reports the post over a websocket
        res = self.accepted_without_id(f"{data.get('kind', 'media')} post")
        res.raw.update({"state": "processing" if d.get("websocket_url") else "accepted", "subreddit": sr})
        return res


REDDIT = register(RedditConnector())
