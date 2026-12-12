# AdPilot — Platform Audit (CTO review)

_Date: 2026‑12‑08 · Scope: entire platform, line by line · Method: read every module; no assumptions._

This covers **all** source: `api/app.py` (every endpoint + the auth middleware), `auth.py`,
`users.py`, `secrets.py`, `accounts.py`, `billing.py`, `netguard.py`, `config.py`, `models.py`,
the store layer (`store/base.py`, `jsonstore.py`, `convex_store.py`) and the Convex functions
(`schema.ts`, `brands.ts`, `settings.ts`, `ads.ts`), the providers (`llm.py`, `images.py`,
`video.py`, `base.py`), the generation engine (`director.py`, `compliance.py`, `copy.py`,
`creative.py`, `compose.py`, `video_director.py`, `video.py`, `category.py`, `brand/extractor.py`,
`brand/intelligence.py`), the ad‑platform layer (`platforms/*`), the publish layer
(`publish/*`), autopilot (`autopilot/*`), the CLI, and both web UIs (`studio.html`, `admin.html`).

Legend: **[FIXED]** done in code + test · **[FLAGGED]** needs a decision or infra change (not auto‑fixable).

## Resolution (2026‑12‑09)

All findings have been addressed in code. Status after the enterprise‑hardening pass:

- **Fixed in code (tested, 119 passing):** #1 key‑exfil, #2 broken access control, #3 SSRF,
  #4 Convex auth (backend‑key gateway + `internalQuery`/`internalMutation` migration),
  #5 autopilot gate, #6 admin XSS, #7 studio XSS, #8 billing gate (`ADPILOT_BILLING_SECRET`),
  #9 bounded ad‑set history, #11 first‑owner setup token (`ADPILOT_SETUP_TOKEN`),
  #12 login/signup rate‑limiting, #13 screenshot SSRF, #14 cron timing, #15 trial cap,
  #16 brand‑map wipe, #17 Meta token → header, #18 CSRF (same‑origin enforcement),
  #19 closeable signups (`ADPILOT_OPEN_SIGNUP`), #20 `_host` bug, #22 auth‑secret caching.
- **Hardened since (code):** #4 — the Convex backend-key guard is **opt-in**: it enforces as
  soon as `ADPILOT_BACKEND_KEY` is set (every call must present it), or fails closed loudly
  when `ADPILOT_ENFORCE_BACKEND_KEY=1` is set without a key. It deliberately does **not** key
  off `NODE_ENV`/`ADPILOT_ENV` — Convex injects `NODE_ENV=production` into prod, and an earlier
  version that enforced on it 500'd every call until a key was set (signup/login/admin outage).
  Set the key on Convex + the backend to enforce everywhere (see `CONVEX_SECURITY.md`).
  #10 — generated images are now **persisted** (`adpilot/gallery.py`): each image is written
  to the gallery, the campaign keeps its `image_url`, `/gallery/<id>.png` serves it, and
  `/history` returns the pictures (the studio shows thumbnails). For a multi-node deploy
  point `ADPILOT_GALLERY_DIR` at a shared volume, or swap the `save`/`path_for` pair for R2.
- **Still needs an operator action:** #8 — superseded (2026‑12‑11, billing track): the
  `ADPILOT_BILLING_SECRET` header path is removed. Plans and credits are granted only by
  the Stripe webhook `POST /billing/webhook`, which verifies `Stripe-Signature` over the raw
  body with `STRIPE_WEBHOOK_SECRET` (5‑minute tolerance) and processes each event id once;
  set `STRIPE_SECRET_KEY` + `STRIPE_WEBHOOK_SECRET` before opening public signups; #21 — switch to gpt‑image‑2.6
  (`ADPILOT_OPENAI_IMAGE_MODEL`) when its API name is confirmed.

---

## Phase 0 — emergency hardening (2026‑12‑11)

A third audit (dims: security, billing, ops, publishing, engineering, UX) found that
several items marked FIXED above had regressed or were never effective in production
(the container received no secrets, so every env-gated control was off). Fixed in code
with regression tests (`tests/test_p0_*.py`, `tests/convex/*`, `tests/worker/*`):

