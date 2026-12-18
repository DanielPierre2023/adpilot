"""Meta connectors on the NetworkConnector contract: Facebook Pages (``meta``) and
Instagram professional accounts (``instagram``), both reached through ONE Facebook
Login (the platform's Meta app) on graph.facebook.com at the pinned version
(``meta_graph.graph_base``).

Connect (``MetaConnector.connect``): the code is exchanged for a long-lived user
token; every Page the user granted becomes a ``meta`` connection holding that
Page's token (Page tokens derived from a long-lived user token do not expire), and
every Page's linked Instagram professional account becomes an ``instagram``
connection riding on the Page token. Granted scopes are checked against
:data:`REQUIRED_SCOPES` (``/me/permissions``); a connection missing a publishing
scope is stored as ``needs_reconnect`` with ``missing_scopes``. The app-scoped
Facebook user id is kept (``meta_user_id``) for the deauthorize / data-deletion
callbacks.

Facebook publishing (``MetaConnector.publish``):

* text / link post      POST /{page}/feed       message, link
* one photo             POST /{page}/photos     url, caption
* several photos        POST /{page}/photos     url, published=false (+temporary=true
                        when scheduled) per photo, then /{page}/feed with
                        attached_media[i]={"media_fbid": id}
* video                 POST /{page}/videos     file_url, description
* native scheduling     published=false + scheduled_publish_time, only when the time
                        is 10 minutes to 30 days ahead (Pages API rule); anything else
                        is refused here, so a past time is never sent.

Instagram publishing (``InstagramConnector.publish``, Content Publishing API):
check ``/{ig}/content_publishing_limit``, create the container(s) (``/{ig}/media``:
image_url | REELS video_url | STORIES | CAROUSEL with is_carousel_item children),
poll ``status_code`` until ``FINISHED``, then ``/{ig}/media_publish`` and read the
``permalink``. A container still ``IN_PROGRESS`` after the poll budget is returned
as ``error_kind="pending"`` with its id so the scheduler resumes polling it later
instead of creating a duplicate. Instagram accepts JPEG only: the publisher hands
over images as signed ``/m/jpeg/`` URLs.

Errors come back as ``PublishResult(ok=False, raw={"error_kind": ...})`` with the
kinds of ``publish/graph.py`` (auth, permission, rate, transient, permanent) plus
``pending``.
"""
from __future__ import annotations

import json
import time
from typing import Optional
from urllib.parse import urlencode

from ..meta_graph import dialog_base, graph_base
from . import graph
from .base import ConnectorError, NetworkConnector, NotSupported, PostPayload, PublishResult, Target, TokenSet, register

PAGE_PUBLISH_SCOPES = ("pages_show_list", "pages_manage_posts", "pages_read_engagement")
IG_PUBLISH_SCOPES = ("instagram_basic", "instagram_content_publish")
REQUIRED_SCOPES = PAGE_PUBLISH_SCOPES + IG_PUBLISH_SCOPES + ("business_management",)
# asked for at connect time so the first comment (publish/first_comment.py) can be
# posted; a connection without them still publishes (the comment is then skipped and
# the post's result says why), so they are not part of the publish check
COMMENT_SCOPES = ("pages_manage_engagement", "instagram_manage_comments")


# the comment-to-DM flows (publish/comment_dm.py): read the comments people leave on
# a post (pages_read_user_content; Instagram's instagram_manage_comments covers reading
# and replying) and answer each matching one privately (pages_messaging,
# instagram_manage_messages). Same rule as the comment scopes: requested only once the
# platform's Meta app holds them (META_DM_SCOPES=1).
DM_SCOPES = ("pages_read_user_content", "pages_messaging", "instagram_manage_messages")


def _flag(name: str) -> bool:
    import os

    return (os.environ.get(name) or "").strip().lower() in ("1", "true", "yes", "on")


def comment_scopes() -> tuple:
    """The comment permissions to put in the login request: only when the platform's
    Meta app has been granted them (META_COMMENT_SCOPES=1). Facebook's login dialog
    refuses the WHOLE sign-in with "Invalid Scopes" when an app asks for a permission
    it does not have, so they are never requested by default."""
    return COMMENT_SCOPES if _flag("META_COMMENT_SCOPES") else ()


def dm_scopes() -> tuple:
    """The messaging permissions for comment-to-DM flows: only with META_DM_SCOPES=1
    (they imply the comment scopes, which the flows need to reply in public)."""
    return (COMMENT_SCOPES + DM_SCOPES) if _flag("META_DM_SCOPES") else ()


