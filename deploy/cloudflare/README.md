# Deploy AdPilot on Cloudflare

AdPilot runs as a **Cloudflare Container** (FastAPI) behind a **Worker**
(`worker/index.ts`) that forwards every request to it. State lives in **Convex**
(see ../../convex).

## How secrets reach the app

A Cloudflare Container does **not** inherit the Worker's environment. The Worker's
`AdPilotContainer` builds the container's `envVars` from the Worker env using the
allow-list `CONTAINER_ENV_KEYS` in `worker/index.ts`, so anything you set with
`wrangler secret put` (secrets) or `[vars]` (plain config) under one of those names is
handed to the container when it starts. Names not on the list are never copied.

A running container keeps the env it was started with. **After adding or rotating a
secret, run `npx wrangler deploy`** so new container instances start with it.

The Worker also sets `X-Forwarded-Proto` / `X-Forwarded-Host` from the public URL, so
the app marks the session cookie `Secure` and sends HSTS. `ADPILOT_ENV` defaults to
`production` inside the container unless you set it.

## Steps

1. Install Wrangler and log in: `npm i -g wrangler && wrangler login`.
2. From `deploy/cloudflare/`: `npm install`.
3. **Shared backend key (required — the store refuses every call without it).** Generate
   one value and set it on BOTH Convex and the Worker:
   ```bash
   KEY=$(openssl rand -hex 32)
   # from the repo root (where convex/ lives):
   npx convex env set ADPILOT_BACKEND_KEY "$KEY"
   # from deploy/cloudflare/:
   printf '%s' "$KEY" | npx wrangler secret put ADPILOT_BACKEND_KEY
   unset KEY
   ```
4. **Platform secrets** (each command prompts for the value; never commit them):
   ```bash
   npx wrangler secret put ADPILOT_AUTH_SECRET      # session signing key: openssl rand -hex 32 (required in production)
   npx wrangler secret put ADPILOT_CRON_SECRET      # scheduler secret:  openssl rand -hex 32 (required for scheduled posts)
   npx wrangler secret put ADPILOT_SETUP_TOKEN      # guards creation of the first platform-admin account
   npx wrangler secret put ADPILOT_ENCRYPTION_KEY   # at-rest encryption key for stored tokens/BYO keys
   npx wrangler secret put STRIPE_SECRET_KEY        # ADD Individual Solutions Ltd's own Stripe account
   npx wrangler secret put STRIPE_WEBHOOK_SECRET
   npx wrangler secret put META_APP_ID              # Meta app used for "Connect with Facebook"
   npx wrangler secret put META_APP_SECRET
   ```
5. **House AI provider keys** (set the ones you use):
   ```bash
   npx wrangler secret put ANTHROPIC_API_KEY
   npx wrangler secret put OPENAI_API_KEY
   npx wrangler secret put GEMINI_API_KEY
   npx wrangler secret put OPENROUTER_API_KEY
   npx wrangler secret put FAL_KEY               # video: Kling 3.0 + Seedance 2.0
   # optional engines: FLUX_API_KEY, RUNWAYML_API_SECRET (Runway Gen-4.5), ELEVENLABS_API_KEY (voice-over)
   # ad-platform credentials as needed: META_ACCESS_TOKEN, GOOGLE_ADS_*, TIKTOK_*, LINKEDIN_*
   ```
6. **Plain configuration** (dashboard → Worker → Settings → Variables, or `vars` in
   `wrangler.jsonc`): `ADPILOT_PUBLIC_ORIGIN=https://<your host>`,
   `ADPILOT_OPEN_SIGNUP=true|false`, optionally `ADPILOT_LLM_CHAIN`, `META_GRAPH_VERSION` (default v27.0, see `adpilot/meta_graph.py`).
   `CONVEX_URL` / `CONVEX_SITE_URL` may also be set here instead of the Dockerfile.
7. Deploy: `npx wrangler deploy` (builds the Dockerfile at the repo root context).
8. Verify:
   - `GET https://<host>/readyz` → `{"ready":true,"status":"ok","backend":"convex"}`.
     `status: "misconfigured"` (HTTP 503) means the container has no `ADPILOT_BACKEND_KEY`.
   - Sign in as the platform admin and open `/diag` for the full store diagnostics.
   - `npx wrangler tail` shows the cron running every minute (no
     `ADPILOT_CRON_SECRET is not set` warning).

## Scheduler (cron)

`wrangler.jsonc` declares `"triggers": {"crons": ["* * * * *"]}`. Every minute the
Worker's `scheduled()` handler POSTs `/publish/run-due` and `/jobs/run` on the container
with the `X-Cron-Secret: $ADPILOT_CRON_SECRET` header. Without the secret the cron does
nothing; `/jobs/run` answering 404 is tolerated until that endpoint exists.

## Tests

`bash tests/worker/run.sh` runs the Worker's unit tests offline (vitest, with
`@cloudflare/containers` mocked).

## Notes
- The Dockerfile's build context is the **project root**; wrangler builds it for you.
- Containers scale to zero (`sleepAfter`), so the first request after idle starts one.
- For heavy render volume, raise `max_instances` or split rendering to its own container.
