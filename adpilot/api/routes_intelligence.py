"""Intelligence routes: Brand Memory, EU compliance shield, competitor radar and market
expansion. Also mounts the Creative Score routes (routes_score.py), so routers.py
carries one line for the whole track.

Brand Memory (``/memory/{brand}``)
  GET (viewer) · PUT ?expected_version= (editor; 409 on conflict) · GET /versions ·
  POST /restore/{version} (editor) · GET /prompt?market= (viewer; the injected text) ·
  POST /feedback ``{variant, verdict: approved|rejected, reason}`` (editor) ·
  POST /performance ``{variant, metrics}`` (editor). Feedback re-derives the learned patterns.

Shield (``/shield``)
  POST /check ``{text, categories, market, language, brand}`` (viewer) — issues, mandatory
  disclaimers and ``fixed_text`` with the missing ones appended · GET /flags · GET /status ·
  GET /provenance/{media_id} (owner-checked) · POST /mark/{media_id} (editor; stores a
  marked copy in the gallery).

Radar (``/radar/{brand}``)
  GET (viewer; last scan + gap matrix) · POST /scan ``{countries, terms, include_sites}``
  (editor; metered) · POST /beat ``{ad_id}`` (editor; metered) -> counter-concept saved as a
  brief; pass ``brief_id`` to ``/generate``.

Expansion (``/expand``)
  GET /markets (viewer) · GET /holidays/{market}?days= (viewer) · POST /{brand}
  ``{markets, base, base_language, price, price_currency}`` (editor; metered per market) ->
  per-country copy, the price in local number format (never converted: a market whose
  currency differs gets a ``expand.price_currency`` issue), holidays, visual prompt and a
  ``brief_id`` per market.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .. import brand_memory as bm
from ._intel_common import actor, brand_or_404, metered, rate_limit
from .deps import current_account_id, new_router, require_role
from .routes_score import router as score_router

router = new_router(tags=["intelligence"])
router.include_router(score_router)

_MARKET = r"^[A-Za-z]{2}$"


def _validation(e: ValidationError):
    return HTTPException(422, [{"loc": err["loc"], "msg": err["msg"]} for err in e.errors()[:20]])


# --------------------------------------------------------------------------- #
# Brand Memory
# --------------------------------------------------------------------------- #
@router.get("/memory/{brand}")
def memory_get(brand: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    brand_or_404(brand, aid, _r)
    return bm.get(brand, aid)


@router.put("/memory/{brand}")
def memory_put(brand: str, body: dict = Body(...), expected_version: Optional[int] = None,
               user=Depends(require_role("editor")), aid=Depends(current_account_id)):
    brand_or_404(brand, aid, user)
    rate_limit("memory", aid)
    data = {k: v for k, v in dict(body or {}).items()
            if k not in ("brand", "version", "updatedAt", "updatedBy", "accountId", "id")}
    try:
        mem = bm.BrandMemory.model_validate(data)
    except ValidationError as e:
        raise _validation(e)
    try:
        return bm.save(brand, aid, mem, expected_version=expected_version, actor=actor(user))
    except bm.VersionConflict as e:
        raise HTTPException(409, {"detail": "the brand memory changed since you opened it",
                                  "current_version": e.current})


@router.get("/memory/{brand}/versions")
def memory_versions(brand: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    brand_or_404(brand, aid, _r)
    return {"brand": brand, "versions": bm.list_versions(brand, aid)}


@router.post("/memory/{brand}/restore/{version}")
def memory_restore(brand: str, version: int, user=Depends(require_role("editor")),
                   aid=Depends(current_account_id)):
    brand_or_404(brand, aid, user)
    out = bm.restore(brand, version, aid, actor=actor(user))
    if out is None:
        raise HTTPException(404, "unknown version")
    return out


@router.get("/memory/{brand}/prompt")
def memory_prompt(brand: str, market: str = "", _r=Depends(require_role("viewer")),
                  aid=Depends(current_account_id)):
    brand_or_404(brand, aid, _r)
    return {"brand": brand, "prompt": bm.prompt_block(bm.model_of(brand, aid), market=market[:2])}


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant: dict[str, Any]
    verdict: Literal["approved", "rejected"]
    reason: str = Field("", max_length=300)


class PerformanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant: dict[str, Any]
    metrics: dict[str, int]


@router.post("/memory/{brand}/feedback")
def memory_feedback(brand: str, body: FeedbackIn, user=Depends(require_role("editor")),
                    aid=Depends(current_account_id)):
    brand_or_404(brand, aid, user)
    rate_limit("memory", aid)
    bm.record_feedback(aid, brand, body.variant, body.verdict, reason=body.reason, actor=actor(user))
    return bm.learn(aid, brand)


@router.post("/memory/{brand}/performance")
def memory_performance(brand: str, body: PerformanceIn, _r=Depends(require_role("editor")),
                       aid=Depends(current_account_id)):
    brand_or_404(brand, aid, _r)
    rate_limit("memory", aid)
    bm.record_performance(aid, brand, body.variant, body.metrics)
    return bm.learn(aid, brand)


# --------------------------------------------------------------------------- #
# Shield
# --------------------------------------------------------------------------- #
class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=5000)
    categories: list[str] = Field(default_factory=list, max_length=6)
    market: str = Field("", pattern=r"^([A-Za-z]{2})?$")
    language: str = Field("en", pattern=r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")
    brand: str = Field("", max_length=100)


@router.post("/shield/check")
def shield_check(body: CheckIn, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..score import policy
    from ..shield import rules

    bad = [c for c in body.categories if c not in rules.CATEGORIES]
    if bad:
        raise HTTPException(422, f"unknown category {bad[0][:40]!r}")
    banned, discl, cats = [], [], list(body.categories)
    if body.brand:
        brand_or_404(body.brand, aid, _r)
        mem = bm.model_of(body.brand, aid)
        banned, discl = list(mem.banned_words), policy.market_disclaimers(mem, body.market)
        cats = sorted(set(cats) | set(mem.regulated_categories))
    res = policy.assess(body.text, banned_words=banned, disclaimers=discl, categories=cats, market=body.market,
                        language=body.language)
    res["fixed_text"] = rules.apply_disclaimers(
        policy.remove_words(body.text, next((i.get("words") for i in res["issues"]
                                             if i.get("fix") == "remove_banned"), []) or []),
        [d for d in res["disclaimers"] if not d["present"]])
    return res


@router.get("/shield/flags")
def shield_flags(_r=Depends(require_role("viewer"))):
    from ..shield import flags

    return {"networks": flags.summary()}


@router.get("/shield/status")
def shield_status(_r=Depends(require_role("viewer"))):
    from ..shield import provenance, rules

    return {"c2pa": provenance.c2pa_status(), "categories": list(rules.CATEGORIES),
            "markets": sorted(rules.MARKETS), "marking": "IPTC DigitalSourceType in XMP"}


def _owned_image(media_id: str, aid: str) -> tuple[str, bytes]:
    from .. import gallery

    mid = gallery.clean_id(media_id)
    if not mid or not gallery.can_access(mid, aid):
        raise HTTPException(404, "unknown media")
    data = gallery.load_image(mid)
    if not data:
        raise HTTPException(404, "unknown media")
    return mid, data


@router.get("/shield/provenance/{media_id}")
def shield_provenance(media_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..shield import provenance

    mid, data = _owned_image(media_id, aid)
    dst = provenance.digital_source_type(data)
    return {"media_id": mid, "ai_marked": bool(dst), "digital_source_type": dst,
            "c2pa_manifest": b"c2pa" in data[:2_000_000] and b"jumb" in data[:2_000_000]}


@router.post("/shield/mark/{media_id}")
def shield_mark(media_id: str, source: Literal["trainedAlgorithmicMedia", "compositeSynthetic",
                                               "compositeWithTrainedAlgorithmicMedia"] = "trainedAlgorithmicMedia",
                _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from .. import gallery
    from ..shield import provenance

    _mid, data = _owned_image(media_id, aid)
    marked = provenance.mark_bytes(data, source=source)
    if marked == data and not provenance.digital_source_type(data):
        raise HTTPException(415, "this media type cannot be marked")
    saved = gallery.save(marked, account_id=aid)
    if not saved:
        raise HTTPException(500, "could not store the marked image")
    return {"image_id": saved[0], "url": saved[1], "digital_source_type": provenance.digital_source_type(marked)}


# --------------------------------------------------------------------------- #
# Radar
# --------------------------------------------------------------------------- #
class ScanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    countries: list[str] = Field(min_length=1, max_length=30)
    terms: str = Field("", max_length=100)
    include_sites: bool = True


class BeatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ad_id: str = Field(min_length=1, max_length=260)


@router.get("/radar/{brand}")
def radar_get(brand: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..radar import ad_library, service

    brand_or_404(brand, aid, _r)
    return {"scan": service.last_scan(aid, brand), "gaps": service.gaps(aid, brand)["matrix"],
            "ad_library": ad_library.configured()}


@router.post("/radar/{brand}/scan")
def radar_scan(brand: str, body: ScanIn, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from ..radar import ad_library, service
    from ..shield.rules import norm_market

    brand_or_404(brand, aid, _r)
    countries = [norm_market(c) for c in body.countries]
    if not all(countries):
        raise HTTPException(422, "unknown country code")
    mem = bm.model_of(brand, aid)
    if not mem.competitors and not body.terms:
        raise HTTPException(400, "add competitors to the brand memory (or search terms) first")
    rate_limit("radar", aid)
    with metered(aid, "radar") as llm:
        rec = service.scan(aid, brand, mem, countries=countries, router=llm, extra_terms=body.terms,
                           include_sites=body.include_sites)
    return {"scan": rec, "gaps": service.gaps(aid, brand)["matrix"], "ad_library": ad_library.configured()}


@router.post("/radar/{brand}/beat")
def radar_beat(brand: str, body: BeatIn, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from ..radar import angles, service

    b = brand_or_404(brand, aid, _r)
    ad = service.find_ad(aid, brand, body.ad_id)
    if not ad:
        raise HTTPException(404, "unknown competitor ad — scan again")
    rate_limit("radar", aid)
    with metered(aid, "radar-beat") as llm:
        counter = angles.counter_concept(ad, brand_name=b.name,
                                         router=bm.wrap_router(llm, brand, aid) if llm else None)
    brief = bm.save_brief(aid, brand, "beat", angles.brief_text(counter, ad),
                          meta={"ad_id": body.ad_id[:260], "page_name": str(ad.get("page_name") or "")[:200],
                                "angle": counter["angle"]})
    from ..shield import provenance

    # EU AI Act Art. 50(2): the counter-concept and brief are text; machine-readable record
    counter["provenance"] = provenance.record("text", ai_generated=counter.get("source") == "llm")
    return {"counter": counter, "brief_id": brief["id"], "brief": brief["text"],
            "provenance": counter["provenance"]}


# --------------------------------------------------------------------------- #
# Market expansion
# --------------------------------------------------------------------------- #
class BaseAd(BaseModel):
    model_config = ConfigDict(extra="ignore")
    headline: str = Field(min_length=1, max_length=300)
    primary_text: str = Field("", max_length=3000)
    description: str = Field("", max_length=500)
    cta: str = Field("", max_length=80)
    visual_prompt: str = Field("", max_length=1200)


class ExpandIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    markets: list[str] = Field(min_length=1, max_length=10)
    base: BaseAd
    base_language: str = Field("en", pattern=r"^[A-Za-z]{2}(-[A-Za-z]{2})?$")
    price: Optional[float] = Field(None, ge=0, le=100_000_000)
    # the currency ``price`` is in; never converted (a EUR price stays EUR in Romania)
    price_currency: str = Field("EUR", pattern=r"^[A-Za-z]{3}$")


@router.get("/expand/markets")
def expand_markets(_r=Depends(require_role("viewer"))):
    from ..expand import locales

    return {"markets": [locales.summary(m) for m in sorted(locales.LOCALES)],
            "currencies": sorted(locales.CURRENCIES)}


@router.get("/expand/holidays/{market}")
def expand_holidays(market: str, days: int = 120, _r=Depends(require_role("viewer"))):
    from ..expand import holidays, locales

    lc = locales.get(market)
    if lc is None:
        raise HTTPException(404, "unknown market")
    return {"market": lc.market, "holidays": holidays.upcoming(lc.market, days=max(1, min(400, days)))}


@router.post("/expand/{brand}")
def expand_brand(brand: str, body: ExpandIn, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from ..expand import locales, transcreate
    from ..score.policy import market_disclaimers
    from ..shield import provenance

    brand_or_404(brand, aid, _r)
    currency = body.price_currency.upper()
    if currency not in locales.CURRENCIES:
        raise HTTPException(422, f"unsupported currency {currency[:3]!r}")
    markets = []
    for m in body.markets:
        lc = locales.get(m)
        if lc is None:
            raise HTTPException(422, f"unknown market {m[:8]!r}")
        if lc.market not in markets:
            markets.append(lc.market)
    rate_limit("expand", aid)
    mem = bm.model_of(brand, aid)
    out = []
    with metered(aid, "expand", units=len(markets)) as llm:
        for m in markets:
            r = transcreate.localise(body.base.model_dump(), m,
                                     router=bm.wrap_router(llm, brand, aid, market=m) if llm else None,
                                     base_language=body.base_language, price=body.price,
                                     price_currency=currency, categories=mem.regulated_categories,
                                     brand_disclaimers=market_disclaimers(mem, m))
            brief = bm.save_brief(aid, brand, "market", transcreate.brief_for(r), meta={"market": m})
            r["brief_id"] = brief["id"]
            # EU AI Act Art. 50(2): the transcreated copy carries its machine-readable record
            r["provenance"] = provenance.record("text", ai_generated=r.get("source") == "llm")
            out.append(r)
    return {"brand": brand, "variants": out}