def optional_scopes() -> tuple:
    """Every optional permission the platform app may ask for, deduplicated, in order."""
    out: list = []
    for s in comment_scopes() + dm_scopes():
        if s not in out:
            out.append(s)
    return tuple(out)
SCHEDULE_MIN_S = 10 * 60
SCHEDULE_MAX_S = 30 * 24 * 3600
POLL_INTERVAL_S = 3.0
DEFAULT_POLL_BUDGET_S = 30.0


def _fail(error: str, kind: str = "permanent", **raw) -> PublishResult:
    return PublishResult(ok=False, error=str(error)[:300], raw={"error_kind": kind, **raw})


def _first_comment(object_id: str, token: str, payload: "PostPayload") -> Optional[dict]:
    """Post the first comment (``payload.extra["first_comment"]``) under a post that is
    live. Never fails the publish: the result says whether it went up, and a missing
    permission is named so the UI can ask for a reconnect."""
    msg = (payload.extra or {}).get("first_comment")
    if not msg or not isinstance(msg, str):
        return None
    try:
        res = graph.post(f"{graph.check_path(str(object_id))}/comments", token, message=msg[:2000])
        return {"ok": True, "id": res.get("id"), "text": msg[:2000]}
    except graph.GraphError as e:
        return {"ok": False, "error": str(e)[:200], "text": msg[:2000],
                "needs_scope": e.code in (10, 200) or "permission" in str(e).lower()}
    except Exception as e:                            # network: the post is live, the comment is not
        return {"ok": False, "error": type(e).__name__, "text": msg[:2000]}


def _graph_fail(e: graph.GraphError, **raw) -> PublishResult:
    return _fail(str(e), e.kind, code=e.code, subcode=e.subcode, **raw)


def _items(payload: PostPayload) -> list[dict]:
    """The payload's media as [{"type", "url", "alt"}] (single or carousel)."""
    out = []
    for m in payload.media_urls or []:
        if isinstance(m, str):
            out.append({"type": "image", "url": m, "alt": ""})
        elif isinstance(m, dict) and m.get("url"):
            out.append({"type": m.get("type") or "image", "url": m["url"], "alt": m.get("alt") or ""})
    if not out:
        alt = (payload.extra or {}).get("alt") or ""
        if payload.video_url:
            out.append({"type": "video", "url": payload.video_url, "alt": ""})
        elif payload.image_url:
            out.append({"type": "image", "url": payload.image_url, "alt": alt})
    return [m for m in out if str(m["url"]).startswith("https://") or str(m["url"]).startswith("http://")]