| Finding | Now |
| --- | --- |
| OPS-01 secrets never reached the container | Worker passes an allow-list of env names (`CONTAINER_ENV_KEYS`) to the container; `ADPILOT_ENV=production` by default; scheduler cron added. |
| SEC1-01 / SEC2-02 / OPS-02 open Convex store | `assertBackend` and the HTTP actions **fail closed** without `ADPILOT_BACKEND_KEY` (supersedes the opt-in note in the Resolution above); `/readyz` is 503 when the key is missing. |
| SEC1-02 JWT secret stored in the DB | `ADPILOT_AUTH_SECRET` from env only (≥32 chars in production; sign-in refused otherwise); tokens carry `iss`/`aud`; `alg`/`typ` are checked. |
| SEC1-10 / SEC2-13 / OPS-14 no Secure cookie / HSTS | https detected from `X-Forwarded-Proto` / `ADPILOT_PUBLIC_ORIGIN`. |
| SEC1-03 / SEC1-04 / SEC2-01 / BIL-09 / UX-01 / OPS-04 / PUB-02 (regression of #2) | `/settings`, `/usage`, `/costs`, `/providers`, `/diag`, `/admin/api`, `/auth/users*`, Meta app config are **platform-admin only** and never bootstrap-open; tenant owners can't touch platform admins; last-owner rule per account; house-key panel removed from the studio. |
| SEC2-01 (tenant data in the global settings table) | Social connections, queued posts and the OAuth state are scoped to the account; the scheduler publishes each post with its own account's connection. |
| BIL-02 / SEC1-06 / SEC1-07 / BIL-05 / BIL-07 | Plans and credits only via checkout (402 for customers); `adminHold` + `assert_active` on every paid route (403 held, 402 inactive, past-due grace); a store read error is a 503, never a reset to trial. |
| SEC2-10 / ENG-22 / SEC2-11 / BIL-11 | Request bounds on generate/video/autopilot; per-request LLM configs: house keys run allow-listed models only; per-account rate limits; autopilot metered. |
| SEC2-03 / UX-04 / SEC2-04 / SEC2-06 | Studio `safeUrl()` for every URL sink, angle clamped server-side, creative templates autoescaped. |
| SEC1-17 | `/auth/config` no user count; `/readyz` minimal; cost per credit and margins admin-only. |
| ENG-08 | Claude requests follow current-model rules (no sampling params, effort, refusal handling); defaults `claude-sonnet-5-5` / `claude-haiku-5-5`. |
| PUB-09 | One Meta API version (`META_GRAPH_VERSION`, default v27.0) with a sunset warning; `instagram_user_id`. |
| OPS-09 / SEC1-15 | Bootstrap state cached (one indexed Convex read until the first user exists, then none); an emptied users table no longer re-opens the API; auth-guard store calls run in the thread pool. |

Still open (not done in Phase 0): tenant scoping of the remaining global settings keys
(bug reports, house config is intentionally global); Stripe checkout itself; the
OAuth token exchange still sends `client_secret` as a query parameter (Meta's documented
GET form); rate limits are per process; the official Anthropic SDK and structured outputs.

---

## Final security review (2026‑12‑11)

Scope: `git diff 107f34d..HEAD` on `claude/peaceful-gauss-fynw4c`, read against the taxonomy below
(input validation and path traversal, authn/authz and tenant isolation, crypto and secrets,
injection/XSS, data exposure and SSRF, webhook signatures, OAuth state and PKCE, open redirects,
CSRF, rate limits, MCP and API-key scoping). The reviewer is not the author of the reviewed code.
Statuses are from reading the current code and running the test suite locally; nothing was
checked against the live deployment.

### Changes made in this review

| Area | What the code now does | Where | Regression test |
| --- | --- | --- | --- |
| Media ownership | An absolute `https://` URL on `ADPILOT_PUBLIC_ORIGIN` that points at `/gallery`, `/m/...` or `/video/file` is parsed as the app's own media, so `authorize` applies the ownership check to it as it does for relative paths. | `adpilot/publish/media.py` (`_is_own_origin`, `parse`) | `tests/test_security_cross_tenant.py::test_a_post_cannot_name_another_tenants_media_by_absolute_url` |
| Agency client access | Routes keyed by a record id (creative docs, versions, render, score, video docs and renders, render concepts, jobs, `/api/v1` jobs) check the record's brand against the member's allowed clients and answer 404 otherwise; a doc cannot be moved into or out of an allowed client. `/videos` lists only allowed brands. | `adpilot/api/deps.py` (`check_brand_access`), `routes_creatives.py`, `routes_score.py`, `routes_studio.py`, `routes_render.py`, `routes_video.py`, `routes_jobs.py`, `agency_api.py` | `test_record_id_routes_apply_client_access` |
| Saved copy edits | `PUT /studio/copy/{key}` stores the brand a copy edit was first saved under and checks it on later saves; `GET /studio/copy` skips records outside the caller's clients. | `adpilot/api/routes_studio.py` | `test_saved_copy_edits_keep_their_brand_and_apply_client_access` |
| Review page | Fonts load from the self-hosted `/static/fonts/fonts.css` (matches `font-src 'self'`). | `adpilot/api/review.html` | `tests/test_agency_portal.py` (review link test) |

New cross-tenant suite (`tests/test_security_cross_tenant.py`): two tenants on the agency plan; every
registered route and method is called by tenant B with tenant A's ids (brands, creatives, media,
connections, posts, jobs, approvals, review links, ad accounts, clients, invites, memory, API keys).
It asserts that no tenant-A marker or token appears in any response and that tenant A's records are
unchanged afterwards. It also covers tenant B's API key against the REST API and every MCP tool,
review-token binding (a token opens only its own approval; a forged payload gets 401), platform
routes refusing a tenant owner, and a client-restricted agency member sweeping all routes with
another client's ids.

