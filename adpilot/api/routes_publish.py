"""Publishing routes: post now / schedule, the content calendar, destinations
(connected Pages and Instagram accounts), the cron runner, and Meta's app-review
callbacks.

| Route | Who | What |
| --- | --- | --- |
| ``POST /publish`` | campaigns.manage | Validate, queue one post per destination, send "now" posts at once |
| ``POST /publish/preview`` | campaigns.manage | Same validation, nothing queued: per-destination issues + payload |
| ``GET /publish/posts`` | viewer | Calendar: ``?brand=&status=&start=&end=`` |
| ``GET /publish/posts/{id}`` | viewer | One post |
| ``PATCH /publish/posts/{id}`` | campaigns.manage | Edit caption / reschedule (drag in the calendar) |
| ``DELETE /publish/posts/{id}`` | campaigns.manage | Cancel (claims a queued post first); deletes the remote post where the network allows, keeps a Facebook-scheduled one Facebook would not delete |
| ``POST /publish/posts/{id}/retry`` | campaigns.manage | Re-queue a failed post and send it |
| ``GET /publish/destinations`` | viewer | Connections usable for ``?brand=``, last-used first |
| ``GET /publish/specs`` | viewer | Caption / media limits per network |
| ``GET /publish/status`` | viewer | Scheduler, media origin and Meta app readiness, publishes left |
| ``GET /publish/connections`` | viewer | Every connected account with health |
| ``PUT /publish/connections/{cid}`` | owner | Map an account to brands |
| ``DELETE /publish/connections/{cid}`` | owner | Disconnect one account |
| ``POST /publish/connections/{cid}/check`` | owner | Re-check the token now |
| ``GET /publish/connections/{cid}/link-ownership`` | owner | Why Facebook refuses your creative on the link card |
| ``POST /publish/run-due`` | cron secret | The scheduler runner (public path, fails closed) |
| ``POST /meta/deauthorize`` | Meta signed_request | Forget tokens of a user who removed the app |
| ``POST /meta/data-deletion`` | Meta signed_request | Delete that user's connections; returns a status URL + code |
| ``GET /meta/data-deletion/status`` | public | Deletion status page for a confirmation code |
| ``GET /privacy``, ``GET /terms`` | public | Legal pages Meta App Review links to |

Every publish consumes the plan's publish meter (``entitlements``) when it goes
out, whoever's keys made the media (R5). Media must be the account's own
(``gallery.can_access``) or an https URL; own media reaches the network only as a
signed, expiring URL.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path
from typing import Annotated, Literal, Optional

from fastapi import Body, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field, model_validator

from ..publish import connections as _conn
from ..publish import scheduler as _sched
from ..publish import specs as _specs
from .. import untrusted as _untrusted
from ..shield import ai_label as _ai_label
from ..publish.media import MediaError, MediaRef, authorize, inspect, parse
from .deps import (current_account_id, current_user, new_router, optional_user, register_public_path,
                   require_perm, require_role)

_log = logging.getLogger("adpilot.publish.routes")
router = new_router(tags=["publish"])
for _p in ("/publish/run-due", "/meta/deauthorize", "/meta/data-deletion", "/meta/data-deletion/status"):
    register_public_path(_p)

PREFS = "publish_prefs"
DELETIONS = "meta_deletions"
SYNC_BUDGET_S = 25.0
SYNC_POLL_S = 15.0
RUN_BUDGET_S = 25.0
_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
_HERE = Path(__file__).parent


# --------------------------------------------------------------------------- #
# Request models
# --------------------------------------------------------------------------- #
class MediaIn(BaseModel):
    type: Optional[Literal["image", "video"]] = None
    url: str = Field(max_length=2048)
    alt: str = Field("", max_length=1000)

    @model_validator(mode="before")
    @classmethod
    def _from_str(cls, v):
        return {"url": v} if isinstance(v, str) else v


class PublishIn(BaseModel):
    brand: str = Field(max_length=120)
    caption: str = Field("", max_length=70000)
    captions: dict[str, Annotated[str, Field(max_length=70000)]] = Field(
        default_factory=dict, max_length=60)                    # per connection id or network
    link: Optional[str] = Field(None, max_length=2048)
    image: Optional[str] = Field(None, max_length=2048)         # legacy single image
    video: Optional[str] = Field(None, max_length=2048)
    media: list[MediaIn] = Field(default_factory=list, max_length=35)
    # "short" (YouTube Shorts) is stored as "reel", "video" as "post"; "link" is the
    # Facebook link post (one picture + the link card and button under it)
    format: Literal["post", "link", "carousel", "reel", "story", "short", "video"] = "post"
    options: dict = Field(default_factory=dict)                 # flat network settings (TikTok privacy ...)
    cta: Optional[str] = Field(None, max_length=80)             # the ad's button label (first comment, button)
    objective: Optional[str] = Field(None, max_length=40)       # the campaign objective (first comment, button)
    headline: Optional[str] = Field(None, max_length=200)       # the link card's title (else the caption's first line)
    description: Optional[str] = Field(None, max_length=400)    # the link card's text under the title
    concept_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]{1,64}$")  # the creative's concept
    platform: Optional[str] = Field(None, max_length=32)        # legacy: primary connection
    destinations: list[str] = Field(default_factory=list, max_length=50)
    scheduled_for: Optional[str] = Field(None, max_length=64)
    timezone: Optional[str] = Field(None, max_length=64)
    idempotency_key: Optional[str] = Field(None, max_length=80)
    dry_run: bool = False
    sync: bool = True


class VariantIn(BaseModel):
    platform: str = Field("", max_length=32)                    # the variant's network ("" = any)
    caption: str = Field("", max_length=70000)
    link: Optional[str] = Field(None, max_length=2048)
    cta: Optional[str] = Field(None, max_length=80)
    objective: Optional[str] = Field(None, max_length=40)
    headline: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = Field(None, max_length=400)
    concept_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    media: list[MediaIn] = Field(default_factory=list, max_length=35)
    format: Literal["post", "link", "carousel", "reel", "story", "short", "video"] = "post"


class PublishAllIn(BaseModel):
    """One click: every variant to every connected destination of its own network,
    at the next free, spaced slots (``publish/slots.py``)."""
    brand: str = Field(max_length=120)
    variants: list[VariantIn] = Field(min_length=1, max_length=60)
    destinations: list[str] = Field(default_factory=list, max_length=50)   # optional narrowing
    timezone: Optional[str] = Field(None, max_length=64)
    # "spaced": the next free slots in the general window; "best": inside each network's
    # best engagement window on the audience's clock (publish/best_times.py)
    timing: Literal["spaced", "best"] = "spaced"
    idempotency_key: Optional[str] = Field(None, max_length=80)


class PostPatch(BaseModel):
    caption: Optional[str] = Field(None, max_length=70000)
    scheduled_for: Optional[str] = Field(None, max_length=64)
    timezone: Optional[str] = Field(None, max_length=64)


class ConnectionPatch(BaseModel):
    brands: Optional[list[str]] = Field(None, max_length=200)
    primary: Optional[bool] = None


class ScorecardManualIn(BaseModel):
    """Figures typed by hand for a destination the network does not report (or reports
    without a permission the connection lacks). Empty = clear the manual figures."""
    brand: str = Field(..., min_length=1, max_length=64)
    connection_id: str = Field(..., min_length=1, max_length=128)
    followers: Optional[int] = Field(None, ge=0, le=2_000_000_000)
    posts_28d: Optional[int] = Field(None, ge=0, le=100_000)
    interactions_per_post: Optional[float] = Field(None, ge=0, le=1e9)
    denominator_per_post: Optional[float] = Field(None, ge=0, le=1e12)


class DmFlowIn(BaseModel):
    """A comment-to-DM flow (``publish/comment_dm.py``). Empty copy fields take the
    default copy in the brand's language."""
    brand: str = Field(..., min_length=1, max_length=64)
    connection_id: str = Field(..., min_length=1, max_length=128)
    post_id: Optional[str] = Field(None, max_length=128)
    name: Optional[str] = Field(None, max_length=120)              # the flow's title
    offer_name: Optional[str] = Field(None, max_length=60)         # what the person receives ("the Mouflon guide")
    keywords: Optional[list[str] | str] = Field(None)
    offer: Optional[str] = Field(None, max_length=16)
    url: Optional[str] = Field(None, max_length=2048)
    code: Optional[str] = Field(None, max_length=60)
    link_mode: Optional[str] = Field(None, max_length=8)
    public_reply: Optional[bool] = None
    replies: Optional[list[str]] = Field(None, max_length=12)
    dm_message: Optional[str] = Field(None, max_length=4000)
    dm_button: Optional[str] = Field(None, max_length=80)
    enabled: Optional[bool] = None
    samples: Optional[list[str]] = Field(None, max_length=50)      # preview: comments to test the keywords on


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _bad(status: int, detail: str, code: str = "", **extra) -> HTTPException:
    body = {"detail": detail, "code": code, **extra} if (code or extra) else detail
    return HTTPException(status, body, headers={"X-AdPilot-Code": code} if code else None)


def _check_link(link: Optional[str]) -> Optional[str]:
    if not link:
        return None
    from urllib.parse import urlparse

    u = urlparse(link.strip())
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        raise _bad(400, "link must be an http(s) URL", "bad_link")
    return link.strip()


def _with_link(caption: str, link: Optional[str], brand, net: str, media: list, fmt: str = "post") -> str:
    """A post with media gets the website link in its caption behind a short call to
    action in the brand's language (media posts show no link card); the variant's link,
    else the brand's landing page. Text posts and link posts keep the link as a link
    card (the card under the picture carries it, with the button)."""
    from ..publish import link_line as _ll

    if not media or fmt == "link":
        return caption
    lnk = _ll.link_for(link, brand)
    if not lnk:
        return caption
    return _ll.apply(caption, lnk, _ll.language_of(brand), caption_max=_specs.spec(net).get("caption_max"))


def _brands(aid: str) -> dict:
    from ..config import load_brands

    return load_brands(account_id=aid)


def _pref_rid(brand: str) -> str:
    return ("b." + re.sub(r"[^A-Za-z0-9_.:-]", "_", brand or ""))[:128]


def _get_prefs(brand: str, aid: str) -> dict:
    from ..store import get_store

    try:
        return get_store().get_record(PREFS, _pref_rid(brand), aid) or {}
    except Exception:
        return {}


def _save_prefs(brand: str, aid: str, destinations: list[str], tz: Optional[str]) -> None:
    from ..store import get_store

    try:
        prev = _get_prefs(brand, aid)
        get_store().put_record(PREFS, _pref_rid(brand), {
            "destinations": destinations[:50], "timezone": tz or prev.get("timezone")}, aid)
    except Exception as e:
        _log.warning("could not save publish prefs: %s", type(e).__name__)


