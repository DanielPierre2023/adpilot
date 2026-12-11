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


def _payload(rec: dict):
    from .base import PostPayload

    return PostPayload(caption=rec.get("caption") or "", link=rec.get("link"), image_url=rec.get("image"),
                       scheduled_unix=_scheduled_unix(rec))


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