### Audit findings (critical and high, plus the two medium XSS items)

Fixed: the finding is addressed in code; the file is where to look. Partial or remaining: the reason is given.

| Id | Status | Reference / reason |
| --- | --- | --- |
| SEC1-01, SEC2-02, BIL-08, OPS-02 | Fixed in code; **owner action** | `convex/lib.ts` `assertBackend` and `convex/http.ts` fail closed without `ADPILOT_BACKEND_KEY` (unless `ADPILOT_ALLOW_OPEN_STORE=1`); every public query/mutation calls it; constant-time key compare. The key must be set on Convex and the container in production, and values stored while the store was open must be rotated. |
| SEC1-02 | Fixed | `adpilot/auth.py`: signing secret from env only (≥32 chars in production), `alg`/`iss`/`aud` checked, session-version revocation. |
| SEC1-03 | Fixed | `adpilot/api/app.py` `_required_role`: `/auth/users*` is platform-admin only; tenants use `/account/members*`. Test: `test_admin_and_user_routes_refuse_a_tenant_owner`. |
| SEC1-04, BIL-09, UX-01, OPS-04 | Fixed | `/settings`, `/usage/cap` and `/connections/facebook/config` are platform-admin only (`app.py` `_required_role`); per-account spend lives on the subscription (`adpilot/entitlements.py`). |
| SEC1-05, SEC2-01, PUB-01, OPS-03 | Fixed | Connections and posts are tenant records keyed by account (`adpilot/publish/connections.py`, `scheduler.py`, `adpilot/store/records.py`); `process_due` resolves connections by the post's account. Covered by the cross-tenant sweep. |
| PUB-02 | Fixed | `adpilot/publish/oauth.py`: the Meta app comes from `META_APP_ID`/`META_APP_SECRET` (admin-only fallback). |
| SEC1-06, BIL-01, BIL-02, BIL-03, OPS-05, UX-16 | Fixed in code; **owner action** | `adpilot/payments/stripe_billing.py`, `adpilot/api/routes_billing.py`: plans and credits change only from a signature-verified Stripe webhook (300 s tolerance, event-id dedupe, account from the customer mapping) or platform admin; `/account/plan` and `/account/topup` return a Checkout session; `owner`/`enterprise` are not purchasable. Studio checkout in `adpilot/api/static/ext/40-billing.js`. Needs Stripe keys, Price IDs and webhook endpoint configured. |
| SEC1-07, BIL-05 | Fixed | `app.py` `_check_account_active` on paid routes; admin hold stored separately from plan status (`adpilot/accounts.py`); `entitlements.require_active` in the scheduler and autopilot. |
| SEC1-08, BIL-04, BIL-12 | Fixed | `adpilot/entitlements.py`: per-plan quotas (generation, publish, channels, brands, seats, video) enforced with 402. Opt-in metered overage (`adpilot/billing_overage.py`): off by default, owner/admin only (`billing.plan`), paid plans only, required monthly cap 10–1000 EUR enforced atomically (402 `overage_cap_reached`), unit prices from env only; usage reported idempotently to Stripe Billing Meters from the durable job runner. Tests: `tests/test_billing_overage.py`. |
| SEC2-03, UX-04 | Fixed | Studio card values, including the angle label and image `src`, go through `esc()` (`adpilot/api/studio.html` card template); the director normalises angles (`adpilot/generate/director.py` `_norm_angle`). |
| SEC2-10 | Fixed | `adpilot/api/schemas.py`: `n_variants` bounded (`MAX_VARIANTS`), platforms de-duplicated and capped; generation is credit-reserved. |
| BIL-06 | Fixed | Reservations use `drawDown`/`addCounter` Convex mutations (`convex/records.ts`), so check and debit are one transaction. |
| BIL-07 | Fixed | `adpilot/accounts.py` `_read_account` raises `AccountStoreError` on store failure; no blank record is written over a real one. |
| BIL-11, ENG-19 | Fixed | `/autopilot/launch` reserves and commits credits through `entitlements` and works without Playwright (`adpilot/autopilot/orchestrator.py`). |
| BIL-13, ENG-02, OPS-08 | Fixed | Video renders run as async jobs; credits are reserved and released on failure (`adpilot/video/pipeline.py`), priced by quality (`adpilot/billing.py`). |
| BIL-14 | Fixed | Billing periods (`periodStart`/`periodEnd`, included vs purchased credits) in `accounts.py`/`entitlements.py`, renewed from Stripe invoices. |
| BIL-17 | Fixed in code; **owner action** | `automatic_tax` and `tax_id_collection` on Checkout (`stripe_billing.py`). Stripe Tax registrations (OSS, home VAT) and invoice settings must be configured in the Stripe dashboard. |
| BIL-18 | Fixed in code; **owner action** | Customer Portal session and `invoice.payment_failed` / subscription lifecycle handling in `stripe_billing.py`. Portal configuration and dunning settings live in the Stripe dashboard. |
| ENG-21 | Fixed | House-key spend is recorded per account (`entitlements.record_house_spend`); BYO spend is excluded from the platform cap (`app.py` generate path). |
| ENG-01 | Fixed in code; **owner action** | `adpilot/providers/video_router.py`: generative video providers with failover. Needs provider keys. |
| ENG-03 | Fixed | `adpilot/video/assemble.py` renders storyboard beats and the end card. |
| ENG-04 | Fixed | `adpilot/render/fonts.py`: per-script Noto fallback chain, RAQM layout where available. |
| ENG-05, UX-08 | Fixed | `adpilot/render/placements.py`: one composition per placement. |
| ENG-07, UX-05, UX-06 | Fixed | `adpilot/creative_doc.py`: layered creative documents with versions; the editor edits the document. |
| ENG-08 | Fixed | `adpilot/providers/llm.py`: no `temperature` for models that reject it, `output_config` effort and JSON schema, `stop_reason` checked. |
| ENG-12 | Fixed | `adpilot/generate/product_lock.py`. |
| ENG-13 | Fixed | `adpilot/brand/structured.py` (JSON-LD/OpenGraph/platform feeds); fetches go through `adpilot/netguard.py`. |
| PUB-03, UX-02 | Fixed | Studio Publish/Schedule buttons call the publish API (`adpilot/api/studio.html`). |
| PUB-04, OPS-06 | Fixed in code; **owner action** | `deploy/cloudflare/wrangler.jsonc` cron triggers; the Worker sends `X-Cron-Secret` to `/publish/run-due` and `/jobs/run`. `ADPILOT_CRON_SECRET` must be set on the Worker and container. |
| OPS-01 | Fixed in code; **owner action** | `deploy/cloudflare/worker/index.ts` passes an allow-listed set of Worker secrets to the container. The secrets themselves must be created. |
| PUB-05 | Fixed | `adpilot/publish/meta.py` only uses native scheduling 10 minutes to 30 days ahead; a past time is never sent. |
| PUB-06 | Fixed in code; **owner action** | Instagram publishing in `adpilot/publish/meta.py`/`publishers.py`. Needs Meta app review for the publishing permissions. |
| PUB-07 | Partial | LinkedIn, TikTok, X, Pinterest, YouTube, Threads and Google Business Profile publishers exist (`adpilot/publish/networks/`). Snapchat and Reddit publishers are not implemented. Each network needs its own app credentials and app review. |
| PUB-08 | Fixed | `adpilot/ads/launch.py`, `adpilot/ads/accounts.py`: per-tenant ad accounts; launch needs a typed phrase and the password. |
| PUB-09 | Fixed | `adpilot/meta_graph.py`: default Graph API `v27.0` with a deprecation table. |
| UX-03 | Not re-verified | Click count was not measured in a browser during this review. |
| UX-07 | Fixed | Video documents are editable and re-renderable (`adpilot/api/routes_video.py`). |
| UX-09 | Fixed | `studio.html` has a ≤900 px layout. Not checked in a browser during this review. |
| UX-10 | Fixed | Interactive controls are `<button>` elements. Not checked with a keyboard during this review. |
| OPS-07 | Fixed | `wrangler.jsonc`: `standard-1`, `max_instances: 4`. |
| OPS-09 | Fixed | The auth middleware runs store calls in the thread pool and caches bootstrap state (`app.py`). |
| OPS-10 | Fixed | Dedicated `records` and `counters` tables with account indexes (`convex/schema.ts`, `convex/records.ts`). |