def _brand_timezone(brand: str, aid: str) -> Optional[str]:
    """The brand's saved posting zone (the one last chosen in the publish sheet), if
    it is a valid zone."""
    try:
        return _sched.check_timezone(_get_prefs(brand, aid).get("timezone"))
    except _sched.ScheduleError:
        return None


def _media(req: PublishIn, aid: str) -> list[MediaRef]:
    raw: list = [m.model_dump() for m in req.media]
    if req.image:
        raw.append({"url": req.image, "type": "image"})
    if req.video:
        raw.append({"url": req.video, "type": "video"})
    if len(raw) > 35:
        raise _bad(400, "a post takes at most 35 media items", "bad_media")
    out = []
    for m in raw:
        try:
            ref = parse(m)
            authorize(ref, aid)
        except MediaError as e:
            raise _bad(400, str(e), "bad_media")
        out.append(inspect(ref))
    return out


def _resolve_destinations(req: PublishIn, aid: str) -> list[dict]:
    if req.destinations:
        out = []
        for cid in dict.fromkeys(req.destinations):
            c = _conn.get_by_id(cid, aid)
            if not c:
                raise _bad(404, f"unknown destination {cid!r}", "unknown_destination")
            brands = c.get("brands") or []
            if brands and req.brand not in brands:
                raise _bad(400, f"{c.get('name') or cid} is not mapped to this brand", "destination_brand")
            out.append(c)
        return out
    if req.platform:
        plat = _conn._norm(req.platform)
        if plat == "facebook":
            plat = "meta"
        from ..publish import base as _net_base

        if plat not in _conn.PLATFORMS and _net_base.get(plat) is None:
            raise _bad(400, f"unknown platform '{req.platform}'", "unknown_platform")
        c = _conn.get_connection(plat, aid)
        if not c or not c.get("token"):
            raise _bad(409, f"connect {plat} before publishing to it", "needs_connect", platform=plat)
        return [c]
    last = [c for c in (_conn.get_by_id(x, aid) for x in _get_prefs(req.brand, aid).get("destinations") or [])
            if c]
    if not last:
        raise _bad(400, "choose at least one destination", "no_destination")
    return last


_FORMAT_ALIASES = {"short": "reel", "video": "post"}


def _with_comment(options: dict, first_comment: Optional[str], link_card: Optional[dict] = None) -> dict:
    """The post's options with its first comment and, for a Facebook link post, the
    link card (both reach the connector as ``PostPayload.extra``)."""
    out = dict(options or {})
    if first_comment:
        out["first_comment"] = first_comment
    if link_card and link_card.get("format") == "link":
        out["link_card"] = {k: link_card.get(k) for k in ("name", "description", "cta_type", "domain",
                                                          "fallback", "photo_caption", "picture", "picture_size")
                            if link_card.get(k) is not None}
    return out


def _options(req: PublishIn) -> dict:
    from ..publish.publishers import clean_options

    try:
        return clean_options(req.options)
    except ValueError as e:
        raise _bad(400, str(e), "bad_options")


_COMMENT_NETWORKS = ("meta", "facebook", "instagram")
_LINK_CARD_NETWORKS = ("meta", "facebook")


def _link_card(req_fmt: str, c: dict, link: Optional[str], brand, net: str, media: list, *, caption: str,
               headline: Optional[str], description: Optional[str], cta: Optional[str],
               objective: Optional[str], aid: Optional[str] = None,
               concept_id: Optional[str] = None) -> tuple[str, Optional[dict]]:
    """The format a Facebook destination really gets and its link card.

    One picture with a usable link is published as a LINK POST (the card with domain,
    headline, description and a button under the picture): the connector always tries
    the creative as the card picture, and Facebook decides. The pre-check
    (``can_customize_cached``) only tells the studio what to expect. When Facebook
    refuses the creative on the card (the Page does not own the domain) the card's
    ``fallback`` applies: a "post" asked for (the automatic choice) falls back to a photo
    post (the picture at full size, the link in the caption, ``photo_caption``, and the
    first comment); a format "link" asked for explicitly keeps the card with the
    website's own preview picture. Other networks: unchanged."""
    from ..publish import link_card as _lc
    from ..publish import link_line as _ll

    fmt = _specs.resolve_format(net, req_fmt, media)
    if (net or "").lower() not in _LINK_CARD_NETWORKS or len(media) != 1 or media[0].type != "image":
        return fmt, None
    lnk = _ll.link_for(link, brand)
    card = _lc.build(lnk, brand, caption=caption, headline=headline, description=description, cta=cta,
                     objective=objective)
    if not card:
        return fmt, None
    verified, why = None, "no Page token"
    if c.get("token") and c.get("target"):
        verified, why = _lc.can_customize_cached(card["link"], c["token"], str(c.get("target")))
    card["verified"] = verified
    card["reason"] = why or None
    card["format"] = "link"
    card["fallback"] = "card" if req_fmt == "link" else "photo"
    card.update(_card_picture(media[0], aid, concept_id))
    if card["fallback"] == "photo":           # the caption the photo post would carry (with the link line)
        card["photo_caption"] = _ai_label.apply(_with_link(caption, link, brand, net, media, "post"), brand)
    return card["format"], card


CARD_ASPECT = 1200 / 628                 # Facebook shows the link card picture at 1.91:1
_CARD_TOLERANCE = 0.12


def _card_picture(m, aid: Optional[str], concept_id: Optional[str]) -> dict:
    """The card picture for the creative ``m`` (its MediaRef): the 1.91:1 rendition of
    the same concept (``render.pipeline.card_picture``), so Facebook's card shows the
    whole ad and crops nothing. ``{}`` when the picture is already that wide, or is not
    a laid-out creative (then the picture itself is the card picture)."""
    from ..render import pipeline as _rp

    mid = getattr(m, "media_id", None)
    w, h = getattr(m, "width", None), getattr(m, "height", None)
    if not mid or not aid:
        return {}
    if w and h and abs(w / h - CARD_ASPECT) <= _CARD_TOLERANCE:
        return {}
    try:
        wide = _rp.card_picture(mid, aid, concept_id=concept_id)
    except Exception as e:                  # never loses the post: the creative itself goes on the card
        _log.warning("card picture lookup failed: %s", type(e).__name__)
        wide = None
    if not wide:
        return {}
    return {"picture": wide["image_url"], "picture_size": [wide["width"], wide["height"]],
            "picture_doc_id": wide.get("creative_doc_id")}


def _card_crop_issue(card: Optional[dict], media: list) -> Optional[dict]:
    """A warning when a link post's picture is not 1.91:1 and has no card rendition:
    Facebook crops it on the card (an uploaded photo, a composite without a layout)."""
    if not card or card.get("format") != "link" or card.get("picture") or not media:
        return None
    w, h = getattr(media[0], "width", None), getattr(media[0], "height", None)
    if not w or not h or abs(w / h - CARD_ASPECT) <= _CARD_TOLERANCE:
        return None
    return {"level": "warning", "code": "card_crop",
            "message": (f"This picture is {w}x{h}; Facebook shows a link card picture at 1.91:1 (1200x628) and "
                        f"crops the rest. Creatives generated in the studio get a card-size rendition; for an "
                        f"uploaded picture, use a 1200x628 version or publish it as a photo post.")}


def _first_comment(link: Optional[str], brand, net: str, media: list, *, cta: Optional[str],
                   objective: Optional[str]) -> Optional[str]:
    """The first comment for a media post on a network that takes one: the ad's call
    to action and the website link (``publish/first_comment.py``)."""
    from ..publish import first_comment as _fc
    from ..publish import link_line as _ll

    if (net or "").lower() not in _COMMENT_NETWORKS or not media:
        return None
    lnk = _ll.link_for(link, brand)
    if not lnk:
        return None
    return _fc.text(lnk, _ll.language_of(brand), cta=cta, objective=objective)


def _caption_for(req: PublishIn, c: dict) -> str:
    cap = req.captions.get(c.get("id") or "") or req.captions.get(c.get("platform") or "") or req.caption
    return _untrusted.strip_invisible(cap)     # zero-width marks pasted from AI tools never reach a network


def _gate_note(platform: str) -> Optional[str]:
    """The partner-approval note of a gated network the platform app is not yet approved
    for (posts to it would only fail at go-live, after taking a publish); else None."""
    from ..publish import base

    conn = base.get(platform or "")
    if conn is None or conn.is_approved():
        return None
    return conn.approval_note or f"{conn.display or conn.name} has not approved AdPilot's app yet"


def _plan(req: PublishIn, aid: str, user: Optional[dict] = None
          ) -> tuple[list[dict], list[MediaRef], Optional[str], Optional[str]]:
    from .. import clients as _clients

    brands = _brands(aid)
    if req.brand not in brands or not _clients.brand_allowed(user, req.brand):
        raise _bad(404, f"unknown brand '{req.brand}'", "unknown_brand")
    bprof = brands.get(req.brand)
    if req.format in _FORMAT_ALIASES:
        req.format = _FORMAT_ALIASES[req.format]
    _options(req)
    link = _check_link(req.link)
    try:
        sf = _sched.parse_schedule(req.scheduled_for)
        tz = _sched.check_timezone(req.timezone)
    except _sched.ScheduleError as e:
        raise _bad(400, str(e), "bad_schedule")
    media = _media(req, aid)
    dests = _resolve_destinations(req, aid)
    plan = []
    for c in dests:
        net = c.get("platform") or ""
        fmt, card = _link_card(req.format, c, link, bprof, net, media, caption=_caption_for(req, c),
                               headline=req.headline, description=req.description, cta=req.cta,
                               objective=req.objective, aid=aid, concept_id=req.concept_id)
        cap = _with_link(_caption_for(req, c), link, bprof, net, media, fmt)
        cap = _ai_label.apply(cap, bprof)                       # opt-in visible label (Art. 50(4))
        issues = _specs.validate(net, fmt, cap, media, link=link or (card or {}).get("link"))
        if card and card.get("verified") is not True:
            issues.append({"level": "warning", "code": "domain_unverified",
                           "message": _unverified_note(card)})
        crop = _card_crop_issue(card, media)
        if crop:
            issues.append(crop)
        gate = _gate_note(net)
        if gate:                        # the root cause first: nothing else can be fixed here
            issues.insert(0, {"level": "error", "code": "approval_required", "message": gate})
        elif not c.get("token"):
            issues.append({"level": "error", "code": "needs_connect", "message": "connect this account first"})
        elif c.get("status") == "needs_reconnect":
            issues.append({"level": "error", "code": "needs_reconnect",
                           "message": "reconnect this account (its permission expired or was removed)"})
        plan.append({"connection": _conn.public(c), "network": net,
                     "format": fmt, "caption": cap,
                     "first_comment": _first_comment(link, bprof, net, media, cta=req.cta, objective=req.objective),
                     "link_card": card,
                     "issues": issues,
                     "native_schedule": bool(sf) and net == "meta" and _sched.native_enabled()})
    return plan, media, sf, link


