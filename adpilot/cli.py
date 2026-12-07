"""AdPilot command line.

Examples:
    adpilot brands
    adpilot extract https://cyprus-lifestyle.vercel.app
    adpilot generate --brand cyprus-lifestyle --platforms meta,linkedin --objective subscriptions --formats square,story --variants 2 --video
    adpilot plan --brand add-academy --objective leads --budget 40
    adpilot launch --brand add-academy --objective leads --budget 40     # dry-run
    adpilot optimize --brand add-academy --simulate                       # see the optimiser act
    adpilot serve
"""
from __future__ import annotations

from typing import Optional

import typer

from .config import get_brand, get_settings, load_brands
from .models import AdRequest, CreativeFormat, Objective, Platform

app = typer.Typer(add_completion=False, help="AdPilot — your in-house AI marketing team.")


def _platforms(value: Optional[str]) -> list[Platform]:
    if not value:
        return [Platform.meta]
    return [Platform(p.strip()) for p in value.split(",") if p.strip()]


def _formats(value: Optional[str]) -> list[CreativeFormat]:
    if not value:
        return [CreativeFormat.square]
    return [CreativeFormat(f.strip()) for f in value.split(",") if f.strip()]


@app.command("brands")
def cmd_brands():
    """List configured brands."""
    for b in load_brands().values():
        typer.echo(f"{b.slug:22}  {b.name}  ({b.url})")


@app.command("extract")
def cmd_extract(url: str, save: bool = typer.Option(False, help="print YAML you can paste into brands.yaml")):
    """Extract a brand profile from a URL."""
    from .brand.extractor import extract_brand

    b = extract_brand(url)
    if save:
        import yaml

        data = b.model_dump(exclude_none=True)
        typer.echo(yaml.safe_dump({b.slug: data}, sort_keys=False, allow_unicode=True))
    else:
        typer.echo(b.model_dump_json(indent=2))


@app.command("providers")
def cmd_providers():
    """Show the configured LLM failover chain + store/image/video providers (no keys)."""
    from .config import get_settings
    from .providers.llm import describe_chain

    s = get_settings()
    chain = describe_chain(s)
    if not chain:
        typer.echo("LLM: offline (echo) — set ADPILOT_LLM_CHAIN + keys for real copy")
    else:
        typer.echo("LLM failover chain (first usable wins):")
        for i, c in enumerate(chain, 1):
            mark = "✓ key" if c["has_key"] else "· no key (skipped)"
            typer.echo(f"  {i}. {c['provider']:10} {c['model']:28} {mark}")
    typer.echo(f"store: {s.store_backend}   image: {s.image_provider}   video: {s.video_provider}")
    typer.echo(f"live confirm token set: {bool(s.live_confirmation_token)}")


@app.command("generate")
def cmd_generate(
    brand: str = typer.Option(...),
    platforms: str = typer.Option("meta"),
    objective: Objective = typer.Option(Objective.traffic),
    formats: str = typer.Option("square"),
    variants: int = typer.Option(2),
    language: Optional[str] = typer.Option(None),
    images: bool = typer.Option(True, help="render image creatives"),
    video: bool = typer.Option(False, help="also render a template video"),
):
    """Generate copy + creatives for a brand."""
    from .generate import generate_adset

    b = get_brand(brand)
    req = AdRequest(
        brand=brand, platforms=_platforms(platforms), objective=objective,
        formats=_formats(formats), n_variants=variants,
        language=language or (b.languages[0] if b.languages else "en"),
        want_images=images, want_video=video, landing_url=b.default_landing_url,
    )
    adset = generate_adset(b, req)
    for v in adset.variants:
        c = v.ad_copy
        typer.echo(f"\n[{v.platform.value} · {c.variant} · {c.angle}] {c.headline}")
        typer.echo(f"  {c.primary_text}")
        typer.echo(f"  CTA: {c.cta}   ({c.extra.get('source','?')})")
        for cr in v.creatives:
            typer.echo(f"  -> {cr.image_path or cr.video_path}")
    typer.echo(f"\nOutput dir: {get_settings().out_dir / b.slug}")


@app.command("plan")
def cmd_plan(brand: str = typer.Option(...), objective: Objective = typer.Option(Objective.traffic),
             budget: float = typer.Option(30.0)):
    """Show the channel + budget plan for a brand."""
    from .autopilot.strategy import classify, plan_channels

    b = get_brand(brand)
    typer.echo(f"{b.name}: category = {classify(b)}")
    for p in plan_channels(b, objective, budget, max_per_channel=get_settings().max_daily_budget):
        typer.echo(f"  {p.platform.value:10}  {b.currency} {p.daily_budget:.2f}/day  ({p.objective.value})")


@app.command("launch")
def cmd_launch(
    brand: str = typer.Option(...),
    objective: Objective = typer.Option(Objective.traffic),
    budget: float = typer.Option(30.0),
    platforms: Optional[str] = typer.Option(None),
    variants: int = typer.Option(2),
    live: bool = typer.Option(False, help="DANGER: actually create paused campaigns (needs ADPILOT_LIVE_CONFIRM)"),
    confirm: str = typer.Option("", help="confirmation token; must match ADPILOT_LIVE_CONFIRM"),
    images: bool = typer.Option(True),
):
    """Plan + generate + create campaigns (dry-run by default)."""
    from .autopilot import Autopilot

    ap = Autopilot(dry_run=not live, confirm_token=confirm)
    results = ap.launch(brand, objective, budget,
                        platforms=_platforms(platforms) if platforms else None,
                        n_variants=variants, want_images=images)
    for r in results:
        res = r["result"]
        typer.echo(f"\n{r['plan'].platform.value}  budget={r['plan'].daily_budget}  "
                   f"{'DRY-RUN' if res.dry_run else 'LIVE'}  {res.message}")
        if res.dry_run:
            typer.echo(f"  campaign obj: {res.payload.get('campaign')}")


@app.command("optimize")
def cmd_optimize(brand: Optional[str] = typer.Option(None),
                 apply: bool = typer.Option(False),
                 simulate: bool = typer.Option(False, help="seed synthetic metrics to see the optimiser act")):
    """Run the budget optimiser over stored campaigns."""
    from .autopilot import Autopilot

    ap = Autopilot(dry_run=True)
    if simulate:
        ap.simulate_metrics(brand)
    for a in ap.optimize(brand, apply=apply):
        typer.echo(f"  {a.action:6}  {a.campaign_id}  -> {a.new_daily_budget:.2f}  ({a.reason})")


@app.command("serve")
def cmd_serve(host: str = "127.0.0.1", port: int = 8000):
    """Run the HTTP API."""
    import uvicorn

    uvicorn.run("adpilot.api.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
