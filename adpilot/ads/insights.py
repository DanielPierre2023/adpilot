"""Insights ingestion, creative-level reporting and fatigue detection.

The job ``ads.insights.sync`` (one per account, re-queued every ``SYNC_EVERY_S``)
reads Meta Insights for every launched campaign of the account with the account's own
token (read scope ``ads_read``) and stores one row per ad and day in ``ad_insights``::

    ad_insights/<campaignId>.<adId>.<YYYY-MM-DD>
      {campaignId, adId, adsetId, date, impressions, reach, frequency, clicks, spend,
       conversions, revenue, currency, brand, clientId, platform}

Per ad it then computes 7-day metrics and fatigue (see ``detect``), writes them on the
campaign record, enforces the monthly spend cap (pauses the account's active campaigns
when this month's spend reached it) and hands fatigued ads to the closed loop
(``adpilot/ads/loop.py``).
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from .. import jobs

INSIGHTS = "ad_insights"
JOB = "ads.insights.sync"
SYNC_EVERY_S = 6 * 3600
SYNC_ACTIVE_S = 3600          # while a campaign is active (the monthly cap is checked each sync)
log = logging.getLogger("adpilot.ads.insights")


def _store():
    from ..store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


# --------------------------------------------------------------------------- #
# Fatigue
# --------------------------------------------------------------------------- #
def _sum(rows: list, key: str) -> float:
    return sum(float(r.get(key) or 0) for r in rows)


def detect(daily: list, frequency: float, thresholds: dict) -> list:
    """Fatigue reasons for one ad from its daily rows (any order) and its window
    frequency. Empty list = healthy.

    * ``frequency``: the 7-day frequency reached ``thresholds['frequency']``;
    * ``ctr_decay``: CTR of the last 3 days fell by ``ctrDrop`` (fraction) versus the
      earlier days (each side needs >= 1000 impressions);
    * ``cpa_rise``: cost per conversion of the last 3 days rose by ``cpaRise`` versus
      the earlier days (each side needs >= 3 conversions).
    """
    out = []
    if frequency and frequency >= float(thresholds.get("frequency", 3.5)):
        out.append("frequency")
    rows = sorted((r for r in daily if r.get("date")), key=lambda r: r["date"])
    if len(rows) < 4:
        return out
    early, recent = rows[:-3], rows[-3:]
    ei, ri = _sum(early, "impressions"), _sum(recent, "impressions")
    if ei >= 1000 and ri >= 1000:
        ectr, rctr = _sum(early, "clicks") / ei, _sum(recent, "clicks") / ri
        if ectr > 0 and (1 - rctr / ectr) >= float(thresholds.get("ctrDrop", 0.30)):
            out.append("ctr_decay")
    ec, rc = _sum(early, "conversions"), _sum(recent, "conversions")
    if ec >= 3 and rc >= 3:
        ecpa, rcpa = _sum(early, "spend") / ec, _sum(recent, "spend") / rc
        if ecpa > 0 and (rcpa / ecpa - 1) >= float(thresholds.get("cpaRise", 0.40)):
            out.append("cpa_rise")
    return out


def metrics(rows: list, frequency: float = 0.0) -> dict:
    imp, clicks, spend = _sum(rows, "impressions"), _sum(rows, "clicks"), _sum(rows, "spend")
    conv, rev = _sum(rows, "conversions"), _sum(rows, "revenue")
    return {"impressions": int(imp), "clicks": int(clicks), "spend": round(spend, 2),
            "conversions": round(conv, 2), "revenue": round(rev, 2),
            "ctr": round(clicks / imp, 4) if imp else 0.0,
            "cpc": round(spend / clicks, 2) if clicks else None,
            "cpa": round(spend / conv, 2) if conv else None,
            "roas": round(rev / spend, 2) if spend else None,
            "frequency": round(float(frequency or 0), 2)}


# --------------------------------------------------------------------------- #
# Sync
# --------------------------------------------------------------------------- #
def sync_campaign(account_id: Optional[str], rec: dict, settings: dict) -> dict:
    """Pull the last 7 days for one campaign, store the rows and update the record."""
    from . import launch

    aid = _aid(account_id)
    pub = launch.live_publisher(aid, rec)
    daily = pub.ad_insights(rec["externalId"], "last_7d", daily=True)
    window = {r["ad_id"]: r for r in pub.ad_insights(rec["externalId"], "last_7d", daily=False)}
    s = _store()
    for r in daily:
        if not (r.get("ad_id") and r.get("date")):
            continue
        rid = f"{rec['id']}.{r['ad_id']}.{r['date']}"
        s.put_record(INSIGHTS, rid, {
            "campaignId": rec["id"], "adId": r["ad_id"], "adsetId": r.get("adset_id") or "", "date": r["date"],
            "impressions": r["impressions"], "reach": r["reach"], "frequency": r["frequency"],
            "clicks": r["clicks"], "spend": r["spend"], "conversions": r["conversions"], "revenue": r["revenue"],
            "currency": rec.get("currency") or "", "brand": rec.get("brand") or "",
            "clientId": rec.get("clientId") or "", "platform": rec.get("platform") or ""}, aid)
    rec = dict(rec)
    # spend per day on the campaign record (bounded: this and last month), and the
    # month-to-date spend from Meta (includes today): the monthly cap reads these
    month = time.strftime("%Y-%m", time.gmtime())
    prev = time.strftime("%Y-%m", time.gmtime(time.time() - 32 * 86400))
    days = {d: v for d, v in (rec.get("spendDays") or {}).items() if str(d)[:7] in (month, prev)}
    per_day: dict = {}
    for r in daily:
        if r.get("date"):
            per_day[r["date"]] = round(per_day.get(r["date"], 0.0) + float(r.get("spend") or 0), 2)
    days.update({d: v for d, v in per_day.items() if d[:7] in (month, prev)})
    rec["spendDays"] = days
    try:
        rec["monthSpend"] = {"month": month, "spend": float(pub.spend_this_month(rec["externalId"]))}
    except Exception as e:      # keep the previous value; the daily rows still count
        log.warning("month-to-date spend unavailable for %s: %s", rec["id"], str(e)[:200])
    ads = []
    for a in rec.get("ads") or []:
        a = dict(a)
        rows = [r for r in daily if r.get("ad_id") == a.get("adId")]
        freq = float((window.get(a.get("adId")) or {}).get("frequency") or 0)
        a["metrics"] = metrics(rows, freq)
        a["fatigue"] = detect(rows, freq, settings.get("fatigue") or {}) if a.get("status") == "active" else []
        ads.append(a)
    rec["ads"] = ads
    rec["totals"] = metrics(daily)
    rec["fatigue"] = sorted({f for a in ads for f in a.get("fatigue") or []})
    rec["lastSyncAt"] = time.time()
    return launch.save_campaign(aid, rec)


def enforce_monthly_cap(account_id: Optional[str]) -> list:
    """Pause every active campaign of a currency whose spend this month reached the cap."""
    from . import launch, safety

    aid = _aid(account_id)
    s = safety.get_settings(aid)
    if not s.get("maxMonthly") or not s.get("currency"):
        return []
    spent = safety.month_spend(aid).get(s["currency"], 0.0)
    if spent < float(s["maxMonthly"]):
        return []
    paused = []
    for rec in launch.list_campaigns(aid):
        if rec.get("status") == "active" and rec.get("currency") == s["currency"]:
            try:
                pub = launch.live_publisher(aid, rec)
                pub.set_status(rec["externalId"], "PAUSED")
            except Exception as e:
                log.error("monthly cap: could not pause %s: %s", rec["id"], e)
                continue
            rec = dict(rec)
            rec["status"], rec["pausedReason"] = "paused", "monthly_cap"
            launch.save_campaign(aid, rec)
            paused.append(rec["id"])
    return paused


def sync_account(account_id: Optional[str]) -> dict:
    from . import launch, loop, safety

    aid = _aid(account_id)
    settings = safety.get_settings(aid)
    synced, errors, fatigued = 0, [], 0
    for rec in launch.list_campaigns(aid):
        if not rec.get("externalId") or rec.get("status") not in ("active", "paused"):
            continue
        try:
            rec = sync_campaign(aid, rec, settings)
            synced += 1
        except Exception as e:
            errors.append({"campaign": rec["id"], "error": str(e)[:200]})
            continue
        if rec.get("status") == "active" and rec.get("fatigue"):
            fatigued += 1
            try:
                loop.react(aid, rec, settings)
            except Exception as e:
                errors.append({"campaign": rec["id"], "error": f"loop: {str(e)[:200]}"})
    paused = enforce_monthly_cap(aid)
    return {"synced": synced, "fatigued": fatigued, "paused_for_cap": paused, "errors": errors}


@jobs.register(JOB)
def _job(ctx: jobs.JobContext) -> dict:
    from . import launch

    out = sync_account(ctx.account_id)
    camps = launch.list_campaigns(ctx.account_id)
    if any(r.get("status") in ("active", "paused") for r in camps):
        # keep syncing while campaigns exist; hourly while any spends (monthly cap)
        live = any(r.get("status") == "active" for r in camps)
        schedule(ctx.account_id, delay_s=SYNC_ACTIVE_S if live else SYNC_EVERY_S)
    return out


def schedule(account_id: Optional[str], delay_s: float = 60.0) -> dict:
    """Queue the next sync unless one is already queued for the account (two chains
    converge: a run only re-queues when nothing is queued)."""
    aid = _aid(account_id)
    try:
        queued = _store().list_records(jobs.COLLECTION, aid, where={"kind": JOB, "status": "queued"}, limit=5)
    except Exception:
        queued = []
    if queued:
        return queued[0]
    return jobs.enqueue(JOB, {}, aid, delay_s=delay_s)


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def report(account_id: Optional[str], brands: Optional[set] = None, brand: str = "") -> dict:
    """Creative-level report + daily series for the analytics view."""
    from . import launch

    aid = _aid(account_id)
    camps = launch.list_campaigns(aid, brands)
    if brand:
        camps = [c for c in camps if c.get("brand") == brand]
    ids = {c["id"] for c in camps}
    rows = [r for r in _store().list_records(INSIGHTS, aid, limit=1000) if r.get("campaignId") in ids]
    series: dict = {}
    for r in rows:
        d = series.setdefault((r.get("currency") or "", r["date"]),
                              {"date": r["date"], "currency": r.get("currency") or "", "impressions": 0,
                               "clicks": 0, "spend": 0.0, "conversions": 0.0, "revenue": 0.0})
        for k in ("impressions", "clicks"):
            d[k] += int(r.get(k) or 0)
        for k in ("spend", "conversions", "revenue"):
            d[k] = round(d[k] + float(r.get(k) or 0), 2)
    creatives = []
    for c in camps:
        for a in c.get("ads") or []:
            creatives.append({"campaignId": c["id"], "brand": c.get("brand"), "platform": c.get("platform"),
                              "currency": c.get("currency"), "adId": a.get("adId"), "headline": a.get("headline"),
                              "imageId": a.get("imageId"), "status": a.get("status"), "source": a.get("source"),
                              "metrics": a.get("metrics") or {}, "fatigue": a.get("fatigue") or []})
    creatives.sort(key=lambda x: (x["metrics"].get("ctr") or 0), reverse=True)
    totals: dict = {}
    for c in camps:
        t = totals.setdefault(c.get("currency") or "", {"spend": 0.0, "impressions": 0, "clicks": 0,
                                                       "conversions": 0.0, "revenue": 0.0})
        m = c.get("totals") or {}
        for k in t:
            t[k] = round(t[k] + float(m.get(k) or 0), 2)
    return {"campaigns": [launch.public(c) for c in camps], "creatives": creatives,
            "series": sorted(series.values(), key=lambda d: (d["currency"], d["date"])), "totals": totals}