def _post_link(link: Optional[str], entry: dict) -> Optional[str]:
    """The link stored with the post: for a link post the card's link (the variant's,
    else the brand's site), which the connector posts as the card."""
    card = entry.get("link_card") or {}
    if (entry.get("format") or entry.get("fmt")) == "link" and card.get("link"):
        return card["link"]
    return link


_OWNERSHIP_STEPS = ("In Meta Business Manager: Brand Safety and Suitability, Domains: verify the domain, press "
                    "Connect assets on it and tick this Page; the Page must belong to the same business "
                    "(Business settings, Accounts, Pages), and the connection here must be this Page's own.")


def _unverified_note(card: dict) -> str:
    """What the studio says when the pre-check did not say yes: the publish still
    tries the creative on the card; Facebook's answer decides what goes out."""
    dom = card.get("domain") or "the website"
    end = ("the card with the website's own preview picture and title" if card.get("fallback") == "card"
           else "a photo post (the picture at full size, the link in the caption and the first comment), and "
                "the post's details show Facebook's answer")
    if card.get("verified") is None:
        return (f"Facebook could not be asked whether this Page owns {dom} ({card.get('reason') or 'no answer'}). "
                f"The publish still tries your creative on the card with the button; if Facebook refuses it, "
                f"the post goes out as {end}. Check again in a moment, or reconnect the Page if this persists.")
    return (f"Facebook says this Page does not own {dom} yet ({card.get('reason') or 'no reason given'}). "
            f"The publish still tries your creative on the card with the button; if Facebook refuses it, "
            f"the post goes out as {end}. {_OWNERSHIP_STEPS}")


def _post_view(p: Optional[dict]) -> Optional[dict]:
    if not p:
        return None
    return {k: v for k, v in p.items() if k not in ("claims", "lease_until", "publish_taken", "ig_children")}


def _visible_post(pid: str, aid: str, user: Optional[dict]) -> Optional[dict]:
    """The account's post, unless the caller is a member limited to other clients."""
    from .. import clients as _clients

    p = _sched.get_post(pid, aid)
    if p and not _clients.brand_allowed(user, p.get("brand") or ""):
        return None
    return p


def _needs_approval(aid: str, brand: str) -> bool:
    from .. import clients as _clients

    return _clients.requires_approval(aid, brand)


def _hold_for_approval(aid: str, brand: str, posts: list[dict], user: Optional[dict]) -> Optional[dict]:
    """Agency: posts of a brand whose client requires sign-off are created already
    held (``enqueue(held=True)``: the scheduler never sees them queued, not even for
    a moment) and put under one approval request here. Only new held posts (no
    approval yet) are taken; an idempotent repeat keeps its first request. If the
    request can't be opened the new posts are cancelled (they hold a publish each).
    None when nothing was held."""
    from .. import approvals as _approvals

    fresh = [p for p in posts if p.get("status") == _sched.HELD and not p.get("approvalId")]
    if not fresh:
        return None
    try:
        return _approvals.hold_posts(aid, brand, fresh, actor=_approvals.actor_user(user))
    except Exception:
        for p in fresh:
            try:
                _sched.save_post({**p, "status": "canceled"})
            except Exception as e:
                _log.warning("held post %s could not be cancelled: %s", p.get("id"), type(e).__name__)
        raise


def _hold(aid: str, n: int, when: Optional[str] = None, *, partial: bool = False) -> dict:
    """Reserve ``n`` publishes for new posts going live at ``when`` (None = now), in
    one atomic step (``entitlements.hold_publishes``): 402 unless the plan's room
    covers them on top of the posts already queued or held. Every post counts,
    scheduled or not: a free plan with 3 publishes can never queue a 4th, and two
    requests at the same moment can't both take the same room. ``partial`` grants
    what is left (at least one). Returns ``{"window", "n"}``."""
    from .. import entitlements as _ent

    try:
        return _ent.hold_publishes(aid, n, when=when, partial=partial)
    except _ent.EntitlementError as e:
        raise _ent.http_error(e) from None


class _Grant:
    """Hand out a hold grant one post at a time; whatever no new post took (an
    idempotent repeat returned an existing post, or queueing failed) goes back."""

    def __init__(self, aid: str, grant: dict):
        self.aid, self.window, self.left = aid, grant.get("window"), int(grant.get("n") or 0)

    def take(self) -> Optional[dict]:
        from .. import entitlements as _ent

        if not self.window or self.left <= 0:
            return None
        self.left -= 1
        return _ent.new_hold(self.window)

    def settle(self, hold: Optional[dict], post: dict) -> None:
        if hold and (post or {}).get("pub_hold") != hold:
            self.left += 1                  # the post already existed with its own hold

    def close(self) -> None:
        from .. import entitlements as _ent

        if self.left > 0:
            _ent.give_back_holds(self.aid, self.window, self.left)
            self.left = 0


def _connector_for(post: dict):
    from ..publish import base

    return base.get("meta" if post.get("platform") in ("meta", "facebook") else (post.get("platform") or ""))


# --------------------------------------------------------------------------- #
# Publish
# --------------------------------------------------------------------------- #
@router.post("/publish/preview")
def publish_preview(req: PublishIn, _p=Depends(require_perm("campaigns.manage")),
                    user=Depends(current_user), aid=Depends(current_account_id)):
    plan, media, sf, _link = _plan(req, aid, user)
    ok = not any(_specs.errors(d["issues"]) for d in plan)
    return {"ok": ok, "scheduled_for": sf, "media": [m.to_dict() for m in media], "destinations": plan}


@router.post("/publish")
def publish(req: PublishIn, _p=Depends(require_perm("campaigns.manage")),
            user=Depends(current_user), aid=Depends(current_account_id)):
    if req.idempotency_key and not _KEY_RE.match(req.idempotency_key):
        raise _bad(400, "idempotency_key may use letters, digits and _.:- only", "bad_key")
    plan, media, sf, link = _plan(req, aid, user)
    if req.dry_run:
        return {"ok": not any(_specs.errors(d["issues"]) for d in plan), "dry_run": True,
                "scheduled_for": sf, "destinations": plan}
    blocking = [d for d in plan if _specs.errors(d["issues"])]
    if blocking:
        raise HTTPException(422, {"detail": "; ".join(f"{d['connection'].get('name') or d['network']}: "
                                                      + _specs.errors(d["issues"])[0]["message"]
                                                      for d in blocking),
                                  "code": "invalid_post", "destinations": plan})
    # posts an idempotent repeat returns unchanged are not new and hold nothing more
    fresh = [d for d in plan if not (req.idempotency_key and _sched.get_post(
        _sched.post_id_for(aid, req.idempotency_key, d["connection"]["id"]), aid))]
    grant = _Grant(aid, _hold(aid, len(fresh), sf))
    approval = _needs_approval(aid, req.brand)
    group = "g" + secrets.token_hex(8)
    posts = []
    try:
        for d in plan:
            c = d["connection"]
            hold = grant.take()
            try:
                post = _sched.enqueue(
                    req.brand, d["network"], d["caption"], link=_post_link(link, d), scheduled_for=sf,
                    media=[m.to_dict() for m in media], fmt=d["format"], connection_id=c["id"],
                    target=c.get("target"), target_name=c.get("name") or c.get("username"),
                    timezone_name=req.timezone, group_id=group, account_id=aid,
                    idempotency_key=req.idempotency_key, created_by=(user or {}).get("id"),
                    options=_with_comment(_options(req), d.get("first_comment"), d.get("link_card")),
                    pub_hold=hold, held=approval)
            except _sched.ScheduleError as e:
                if hold:
                    grant.left += 1
                raise _bad(400, str(e), "bad_schedule")
            except Exception:
                if hold:
                    grant.left += 1
                raise
            grant.settle(hold, post)
            posts.append(post)
    finally:
        grant.close()
    _save_prefs(req.brand, aid, [d["connection"]["id"] for d in plan], req.timezone)
    held = _hold_for_approval(aid, req.brand, posts, user)
    if held is not None:                # agency: waits for the client's sign-off
        by_id = {p["id"]: p for p in held["posts"]}
        posts = [by_id.get(p["id"], p) for p in posts]
        return {"group_id": group, "posts": [_post_view(p) for p in posts],
                "held_for_approval": True, "approval_id": held["approval_id"]}
    waiting = [p for p in posts if p.get("status") == _sched.HELD]
    if waiting:                         # an idempotent repeat of a held request
        return {"group_id": posts[0].get("group_id") or group, "posts": [_post_view(p) for p in posts],
                "held_for_approval": True, "approval_id": waiting[0].get("approvalId")}
    if req.sync:                        # "now" posts go out in this request; the cron is the fallback
        end = time.time() + SYNC_BUDGET_S
        for i, p in enumerate(posts):
            if time.time() >= end:
                break
            if _sched.is_due(p):
                try:
                    out = _sched.process_post(p, poll_budget_s=SYNC_POLL_S)
                except Exception as e:
                    _log.warning("inline publish of %s failed: %s", p.get("id"), type(e).__name__)
                    out = None
                if out:
                    posts[i] = out
    return {"group_id": group, "posts": [_post_view(p) for p in posts]}


# --------------------------------------------------------------------------- #
# Publish all (one click) and its Undo
# --------------------------------------------------------------------------- #
# A generated variant names an ad platform; these are the organic destinations
# that platform's copy may go to. Any other network goes only to itself.
_VARIANT_NETWORKS = {"meta": ("meta", "instagram"), "facebook": ("meta",), "google": ("google_business",)}
_BUSY = _sched.COMMITTED + ("publishing", "scheduled_remote", "posted")


def _networks_for(variant_platform: str) -> Optional[tuple]:
    vp = (variant_platform or "").strip().lower()
    if not vp:
        return None                                   # any destination
    return _VARIANT_NETWORKS.get(vp, (vp,))


def _busy_times(aid: str, conn_ids: set) -> dict:
    """Times already taken per destination (queued, held, handed over or posted)."""
    from ..publish.scheduler import _parse

    out: dict = {}
    for st in _BUSY:
        for p in _sched.list_posts(status=st, account_id=aid, limit=1000):
            cid = p.get("connection_id")
            if cid not in conn_ids:
                continue
            t = _parse(p.get("scheduled_for") or p.get("posted_at"))
            if t is not None:
                out.setdefault(cid, []).append(t)
    return out


