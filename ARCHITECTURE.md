# AdPilot architecture

AdPilot is a multi-tenant FastAPI service (`adpilot/api/app.py`) with Convex as the
durable store (`adpilot/store/convex_store.py`; `jsonstore.py` for dev and tests), a
single-page studio (`adpilot/api/studio.html`), and provider adapters for LLM, image
and video generation with failover. Every request runs inside one **account** (the
tenant). The auth middleware resolves the session and records the account in
`adpilot/request_ctx.py`. A platform admin operates the service and belongs to no
account.

This document describes the contracts that feature tracks build on. Each module
repeats its own contract in its docstring. When the two disagree, the code and its
tests decide.

---

## Extension contracts

### 1. Routes and authorization — `adpilot/api/deps.py`, `adpilot/api/routers.py`

**Adding a feature router**

1. Create `adpilot/api/routes_<name>.py` with `router = new_router(tags=[...])`.
2. Add one line to `ROUTERS` in `adpilot/api/routers.py`. `app.py` includes every
   router in that list, in order, after its own routes.

**Dependencies** (FastAPI `Depends`)

| Dependency | Gives / enforces |
| --- | --- |
| `current_user` | The signed-in user dict, or 401. While no user exists yet (bootstrap), a synthetic owner. |
| `optional_user` | The user, or `None`. Marks a route as deliberately open. |
| `current_account_id` | The caller's account id (`"default"` = house workspace). |
| `require_role("viewer" \| "editor" \| "owner")` | Role ladder viewer < editor (= member) < owner. A platform admin always passes. |
| `require_perm(name)` | A delegable capability: `campaigns.manage`, `campaigns.view`, `tokens.add`, `billing.plan`, `members.manage`. The owner always has it. |
| `require_platform_admin` | Operator only. |
| `require_active_account` | 402/403 when the subscription is canceled, past due beyond grace, or on admin hold. |

**Deny by default.** Routes built with `new_router()` use `GuardedRoute`. A route
that declares none of the guards above (`require_*` or `optional_user`) automatically
gets `DEFAULT_GUARD = require_role("editor")`. A new route is therefore never
accidentally public or viewer-writable.

**Public paths.** `register_public_path(path)` lets a path through the session
middleware without a cookie. A value ending in `/` is a prefix; any other value is
an exact path. `/`, relative paths and `..` are rejected. The middleware still
attaches the user and account when a valid cookie is present. The endpoint must
authenticate the request itself, for example with a signature or a cron secret.

Registered public paths: `/publish/run-due`, `/m/`, `/jobs/run`, `/static/`,
`/app/extensions.js`, and for the agency track `/review`, `/review/api/` (review-link
token), `/api/v1/` and `/mcp` (API key).

### 2. Tenant-scoped records — `adpilot/store/records.py` and `Store`

Every store (`JSONStore`, `ConvexStore`, and any KV-only store via
`KVRecordsMixin`) implements:

```python
put_record(collection, rid, data, account_id) -> dict        # stamps id, accountId, updatedAt
get_record(collection, rid, account_id) -> dict | None
list_records(collection, account_id, where=None, limit=200) -> list[dict]   # newest first, max 1000
list_all_records(collection, where=None, limit=200)          # cross-account: runners/admin ONLY
delete_record(collection, rid, account_id) -> bool
get_counters(collection, rid, account_id) -> dict
add_counter(collection, rid, field, delta, account_id, floor=None) -> float   # atomic
set_counter(collection, rid, field, value, account_id, only_if_absent=False)
draw_down(collection, rid, fields, amount, account_id) -> {field: taken}      # atomic, in order
```

- **`account_id` is mandatory.** `None` means the house workspace (`"default"`).
  Platform-global data uses `PLATFORM = "__platform__"`.
- `where` matches top-level fields by equality.
- Allowed names:
  - collection: `[a-z][a-z0-9_]{0,47}`
  - record id: `[A-Za-z0-9_.:-]{1,128}`
  - field: `[A-Za-z][A-Za-z0-9_]{0,63}`
  - Anything else raises `RecordError`.
