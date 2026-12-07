"""End-to-end demo across all four brands.

Runs the real pipeline (offline providers): generate copy + image creatives for a
representative set of platforms/formats, render two template videos, run an
autopilot launch in dry-run, then simulate metrics and show the optimiser act.

Outputs land in ``samples/``:
    samples/<brand>/*.png, *.mp4     the creatives
    samples/manifest.json            every variant's copy + file paths
    samples/autopilot_demo.json      dry-run campaign payloads + optimiser actions
    samples/index.html               a gallery to view everything

Run:  python scripts/demo.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adpilot.autopilot import Autopilot
from adpilot.config import get_brand, get_settings, load_brands
from adpilot.generate import generate_adset
from adpilot.generate.creative import CreativeRenderer
from adpilot.models import AdRequest, CreativeFormat, Objective, Platform

F = CreativeFormat
P = Platform
O = Objective

# (brand, objective, [(platform, formats, want_video)])
PLAN = [
    ("cyprus-lifestyle", O.subscriptions, [
        (P.meta, [F.square, F.story], True),
        (P.linkedin, [F.landscape], False),
    ]),
    ("add-academy", O.leads, [
        (P.meta, [F.square, F.story], False),
        (P.tiktok, [F.story], True),
    ]),
    ("add-solutions", O.leads, [
        (P.linkedin, [F.landscape, F.square], False),
        (P.google, [F.square], False),
    ]),
    ("transilvania-times", O.traffic, [
        (P.meta, [F.square], False),
        (P.google, [F.landscape], False),
    ]),
]


def run() -> dict:
    settings = get_settings()
    manifest: list[dict] = []
    with CreativeRenderer() as renderer:
        for slug, objective, channels in PLAN:
            brand = get_brand(slug)
            print(f"\n=== {brand.name} ({slug}) — {objective.value} ===")
            for platform, formats, want_video in channels:
                req = AdRequest(
                    brand=slug, platforms=[platform], objective=objective,
                    formats=formats, n_variants=2, language="en",
                    landing_url=brand.default_landing_url,
                    want_images=True, want_video=want_video,
                )
                adset = generate_adset(brand, req, renderer=renderer, settings=settings)
                for v in adset.variants:
                    files = [c.image_path or c.video_path for c in v.creatives]
                    manifest.append({
                        "brand": slug, "brand_name": brand.name, "platform": platform.value,
                        "objective": objective.value, "variant": v.ad_copy.variant,
                        "angle": v.ad_copy.angle, "headline": v.ad_copy.headline,
                        "primary_text": v.ad_copy.primary_text, "description": v.ad_copy.description,
                        "cta": v.ad_copy.cta, "files": files,
                    })
                    print(f"  [{platform.value}/{v.ad_copy.variant}] {v.ad_copy.headline}  ({len(files)} file/s)")

    (settings.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # --- autopilot: dry-run launch + simulate + optimise --------------------- #
    ap = Autopilot(dry_run=True)
    launch = ap.launch("cyprus-lifestyle", O.subscriptions, total_daily_budget=45.0, want_images=False)
    ap.simulate_metrics("cyprus-lifestyle")
    actions = ap.optimize("cyprus-lifestyle", apply=False)
    autopilot_out = {
        "launch": [
            {"platform": r["plan"].platform.value, "daily_budget": r["plan"].daily_budget,
             "dry_run": r["result"].dry_run, "message": r["result"].message,
             "campaign_payload": r["result"].payload.get("campaign"),
             "adset_payload": r["result"].payload.get("adset")}
            for r in launch
        ],
        "optimizer_actions": [a.__dict__ for a in actions],
    }
    (settings.out_dir / "autopilot_demo.json").write_text(json.dumps(autopilot_out, indent=2), encoding="utf-8")
    print("\nAutopilot dry-run + optimiser written to samples/autopilot_demo.json")

    _write_gallery(settings.out_dir, manifest, autopilot_out)
    return {"creatives": len(manifest), "out": str(settings.out_dir)}


def _write_gallery(out_dir: Path, manifest: list[dict], autopilot: dict) -> None:
    brands = load_brands()
    by_brand: dict[str, list[dict]] = {}
    for m in manifest:
        by_brand.setdefault(m["brand"], []).append(m)

    cards = []
    for slug, items in by_brand.items():
        b = brands[slug]
        tiles = []
        for m in items:
            for f in m["files"]:
                rel = str(Path(f).relative_to(out_dir))
                is_video = rel.endswith(".mp4")
                media = (f'<video src="{rel}" muted autoplay loop playsinline></video>'
                         if is_video else f'<img src="{rel}" loading="lazy">')
                tiles.append(f'''<figure class="tile">
  {media}
  <figcaption><span class="pill">{m["platform"]} · {m["variant"]}</span>
  <b>{m["headline"]}</b><small>{m["primary_text"]}</small>
  <span class="cta">{m["cta"]}</span></figcaption></figure>''')
        cards.append(f'''<section>
  <h2 style="color:{b.primary_color}">{b.name}</h2>
  <p class="muted">{b.tagline or ""} — {b.url}</p>
  <div class="grid">{''.join(tiles)}</div></section>''')

    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AdPilot — generated ads</title>
<style>
  :root{{ --bg:#0b1120; --fg:#e5e7eb; --muted:#94a3b8; --card:#111827; }}
  *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--fg);
    font-family:'Inter',system-ui,Arial,sans-serif;padding:32px 20px;max-width:1200px;margin:auto}}
  h1{{font-size:28px;margin:0 0 4px}} .sub{{color:var(--muted);margin:0 0 28px}}
  section{{margin:36px 0}} h2{{margin:0 0 2px}} .muted{{color:var(--muted);margin:.2em 0 16px;font-size:14px}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px}}
  .tile{{margin:0;background:var(--card);border:1px solid #1f2937;border-radius:14px;overflow:hidden}}
  .tile img,.tile video{{width:100%;display:block;aspect-ratio:1/1;object-fit:cover;background:#000}}
  figcaption{{padding:12px;display:flex;flex-direction:column;gap:6px}}
  .pill{{align-self:flex-start;font-size:11px;text-transform:uppercase;letter-spacing:.08em;
    color:#0b1120;background:#38bdf8;padding:2px 8px;border-radius:99px;font-weight:700}}
  figcaption b{{font-size:14px;line-height:1.25}} figcaption small{{color:var(--muted);font-size:12px;line-height:1.4}}
  .cta{{align-self:flex-start;border:1px solid #334155;padding:3px 10px;border-radius:8px;font-size:12px;font-weight:700}}
</style></head><body>
<h1>AdPilot — generated ads</h1>
<p class="sub">{len(manifest)} creatives across {len(by_brand)} brands · copy + image + video · rendered offline, no API keys.</p>
{''.join(cards)}
<section><h2>Autopilot (dry-run)</h2>
<p class="muted">Channel plan, campaign payloads and optimiser decisions — nothing was sent to any ad platform.</p>
<pre style="background:#111827;border:1px solid #1f2937;border-radius:12px;padding:16px;overflow:auto;font-size:12px;color:#cbd5e1">{json.dumps(autopilot, indent=2)}</pre>
</section>
</body></html>'''
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print("Gallery written to samples/index.html")


if __name__ == "__main__":
    print(run())
