# AdPilot — HANDOVER

**Date:** 2026-12-07 · **Version:** 0.2 · **Status:** ✅ working (historical snapshot — the suite has since grown; see the README "Testing" section)

This document lets a new Claude session (e.g. on a different account) pick up
exactly where this one stopped. Give the new session **this file + the project
zip** and say: *"Continue AdPilot from HANDOVER.md."*

---

## What this is

A self-hosted Python "AI marketing team" (a buildable alternative to Playad):
brand extraction → ad **copy + image + video** generation per platform →
**autopilot** campaign launch/optimise with spend safety rails. Serves four of
Daniel's brands from one `brands.yaml`: `add-solutions`, `add-academy`,
`transilvania-times`, `cyprus-lifestyle`.

Full project lives in this folder; the delivered zip is `adpilot.zip`.

---

## Current status (verified this session)

- `python scripts/demo.py` generates **16 real creatives + 2 videos** across the 4 brands (offline, no keys) → `samples/index.html`.
- `pytest -q` → **19 passed** at the time of this handover (specs, copy limits, strategy, optimiser, dry-run safety, **LLM failover**). The current suite is much larger (504 at the ops track); run it rather than trusting this number.
- API imports and all routes present: `/generate`, `/autopilot/launch|optimize`, `/brands*`, `/platforms`, `/campaigns`.

## What changed this session (v0.1 → v0.2)

1. **Multi-provider LLM failover router** — `adpilot/providers/llm.py`.
   - Providers: **openai, anthropic, gemini, openrouter** (one interface).
   - An ordered **chain**: tries each in order, auto-switches to the next on ANY
     failure (quota/credits exhausted, 429, auth, network, bad JSON). This is the
     *"when I run out of tokens, change to another LLM"* behaviour.
   - **Backend-pluggable keys**: keys/models come from env **or** per-request.
     The API accepts an `llm` field (list of `{provider, api_key, model, base_url}`)
     on `/generate` and `/autopilot/launch`. Request keys override env and are
     **never persisted or logged**.
   - Env chain: `ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter` + each
     provider's key/model. Offline (`echo`) still works with no keys.
2. **Convex store** (replaces Supabase) — `adpilot/store/convex_store.py` +
   `convex/` (schema.ts, ads.ts, README). `ADPILOT_STORE=convex` + `CONVEX_URL`.
   `get_store()` (`adpilot/store/__init__.py`) now dispatches json|convex.
3. **Cloudflare deployment** (replaces Vercel) — `deploy/cloudflare/`
   (Dockerfile running FastAPI + Chromium + ffmpeg, `wrangler.jsonc`, Worker that
   routes `/api/adpilot/*` to a Cloudflare Container, README). Vercel files removed.
4. Threaded the `llm` override through `generate.copy`, `generate.generate_adset`,
   `Autopilot`, and the API. Added `.env.example` + failover tests.

---

## How to run (new environment)

```bash
cd adpilot
pip install -r requirements-render.txt
python -m playwright install chromium        # needs ffmpeg on PATH too
pytest -q                                     # 19 pass
python scripts/demo.py                        # → samples/index.html
adpilot serve                                 # API on :8000 ( /docs )
```

### Use real LLM keys with failover
```bash
export ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter
export ANTHROPIC_API_KEY=...  OPENAI_API_KEY=...  GEMINI_API_KEY=...  OPENROUTER_API_KEY=...
adpilot generate --brand cyprus-lifestyle --platforms meta,linkedin --objective subscriptions
```
Or pass keys per request (backend-pluggable):
```jsonc
POST /generate
{ "brand":"add-academy", "platforms":["meta"], "objective":"leads",
  "llm":[ {"provider":"anthropic","api_key":"...","model":"claude-3-5-sonnet-latest"},
          {"provider":"openrouter","api_key":"...","model":"openai/gpt-4o-mini"} ] }
```

### Convex + Cloudflare
- `convex/README.md` — `npx convex dev` → set `CONVEX_URL`, `ADPILOT_STORE=convex`, `pip install convex`.
- `deploy/cloudflare/README.md` — `wrangler secret put ...` then `wrangler deploy`.

---

## What remains (next steps, prioritised)

1. **Wire into Daniel's real repo + DB.** Still need one of: the GitHub repo URL
   (the **GitHub MCP is now available** this session, so a new session can read/push
   directly once he shares it), the Convex schema/`/api` layout, or a desktop folder
   link. Then: finalise `ConvexStore` field mapping to his tables and add the
   Next.js/route callers in his style.
2. **Reconcile top-level docs.** `README.md` and `INTEGRATION.md` still describe the
   *old* Vercel/Supabase targets in places. The authoritative new docs are
   `.env.example`, `convex/README.md`, `deploy/cloudflare/README.md`. Update README's
   Deployment + Providers sections to Cloudflare/Convex + the 4-provider chain.
3. **Confirm model names.** Defaults (`claude-3-5-sonnet-latest`, `gpt-4o-mini`,
   `gemini-2.0-flash`, `openai/gpt-4o-mini`) are placeholders — set current ones.
4. **Google & LinkedIn live publish** — payload builders done; wire their auth
   clients (google-ads lib / LinkedIn REST). Meta + TikTok create chains are real.
5. Optional: usage/cost logging per provider; multiple keys per provider for rotation
   (the chain already supports listing the same provider twice with different keys).

---

## Key files

| Area | File |
|---|---|
| LLM router + providers | `adpilot/providers/llm.py` |
| Copy gen (LLM/offline) | `adpilot/generate/copy.py` |
| Image/video render | `adpilot/generate/creative.py`, `generate/video.py` |
| Platforms + safety | `adpilot/platforms/` (`base.py`, `meta.py`, `registry.py`) |
| Autopilot | `adpilot/autopilot/` (`strategy.py`, `orchestrator.py`, `optimizer.py`) |
| Store seam | `adpilot/store/` (`base.py`, `jsonstore.py`, `convex_store.py`) |
| API | `adpilot/api/app.py`, `schemas.py` |
| Convex backend | `convex/schema.ts`, `convex/ads.ts` |
| Cloudflare | `deploy/cloudflare/` |
| Config/env | `adpilot/config.py`, `.env.example` |

---

## Note on "credits"

The LLM **chain** solves running out of credits **for the ad generator** — it
auto-switches providers. Your **Claude account** credits are separate: to keep
building AdPilot itself on another account, hand that session this `HANDOVER.md`
plus `adpilot.zip`. Everything needed to continue is in them.