### Remaining hardening notes (not exploitable as found; recorded for follow-up)

1. **Legacy unowned media** — fixed (2026-12-12): `adpilot/media_migrate.py` (run with
   `scripts/migrate_legacy_media.py` or `POST /ops/legacy-media/migrate`, cron secret) binds every
   legacy media id a tenant's stored data refers to, to that tenant; idempotent and resumable;
   ids referred to by several tenants are listed as conflicts for the operator, and so are ids
   one tenant refers to only from user-written records (posts, brands, creative docs: anyone
   signed in could paste a legacy id there), which are `unverified` until the operator accepts
   them; only data the server wrote (generated ad sets and campaigns, the media index) is proof
   of ownership. `/ops/readyz` reports `legacy_media.remaining` and `truncated` (collections cut
   off at the 1000-row page). `gallery.legacy_media_served()` stops serving unowned media once a
   complete run reports 0 remaining and 0 truncated, or when `ADPILOT_SERVE_LEGACY_MEDIA=0`;
   until then the default `1` keeps old media loading. Also fixed on the way: a failed owner-index read made
   `owner_of()` return None, so `can_access` treated owned media as legacy; it now fails closed
   (`tests/test_legacy_media_migration.py`). Stored references are not rewritten into signed
   URLs, because those expire after at most 7 days; signed URLs are still minted at publish time.
   Runbook: `deploy/cloudflare/README.md`, "Legacy media migration".
