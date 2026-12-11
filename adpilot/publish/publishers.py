"""Platform publishers.

Each publisher takes a queued post record and the resolved connection, and does
the real API call to post (or schedule) it. Everything is gated on a connected
token: with no token the publisher returns ``{ok: False, needs_connect: True}``
and makes no network call, so nothing is ever posted until the user has
completed OAuth. Instagram posts through the linked Meta (Facebook) connection,
which is how Meta's own Graph API works.

Only Meta is wired today; the others return ``not_implemented`` so the scheduler
records them cleanly instead of raising. Adding a platform = one ``_publish_*``
plus an entry in ``_PUBLISHERS``.
"""
from __future__ import annotations

from typing import Optional

from . import connections


def _http_post_form(url: str, data: dict, timeout: int = 30) -> dict:
    """POST form-encoded params (Graph API style) and return parsed JSON, raising
    with the API's own error message on failure so a failed post says why."""
    try:
        import httpx

        r = httpx.post(url, data=data, timeout=timeout)
        body, status = r.text, r.status_code
        payload = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    except ImportError:
        import requests

        r = requests.post(url, data=data, timeout=timeout)
        body, status = r.text, r.status_code
        try:
            payload = r.json()
        except Exception:
            payload = {}
    if status >= 400:
        msg = ((payload.get("error") or {}).get("message")) if isinstance(payload, dict) else None
        raise RuntimeError(f"HTTP {status}: {msg or (body or '')[:300]}")
    return payload if isinstance(payload, dict) else {}


def _scheduled_unix(rec: dict) -> Optional[int]:
    from .scheduler import _parse

    sf = rec.get("scheduled_for")
    if not sf:
        return None
    dt = _parse(sf)
    return int(dt.timestamp()) if dt else None


_OWN_MEDIA_RE = None
_MEDIA_TTL = 2 * 24 * 3600          # long enough for a network to download or process it


def _media_url(url, account: str, want: str = "image"):
    """A URL a network (or the upload loader) can use for ``url``.

    AdPilot's own media (``/gallery/<id>.png``, ``/video/file/<id>``, on this origin or
    relative) becomes a signed, expiring ``/m/<kind>/<id>`` URL, but only when the
    post's account may access that id (``gallery.can_access``): a post can never carry
    another workspace's media. External https URLs pass through unchanged (the loader
    fetches them through netguard). Anything else is dropped."""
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
        kind = "video" if m.group(1) == "video/file" else "image"
        if not gallery.can_access(m.group(2), account):
            return None
        path = media_urls.sign(m.group(2), kind, ttl=_MEDIA_TTL)
        try:
            return media_urls.absolute(path)
        except RuntimeError:            # no public origin: the upload loader still accepts the path
            return path
    if own_host and (p.path or "").startswith("/m/"):
        # already signed (verified again where it is used); still only the post's own
        # account may put this media on a network
        parts = (p.path or "").split("/")
        if len(parts) != 4 or not gallery.can_access(parts[3], account):
            return None
        return url.strip()
    if p.scheme == "https" and p.netloc:
        return url.strip()
    return None


_FORMATS = ("post", "reel", "short", "carousel", "story", "video")


def clean_extra(video=None, media=None, fmt=None, options=None) -> dict:
    """Validate the optional publish fields (``POST /publish``) into the post record's
    ``video`` / ``media`` / ``format`` / ``options``. Raises ``ValueError`` with a
    user-safe message. Options are flat: string keys, scalar values."""
    import re

    out: dict = {}
    if video:
        if not isinstance(video, str) or len(video) > 4096:
            raise ValueError("video must be a URL")
        out["video"] = video.strip()
    if media:
        if not isinstance(media, list) or len(media) > 35:
            raise ValueError("media takes at most 35 items")
        items = []
        for m in media:
            if isinstance(m, str):
                m = {"url": m}
            if not isinstance(m, dict) or not isinstance(m.get("url"), str) or len(m["url"]) > 4096:
                raise ValueError("each media item needs a url")
            t = m.get("type")
            if t not in (None, "image", "video"):
                raise ValueError("media type must be image or video")
            items.append({k: v for k, v in {"url": m["url"].strip(), "type": t,
                                            "alt": str(m.get("alt") or "")[:500]}.items() if v})
        out["media"] = items
    if fmt:
        if fmt not in _FORMATS:
            raise ValueError(f"format must be one of {', '.join(_FORMATS)}")
        out["format"] = fmt
    if options:
        if not isinstance(options, dict) or len(options) > 20:
            raise ValueError("options takes at most 20 settings")
        clean = {}
        for k, v in options.items():
            if not isinstance(k, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k):
                raise ValueError("option names are lowercase words")
            if k.startswith("poll_"):
                continue                 # runner tuning stays server-side
            if isinstance(v, str):
                v = v[:500]
            elif v is not None and not isinstance(v, (bool, int, float)):
                raise ValueError(f"option {k} must be a single value")
            clean[k] = v
        out["options"] = clean
    return out