- `add_counter` with a `floor`, and `draw_down`, raise
  `InsufficientBalance(available=)` instead of going below the floor.
- On Convex, each call is one mutation (`convex/records.ts`, guarded by
  `assertBackend`). The tables are `records` and `counters`. On JSON, writes are
  atomic (temp file + `os.replace`) and hold a process lock plus an `fcntl` file lock.

Collections in use:

| Collection | Contents |
| --- | --- |
| `connections` | Social tokens, sealed |
| `posts` | Publish queue |
| `oauth_states` | OAuth `state` values |
| `bugs` | Bug reports |
| `media` | Per-account media index |
| `media_owner` | Media owner index, under `__platform__` |
| `entitlements` | Counters, plus the `period` record |
| `reservations` | Credit reservations |
| `ledger` | Every balance change |
| `jobs`, `job_claims` | Background jobs and their per-attempt claims |
| `creative_docs`, `creative_doc_versions`, `creative_doc_seq` | Creative documents, version history, version counter |
| `migrations` | Legacy-migration markers |

### 3. Encryption at rest — `adpilot/crypto.py`

- `seal(plaintext, aad="") -> "v1:<kid>:<b64url(nonce||ciphertext)>"` (AES-256-GCM).
- `open(token, aad)` decrypts and raises `CryptoError` on tamper or a wrong `aad`.
- `reveal(value, aad)` passes legacy plaintext through unchanged. Use it to migrate
  on read.
- Also available: `is_sealed`, `seal_if_plain`.
- **Always bind an `aad`**, `"<account>:<purpose>"`. Examples:
  - `"acme:byo:openai"`
  - `"acme:conn:meta"`
  - `"__platform__:meta_app_secret"`
- Key: `ADPILOT_ENCRYPTION_KEY` (base64, 32 bytes). For rotation,
  `ADPILOT_ENCRYPTION_KEY_PREVIOUS` (comma-separated) keeps old values readable.
- Without the key, a key is derived from `ADPILOT_AUTH_SECRET` with a loud warning.
  Outside production with neither set, a dev key file is used. In production with
  neither set, `seal()` raises `CryptoConfigError`.
- Used for: BYO provider keys, social tokens and refresh tokens, PKCE verifiers, and
  the Meta app secret.

### 4. Media ownership and signed URLs — `adpilot/gallery.py`, `adpilot/media_urls.py`

- `gallery.save(data, account_id=None)` and `save_video` record the owner. `None`
  means the request's account.
- `GET /gallery/{id}` and `GET /video/file/{id}` serve media only to the owning account
  (or a platform admin). Every other caller gets 404.
- Legacy media without an owner stays readable unless `ADPILOT_SERVE_LEGACY_MEDIA=0`.
- For networks that download media themselves:
  - `media_urls.sign(media_id, kind, ttl)` returns `/m/{kind}/{id}?exp=&sig=`, valid
    for at most 7 days.
  - `media_urls.absolute(path)` prefixes `ADPILOT_PUBLIC_ORIGIN`.

### 5. Entitlements — `adpilot/entitlements.py`

This module is the only place paid work is gated. There are two meters:

- **Credits** cover generation on the house keys.
- **Publishes** cover posts that go live. They are hard-capped for every plan,
  including BYO.

BYO generation counts against the plan's `byo_gen_cap`, never against credits.

**Plans** (`PLANS`). Prices are net, excluding VAT; Stripe Tax adds VAT.

| Plan | Monthly € | Annual (€/month) | Credits | Publishes | Brands | Seats | BYO cap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `free` | 0 | — | 10, one-time | 3 | 1 | 1 | none |
| `creator` | 29 | 24 | 150 | 30 | 1 | 1 | 300 |
| `business` | 79 | 65 | 500 | 120 | 3 | 3 | 1200 |
| `agency` | 199 | 165 | 1400 | 400 | 10 | 5 | 4000 |
| `agency_pro` | 449 | 375 | 3500 | 1200 | 30 | 15 | 12000 |

