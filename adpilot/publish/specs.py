"""Organic-post limits per network, and the validator every publish request runs.

``validate(network, fmt, caption, media)`` returns a list of issues
``{"level": "error"|"warning", "code", "message"}``; any ``error`` blocks the post.
The studio uses ``public_specs()`` for its character counters and format pickers,
so the limits live in exactly one place.

A Facebook ``link`` post is one picture plus the website link: Facebook renders the
link card (domain, headline, description) and a button under the picture
(``publish/link_card.py``); photo posts never show a card.

Sources (checked 2026-12-11): Instagram Graph API "IG User Media" reference
(caption 2,200 chars / 30 hashtags / 20 mentions; feed image JPEG <= 8 MB, aspect
4:5 to 1.91:1; Reels 3 s to 15 min, <= 300 MB; Story video 3 to 60 s, <= 100 MB;
carousel <= 20 items, no Reels inside), Instagram content-publishing guide (JPEG
only), Pages API "Posts" guide (scheduled time between 10 minutes and 30 days out).
"""
from __future__ import annotations

import re
from typing import Optional

from .media import MediaRef

FORMATS = ("post", "link", "carousel", "reel", "story")
MB = 1024 * 1024

SPECS: dict = {
    "meta": {
        "label": "Facebook Page",
        "caption_max": 63206,
        "formats": ["post", "link", "carousel"],
        "carousel": {"min": 2, "max": 10, "types": ["image"]},
        "image_max_bytes": 10 * MB,
        "video_max_s": 240 * 60,
        "schedule_min_s": 10 * 60,
        "schedule_max_s": 30 * 24 * 3600,
        "media_required": False,
    },
    "instagram": {
        "label": "Instagram",
        "caption_max": 2200,
        "hashtags_max": 30,
        "mentions_max": 20,
        "formats": ["post", "carousel", "reel", "story"],
        "carousel": {"min": 2, "max": 20, "types": ["image", "video"]},
        "feed_aspect": [0.8, 1.91],
        "image_max_bytes": 8 * MB,
        "reel": {"min_s": 3, "max_s": 15 * 60, "max_bytes": 300 * MB},
        "story": {"min_s": 3, "max_s": 60, "max_bytes": 100 * MB},
        "media_required": True,
        "daily_limit": 100,
    },
    # caption limits for networks other tracks connect, so the counters work everywhere
    "linkedin": {"label": "LinkedIn", "caption_max": 3000, "formats": ["post"], "media_required": False},
    "tiktok": {"label": "TikTok", "caption_max": 2200, "formats": ["post"], "media_required": True},
    "x": {"label": "X", "caption_max": 280, "formats": ["post"], "media_required": False},
}

_HASHTAG = re.compile(r"(?<![\w&])#\w+", re.UNICODE)
_MENTION = re.compile(r"(?<![\w])@[\w.]+", re.UNICODE)


def _connector_spec(net: str) -> Optional[dict]:
    """The limits a registered connector publishes (``media_requirements()``), for
    networks beyond Meta (``publish/networks``); None when it has none."""
    if net in ("meta", "instagram", "facebook"):
        return None
    try:
        from .base import get

        c = get(net)
        req = c.media_requirements() if c is not None else None
    except Exception:
        return None
    if isinstance(req, dict) and req.get("label") and req.get("formats"):
        return req
    return None


def spec(network: str) -> dict:
    net = (network or "").lower()
    return _connector_spec(net) or SPECS.get(net, {"label": network, "caption_max": 2200,
                                                   "formats": ["post"], "media_required": False})


def public_specs() -> dict:
    out = {k: dict(v) for k, v in SPECS.items()}
    try:
        from .base import all_connectors

        for c in all_connectors():
            sp = _connector_spec(c.name)
            if sp:
                out[c.name] = dict(sp)
    except Exception:
        pass
    return out


def _err(code: str, msg: str) -> dict:
    return {"level": "error", "code": code, "message": msg}


def _warn(code: str, msg: str) -> dict:
    return {"level": "warning", "code": code, "message": msg}


def resolve_format(network: str, fmt: Optional[str], media: list[MediaRef]) -> str:
    """The format actually used: a multi-item 'post' becomes a carousel; a single
    video 'post' on Instagram is a Reel (IG publishes feed video as Reels); a Snapchat
    'post' is a Story (Snapchat has no feed post; a Spotlight is its 'reel')."""
    f = (fmt or "post").lower()
    if network == "snapchat" and f == "post":
        return "story"
    if f == "post" and len(media) > 1:
        f = "carousel"
    if f == "link" and (len(media) != 1 or media[0].type != "image"):
        f = "post" if len(media) <= 1 else "carousel"       # a link post is one picture + a link
    if network == "instagram" and f == "post" and len(media) == 1 and media[0].type == "video":
        f = "reel"
    return f