2. **Client IP fallback** — fixed: `request_ctx.client_ip` uses `CF-Connecting-IP`, then the last
   `X-Forwarded-For` entry only with `ADPILOT_TRUST_XFF=1`, else the socket peer.
3. **Provider-returned video URLs** — fixed: `adpilot/video/fetch.py` downloads through
   `netguard.safe_get` (resolve once, connect to the vetted IP with Host/SNI kept), hop by hop, under
   a byte cap and a 10-minute deadline.
4. **White-label hosts** — fixed: `whitelabel.tenant_for_host` serves a host only once it is verified
   (Cloudflare `active`, or marked by a platform admin for a manual host); an unverified claim binds
   nothing. The first claimant still holds the name until it removes it.
5. **Inline handlers / `'unsafe-inline'`** — fixed (2026-12-12): `admin.html`'s inline handlers
   are replaced by event delegation on `data-act` / `data-change` attributes, and every rendered
   page (studio, admin, landing, docs, help) enforces the nonce policy: `script-src 'self'
   'nonce-…'`, `script-src-attr 'none'`, no Report-Only fallback. Every other response
   (review portal, legal pages, JSON, static files) gets `csp.DEFAULT`: `script-src 'self';
   script-src-attr 'none'`. `tests/test_csp_pages.py` loads every served page, parses its policy,
   checks each inline script against the nonce or a hash in the policy and scans every page and
   studio script for inline handlers; `tests/e2e/test_csp_console.py` loads the studio and the
   admin console in Chromium and asserts no CSP violation. Residual: `style-src` keeps
   `'unsafe-inline'` because the studio and its generated markup use many `style=""`
   attributes; inline style cannot run script.