- `free` has no video, no BYO, and a watermark.
- Paid-launch networks: `creator` Meta only; `business` Meta, Google, TikTok,
  LinkedIn; `agency` and `agency_pro` all networks.
- `enterprise` is custom pricing. `owner` is the internal, unlimited house plan and
  can never be bought.
- Old names map to new ones through `PLAN_ALIASES`: trial→free, starter→creator,
  growth→business, pro→agency, scale→agency_pro.
- `billing.py` re-exports the catalog.

**Credit weights** (`CREDIT_WEIGHTS`, `credits_for(kind, units, quality=, duration_s=)`):

- Images: standard 1, premium 3, 4K 5.
- Video, per 15-second block: draft 25, standard 55, premium 130, 4K 200.
- Copy is free.

The template MP4 render (`/video`, `/autopilot/launch`) is priced as **draft**.

**Add-ons** (`ADDONS`): credits 100/€15, 500/€75, 2000/€299; +100 publishes €15;
extra brand €12; extra seat €10.

**Flow for any paid operation:**

```python
res = entitlements.reserve(account_id, "image", units, byo=False, meta={...})   # before ANY provider call
try:
    made = do_work()
    entitlements.commit(res, used_units=made)     # bills `made`, refunds the rest
except Exception:
    entitlements.release(res)                     # failed work is never billed
    raise
```

`reserve` atomically draws included credits first, then purchased credits (or the
BYO cap). It **fails closed**:

| Error | HTTP | `code` |
| --- | --- | --- |
| `NotEntitled` | 402 | `not_in_plan` |
| `QuotaExceeded` | 402 | `quota_exceeded` |
| `AccountNotActive` | 402 / 403 | `account_inactive` |
| `StoreUnavailable` | 503 | `store_unavailable` |

All of these subclass `EntitlementError`. `app.py` maps them to JSON
`{detail, code}` with an `X-AdPilot-Code` header. `http_error(e)` does the same for
an `HTTPException`.

**Other functions:**

- `require_active`, `snapshot`, `available`, `uses_byo(account, provider)`
- `check_publish` / `record_publish` / `refund_publish`
- `brand_limit` / `seat_limit` / `check_brand_limit` / `check_seat_limit`
  (limits include add-ons)
- `start_period(account_id, plan, period_end, period_start=None, ref=)`: the Stripe
  webhook entry point. It resets included credits, publishes and the BYO cap; keeps
  purchased credits; sets `periodStart` / `periodEnd`; and is idempotent per `ref`.
- `change_plan` (admin)
- `grant(account_id, "credits" | "publishes" | "brands" | "seats", qty, kind="purchase" | "goodwill", ref=)`:
  idempotent per `ref`.
- `ledger(account_id)`

**Spend ceilings.** House-key spend is bounded twice:

- Per account, by `account_spend_cap_usd` / `house_budget_units`.
  `ADPILOT_ACCOUNT_SPEND_CAP_USD` sets a flat cap; the default is
  `ADPILOT_USD_PER_CREDIT_CEILING` (0.10) × the account's credit pool.
- Platform-wide, by the `usage.py` ceiling, `ADPILOT_MONTHLY_CAP`.

BYO spend counts against neither.

**Wired today:**

- `/generate`, `/video` and `/autopilot/launch` use reserve, commit and release.
- `POST /publish` calls `check_publish`.
- The scheduler records each publish against the post's own account and refunds
  rejected posts.
- `POST /brands` enforces the brand limit.
- `POST /account/members` enforces the seat limit.

### 6. Background jobs — `adpilot/jobs.py`, `adpilot/api/routes_jobs.py`

