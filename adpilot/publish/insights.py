"""Account insights for the scorecard: followers, recent posts and their interactions,
read from each connected network with the token the workspace already holds.

Nothing new is asked of the user: a connection made to publish carries, on most
networks, the permission to read the account's own figures.

| network | followers | posts + interactions | permission |
| --- | --- | --- | --- |
| Facebook Page | ``GET /PAGE?fields=followers_count`` | ``GET /PAGE/posts`` with reactions, comments, shares | ``pages_read_engagement`` (held) |
| Instagram | ``GET /IG?fields=followers_count`` | ``GET /IG/media`` with like_count, comments_count | ``instagram_basic`` (held) |
| YouTube | ``channels?mine=true`` subscriberCount | uploads playlist → ``videos?part=statistics`` | ``youtube.readonly`` (held) |
| LinkedIn page | ``networkSizes`` | ``organizationalEntityShareStatistics`` (impressions, reactions, comments, reposts, clicks); ``posts?q=author`` for the count | ``r_organization_admin`` (held); the post list needs ``r_organization_social`` |
| Pinterest | ``user_account`` follower_count | ``user_account/analytics`` ENGAGEMENT + IMPRESSION; ``pins`` for the count | ``user_accounts:read``, ``pins:read`` (held) |
| Threads | ``threads_insights?metric=followers_count`` | ``/me/threads`` + per-post insights | ``threads_manage_insights`` (NOT requested at connect: the count of posts still comes back) |
| TikTok | ``user/info`` follower_count | ``video/list`` with like, comment, share, view counts | ``user.info.stats`` + ``video.list`` (NOT requested at connect) |
| X | ``users/me`` public_metrics | ``users/ID/tweets`` public_metrics | the free API tier returns the account but not the posts |

A reading is ``{available, reason, followers, posts_28d, posts_per_week,
interactions_per_post, denominator_per_post, interactions_28d, denominator_28d, name,
fetched_at}``; ``reason`` is one of ``permission`` (the token lacks the scope; the UI
offers the manual figures instead), ``plan`` (the network's API tier), ``no_insights``
(the network exposes none here), ``no_token``, ``error``. ``missing_permission`` names
the scope. The sample is the last 25 posts (90 days at most) for the per-post rate and
the last 28 days for cadence. Every call goes through the connector's own host-pinned
HTTP client, nothing is logged, and a failure never raises: the scorecard shows what
it could read and says why the rest is missing.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional
from urllib.parse import quote

_log = logging.getLogger("adpilot.publish.insights")

DAYS = 28
SAMPLE = 25
SAMPLE_MAX_AGE_D = 90
NO_INSIGHTS = ("google_business", "reddit", "snapchat")
# the scope each network needs for the figures it does not return with a publish token
NEEDS = {"tiktok": "user.info.stats, video.list", "threads": "threads_manage_insights",
         "linkedin_posts": "r_organization_social", "x": "a paid X API tier"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(ts) -> Optional[datetime]:
    """ISO 8601 (Graph's ``+0000``, Google's ``Z``), epoch seconds or ms → aware datetime."""
    if ts in (None, ""):
        return None
    if isinstance(ts, (int, float)):
        v = float(ts)
        if v > 1e12:
            v /= 1000.0
        return datetime.fromtimestamp(v, tz=timezone.utc)
    s = str(ts).strip()
    if s.isdigit():
        return _parse(int(s))
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if len(s) >= 5 and s[-5] in "+-" and s[-3] != ":":
        s = s[:-2] + ":" + s[-2:]
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _n(v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if f == f and f > 0 else 0.0


def _blank(platform: str, **kw) -> dict:
    out = {"platform": platform, "available": False, "reason": None, "missing_permission": None,
           "followers": None, "name": None, "posts_28d": None, "posts_per_week": None,
           "interactions_per_post": None, "denominator_per_post": None, "interactions_28d": None,
           "denominator_28d": None, "sample": 0, "fetched_at": _now_iso()}
    out.update(kw)
    return out


def summarize(posts: list[dict], now: Optional[datetime] = None) -> dict:
    """``posts``: ``{at, interactions, denominator?}`` (denominator = views or impressions
    of that post). Cadence over the last 28 days, the per-post rate over the sample."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=DAYS)
    oldest = now - timedelta(days=SAMPLE_MAX_AGE_D)
    rows = []
    for p in posts:
        at = p.get("at") if isinstance(p.get("at"), datetime) else _parse(p.get("at"))
        rows.append({"at": at, "interactions": _n(p.get("interactions")), "denominator": _n(p.get("denominator")),
                     "has_inter": p.get("interactions") is not None, "has_denom": p.get("denominator") is not None})
    rows.sort(key=lambda r: r["at"] or oldest, reverse=True)
    recent = [r for r in rows if r["at"] and r["at"] >= since]
    sample = [r for r in rows if (r["at"] is None or r["at"] >= oldest)][:SAMPLE]
    out = {"posts_28d": len(recent), "posts_per_week": round(len(recent) / (DAYS / 7), 2), "sample": len(sample),
           "interactions_per_post": None, "denominator_per_post": None,
           "interactions_28d": None, "denominator_28d": None}
    with_i = [r for r in sample if r["has_inter"]]
    if with_i:
        out["interactions_per_post"] = round(sum(r["interactions"] for r in with_i) / len(with_i), 2)
        out["interactions_28d"] = round(sum(r["interactions"] for r in recent if r["has_inter"]), 1)
    with_d = [r for r in sample if r["has_denom"]]
    if with_d:
        out["denominator_per_post"] = round(sum(r["denominator"] for r in with_d) / len(with_d), 1)
        out["denominator_28d"] = round(sum(r["denominator"] for r in recent if r["has_denom"]), 1)
    return out


