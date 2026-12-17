"""Platform publishers: turn a queued post record into a NetworkConnector call.

``publish_post(rec) -> dict`` is the callable the scheduler runs for each post. It
resolves the post's connection IN THE POST'S OWN ACCOUNT (``rec["accountId"]``) —
by ``connection_id`` when the post names one, else the account's primary
connection for the platform (Instagram falls back to a legacy Meta connection) —
builds a :class:`PostPayload` (own media becomes signed public URLs; Instagram
images are served as JPEG), and calls the registered connector.

The returned dict is ``PublishResult.to_dict()`` plus:

* ``error_kind``  auth | permission | rate | transient | permanent | pending
* ``needs_connect`` when no usable token exists (no network call is made)
* ``ig_container`` / ``ig_children`` for an Instagram container still processing

Gated on a connected token: nothing is ever posted until the user completed OAuth.
"""
from __future__ import annotations

from typing import Optional

from . import connections


def _http_post_form(url: str, data: dict, timeout: int = 30) -> dict:
    """POST form-encoded params (Graph API style) and return parsed JSON, raising
    with the API's own error message on failure (kept for older callers)."""
    import httpx

    r = httpx.post(url, data=data, timeout=timeout)
    try:
        payload = r.json()
    except Exception:
        payload = {}
    if r.status_code >= 400:
        msg = ((payload.get("error") or {}).get("message")) if isinstance(payload, dict) else None
        raise RuntimeError(f"HTTP {r.status_code}: {msg or (r.text or '')[:300]}")
    return payload if isinstance(payload, dict) else {}


def _scheduled_unix(rec: dict) -> Optional[int]:
    from .scheduler import _parse

    sf = rec.get("scheduled_for")
    if not sf:
        return None
    dt = _parse(sf)
    return int(dt.timestamp()) if dt else None


def media_of(rec: dict) -> list:
    """The post's media as MediaRef objects (legacy ``image`` included)."""
    from .media import MediaError, MediaRef, parse

    out = []
    for m in rec.get("media") or []:
        if isinstance(m, dict) and m.get("type"):
            out.append(MediaRef.from_dict(m))
    if not out and rec.get("image"):
        try:
            out.append(parse(rec["image"]))
        except MediaError:
            pass
    return out


_OWN_MEDIA_RE = None
_MEDIA_TTL = 2 * 24 * 3600          # long enough for a network to download or process it
_PULL_NETWORKS = ("meta", "facebook", "instagram")   # Graph downloads media: needs an absolute URL


def _media_url(url, account: str, *, jpeg: bool = False) -> Optional[str]:
    """A URL a network (or the upload loader) can use for the string ``url``.

    AdPilot's own media (``/gallery/<id>.png``, ``/video/file/<id>``, on this origin or
    relative) becomes a signed, expiring ``/m/<kind>/<id>`` URL, but only when the
    post's account may access that id (``gallery.can_access``): a post can never carry
    another workspace's media. An already signed ``/m/...`` URL is kept after the same
    check. External https URLs pass through unchanged (the upload loader fetches them
    through netguard). Anything else is dropped (None)."""
    import re
    from urllib.parse import urlparse

    global _OWN_MEDIA_RE
    if not url or not isinstance(url, str) or len(url) > 4096:
        return None
    if _OWN_MEDIA_RE is None:
        _OWN_MEDIA_RE = re.compile(r"^/(gallery|video/file)/([A-Za-z0-9_-]{8,128})(\.png|\.mp4)?$")
    from .. import gallery, media_urls

    p = urlparse(url.strip())
    own_host = not p.netloc
    if p.netloc:
        origin = media_urls.public_origin()
        own_host = bool(origin) and f"{p.scheme}://{p.netloc}".lower() == origin.lower()
    m = _OWN_MEDIA_RE.match(p.path or "") if own_host else None
    if m:
        kind = "video" if m.group(1) == "video/file" else ("jpeg" if jpeg else "image")
        if not gallery.can_access(m.group(2), account):
            return None
        path = media_urls.sign(m.group(2), kind, ttl=_MEDIA_TTL)
        try:
            return media_urls.absolute(path)
        except RuntimeError:            # no public origin: the upload loader still accepts the path
            return path
    if own_host and (p.path or "").startswith("/m/"):
        parts = (p.path or "").split("/")
        if len(parts) != 4 or not gallery.can_access(parts[3], account):
            return None
        return url.strip()
    if p.scheme == "https" and p.netloc:
        return url.strip()
    return None


