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
secret, run `npx wrangler deploy`** (or press **Deploy** in the dashboard) so new
container instances start with it.

Keys are **environment-only**: the admin console no longer accepts pasted keys
(`POST /settings`, `POST /connections/facebook/config` → 410) and the settings store is
ignored for every name in `adpilot/secrets.py::ENV_ONLY`. The dashboard-only walkthrough
for every key — Cloudflare, the single Convex value, the Meta app and the Meta Ad
Library token — is [`docs/OPERATOR_KEYS.md`](../../docs/OPERATOR_KEYS.md).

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

   A secret added or changed later (dashboard "Deploy" or `wrangler secret put`) reaches the
   app on its own: each Worker deploy restarts the Durable Objects, which stop a container
   that was started with a different env, and the next request starts it with the new one.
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
   npx wrangler secret put RESEND_API_KEY           # or SMTP_HOST / SMTP_USER / SMTP_PASSWORD
   ```
   `ADPILOT_ENCRYPTION_KEY` is base64 of 32 random bytes
   (`python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`).
   Keep it: stored tokens and BYO keys cannot be decrypted without it. To rotate, set
   the new key and move the old one to `ADPILOT_ENCRYPTION_KEY_PREVIOUS`.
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
6. **Plain configuration** — put plain values in `vars` in `wrangler.jsonc` (dashboard
   "Text" variables are replaced on every deploy: there is no `keep_vars`).
   `ADPILOT_PUBLIC_ORIGIN` and `ADPILOT_ALLOWED_ORIGINS` are already set there to
   `https://adpilot.daniel-dobos.workers.dev` (staging: `https://adpilot-staging.daniel-dobos.workers.dev`);
   if either was added earlier as a Secret, delete that Secret first (a var and a secret
   cannot share a name). Others: `ADPILOT_OPEN_SIGNUP=true|false`, optionally `ADPILOT_LLM_CHAIN`, `META_GRAPH_VERSION` (default v27.0, see `adpilot/meta_graph.py`).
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

## Owner runbook (merged release)

Do these once, in this order, before opening sign-ups. Each step names where it is done.

1. **Secrets and config** — steps 3-6 above. `ADPILOT_PUBLIC_ORIGIN` is required: email
   links, OAuth redirect URIs, signed `/m/` media URLs and review links are built on it.
2. **Convex** — from the repo root `npx convex deploy` (functions, the `records` and
   `counters` tables), and enable scheduled backups (see below).
3. **Deploy** — `npx wrangler deploy --env=""`, then check `/readyz` and `/ops/readyz`
   (step 8). Every later change to a secret needs another deploy (containers keep the
   env they started with).
4. **First account** — open `/app`, sign up with `ADPILOT_SETUP_TOKEN`: that account is
   the platform admin. Enrol it in Settings → Security (two-factor) at once; with
   `ADPILOT_REQUIRE_ADMIN_MFA` on (the production default) admin routes need it.
5. **Email** — set `RESEND_API_KEY` (verify the sending domain in Resend) or SMTP, and
   `ADPILOT_EMAIL_FROM`. Without a provider no verification, reset or invite mail goes
   out in production.
6. **Stripe** (before selling paid plans), on ADD Individual Solutions Ltd's own account:
   - Run `STRIPE_SECRET_KEY=sk_test_... python scripts/stripe_bootstrap.py
     --webhook-url https://<host>/billing/webhook --terms-url https://<host>/terms
     --privacy-url https://<host>/privacy` against **test mode** first. It creates the
     products, prices (lookup keys `adpilot_plan_*` / `adpilot_addon_*`), the portal
     configuration and the webhook, and prints the `STRIPE_*` lines to set.
   - Turn on **Stripe Tax** (Settings → Tax: origin address, registrations): Checkout
     sends `automatic_tax` and collects VAT IDs, and fails if Tax is not set up.
   - Set `STRIPE_SECRET_KEY` (a restricted key is fine) and `STRIPE_WEBHOOK_SECRET`,
     redeploy, buy a plan with a test card and check the credits appear (the webhook
     is the only thing that grants them). Then repeat with live keys.
   - Several container processes write billing state: `_save_billing` takes a lock in
     the store (`billing_locks`), so `WEB_CONCURRENCY=2` and more API instances are
     safe; a write that cannot get the lock within 5 s answers 503 `billing_busy`.
