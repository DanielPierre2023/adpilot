"""Closed loop: fresh variants from winners when an ad fatigues.

For each fatigued ACTIVE ad of a campaign (see ``insights.detect``):

1. take the campaign's best ad by CTR (the winner; it keeps its image and CTA);
2. write fresh copy for the brand (``generate_copy_for_platform``), reserved through
   the plan's entitlements (``copy`` units) like any generation;
3. depending on the account's mode (``ad_settings/caps.mode``):

   * ``ask`` (default for the loop): queue the variants as an approval request
     (kind ``variant``, source ``loop``). When the request is approved, the first
     variant is added to the ad set and the fatigued ad is paused (hook below);
   * ``auto`` (Agency plans, only after the owner's consent with a password): add
     the first variant to the ad set and pause the fatigued ad right away;
   * ``off``: nothing (the fatigue is still reported).

An ad is handled once (``loopState`` on the ad).
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from ..models import Objective, Platform

log = logging.getLogger("adpilot.ads.loop")
N_VARIANTS = 2


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def winner(rec: dict) -> Optional[dict]:
    ads = [a for a in rec.get("ads") or [] if a.get("adId") and a.get("status") in ("active", "paused")]
    if not ads:
        return None
    healthy = [a for a in ads if not a.get("fatigue")] or ads
    return max(healthy, key=lambda a: ((a.get("metrics") or {}).get("ctr") or 0,
                                       (a.get("metrics") or {}).get("clicks") or 0))


def fresh_variants(account_id: Optional[str], rec: dict, base: dict, n: int = N_VARIANTS) -> list:
    """New copy for the brand, carrying the winner's image and CTA. Goes through the
    plan's entitlements (raises EntitlementError when the plan has no room)."""
    from .. import entitlements as ent
    from ..config import get_brand
    from ..generate.copy import generate_copy_for_platform

    aid = _aid(account_id)
    brand = get_brand(rec["brand"], account_id=aid)
    res = ent.reserve(aid, "copy", n, meta={"brand": rec["brand"], "kind": "loop"})
    try:
        copies = generate_copy_for_platform(brand, Platform(rec.get("platform") or "meta"),
                                            Objective(rec.get("objective") or "traffic"), n_variants=n)
    except Exception:
        ent.release(res, note="loop copy failed")
        raise
    ent.commit(res, len(copies), ref=f"loop:{rec['id']}")
    return [{"headline": c.headline, "primary_text": c.primary_text, "cta": base.get("cta") or c.cta,
             "angle": c.angle or "", "image_id": base.get("imageId") or ""} for c in copies[:n]]


def swap(account_id: Optional[str], cid: str, fatigued_ad_id: str, variant: dict) -> dict:
    """Add ``variant`` to the campaign's ad set and pause the fatigued ad (live).
    The new ad consumes one publish (QuotaExceeded when the plan has none left)."""
    from .. import entitlements as ent
    from . import launch

    aid = _aid(account_id)
    rec = launch.get_campaign(aid, cid)
    if not rec:
        raise launch.LaunchError("unknown campaign", 404)
    if not rec.get("adsetIds"):
        raise launch.LaunchError("this campaign has no ad set", 409)
    pub = launch.live_publisher(aid, rec)
    status = "ACTIVE" if rec.get("status") == "active" else "PAUSED"
    # a new ad going live is a publish: hard-capped by the plan (R5), refunded on failure
    ref = f"adswap:{cid}:{fatigued_ad_id}"
    taken = ent.record_publish(aid, 1, ref=ref)
    try:
        new_id = pub.create_ad(rec["adsetIds"][0], f"loop {cid} {int(time.time())}", variant["primary_text"],
                               variant["headline"], rec.get("landingUrl") or "", variant.get("cta") or "Learn more",
                               variant.get("image_id") or None, status=status)
    except Exception:
        ent.refund_publish(aid, taken, ref=ref)
        raise
    pub.set_status(fatigued_ad_id, "PAUSED")
    rec = dict(rec)
    ads = []
    for a in rec.get("ads") or []:
        a = dict(a)
        if a.get("adId") == fatigued_ad_id:
            a["status"], a["replacedBy"] = "replaced", new_id
        ads.append(a)
    ads.append({"adId": new_id, "headline": variant["headline"], "primaryText": variant["primary_text"],
                "description": "", "cta": variant.get("cta") or "Learn more", "imageId": variant.get("image_id") or "",
                "link": rec.get("landingUrl") or "", "status": "active" if status == "ACTIVE" else "paused",
                "source": "loop", "replaces": fatigued_ad_id, "createdAt": time.time()})
    rec["ads"] = ads
    return launch.save_campaign(aid, rec)


def react(account_id: Optional[str], rec: dict, settings: dict) -> list:
    """Handle the fatigued ads of one campaign per the account's mode."""
    from .. import approvals, entitlements as ent
    from . import launch, safety

    aid = _aid(account_id)
    mode = settings.get("mode") or "off"
    if mode == "off":
        return []
    auto = mode == "auto" and ent.plan_of(aid) in safety.AUTO_PLANS and settings.get("autoConsentAt")
    out = []
    for a in list(rec.get("ads") or []):
        if not a.get("fatigue") or a.get("status") != "active" or a.get("loopState"):
            continue
        base = winner(rec) or a
        variants = fresh_variants(aid, rec, base)
        if not variants:
            continue
        if auto:
            rec = swap(aid, rec["id"], a["adId"], variants[0])
            state = "swapped"
        else:
            items = [{"kind": "variant", "headline": v["headline"], "primary_text": v["primary_text"],
                      "cta": v["cta"], "angle": v["angle"], "image_id": v["image_id"] or None,
                      "data": {"campaignId": rec["id"], "adId": a["adId"]}} for v in variants]
            ap = approvals.create(aid, brand=rec["brand"], items=items,
                                  actor={"kind": "system", "id": "loop", "name": "Autopilot"},
                                  title=f"Fresh variants: {', '.join(a['fatigue'])}",
                                  note=f"Ad {a['adId']} shows fatigue ({', '.join(a['fatigue'])}).",
                                  source="loop")
            state = f"approval:{ap['id']}"
        rec = dict(launch.get_campaign(aid, rec["id"]) or rec)
        rec["ads"] = [dict(x, loopState=state) if x.get("adId") == a["adId"] else x for x in rec.get("ads") or []]
        rec = launch.save_campaign(aid, rec)
        out.append({"adId": a["adId"], "state": state})
    return out


def _approved(aid: str, ap: dict) -> None:
    """Approval hook: an approved loop request swaps in its first variant."""
    if ap.get("source") != "loop":
        return
    items = [i for i in ap.get("items") or [] if i.get("kind") == "variant" and i.get("data")]
    if not items:
        return
    it = items[0]
    data = it.get("data") or {}
    variant = {"headline": it.get("headline") or "", "primary_text": it.get("primaryText") or "",
               "cta": it.get("cta") or "Learn more", "image_id": it.get("imageId") or ""}
    swap(aid, data.get("campaignId") or "", data.get("adId") or "", variant)


def _register() -> None:
    from .. import approvals

    approvals.on_approved(_approved)


_register()
