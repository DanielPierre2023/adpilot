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

## Social networks (organic publishing)

AdPilot publishes to LinkedIn, TikTok, X, Pinterest, YouTube, Threads and Google
Business Profile through **one platform app per network, owned by ADD Individual
Solutions Ltd**. Customers never create apps: they press **Connect** in Settings →
Social networks and sign in on the network's own site. The code is in
`adpilot/publish/networks/` (one module per network; each module's docstring names the
API version and endpoints it uses).

For every network:

- Register the redirect URI exactly as
  `https://<ADPILOT_PUBLIC_ORIGIN>/connect/<network>/callback`, where `<network>` is
  `linkedin`, `tiktok`, `x`, `pinterest`, `youtube`, `threads` or `google_business`.
- Store the app credentials with `npx wrangler secret put NAME`, then
  `npx wrangler deploy`. The names are already on the Worker allow-list
  (`CONTAINER_ENV_KEYS`). A network whose credentials are missing shows as
  "Not available yet" and cannot be connected.
- `ADPILOT_PUBLIC_ORIGIN` must be set. Networks that download media themselves
  (Pinterest images, Threads, Google Business Profile, TikTok pull mode) fetch it from
  signed, expiring `/m/...` URLs on that origin.
- Access tokens are encrypted at rest (`ADPILOT_ENCRYPTION_KEY`) and refreshed just
  before each post.

| Network | Where to create the app | Secrets | Scopes AdPilot requests | Review before customers can use it |
| --- | --- | --- | --- | --- |
| LinkedIn (company pages) | linkedin.com/developers → Create app, linked to the ADD Individual Solutions Ltd page (a page admin verifies it). Add the **Community Management API** product. LinkedIn wants that product alone in its own app. | `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`; optional `LINKEDIN_API_VERSION` (YYYYMM, default 202611) | `w_organization_social`, `r_organization_admin` | Community Management API access review (company verification and use-case form). The Development tier is limited; apply for the Standard tier before launch. Refresh tokens are issued only to apps LinkedIn approves for programmatic refresh; otherwise users reconnect every 60 days. Keep the `LinkedIn-Version` within LinkedIn's supported window (about one year). |
| TikTok | developers.tiktok.com → Manage apps → add **Login Kit** and **Content Posting API**, and enable **Direct Post**. | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`; optional `TIKTOK_PULL_FROM_URL=1` (only after verifying the URL prefix `https://<origin>/m/` in the portal), `TIKTOK_DEFAULT_PRIVACY` | `user.info.basic`, `video.publish` | App review, then the **Direct Post audit**. Until TikTok audits the app, every post is private (`SELF_ONLY`) and only a few accounts can post; set `TIKTOK_DEFAULT_PRIVACY=SELF_ONLY` until then. The audit checks TikTok's content-sharing UX rules, which the publish sheet must follow: show the creator's nickname, let the user pick the privacy level with no preset value (sent as the post option `privacy_level`), show the comment, duet and stitch switches, show the commercial-content disclosure, and show the Music Usage Confirmation text. AdPilot sends the AI-generated label (`is_aigc`) unless a post sets the option `ai_generated` to false. Photo posts need a JPEG rendition served as `/m/jpeg/...` (`media_urls` does not offer that kind yet), so only video posts work today. |
| X | developer.x.com → Projects & Apps → app → User authentication settings: OAuth 2.0, type **Web App (confidential client)**, permissions **Read and write**. | `X_CLIENT_ID`, `X_CLIENT_SECRET` (the OAuth 2.0 pair, not the API key) | `tweet.read`, `tweet.write`, `users.read`, `media`, `offline.access` | No review. Posting and media upload need a paid API access level (pay-per-use credits or a plan); when X refuses for lack of credits the post fails with a clear message. |
| Pinterest | developers.pinterest.com → My apps → Connect app. | `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET` | `boards:read`, `pins:read`, `pins:write`, `user_accounts:read` | Trial access first: Pins are visible only to the app owner. Apply for **Standard access** (with a demo video of the connect and publish flow) before launch. |
| YouTube | console.cloud.google.com → APIs: enable **YouTube Data API v3** → OAuth consent screen → OAuth client ID (Web application). The same client serves Google Business Profile. | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` | `youtube.upload`, `youtube.readonly` | Google OAuth app verification (sensitive scopes; until verified, at most 100 test users see an "unverified app" screen). YouTube API **compliance audit**: until passed, uploads are locked to private. Default quota is 10,000 units a day and an upload costs 1,600, so about six uploads a day for the whole platform. Request a quota increase with the audit. AdPilot sets `containsSyntheticMedia` for its media. |
| Google Business Profile | Same Google Cloud project and OAuth client as YouTube. Enable the **My Business Account Management**, **My Business Business Information** and **Google My Business** (v4, local posts) APIs. | the same `GOOGLE_OAUTH_*` pair | `business.manage` | Submit the **Business Profile API access** request form. Until Google approves it, every call fails (quota 0). `business.manage` is a sensitive scope and needs OAuth verification. |
| Threads | developers.facebook.com → Create app → use case **Access the Threads API**. Add the redirect URI under the Threads settings. | `THREADS_APP_ID`, `THREADS_APP_SECRET` (the Threads app id and secret, not the Facebook ones) | `threads_basic`, `threads_content_publish` | Meta App Review for both permissions, and business verification of ADD Individual Solutions Ltd. Until then only users with a role on the app (testers) can connect. |

Video bigger than `ADPILOT_PUBLISH_MAX_VIDEO_MB` (default 300) is refused before
upload, because the container holds it in memory while uploading.

TikTok's per-minute limits (6 post inits and 20 creator-info queries per user) are
enforced in-process before calling TikTok. Other limits (X's rate-limit headers, the
Threads cap of 250 posts per profile per day, YouTube quota) are read from the
network's answer and reported as rate-limit errors. Rate-limit errors and network
outages are retried by the scheduler with backoff (2, 8 and 32 minutes); a refused post
is not retried, and its publish is given back to the plan.

## Tests

`bash tests/worker/run.sh` runs the Worker's unit tests offline (vitest, with
`@cloudflare/containers` mocked).

## Notes
- The Dockerfile's build context is the **project root**; wrangler builds it for you.
- Containers scale to zero (`sleepAfter`), so the first request after idle starts one.
- For heavy render volume, raise `max_instances` or enable the render container (above).