def _ref_url(ref, account: str, network: str) -> Optional[str]:
    """The URL for a stored :class:`MediaRef` (own media re-checked against the
    post's account, then signed; Instagram images as JPEG)."""
    from .. import gallery, media_urls
    from .media import public_url

    if ref.media_id is not None and not gallery.can_access(ref.media_id, account):
        return None
    try:
        return public_url(ref, jpeg=network == "instagram")
    except RuntimeError:
        if network in _PULL_NETWORKS:
            raise                       # Graph cannot fetch a relative URL: a permanent error
        kind = "video" if ref.type == "video" else "image"
        return media_urls.sign(ref.media_id, kind, ttl=_MEDIA_TTL)


# post options that carry a media URL (Reddit's video poster, Pinterest's video cover)
_MEDIA_OPTIONS = ("video_poster_url", "cover_image_url")


def _item(m, account: str, network: str) -> Optional[dict]:
    """One ``media`` entry (a stored MediaRef dict, a ``{url, type, alt}`` dict or a
    bare URL string) as ``{type, url, alt}``, or None when it may not be used."""
    from .media import MediaRef

    if isinstance(m, dict) and m.get("media_id"):
        ref = MediaRef.from_dict({**m, "type": m.get("type") or "image"})
        u = _ref_url(ref, account, network)
        return {"type": ref.type, "url": u, "alt": ref.alt or ""} if u else None
    raw = m.get("url") if isinstance(m, dict) else m
    u = _media_url(raw, account, jpeg=network == "instagram")
    if not u:
        return None
    t = m.get("type") if isinstance(m, dict) else None
    if t not in ("image", "video"):
        t = "video" if ("/m/video/" in u or u.lower().split("?")[0].endswith((".mp4", ".mov"))) else "image"
    return {"type": t, "url": u, "alt": (m.get("alt") if isinstance(m, dict) else "") or ""}


def clean_options(options) -> dict:
    """Validate the flat, network-specific ``options`` of ``POST /publish`` (e.g.
    TikTok ``privacy_level``). Raises ``ValueError`` with a user-safe message.
    Keys are lowercase words, values scalars; ``poll_*`` runner tuning stays
    server-side and is dropped."""
    import re

    if not options:
        return {}
    if not isinstance(options, dict) or len(options) > 20:
        raise ValueError("options takes at most 20 settings")
    clean = {}
    for k, v in options.items():
        if not isinstance(k, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k):
            raise ValueError("option names are lowercase words")
        if k.startswith("poll_"):
            continue
        if isinstance(v, str):
            v = v[:500]
        elif v is not None and not isinstance(v, (bool, int, float)):
            raise ValueError(f"option {k} must be a single value")
        clean[k] = v
    return clean


def _payload(rec: dict, network: Optional[str] = None):
    """The :class:`PostPayload` for a stored post. Every own-media reference is
    checked against the post's OWN account at send time (defence in depth: the
    publish route already checked it when the post was queued)."""
    from .base import PostPayload
    from .media import MediaRef
    from .specs import resolve_format

    network = (network or rec.get("platform") or "").lower()
    account = rec.get("accountId") or "default"
    items = [i for i in (_item(m, account, network) for m in (rec.get("media") or [])[:35]) if i]
    image_url = _media_url(rec.get("image"), account, jpeg=network == "instagram") if rec.get("image") else None
    video_url = _media_url(rec.get("video"), account) if rec.get("video") else None
    refs = [MediaRef(type=i["type"]) for i in items] or \
        [MediaRef(type=t) for t, u in (("image", image_url), ("video", video_url)) if u]
    fmt = resolve_format(network, rec.get("format"), refs)
    opts = rec.get("options") if isinstance(rec.get("options"), dict) else {}
    extra = {k: v for k, v in opts.items() if not str(k).startswith("poll_")}
    for key in _MEDIA_OPTIONS:          # media references like any other: the post's OWN account
        if key in extra:
            u = _media_url(extra.pop(key), account)
            if u:
                extra[key] = u
    card = extra.get("link_card")
    if isinstance(card, dict):          # the link card's picture (the 1.91:1 rendition): same ownership check
        card = dict(card)
        pic = card.pop("picture", None)
        u = _media_url(pic, account) if pic else None
        if u:
            card["picture"] = u
        else:
            card.pop("picture_size", None)
        extra["link_card"] = card
    extra.update({k: rec[k] for k in ("ig_container", "ig_children", "poll_budget_s") if rec.get(k)})
    p = PostPayload(caption=rec.get("caption") or "", link=rec.get("link") or None, format=fmt,
                    image_url=image_url, video_url=video_url,
                    scheduled_unix=_scheduled_unix(rec) if rec.get("_native") else None, extra=extra)
    if len(items) == 1 and not (image_url or video_url):
        if items[0]["type"] == "video":
            p.video_url = items[0]["url"]
        else:
            p.image_url = items[0]["url"]
            p.extra["alt"] = items[0]["alt"]
    elif items:
        p.media_urls = items
    return p