```python
@jobs.register("video.render")
def render(ctx: jobs.JobContext):           # ctx.id, .kind, .account_id, .payload, .attempt
    ctx.progress(40, "rendering")
    return {"video_id": "..."}              # JSON result

jobs.enqueue("video.render", payload, account_id, idempotency_key=None, max_attempts=3, delay_s=0)
jobs.get(job_id, account_id)                # None for any other account
jobs.run_pending(limit=10, deadline=None)   # -> {ran, succeeded, failed, retried, skipped}
```

- A handler runs with the job's account set as the request context.
- Each attempt is claimed atomically through a counter, so no attempt runs twice.
- Failures retry with backoff of 30s × 2ⁿ (capped at 1h) until `max_attempts`.
  Raise `jobs.PermanentError` to fail at once.
- A job whose runner died (lease of 15 minutes) is retried.
- Runners:
  - `POST /jobs/run` with header `X-Cron-Secret: $ADPILOT_CRON_SECRET`. It fails
    closed: 503 if the secret is unset, 401 if it is wrong.
  - An in-process dev runner when `ADPILOT_JOBS_INPROCESS=1`.
- `GET /jobs/{id}` returns the caller's own job, without its payload.

### 7. Creative documents — `adpilot/creative_doc.py`, `adpilot/api/routes_creatives.py`

**Models** (pydantic, `extra="forbid"`):

- `CreativeDoc {id, accountId, brand, placement, width, height, background, layers, safe_zone, version, parent_id}`.
  - `background` is `{asset_id, url, prompt, provider, seed, crop, color}`.
  - `layers` is a discriminated union on `type`: `TextLayer`, `ImageLayer`,
    `LogoLayer`, `CtaLayer`, `ShapeLayer`.
  - Every layer has normalised `x, y, w, h` (0..1), plus `rotation`, `z`,
    `opacity` and `locked`.
  - Text and CTA layers also have `font_family`, `font_weight`, `font_size`
    (pixels at the document size), `color` and `align`.
- `VideoDoc {id, aspect, duration, scenes[{asset_id|url, duration, overlays, transition, prompt}], captions[{start, end, text}], audio{music_url, voiceover_text, voice}, end_card}`.
- `parse_doc(dict)` chooses the model by `kind` (`image` or `video`).
- URLs must be `https://` or same-origin paths.

**Storage:**

- `save_doc(doc, account_id, expected_version=None)`. A stale
  `expected_version` raises `VersionConflict` (409).
- `get_doc`, `list_versions`, `get_version`.
- `accountId` is always set by the server.

**Rendering.** `render_png(doc, account_id) -> bytes` uses Pillow with the
composer's fonts. It draws only gallery assets the account may access and never
fetches a URL.

**Routes:**

| Route | Who | What |
| --- | --- | --- |
| `GET /creatives/{id}` | viewer | Current document |
| `PUT /creatives/{id}?expected_version=` | editor | Save a new version |
| `GET /creatives/{id}/versions` | viewer | Version history |
| `POST /creatives/{id}/render` | editor | Render; returns `{image_id, url, version}` |

### 8. Social networks — `adpilot/publish/base.py`

```python
class NetworkConnector(ABC):
    name, display, scopes, supports, uses_pkce      # supports: organic_image, organic_video,
                                                    # carousel, story, reel, paid
    def auth_url(self, state, redirect_uri, code_challenge=None) -> str
    def exchange_code(self, code, redirect_uri, code_verifier=None) -> TokenSet
    def refresh(self, token) -> TokenSet            # default: NotSupported
    def list_targets(self, token) -> list[Target]
    def connect(self, account_id, token) -> dict    # default: store first target as a connection
    def publish(self, target, token, payload: PostPayload) -> PublishResult  # {ok, remote_id, permalink, ...}
    def delete(self, target, token, remote_id) -> bool
    def media_requirements(self) -> dict
    def is_configured(self) -> bool

base.register(MyConnector()); base.get("meta"); base.all_connectors()
```

