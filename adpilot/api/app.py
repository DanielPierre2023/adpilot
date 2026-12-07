"""FastAPI service exposing AdPilot.

Mount this in front of the cyprus-lifestyle backend (as a Vercel Python function,
a container, or any ASGI host). Copy generation is cheap and serverless-friendly;
image/video rendering needs Chromium + ffmpeg, so run rendering on a worker/host
that has them (see README > Deployment). The endpoints degrade gracefully: if
rendering isn't available, ``/generate`` still returns copy.

All money-moving endpoints are dry-run by default. Going live requires
``dry_run=false`` AND ``confirm_token`` == ``ADPILOT_LIVE_CONFIRM``.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from .. import __version__
from ..config import get_settings, load_brands
from ..generate import generate_adset
from ..generate.copy import generate_copy
from ..models import AdRequest, AdSet, BrandProfile, Objective
from ..platforms.specs import PLATFORM_SPECS
from ..providers.llm import get_llm
from ..store import get_store
from .schemas import ExtractRequest, GenerateRequest, LaunchRequest, OptimizeRequest

app = FastAPI(title="AdPilot", version=__version__,
              description="Your in-house AI marketing team: brand -> ads -> autopilot.")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/providers")
def providers():
    """What's configured — LLM failover chain, store, image/video providers. No secrets."""
    from ..providers.llm import describe_chain

    s = get_settings()
    chain = describe_chain(s)
    return {
        "llm_chain": chain,
        "llm_active": [c for c in chain if c["has_key"]],  # providers with a usable key
        "offline_fallback": True,
        "store": s.store_backend,
        "image_provider": s.image_provider,
        "video_provider": s.video_provider,
        "live_confirm_configured": bool(s.live_confirmation_token),
    }


@app.get("/platforms")
def platforms():
    return {
        p.value: {
            "label": s.label,
            "sizes": {f.value: list(sz) for f, sz in s.sizes.items()},
            "copy_limits": s.copy.__dict__,
            "ctas": s.ctas,
        }
        for p, s in PLATFORM_SPECS.items()
    }


@app.get("/brands")
def brands():
    return [{"slug": b.slug, "name": b.name, "url": b.url} for b in load_brands().values()]


@app.get("/brands/{slug}", response_model=BrandProfile)
def brand(slug: str):
    b = load_brands().get(slug)
    if not b:
        raise HTTPException(404, f"unknown brand '{slug}'")
    return b


@app.post("/brands/extract", response_model=BrandProfile)
def extract(req: ExtractRequest):
    from ..brand.extractor import extract_brand

    try:
        return extract_brand(req.url, sample_image=req.sample_image)
    except Exception as e:
        raise HTTPException(400, f"extraction failed: {e}")


@app.post("/generate", response_model=AdSet)
def generate(req: GenerateRequest):
    b = load_brands().get(req.brand)
    if not b:
        raise HTTPException(404, f"unknown brand '{req.brand}'")
    router = get_llm(configs=req.llm) if req.llm else None
    try:
        return generate_adset(b, req, llm=router)
    except Exception:
        # rendering unavailable (e.g. serverless) — fall back to copy-only
        copies = generate_copy(b, req.platforms, req.objective, req.n_variants, req.language, llm=router)
        adset = AdSet(brand=b.slug, objective=req.objective)
        from ..models import AdVariant

        for platform, variants in copies.items():
            for c in variants:
                adset.variants.append(AdVariant(
                    id=f"{b.slug}-{platform.value}-{c.variant}",
                    platform=platform, objective=req.objective, ad_copy=c,
                ))
        return adset


@app.post("/autopilot/launch")
def launch(req: LaunchRequest):
    from ..autopilot import Autopilot

    router = get_llm(configs=req.llm) if req.llm else None
    ap = Autopilot(dry_run=req.dry_run, confirm_token=req.confirm_token, llm=router)
    try:
        results = ap.launch(
            req.brand, req.objective, req.daily_budget, platforms=req.platforms,
            language=req.language, n_variants=req.n_variants, formats=req.formats,
            want_images=req.want_images, want_video=req.want_video,
        )
    except Exception as e:
        raise HTTPException(400, str(e))
    return {
        "brand": req.brand,
        "dry_run": req.dry_run,
        "campaigns": [
            {
                "platform": r["plan"].platform.value,
                "daily_budget": r["plan"].daily_budget,
                "campaign_id": r["campaign"].id,
                "external_id": r["result"].external_id,
                "status": r["campaign"].status.value,
                "result": r["result"].message,
                "payload": r["result"].payload,
            }
            for r in results
        ],
    }


@app.post("/autopilot/optimize")
def optimize(req: OptimizeRequest):
    from ..autopilot import Autopilot

    ap = Autopilot(dry_run=req.dry_run, confirm_token=req.confirm_token)
    actions = ap.optimize(req.brand, apply=req.apply)
    return {"actions": [a.__dict__ for a in actions]}


@app.get("/campaigns")
def campaigns(brand: str | None = None):
    store = get_store()
    return [c.model_dump() for c in store.list_campaigns(brand)]