def _via_connector(name: str):
    """A publisher built on a registered NetworkConnector."""
    def _pub(conn: dict, rec: dict) -> dict:
        from .base import Target, get

        token, target = conn.get("token"), conn.get("target")
        if not token or not target:
            return {"ok": False, "needs_connect": True, "error_kind": "auth", "error": "no token/target"}
        c = get(name)
        if c is None:
            return {"ok": False, "error_kind": "permanent", "error": f"{name} is not available"}
        try:
            payload = _payload(rec, name)
        except RuntimeError as e:          # ADPILOT_PUBLIC_ORIGIN missing: media can't be fetched
            return {"ok": False, "error_kind": "permanent", "error": str(e)[:200]}
        res = c.publish(Target(id=str(target), name=conn.get("name") or ""), token, payload)
        out = res.to_dict(platform=name)
        raw = res.raw or {}
        if not res.ok:
            out["error_kind"] = raw.get("error_kind") or "transient"
            out["retry"] = out["error_kind"] in ("rate", "transient", "pending")
            for k in ("ig_container", "ig_children", "retry_after", "needs_connect", "code", "subcode"):
                if raw.get(k) is not None:
                    out[k] = raw[k]
        out["raw"] = {k: v for k, v in raw.items()
                      if k in ("container", "already", "note", "first_comment", "link_card")}
        return out

    return _pub


def _publish_meta(conn: dict, rec: dict) -> dict:
    return _via_connector("meta")(conn, rec)


def _publish_instagram(conn: dict, rec: dict) -> dict:
    return _via_connector("instagram")(conn, rec)


def _publish_unsupported(conn: dict, rec: dict) -> dict:
    return {"ok": False, "error": "not_implemented", "error_kind": "permanent",
            "note": f"{rec.get('platform')} publishing not wired yet"}


_PUBLISHERS = {
    "meta": _publish_meta,
    "facebook": _publish_meta,
    "instagram": _publish_instagram,
}


def _resolve_connection(platform: str, account_id: Optional[str] = None,
                        connection_id: Optional[str] = None) -> Optional[dict]:
    """The connection that authorises this post. A post that names a connection uses
    exactly that one (in its own account); otherwise the primary connection for the
    platform. Instagram can ride on a legacy single-slot Meta connection."""
    platform = (platform or "").lower()
    if connection_id:
        conn = connections.get_by_id(connection_id, account_id)
        return conn if conn and (conn.get("platform") == platform or platform == "facebook") else None
    conn = connections.get_connection(platform, account_id)
    if not conn and platform in ("instagram", "facebook"):
        conn = connections.get_connection("meta", account_id)
    return conn


def publish_post(rec: dict) -> dict:
    """Publish one queued post (the scheduler's publisher callable)."""
    platform = (rec.get("platform") or "").lower()
    conn = _resolve_connection(platform, (rec.get("accountId") or "default"), rec.get("connection_id"))
    if not conn or not conn.get("token"):
        return {"ok": False, "needs_connect": True, "error_kind": "auth", "platform": platform,
                "error": f"{platform or 'platform'} not connected"}
    from .base import get as _connector

    c = _connector(platform)
    if c is not None and not c.is_approved():
        # partner-gated and not approved yet: no network call at all, not even the
        # token refresh below (it would POST to the network's token endpoint)
        return {"ok": False, "error_kind": "permanent", "code": "approval_required", "platform": platform,
                "error": c.approval_note or f"{c.display or platform} has not approved AdPilot's app yet"}
    # short-lived tokens (X 2 h, Google 1 h, TikTok 24 h) are refreshed right before use
    from .networks.tokens import ensure_fresh

    conn = ensure_fresh(conn, rec.get("accountId") or "default") or conn
    fn = _PUBLISHERS.get(platform)
    if fn is None:
        from .base import get

        fn = _via_connector(platform) if get(platform) is not None else _publish_unsupported
    res = fn(conn, rec)
    if isinstance(res, dict) and not res.get("ok") and res.get("error_kind") in ("auth", "permission") \
            and conn.get("id"):
        connections.mark_status(conn["id"], "needs_reconnect", res.get("error") or "",
                                rec.get("accountId") or "default")
    return res