**Generic routes** (`adpilot/api/routes_connect.py`):

- `GET /connect/networks` (viewer) lists the registered networks.
- `GET /connect/{network}/start` (owner) returns `{url}`.
- `GET /connect/{network}/callback` (owner) redirects to
  `/app?connect=<network>&status=connected|denied|badstate|error`.

**OAuth state** (`publish/oauth_state.py`):

- HMAC-signed and bound to network + account + user.
- Single use: a concurrent second use is rejected. TTL 10 minutes.
- When `uses_pkce` is set, it carries a PKCE S256 challenge; the verifier is
  sealed at rest.

**Connections** (`publish/connections.py`) store tokens sealed.

**Meta** (`publish/meta.py`, `MetaConnector`, name `meta`) covers Facebook Pages.
The legacy `/connections/facebook/*` routes and the scheduler's publisher delegate
to it. Instagram publishing is a separate track; for now the linked IG account is
only stored.

**Rules:**

- Connectors talk only to the network's fixed API hosts.
- Tokens never go into browser URLs or logs.
- A refused post is `PublishResult(ok=False, error=...)`.

### 9. Studio extensions — `adpilot/api/routes_static.py`, `studio.html`

**Serving:**

- `GET /static/{path}` serves files from `adpilot/api/static/`.
  - Only explicitly mapped MIME types are served.
  - Traversal, dot-files and unknown types return 404.
  - Headers: `Cache-Control: public, max-age=3600`, an ETag, and `nosniff`.
- `GET /app/extensions.js` concatenates `adpilot/api/static/ext/*.js` in file-name
  order.
  - Each file runs in its own function scope, inside try/catch, so one broken
    extension cannot stop the others.
  - Headers: ETag and `no-cache`.
  - The studio loads it **after** the core script.
- To add an extension, drop a file such as `adpilot/api/static/ext/30-my-feature.js`.
  The sample is `ext/10-copy-caption.js`.

**`window.AdPilot` (version 1, frozen):**

| Member | Contract |
| --- | --- |
| `api(path, {method, body, quiet})` | Same-origin JSON fetch with the session cookie. Resolves to parsed JSON. On error it throws `Error(detail)` with `.status` and `.data`, and shows a toast unless `quiet`. |
| `esc(s)`, `safeUrl(u, kind)` | Escape for HTML / allow only http(s) and same-origin URLs. **Every value rendered into `innerHTML` goes through `esc()`.** |
| `t(key)` | Translated string for the current UI language. Falls back to English, then to the key. |
| `i18n.add(lang, dict)` | Add strings for `en`, `ro`, `el`, `fr` or `de`. Ship all five together. |
| `toast(msg, bad)` | Show a status toast. |
| `registerView({id, label, icon, order, render(el)})` | Adds a rail link and a `#view-ext-<id>` section. `render(el)` runs each time the view opens. `id` matches `[a-z][a-z0-9-]{0,31}`. `icon` is one of grid, calendar, chart, image, video, users, link, spark, dot. |
| `registerCardAction({id, label, order, onClick(variant, ctx)})` | Adds a button on each generated creative card. `ctx` is `{index, brand, card}`. |
| `registerSettingsPanel({id, title, order, render(el)})` | Adds a panel to Settings. `render(el)` runs each time Settings opens. |
| `on(event, fn)` → unsubscribe; `emit(event, detail)` | Events: `brand:changed` (brand object), `adset:generated` (the `/generate` response), `creative:updated` (saved document). |
| `saveCreative(doc, expectedVersion)` | `PUT /creatives/{id}`, then emits `creative:updated`. |

**Rules for extensions:**

- Build DOM with `textContent`, or `esc()` every value.
- No inline event handlers and no `eval`; use `addEventListener`.
- Labels are i18n keys.
- Layouts must work at 390 px width.
- Follow the Machine design system: `--accent`, Archivo / Space Mono / Hanken
  Grotesk, and the 44 px grid.