def _is_permission(e: Exception) -> bool:
    kind = getattr(e, "kind", "")
    code = str(getattr(e, "code", "") or "")
    msg = str(e).lower()
    return kind in ("permission", "auth") or code in ("10", "200", "scope_not_authorized", "403") or \
        "permission" in msg or "scope" in msg or "not authorized" in msg or "forbidden" in msg


# --------------------------------------------------------------------------- #
# Meta: Facebook Page and Instagram professional account
# --------------------------------------------------------------------------- #
def _meta_page(conn: dict, now: datetime) -> dict:
    from . import graph

    page, token = str(conn.get("target") or ""), conn.get("token")
    out = _blank("meta")
    me = graph.get(page, token, fields="followers_count,fan_count,name")
    out["followers"] = int(_n(me.get("followers_count") or me.get("fan_count")))
    out["name"] = me.get("name") or conn.get("name")
    fields = "created_time,shares,reactions.summary(total_count),comments.summary(total_count)"
    try:
        feed = graph.get(f"{page}/posts", token, fields=fields, limit=SAMPLE)
    except graph.GraphError as e:
        if not _is_permission(e):
            raise
        feed = graph.get(f"{page}/posts", token, fields="created_time,shares,reactions.summary(total_count)",
                         limit=SAMPLE)
    posts = []
    for p in feed.get("data") or []:
        react = ((p.get("reactions") or {}).get("summary") or {}).get("total_count")
        comm = ((p.get("comments") or {}).get("summary") or {}).get("total_count")
        shares = (p.get("shares") or {}).get("count")
        posts.append({"at": p.get("created_time"), "interactions": _n(react) + _n(comm) + _n(shares)})
    out.update(summarize(posts, now))
    out["available"] = True
    return out


def _instagram(conn: dict, now: datetime) -> dict:
    from . import graph

    ig, token = str(conn.get("target") or ""), conn.get("token")
    out = _blank("instagram")
    me = graph.get(ig, token, fields="followers_count,media_count,username,name")
    out["followers"] = int(_n(me.get("followers_count")))
    out["name"] = me.get("username") or me.get("name") or conn.get("name")
    media = graph.get(f"{ig}/media", token, fields="like_count,comments_count,timestamp,media_type,media_product_type",
                      limit=SAMPLE)
    posts = [{"at": m.get("timestamp"), "interactions": _n(m.get("like_count")) + _n(m.get("comments_count"))}
             for m in media.get("data") or []]
    out.update(summarize(posts, now))
    out["available"] = True
    return out