def _plan_times(pairs: list[dict], aid: str, tz: str, timing: str = "spaced") -> None:
    """Give every (variant, destination) pair its smart default time (``pr["when"]``):
    the next free spaced slots, inside each network's best window when ``timing`` is
    ``best`` (``publish/best_times.py``)."""
    from ..publish import best_times as _bt
    from ..publish import slots as _slots

    counts: dict = {}
    for pr in pairs:
        counts[pr["cid"]] = counts.get(pr["cid"], 0) + 1
    order = list(counts)
    windows = _bt.plan_windows({pr["cid"]: pr["net"] for pr in pairs}) if timing == "best" else None
    times = _slots.plan([(cid, counts[cid]) for cid in order], _busy_times(aid, set(order)), tz, windows=windows)
    for pr in pairs:
        pr["when"] = times[pr["cid"]].pop(0)


def _round_robin_pairs(pairs: list[dict]) -> list[dict]:
    """Order the (variant, destination) pairs so a partial batch (quota) still gives
    every destination its first post before any gets a second."""
    by: dict = {}
    for pr in pairs:
        by.setdefault(pr["cid"], []).append(pr)
    out, i = [], 0
    while any(i < len(v) for v in by.values()):
        for cid in by:
            if i < len(by[cid]):
                out.append(by[cid][i])
        i += 1
    return out


@router.post("/publish/all")
def publish_all(req: PublishAllIn, _p=Depends(require_perm("campaigns.manage")),
                user=Depends(current_user), aid=Depends(current_account_id)):
    """Schedule every variant to its own network's connected destinations at smart
    default times, in one request. Nothing is sent inline: the first slot is at
    least 15 minutes ahead, so ``DELETE /publish/groups/{group_id}`` can undo it."""
    from .. import clients as _clients
    from .. import entitlements as _ent
    from ..publish import slots as _slots

    if req.idempotency_key and not _KEY_RE.match(req.idempotency_key):
        raise _bad(400, "idempotency_key may use letters, digits and _.:- only", "bad_key")
    brands = _brands(aid)
    if req.brand not in brands or not _clients.brand_allowed(user, req.brand):
        raise _bad(404, f"unknown brand '{req.brand}'", "unknown_brand")
    bprof = brands.get(req.brand)
    try:
        req_tz = _sched.check_timezone(req.timezone)
    except _sched.ScheduleError as e:
        raise _bad(400, str(e), "bad_schedule")
    brand_tz = _brand_timezone(req.brand, aid)
    tz = brand_tz or req_tz or "UTC"            # the audience's zone before the operator's
    dests = [c for c in _conn.for_brand(req.brand, aid)
             if c.get("token") and c.get("status") != "needs_reconnect"]
    if req.destinations:
        want = set(req.destinations)
        dests = [c for c in dests if c.get("id") in want]
    if not dests:
        raise _bad(409, "connect a social account for this brand before publishing", "no_destination_connected")
    pairs: list[dict] = []
    skipped: list[dict] = []
    for i, v in enumerate(req.variants):
        fmt = _FORMAT_ALIASES.get(v.format, v.format)
        try:
            raw = [m.model_dump() for m in v.media]
            media = []
            for m in raw:
                ref = parse(m)
                authorize(ref, aid)
                media.append(inspect(ref))
        except MediaError as e:
            raise _bad(400, str(e), "bad_media")
        link = _check_link(v.link)
        nets = _networks_for(v.platform)
        matched = [c for c in dests if nets is None or (c.get("platform") or "") in nets]
        if not matched:
            skipped.append({"variant": i, "network": v.platform, "reason": "no_destination"})
            continue
        for c in matched:
            net = c.get("platform") or ""
            gate = _gate_note(net)
            if gate:                    # partner-gated network not approved yet: never queued
                skipped.append({"variant": i, "network": net, "destination": c.get("id"),
                                "reason": "approval_required", "message": gate})
                continue
            pfmt, card = _link_card(fmt, c, link, bprof, net, media, caption=v.caption, headline=v.headline,
                                    description=v.description, cta=v.cta, objective=v.objective, aid=aid,
                                    concept_id=v.concept_id)
            caption = _with_link(_untrusted.strip_invisible(v.caption), link, bprof, net, media, pfmt)
            caption = _ai_label.apply(caption, bprof)            # opt-in visible label (Art. 50(4))
            issues = _specs.errors(_specs.validate(net, pfmt, caption, media, link=link or (card or {}).get("link")))
            if issues:
                skipped.append({"variant": i, "network": net, "destination": c.get("id"),
                                "reason": issues[0].get("code") or "invalid_post", "message": issues[0]["message"]})
                continue
            pairs.append({"i": i, "cid": c["id"], "conn": c, "net": net, "caption": caption, "link": link,
                          "first_comment": _first_comment(link, bprof, net, media, cta=v.cta, objective=v.objective),
                          "link_card": card, "media": [m.to_dict() for m in media], "fmt": pfmt})
    if not pairs:
        raise HTTPException(422, {"detail": "none of the variants can be posted to the connected accounts"
                                            + (": " + skipped[0]["message"] if skipped and skipped[0].get("message")
                                               else ""),
                                  "code": "nothing_to_publish", "skipped": skipped})
    pairs = _round_robin_pairs(pairs)
    # idempotent repeat: posts that already exist are returned, not re-counted
    def _pid(pr):
        return _sched.post_id_for(aid, f"{req.idempotency_key}-{pr['i']}", pr["cid"])
    fresh = [pr for pr in pairs if not (req.idempotency_key and _sched.get_post(_pid(pr), aid))]
    _plan_times(pairs, aid, tz, req.timing)
    limited = 0
    cap_hit = False
    grants: dict = {}
    if fresh:
        # every new post holds a publish in the billing period it goes live in: one
        # atomic hold per period for the whole batch. A period with less room gets
        # what it still covers (every destination first) and the rest is reported;
        # 402 when nothing at all is left.
        try:
            wins = _ent.publish_windows(aid, [pr["when"] for pr in fresh])
        except _ent.EntitlementError as e:
            raise _ent.http_error(e) from None
        by_win: dict = {}
        current = {w["key"] for w in wins if w.get("current")}
        for pr, w in zip(fresh, wins):
            pr["win"] = w["key"]
            by_win.setdefault(w["key"], []).append(pr)
        refused = None
        drop: set = set()
        for key, prs in by_win.items():
            try:
                g = _ent.hold_publishes(aid, len(prs), when=prs[0]["when"], partial=True)
            except _ent.QuotaExceeded as e:
                refused, g = refused or e, {"window": key, "n": 0}
            except _ent.EntitlementError as e:
                for gr in grants.values():
                    gr.close()
                raise _ent.http_error(e) from None
            grants[key] = _Grant(aid, g)
            room = g["n"] if g["window"] else len(prs)
            drop.update(id(pr) for pr in prs[room:])
            if room < len(prs) and key in current and not cap_hit:
                try:                    # this period's overage covered what it could
                    cap_hit = _ent._ov_publish_room(aid) is not None
                except _ent.EntitlementError:
                    pass
        if refused is not None and len(drop) == len(fresh):
            raise _ent.http_error(refused) from None
        limited = len(drop)
        pairs = [pr for pr in pairs if id(pr) not in drop]
    order = list(dict.fromkeys(pr["cid"] for pr in pairs))
    approval = _needs_approval(aid, req.brand)
    group = "g" + secrets.token_hex(8)
    posts = []
    try:
        for pr in pairs:
            c = pr["conn"]
            grant = grants.get(pr.get("win"))
            hold = grant.take() if grant else None
            try:
                post = _sched.enqueue(
                    req.brand, pr["net"], pr["caption"], link=_post_link(pr["link"], pr), scheduled_for=pr["when"].isoformat(),
                    media=pr["media"], fmt=pr["fmt"], connection_id=c["id"], target=c.get("target"),
                    target_name=c.get("name") or c.get("username"), timezone_name=tz, group_id=group,
                    account_id=aid, created_by=(user or {}).get("id"), pub_hold=hold, held=approval,
                    options=_with_comment({}, pr.get("first_comment"), pr.get("link_card")),
                    idempotency_key=f"{req.idempotency_key}-{pr['i']}" if req.idempotency_key else None)
            except _sched.ScheduleError as e:
                if hold:
                    grant.left += 1
                raise _bad(400, str(e), "bad_schedule")
            except Exception:
                if hold:
                    grant.left += 1
                raise
            if grant:
                grant.settle(hold, post)
            posts.append(post)
    finally:
        for gr in grants.values():
            gr.close()
    # an idempotent repeat returns the first batch's posts (and its group)
    group = posts[0].get("group_id") or group if posts else group
    _save_prefs(req.brand, aid, order, brand_tz)  # the browser's zone never becomes the brand's
    held = _hold_for_approval(aid, req.brand, posts, user)
    if held is not None:
        by_id = {p["id"]: p for p in held["posts"]}
        posts = [by_id.get(p["id"], p) for p in posts]
    waiting = [p for p in posts if p.get("status") == _sched.HELD]
    if held is None and waiting:            # an idempotent repeat of a held batch
        held = {"approval_id": waiting[0].get("approvalId")}
    nets: dict = {}
    for p in posts:
        nets[p.get("platform") or ""] = nets.get(p.get("platform") or "", 0) + 1
    whens = sorted(p.get("scheduled_for") for p in posts if p.get("scheduled_for"))
    return {"group_id": group, "posts": [_post_view(p) for p in posts],
            "held_for_approval": held is not None, "approval_id": (held or {}).get("approval_id"),
            "summary": {"count": len(posts), "networks": nets, "destinations": len(order), "timezone": tz,
                        "first": whens[0] if whens else None, "last": whens[-1] if whens else None,
                        "spacing_minutes": _slots.SPACING_S // 60, "timing": req.timing, "limited_by_quota": limited,
                        # what stopped the rest: the plan's allowance, or the overage spending cap
                        "limited_by": ("overage_cap" if cap_hit else "plan") if limited else None,
                        "skipped": skipped}}