class MetaConnector(NetworkConnector):
    name = "meta"
    display = "Facebook"
    short_label = "FB"
    glyph = "f"
    brand_color = "#1877F2"
    scopes = REQUIRED_SCOPES
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": False,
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
        from .specs import spec

        return spec("meta")

    # -- OAuth ----------------------------------------------------------- #
    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        cfg = self._config()
        if not cfg.get("app_id"):
            raise ConnectorError("Meta App ID is not configured")
        q = {"client_id": cfg["app_id"], "redirect_uri": redirect_uri, "state": state,
             "scope": ",".join(REQUIRED_SCOPES + optional_scopes()), "response_type": "code"}
        import os

        cfg_id = (os.environ.get("META_LOGIN_CONFIG_ID") or "").strip()
        if cfg_id.isdigit():            # Facebook Login for Business configuration
            q["config_id"] = cfg_id
            q.pop("scope")
        return f"{dialog_base()}/dialog/oauth?{urlencode(q)}"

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
        expires_at = None
        try:                                   # short-lived -> long-lived (about 60 days)
            ll = oauth._get_json(f"{graph_base()}/oauth/access_token", {
                "grant_type": "fb_exchange_token", "client_id": cfg["app_id"],
                "client_secret": cfg["app_secret"], "fb_exchange_token": user_token,
            })
            user_token = ll.get("access_token") or user_token
            if ll.get("expires_in"):
                expires_at = time.time() + float(ll["expires_in"])
        except Exception:
            pass
        return TokenSet(access_token=user_token, expires_at=expires_at, scopes=self.scopes)

    def list_targets(self, token: TokenSet) -> list[Target]:
        from . import oauth

        out: list[Target] = []
        url = f"{graph_base()}/me/accounts"
        params: dict = {"access_token": token.access_token, "limit": 100,
                        "fields": "id,name,access_token,instagram_business_account{id,username}"}
        for _ in range(10):                    # follow paging (100 Pages per page)
            pages = oauth._get_json(url, params)
            for p in pages.get("data") or []:
                if p.get("id") and p.get("access_token"):
                    iga = p.get("instagram_business_account") or {}
                    out.append(Target(id=str(p["id"]), name=p.get("name") or "", kind="page",
                                      token=p["access_token"],
                                      extra={"instagram_id": iga.get("id"),
                                             "instagram_username": iga.get("username")}))
            nxt = ((pages.get("paging") or {}).get("next") or "")
            if not nxt.startswith(graph_base().split("/v")[0] + "/"):
                break
            url, params = nxt, {}
        return out

    def granted_scopes(self, token: TokenSet) -> Optional[list[str]]:
        """Scopes the user granted (``/me/permissions``), or None if unknown."""
        from . import oauth

        try:
            res = oauth._get_json(f"{graph_base()}/me/permissions", {"access_token": token.access_token})
        except Exception:
            return None
        if "data" not in res:
            return None
        return sorted({str(p.get("permission")) for p in res.get("data") or []
                       if p.get("status") == "granted" and p.get("permission")})

    def _user_id(self, token: TokenSet) -> Optional[str]:
        from . import oauth

        try:
            me = oauth._get_json(f"{graph_base()}/me", {"access_token": token.access_token, "fields": "id"})
        except Exception:
            return None
        return str(me["id"]) if me.get("id") else None

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        """Store EVERY granted Page and its linked Instagram account."""
        from . import connections

        targets = self.list_targets(token)
        if not targets:
            raise ConnectorError("no Facebook Pages found for this account")
        granted = self.granted_scopes(token)
        uid = self._user_id(token)

        def missing(need) -> list[str]:
            return [] if granted is None else [s for s in need if s not in granted]

        page_missing, ig_missing = missing(PAGE_PUBLISH_SCOPES), missing(IG_PUBLISH_SCOPES)
        common = {"meta_user_id": uid, "scopes": granted or list(self.scopes),
                  "user_token_expires_at": token.expires_at, "checked_at": connections._now_iso()}
        out: dict = {"pages": len(targets), "connected": []}
        for page in targets:
            pc = connections.save_connection({
                "platform": "meta", "token": page.token, "target": page.id, "name": page.name,
                "kind": "page", "missing_scopes": page_missing,
                "status": "needs_reconnect" if page_missing else "connected",
                "status_reason": ("grant: " + ", ".join(page_missing)) if page_missing else "",
                **common}, account_id)
            out.setdefault("facebook", {"page_id": page.id, "name": page.name})
            out["connected"].append(connections.public(pc))
            iga = page.extra.get("instagram_id")
            if iga:
                ic = connections.save_connection({
                    "platform": "instagram", "token": page.token, "target": str(iga),
                    "name": page.extra.get("instagram_username") or page.name,
                    "username": page.extra.get("instagram_username"), "kind": "ig_business",
                    "parent": pc.get("id"), "missing_scopes": ig_missing,
                    "status": "needs_reconnect" if ig_missing else "connected",
                    "status_reason": ("grant: " + ", ".join(ig_missing)) if ig_missing else "",
                    **common}, account_id)
                out.setdefault("instagram", {"ig_id": str(iga)})
                out["connected"].append(connections.public(ic))
        return out

    # -- token health ---------------------------------------------------- #
    def inspect(self, token: str) -> dict:
        """``debug_token`` for a stored token: {valid, expires_at, data_access_expires_at,
        scopes}. Uses the app access token; raises GraphError."""
        cfg = self._config()
        if not (cfg.get("app_id") and cfg.get("app_secret")):
            raise ConnectorError("Meta app is not configured")
        res = graph.request("GET", "debug_token", params={
            "input_token": token, "access_token": f"{cfg['app_id']}|{cfg['app_secret']}"})
        d = res.get("data") or {}
        return {"valid": bool(d.get("is_valid")),
                "expires_at": d.get("expires_at") or None,
                "data_access_expires_at": d.get("data_access_expires_at") or None,
                "scopes": list(d.get("scopes") or [])}

    # -- posting --------------------------------------------------------- #
    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        if not token or not target.id:
            return _fail("no token/page", "auth", needs_connect=True)
        sched: dict = {}
        if payload.scheduled_unix is not None:
            now = time.time()
            if not (now + SCHEDULE_MIN_S <= payload.scheduled_unix <= now + SCHEDULE_MAX_S):
                return _fail("Facebook can only schedule posts 10 minutes to 30 days ahead")
            sched = {"published": "false", "scheduled_publish_time": int(payload.scheduled_unix)}
        items = _items(payload)
        page = graph.check_path(target.id)
        card_raw: Optional[dict] = None
        try:
            videos = [m for m in items if m["type"] == "video"]
            if videos:
                if len(items) > 1:
                    return _fail("Facebook posts take one video, or several photos")
                res = graph.post(f"{page}/videos", token, file_url=videos[0]["url"],
                                 description=payload.caption or None, **sched)
                rid = res.get("id")
            elif len(items) > 1:
                ids = []
                for m in items:
                    ph = graph.post(f"{page}/photos", token, url=m["url"], published="false",
                                    temporary="true" if sched else None, alt_text_custom=m["alt"] or None)
                    if not ph.get("id"):
                        return _fail("Facebook did not accept a photo", "transient")
                    ids.append(ph["id"])
                att = {f"attached_media[{i}]": json.dumps({"media_fbid": x}) for i, x in enumerate(ids)}
                res = graph.post(f"{page}/feed", token, message=payload.caption or None,
                                 link=payload.link or None, **att, **sched)
                rid = res.get("id")
            elif items and payload.format == "link" and payload.link and items[0]["type"] == "image":
                res, card_raw = self._link_post(page, token, payload, items[0], sched)
                rid = res.get("post_id") or res.get("id")
            elif items:
                res = graph.post(f"{page}/photos", token, url=items[0]["url"],
                                 caption=payload.caption or None, alt_text_custom=items[0]["alt"] or None,
                                 **sched)
                rid = res.get("post_id") or res.get("id")
            else:
                res = graph.post(f"{page}/feed", token, message=payload.caption or None,
                                 link=payload.link or None, **sched)
                rid = res.get("id")
        except graph.GraphError as e:
            return _graph_fail(e)
        if not rid:
            return _fail("Facebook did not return a post id", "transient", response=res)
        permalink = f"https://www.facebook.com/{rid}"
        if not sched:
            try:
                pl = graph.get(graph.check_path(str(rid)), token, fields="permalink_url").get("permalink_url")
                if pl:
                    permalink = pl if pl.startswith("https://") else "https://www.facebook.com" + pl
            except Exception:
                pass
        raw: dict = {"response": res}
        if card_raw:
            raw["link_card"] = card_raw
        if not sched:
            fc = _first_comment(str(rid), token, payload)
            if fc:
                raw["first_comment"] = fc
        return PublishResult(ok=True, remote_id=str(rid), permalink=permalink, scheduled=bool(sched), raw=raw)

    @staticmethod
    def _link_post(page: str, token: str, payload: PostPayload, item: dict, sched: dict) -> tuple[dict, dict]:
        """``POST /{page}/feed`` as a LINK POST: the message, the link, the creative as
        the card picture with the headline and description (the custom card) and the
        button (``call_to_action``).

        Facebook, not the pre-check, decides: the custom card is ALWAYS tried first,
        after the ownership question (``link_card.ask_ownership`` with a re-scrape on a
        "no", which is also the pre-scrape the reference requires before a new link is
        posted). A refused part never loses the post. A refused button goes without the
        button. A refused custom card (the Page does not own the domain) goes on as the
        card's ``fallback`` says: ``"photo"`` (the studio's automatic choice) publishes the
        creative as a photo post with the link in the caption (``photo_caption``);
        ``"card"`` (a link post asked for explicitly) publishes the plain link card with
        the website's own preview picture, and the button. The result's ``link_card``
        says what really went out: ``format``, ``custom_picture``, ``verified``,
        ``button`` and Facebook's own words in ``refused``/``note``."""
        from . import link_card as _lc

        card = (payload.extra or {}).get("link_card") or {}
        owned, why = _lc.ask_ownership(payload.link, token, rescrape=True)
        # the card picture: the creative's 1.91:1 rendition (Facebook shows the card picture
        # at that ratio and would crop a feed picture); the photo fallback keeps the creative
        wide = card.get("picture") if isinstance(card.get("picture"), str) and card["picture"].startswith("https://") else None
        custom = {"picture": wide or item["url"], "name": card.get("name") or None,
                  "description": card.get("description") or None}
        cta = card.get("cta_type") or _lc.DEFAULT_TYPE
        button = {"call_to_action": json.dumps({"type": cta, "value": {"link": payload.link}})} if cta in _lc.TYPES else {}
        fallback = "photo" if card.get("fallback") == "photo" else "card"
        info: dict = {"format": "link", "custom_picture": True, "verified": owned, "button": cta if button else None,
                      "card_picture": "wide" if wide else "creative"}
        if why:
            info["reason"] = why
        base = {"message": payload.caption or None, "link": payload.link, **sched}
        for attempt in range(3):
            try:
                return graph.post(f"{page}/feed", token, **base, **custom, **button), info
            except graph.GraphError as e:
                if e.kind in ("auth", "rate", "transient") or not (custom or button):
                    raise
                msg = str(e).lower()
                # a verified Page's custom card is known to be accepted: its button goes first;
                # otherwise the custom card goes first unless the error names the button
                if button and ("call_to_action" in msg or owned is True or not custom):
                    button = {}                      # the button was refused: the post still goes out
                    info.update(button=None, note=f"Facebook refused the button: {str(e)[:160]}")
                elif custom:
                    custom = {}                      # the custom card was refused (ownership)
                    info.update(custom_picture=False, refused=str(e)[:200],
                                note=f"Facebook refused the creative on the card: {str(e)[:160]}")
                    if fallback == "photo":          # the creative matters more than the card: photo post
                        info["format"] = "post"
                        res = graph.post(f"{page}/photos", token, url=item["url"],
                                         caption=card.get("photo_caption") or payload.caption or None,
                                         alt_text_custom=item.get("alt") or None, **sched)
                        return res, info
                else:
                    raise
        raise graph.GraphError("Facebook refused the link post", status=400)

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        try:
            res = graph.delete(graph.check_path(str(remote_id)), token)
        except graph.GraphError as e:
            if e.code == 100 and e.subcode in (33, 1705):   # already gone
                return True
            raise
        if res.get("success") is False:
            raise ConnectorError("Facebook did not confirm the deletion")
        return True


