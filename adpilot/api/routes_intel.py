"""Site intelligence, the image model router and Product Lock.

* ``POST /brands/{slug}/intel``           — read the brand's site (structured data,
  Shopify/WooCommerce catalogues, optional rendering of JS-only pages, LLM pass) and
  keep the result: the full catalogue in the ``brand_intel`` records collection, a
  compact summary on the brand (``site_intel``). Editor; rate-limited with the other
  site reads (``ADPILOT_RATE_SCRAPE_PER_MIN``).
* ``GET  /brands/{slug}/intel``           — the stored result (viewer+).
* ``PUT  /brands/{slug}/intel/settings``  — per-brand options, e.g.
  ``homepage_is_action_page`` (editor).
* ``POST /intel/product-lock``            — one image that keeps the real product
  (cut-out + AI scene, or a reference edit checked for product drift). Charged as
  image credits only for the AI images actually made (editor).
* ``GET  /intel/router``                  — image routing table per task (viewer+): neutral
  engine ids for tenants; providers, key status (never the keys) and prices for a
  platform admin.
* ``GET  /intel/llm-usage``               — this account's booked LLM tokens/cost for a
  month (viewer+).

Every route is scoped to the caller's account: another account's brand is 404.
"""
from __future__ import annotations

import json
import os
import re
from typing import Literal, Optional

from fastapi import Body, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from ..brand.export import ExportRequest
from .deps import current_account_id, new_router, require_role, require_active_account

router = new_router(tags=["intel"])

INTEL_COLLECTION = "brand_intel"
MAX_RECORD_BYTES = 700_000           # stay well inside a Convex document
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,199}$")    # slugify() output; no length cap there


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _limit(kind: str, aid: str, env: str, default: int) -> None:
    from .. import ratelimit

    try:
        limit = max(1, int(os.environ.get(env, "") or default))
    except ValueError:
        limit = default
    # same key as app.py's per-account limiter, so the budgets are shared
    if not ratelimit.allow(f"{kind}:{aid}", limit):
        raise HTTPException(429, "too many requests for this account — try again in a minute")


def _brand(slug: str, aid: str, user: Optional[dict]):
    """The account's brand, or 404 (also for a member whose clients don't include it)."""
    from ..config import load_brands
    from .deps import check_brand_access

    check_brand_access(user, slug, "brand")
    if not _SLUG.match(slug or ""):
        raise HTTPException(404, "unknown brand")
    b = load_brands(account_id=aid).get(slug)
    if not b:
        raise HTTPException(404, "unknown brand")
    return b


def _fit_record(intel: dict) -> dict:
    """Trim the catalogue until the record fits one stored document."""
    rec = dict(intel)
    products = list(rec.get("products") or [])
    while True:
        rec["products"] = products
        size = len(json.dumps(rec, ensure_ascii=False, default=str).encode("utf-8"))
        if size <= MAX_RECORD_BYTES or not products:
            break
        products = products[: max(0, int(len(products) * 0.7))]
    rec["products_truncated"] = len(products) < len(intel.get("products") or [])
    return rec


# --------------------------------------------------------------------------- #
# site intelligence
# --------------------------------------------------------------------------- #
class IntelRequest(BaseModel):
    max_pages: int = Field(8, ge=1, le=20)
    render: bool = True                  # render JS-only pages when Browser Run is set up