@router.delete("/publish/groups/{group_id}")
def publish_group_cancel(group_id: str, _p=Depends(require_perm("campaigns.manage")),
                         user=Depends(current_user), aid=Depends(current_account_id)):
    """Undo a batch: cancel every post of the group that has not gone live (queued,
    held for approval, failed, or handed to Facebook's scheduler and deleted there).
    Their reserved publishes are released. A queued post is claimed before it is
    deleted, so a runner sending it at the same moment can't publish a cancelled post.
    Posts already live, being sent right now, or that Facebook would not delete are
    kept and reported in ``kept``."""
    from .. import approvals as _approvals
    from .. import clients as _clients
    from ..store import get_store

    if not re.fullmatch(r"g[0-9a-f]{16}", group_id or ""):
        raise _bad(404, "unknown batch", "unknown_group")
    try:
        rows = get_store().list_records(_sched.COLLECTION, aid, where={"group_id": group_id}, limit=1000)
    except Exception:
        rows = []
    rows = [p for p in rows if _clients.brand_allowed(user, p.get("brand") or "")]
    if not rows:
        raise _bad(404, "unknown batch", "unknown_group")
    canceled, kept, notes = [], [], []
    for apid in dict.fromkeys(p.get("approvalId") for p in rows
                              if p.get("approvalId") and p.get("status") == _sched.HELD):
        try:
            _approvals.cancel(aid, apid, _approvals.actor_user(user))
        except Exception as e:                      # already decided: handle the posts one by one
            _log.info("approval %s not cancelled on undo: %s", apid, type(e).__name__)
    for p in rows:
        cur = _sched.get_post(p["id"], aid)
        if cur is None:
            continue
        st = cur.get("status")
        if st in _sched.QUEUED:
            # claim it first: a runner that picked it up at the same moment either
            # loses it to us, or already owns it and it is on its way (kept)
            owned = _sched.take_for_cancel(cur)
            if owned is None:
                now = _sched.get_post(cur["id"], aid) or cur
                kept.append({"id": cur["id"], "status": now.get("status")})
                continue
            cur = owned
        elif st == "scheduled_remote":
            # Facebook holds it: only a post Facebook really deleted is cancelled; one
            # it kept would still go live, so it is reported, never silently dropped
            r = _cancel_remote(cur, aid, force=True)
            if not r.get("remote_deleted"):
                if r.get("note"):
                    notes.append(r["note"])
                kept.append({"id": cur["id"], "status": st})
                continue
        elif st not in (_sched.HELD, "canceled", "failed", "needs_reconnect"):
            kept.append({"id": cur["id"], "status": st})       # live, or being sent now
            continue
        if not _sched.delete_post(cur["id"], aid):
            try:                                   # never left claimed and queued
                _sched.save_post({**cur, "status": "canceled"})
            except Exception as e:
                _log.warning("post %s could not be cancelled: %s", cur.get("id"), type(e).__name__)
                kept.append({"id": cur["id"], "status": st})
                continue
        canceled.append(cur["id"])
    return {"ok": True, "group_id": group_id, "canceled": len(canceled), "kept": kept, "notes": notes}


@router.get("/publish/posts")
def publish_posts(brand: Optional[str] = None, status: Optional[str] = None, start: Optional[str] = None,
                  end: Optional[str] = None, _r=Depends(require_role("viewer")),
                  user=Depends(current_user), aid=Depends(current_account_id)):
    from .. import clients as _clients

    if status and status not in _sched.STATUSES:
        raise _bad(400, "unknown status", "bad_status")
    rows = _sched.list_posts(brand=brand, status=status, account_id=aid, start=start, end=end)
    allowed = _clients.allowed_brands(user)          # agency: a member limited to some clients
    return {"posts": [_post_view(p) for p in rows if allowed is None or p.get("brand") in allowed]}


@router.get("/publish/attention")
def publish_attention(days: int = 14, _r=Depends(require_role("viewer")), user=Depends(current_user),
                      aid=Depends(current_account_id)):
    """The studio bell in one call: how many posts wait for a client's approval, failed in
    the last ``days`` days (1–90) and need an account reconnected. Counts only, the same
    rows GET /publish/posts?status=… would list (agency members: their clients only)."""
    from datetime import datetime, timedelta, timezone

    from .. import clients as _clients

    days = max(1, min(90, int(days)))
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    allowed = _clients.allowed_brands(user)
    out = {}
    for st, start in (("awaiting_approval", None), ("failed", since), ("needs_reconnect", None)):
        rows = _sched.list_posts(status=st, account_id=aid, start=start)
        out[st] = sum(1 for p in rows if allowed is None or p.get("brand") in allowed)
    return out


@router.get("/publish/posts/{pid}")
def publish_post_get(pid: str, _r=Depends(require_role("viewer")), user=Depends(current_user),
                     aid=Depends(current_account_id)):
    p = _visible_post(pid, aid, user)
    if not p:
        raise _bad(404, "unknown post", "unknown_post")
    return _post_view(p)


def _went_live(p: dict) -> bool:
    """A post handed to Facebook's scheduler whose scheduled time has passed."""
    from datetime import datetime, timezone

    when = _sched._parse(p.get("scheduled_for"))
    return when is not None and when <= datetime.now(timezone.utc)


def _cancel_remote(p: dict, aid: str, force: bool = False) -> dict:
    """Delete or unschedule the post on the network. Returns {remote_deleted, note}."""
    from ..publish import base, graph

    if not p.get("remote_id") or p.get("status") not in ("posted", "scheduled_remote"):
        return {"remote_deleted": None}
    conn = _conn.get_by_id(p.get("connection_id") or "", aid) or \
        _conn.get_connection(p.get("platform") or "", aid)
    c = _connector_for(p)
    if not conn or not conn.get("token") or c is None:
        if force:
            return {"remote_deleted": False, "note": "the account is no longer connected"}
        raise _bad(409, "reconnect this account to delete the post on the network "
                        "(or delete it here only with ?force=true)", "needs_reconnect")
    try:
        c.delete(base.Target(id=str(conn.get("target"))), conn["token"], str(p["remote_id"]))
    except base.NotSupported as e:
        return {"remote_deleted": False, "note": str(e)}
    except (graph.GraphError, base.ConnectorError) as e:
        if force:
            return {"remote_deleted": False, "note": str(e)[:200]}
        raise _bad(502, f"the network refused to delete it: {str(e)[:200]}", "remote_delete_failed")
    if p.get("status") == "scheduled_remote" and p.get("publish_taken") and not _went_live(p):
        # given back only while Facebook had not published it yet: a post that went
        # live at its time and is deleted afterwards was published, and stays counted
        from .. import entitlements as _ent

        try:
            _ent.refund_publish(aid, p["publish_taken"], ref=f"post:{p['id']}:cancel")
        except Exception as e:
            _log.error("refund on cancel failed for %s: %s", p.get("id"), type(e).__name__)
    return {"remote_deleted": True}


@router.delete("/publish/posts/{pid}")
def publish_delete(pid: str, force: bool = False, _p=Depends(require_perm("campaigns.manage")),
                   user=Depends(current_user), aid=Depends(current_account_id)):
    """Cancel one post, with the batch Undo's rules: a queued post is claimed first
    (``scheduler.take_for_cancel``), so a runner sending it at that moment keeps it
    (409 ``busy``) rather than publishing a deleted post; a post handed to Facebook's
    scheduler is removed only when Facebook confirms the delete, otherwise it is
    kept (409 ``remote_delete_kept``, even with ``force``: it would still go live).
    ``force`` removes a live post here when the network refuses to delete it."""
    p = _visible_post(pid, aid, user)
    if not p:
        raise _bad(404, "unknown post", "unknown_post")
    st = p.get("status")
    busy = _bad(409, "this post is being published right now; try again in a minute", "busy")
    claimed = False
    if st == "publishing":
        raise busy
    if st in _sched.QUEUED:
        owned = _sched.take_for_cancel(p)
        if owned is None:                       # a runner owns it: it is on its way
            raise busy
        p, claimed = owned, True
        remote: dict = {"remote_deleted": None}
    elif st == "scheduled_remote":
        remote = _cancel_remote(p, aid, force=True)
        if not remote.get("remote_deleted"):
            note = remote.get("note") or "the network did not confirm the delete"
            raise _bad(409, "Facebook did not delete the scheduled post, so it would still go live; "
                            f"it is kept here ({note})", "remote_delete_kept", post_status=st)
    else:
        remote = _cancel_remote(p, aid, force=force)
    if not _sched.delete_post(pid, aid):
        if claimed:                             # never left claimed and queued
            try:
                _sched.save_post({**p, "status": "canceled"})
                return {"ok": True, "id": pid, **remote}
            except Exception as e:
                _log.warning("post %s could not be cancelled: %s", pid, type(e).__name__)
        raise _bad(404, "unknown post", "unknown_post")
    return {"ok": True, "id": pid, **remote}


@router.patch("/publish/posts/{pid}")
def publish_patch(pid: str, body: PostPatch, _p=Depends(require_perm("campaigns.manage")),
                  user=Depends(current_user), aid=Depends(current_account_id)):
    p = _visible_post(pid, aid, user)
    if not p:
        raise _bad(404, "unknown post", "unknown_post")
    editable = _sched.QUEUED + ("scheduled_remote", "failed", "needs_reconnect")
    if p.get("status") not in editable:
        raise _bad(409, f"a {p.get('status')} post can't be edited", "not_editable")
    changes: dict = {}
    moved_from = None
    if body.caption is not None:
        from ..publish.publishers import media_of

        errs = _specs.errors(_specs.validate(p.get("platform") or "", p.get("format"), body.caption,
                                             media_of(p), link=p.get("link")))
        if errs:
            raise _bad(422, errs[0]["message"], "invalid_post")
        changes["caption"] = body.caption
    if body.timezone is not None:
        try:
            changes["timezone"] = _sched.check_timezone(body.timezone)
        except _sched.ScheduleError as e:
            raise _bad(400, str(e), "bad_schedule")
    if body.scheduled_for is not None:
        try:
            sf = _sched.parse_schedule(body.scheduled_for)
        except _sched.ScheduleError as e:
            raise _bad(400, str(e), "bad_schedule")
        if sf is None:
            raise _bad(400, "pick a time in the future (or use retry to post now)", "bad_schedule")
        changes.update(scheduled_for=sf, native_failed=False, next_attempt_at=0)
        if p.get("status") in ("pending", "scheduled", "retrying", "processing"):
            changes["status"] = "scheduled"
            old = p.get("pub_hold")
            if old:
                # it counts against the billing period it now goes live in: hold a
                # publish there first (402 when that period is full), then give the
                # old period's back
                from .. import entitlements as _ent

                if _ent.publish_window(aid, sf)["key"] != old.get("w"):
                    g = _hold(aid, 1, sf)
                    changes["pub_hold"] = _ent.new_hold(g["window"])
                    moved_from = old
        elif p.get("status") in ("failed", "needs_reconnect"):
            # moving a failed post to a new time puts it back in the queue (and its
            # publish is reserved again)
            from .. import entitlements as _ent

            g = _hold(aid, 1, sf)
            changes.update(status="scheduled", attempts=0, error=None, error_kind=None,
                           dead_letter=None, interrupted=None, pub_hold=_ent.new_hold(g["window"]))
    if not changes:
        return _post_view(p)
    if p.get("ig_container") or p.get("ig_children"):
        # an Instagram container holds the old caption and time: make a new one
        changes.update(ig_container=None, ig_children=None, next_attempt_at=0)
        if p.get("status") == "processing" and "status" not in changes:
            changes["status"] = "pending"
    if p.get("status") == "scheduled_remote":        # Facebook holds it: take it back first
        from .. import entitlements as _ent

        _cancel_remote(p, aid)                       # gives its publish back
        changes.update(status="scheduled", remote_id=None, permalink=None, native=False,
                       publish_taken=None, attempts=0)
        try:                                         # back in the queue: it holds a publish again
            g = _ent.hold_publishes(aid, 1, when=changes.get("scheduled_for") or p.get("scheduled_for"))
            changes["pub_hold"] = _ent.new_hold(g["window"])
        except _ent.EntitlementError as e:           # the go-live hard cap still applies
            _log.warning("no publish hold for rescheduled post %s: %s", pid, e.code)
    out = _sched.save_post({**p, **changes})
    if moved_from:
        from .. import entitlements as _ent

        _ent.release_hold(aid, pid, moved_from)
    if out.get("status") == "scheduled" and _sched.is_due(out):
        try:
            out = _sched.process_post(out) or out       # re-hand to Facebook's scheduler
        except Exception as e:
            _log.warning("reschedule handoff failed for %s: %s", pid, type(e).__name__)
    return _post_view(out)


