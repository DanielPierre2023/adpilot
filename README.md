# AdPilot — your in-house AI marketing team

A self-hosted, framework-agnostic Python engine that does what tools like Playad
charge $59–$1,799/mo for: **learn a brand → generate ad copy + image + video
creatives per platform → (with your credentials) launch and optimise campaigns**
— with spend safety rails throughout.

Built to run standalone *and* to drop into the **cyprus-lifestyle** backend
(deployed on **Cloudflare** with a **Convex** database), serving multiple
properties from one engine:

| Brand | What it is |
|---|---|
| `add-solutions` | ADD Individual Solutions — premium AI engineering & web dev (B2B) |
| `add-academy` | ADD Academica — "Build LLMs from Scratch" course platform |
| `transilvania-times` | Independent Transylvania news outlet |
| `cyprus-lifestyle` | Multilingual Cyprus property & lifestyle magazine |

> It ran fully offline (no API keys) to generate the 16 creatives + 2 videos in
> `samples/` — open **`samples/index.html`** to see them.

---

## Features

The studio (`/app`) is a multi-tenant SaaS: accounts, members and plans, every record
scoped to its account. What a signed-in team can do:

- **Brands** — add a brand by URL; the site is mapped, each product/section understood,
  and a brand profile (colours, fonts, voice) built. **Brand memory** keeps the voice,
  rules and feedback, versioned, and leads every copy prompt.
- **Creatives** — agency-grade copy, AI or composed images in every placement
  (`/render/placements`), editable creative documents with versions, and a
  pre-flight **creative score** with fixes.
- **Video** — async render jobs: storyboard, AI footage (Kling / Seedance via fal.ai,
  Veo, Runway) or still scenes, voice-over, an editable timeline and Range streaming.
- **Guided forms** — every field in every form carries a "?" that explains what to put
  in it, with an example and a link to the Help article, and free-text fields (briefs,
  scripts, descriptions) offer example templates to insert; five languages. Videos and
  generated campaigns can be deleted from the dashboard.
- **Creative tools** — *Animate a creative* turns any generated picture into a short
  image-to-video clip; the *Product studio* makes packshots and lifestyle scenes from one
  product photo (Product Lock keeps the product pixel-true). Both are metered like the
  pictures and videos they produce, and run on the account's own keys when it has them.
  A *Presenter* spot makes a person from an uploaded photo say a script (UGC-style
  talking avatar, house voice) — metered as standard video, always on AdPilot credits.
- **Publishing** — one composer for Facebook, Instagram, LinkedIn, TikTok, X,
  Pinterest, YouTube, Threads and Google Business: several destinations per post,
  per-network previews and spec checks, a calendar, retries with back-off and a
  dead-letter state, and Facebook-native scheduling.
- **Compliance and provenance** — the shield checks claims per market; AI media is
  marked (IPTC/XMP digital source type, optional C2PA signing) for EU AI Act Art. 50.
- **Competitor radar and market expansion** — Meta Ad Library scans, beats, and
  localised plans per market and holiday calendar.
- **Billing** — Stripe Checkout and Customer Portal, plans, credit packs and add-ons,
  granted only by the signed webhook; credits are reserved before work and refunded
  on failure.
- **Agency** — client workspaces with per-member client access, approval requests
  with signed review links and pinned comments (posts wait for sign-off when a client
  requires it), white-label review pages and custom domains, paid-ad launches with
  spend caps and typed confirmation, a usage CSV per client, and a public REST API
  (`/api/v1`) plus an MCP server (`/mcp`) on scoped API keys.
- **Operations** — password reset, invites, admin 2FA, consent, GDPR export and erase,
  nonce CSP, structured logs, metrics, store-backed rate limits and a maintenance cron.

Engineering contracts (authorization, tenant records, encryption, entitlements, jobs,
connectors, studio extensions) are documented in `ARCHITECTURE.md`.

---

## What this replaces (and the honest cost picture)

Playad bundles five jobs. Decomposed, they are very different in difficulty:

| Job | In AdPilot | Difficulty / cost to run yourself |
|---|---|---|
| Brand extraction from a URL | `adpilot/brand/extractor.py` | Trivial. Free. |
| Ad **copy** generation | `adpilot/generate/copy.py` | Cheap — cents per batch with an LLM key, free offline. |
| **Image** creatives | `adpilot/render/` (Pillow layout engine, every placement) | Free to render; the AI background costs credits. |
| **Video** creatives | `adpilot/generate/video.py` | Free (ffmpeg), or paid AI video via API. |
| **Autopilot** media buying + optimisation | `adpilot/platforms/*`, `adpilot/autopilot/*` | **This is the hard part** — each ad platform needs a developer app, OAuth, review, and real-money budget logic. |