---

### 10. Agency features — `adpilot/{team,clients,approvals,whitelabel,apikeys}.py`, `adpilot/ads/`

All agency routes are mounted through one entry in `routers.ROUTERS`
(`routes_agency.router`, which includes `routes_clients`, `routes_approvals`,
`routes_ads` and `routes_api`). The studio UI is `static/ext/40-agency.js`.

**Team permissions** (`team.py`). A member can grant only permissions it holds;
`members.manage` is owner-only; nobody edits their own grants. Every member change is
written to the `audit_log` collection (`GET /agency/audit`, owner). New permissions:
`keys.manage` (BYO keys, API keys), `ads.spend` (paid launches), `clients.manage`.

**Client workspaces** (`clients.py`, Agency plans). Records `clients/<c_id>` group
brands; `client_access/<user id>` restricts a member to some clients (the auth guard
then 404s other brands, and filters `/brands`, `/history`, `/publish/posts`). A restricted
member manages only its own clients, can't assign a brand it can't reach, and manages
only members restricted to (a subset of) its clients; members it adds inherit its
restriction. `GET /agency/usage.csv?month=YYYY-MM` exports per-client
credits, publishes and ad spend (cells are guarded against spreadsheet formulas).

**Approvals** (`approvals.py`). `approvals/<ap_id>` snapshots the items (creatives are
rendered to an image, posts/variants copied) with a version; `approval_events` is the
audit trail; `approval_comments` carry pins (`x`,`y` in 0..1, `layer_id`, video `t`).
Review links are HMAC-signed tokens (`rv1.`) with an expiry (1 h – 30 days) and a
revocable `review_links` record; the public page is `/review#<token>` (the token stays
in the fragment and is sent as `X-Review-Token`). A client with `requireApproval` holds
`POST /publish` posts as `awaiting_approval` until the request is approved.

**White-label** (`whitelabel.py`). `whitelabel/brand` (name, logo, colours, hide
"Powered by") is shown on review pages. Custom review domains: platform record
`custom_hosts/<host>` maps a hostname to its account; links from another account are
refused on that host. With `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ZONE_ID` the hostname is
created as a Cloudflare for SaaS custom hostname (HTTP DV); otherwise it is "manual".

**Paid ads per tenant** (`adpilot/ads/`).
- `accounts.py`: `ad_connections/<network>` per account; the token is sealed
  (`crypto.seal`, aad `<account>:ads:<network>`) and never returned. Meta connects via
  `/connect/meta_ads/start` (scopes `ads_management`, `ads_read`,
  `business_management`, `pages_show_list`, `pages_read_engagement`), then the owner
  picks the ad account, Page and pixel (`PUT /ads/accounts/meta`). TikTok, Google Ads
  and LinkedIn have the record structure but no OAuth yet.
- `safety.py`: `ad_settings/caps` — per-launch, daily-total and monthly caps in the ad
  account's currency, required before any live launch (fail closed); loop mode
  `off|ask|auto` (`auto`: Agency plans, password consent).
- `launch.py`: `POST /ads/launch/preview` (plan `paid_networks`, connection, caps,
  payload problems; nothing is sent) stores a 10-minute single-use intent; `POST
  /ads/launch/confirm` needs the typed phrase (`LAUNCH 20.00 EUR/DAY`) and the user's
  password, then creates the campaign, ad set, creatives and ads **PAUSED** with the
  account's own token (`ad_campaigns/<ac_id>`). `POST /ads/campaigns/{id}/activate`
  needs the password again and checks the daily-total and monthly caps. The operator's
  env ad credentials and `ADPILOT_LIVE_CONFIRM` are used only by the CLI / house
  workspace; `/autopilot/launch` and `/autopilot/optimize` are dry-run only.