@router.post("/publish/posts/{pid}/retry")
def publish_retry(pid: str, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
                  aid=Depends(current_account_id)):
    p = _visible_post(pid, aid, user)
    if not p:
        raise _bad(404, "unknown post", "unknown_post")
    if p.get("status") not in ("failed", "needs_reconnect", "retrying"):
        raise _bad(409, f"a {p.get('status')} post can't be retried", "not_retryable")
    hold = None
    if p.get("status") not in _sched.COMMITTED:  # a retrying post already holds its reservation
        from .. import entitlements as _ent

        sf = p.get("scheduled_for")
        dt = _sched._parse(sf)
        g = _hold(aid, 1, sf if dt is not None and dt > _sched._now() else None)
        hold = _ent.new_hold(g["window"])   # it re-enters the queue: one more held publish
    p = _sched.reset_for_retry(p, pub_hold=hold)
    if _sched.is_due(p):
        try:
            p = _sched.process_post(p, poll_budget_s=SYNC_POLL_S) or p
        except Exception as e:
            _log.warning("retry of %s failed: %s", pid, type(e).__name__)
    return _post_view(p)


# --------------------------------------------------------------------------- #
# Destinations, specs, status
# --------------------------------------------------------------------------- #
def _dest_view(c: dict) -> dict:
    from ..publish import base

    pub = _conn.public(c) or {}
    conn = base.get(c.get("platform") or "")
    pub["network_label"] = _specs.spec(c.get("platform") or "").get("label")
    meta = base.ui_meta(conn) if conn else {}
    pub["network_short"] = meta.get("short") or (c.get("platform") or "")[:2].upper()
    pub["network_glyph"] = meta.get("glyph") or ""
    pub["brand_color"] = meta.get("brand_color") or ""
    pub["supports"] = conn.describe()["supports"] if conn else {}
    gate = _gate_note(c.get("platform") or "")
    pub["availability"] = "approval_required" if gate else "available"
    pub["availability_note"] = gate or ""
    pub["usable"] = not gate and bool(c.get("token")) and c.get("status") != "needs_reconnect"
    return pub


@router.get("/publish/destinations")
def publish_destinations(brand: Optional[str] = None, _r=Depends(require_role("viewer")),
                         aid=Depends(current_account_id)):
    prefs = _get_prefs(brand, aid) if brand else {}
    last = list(prefs.get("destinations") or [])
    rows = [_dest_view(c) for c in _conn.for_brand(brand, aid)]
    for r in rows:
        r["last_used"] = r["id"] in last
    rows.sort(key=lambda r: (not r["last_used"], r.get("platform") or "", r.get("name") or ""))
    return {"destinations": rows, "last_used": last, "timezone": prefs.get("timezone")}


@router.get("/publish/specs")
def publish_specs(_r=Depends(require_role("viewer"))):
    from ..publish import base

    return {"networks": _specs.public_specs(), "formats": list(_specs.FORMATS),
            "labels": base.network_labels()}


@router.get("/publish/best-times")
def publish_best_times(brand: Optional[str] = None, timezone: Optional[str] = None,
                       _r=Depends(require_role("viewer")), user=Depends(current_user),
                       aid=Depends(current_account_id)):
    """When to post on each connected destination of a brand: the network's best
    engagement window (days and local hours on the audience's clock, with its source)
    and the first slot inside it (``publish/best_times.py``). The zone is the brand's
    saved one, else the one given, else UTC, like Publish all. Destinations without a
    study window fall back to the general posting window."""
    from .. import clients as _clients
    from ..publish import best_times as _bt
    from ..publish import slots as _slots

    if brand and (brand not in _brands(aid) or not _clients.brand_allowed(user, brand)):
        raise _bad(404, f"unknown brand '{brand}'", "unknown_brand")
    try:
        req_tz = _sched.check_timezone(timezone)
    except _sched.ScheduleError as e:
        raise _bad(400, str(e), "bad_schedule")
    tz = (_brand_timezone(brand, aid) if brand else None) or req_tz or "UTC"
    out = []
    for c in _conn.for_brand(brand, aid):
        d = _dest_view(c)
        if not d.get("usable"):
            continue
        net = c.get("platform") or ""
        w = _bt.describe(net)
        nxt = _bt.next_window(net, tz)
        out.append({"connection_id": c.get("id"), "platform": net, "network_label": d.get("network_label"),
                    "name": c.get("name") or c.get("username") or c.get("target"), "window": w,
                    "next": nxt["start"].isoformat() if nxt else None, "open": bool(nxt and nxt["open"]),
                    "slot": _bt.best_slot(net, tz).isoformat()})
    return {"timezone": tz, "general": {"from": _slots.WINDOW_START, "to": _slots.WINDOW_END},
            "destinations": out, "source": _bt.SOURCE, "checked": _bt.CHECKED}


# --------------------------------------------------------------------------- #
# The social media scorecard
# --------------------------------------------------------------------------- #
INSIGHTS_TTL_S = 3600
_INSIGHTS = "insights"
_MANUAL = "scorecard_manual"


def _manual_rid(brand: str, cid: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.:-]", "_", f"{brand}:{cid}")[:160]


def _insights_for(c: dict, aid: str, *, refresh: bool) -> dict:
    """The connection's reading, cached an hour per connection (collection ``insights``)."""
    from ..publish import insights as _ins
    from ..store import get_store

    s = get_store()
    cid = str(c.get("id") or "")
    if not refresh:
        try:
            hit = s.get_record(_INSIGHTS, cid, aid)
        except Exception:
            hit = None
        seen = _sched._parse((hit or {}).get("fetched_at")) if hit else None
        if hit and seen and time.time() - seen.timestamp() < INSIGHTS_TTL_S:
            return {k: v for k, v in hit.items() if k not in ("id", "accountId", "updatedAt")}
    reading = _ins.read(c, aid)
    try:
        s.put_record(_INSIGHTS, cid, {k: v for k, v in reading.items() if v is not None or k in ("followers",)}, aid)
    except Exception as e:
        _log.warning("insights cache write failed: %s", type(e).__name__)
    return reading


@router.get("/publish/scorecard")
def publish_scorecard(brand: str, refresh: bool = False, _r=Depends(require_role("viewer")),
                      user=Depends(current_user), aid=Depends(current_account_id)):
    """The brand's social media scorecard (``score/scorecard.py``): per connected
    destination the followers, posts per week and interactions per post read from the
    network with the connection's own token (``publish/insights.py``, cached an hour;
    ``refresh=true`` asks again), the engagement rate against the network's published
    benchmark, tier, cadence points and grade; the card's score weighs engagement 55,
    cadence 30, spread 15. Figures a network does not return can be typed in with
    ``PUT /publish/scorecard/manual`` and are merged here (``source`` says which won)."""
    from .. import clients as _clients
    from ..score import scorecard as _sc
    from ..store import get_store

    if brand not in _brands(aid) or not _clients.brand_allowed(user, brand):
        raise _bad(404, f"unknown brand '{brand}'", "unknown_brand")
    s = get_store()
    rows, readings = [], []
    for c in _conn.for_brand(brand, aid):
        d = _dest_view(c)
        if d.get("availability") != "available":
            continue
        r = _insights_for(c, aid, refresh=refresh) if c.get("token") else {"platform": c.get("platform"),
                                                                            "available": False, "reason": "no_token"}
        try:
            man = s.get_record(_MANUAL, _manual_rid(brand, str(c.get("id"))), aid) or {}
        except Exception:
            man = {}
        man = {k: man.get(k) for k in ("followers", "posts_28d", "interactions_per_post", "denominator_per_post")
               if man.get(k) is not None}
        merged = {"platform": c.get("platform"), "connection_id": c.get("id"),
                  "name": r.get("name") or c.get("name") or c.get("username") or c.get("target"),
                  "network_label": d.get("network_label"),
                  "followers": r.get("followers"), "posts_per_week": r.get("posts_per_week"),
                  "posts_28d": r.get("posts_28d"), "interactions_per_post": r.get("interactions_per_post"),
                  "denominator_per_post": r.get("denominator_per_post"), "interactions_28d": r.get("interactions_28d"),
                  "denominator_28d": r.get("denominator_28d"), "fetched_at": r.get("fetched_at"),
                  "reason": r.get("reason"), "missing_permission": r.get("missing_permission"),
                  "available": bool(r.get("available")), "sample": r.get("sample") or 0,
                  "source": "api" if r.get("available") else "none", "manual": man}
        if man:
            for k, v in man.items():
                if merged.get(k) is None or k == "posts_28d" and merged.get("posts_per_week") is None:
                    merged[k] = v
            if "posts_28d" in man and merged.get("posts_per_week") is None:
                merged["posts_per_week"] = round(man["posts_28d"] / 4.0, 2)
            merged["source"] = "api+manual" if r.get("available") else "manual"
        readings.append(merged)
        rows.append(merged)
    card = _sc.score_card(rows)
    scored_ids = {n.get("connection_id") for n in card["networks"]}
    card["unscored"] = []
    for r in readings:
        if r.get("connection_id") in scored_ids:
            continue
        b = _sc.bench_for(r.get("platform") or "")      # so the UI shows the benchmark and the right fields
        row = {k: v for k, v in r.items() if k != "manual"} | {"manual": r.get("manual") or {}}
        row["bench"] = b.public() if b else None
        row["basis"] = b.basis if b else "followers"
        row["cadence"] = list(b.cadence) if b else None
        card["unscored"].append(row)
    for n in card["networks"]:
        src = next((r for r in readings if r.get("connection_id") == n.get("connection_id")), {})
        n["manual"] = src.get("manual") or {}
        n["available"] = src.get("available", False)
        n["missing_permission"] = src.get("missing_permission")
        n["sample"] = src.get("sample") or 0
    card["brand"] = brand
    card["benchmarks"] = _sc.public_benchmarks()
    card["days"] = 28
    return card