6. **Queued API jobs** — fixed: the job records its key id and re-checks the key when it starts
   (`apikeys.inactive_reason`: revoked, expired, plan, scope); otherwise it fails with that reason
   before any credits are reserved.
7. **Store-down tokens**: when the store is unreachable, `make_token` issues a token with session
   version 0; `authenticate_token` accepts it only while the stored version is also 0.
8. **Copy edits saved before this review** carry no brand — fixed: client-restricted members neither
   read nor edit brandless copy edits (owners and admins still do).

### Owner actions (cannot be done from the repository)

- Set `ADPILOT_BACKEND_KEY` on Convex and as a container secret; rotate every key and token that was
  stored while the store was open.
- Set `ADPILOT_AUTH_SECRET` (≥32 random characters), `ADPILOT_CRON_SECRET` (Worker and container),
  and `ADPILOT_PUBLIC_ORIGIN`.
- Stripe: `STRIPE_SECRET_KEY` (restricted key), `STRIPE_WEBHOOK_SECRET`, Price IDs; register the
  webhook endpoint; configure Stripe Tax, invoices, Customer Portal and dunning.
- Social and ad platforms: app credentials per network and the platform app reviews (Meta publishing
  and ads permissions, LinkedIn, TikTok, X, Pinterest, Google/YouTube, Threads).
- Run the legacy media migration (`deploy/cloudflare/README.md`) until `/ops/readyz` shows
  `legacy_media.remaining: 0` and `truncated: 0`; resolve the conflicts and unverified ids it lists.

## Second pass — external methodology (2026‑12‑09)

Re‑audited against the **Cloudflare security‑audit skill** (principles: adversarial
validation, severity = likelihood × impact, defence‑in‑depth gaps are hardening
notes) and **Anthropic's claude‑code‑security‑review** category taxonomy
(input‑validation, authn/z, crypto/secrets, injection/RCE, data‑exposure). Both were
read as reference data only. New result:

- **#23 [FIXED — HIGH] Path traversal / arbitrary file write via brand slug.**
  `create_brand` used `req.slug` **raw**; the JSON store writes `brands_dir/<slug>.json`
  and the video render uses `out_dir/<slug>`, so `POST /brands {"slug":"../../x"}` could
  write/delete JSON (or an MP4) anywhere the process can. Fixed: the slug is always
  `slugify`‑sanitised at the API, **and** the JSON store rejects any path that escapes
  its own folder (`_child`). Regression test added.
- **Checked clean:** XXE (sitemap is regex‑scanned; HTML uses `html.parser` — no entity
  resolution), command injection (list‑form `subprocess`), NoSQL injection (Convex
  indexed `eq`, not string‑built), unsafe deserialization (no pickle/`yaml.load`/`eval`),
  sensitive‑data logging (the app logs nothing), client prototype pollution (the two
  `Object.assign` calls target fresh objects, never `Object.prototype`). `/diag` error
  echoes are owner‑gated.