def _payload(rec: dict):
    from .base import PostPayload

    account = (rec.get("accountId") or "default")
    media = []
    for m in (rec.get("media") or [])[:35]:
        u = _media_url(m.get("url") if isinstance(m, dict) else m, account)
        if u:
            media.append({"type": (m.get("type") if isinstance(m, dict) else None)
                          or ("video" if "/m/video/" in u or u.lower().split("?")[0].endswith((".mp4", ".mov"))
                              else "image"),
                          "url": u, "alt": (m.get("alt") if isinstance(m, dict) else "") or ""})
    opts = rec.get("options") if isinstance(rec.get("options"), dict) else {}
    return PostPayload(caption=rec.get("caption") or "", link=rec.get("link"),
                       image_url=_media_url(rec.get("image"), account),
                       video_url=_media_url(rec.get("video"), account),
                       media_urls=media, format=str(rec.get("format") or "post"),
                       scheduled_unix=_scheduled_unix(rec), extra=dict(opts))


def _via_connector(name: str):
    """A publisher for the scheduler built on a registered NetworkConnector."""
    def _pub(conn: dict, rec: dict) -> dict:
        from .base import Target, get

        token, target = conn.get("token"), conn.get("target")
        if not token or not target:
            return {"ok": False, "needs_connect": True, "error": "no token/target"}
        res = get(name).publish(Target(id=str(target), name=conn.get("name") or ""), token, _payload(rec))
        out = res.to_dict(platform=name)
        out.update(remote_id=res.remote_id)
        raw = res.raw or {}
        if not res.ok:
            # a classified failure from a networks/ connector: tell the scheduler whether
            # a later attempt can succeed (rate limit, outage, still processing)
            if raw.get("error_kind"):
                out["error_kind"] = raw["error_kind"]
                out["retry"] = raw["error_kind"] in ("rate", "transient", "pending")
            if raw.get("retry_after"):
                out["retry_after"] = raw["retry_after"]
            if raw.get("needs_connect"):
                out["needs_connect"] = True
        return out

    return _pub


def _publish_meta(conn: dict, rec: dict) -> dict:
    """Post to a Facebook Page (publish.meta.MetaConnector). Facebook schedules
    natively: a future-dated post is handed over with ``scheduled_publish_time``."""
    return _via_connector("meta")(conn, rec)


def _publish_unsupported(conn: dict, rec: dict) -> dict:
    return {"ok": False, "error": "not_implemented",
            "note": f"{rec.get('platform')} publishing not wired yet"}


# instagram publishes through the meta connection + a different Graph flow; for
# now it shares the gate and reports not_implemented past the token check.
_PUBLISHERS = {
    "meta": _publish_meta,
    "facebook": _publish_meta,
}


def _resolve_connection(platform: str, account_id: Optional[str] = None) -> Optional[dict]:
    """The connection that authorises this platform for this account. Instagram
    rides on the Meta connection (Graph API links an IG Business account to a Page)."""
    platform = (platform or "").lower()
    conn = connections.get_connection(platform, account_id)
    if not conn and platform in ("instagram", "facebook"):
        conn = connections.get_connection("meta", account_id)
    return conn


def publish_post(rec: dict) -> dict:
    """Publish one queued post. Gated on a connected token: returns
    ``needs_connect`` (no network) when the platform isn't connected yet. This is
    the callable the API wires into ``scheduler.process_due``."""
    platform = (rec.get("platform") or "").lower()
    # the post's own account (the runner has no request context); posts from before
    # tenant scoping belong to the default workspace
    conn = _resolve_connection(platform, (rec.get("accountId") or "default"))
    if not conn or not conn.get("token"):
        return {"ok": False, "needs_connect": True, "platform": platform,
                "error": f"{platform or 'platform'} not connected"}
    # short-lived tokens (X 2 h, Google 1 h, TikTok 24 h) are refreshed right before use
    from .networks.tokens import ensure_fresh

    conn = ensure_fresh(conn, rec.get("accountId") or "default") or conn
    fn = _PUBLISHERS.get(platform)
    if not fn:
        from .base import get as _registered

        if _registered(platform) is None:
            return _publish_unsupported(conn, rec)
        fn = _via_connector(platform)
    return fn(conn, rec)