@router.put("/publish/scorecard/manual")
def publish_scorecard_manual(body: ScorecardManualIn, _p=Depends(require_perm("campaigns.manage")),
                             user=Depends(current_user), aid=Depends(current_account_id)):
    """Type the figures a network does not report (followers, posts in the last 28 days,
    average interactions and average views or impressions per post). They fill the gaps
    in the API reading; all four empty removes them."""
    from .. import clients as _clients
    from ..store import get_store

    if body.brand not in _brands(aid) or not _clients.brand_allowed(user, body.brand):
        raise _bad(404, f"unknown brand '{body.brand}'", "unknown_brand")
    c = _conn.get_by_id(body.connection_id, aid)
    if not c:
        raise _bad(404, "unknown connection", "unknown_connection")
    rid = _manual_rid(body.brand, body.connection_id)
    vals = {k: getattr(body, k) for k in ("followers", "posts_28d", "interactions_per_post", "denominator_per_post")
            if getattr(body, k) is not None}
    s = get_store()
    if not vals:
        s.delete_record(_MANUAL, rid, aid)
        return {"ok": True, "cleared": True, "connection_id": body.connection_id}
    s.put_record(_MANUAL, rid, {**vals, "brand": body.brand, "connection_id": body.connection_id,
                                "updated_by": (user or {}).get("id"), "updated_at": _conn._now_iso()}, aid)
    return {"ok": True, "cleared": False, "connection_id": body.connection_id, "manual": vals}


# --------------------------------------------------------------------------- #
# Comment-to-DM flows
# --------------------------------------------------------------------------- #
def _dm_brand(brand: str, aid: str, user) -> dict:
    from .. import clients as _clients

    b = _brands(aid).get(brand)
    if b is None or not _clients.brand_allowed(user, brand):
        raise _bad(404, f"unknown brand '{brand}'", "unknown_brand")
    return b


def _dm_connection(cid: str, aid: str) -> dict:
    c = _conn.get_by_id(cid, aid)
    if not c:
        raise _bad(404, "unknown connection", "unknown_connection")
    if c.get("platform") not in ("meta", "instagram"):
        raise _bad(400, "comment-to-DM flows run on Facebook Pages and Instagram accounts only", "dm_network")
    return c


def _dm_language(brand) -> str:
    from ..publish import link_line as _ll

    return _ll.language_of(brand)


