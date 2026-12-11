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
   npx wrangler secret put REPLICATE_API_TOKEN
   # optional engines: FLUX_API_KEY, KLING_API_KEY, SEEDANCE_API_KEY, RUNWAY_API_KEY
   # ad-platform credentials as needed: META_ACCESS_TOKEN, GOOGLE_ADS_*, TIKTOK_*, LINKEDIN_*
   ```
6. **Plain configuration** (dashboard → Worker → Settings → Variables, or `vars` in
   `wrangler.jsonc`): `ADPILOT_PUBLIC_ORIGIN=https://<your host>`,
   `ADPILOT_OPEN_SIGNUP=true|false`, optionally `ADPILOT_LLM_CHAIN`, `META_GRAPH_VERSION` (default v27.0, see `adpilot/meta_graph.py`).
   `CONVEX_URL` / `CONVEX_SITE_URL` may also be set here instead of the Dockerfile.
7. Deploy: `npx wrangler deploy --env=""` (production; builds the Dockerfile at the repo root
   context). In CI this runs from `.github/workflows/deploy.yml` after the tests pass.
8. Verify:
   - `GET https://<host>/readyz` → `{"ready":true,"status":"ok","backend":"convex"}`.
     `status: "misconfigured"` (HTTP 503) means the container has no `ADPILOT_BACKEND_KEY`.
   - Sign in as the platform admin and open `/diag` for the full store diagnostics.
   - `npx wrangler tail` shows the cron running every minute (no
     `ADPILOT_CRON_SECRET is not set` warning).
   - Detailed readiness (what the deploy workflow checks), behind the cron secret:
     `curl -H "X-Cron-Secret: $ADPILOT_CRON_SECRET" https://<host>/ops/readyz` →
     `ready`, `backend_key_configured`, `auth_secret_configured`,
     `encryption_key_configured`, `public_origin_configured`, `email_provider`,
     `sentry`, `ratelimit_backend` (no values, only whether each is set).

## Scheduler (cron)

`wrangler.jsonc` declares `"triggers": {"crons": ["* * * * *", "17 3 * * *"]}`. Every
minute the Worker's `scheduled()` handler POSTs `/publish/run-due` and `/jobs/run` on the
container; once a day (03:17 UTC) it POSTs `/ops/maintenance/run` (media retention,
expired one-time tokens and OAuth states, metrics flush). All with the
`X-Cron-Secret: $ADPILOT_CRON_SECRET` header. Without the secret the cron does nothing;
`/jobs/run` answering 404 is tolerated until that endpoint exists.

## Operations settings

Set as Worker secrets / variables (all on the `CONTAINER_ENV_KEYS` allow-list):

| Name | Purpose |
| --- | --- |
| `ADPILOT_PUBLIC_ORIGIN` | **Required for email links** (password reset, invites). Without it no link is sent in production. |
| `RESEND_API_KEY` (secret) or `SMTP_HOST`/`SMTP_PORT`/`SMTP_USER`/`SMTP_PASSWORD` | Outgoing email. `ADPILOT_EMAIL_FROM` sets the sender. |
| `SENTRY_DSN` (secret) | Optional error reporting (needs `sentry-sdk` in the image; PII is stripped before sending). |
| `ADPILOT_REQUIRE_ADMIN_MFA` | Platform-admin routes need a two-factor session (default on in production). **Enrol the admin in Settings → Security first.** |
| `ADPILOT_REQUIRE_CONSENT` | Sign-up requires accepting the terms (default on in production). |
| `ADPILOT_TERMS_VERSION` / `ADPILOT_PRIVACY_VERSION` | Recorded with each consent; bump when the documents change. |
| `ADPILOT_MEDIA_RETENTION_DAYS` | Delete generated media older than N days (default 0 = keep). |
| `ADPILOT_LOG_LEVEL` / `ADPILOT_LOG_FORMAT` | `INFO` / `json` in production (JSON lines with `request_id`). |
| `ADPILOT_RATELIMIT_BACKEND` | `store` (default in production: shared across instances) or `memory`. |
| `ADPILOT_API_INSTANCES` (var) | Spread stateless API calls over N container instances (default 1). |

Worker logs and traces: `"observability": {"enabled": true}` in `wrangler.jsonc`
(dashboard → Workers → adpilot → Observability). Every response carries
`X-Request-ID`; the same id is in the container's JSON log line for that request.

