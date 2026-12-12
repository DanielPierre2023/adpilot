"""A radar scan for one brand: gather competitor ads, classify, store, compare."""
from __future__ import annotations

import logging
import time
from typing import Iterable, Optional

from . import ad_library, angles, sites

_log = logging.getLogger("adpilot.radar")

SCANS = "radar_scans"
MAX_SITES = 5


def _store():
    from ..store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(account_id)


def _rid(brand: str) -> str:
    from ..brand_memory import _rid as rid

    return rid(brand)


def collect(memory, *, countries: Iterable[str], extra_terms: str = "", include_sites: bool = True,
            max_ads: int = 60) -> dict:
    """Competitor ads from the Ad Library (when configured) and competitor sites."""
    ads: list[dict] = []
    errors: list[str] = []
    comps = list(memory.competitors or [])
    page_ids = [c.page_id for c in comps if c.page_id][:10]
    if ad_library.configured() and (page_ids or extra_terms or comps):
        queries = []
        if page_ids:
            queries.append({"page_ids": page_ids})
        if extra_terms:
            queries.append({"search_terms": extra_terms})
        if not queries:
            queries = [{"search_terms": c.name} for c in comps if not c.page_id][:3]
        for q in queries:
            try:
                ads += ad_library.search(countries=countries, max_ads=max_ads, **q)["ads"]
            except ad_library.AdLibraryError as e:
                errors.append(str(e))
                if e.status in (400, 429, 503) or e.code == 190:
                    break
    elif not ad_library.configured():
        # a platform state, not a fault of this scan: the studio shows its own banner from
        # the ``ad_library`` flag; the variable name belongs in the operator log only
        _log.info("radar: Meta Ad Library scan skipped — %s is not set on this platform", ad_library.TOKEN_ENV)
    if include_sites:
        for c in [c for c in comps if c.domain][:MAX_SITES]:
            try:
                rec = sites.safe_scan(c.domain, name=c.name)
            except Exception:
                rec = None
                errors.append(f"{c.domain}: not a public site")
            if rec:
                ads.append(rec)
    seen, uniq = set(), []
    for a in ads:
        if a.get("id") and a["id"] not in seen:
            seen.add(a["id"])
            uniq.append(a)
    return {"ads": uniq[:max_ads + MAX_SITES], "errors": errors[:10], "ad_library": ad_library.configured()}


def scan(account_id: Optional[str], brand: str, memory, *, countries: Iterable[str], router=None,
         extra_terms: str = "", include_sites: bool = True) -> dict:
    got = collect(memory, countries=countries, extra_terms=extra_terms, include_sites=include_sites)
    res = angles.cluster(got["ads"], router=router)
    rec = {"brand": _rid(brand), "ads": [_compact(a) for a in res["ads"]], "clusters": res["clusters"],
           "source": res["source"],
           "countries": sorted({str(c).upper() for c in countries})[:30], "errors": got["errors"],
           "scanned_at": int(time.time())}
    return _store().put_record(SCANS, _rid(brand), rec, _acct(account_id))


def _compact(ad: dict) -> dict:
    """Bound what one stored ad can weigh (the record store has a per-document limit)."""
    out = {}
    for k, v in ad.items():
        if isinstance(v, list):
            out[k] = [str(x)[:600] for x in v[:3]]
        elif isinstance(v, str):
            out[k] = v[:600]
        elif isinstance(v, (int, float, bool)) or v is None:
            out[k] = v
    return out


def last_scan(account_id: Optional[str], brand: str) -> Optional[dict]:
    rec = _store().get_record(SCANS, _rid(brand), _acct(account_id))
    if rec:
        # scans stored before the snapshot URL was rebuilt from the ad id may still hold
        # Meta's token-bearing ad_snapshot_url: redact it on the way out
        for ad in rec.get("ads") or []:
            if isinstance(ad, dict) and ad.get("snapshot_url"):
                ad["snapshot_url"] = (ad_library.public_ad_url(ad.get("id"))
                                      or ad_library.redact_url(ad["snapshot_url"]))
    return rec


def brand_variants(account_id: Optional[str], brand: str, limit: int = 200) -> list[dict]:
    try:
        sets = _store().list_adsets(brand, account_id=_acct(account_id))
    except Exception:
        return []
    out = []
    for s in sets[-30:]:
        for v in s.variants:
            out.append(v.model_dump(mode="json"))
    return out[-limit:]


def gaps(account_id: Optional[str], brand: str) -> dict:
    sc = last_scan(account_id, brand) or {"ads": []}
    mine = angles.brand_items(brand_variants(account_id, brand))
    return {"matrix": angles.gap_matrix(sc.get("ads") or [], mine), "scanned_at": sc.get("scanned_at")}


def find_ad(account_id: Optional[str], brand: str, ad_id: str) -> Optional[dict]:
    sc = last_scan(account_id, brand) or {}
    return next((a for a in sc.get("ads") or [] if a.get("id") == ad_id), None)