@router.post("/brands/{slug}/intel")
def intel_build(slug: str, req: IntelRequest = Body(default_factory=IntelRequest),
                _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from ..brand.structured import compact_intel, extract_site_intel
    from ..providers.llm import get_llm
    from ..store import get_store

    _limit("scrape", aid, "ADPILOT_RATE_SCRAPE_PER_MIN", 8)
    b = _brand(slug, aid, _r)
    if not b.url:
        raise HTTPException(400, "this brand has no website to read")
    try:
        llm = get_llm()
    except Exception:
        llm = None                       # structured data still works without an LLM
    try:
        intel = extract_site_intel(b.url, router=llm, max_pages=req.max_pages, render=req.render)
    except ValueError as e:
        raise HTTPException(400, f"could not read the site: {str(e)[:200]}")
    rec = _fit_record(intel)
    store = get_store()
    try:
        store.put_record(INTEL_COLLECTION, slug, rec, aid)
    except Exception:
        raise HTTPException(503, "could not store the result — try again shortly")
    summary = compact_intel(intel)
    b.site_intel = summary
    store.save_brand(b, account_id=aid)
    cur = (intel.get("currency") or "").upper()
    return {"slug": slug, "intel": summary,
            "products": len(intel.get("products") or []),
            "products_truncated": rec.get("products_truncated", False),
            "pages_fetched": intel.get("pages_fetched"), "elapsed_s": intel.get("elapsed_s"),
            "rendered": bool(intel.get("rendered")), "needs_js": bool(intel.get("needs_js")),
            "suggested_currency": cur if cur and cur != (b.currency or "").upper() else None}


@router.get("/brands/{slug}/intel")
def intel_get(slug: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..store import get_store

    b = _brand(slug, aid, _r)
    try:
        rec = get_store().get_record(INTEL_COLLECTION, slug, aid)
    except Exception:
        rec = None
    if not rec:
        if b.site_intel:
            return {"slug": slug, "intel": b.site_intel, "full": None}
        raise HTTPException(404, "this brand's site has not been read yet")
    return {"slug": slug, "intel": b.site_intel or None, "full": rec}


class IntelSettings(BaseModel):
    homepage_is_action_page: Optional[bool] = None


@router.put("/brands/{slug}/intel/settings")
def intel_settings(slug: str, req: IntelSettings, _r=Depends(require_role("editor")),
                   aid=Depends(current_account_id)):
    from ..store import get_store

    b = _brand(slug, aid, _r)
    if req.homepage_is_action_page is not None:
        b.homepage_is_action_page = bool(req.homepage_is_action_page)
        get_store().save_brand(b, account_id=aid)
    return {"slug": slug, "homepage_is_action_page": b.homepage_is_action_page}


# --------------------------------------------------------------------------- #
# Product Lock
# --------------------------------------------------------------------------- #
NOMINAL_IMAGE_COST = 0.07


def budget_images(desired: int, per_image: float) -> int:
    """How many of ``desired`` images fit under the platform's monthly ceiling."""
    from ..usage import budget_images as _b

    return _b(desired, per_image)


def _add_platform_usage(usd: float, images: int) -> None:
    from ..usage import add_usage

    try:
        add_usage(usd, images)
    except Exception:
        pass


class ProductLockRequest(BaseModel):
    product_url: Optional[str] = Field(None, max_length=2048)
    image_id: Optional[str] = Field(None, max_length=128)    # an image in this account's gallery
    brand: Optional[str] = Field(None, max_length=64)
    scene: str = Field(..., min_length=3, max_length=600)
    mode: Literal["composite", "edit"] = "composite"
    quality: Literal["low", "medium", "high"] = "medium"
    width: int = Field(1024, ge=512, le=2048)
    height: int = Field(1280, ge=512, le=2048)
    use_ai_scene: bool = True

    @field_validator("product_url")
    @classmethod
    def _url_ok(cls, v):
        from ..brand.urls import web_url_field

        return web_url_field(v, allow_bare_domain=False) if v else v


def _product_bytes(req: ProductLockRequest, aid: str):
    from .. import gallery

    if req.image_id:
        mid = gallery.clean_id(req.image_id)
        if not mid or not gallery.can_access(mid, aid):
            raise HTTPException(404, "unknown image")
        data = gallery.load_image(mid)
        if not data:
            raise HTTPException(404, "unknown image")
        return data
    if req.product_url:
        return req.product_url           # fetched through netguard by product_lock
    raise HTTPException(400, "give product_url or image_id")


def _brand_colors(b) -> tuple:
    """A calm studio backdrop: the brand's background/secondary colour if it has one."""
    by_role = {getattr(c, "role", ""): getattr(c, "hex", "") for c in (getattr(b, "colors", None) or [])}
    base = by_role.get("bg") or by_role.get("secondary") or "#e8eef2"
    return (base if re.match(r"^#[0-9a-fA-F]{6}$", base or "") else "#e8eef2", "#ffffff")


@router.post("/intel/product-lock")
def product_lock(req: ProductLockRequest, _r=Depends(require_role("editor")),
                 aid=Depends(current_account_id)):
    from .. import accounts, gallery
    from .. import entitlements as ent
    from ..generate.product_lock import lock
    from ..netguard import UnsafeURLError
    from ..providers import router as R

    _limit("generate", aid, "ADPILOT_RATE_GENERATE_PER_MIN", 10)
    b = _brand(req.brand, aid, _r) if req.brand else None
    product = _product_bytes(req, aid)

    # Reserve for the AI images this run may make, before any provider is called.
    wants_ai = req.mode == "edit" or req.use_ai_scene
    units = (2 if req.mode == "edit" and req.use_ai_scene else 1) if wants_ai else 0
    task = "edit" if req.mode == "edit" else "photoreal"
    if units and not R.available(task, need_reference=(task == "edit")) and not R.available("photoreal"):
        units = 0                        # no provider: studio background, free
    acct = accounts.get_or_create(aid)
    flags: list = []
    if units:
        # house-key money: the platform ceiling AND this account's spend cap
        per_image = max(R.estimate(task, req.quality)["usd"], R.estimate("photoreal", req.quality)["usd"])
        per_image = per_image or NOMINAL_IMAGE_COST
        try:
            fit = min(budget_images(units, per_image), ent.house_budget_units(acct["id"], units, per_image))
        except Exception:
            raise HTTPException(503, "the billing store is unavailable — try again shortly")
        if fit < units:
            units = 0                    # never start a run the ceilings cannot pay for
            flags.append("spend_cap_reached")
    res = None
    if units:
        try:
            res = ent.reserve(acct["id"], "image", units, byo=False,
                              quality=R.CREDIT_TIER[req.quality],
                              meta={"route": "product-lock", "brand": req.brand or ""})
        except ent.EntitlementError as e:
            raise ent.http_error(e)
    try:
        if units:
            out = lock(product, req.scene, width=req.width, height=req.height, mode=req.mode,
                       quality=req.quality, brand_colors=_brand_colors(b) if b else ("#e8eef2", "#ffffff"),
                       use_ai_scene=req.use_ai_scene)
        else:
            # nothing reserved: no paid provider runs (scene, edit or background removal)
            out = lock(product, req.scene, width=req.width, height=req.height, mode="composite",
                       quality=req.quality, brand_colors=_brand_colors(b) if b else ("#e8eef2", "#ffffff"),
                       use_ai_scene=False, provider_cutout=False)
    except UnsafeURLError:
        ent.release(res, note="product lock failed")
        raise HTTPException(400, "that product image address is not allowed")
    except ValueError as e:
        ent.release(res, note="product lock failed")
        raise HTTPException(400, f"could not use that product image: {str(e)[:160]}")
    except Exception:
        ent.release(res, note="product lock failed")
        raise HTTPException(502, "the image could not be made — no credits were used")
    used = sum(1 for a in out.attempts if a.get("ok"))
    if res is not None:
        if used:
            ent.commit(res, used_units=min(used, res.units), ref="product-lock")
        else:
            ent.release(res, note="no AI image made")
    if used and out.usd:
        _add_platform_usage(out.usd, used)
        ent.record_house_spend(acct["id"], out.usd)
    out.flags = flags + list(out.flags)
    if out.ai_generated:
        # EU AI Act Art. 50(2): a generated scene around the real product is marked
        # (the product pixels are the customer's; the scene is synthetic). A paid
        # attempt whose result was not used (an edit rejected for drift that fell back
        # to the studio gradient) does not make the picture AI.
        from ..shield.provenance import mark_bytes

        out.png = mark_bytes(out.png, source="compositeSynthetic")
    saved = gallery.save(out.png, account_id=aid)
    if not saved:
        raise HTTPException(500, "could not store the image")
    meta = out.meta()
    # tenants never see the provider name or the house price; an opaque engine alias is fine
    meta.pop("usd", None)
    meta["engine"] = R.alias_of(meta.pop("provider", None) or "") or ""
    return {"image_id": saved[0], "url": saved[1], "credits_units": used, **meta}


# --------------------------------------------------------------------------- #
# router + LLM usage
# --------------------------------------------------------------------------- #
@router.get("/intel/router")
def router_info(_r=Depends(require_role("viewer"))):
    """Image routing per task. A platform admin sees the house providers, which have a
    key and their prices; everyone else sees neutral engine ids (i1..i5) only."""
    from ..auth import is_platform_admin
    from ..providers import router as R

    if not is_platform_admin(_r):
        return R.describe_public()
    d = R.describe()
    d["estimates"] = {t: {q: R.estimate(t, q) for q in ("low", "medium", "high")} for t in R.TASKS}
    return d


@router.get("/intel/llm-usage")
def llm_usage(month: Optional[str] = None, _r=Depends(require_role("viewer")),
              aid=Depends(current_account_id)):
    from ..providers.costs import llm_usage as _usage, month_rid

    if month is not None and not _MONTH.match(month):
        raise HTTPException(400, "month must look like 2026-12")
    from ..auth import is_platform_admin

    u = _usage(aid, month or month_rid())
    if not is_platform_admin(_r):
        # tenants see their call and token counts, never what the text cost the house
        u = {k: v for k, v in u.items() if k not in ("usd", "usd_byo")}
    return u


@router.post("/brands/{slug}/intel/export")
def intel_export(slug: str, req: ExportRequest, response: Response,
                 user=Depends(require_role("editor")), aid=Depends(current_account_id),
                 _active=Depends(require_active_account)):
    """Opt-in normalized projection. Never changes the stored profile or uses an LLM."""
    from ..brand.export import project
    from .tool_control import enabled

    if not enabled("INTEL_EXPORT", aid):
        raise HTTPException(404, "export disabled")
    brand = _brand(slug, aid, user)
    _limit("scrape", aid, "ADPILOT_RATE_SCRAPE_PER_MIN", 8)
    response.headers["Cache-Control"] = "private, no-store"
    result = project(aid, slug, brand.url, req)
    if not enabled("INTEL_EXPORT", aid):
        raise HTTPException(404, "export disabled")
    if _brand(slug, aid, user).url != brand.url:
        raise HTTPException(409, "brand changed during export")
    return result


@router.get("/brands/{slug}/intel/export")
def export_capability(slug: str, user=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from ..auth import role_at_least
    from ..brand.export import origin_for
    from .tool_control import enabled

    brand = _brand(slug, aid, user)
    if enabled("INTEL_EXPORT", aid) and role_at_least(user.get("role"), "editor"):
        try:
            origin, _ = origin_for(aid, brand.url)
            return {"enabled": True, "origin": origin}
        except HTTPException:
            pass
    return {"enabled": False}