class InstagramConnector(NetworkConnector):
    """Instagram professional accounts through the Page token (Facebook Login)."""
    name = "instagram"
    display = "Instagram"
    short_label = "IG"
    glyph = "◎"
    brand_color = "#C13584"
    scopes = REQUIRED_SCOPES
    supports = {"organic_image": True, "organic_video": True, "carousel": True, "story": True,
                "reel": True, "paid": False}
    uses_pkce = False

    def __init__(self, meta: MetaConnector):
        self._meta = meta
        self.sleep = time.sleep           # tests replace it

    def is_configured(self) -> bool:
        return self._meta.is_configured()

    def media_requirements(self) -> dict:
        from .specs import spec

        return spec("instagram")

    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        return self._meta.auth_url(state, redirect_uri, code_challenge)

    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        return self._meta.exchange_code(code, redirect_uri, code_verifier)

    def list_targets(self, token: TokenSet) -> list[Target]:
        return [Target(id=str(t.extra["instagram_id"]), name=t.extra.get("instagram_username") or t.name,
                       kind="ig_business", token=t.token)
                for t in self._meta.list_targets(token) if t.extra.get("instagram_id")]

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        return self._meta.connect(account_id, token)

    # -- posting --------------------------------------------------------- #
    def _status(self, cid: str, token: str) -> str:
        return str(graph.get(graph.check_path(cid), token, fields="status_code").get("status_code") or "")

    def _wait(self, cids: list[str], token: str, budget: float) -> str:
        """FINISHED when every container is, else the first terminal/pending status."""
        polls = 1 + max(0, int(budget // POLL_INTERVAL_S))
        for i in range(polls):
            states = [self._status(c, token) for c in cids]
            bad = [s for s in states if s in ("ERROR", "EXPIRED")]
            if bad:
                return bad[0]
            if all(s in ("FINISHED", "PUBLISHED") for s in states):
                return "PUBLISHED" if states and all(s == "PUBLISHED" for s in states) else "FINISHED"
            if i + 1 < polls:
                self.sleep(POLL_INTERVAL_S)
        return "IN_PROGRESS"

    def publishing_limit(self, ig: str, token: str) -> Optional[dict]:
        try:
            d = (graph.get(f"{ig}/content_publishing_limit", token, fields="quota_usage,config")
                 .get("data") or [{}])[0]
        except graph.GraphError:
            return None
        total = (d.get("config") or {}).get("quota_total")
        return {"used": d.get("quota_usage"), "total": total}

    def _container(self, ig: str, token: str, m: dict, *, media_type: Optional[str] = None,
                   caption: Optional[str] = None, carousel_item: bool = False, extra: Optional[dict] = None) -> str:
        data: dict = {"caption": caption or None}
        if m["type"] == "video":
            data["video_url"] = m["url"]
            data["media_type"] = media_type or ("VIDEO" if carousel_item else "REELS")
        else:
            data["image_url"] = m["url"]
            if media_type:
                data["media_type"] = media_type
            if m.get("alt") and media_type != "STORIES":
                data["alt_text"] = m["alt"][:1000]
        if carousel_item:
            data["is_carousel_item"] = "true"
            data.pop("caption", None)
        data.update(extra or {})
        res = graph.post(f"{ig}/media", token, **data)
        if not res.get("id"):
            raise graph.GraphError("Instagram did not return a container id", status=500)
        return str(res["id"])

    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        if not token or not target.id:
            return _fail("no token/account", "auth", needs_connect=True)
        if payload.scheduled_unix is not None:
            return _fail("Instagram has no native scheduling; AdPilot publishes at the time")
        ig = graph.check_path(target.id)
        ex = payload.extra or {}
        budget = float(ex.get("poll_budget_s") or DEFAULT_POLL_BUDGET_S)
        fmt = (payload.format or "post").lower()
        items = _items(payload)
        creation = ex.get("ig_container")
        children = list(ex.get("ig_children") or [])
        try:
            if not creation:
                if not items:
                    return _fail("Instagram posts need an image or video")
                lim = self.publishing_limit(ig, token)
                if lim and lim.get("total") and (lim.get("used") or 0) >= lim["total"]:
                    return _fail("Instagram's 24-hour publishing limit is reached for this account", "rate",
                                 retry_after=3600)
                if fmt == "story":
                    creation = self._container(ig, token, items[0], media_type="STORIES")
                elif fmt == "carousel" or len(items) > 1:
                    if not children:
                        children = [self._container(ig, token, m, carousel_item=True) for m in items]
                    st = self._wait(children, token, budget / 2)
                    if st == "IN_PROGRESS":
                        return _fail("Instagram is still processing the media", "pending", ig_children=children)
                    if st in ("ERROR", "EXPIRED"):
                        return _fail(f"Instagram could not process a carousel item ({st.lower()})",
                                     "transient" if st == "EXPIRED" else "permanent")
                    creation = str(graph.post(f"{ig}/media", token, media_type="CAROUSEL",
                                              children=",".join(children),
                                              caption=payload.caption or None).get("id") or "")
                    if not creation:
                        return _fail("Instagram did not return a carousel container", "transient")
                elif items[0]["type"] == "video" or fmt == "reel":
                    extra = {"share_to_feed": "true"}
                    if ex.get("cover_url"):
                        extra["cover_url"] = ex["cover_url"]
                    creation = self._container(ig, token, items[0], media_type="REELS",
                                               caption=payload.caption, extra=extra)
                else:
                    creation = self._container(ig, token, items[0], caption=payload.caption)
            st = self._wait([creation], token, budget)
            if st == "IN_PROGRESS":
                return _fail("Instagram is still processing the media", "pending", ig_container=creation)
            if st == "EXPIRED":
                return _fail("the Instagram container expired before publishing", "transient")
            if st == "ERROR":
                return _fail("Instagram could not process this media (check format, size and length)")
            if st == "PUBLISHED":                 # an earlier attempt published it
                return PublishResult(ok=True, remote_id=None, raw={"container": creation, "already": True})
            res = graph.post(f"{ig}/media_publish", token, creation_id=creation)
            mid = res.get("id")
            if not mid:
                return _fail("Instagram did not return a media id", "transient", ig_container=creation)
        except graph.GraphError as e:
            # keep any container already made: a retry polls it (PUBLISHED = it went out)
            # instead of creating a second one, so a lost media_publish reply never
            # turns into a duplicate post
            keep: dict = {}
            if creation:
                keep["ig_container"] = creation
            elif children:
                keep["ig_children"] = children
            return _graph_fail(e, **keep)
        permalink = None
        try:
            permalink = graph.get(graph.check_path(str(mid)), token, fields="permalink").get("permalink")
        except Exception:
            pass
        raw = {"container": creation}
        fc = _first_comment(str(mid), token, payload)
        if fc:
            raw["first_comment"] = fc
        return PublishResult(ok=True, remote_id=str(mid), permalink=permalink, raw=raw)

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        raise NotSupported("Instagram does not allow deleting posts through its API; delete it in the app")


META = register(MetaConnector())
INSTAGRAM = register(InstagramConnector(META))