## Sizing, rate limits, render container

- `instance_type: "standard-1"` (1/2 vCPU, 4 GiB) with `max_instances: 4`; uvicorn runs
  2 workers (`WEB_CONCURRENCY`). Rate limits, sessions, metering and the job queue live
  in the store, so raising `ADPILOT_API_INSTANCES` to 2-3 is safe.
- Edge rate limit: the `AUTH_LIMITER` binding (20 POSTs / 60 s per IP and path, per
  Cloudflare location) on `/auth/login`, `/auth/signup`, password reset, invite
  acceptance and two-factor activation. The app adds its own limits and progressive
  sign-in delays behind it. Needs Wrangler >= 4.36.
- **Render container (plan).** The Worker already sends `POST /creatives/*/render`,
  `POST /video` and `POST /autopilot/launch` to an `ADPILOT_RENDER_CONTAINER` binding
  when one exists (class `AdPilotRenderContainer`, exported by `worker/index.ts`). To
  turn it on, build `deploy/cloudflare/Dockerfile` (Chromium + ffmpeg) and add:
  ```jsonc
  "containers": [ …, { "class_name": "AdPilotRenderContainer", "image": "./Dockerfile",
                       "instance_type": "standard-2", "max_instances": 2, "name": "adpilot-render" } ],
  "durable_objects": { "bindings": [ …, { "class_name": "AdPilotRenderContainer", "name": "ADPILOT_RENDER_CONTAINER" } ] },
  "migrations": [ …, { "tag": "v2", "new_sqlite_classes": ["AdPilotRenderContainer"] } ]
  ```
  It is not enabled by default because that image is large (Cloudflare failed to pull
  it before); try it on staging first.
- Wrangler warns that the `default` container scheduling policy is deprecated. Moving
  to `durable_object` scheduling needs a replacement application (see Cloudflare's
  migration guide); plan it with the render container.

## Staging and custom domain

`wrangler.jsonc` has an `env.staging` (Worker `adpilot-staging`, its own container,
rate-limit namespace and crons). Give it its own Convex deployment and secrets:

```bash
npx wrangler secret put ADPILOT_BACKEND_KEY --env staging   # the STAGING Convex key
npx wrangler secret put CONVEX_URL --env staging            # https://<staging>.convex.cloud
npx wrangler deploy --env staging
```

Custom domain: once the zone is on Cloudflare, add
`"routes": [{ "pattern": "app.example.com", "custom_domain": true }]` (top level for
production, under `env.staging` for staging), set `ADPILOT_PUBLIC_ORIGIN` and
`ADPILOT_ALLOWED_ORIGINS` to it, and add WAF / Bot Fight rules on `/auth/*`.

## Backups and restore drill

Backups: enable **scheduled backups** in the Convex dashboard (Settings → Backups:
daily, keep 14+). In addition, take an off-site snapshot:

```bash
CONVEX_DEPLOY_KEY=<prod deploy key> scripts/convex_backup.sh /secure/backups
# -> convex-<UTC>.zip (all tables + file storage) and .sha256; prunes > 30 days
```

Restore drill (quarterly, and after schema changes), always into **staging**:

1. `sha256sum -c convex-<UTC>.zip.sha256`
2. `npx convex import --deployment <staging> --replace-all -y convex-<UTC>.zip`
   (`--replace-all` wipes the target first — never point it at production by mistake).
3. `npx convex deploy` the current functions to staging, then
   `npx wrangler deploy --env staging`.
4. Check: `/ops/readyz` (with the staging cron secret) is ready; sign in as a known
   user; a brand, a campaign and a generated image open; `GET /account/export` works.
5. Write down the date, snapshot name, time to restore and anything that failed.

Restoring production itself follows the same steps with the production deployment,
after putting the app in maintenance (scale `max_instances` to 0 or stop the Worker
route) so nothing writes during the import.

## Tests

`bash tests/worker/run.sh` runs the Worker's unit tests offline (vitest, with
`@cloudflare/containers` mocked).

## Notes
- The Dockerfile's build context is the **project root**; wrangler builds it for you.
- Containers scale to zero (`sleepAfter`), so the first request after idle starts one.
- For heavy render volume, raise `max_instances` or enable the render container (above).
