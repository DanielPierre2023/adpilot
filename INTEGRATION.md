# Integrating AdPilot into cyprus-lifestyle (Cloudflare + Convex)

The drop-in guide for running AdPilot on **Cloudflare** with a **Convex** database
and calling it from your app. Written from your **public** sites only — once you
share the repo / Convex schema I'll tailor the `Store` and routes exactly.

---

## The shape of the integration

```
Your app (Next.js, anywhere)        Cloudflare                         Convex
────────────────────────────        ─────────────────────────────      ──────────────
  fetch("/api/adpilot/...") ─────►  Worker  ──►  Container (FastAPI)  ─► campaigns
                                    routes       copy · creatives         ad sets
                                    + strips     · autopilot
                                    prefix       (Chromium + ffmpeg)
```

- **Worker** routes `/api/adpilot/*` to the container and strips the prefix.
- **Container** runs the whole FastAPI app — copy, autopilot, **and** rendering
  (it ships Chromium + ffmpeg), so there's no separate render worker.
- **Convex** holds campaigns + ad sets via the `Store` seam.

Everything below is in the zip: `deploy/cloudflare/` and `convex/`.

---

## 1. Deploy on Cloudflare

```
deploy/cloudflare/
├─ Dockerfile          # FastAPI + Chromium + ffmpeg (build context = repo root)
├─ wrangler.jsonc      # Worker + Container binding
├─ worker/index.ts     # routes /api/adpilot/* → container
└─ README.md           # full steps
```

```bash
cd deploy/cloudflare
npm install
wrangler login
# secrets (never commit):
wrangler secret put ANTHROPIC_API_KEY
wrangler secret put OPENAI_API_KEY
wrangler secret put GEMINI_API_KEY
wrangler secret put OPENROUTER_API_KEY
wrangler secret put CONVEX_URL
wrangler secret put ADPILOT_LIVE_CONFIRM
# non-secret vars (dashboard or [vars]):
#   ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter
#   ADPILOT_STORE=convex
wrangler deploy
```

Your app then calls `https://adpilot.<you>.workers.dev/api/adpilot/...` (or a
route on your domain mapped to the Worker).

---

## 2. Convex (the database)

```
convex/
├─ schema.ts   # adCampaigns, adSets tables
├─ ads.ts      # saveCampaign / getCampaign / listCampaigns / saveAdset / listAdsets
└─ README.md
```

```bash
cd convex
npm install
npx convex dev          # prints your CONVEX_URL
```

The Python side is already wired: `adpilot/store/convex_store.py` calls those
functions. Turn it on with:

```bash
export ADPILOT_STORE=convex
export CONVEX_URL="https://<deployment>.convex.cloud"
pip install convex
```

`get_store()` (`adpilot/store/__init__.py`) then returns `ConvexStore`
automatically. The `data` column stores the full Campaign/AdSet JSON, with
`campaignId` + `brand` promoted for indexed lookups — adjust `schema.ts` if you
want more queryable columns.

---

## 3. Call it from your app

```ts
// generate ad copy (keys from Cloudflare secrets, or pass per-request)
const res = await fetch(`${ADPILOT_URL}/api/adpilot/generate`, {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({
    brand: "cyprus-lifestyle",
    platforms: ["meta", "linkedin"],
    objective: "subscriptions",
    formats: ["square", "story"],
    n_variants: 2,
    // optional: rotate keys from your backend without a redeploy
    // llm: [{ provider: "anthropic", api_key: ANTHROPIC_KEY, model: "claude-3-5-sonnet-latest" }],
  }),
});
const adset = await res.json();
```

Dry-run launch (safe by default):

```ts
await fetch(`${ADPILOT_URL}/api/adpilot/autopilot/launch`, {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ brand: "cyprus-lifestyle", objective: "subscriptions",
                         daily_budget: 45, dry_run: true }),
});
```

Check what's configured (no secrets returned): `GET /api/adpilot/providers`.

---

## 4. Backend-pluggable LLM keys

Two ways, combinable:

1. **Cloudflare secrets** → env chain `ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter`.
   The router tries each in order and auto-switches when one runs out of quota.
2. **Per request** → the `llm` array on `/generate` and `/autopilot/launch`
   (`{provider, api_key, model, base_url?}`), overriding env, never persisted.
   List the same provider twice with different keys to rotate across keys.

---

## 5. What I still need to finish the tailoring

- the **GitHub repo URL** (the GitHub integration is connected this session, so I
  can read it and open a PR with the wiring), or
- your **Convex schema** (if you already have tables) + the route/auth conventions
  your app uses, or
- a **folder link** via the Claude desktop app.

With any of those I'll: map `ConvexStore` to your exact tables, add the app-side
route handlers in your style, and protect the endpoints with your existing auth.
