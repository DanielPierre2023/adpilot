# AdPilot skills — the ad-production playbooks

Each folder here is one **skill**: a Markdown playbook (`SKILL.md`, YAML frontmatter + steps),
optional `references/*.md` the playbook tells the producer to read at a given step, and
optional `scripts/*.py` it may run. AdPilot's skill runtime (`adpilot/skills/`) loads them
and lets an LLM follow them step by step, calling the media tools (`adpilot/media/`) to
generate images, video and voice, read product pages, analyse creatives and research
competitor ads — pausing at every approval point the playbook defines.

| Produce… | Skill | Shortcut (`produce`) |
| --- | --- | --- |
| Static image ad from a product photo / URL | `generating-image-ads` | `image_ad` |
| Product photos (packshots, lifestyle, flat lays) | `generating-product-photos` | `product_photos` |
| UGC / creator-style video with voice | `generating-ugc-videos` | `ugc_video` |
| Product commercial video | `generating-ad-videos` | `ad_video` |
| Cartoon / animated video | `generating-cartoon-videos` | `cartoon_video` |
| Clone the structure of an existing video ad | `cloning-video-ads` | `clone_video` |
| Campaign plan (what to make next) | `planning-campaigns` | `campaign` |
| Competitor-ad research ledger | `researching-competitor-ads` | `competitor_research` |
| Audit of the brand's own ads | `analyzing-own-ads` | `own_ads_audit` |
| Ad copy (headline, primary text, CTA) | `writing-ad-copy` | `ad_copy` |
| Resize an ad into the other formats | `adapting-formats` | `adapt_formats` |
| Onboard a brand (profile + products + competitors) | `onboarding-user` | `onboarding` |
| Check which media keys are ready | `setting-up-media` | `setup` |

The rest (`analyzing-brand`, `analyzing-products`, `identifying-competitors`,
`generating-images`, `generating-videos`, `generating-audio`, `generating-ai-actors`,
`generating-storyboards`, `writing-video-scripts`, `writing-video-prompts`) are the building
blocks the producers above trigger as sub-workflows; they can also be run directly by name.

## Running one

```
POST /skills/run
{ "produce": "ugc_video", "brand": "<slug>", "brief": "15s TikTok ad for the spring offer",
  "inputs": {"product_url": "https://…"}, "attachments": [{"name": "pack.jpg", "data": "<base64>"}],
  "dry_run": false, "auto_approve": false, "max_credits": 150 }
```

Poll `GET /skills/jobs/{id}`; when `status` is `awaiting_input`, show `pending_question`
and answer with `POST /skills/jobs/{id}/reply {"answer": "…"}`. When `done`, `asset_urls`
lists what was made (served from `/skills/jobs/{id}/files/…`). `dry_run: true` walks the
whole playbook with free generation previews — the way to test a skill without a key.

## Workspace a job sees

```
inputs/    what the user attached            (read-only)
files/     the job's working folder          (briefs, scripts, ledgers)
media/     everything the media tools render (images, clips, audio)
company/   the brand's persistent folder     (brand.md, competitors.md, product sheets)
```

`company/` is shared by every job of the same brand within one account, so what one job
learns is there for the next. Nothing outside the workspace is reachable from a skill.

## Media keys

House keys, set once by the operator in **Settings → API keys** (or the environment):
`WAVESPEED_API_KEY` or `FAL_KEY` (image + video), `ELEVENLABS_API_KEY` (voice),
`GEMINI_API_KEY` (vision), `FIRECRAWL_API_KEY` (product pages), `SCRAPECREATORS_API_KEY`
(competitor-ad research). `GET /media/status` says what is ready; values are never returned.

## Attribution

These playbooks are ported from **SuperCMO skills**
(https://github.com/SupercmoHQ/superCMO-skills, Apache-2.0), with the paths, tools and setup
rewritten for AdPilot's runtime (workspace folders instead of the CLI's `supercmo-*` folders,
`fetch_file` / `run_script` tools instead of shell commands, keys in AdPilot's settings store).
The media tools are provided through the `supercmo-skills` Python client (same licence,
pinned in `requirements.txt`). Licence and notice: `.claude/licenses/`,
`.claude/THIRD_PARTY_NOTICES.md`. To refresh from upstream, re-copy `skills/*` (drop
`evals/`), re-apply the AdPilot adaptations, and run `python -m pytest -q tests/test_skills_loader.py`.
