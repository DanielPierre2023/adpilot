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


def _payload(rec: dict, network: str):
    from .base import PostPayload
    from .media import public_url
    from .specs import resolve_format

    media = media_of(rec)
    jpeg = network == "instagram"
    items = [{"type": m.type, "url": public_url(m, jpeg=jpeg), "alt": m.alt or ""} for m in media]
    fmt = resolve_format(network, rec.get("format"), media)
    p = PostPayload(caption=rec.get("caption") or "", link=rec.get("link") or None, format=fmt,
                    scheduled_unix=_scheduled_unix(rec) if rec.get("_native") else None,
                    extra={k: rec[k] for k in ("ig_container", "ig_children", "poll_budget_s") if rec.get(k)})
    if len(items) == 1:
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
            for k in ("ig_container", "ig_children", "retry_after", "needs_connect", "code", "subcode"):
                if raw.get(k) is not None:
                    out[k] = raw[k]
        out["raw"] = {k: v for k, v in raw.items() if k in ("container", "already")}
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