# --------------------------------------------------------------------------- #
# OAuth connectors (host-pinned HTTP through the connector itself)
# --------------------------------------------------------------------------- #
def _get(c, url: str, token: str, **params) -> dict:
    return c._check(c.http.request("GET", url, params=params or None, headers=c._auth(token)))


def _youtube(c, conn: dict, now: datetime) -> dict:
    from .networks.youtube import API

    token = conn["token"]
    out = _blank("youtube")
    ch = _get(c, f"{API}/channels", token, part="statistics,contentDetails,snippet", mine="true")
    items = ch.get("items") or []
    if not items:
        return _blank("youtube", reason="error", available=False)
    st = items[0].get("statistics") or {}
    out["followers"] = None if st.get("hiddenSubscriberCount") else int(_n(st.get("subscriberCount")))
    out["name"] = ((items[0].get("snippet") or {}).get("title")) or conn.get("name")
    uploads = (((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads"))
    posts: list[dict] = []
    if uploads:
        pl = _get(c, f"{API}/playlistItems", token, part="contentDetails", playlistId=uploads, maxResults=SAMPLE)
        ids = [(i.get("contentDetails") or {}).get("videoId") for i in pl.get("items") or []]
        when = {(i.get("contentDetails") or {}).get("videoId"): (i.get("contentDetails") or {}).get("videoPublishedAt")
                for i in pl.get("items") or []}
        ids = [v for v in ids if v]
        if ids:
            vs = _get(c, f"{API}/videos", token, part="statistics", id=",".join(ids))
            for v in vs.get("items") or []:
                s = v.get("statistics") or {}
                posts.append({"at": when.get(v.get("id")), "interactions": _n(s.get("likeCount")) + _n(s.get("commentCount")),
                              "denominator": _n(s.get("viewCount"))})
    out.update(summarize(posts, now))
    out["available"] = True
    return out


def _tiktok(c, conn: dict, now: datetime) -> dict:
    from .networks.tiktok import API

    token = conn["token"]
    out = _blank("tiktok")
    resp = c.http.request("GET", f"{API}/user/info/", params={"fields": "follower_count,likes_count,video_count,display_name"},
                          headers={"Authorization": f"Bearer {token}"})
    from .networks._common import json_of

    d = json_of(resp)
    err = d.get("error") if isinstance(d.get("error"), dict) else {}
    if resp.status_code >= 400 or (err.get("code") and err.get("code") != "ok"):
        if str(err.get("code")) == "scope_not_authorized" or resp.status_code == 403:
            return _blank("tiktok", reason="permission", missing_permission=NEEDS["tiktok"])
        raise RuntimeError(str(err.get("message") or f"HTTP {resp.status_code}")[:200])
    user = (d.get("data") or {}).get("user") or {}
    out["followers"] = int(_n(user.get("follower_count")))
    out["name"] = user.get("display_name") or conn.get("name")
    # video.list is a POST with the fields in the query string
    resp = c.http.request("POST", f"{API}/video/list/", params={"fields": "id,create_time,like_count,comment_count,share_count,view_count"},
                          json={"max_count": 20}, headers={"Authorization": f"Bearer {token}",
                                                           "Content-Type": "application/json; charset=UTF-8"})
    d = json_of(resp)
    err = d.get("error") if isinstance(d.get("error"), dict) else {}
    if resp.status_code >= 400 or (err.get("code") and err.get("code") != "ok"):
        out.update({"available": True, "reason": "permission", "missing_permission": "video.list"})
        return out
    posts = [{"at": v.get("create_time"), "denominator": _n(v.get("view_count")),
              "interactions": _n(v.get("like_count")) + _n(v.get("comment_count")) + _n(v.get("share_count"))}
             for v in (d.get("data") or {}).get("videos") or []]
    out.update(summarize(posts, now))
    out["available"] = True
    return out


def _pinterest(c, conn: dict, now: datetime) -> dict:
    from .networks.pinterest import API

    token = conn["token"]
    out = _blank("pinterest")
    me = _get(c, f"{API}/user_account", token)
    out["followers"] = int(_n(me.get("follower_count")))
    out["name"] = me.get("username") or me.get("business_name") or conn.get("name")
    since = (now - timedelta(days=DAYS)).date().isoformat()
    until = now.date().isoformat()
    inter = denom = None
    try:
        an = _get(c, f"{API}/user_account/analytics", token, start_date=since, end_date=until,
                  metric_types="ENGAGEMENT,IMPRESSION")
        summ = ((an.get("all") or {}).get("summary_metrics") or {})
        inter, denom = _n(summ.get("ENGAGEMENT")), _n(summ.get("IMPRESSION"))
    except Exception as e:                       # analytics is optional: the card still gets followers + cadence
        _log.info("pinterest analytics unavailable: %s", type(e).__name__)
    pins = _get(c, f"{API}/pins", token, page_size=SAMPLE)
    posts = [{"at": p.get("created_at")} for p in pins.get("items") or []]
    out.update(summarize(posts, now))
    if inter is not None:
        n = max(out["posts_28d"] or 0, 1)
        out.update({"interactions_28d": inter, "denominator_28d": denom,
                    "interactions_per_post": round(inter / n, 2), "denominator_per_post": round(denom / n, 1) if denom else None})
    out["available"] = True
    return out


def _threads(c, conn: dict, now: datetime) -> dict:
    from .networks.threads import API

    token, uid = conn["token"], str(conn.get("target") or "me")
    out = _blank("threads")
    out["name"] = conn.get("username") or conn.get("name")
    feed = _get(c, f"{API}/{quote(uid)}/threads", token, fields="id,timestamp", limit=SAMPLE)
    items = feed.get("data") or []
    posts = [{"at": t.get("timestamp")} for t in items]
    try:
        fi = _get(c, f"{API}/{quote(uid)}/threads_insights", token, metric="followers_count")
        row = (fi.get("data") or [{}])[0]
        out["followers"] = int(_n((row.get("total_value") or {}).get("value") or (row.get("values") or [{}])[-1].get("value")))
    except Exception as e:
        if _is_permission(e):
            out.update(summarize(posts, now))
            out.update({"available": True, "reason": "permission", "missing_permission": NEEDS["threads"]})
            return out
        raise
    for t, p in list(zip(items, posts))[:10]:
        try:
            ins = _get(c, f"{API}/{quote(str(t.get('id')))}/insights", token, metric="views,likes,replies,reposts,quotes")
        except Exception:
            break
        vals = {d.get("name"): _n((d.get("values") or [{}])[0].get("value")) for d in ins.get("data") or []}
        p["denominator"] = vals.get("views")
        p["interactions"] = sum(vals.get(k, 0.0) for k in ("likes", "replies", "reposts", "quotes"))
    out.update(summarize(posts, now))
    out["available"] = True
    return out


def _linkedin(c, conn: dict, now: datetime) -> dict:
    from .networks._common import json_of
    from .networks.linkedin import API

    token, urn = conn["token"], str(conn.get("target") or "")
    out = _blank("linkedin")
    out["name"] = conn.get("name")
    ns = json_of(c._call("GET", f"{API}/networkSizes/{quote(urn, safe='')}?edgeType=COMPANY_FOLLOWED_BY_MEMBER", token))
    out["followers"] = int(_n(ns.get("firstDegreeSize")))
    start, end = int((now - timedelta(days=DAYS)).timestamp() * 1000), int(now.timestamp() * 1000)
    url = (f"{API}/organizationalEntityShareStatistics?q=organizationalEntity&organizationalEntity={quote(urn, safe='')}"
           f"&timeIntervals=(timeRange:(start:{start},end:{end}),timeGranularityType:DAY)")
    st = json_of(c._call("GET", url, token))
    inter = imp = 0.0
    for el in st.get("elements") or []:
        t = el.get("totalShareStatistics") or {}
        inter += _n(t.get("likeCount")) + _n(t.get("commentCount")) + _n(t.get("shareCount")) + _n(t.get("clickCount"))
        imp += _n(t.get("impressionCount"))
    posts: list[dict] = []
    try:
        pl = json_of(c._call("GET", f"{API}/posts?author={quote(urn, safe='')}&q=author&count={SAMPLE}&sortBy=LAST_MODIFIED",
                             token, headers={"X-RestLi-Method": "FINDER"}))
        posts = [{"at": p.get("publishedAt") or p.get("createdAt")} for p in pl.get("elements") or []]
    except Exception as e:
        if not _is_permission(e):
            raise
        out["missing_permission"] = NEEDS["linkedin_posts"]
    out.update(summarize(posts, now))
    n = max(out["posts_28d"] or 0, 1)
    out.update({"interactions_28d": inter, "denominator_28d": imp,
                "interactions_per_post": round(inter / n, 2), "denominator_per_post": round(imp / n, 1) if imp else None})
    if not posts:
        out["posts_28d"] = out["posts_per_week"] = None
    out["available"] = True
    return out


def _x(c, conn: dict, now: datetime) -> dict:
    from .networks.x import API

    token = conn["token"]
    out = _blank("x")
    me = _get(c, f"{API}/users/me", token, **{"user.fields": "public_metrics,username"})
    d = me.get("data") or {}
    out["followers"] = int(_n((d.get("public_metrics") or {}).get("followers_count")))
    out["name"] = d.get("username") or conn.get("name")
    try:
        tw = _get(c, f"{API}/users/{quote(str(d.get('id') or ''))}/tweets", token, max_results=SAMPLE,
                  **{"tweet.fields": "public_metrics,created_at", "exclude": "replies,retweets"})
    except Exception as e:
        if _is_permission(e) or getattr(e, "status", None) in (402, 403, 429):
            out.update({"available": True, "reason": "plan", "missing_permission": NEEDS["x"]})
            return out
        raise
    posts = []
    for t in tw.get("data") or []:
        m = t.get("public_metrics") or {}
        posts.append({"at": t.get("created_at"), "interactions": _n(m.get("like_count")) + _n(m.get("retweet_count")),
                      "denominator": _n(m.get("impression_count")) or None})
    out.update(summarize(posts, now))
    out["available"] = True
    return out


_READERS: dict[str, str] = {"youtube": "_youtube", "google": "_youtube", "tiktok": "_tiktok", "pinterest": "_pinterest",
                            "threads": "_threads", "linkedin": "_linkedin", "x": "_x"}


def read(conn: dict, account_id: Optional[str] = None, *, now: Optional[datetime] = None) -> dict:
    """The account's figures for the scorecard; never raises."""
    now = now or datetime.now(timezone.utc)
    plat = str(conn.get("platform") or "").lower()
    if plat in NO_INSIGHTS:
        return _blank(plat, reason="no_insights", name=conn.get("name"))
    if not conn.get("token"):
        return _blank(plat, reason="no_token", name=conn.get("name"))
    try:
        if plat == "meta":
            return _meta_page(conn, now)
        if plat == "instagram":
            return _instagram(conn, now)
        from . import base
        from .networks.tokens import ensure_fresh

        c = base.get(plat)
        reader: Optional[Callable] = globals().get(_READERS.get(plat, ""))
        if c is None or reader is None:
            return _blank(plat, reason="no_insights", name=conn.get("name"))
        fresh = ensure_fresh(conn, account_id) or conn
        return reader(c, fresh, now)
    except Exception as e:
        kind = "permission" if _is_permission(e) else "error"
        _log.info("insights %s unavailable: %s", plat, type(e).__name__)
        return _blank(plat, reason=kind, name=conn.get("name"),
                      missing_permission=NEEDS.get(plat) if kind == "permission" else None,
                      error=str(e)[:160])


__all__ = ["read", "summarize", "DAYS", "SAMPLE", "NEEDS", "NO_INSIGHTS"]