- `insights.py`: job `ads.insights.sync` (hourly while a campaign is active, else every
  6 h) stores daily ad rows in `ad_insights`, computes creative metrics and fatigue
  (frequency, CTR decay, CPA rise) and pauses active campaigns when the monthly cap is
  reached. The monthly spend per campaign is the larger of Meta's month-to-date spend
  (`date_preset=this_month`, includes today) and the campaign's stored daily totals
  (`spendDays`). `GET /ads/report` feeds the analytics view.
- `loop.py`: fatigued ads get fresh copy from the brand (through entitlements) with the
  winner's image: queued as an approval (`ask`) or added to the ad set with the
  fatigued ad paused (`auto`, or when the approval is approved). Each swapped-in ad
  consumes one publish (refunded if Meta refuses it); a launch consumes one per network.

**Public API and MCP** (`apikeys.py`, `api/agency_api.py`, `api/routes_api.py`).
Keys `adp_<id>_<secret>` (Business plans and up) are stored as an HMAC only, shown
once, scoped (`read`, `generate`, `approvals`, `publish`) and revocable
(`/account/api-keys`). A key acts as its creator: scopes are narrowed to the creator's
current permissions and client access on every call, and the key stops when the
creator leaves. Bearer header only; 120 calls/min per key. REST lives under
`/api/v1` (brands, campaign-kits → job, jobs, creatives, approvals, posts). The MCP
server is `POST /mcp` (official Python SDK `mcp>=2.3`, Streamable HTTP, stateless JSON)
with tools `list_brands`, `create_campaign_kit`, `get_job`, `list_creatives`,
`request_approval`, `schedule_post`.

**Owner setup for the agency features:**
1. Meta app: add the redirect URI `<ADPILOT_PUBLIC_ORIGIN>/connect/meta_ads/callback`,
   add the Marketing API product, and submit `ads_management`, `ads_read` and
   `business_management` for App Review (Advanced Access) before tenants connect.
2. Each account sets its spend caps (Settings → Ad accounts & spend caps) before a live
   launch; nothing spends until a campaign is activated with the password.
3. Custom review domains: in the Cloudflare zone that serves the app enable Cloudflare
   for SaaS, set the Fallback Origin to the app hostname, route custom hostnames to the
   Worker, and set `CLOUDFLARE_API_TOKEN` (SSL and Certificates: Edit on that zone) and
   `CLOUDFLARE_ZONE_ID` on the Worker. Agencies point a CNAME at the app host and add the
   TXT record shown in Settings.
4. The job runner (`/jobs/run` with `ADPILOT_CRON_SECRET`) must be scheduled for
   insights syncs and API campaign kits to run.

## Operational notes

**Environment:**

| Variable | Purpose |
| --- | --- |
| `ADPILOT_BACKEND_KEY` | Convex ↔ backend authentication |
| `ADPILOT_ENCRYPTION_KEY` | Encryption at rest |
| `ADPILOT_CRON_SECRET` | `/publish/run-due` and `/jobs/run` |
| `ADPILOT_PUBLIC_ORIGIN` | Signed media URLs and OAuth redirect URIs |
| `ADPILOT_MONTHLY_CAP` | Platform-wide house-key spend ceiling |
| `ADPILOT_ACCOUNT_SPEND_CAP_USD`, `ADPILOT_USD_PER_CREDIT_CEILING` | Per-account house-key spend cap |
| `ADPILOT_SERVE_LEGACY_MEDIA` | Whether unowned legacy media stays readable |
| `ADPILOT_JOBS_INPROCESS` | In-process job runner (dev only) |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ZONE_ID` | Custom review domains via Cloudflare for SaaS (optional) |

**After changing `convex/`,** run `npx convex deploy`. The `records` and `counters`
tables and `convex/records.ts` are required by the records layer.

**Tests:**

- `python -m pytest -q`
- `bash tests/convex/run.sh` for the Convex functions (needs npm).
- Studio JS checks are in `tests/test_studio_extensions.py` (`node --check`) and
  `tests/test_p0_xss.py`.