- **Tied to multi‑tenancy (#68, not yet built):** brands, ad‑sets, connections and
  posts are workspace‑global today (one shared workspace, by design) — when per‑tenant
  signups land they must be scoped by account to avoid cross‑tenant IDOR.

Test status: **125 passing** (incl. the image-gallery persistence + traversal-guard suite).

---

## Critical

1. **[FIXED] API‑key exfiltration via the LLM router** — `providers/llm.py` `LLMConfig.resolved()`.
   A request to `/generate` or `/video` can pass `llm:[{provider:"openai", base_url:"https://attacker/"}]`
   with a blank key; `resolved()` backfilled the **server's** stored OpenAI key and honoured the
   attacker `base_url`, so the server POSTed its own key (and the prompt) to the attacker. Fixed:
   for a known provider we now ALWAYS use the official API host and only then attach the server key;
   a custom `base_url` is honoured only for an unknown provider and only with a key the request itself
   supplied. (Also closes an SSRF via the same field.)

2. **[FIXED] Broken access control on user admin** — `api/app.py` auth middleware.
   The middleware exempted **all** of `/auth/*`, but that includes `GET /auth/users`,
   `POST /auth/users/{uid}/role` and `DELETE /auth/users/{uid}`. So **anyone unauthenticated could
   list every user, promote themselves to owner, or delete users.** Fixed: only the genuinely public
   auth endpoints (`/auth/config`, `/auth/me`, `/auth/signup`, `/auth/login`, `/auth/logout`) are
   exempt; the `/auth/users*` admin endpoints now go through the owner role gate. Regression test added.

3. **[FIXED] SSRF on every site fetch** _(prior pass)_ — `brand/extractor.py`, `brand/intelligence.py`,
   `generate/compose.py`. User/page URLs were fetched server‑side with no host check and followed
   redirects — reachable: cloud metadata (`169.254.169.254`), `localhost`, internal IPs. Fixed with
   `netguard.safe_get` (resolve host → block private/loopback/link‑local/metadata; re‑validate every
   redirect hop).

---

## High

4. **[FIXED] Convex functions are unauthenticated** — `convex/settings.ts`, `brands.ts`, `ads.ts`.
   _Resolved: secret-bearing logic moved to `internalQuery`/`internalMutation`; the public
   gateways require the backend key (`assertBackend`), which now **fails closed in production**.
   Set `ADPILOT_BACKEND_KEY` to enforce everywhere._ Original finding:
   These are public `query`/`mutation` functions with **no auth check**. Anyone who knows the
   `CONVEX_URL` can `POST {CONVEX_URL}/api/query` with path `settings:listSettings` and dump the entire
   flat store — API keys, **user password hashes**, social tokens, the JWT signing secret. The URL is
   not exposed to the browser (so today it's gated only by URL secrecy — weak; a single leak in logs or
   an error exposes everything). **Fix:** make the secret‑bearing functions `internalQuery`/
   `internalMutation` (not reachable over the public API) and have the Python `ConvexStore` call them
   with the Convex **admin key**; or add an auth check (shared bearer) to each handler. This is the
   single most important pre‑launch infra fix.

5. **[FIXED] Live ad spend reachable by a viewer** — `api/app.py` role gate.
   `/autopilot/launch` and `/autopilot/optimize` matched no role rule → defaulted to **viewer**, so a
   read‑only user could trigger campaign launches/optimizations (going live still needs the confirm
   token, but the endpoints shouldn't be viewer‑callable at all). Fixed: `/autopilot/*` now requires
   editor.

6. **[FIXED] Stored‑XSS in the legacy admin UI** — `api/admin.html` served at `/admin`.
   `admin.html` has **no escaping at all** and interpolates brand name, URL and generated copy straight
   into `innerHTML`. Rather than patch dead UI, `/admin` now serves the authenticated studio (a
   superset); `admin.html` is retired from routing.

7. **[FIXED] Stored‑XSS in the studio** _(prior pass)_ — `api/studio.html`.
   Brand name (3 sinks), scraped/edited target labels (category tabs), the brand menu and language
   options were interpolated unescaped. Escaped them all; tabs now dispatch by index. Verified with an
   `<img onerror>` payload: no execution.

---

## Medium / Low (flagged — mostly pre‑launch hardening)

8. **[FLAGGED] Billing integrity** — `/account/plan` and `/account/topup` are owner‑callable, so once
   tenants are real a customer could grant *themselves* any plan/credits for free. Must be driven by the
   Stripe webhook before public signup. Fine today (single workspace).

9. **[FLAGGED] Unbounded adSet growth** — `convex/ads.ts` `saveAdset` always `insert`s (campaigns dedupe
   by id; adSets have no id and accumulate). Every `/generate` adds a row forever → storage/cost creep.
   Give adSets an id and patch, or prune old rows.

10. **[FIXED] No hosted image gallery** — `/generate` returned images inline (base64) and the history
    save stripped the bytes, so Studio‑generated pictures were never persisted. _Resolved:
    `adpilot/gallery.py` writes each image to a keyed on-disk gallery; the saved campaign keeps its
    `image_url`; `GET /gallery/<id>.png` serves it (id = random 128-bit token, traversal-guarded);
    `/history` returns the pictures and the studio shows thumbnails. Proven end-to-end + regression
    tests. For multi-node, point `ADPILOT_GALLERY_DIR` at a shared volume or swap in R2._

11. **[FLAGGED] Bootstrap‑open race** — until the first signup the app is fully open; the first visitor
    after deploy becomes owner. Claim the owner account immediately post‑deploy.

12. **[FLAGGED] No rate‑limiting** on `/auth/login` and `/auth/signup` (brute‑force + signup spam).

13. **[FLAGGED] Screenshot capture SSRF** — `brand/intelligence.py` drives a headless browser to the
    URL (`capture_screens`, off by default); that path isn't covered by `netguard`. Keep off, or guard
    the URL before `page.goto`.

14. **[FIXED] Cron‑secret timing** _(prior pass)_ — `/publish/run-due` now compares the secret
    constant‑time.

15. **[FIXED] Trial cap not enforced** _(prior pass)_ — trial accounts are hard‑capped at 3 image
    credits (video already blocked); paid plans stay unlimited with overage.

16. **[FIXED] Brand‑map wipe on re‑create** _(prior pass)_ — `create_brand` preserved existing
    targets/mapped_at/business instead of overwriting with an empty profile.

17. **[NOTE] Meta metrics token in URL** — `platforms/meta.py` `_fetch_metrics` sends `access_token` as
    a query param (Graph API GET design); it can land in proxy/access logs. POSTs correctly keep it in
    the body.

18. **[NOTE] No CSRF tokens** — state‑changing POSTs rely on `SameSite=Lax` cookies (reasonable
    baseline; add tokens before high‑value actions open to the public).

19. **[NOTE] `open_signup` hardcoded true** (`/auth/config`) — no way to close signups yet.
    Signup also reveals whether an email already exists (user enumeration).

20. **[NOTE] Dead bug** — `generate/compliance.py` `_host()` uses `lstrip("www.")` (strips a char set,
    not the prefix); the function is unused, so harmless — remove or fix.

21. **[NOTE] gpt‑image‑2 deprecation** (~Feb 2027) → move to gpt‑image‑2.6 (one‑line model change).

22. **[NOTE] Auth secret read per request** — `auth._secret()` hits the store on every token
    verify/issue (a Convex round‑trip per authenticated request). Cache it in‑process.

---

## What's sound (verified, not just assumed)

- **Auth crypto** — PBKDF2‑HMAC‑SHA256, 210k iters, random per‑user salt, constant‑time compares;
  HS256 tokens whose verifier requires header `alg`=HS256 / `typ`=JWT (no `none`/alg‑confusion), with
  `iss`/`aud`/`exp` checks and the current role re‑read from the store each request.
- **Secret handling** — keys are environment-only (`adpilot/secrets.py::ENV_ONLY`; Cloudflare secrets → container env):
  the admin console cannot store them (`POST /settings`, `POST /connections/facebook/config` → 410) and a value an old
  build left in the settings store is ignored and only *listed* by `/settings`, which reports set/not-set, never values;
  `/diag` and `/providers` leak nothing; LLM/provider errors include provider+model but never the key;
  per‑request BYO‑key override is a `contextvar` (no cross‑request bleed).
- **No dangerous execution** — no `eval`/`exec`/`os.system`/`pickle`; `yaml.safe_load` only;
  `subprocess.run` is list‑form (no shell) with server‑generated paths.
- **Publish layer** — tokens stored server‑side, `public()` strips them; `run-due` is secret‑gated and
  fails closed; nothing posts until a real connection exists.
- **Billing math** — every plan holds ≥50% margin at full use; top‑ups at 70%; trial hard‑capped.

## Test status
`112 passing` after this pass (new: SSRF guard, access‑control regression, trial cap, XSS payload check).
After Phase 0 (2026‑12‑11): `303 passed` (pytest), Convex functions 14 passed (`tests/convex/run.sh`),
Worker 11 passed (`tests/worker/run.sh`), studio inline JS passes `node --check`.
After the final security review (2026‑12‑11): `1237 passed` (pytest, local, external HTTP mocked);
studio and admin inline JS and the `static/ext` and `static/review` scripts pass `node --check`.