7. **Meta (Facebook / Instagram publishing)** — in the Meta app (developers.facebook.com):
   - Facebook Login for Business: valid OAuth redirect
     `https://<host>/connect/meta/callback` (set `META_OAUTH_REDIRECT` to it); optional
     `META_LOGIN_CONFIG_ID` when you use a Login configuration instead of scopes.
   - Settings → Basic: privacy policy URL `https://<host>/privacy`, terms
     `https://<host>/terms`, **Deauthorize callback** `https://<host>/meta/deauthorize`,
     **Data deletion request** callback `https://<host>/meta/data-deletion`.
   - App Review (Advanced Access) for `pages_manage_posts`, `pages_read_engagement`,
     `pages_show_list`, `instagram_basic`, `instagram_content_publish` and
     `business_management`, plus business verification. Until approved only app-role
     users can connect.
   - Paid ads (agency): add the redirect `https://<host>/connect/meta_ads/callback`, the
     Marketing API product, and request `ads_management`, `ads_read`. Each account sets
     its spend caps before a live launch.
   - Competitor radar (optional): `ADPILOT_META_AD_LIBRARY_TOKEN`, a token with Ad
     Library API access (identity confirmation at facebook.com/ID).
8. **Other networks** — one app each, see "Social networks" below.
9. **Cron** — the Worker's own cron triggers call `/publish/run-due` and `/jobs/run`
   every minute and `/ops/maintenance/run` daily with `ADPILOT_CRON_SECRET`; check
   `npx wrangler tail`. Video renders, campaign kits from the API and ad-insight syncs
   all run through `/jobs/run`.
10. **Legal pages** — `/privacy` and `/terms` are drafts: fill every
    `[LEGAL REVIEW: …]` placeholder (company number, registered office, contacts,
    retention, sub-processors) with counsel, then bump `ADPILOT_TERMS_VERSION` /
    `ADPILOT_PRIVACY_VERSION` so users re-consent.
11. **Agency custom review domains** (optional) — in the zone that serves the app,
    enable Cloudflare for SaaS, set the Fallback Origin to the app host, route custom
    hostnames to this Worker, and set `CLOUDFLARE_API_TOKEN` (Zone → SSL and
    Certificates → Edit, that zone only) and `CLOUDFLARE_ZONE_ID`. Without them a
    custom domain is recorded as "manual" and added by hand in the dashboard.
12. **C2PA signing** (optional) — AI media is always marked in IPTC/XMP. For signed C2PA
    manifests add `c2pa-python` to the image and mount a certificate and key, then
    set `ADPILOT_C2PA_CERT_FILE` / `ADPILOT_C2PA_KEY_FILE` (and `ADPILOT_C2PA_ALG`,
    `ADPILOT_C2PA_TSA_URL` if needed).
13. **Verify live** — `/health`, `/readyz`, `/diag` (admin), one generation, one
    publish dry-run (`POST /publish` with `"dry_run": true`), and a test purchase.
    Open `/app` and `/admin` with the browser console open: there must be no
    Content-Security-Policy violation (every page enforces a nonce policy without
    `'unsafe-inline'` for scripts).
14. **Legacy media** — run the migration below until `/ops/readyz` shows
    `"legacy_media": {"remaining": 0, "truncated": 0, ...}`.

## Legacy media migration

Media saved before per-account ownership existed has no owner record. While
`ADPILOT_SERVE_LEGACY_MEDIA` is unset (default `1`) any signed-in user who knows such
an id can load it. The migration (`adpilot/media_migrate.py`) walks every tenant's
campaigns, ad sets, brands and stored records for media references
(`/gallery/<id>`, `/video/file/<id>`, `/m/<kind>/<id>`, `image_id`-style fields) and
makes each referring tenant the owner of the legacy ids it refers to. The stored
references stay as they are and are then served through the owner check; publishing
keeps minting signed, expiring `/m/` URLs when a post goes out. Only a reference in
data the server wrote itself (generated ad sets and campaigns, the media index) is
proof enough: an id one tenant refers to only from records users write (posts,
brands, creative docs, ...) is **unverified**, because while legacy media is served
anyone signed in could paste another tenant's id there. An id referred to by two or
more tenants is a **conflict**. Both stay unowned until you decide; an id whose bytes
are gone is **missing** and is dropped.

It is idempotent (owned ids are skipped; a second run claims nothing) and resumable
(the tenants already scanned are recorded; an interrupted run continues after the
last one).