def validate(network: str, fmt: Optional[str], caption: str, media: list[MediaRef],
             *, link: Optional[str] = None) -> list[dict]:
    net = (network or "").lower()
    sp = spec(net)
    f = resolve_format(net, fmt, media)
    out: list[dict] = []
    caption = caption or ""
    if f not in FORMATS or f not in sp.get("formats", ["post"]):
        out.append(_err("format", f"{sp['label']} does not support {f} posts here"))
        return out
    cmax = sp.get("caption_max") or 0
    if f != "story" and cmax and len(caption) > cmax:
        out.append(_err("caption_length", f"{sp['label']} captions are limited to {cmax} characters "
                                          f"({len(caption)} now)"))
    if sp.get("hashtags_max") and len(_HASHTAG.findall(caption)) > sp["hashtags_max"]:
        out.append(_err("hashtags", f"{sp['label']} allows at most {sp['hashtags_max']} hashtags"))
    if sp.get("mentions_max") and len(_MENTION.findall(caption)) > sp["mentions_max"]:
        out.append(_err("mentions", f"{sp['label']} allows at most {sp['mentions_max']} @mentions"))
    if net == "instagram" and f == "story" and caption.strip():
        out.append(_warn("story_caption", "Instagram Stories do not show a caption"))
    if net == "instagram" and link:
        out.append(_warn("link", "Instagram does not make links in captions clickable"))
    if f == "link" and not link:
        out.append(_err("link_required", "a link post needs the website link (the card under the picture points at it)"))
    if not media:
        if sp.get("media_required") or f in ("carousel", "reel", "story"):
            out.append(_err("media_required", f"{sp['label']} {f} posts need an image or video"))
        elif not caption.strip() and not link:
            out.append(_err("empty", "add a caption, a link or media"))
        return out
    if f in ("post", "link", "reel", "story") and len(media) > 1:
        out.append(_err("too_many", f"a {f} takes one image or video"))
    if f == "carousel":
        c = sp.get("carousel") or {}
        if not (c.get("min", 2) <= len(media) <= c.get("max", 10)):
            out.append(_err("carousel_count", f"{sp['label']} carousels take {c.get('min', 2)} to "
                                              f"{c.get('max', 10)} items ({len(media)} now)"))
        bad = [m for m in media if m.type not in c.get("types", ["image"])]
        if bad:
            out.append(_err("carousel_type", f"{sp['label']} carousels take images only"))
    if f == "reel" and media[0].type != "video":
        out.append(_err("reel_video", "a Reel needs a video"))
    if "video" in (sp.get("requires") or []) and not any(m.type == "video" for m in media):
        out.append(_err("video_required", f"{sp['label']} posts need a video"))
    for m in media:
        out.extend(_check_item(net, sp, f, m))
    return out


def _check_item(net: str, sp: dict, f: str, m: MediaRef) -> list[dict]:
    out: list[dict] = []
    if m.type == "image":
        mx = sp.get("image_max_bytes")
        # own images go to Instagram re-encoded as JPEG at most 1440 px wide (/m/jpeg),
        # so the stored PNG's size says nothing about what Instagram receives
        transcoded = net == "instagram" and m.media_id is not None
        if mx and m.bytes and m.bytes > mx and not transcoded:
            out.append(_err("image_size", f"{sp['label']} images must be under {mx // MB} MB"))
        rng = sp.get("feed_aspect")
        if rng and f in ("post", "carousel") and m.aspect is not None:
            lo, hi = rng
            if not (lo - 0.01 <= m.aspect <= hi + 0.01):
                out.append(_err("aspect", f"{sp['label']} feed images must be between 4:5 and 1.91:1 "
                                          f"(this one is {m.width}x{m.height}); use a story or resize it"))
        if net == "instagram" and f == "story" and m.aspect is not None and abs(m.aspect - 9 / 16) > 0.05:
            out.append(_warn("story_aspect", "Stories look best at 9:16; this image will be letterboxed"))
        return out
    lim = sp.get(f) if f in ("reel", "story") else None
    if lim and m.duration is not None:
        if m.duration < lim["min_s"] or m.duration > lim["max_s"]:
            out.append(_err("duration", f"{sp['label']} {f} videos must be {lim['min_s']} s to "
                                        f"{_fmt_s(lim['max_s'])} long ({m.duration:.0f} s now)"))
    if lim and m.bytes and m.bytes > lim["max_bytes"]:
        out.append(_err("video_size", f"{sp['label']} {f} videos must be under {lim['max_bytes'] // MB} MB"))
    if net == "meta" and m.duration is not None and m.duration > sp.get("video_max_s", 1e9):
        out.append(_err("duration", "Facebook videos must be under 4 hours"))
    if net == "instagram" and f in ("reel", "story") and m.aspect is not None and abs(m.aspect - 9 / 16) > 0.05:
        out.append(_warn("video_aspect", f"{f.capitalize()}s look best at 9:16"))
    return out


def _fmt_s(s: int) -> str:
    return f"{s // 60} min" if s >= 120 else f"{s} s"


def errors(issues: list[dict]) -> list[dict]:
    return [i for i in issues if i.get("level") == "error"]
