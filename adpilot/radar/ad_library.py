"""Meta Ad Library API client (``GET /<version>/ads_archive``).

The token comes from ``ADPILOT_META_AD_LIBRARY_TOKEN`` (a user access token of an
identity-verified Meta account that accepted the Ad Library API terms) and is sent in
the ``Authorization`` header, never in the URL. Pagination uses the ``after`` cursor
(the ``next`` URL Meta returns is not followed, so no token-bearing URL is built or
logged). Meta's ``ad_snapshot_url`` carries the caller's ``access_token`` in its query
string, so it is never stored or shown: :func:`public_ad_url` builds the token-free
public Ad Library link from the ad id instead. Outside political/issue ads, the API returns only ads delivered to the EU/UK,
so ``ad_reached_countries`` must name EU/UK markets.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Iterable, Optional

from .. import meta_graph

_log = logging.getLogger("adpilot.radar")

TOKEN_ENV = "ADPILOT_META_AD_LIBRARY_TOKEN"
FIELDS = ("id", "page_id", "page_name", "ad_creative_bodies", "ad_creative_link_titles",
          "ad_creative_link_descriptions", "ad_creative_link_captions", "ad_delivery_start_time",
          "ad_delivery_stop_time", "ad_snapshot_url", "publisher_platforms", "languages", "eu_total_reach")
_COUNTRY = re.compile(r"^[A-Z]{2}$")
_PAGE_ID = re.compile(r"^\d{1,25}$")
_CURSOR = re.compile(r"^[A-Za-z0-9_=-]{1,512}$")
MAX_ADS = 200
_AD_ID = re.compile(r"^\d{1,25}$")


def public_ad_url(ad_id: str) -> str:
    """The public Ad Library page of one ad (no token; '' for a non-numeric id)."""
    ad_id = str(ad_id or "").strip()
    return f"https://www.facebook.com/ads/library/?id={ad_id}" if _AD_ID.match(ad_id) else ""


def redact_url(url: str) -> str:
    """``url`` with any ``access_token`` / ``token`` query parameter removed."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    try:
        p = urlsplit(str(url or ""))
        q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if k.lower() not in ("access_token", "token")]
        return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), p.fragment))
    except ValueError:
        return ""


class AdLibraryError(RuntimeError):
    def __init__(self, message: str, code: Optional[int] = None, status: int = 502):
        super().__init__(message)
        self.code, self.status = code, status


def configured() -> bool:
    return bool((os.environ.get(TOKEN_ENV) or "").strip())


def _token() -> str:
    tok = (os.environ.get(TOKEN_ENV) or "").strip()
    if not tok:
        raise AdLibraryError("the Meta Ad Library API is not configured", status=503)
    return tok


def build_params(*, countries: Iterable[str], search_terms: str = "", page_ids: Iterable[str] = (),
                 active_status: str = "ACTIVE", languages: Iterable[str] = (), limit: int = 50,
                 after: Optional[str] = None) -> dict:
    cs = sorted({str(c).upper().replace("UK", "GB") for c in countries or () if c})
    cs = [c for c in cs if _COUNTRY.match(c)]
    if not cs:
        raise AdLibraryError("ad_reached_countries is required (EU/UK country codes)", status=400)
    pids = [str(p) for p in page_ids or () if _PAGE_ID.match(str(p))][:10]
    terms = re.sub(r"\s+", " ", str(search_terms or "")).strip()[:100]
    if not pids and not terms:
        raise AdLibraryError("give search terms or page ids", status=400)
    params = {
        "ad_reached_countries": "[" + ",".join(f"'{c}'" for c in cs) + "]",
        "ad_type": "ALL",
        "ad_active_status": active_status if active_status in ("ACTIVE", "INACTIVE", "ALL") else "ACTIVE",
        "fields": ",".join(FIELDS),
        "limit": max(1, min(100, int(limit))),
    }
    if pids:
        params["search_page_ids"] = "[" + ",".join(pids) + "]"
    if terms:
        params["search_terms"] = terms
    langs = [str(x).lower() for x in languages or () if re.match(r"^[a-zA-Z]{2}$", str(x))]
    if langs:
        params["languages"] = "[" + ",".join(f"'{x}'" for x in langs) + "]"
    if after and _CURSOR.match(after):
        params["after"] = after
    return params


def _get(params: dict) -> dict:
    import httpx

    url = f"{meta_graph.graph_base()}/ads_archive"
    try:
        r = httpx.get(url, params=params, headers={"Authorization": f"Bearer {_token()}"}, timeout=30)
    except httpx.HTTPError as e:
        raise AdLibraryError(f"Ad Library request failed: {type(e).__name__}") from None
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
        err = (data or {}).get("error") or {}
        code = err.get("code")
        msg = str(err.get("message") or f"HTTP {r.status_code}")[:300]
        if code in (190,):
            raise AdLibraryError("the Ad Library token is invalid or expired", code, 502)
        if code in (613, 4, 17, 32):
            raise AdLibraryError("Ad Library rate limit reached; try again later", code, 429)
        if code == 2500 or code == 100:
            raise AdLibraryError(f"Ad Library rejected the query: {msg}", code, 400)
        raise AdLibraryError(f"Ad Library error: {msg}", code, 502)
    return data if isinstance(data, dict) else {}


def _norm(ad: dict) -> dict:
    def lst(k):
        v = ad.get(k) or []
        return [str(x)[:2000] for x in v if x][:10] if isinstance(v, list) else []

    return {
        "id": str(ad.get("id") or "")[:40],
        "page_id": str(ad.get("page_id") or "")[:40],
        "page_name": str(ad.get("page_name") or "")[:200],
        "bodies": lst("ad_creative_bodies"),
        "titles": lst("ad_creative_link_titles"),
        "descriptions": lst("ad_creative_link_descriptions"),
        "captions": lst("ad_creative_link_captions"),
        "start": str(ad.get("ad_delivery_start_time") or "")[:40],
        "stop": str(ad.get("ad_delivery_stop_time") or "")[:40],
        # never Meta's ad_snapshot_url: it embeds the access token
        "snapshot_url": public_ad_url(ad.get("id")),
        "platforms": lst("publisher_platforms"),
        "languages": lst("languages"),
        "eu_reach": ad.get("eu_total_reach") if isinstance(ad.get("eu_total_reach"), int) else None,
        "source": "meta_ad_library",
    }


def search(*, countries: Iterable[str], search_terms: str = "", page_ids: Iterable[str] = (),
           active_status: str = "ACTIVE", languages: Iterable[str] = (), max_ads: int = 50) -> dict:
    """Up to ``max_ads`` ads (cursor-paged). Returns ``{"ads": [...], "after": cursor|None}``."""
    max_ads = max(1, min(MAX_ADS, int(max_ads)))
    ads: list[dict] = []
    after = None
    while len(ads) < max_ads:
        params = build_params(countries=countries, search_terms=search_terms, page_ids=page_ids,
                              active_status=active_status, languages=languages,
                              limit=min(100, max_ads - len(ads)), after=after)
        data = _get(params)
        page = [_norm(a) for a in data.get("data") or [] if isinstance(a, dict)]
        ads += page
        paging = data.get("paging") or {}
        after = (paging.get("cursors") or {}).get("after") if paging.get("next") else None
        if not page or not after:
            break
    return {"ads": ads[:max_ads], "after": after}


def ad_text(ad: dict) -> str:
    parts = (ad.get("titles") or [])[:1] + (ad.get("bodies") or [])[:1] + (ad.get("descriptions") or [])[:1]
    return "\n".join(p for p in parts if p)