1. **Count first** (changes nothing):
   ```bash
   curl -sX POST https://<host>/ops/legacy-media/migrate \
     -H "X-Cron-Secret: $ADPILOT_CRON_SECRET" -H 'content-type: application/json' \
     -d '{"dry_run": true, "max_tenants": 500}'
   ```
   `claimed` = ids that will get an owner, `conflicts`, `missing`, `remaining`.
   (The dry run covers at most `max_tenants` tenants.)
2. **Run** in batches until `"complete": true` (each call scans up to `max_tenants`
   tenants, default 100, max 500, then returns; call again to resume):
   ```bash
   curl -sX POST https://<host>/ops/legacy-media/migrate \
     -H "X-Cron-Secret: $ADPILOT_CRON_SECRET" -H 'content-type: application/json' \
     -d '{"max_tenants": 100}'
   ```
   Run it through the deployed app (not from a laptop) so media on the container's
   local disk is found too. Against a store reachable from your machine you can use
   the script instead (it reads `CONVEX_URL` / `ADPILOT_BACKEND_KEY` /
   `ADPILOT_DATA_DIR` from the environment):
   `python scripts/migrate_legacy_media.py --dry-run`, then
   `python scripts/migrate_legacy_media.py` (exit 0 = done with 0 remaining,
   2 = conflicts left, 3 = scan not finished).
3. **Check** `GET /ops/readyz` (cron secret): `legacy_media.remaining` is the number of
   legacy references left, `serving` whether unowned media is still served.
4. **Conflicts and unverified ids** — `python scripts/migrate_legacy_media.py
   --conflicts` lists them with a `reason` (`shared` or `unverified`); decide the
   owner and run `--assign <media_id>=<account_id>` for each. Once you have reviewed
   the unverified ones, `--accept-unverified` (or `"accept_unverified": true` in the
   POST body) gives each to the one tenant that refers to it. The remaining count
   drops as you go.
5. **Done** — once a complete run reports `remaining: 0` **and** `truncated: 0` the
   server stops serving unowned media by itself (within a minute; the status is cached
   per process), even with the flag unset. `truncated` counts (tenant, collection)
   pairs whose rows filled the store's 1000-row page, so older rows were not read:
   while it is above 0 legacy media stays served, and turning it off is your call
   (`ADPILOT_SERVE_LEGACY_MEDIA=0`) after checking those tenants. You can then also set `ADPILOT_SERVE_LEGACY_MEDIA=0` (Worker
   variable, redeploy) to make it explicit. `ADPILOT_SERVE_LEGACY_MEDIA=0` stops legacy
   serving at any time, before or without the migration.

Re-running after completion is safe; it rescans every tenant and only claims ids that
have no owner yet. To force a fresh scan of an interrupted run, pass `"restart": true`.
Known limit: each record collection is read newest-first up to 1000 rows per tenant
(reported as `truncated`, see step 5), and only the collections listed in
`media_migrate.REF_COLLECTIONS` are read.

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
| `ADPILOT_SERVE_LEGACY_MEDIA` | `1` (default) serves media that has no owner record to signed-in users until the legacy media migration reports 0 remaining; `0` stops it now. See "Legacy media migration". |
| `ADPILOT_LOG_LEVEL` / `ADPILOT_LOG_FORMAT` | `INFO` / `json` in production (JSON lines with `request_id`). |
| `ADPILOT_RATELIMIT_BACKEND` | `store` (default in production: shared across instances) or `memory`. |
| `ADPILOT_API_INSTANCES` (var) | Spread stateless API calls over N container instances (default 1). |
| `ADPILOT_SESSION_CACHE_S` / `ADPILOT_METRICS_FLUSH` / `ADPILOT_CHROMIUM_NO_SANDBOX` | Session cache seconds (5), metrics flush to the store (1), screenshot Chromium sandbox switch (0). |

Intelligence and tuning variables (`ADPILOT_META_AD_LIBRARY_TOKEN`, `ADPILOT_C2PA_*`,
`ADPILOT_RATE_*_PER_MIN`, image routing, LLM deadlines, spend guards) are documented
in `.env.example` and are on the allow-list too.

Worker logs and traces: `"observability": {"enabled": true}` in `wrangler.jsonc`
(dashboard → Workers → adpilot → Observability). Every response carries
`X-Request-ID`; the same id is in the container's JSON log line for that request.

## Sizing, rate limits, render container