The takeaway: the "write a lot of ads" need is the cheap, fully-buildable part.
The autopilot layer is where a SaaS earns its fee — AdPilot gives you a complete,
**dry-run-safe** implementation with Meta as a full reference, but going live
means bringing your own platform credentials and approvals (see
[Going live](#going-live-real-campaigns)).

---

## Quickstart

```bash
cd adpilot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-render.txt      # core + rendering
python -m playwright install chromium        # one-time, for image/video
# ffmpeg must be on PATH (apt-get install ffmpeg / brew install ffmpeg)

# see the whole thing run on all 4 brands, offline:
python scripts/demo.py
open samples/index.html
```

No API keys required — copy comes from the offline template writer and creatives
are rendered locally. Add an LLM key later for top-tier copy (see
[Providers](#providers)).

### CLI

```bash
adpilot brands                       # list configured brands
adpilot extract https://yoursite.com # learn a brand from a URL (prints a profile)
adpilot generate --brand cyprus-lifestyle --platforms meta,linkedin \
        --objective subscriptions --formats square,story --variants 2 --video
adpilot plan     --brand add-academy --objective leads --budget 40
adpilot launch   --brand add-academy --objective leads --budget 40   # DRY RUN
adpilot optimize --brand add-academy --simulate                      # see the optimiser act
adpilot serve                        # run the HTTP API on :8000
```

(If you didn't `pip install -e .`, use `python -m adpilot.cli ...`.)

### Run the studio locally

```bash
pip install -r requirements.txt
ADPILOT_STORE=json ADPILOT_AUTH_SECRET=$(python -c "import secrets;print(secrets.token_urlsafe(48))") \
  uvicorn adpilot.api.app:app --port 8000
# open http://127.0.0.1:8000/app — the first account created is the owner
```

### Production setup (summary)

Copy `.env.example` to `.env` (or set the same names as Worker secrets) and see
`deploy/cloudflare/README.md` for the full owner runbook. The minimum for a public
deployment:

- `ADPILOT_BACKEND_KEY` on Convex **and** the backend, `ADPILOT_AUTH_SECRET`,
  `ADPILOT_ENCRYPTION_KEY`, `ADPILOT_PUBLIC_ORIGIN`, `ADPILOT_SETUP_TOKEN` for the
  first (owner) account;
- `ADPILOT_CRON_SECRET` plus cron calls to `/publish/run-due`, `/jobs/run` and
  `/ops/maintenance/run`;
- an email provider (`RESEND_API_KEY` or SMTP) for verification, reset and invites;
- Stripe (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`; `scripts/stripe_bootstrap.py`
  creates the products) before paid plans are sold;
- the Meta app and the other network apps you want to publish to.

---

## Architecture

```
                 brands.yaml ─┐         ┌─ providers/ (LLM · images · video)
                              ▼         ▼        swappable, offline by default
   URL ──► brand/extractor ──► BrandProfile ──► generate/
                                               ├─ copy.py      (per-platform, LLM or offline)
                                               ├─ creative.py  (HTML→Chromium PNG)
                                               └─ video.py     (scenes→ffmpeg MP4)
                                                     │
                                                     ▼  AdSet (copy + creatives)
   autopilot/                                        │
   ├─ strategy.py   brand+objective+budget → channel plan
   ├─ orchestrator  ── generate ─► platforms/ (publishers, DRY-RUN + spend guard)
   └─ optimizer.py  metrics → budget actions        │
                                                     ▼
                                   store/ (JSONStore default · Convex)
                                                     │
                                  api/ (FastAPI) ─► Cloudflare Worker + Container
```

Module map:

- **`models.py`** — typed core (`BrandProfile`, `AdCopy`, `Creative`, `AdVariant`, `Campaign`, `Metrics`).
- **`config.py`** — settings from env; loads `brands.yaml`.
- **`brand/extractor.py`** — URL → `BrandProfile` (colours, fonts, copy, products).
- **`generate/`** — copy, image and video generation + orchestration.
- **`platforms/`** — `specs.py` (sizes/limits/CTAs), `base.py` (safety), one adapter per platform, `registry.py`.
- **`autopilot/`** — strategy, orchestrator, optimizer.
- **`store/`** — persistence interface + JSON default (**your DB plugs in here**).
- **`api/`** — FastAPI app (served by a Cloudflare Container; see `deploy/cloudflare/`).

---

## Providers

Pick per capability; everything defaults to offline/free.

| Capability | Env | Options |
|---|---|---|
| Copywriter | `ADPILOT_LLM_CHAIN` | ordered failover chain of `openai` · `anthropic` · `gemini` · `openrouter` (default offline `echo`) |
| Hero images | `ADPILOT_IMAGE_PROVIDER` | `none` (gradient, default) · `openai` |
| Video | `WAVESPEED_API_KEY` · `FAL_KEY` · `GEMINI_API_KEY` · `RUNWAYML_API_SECRET` | async render jobs: WaveSpeed.ai (house only, first choice), Kling 3.0 / Seedance 2.0 (fal.ai — also what customers bring their own video key for), Runway Gen-4.5, Veo (only with `ADPILOT_VEO_MODEL_<Q>`) with failover; no key = motion graphic (ffmpeg) |

**LLM failover + backend-pluggable keys.** The copywriter is a *chain*: it tries
each provider in order and automatically switches to the next on any failure —
quota/credits exhausted, rate limit, auth, network, bad JSON. So when one key runs
dry, generation keeps going.

```bash
ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter
ANTHROPIC_API_KEY=...  OPENAI_API_KEY=...  GEMINI_API_KEY=...  OPENROUTER_API_KEY=...
```

Keys can also be passed **per request** by your backend (overrides env, never
persisted or logged) — ideal for rotating keys without a redeploy:

```jsonc
POST /generate
{ "brand":"cyprus-lifestyle", "platforms":["meta"], "objective":"subscriptions",
  "llm":[ {"provider":"anthropic","api_key":"...","model":"claude-3-5-sonnet-latest"},
          {"provider":"openrouter","api_key":"...","model":"openai/gpt-4o-mini"} ] }
```

List the same provider twice with different keys to rotate across keys too. Copy
quality scales sharply with a real model (and gives on-language Romanian/Greek
copy); offline `echo` stays as the always-available fallback. See `.env.example`.

---

## Brands (`brands.yaml`)

Each brand's profile drives copy, creative colours and channel strategy. Edit by
hand or generate a draft:

```bash
adpilot extract https://yoursite.com --save   # prints YAML to paste into brands.yaml
```

Colours use roles (`primary`/`secondary`/`accent`/`bg`/`fg`); the renderer picks a
light *or* dark treatment automatically from your background colour and always
enforces text contrast.

---

## HTTP API

```
GET  /health
GET  /providers                     # configured LLM chain + store/image/video (no secrets)
GET  /platforms                     # sizes, limits, CTAs per platform
GET  /brands  ·  GET /brands/{slug}
POST /brands/extract   {url}
POST /generate         AdRequest → AdSet (copy always; creatives if renderer available)
POST /autopilot/launch LaunchRequest  (dry-run unless dry_run=false + confirm_token)
POST /autopilot/optimize
GET  /campaigns
```

The feature routers (`adpilot/api/routers.py`) add, among others: `/creatives/*`,
`/render/*`, `/studio/*`, `/video`, `/videos/*`, `/publish*`, `/networks*`,
`/connect/{network}/*`, `/jobs/*`, `/billing/*`, `/score/*`, `/memory/*`, `/shield/*`,
`/radar/*`, `/expand/*`, `/agency/*`, `/approvals/*`, `/ads/*`, `/api/v1/*` and `/mcp`.
Every route needs a session and a role unless it is on the reviewed public list
(`tests/test_route_authorization.py`).

Run locally: `adpilot serve` → http://127.0.0.1:8000/docs (interactive Swagger).

---

## Deployment (Cloudflare + Convex)

AdPilot runs as a **Cloudflare Container** (the slim root `Dockerfile`: FastAPI +
Pillow renderer + bundled Noto fonts; no Chromium, no ffmpeg) behind a **Worker** that
routes `/api/adpilot/*` to it. State lives in **Convex**.

```
Cloudflare Worker  ──►  Cloudflare Container (FastAPI + Pillow renderer)
  /api/adpilot/*            copy · creatives · autopilot
                                     │
                                     ▼
                              Convex (campaigns, ad sets)
```

- **Cloudflare** — `deploy/cloudflare/` has `wrangler.jsonc` (which builds the root
  `Dockerfile`) and the Worker. `deploy/cloudflare/Dockerfile` is an optional, larger
  image with Chromium + ffmpeg that wrangler does not use. `wrangler secret put ANTHROPIC_API_KEY` (etc.), then `wrangler deploy`.
  Full steps in `deploy/cloudflare/README.md`.
- **Convex** — set `ADPILOT_STORE=convex` + `CONVEX_URL`. The `convex/` folder has
  the schema + functions; `convex/README.md` has setup (`npx convex dev`).
- **Rendering** lives in the same container: image creatives are laid out and drawn
  by `adpilot/render/` with Pillow (multi-script fonts, RTL shaping via libraqm +
  libfribidi, SVG logos via resvg), so no browser is needed. Chromium-only features
  (HTML templates, section screenshots) are off in this image; `GET /diag` reports
  them under `renderer` (`html_templates: false`).
- **Operations** — sizing, rate limits, staging, observability, backups and the
  restore drill are in `deploy/cloudflare/README.md`; the env switches are in
  `.env.example` ("Operations") and `ARCHITECTURE.md` ("Operational notes").

**Database seam.** AdPilot persists through the `Store` interface
(`adpilot/store/base.py`). Default is a JSON file store; `ConvexStore`
(`adpilot/store/convex_store.py`) is wired in. To use a different DB, implement
`Store` against it and set it via `get_store()` — nothing else changes.

---

## Going live (real campaigns)

Tenants launch paid ads from the studio through `/ads/launch/preview` and
`/ads/launch/confirm`: their own connected ad account, spend caps set first, a typed
confirmation and the password, campaigns created **PAUSED**. `/autopilot/launch` and
`/autopilot/optimize` are dry-run only over HTTP. For the CLI / house workspace with
operator credentials, live publishing is **off by default and gated three ways**:

1. `dry_run=false` **and** a `confirm_token` matching `ADPILOT_LIVE_CONFIRM`.
2. Daily budget must be within `ADPILOT_MAX_DAILY_BUDGET` (the spend guard rejects the call otherwise).
3. Campaigns are always created **PAUSED** — nothing spends until you unpause in the platform's Ads Manager.

Each platform also needs its own developer access before it can go live:

| Platform | You need | Status in AdPilot |
|---|---|---|
| **Meta** | System-user token w/ `ads_management`, ad account, Page | ✅ full reference (create/upload/budget/pause/insights) |
| **Google** | Developer token + OAuth2 + the `google-ads` client | ▶ payload builder; wire to the client |
| **TikTok** | Business API access token + advertiser id | ✅ campaign+ad-group create; add creative upload |
| **LinkedIn** | Marketing Developer app + ad account URN | ▶ payload builder; wire to REST |

Dry-run returns the exact payloads for every object, so you can review everything
before a single request is sent. **Executing ad spend is your decision** — AdPilot
provides the rails; it does not move money on its own.

---

## What I still need from you to tailor the integration

This package was built from your four **public** sites — not your repo or DB
(I don't have access). To wire it precisely into cyprus-lifestyle, share any of:

- the GitHub repo URL (the GitHub integration is connected, so I can read/push), or
- your Convex schema + your `/api` (route) layout, or
- a folder link via the Claude desktop app.

Until then the standalone package runs end-to-end on its own.

---

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest -q                 # the whole Python suite (unit, API, security, ops)
python scripts/check_js.py          # node --check on the studio + extension JS
python scripts/check_lock.py        # requirements.lock is in step with requirements.txt
bash tests/worker/run.sh            # the Cloudflare Worker (vitest, offline)
bash scripts/convex_typecheck.sh    # offline tsc over convex/
bash tests/convex/run.sh            # Convex functions against convex-test (offline after npm install)
python -m pytest -q tests/e2e       # Playwright at 390px (needs `playwright install chromium`)
```

CI (`.github/workflows/ci.yml`) runs all of these; `deploy.yml` deploys only after
the suite is green on `main` and then polls `/ops/readyz` until the new build answers.

## Limitations (honest)

- Offline copy is good, not great — plug in an LLM key for production quality and non-English languages.
- Paid ads on Google Ads and LinkedIn Ads exist only as payload builders (see the table above); tenants can launch
  paid campaigns on Meta only. Organic posting to LinkedIn, Google Business Profile and the other registry networks
  works through each network's OAuth once the operator has registered the platform app (Reddit and Snapchat also
  need the network's partner approval: `REDDIT_API_APPROVED`, `SNAPCHAT_PUBLIC_PROFILE_APPROVED`).
- Without a video provider key, spots are still scenes (Ken Burns + crossfade), not generative footage.
- The creative score is a pre-flight heuristic + LLM review, not a trained performance model; the optimiser acts on real metrics once campaigns run.
- Paid-ad connections exist for Meta; TikTok, Google Ads and LinkedIn have the record structure but no OAuth yet.

## License

Provided to Daniel / your projects for internal use. No warranty. You are
responsible for each ad platform's policies and your ad spend.