@router.get("/publish/dm-flows")
def dm_flows_list(brand: str, _r=Depends(require_role("viewer")), user=Depends(current_user),
                  aid=Depends(current_account_id)):
    """The brand's comment-to-DM flows with their counts and status, and per Facebook or
    Instagram connection what the granted permissions allow (``capabilities``: can_read,
    can_reply, can_dm, missing, platform_ready, usable, reason)."""
    from ..publish import comment_dm as _dm

    _dm_brand(brand, aid, user)
    caps = [_dm.capabilities(c) for c in _conn.for_brand(brand, aid) if c.get("platform") in ("meta", "instagram")]
    return {"brand": brand, "flows": _dm.list_flows(aid, brand), "capabilities": caps,
            "limits": _dm.LIMITS, "offers": list(_dm.OFFERS), "max_keywords": _dm.MAX_KEYWORDS,
            "poll_minutes": _dm.POLL_INTERVAL_S // 60, "watch_days": _dm.WATCH_DAYS}


@router.post("/publish/dm-flows/preview")
def dm_flows_preview(body: DmFlowIn, _r=Depends(require_role("viewer")), user=Depends(current_user),
                     aid=Depends(current_account_id)):
    """Default copy for the settings in the brand's language, the checks on the
    settings and copy as given, and which of ``samples`` the keywords would answer."""
    from ..publish import comment_dm as _dm

    b = _dm_brand(body.brand, aid, user)
    c = _dm_connection(body.connection_id, aid)
    lang = _dm_language(b)
    flow = _dm.normalize(body.model_dump(exclude_none=True), c, lang)
    base = {k: flow[k] for k in ("offer", "url", "code", "keywords", "link_mode")}
    base["name"] = flow.get("offer_name") or ""
    out = {"draft": _dm.draft(base, lang), "notes": _dm.check(flow), "flow": flow,
           "capabilities": _dm.capabilities(c)}
    if body.samples is not None:
        out["matches"] = [{"text": s[:300], "keyword": _dm.matches(s, flow["keywords"])} for s in body.samples]
    return out


def _dm_save(body: DmFlowIn, aid: str, user, existing: Optional[dict] = None) -> dict:
    from ..publish import comment_dm as _dm

    b = _dm_brand(body.brand, aid, user)
    c = _dm_connection(body.connection_id, aid)
    given = body.model_dump(exclude_none=True)
    merged = {**{k: existing.get(k) for k in _dm.FIELDS if existing and existing.get(k) is not None}, **given} if existing else given
    flow = _dm.normalize(merged, c, _dm_language(b))
    notes = _dm.check(flow)
    errors = [n for n in notes if n.get("level") == "error"]
    if errors:
        raise _bad(422, "the flow has problems that must be fixed first", "dm_flow_invalid", notes=notes)
    if flow.get("post_id"):
        p = _sched.get_post(flow["post_id"], aid)
        if not p or p.get("connection_id") != c.get("id"):
            raise _bad(404, "unknown post for this account", "unknown_post")
    rec = {**(existing or {}), **flow}
    if existing and existing.get("status") in ("needs_permission", "needs_reconnect") and body.enabled:
        rec["status"] = "active"
    elif "enabled" in given:
        rec["status"] = "active" if flow["enabled"] else "paused"
    rec["updated_by"] = (user or {}).get("id") or (user or {}).get("email")
    saved = _dm.save_flow(rec, aid)
    return {"flow": _dm.public(saved), "notes": notes, "capabilities": _dm.capabilities(c)}


@router.post("/publish/dm-flows")
def dm_flows_create(body: DmFlowIn, _p=Depends(require_perm("campaigns.manage")), user=Depends(current_user),
                    aid=Depends(current_account_id)):
    """Create a flow. 422 ``dm_flow_invalid`` carries the notes to fix."""
    return _dm_save(body, aid, user)


@router.put("/publish/dm-flows/{fid}")
def dm_flows_update(fid: str, body: DmFlowIn, _p=Depends(require_perm("campaigns.manage")),
                    user=Depends(current_user), aid=Depends(current_account_id)):
    from ..publish import comment_dm as _dm

    _dm_brand(body.brand, aid, user)              # the body's brand first, whatever the flow id
    cur = _dm.get_flow(fid, aid)
    if not cur:
        raise _bad(404, "unknown flow", "unknown_flow")
    return _dm_save(body, aid, user, existing=cur)


@router.delete("/publish/dm-flows/{fid}")
def dm_flows_delete(fid: str, _p=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    from ..publish import comment_dm as _dm

    if not _dm.delete_flow(fid, aid):
        raise _bad(404, "unknown flow", "unknown_flow")
    return {"ok": True, "id": fid}


@router.post("/publish/dm-flows/{fid}/run")
def dm_flows_run(fid: str, _p=Depends(require_perm("campaigns.manage")), aid=Depends(current_account_id)):
    """Check the flow now (the scheduler does it every few minutes on its own): reads the
    new comments on the watched posts and answers the matching ones."""
    from ..publish import comment_dm as _dm

    cur = _dm.get_flow(fid, aid)
    if not cur:
        raise _bad(404, "unknown flow", "unknown_flow")
    before = dict(cur.get("stats") or {})
    out = _dm.run_flow(cur, aid, force=True)
    st = out.get("stats") or {}
    return {"flow": _dm.public(out),
            "run": {k: int(st.get(k) or 0) - int(before.get(k) or 0) for k in ("comments", "matched", "replied", "messaged", "failed")}}


@router.get("/publish/status")
def publish_status(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import entitlements as _ent, media_urls
    from ..publish import base

    meta = base.get("meta")
    try:
        pubs = _ent.snapshot(aid).get("publishes")
    except Exception:
        pubs = None
    return {"scheduler_configured": bool(os.environ.get("ADPILOT_CRON_SECRET", "").strip()),
            "public_origin_configured": bool(media_urls.public_origin()),
            "meta_app_configured": bool(meta and meta.is_configured()),
            "native_facebook_scheduling": _sched.native_enabled(),
            "publishes": pubs}


# --------------------------------------------------------------------------- #
# Connections (accounts) management
# --------------------------------------------------------------------------- #
@router.get("/publish/connections")
def publish_connections(_r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..publish import base

    return {"connections": [_dest_view(c) for c in _conn.list_connections(aid)],
            "networks": [n.describe() for n in base.all_connectors()]}


@router.put("/publish/connections/{cid}")
def publish_connection_update(cid: str, body: ConnectionPatch, _r=Depends(require_role("owner")),
                              aid=Depends(current_account_id)):
    c = _conn.get_by_id(cid, aid)
    if not c:
        raise _bad(404, "unknown connection", "unknown_connection")
    changes: dict = {}
    if body.brands is not None:
        known = _brands(aid)
        bad = [b for b in body.brands if b not in known]
        if bad:
            raise _bad(400, f"unknown brand {bad[0]!r}", "unknown_brand")
        changes["brands"] = list(dict.fromkeys(body.brands))
    if body.primary:
        _conn.set_primary(cid, aid)
    return _dest_view(_conn.update_connection(cid, changes, aid) or c)


@router.delete("/publish/connections/{cid}")
def publish_connection_delete(cid: str, _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    if not _conn.get_by_id(cid, aid) or not _conn.delete_by_id(cid, aid):
        raise _bad(404, "unknown connection", "unknown_connection")
    return {"ok": True, "id": cid}


def check_connection(c: dict, aid: str) -> dict:
    """Re-validate a Meta connection's token (debug_token) and record its health."""
    from ..publish import base, graph

    meta = base.get("meta")
    if c.get("platform") not in ("meta", "instagram") or meta is None or not hasattr(meta, "inspect"):
        return _conn.public(c) or {}
    if not c.get("token"):
        _conn.mark_status(c["id"], "needs_reconnect", "no token stored", aid)
        return _conn.public(_conn.get_by_id(c["id"], aid)) or {}
    try:
        info = meta.inspect(c["token"])
    except graph.GraphError as e:
        if e.kind in ("auth", "permission"):
            _conn.mark_status(c["id"], "needs_reconnect", str(e), aid)
        return _conn.public(_conn.get_by_id(c["id"], aid)) or {}
    except Exception:
        return _conn.public(c) or {}
    need = ("pages_manage_posts",) if c.get("platform") == "meta" else ("instagram_content_publish",)
    missing = [s for s in need if info["scopes"] and s not in info["scopes"]]
    now = time.time()
    dax = info.get("data_access_expires_at")
    exp = info.get("expires_at")
    if not info["valid"] or missing or (exp and exp < now):
        status, reason = "needs_reconnect", ("grant: " + ", ".join(missing)) if missing else "the token is no longer valid"
    elif (dax and dax < now + 7 * 86400) or (exp and exp < now + 7 * 86400):
        status, reason = "expiring", "reconnect within 7 days to keep publishing"
    else:
        status, reason = "connected", ""
    _conn.update_connection(c["id"], {"status": status, "status_reason": reason, "expires_at": exp,
                                      "data_access_expires_at": dax, "scopes": info["scopes"] or c.get("scopes"),
                                      "missing_scopes": missing, "checked_at": _conn._now_iso()}, aid)
    return _conn.public(_conn.get_by_id(c["id"], aid)) or {}


@router.post("/publish/connections/{cid}/check")
def publish_connection_check(cid: str, _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    c = _conn.get_by_id(cid, aid)
    if not c:
        raise _bad(404, "unknown connection", "unknown_connection")
    return check_connection(c, aid)


@router.get("/publish/connections/{cid}/link-ownership")
def publish_connection_link_ownership(cid: str, brand: Optional[str] = None, link: Optional[str] = None,
                                      _r=Depends(require_role("owner")), aid=Depends(current_account_id)):
    """Why Facebook does (not) let this Page put your creative on the link card
    (``publish/link_ownership.py``): the Page the token posts as, its business, the
    domains verified there, Facebook's own ownership answer for the brand's website
    (or ``link``) and a ``diagnosis`` code naming the missing step. Facebook connections
    only; asks Facebook live (no cache) and re-scrapes the link once when the answer is
    no."""
    from ..publish import link_line as _ll
    from ..publish import link_ownership as _own

    c = _conn.get_by_id(cid, aid)
    if not c:
        raise _bad(404, "unknown connection", "unknown_connection")
    if c.get("platform") != "meta":
        raise _bad(400, "link cards exist on Facebook Pages only", "not_a_facebook_page")
    b = None
    if brand:
        b = _brands(aid).get(brand)
        if b is None:
            raise _bad(404, f"unknown brand {brand!r}", "unknown_brand")
    if link is not None and not _ll._is_http(link):
        raise _bad(400, "link must be an http(s) URL", "bad_link")
    lnk = _ll.link_for(link, b)
    out = _own.diagnose(lnk, c.get("token"), str(c.get("target") or "") or None)
    out["connection"] = cid
    out["brand"] = brand
    return out


def check_stale_connections(limit: int = 20, max_age_s: float = 24 * 3600) -> int:
    """Re-check up to ``limit`` Meta connections not checked for ``max_age_s`` (cron)."""
    from ..store import get_store

    n = 0
    now = time.time()
    for plat in ("meta", "instagram"):
        try:
            rows = get_store().list_all_records(_conn.COLLECTION, where={"platform": plat}, limit=1000)
        except Exception:
            return n
        for r in rows:
            if n >= limit:
                return n
            from ..publish.scheduler import _parse

            seen = _parse(r.get("checked_at"))
            if seen and now - seen.timestamp() < max_age_s:
                continue
            c = _conn.get_by_id(r["id"], r.get("accountId"))
            if c:
                try:
                    check_connection(c, r.get("accountId") or "default")
                except Exception:
                    pass
                n += 1
    return n


# --------------------------------------------------------------------------- #
# The cron runner
# --------------------------------------------------------------------------- #
@router.post("/publish/run-due")
def publish_run_due(request: Request, _u=Depends(optional_user)):
    """Publish every due post. Authenticates with ``X-Cron-Secret`` =
    ``ADPILOT_CRON_SECRET`` (constant time). Fails closed: 503 when unset."""
    want = os.environ.get("ADPILOT_CRON_SECRET", "").strip()
    got = (request.headers.get("x-cron-secret") or "").strip()
    if not want:
        raise HTTPException(503, "scheduler disabled: ADPILOT_CRON_SECRET not set")
    if not got or not hmac.compare_digest(got.encode(), want.encode()):
        raise HTTPException(401, "bad cron secret")
    from ..publish.publishers import publish_post

    out = _sched.process_due(publisher=publish_post, deadline=time.time() + RUN_BUDGET_S)
    try:
        out["connections_checked"] = check_stale_connections()
    except Exception as e:
        _log.warning("connection health check failed: %s", type(e).__name__)
    try:                    # comment-to-DM flows: new comments on watched posts
        from ..publish import comment_dm as _dm

        out["dm_flows"] = _dm.run_due(deadline=time.time() + 10.0)
    except Exception as e:
        _log.warning("comment-to-dm sweep failed: %s", type(e).__name__)
    try:                    # unconfirmed withdrawal statements whose link expired -> operator
        from .. import withdrawal

        out["withdrawals_expired"] = withdrawal.sweep_expired_requests()
    except Exception as e:
        _log.warning("withdrawal sweep failed: %s", type(e).__name__)
    try:                    # order confirmations the email provider refused earlier
        from ..payments import stripe_billing

        out["order_mails_resent"] = stripe_billing.retry_order_confirmations()
    except Exception as e:
        _log.warning("order confirmation retry failed: %s", type(e).__name__)
    try:                    # one reminder to clients who have not reviewed after 48 h
        from .. import approvals as _approvals

        out["review_reminders"] = _approvals.remind_pending()
    except Exception as e:
        _log.warning("review reminder sweep failed: %s", type(e).__name__)
    return out


# --------------------------------------------------------------------------- #
# Meta app-review callbacks
# --------------------------------------------------------------------------- #
def _b64url(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def parse_signed_request(signed_request: str, app_secret: str) -> Optional[dict]:
    """Verify Meta's ``signed_request`` (HMAC-SHA256 over the payload part with the
    app secret) and return its payload, else None."""
    if not signed_request or not app_secret or "." not in signed_request or len(signed_request) > 8192:
        return None
    sig_b64, payload_b64 = signed_request.split(".", 1)
    try:
        sig = _b64url(sig_b64)
        data = json.loads(_b64url(payload_b64))
    except Exception:
        return None
    want = hmac.new(app_secret.encode(), payload_b64.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(sig, want):
        return None
    if not isinstance(data, dict) or str(data.get("algorithm", "")).upper() != "HMAC-SHA256":
        return None
    return data


async def _signed_payload(request: Request) -> dict:
    from ..publish import oauth

    form = await request.form()
    sr = str(form.get("signed_request") or "")
    data = parse_signed_request(sr, oauth.get_config().get("app_secret") or "")
    if not data or not data.get("user_id"):
        raise HTTPException(400, "invalid signed_request")
    return data


def _meta_user_connections(uid: str) -> list[dict]:
    from ..store import get_store

    try:
        return get_store().list_all_records(_conn.COLLECTION, where={"meta_user_id": str(uid)}, limit=1000)
    except Exception:
        return []


@router.post("/meta/deauthorize")
async def meta_deauthorize(request: Request, _u=Depends(optional_user)):
    """The user removed the app in Facebook: forget their tokens (connections stay,
    marked needs_reconnect, so scheduled posts surface the problem)."""
    from ..store import get_store

    data = await _signed_payload(request)
    n = 0
    for r in _meta_user_connections(str(data["user_id"])):
        rec = {k: v for k, v in r.items() if k not in ("token", "refresh_token")}
        rec.update(status="needs_reconnect", status_reason="the app was removed in Facebook")
        get_store().put_record(_conn.COLLECTION, r["id"], rec, r.get("accountId"))
        n += 1
    _conn.invalidate()
    return {"ok": True, "connections": n}


@router.post("/meta/data-deletion")
async def meta_data_deletion(request: Request, _u=Depends(optional_user)):
    """Meta's data-deletion callback: delete every connection of that Facebook user
    and answer with a status URL and confirmation code (Meta's required format)."""
    from ..store import get_store
    from ..store.records import PLATFORM
    from .. import media_urls

    data = await _signed_payload(request)
    deleted = 0
    for r in _meta_user_connections(str(data["user_id"])):
        if get_store().delete_record(_conn.COLLECTION, r["id"], r.get("accountId")):
            deleted += 1
    _conn.invalidate()
    code = secrets.token_hex(10)
    get_store().put_record(DELETIONS, code, {"status": "completed", "deleted": deleted,
                                             "requested_at": int(time.time())}, PLATFORM)
    origin = media_urls.public_origin() or str(request.base_url).rstrip("/")
    return JSONResponse({"url": f"{origin}/meta/data-deletion/status?code={code}",
                         "confirmation_code": code})


@router.get("/meta/data-deletion/status", response_class=HTMLResponse)
def meta_data_deletion_status(code: str = "", _u=Depends(optional_user)):
    from ..store import get_store
    from ..store.records import PLATFORM

    rec = None
    if re.fullmatch(r"[0-9a-f]{20}", code or ""):
        try:
            rec = get_store().get_record(DELETIONS, code, PLATFORM)
        except Exception:
            rec = None
    if rec:
        msg = (f"Request {code}: completed. AdPilot deleted the Facebook and Instagram connection "
               f"data linked to your Facebook account ({int(rec.get('deleted') or 0)} item(s)).")
    else:
        msg = "No deletion request with that confirmation code was found."
    import html

    return HTMLResponse(
        "<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
        "initial-scale=1'><title>AdPilot - data deletion</title><body style=\"font:16px/1.5 system-ui;"
        "max-width:640px;margin:48px auto;padding:0 20px\"><h1>Data deletion status</h1><p>"
        + html.escape(msg) + "</p><p><a href='/privacy'>Privacy policy</a></p></body></html>",
        headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

# The legal pages (/privacy, /terms, /legal, ...) live in routes_public.py.