- `instance_type: "standard-1"` (1/2 vCPU, 4 GiB) with `max_instances: 4`; uvicorn runs
  2 workers (`WEB_CONCURRENCY`). Rate limits, sessions, metering, the job queue, post
  claims and billing writes (a store-level lock) live in the store, so raising
  `ADPILOT_API_INSTANCES` to 2-3 is safe.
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
npx wrangler secret put ADPILOT_AUTH_SECRET --env staging  # independent random session secret
npx wrangler secret put ADPILOT_CRON_SECRET --env staging  # independent scheduler secret
npx wrangler secret put ADPILOT_ENCRYPTION_KEY --env staging  # staging encryption key
npx wrangler secret put CONVEX_URL --env staging            # https://<staging>.convex.cloud
npx wrangler deploy --env staging
```

The staging Worker rejects missing backend, session or scheduler secrets and the production Convex hostname baked into the image. Keep the staging marker in wrangler.jsonc. The Worker derives the HTTP media endpoint from the staging deployment URL. If CONVEX_SITE_URL is present, it must match. Production authentication checks stay on. Generate the code map for the same commit using the trusted CI process before testing engineering access. Confirm /readyz and authenticated /ops/readyz before admitting test accounts.

Custom domain: once the zone is on Cloudflare, add
`"routes": [{ "pattern": "app.example.com", "custom_domain": true }]` (top level for
production, under `env.staging` for staging), set `ADPILOT_PUBLIC_ORIGIN` and
`ADPILOT_ALLOWED_ORIGINS` to it, and add WAF / Bot Fight rules on `/auth/*`.

Edge cache for the studio's versioned files: the Worker (`withEdgeCache` in
`worker/index.ts`) serves GET `/static/*` and `/app/{studio,extensions}.{js,css}` with
a `?v=<content hash>` from `caches.default` once the container answered them
`immutable`. It never caches `/app` HTML or the API. The Cache API does nothing on
`*.workers.dev`, so this edge cache starts working only on a custom domain or route.
The browser-side immutable caching works on `workers.dev` as well.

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
  `linkedin`, `tiktok`, `x`, `pinterest`, `youtube`, `threads`, `google_business`,
  `reddit` or `snapchat`.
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
| Reddit | reddit.com/prefs/apps → create app, type **web app**, redirect URI as above. Then request Data API access (Reddit Help → Data API request form): Reddit's Responsible Builder Policy requires explicit approval, and written approval for commercial use. | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` (unique, e.g. `web:adpilot-publisher:v1.0 (by /u/<owner>)`), `REDDIT_API_APPROVED=1` once approved | `identity`, `submit`, `read` (`duration=permanent`) | Until `REDDIT_API_APPROVED=1` the network shows "Needs Reddit API approval" and cannot be connected. Free access allows 100 requests a minute per client id. Posts go to the user's profile, or to the subreddit named in the post option `subreddit` (with `flair_id` where the subreddit requires a flair). |
| Snapchat | business.snapchat.com → Business Details → OAuth app (not the Snap Kit developer portal: Snap says that client id does not work). Email the **client id** (never the secret) to your Snap contact to be allowlisted for the Public Profile API. | `SNAPCHAT_CLIENT_ID`, `SNAPCHAT_CLIENT_SECRET`, `SNAPCHAT_PUBLIC_PROFILE_APPROVED=1` once Snap confirms, optional `SNAPCHAT_DEFAULT_LOCALE` | `snapchat-profile-api` | The Public Profile API is allowlist only. Until `SNAPCHAT_PUBLIC_PROFILE_APPROVED=1` the network shows "Needs Snap partner approval" and cannot be connected. The connecting Snapchat account must be Owner or Admin of the Public Profile. |

Video bigger than `ADPILOT_PUBLISH_MAX_VIDEO_MB` (default 300) is refused before
upload, because the container holds it in memory while uploading.

TikTok's per-minute limits (6 post inits and 20 creator-info queries per user) are
enforced in-process before calling TikTok. Other limits (X's rate-limit headers, the
Threads cap of 250 posts per profile per day, YouTube quota) are read from the
network's answer and reported as rate-limit errors. Rate-limit errors and network
outages are retried by the scheduler with backoff (1, 2, 4 and 8 minutes, at most 5
attempts, or the network's Retry-After when longer), then the post is marked failed
(dead letter) and can be retried from the calendar; a refused post is not retried, and
its publish is given back to the plan.

## Tests

`bash tests/worker/run.sh` runs the Worker's unit tests offline (vitest, with
`@cloudflare/containers` mocked).

## Notes
- The Dockerfile's build context is the **project root**; wrangler builds it for you.
- Containers scale to zero (`sleepAfter`), so the first request after idle starts one.
- For heavy render volume, raise `max_instances` or enable the render container (above).
