"""Autopilot orchestration — the loop that ties everything together.

    launch()        strategy -> generate ads -> create (paused/dry-run) campaigns -> store
    sync_metrics()  pull live performance into the store (live only)
    optimize()      recommend budget actions; optionally apply them (respecting dry-run)
    run_once()      launch if nothing exists yet, else sync + optimize

Safe by construction: it uses the publisher registry, so every write inherits the
dry-run default and spend guard. Going live is an explicit choice
(``dry_run=False`` + a matching confirmation token).
"""
from __future__ import annotations

import random
import uuid
from typing import Optional

from ..config import Settings, get_brand, get_settings
from ..generate import generate_adset
from ..generate.creative import CreativeRenderer
from ..models import AdRequest, Campaign, CampaignStatus, CreativeFormat, Metrics, Objective, Platform
from ..platforms.base import SpendGuard
from ..platforms.registry import get_publisher
from ..store.base import Store
from ..store import get_store
from .optimizer import Action, optimize as _optimize
from .strategy import ChannelPlan, plan_channels


class Autopilot:
    def __init__(
        self,
        store: Optional[Store] = None,
        dry_run: bool = True,
        confirm_token: str = "",
        settings: Optional[Settings] = None,
        llm=None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store or get_store()
        self.dry_run = dry_run
        self.confirm_token = confirm_token
        self.llm = llm
        self.guard = SpendGuard(
            max_daily_budget=self.settings.max_daily_budget,
            max_total_budget=self.settings.max_total_budget,
        )

    # --------------------------------------------------------------------- #
    def launch(
        self,
        brand_slug: str,
        objective: Objective,
        total_daily_budget: float,
        platforms: Optional[list[Platform]] = None,
        language: Optional[str] = None,
        n_variants: int = 2,
        formats: Optional[list[CreativeFormat]] = None,
        want_images: bool = True,
        want_video: bool = False,
    ) -> list[dict]:
        brand = get_brand(brand_slug)
        language = language or (brand.languages[0] if brand.languages else "en")
        formats = formats or [CreativeFormat.square]
        plans: list[ChannelPlan] = plan_channels(
            brand, objective, total_daily_budget,
            max_per_channel=self.settings.max_daily_budget, platforms=platforms,
        )

        need_render = want_images or want_video
        renderer = CreativeRenderer().__enter__() if need_render else None
        results: list[dict] = []
        try:
            for plan in plans:
                req = AdRequest(
                    brand=brand_slug, platforms=[plan.platform], objective=objective,
                    formats=formats, n_variants=n_variants, language=language,
                    landing_url=brand.default_landing_url, want_images=want_images,
                    want_video=want_video,
                )
                adset = generate_adset(brand, req, renderer=renderer, settings=self.settings, llm=self.llm)
                self.store.save_adset(adset)

                campaign = Campaign(
                    id=uuid.uuid4().hex[:12], brand=brand_slug, platform=plan.platform,
                    objective=objective, daily_budget=plan.daily_budget, currency=brand.currency,
                    landing_url=brand.default_landing_url,
                    variant_ids=[v.id for v in adset.variants],
                )
                publisher = get_publisher(
                    plan.platform, dry_run=self.dry_run, confirm_token=self.confirm_token,
                    spend_guard=self.guard, settings=self.settings,
                )
                result = publisher.create_campaign(campaign, adset.variants)
                campaign.external_id = result.external_id
                campaign.status = CampaignStatus.draft if result.dry_run else CampaignStatus.paused
                self.store.save_campaign(campaign)
                results.append({"plan": plan, "campaign": campaign, "result": result, "adset": adset})
        finally:
            if renderer is not None:
                renderer.__exit__(None, None, None)
        return results

    # --------------------------------------------------------------------- #
    def sync_metrics(self, brand: Optional[str] = None) -> list[Campaign]:
        campaigns = self.store.list_campaigns(brand)
        for c in campaigns:
            publisher = get_publisher(
                c.platform, dry_run=self.dry_run, confirm_token=self.confirm_token,
                spend_guard=self.guard, settings=self.settings,
            )
            metrics = publisher.metrics(c)
            if metrics.impressions or metrics.spend:
                c.metrics = metrics
                self.store.save_campaign(c)
        return campaigns

    def optimize(self, brand: Optional[str] = None, apply: bool = False) -> list[Action]:
        campaigns = self.store.list_campaigns(brand)
        actions = _optimize(campaigns, self.guard)
        if apply:
            by_id = {c.id: c for c in campaigns}
            for a in actions:
                c = by_id.get(a.campaign_id)
                if not c:
                    continue
                publisher = get_publisher(
                    c.platform, dry_run=self.dry_run, confirm_token=self.confirm_token,
                    spend_guard=self.guard, settings=self.settings,
                )
                if a.action == "pause":
                    publisher.pause(c)
                    c.status = CampaignStatus.paused if not self.dry_run else c.status
                elif a.action in ("scale", "trim") and a.new_daily_budget != c.daily_budget:
                    publisher.update_budget(c, a.new_daily_budget)
                    c.daily_budget = a.new_daily_budget
                self.store.save_campaign(c)
        return actions

    def run_once(self, brand_slug: str, objective: Objective, total_daily_budget: float, **kw) -> dict:
        existing = self.store.list_campaigns(brand_slug)
        if not existing:
            launched = self.launch(brand_slug, objective, total_daily_budget, **kw)
            return {"phase": "launch", "launched": len(launched), "results": launched}
        self.sync_metrics(brand_slug)
        actions = self.optimize(brand_slug, apply=True)
        return {"phase": "optimize", "actions": actions}

    # --------------------------------------------------------------------- #
    def simulate_metrics(self, brand: Optional[str] = None, seed: int = 7) -> list[Campaign]:
        """DEMO/TEST ONLY: assign plausible random metrics so the optimiser has
        something to act on without a live ad account. Never used in production."""
        rng = random.Random(seed)
        campaigns = self.store.list_campaigns(brand)
        for c in campaigns:
            impressions = rng.randint(8_000, 60_000)
            ctr = rng.uniform(0.004, 0.03)
            clicks = int(impressions * ctr)
            spend = round(c.daily_budget * rng.uniform(3, 7), 2)  # a few days of spend
            cvr = rng.uniform(0.0, 0.06)
            conversions = int(clicks * cvr)
            revenue = round(conversions * rng.uniform(20, 120), 2)
            c.metrics = Metrics(impressions=impressions, clicks=clicks, spend=spend,
                                conversions=conversions, revenue=revenue)
            self.store.save_campaign(c)
        return campaigns
