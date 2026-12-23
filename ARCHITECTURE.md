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
| `require_perm(name)` | A delegable capability: `campaigns.manage`, `campaigns.view`, `tokens.add`, `billing.plan`, `members.manage`, `keys.manage`, `ads.spend`, `clients.manage`. The owner always has it. |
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
`/app/extensions.js`, `/app/studio.js`, `/app/studio.css`, `/billing/webhook` (Stripe signature), `/plans` (public catalog),
`/meta/deauthorize`, `/meta/data-deletion`, `/meta/data-deletion/status` (Meta
signed_request), the public-site legal pages `/privacy`, `/terms`, `/legal`, `/cookies`,
`/accessibility`, `/withdraw`, `/report` (`routes_public.py`), the ops account steps `/auth/consent`,
`/auth/invite/accept|preview`, `/auth/password/forgot|reset`, `/ops/maintenance/run`
and `/ops/readyz` (cron secret), and for the agency track `/review`, `/review/api/`
(review-link token), `/api/v1/` and `/mcp` (API key), and the crawler files
`/robots.txt` and `/sitemap.xml` (`routes_seo.py`; built from `public_site.PAGES`).

**Mounted routers** (`ROUTERS`, in order): media, jobs, creatives, connect, publish,
public, intel, video, static, billing, networks, render, studio, ops, intelligence (which also
mounts `routes_score`), agency (which mounts clients, approvals, ads and the API).

**Route inventory test.** `tests/test_route_authorization.py` walks every mounted
route (lazily included routers too): each router route must declare a guard, the set
of public paths must equal the reviewed list in the test, and an anonymous request
to every other route must get 401 once an account exists. Adding a public path means
updating that list on purpose.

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
- Legacy media without an owner stays readable to signed-in users until the legacy
  media migration (`adpilot/media_migrate.py`, `scripts/migrate_legacy_media.py`)
  has bound every referenced id to its tenant and reports 0 remaining from a scan
  that read every row (0 truncated), or `ADPILOT_SERVE_LEGACY_MEDIA=0`. Ids referred to
  only from user-written records wait for the operator (`unverified`). `/ops/readyz` reports the count (`legacy_media`).
- An owner-index read failure denies access (it is never treated as legacy media).
- For networks that download media themselves:
  - `media_urls.sign(media_id, kind, ttl)` returns `/m/{kind}/{id}?exp=&sig=`, valid
    for at most 7 days.
  - `media_urls.absolute(path)` prefixes `ADPILOT_PUBLIC_ORIGIN`.
  - Kind `jpeg` serves an image re-encoded as JPEG (Instagram accepts JPEG only).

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
| `agency_pro` | 449 | 399 | 3500 | 1200 | 30 | 15 | 12000 |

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
| `OverageCapReached` (a `QuotaExceeded`) | 402 | `overage_cap_reached` |
| `AccountNotActive` | 402 / 403 | `account_inactive` |
| `StoreUnavailable` | 503 | `store_unavailable` |

All of these subclass `EntitlementError`. `app.py` maps them to JSON
`{detail, code}` with an `X-AdPilot-Code` header. `http_error(e)` does the same for
an `HTTPException`.

**Error codes everywhere.** Any `HTTPException` with a machine code (a dict detail
with `code`, or an `X-AdPilot-Code` header; 429 defaults to `rate_limited`) is
answered as `{detail, code}` with the header set; `detail` stays the English text.
User-facing codes on the publish, billing, quota and generation paths have a
translation `err.code.<code>` in the studio's i18n table (all five languages); a
code without one falls back to the English detail.

**Other functions:**

- `require_active`, `snapshot`, `available`, `uses_byo(account, provider)`
- `hold_publishes(account, n, when=, partial=)` / `release_hold` / `give_back_holds` /
  `publish_held` / `publish_window`; `record_publish` / `refund_publish` (the go-live
  hard cap); `check_publish` / `publish_room` (read-only checks)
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
- `POST /publish`, `POST /publish/all` (and a retry or re-queue of a failed post)
  reserve at scheduling time with `hold_publishes`: ONE atomic `add_counter` of +N on
  `publish_holds/<window>` (field `held`), then the new total is compared with the
  room (remaining publishes); a request that went over gives its N back and gets 402
  (or, `partial`, keeps what fits). Two requests at the same moment can't both take
  the same room. Each new post stores its share as `pub_hold = {w, id}`. The meter
  itself is drawn when the post goes live (`record_publish`, the hard cap); the hold
  is given back once (claim counter `publish_hold_claims/<post>`) when the post
  leaves the queue for good — live, handed to Facebook, failed, cancelled or deleted
  (`scheduler.save_post` / `delete_post`). A retrying post keeps its hold.
- **Billing periods.** Each post counts against the billing period in which it is
  scheduled to go live (`publish_window(account, when)`): window 0 is the stored period
  `[periodStart, periodEnd)`; later windows renew monthly from `periodEnd` on the
  subscription's anchor day, clamped to short months, as Stripe renews (anchor 31:
  Feb 28, Mar 31, Apr 30; the annual roll follows the same days). Free has no period end (its credits are one-time) but a monthly
  publishing allowance: months run from `periodStart` and its included publishes reset
  once per month (`_roll_publish_window`, claim counter `publish_rolls`). The current
  period's room is the remaining publishes minus its holds; a later period's room is
  the plan's allowance for it minus its holds. So next month's posts never block this
  month's (and the other way round); a reschedule into another period moves the hold
  (402 when that period is full). A post due in a later period than the live balance
  belongs to — a Facebook post handed to Facebook's scheduler a month early, or one
  going out before the renewal webhook reset the balance — uses its hold in its own
  period (`consume_hold`: it stays counted there) instead of drawing this period's
  balance; cancelling it before it goes live gives it back there. That needs the hold
  to be under the key of the window its go-live time falls in now
  (`hold_is_later(..., when=)`); otherwise the post draws the live balance. When the
  period's dates change other than by a plain renewal (an upgrade from Free, an
  admin `change_plan`, a renewal off the old scheme), `start_period` / `change_plan`
  re-key every queued post's hold, and a Facebook post's window-counted publish, to
  the window it now falls in (`rekey_holds`). `switch_plan` changes only the plan and
  keeps the period record (dates, `paidThrough`, `publishWindow`).
- The scheduler records each publish against the post's own account and refunds
  rejected posts.
- **Opt-in overage (`adpilot/billing_overage.py`).** When `reserve` (credits) or
  `record_publish` (publishes) would raise `QuotaExceeded` and overage is on for that
  meter, the shortfall is taken as overage instead: its cost (EUR × 10 000) is added
  atomically to `ovReservedE4` on the subscription and compared with the account's
  cap; past the cap the cost is given back and the call raises `OverageCapReached`
  (402 `overage_cap_reached`). A reservation stores what it took (`Reservation.overage`);
  `commit` refunds unused overage first, then records what was used; `release` gives
  it all back. Used overage adds to `ovSpendE4` / `ovCredits` / `ovPublishes` and writes
  ONE ledger entry (`kind="overage"`, `units`, `priceE4`, `amountE4`), which queues the
  Stripe report job. A Facebook-scheduled post's entry carries its go-live time
  (`liveAt`) and is reported only after it (plus the settle delay), so cancelling it
  before then bills nothing. `refund_publish` refunds a publish's overage entry; one
  already reported is cancelled with a meter event adjustment within 23 h of the
  report, later by a customer balance credit of its amount. `hold_publishes` lets the current period's
  posts hold up to the publishes the remaining cap pays for; the go-live draw is
  still the hard cap. BYO work never uses overage. `start_period` resets the counters.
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
- A job's `error` is text a person may read (the studio prints it after "Failed:"):
  a `PermanentError` stores its own message; any other exception stores
  `jobs.RETRY_MESSAGE` (attempts left) or `jobs.FAILED_MESSAGE`, and its class and text
  go to the server log only. `jobs.public()` also cleans `TypeError: …` /
  `PermanentError: …` texts stored by older releases.
- Raise `jobs.Reschedule(delay_s)` to run again later WITHOUT spending an attempt
  (for work that waits on something external, e.g. polling a provider render).
  A job may reschedule itself `MAX_TICKS` (1000) times, then it fails.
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
  Video editing adds (all optional): `title, language, quality (motion|draft|standard|premium|4k),
  engine (v1..v4), outputs[aspect], caption_style{enabled, style (box|highlight|oneword|slam|topline), position,
  accent, font_family, color, background, size}`;
  per scene `sid, text, voiceover, source (generated|image|color), trim_start, color, regenerate`
  and the server-owned `clip_id, clip_hash, clip_duration, clip_engine`; `audio.music_track,
  music_volume`; `end_card.url, background`. See section 10.
- `parse_doc(dict)` chooses the model by `kind` (`image` or `video`).
- URLs must be `https://` or same-origin paths.

**Storage:**

- `save_doc(doc, account_id, expected_version=None)`. A stale
  `expected_version` raises `VersionConflict` (409).
- `get_doc`, `list_versions`, `get_version`.
- `accountId` is always set by the server.

**Rendering** (`adpilot/render/`). `render_png(doc, account_id) -> bytes` and
`render(doc, account_id, watermark=) -> RenderResult{png, width, height, warnings,
boxes, ms}` use Pillow only (no browser). The renderer draws only gallery assets
the account may access and never fetches a URL.

- `fonts.py`: bundled OFL fonts (`adpilot/assets/fonts/`) with a per-character
  fallback chain checked against each font's cmap (Latin, Greek, Cyrillic, Arabic,
  Hebrew, Devanagari, Thai, CJK, Hangul). `webfonts.py` downloads a brand's
  Google Fonts family once (fixed hosts, validated, cached in `ADPILOT_FONT_CACHE`;
  `ADPILOT_WEBFONTS=0` turns it off). Downloads happen only when a concept is built
  from the brand's declared fonts; rendering itself never touches the network.
- `text.py`: bidi runs shaped with libraqm when present, auto-fit that shrinks to
  the layer's minimum size and reports any ellipsis as a `text_truncated` warning
  (text is never cut silently).
- `placements.py`: `square` 1:1, `portrait` 4:5, `story` / `reel` 9:16 with the
  networks' safe zones, `landscape` 1.91:1, `wide` 16:9, `pin` 2:3, resized to each
  platform's spec size. `for_request(platform, placements=, formats=)` picks them.
- `layout.py`: one `Concept` (copy, palette, fonts, logo, background) becomes a
  `CreativeDoc` per placement, laid out bottom-up inside the safe area (CTA reserved
  first, RTL mirrored). Layers keep a `role` (`kicker`, `headline`, `subhead`, `cta`,
  `domain`, `logo`, ...). `relayout(doc, edits)` re-applies an edit; layers placed by
  hand (`auto_layout=false`) keep their geometry.
- `pipeline.py`: `/generate` glue. One AI background per concept (prompt forced to
  "no text"; the raw background is stored as its own gallery asset), one document
  and PNG per placement, and a `creative_concepts/<concept_id>` record linking them.

**`/generate` output.** `GenerateRequest.placements` (optional list of the keys
above) chooses sizes; otherwise `formats`, otherwise the platform's preferred formats
(a director `story` concept leads with 9:16). Each `ad_copy.extra` keeps `image`,
`image_id`, `image_url` (the primary placement) and adds `concept_id`,
`creative_doc_id`, `placement`, `background_id` and `creatives[]`
(`{placement, ratio, width, height, creative_doc_id, version, image_id, image_url,
warnings}`).

**Routes:**

| Route | Who | What |
| --- | --- | --- |
| `GET /creatives/{id}` | viewer | Current document |
| `PUT /creatives/{id}?expected_version=` | editor | Save a new version |
| `GET /creatives/{id}/versions` | viewer | Version history |
| `POST /creatives/{id}/render` | editor | Render; returns `{image_id, url, version}` |
| `GET /render/placements` | viewer | Placement catalogue (sizes, safe zones) and renderer capabilities |
| `GET /creatives/concepts/{concept_id}` | viewer | Linked concept: post copy, QA verdict, its documents |
| `POST /creatives/{concept_id}/apply` | editor | Apply one edit (`layers` by role, `copy`, `expected_versions`) to every linked placement; re-runs the compliance gate; 409 on a stale version |

The studio extension `ext/40-placements.js` ("Sizes & edit" on each card) uses the
last three routes. The concept record keeps the newest render of each placement, and
`GET /history/creatives` returns reopened variants with applied edits
(`render.pipeline.refresh_variant`).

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

**Connections** (`publish/connections.py`) store tokens sealed. An account can hold
many per network: record id `<platform>:<target>`, a `brands` mapping (empty = every
brand), a `primary` flag, and a health `status` (`connected`, `expiring`,
`needs_reconnect`, `pending`) with `expires_at` and `missing_scopes`.

**Meta** (`publish/meta.py`, Graph client `publish/graph.py`):

- `MetaConnector` (`meta`): Facebook Pages. Photo, multi-photo (`attached_media`),
  video (`file_url`) and link posts; native scheduling only 10 minutes to 30 days
  ahead; permalink; remote delete. Connect stores every granted Page and its linked
  Instagram account, and records missing scopes.
- `InstagramConnector` (`instagram`): image, carousel, Reels and Stories via media
  containers, status polling until `FINISHED`, `media_publish`, permalink, and the
  `content_publishing_limit` check. Instagram has no delete endpoint. A container
  made before a failed attempt is kept on the post and polled on the retry
  (`PUBLISHED` counts as sent), so a lost `media_publish` reply never becomes a
  second post. Images reach Instagram as JPEG at most 1440 px wide (`/m/jpeg/`).
- Graph errors are classified (`auth`, `permission`, `rate`, `transient`,
  `permanent`); auth and permission errors set the connection to `needs_reconnect`.
- `POST /meta/deauthorize` and `POST /meta/data-deletion` verify Meta's
  `signed_request` with the app secret. `/privacy` and `/terms` are public.

**Publishing** (`adpilot/api/routes_publish.py`, `publish/scheduler.py`,
`publish/specs.py`, `publish/media.py`):

- `POST /publish` validates every destination against `specs.validate` (caption
  length, hashtags, formats, media size/aspect/duration), creates one post per
  destination under a shared `group_id`, sends "now" posts inline (the cron is the
  fallback), and remembers the destinations as the brand's default.
- `scheduled_for` must carry a UTC offset and be in the future.
- `idempotency_key` makes a repeated request return the same posts.
- The scheduler claims each post atomically per run, retries with backoff up to
  5 attempts, then dead-letters it. A post interrupted while sending is marked
  failed, never re-sent.
- Every publish is checked and recorded against the post's account entitlements.
- Collections: `posts`, `post_claims` (counters), `publish_prefs`, `meta_deletions`.
- Calendar: `GET /publish/posts?start=&end=`, `PATCH` (reschedule), `DELETE`, `POST .../retry`.
  `DELETE /publish/posts/{id}` follows the batch Undo's rules: a queued post is first
  claimed (`scheduler.take_for_cancel`; a runner that owns it wins and the answer is
  409 `busy`), and a Facebook-scheduled post is removed only once Facebook confirms
  the delete — otherwise it is kept and the answer is 409 `remote_delete_kept` with
  the network's note, even with `?force=true` (it would still go live). `force` only
  removes a post that is already live when the network refuses to delete it.
- Studio UI: `static/ext/40-publish.js` (Publish sheet, Calendar view, Publishing
  connections panel). `window.AdPilotPublish.open(ctx)` opens the sheet;
  `window.AdPilotPublish.publishAll({brand, variants})` is the results bar's one-click
  **Publish all** (R3: generate, then one click). It posts every variant to
  `POST /publish/all` with no mode or confirm step and shows a toast with the summary,
  **Undo** (`DELETE /publish/groups/{id}`) and **View calendar**. Pressed from the keyboard,
  focus moves to the toast (one Tab to Undo; Esc closes it and returns focus); the toast
  stays while focus or the pointer is on it. With no usable
  account it opens Settings at the connections panel instead. **More options** next to
  it opens the full sheet.
- `POST /publish/all` (R3, one click) takes the generated variants
  (`{platform, caption, media, link, format}`) and schedules each one to every usable
  destination of its own network (`meta` -> Facebook Page + Instagram, `facebook` ->
  Page, `google` -> Google Business; other platforms by name). Variants whose network
  is not connected are returned in `summary.skipped`; nothing usable at all is 409
  `no_destination_connected` (the studio then opens the connect flow), nothing valid
  is 422 `nothing_to_publish`. The batch shares one `group_id`; approvals hold it like
  `POST /publish`; the quota is reserved for the whole batch and a plan with less room
  schedules what it covers (`summary.limited_by_quota`). `idempotency_key` makes a
  repeat return the same batch.
- `DELETE /publish/groups/{group_id}` is the batch Undo: it cancels every post of the
  batch not yet live (queued, held, failed; withdraws a held approval) and so releases
  their reserved publishes. A queued post is first claimed with the runner's own claim
  (`scheduler.take_for_cancel`), so a runner sending it at that moment keeps it rather
  than publishing a deleted post. A Facebook-scheduled post is cancelled only when
  Facebook deleted it. Posts live, being sent, or kept by the network are listed in
  `kept` (`[{id, status}]`), with any network message in `notes`.
- Smart default times (`publish/slots.py`): the first slot is at least 15 minutes ahead
  (time to Undo), rounded to the quarter hour. Every destination gets at most one post
  per `SPACING_S` (2 h) — including posts already scheduled on it — inside the posting
  window 09:00–21:00 in the brand's timezone: the audience's zone comes first, so it is
  the brand's saved zone (last chosen for it in the publish sheet) when it has one,
  else the request's `timezone` (the studio sends the browser's), else UTC. Publish all
  never saves the request's zone as the brand's. Destinations are staggered by 15 minutes so a batch does not land
  on every network in the same minute. Outside the window a post moves to the next
  window opening (DST-safe: times are computed in local wall-clock time).
- Best posting windows (`publish/best_times.py`, taken over from the Northpost free
  tools): per network, the weekdays and local hours a 2026 engagement study found
  strongest (Facebook Pages Tue–Thu 9–11, Instagram Tue–Thu 11–18, LinkedIn Tue–Thu
  9–11, TikTok Tue–Thu 16–20, YouTube Wed–Thu 15–18, X Tue–Wed 9–15, Pinterest and
  Snapchat evenings, Threads as Instagram, Reddit weekday mornings), on the audience's
  clock. `GET /publish/best-times?brand=&timezone=` returns, per usable destination,
  the window, its next opening and the first slot inside it; the sheet's **Best time**
  button uses the earliest slot among the picked destinations and lists each
  destination's window under the time. `POST /publish/all` with `timing: "best"`
  spaces the batch inside those windows (`slots.plan(..., windows=...)`; a destination
  without a study window keeps the general one). The figures are priors: an account's
  own four weeks of data override them (the same rule as `campaign_os/benchmarks.py`).
- Caption fit (`publish/specs.py`): `fold` is where the feed hides the rest behind
  "more" (Instagram 125, TikTok 100, LinkedIn 210, Facebook 477, YouTube 157,
  Pinterest 50), `hashtags_best` the recommended count (Instagram enforces five per
  post or Reel since December 2025: more is the warning `hashtags_many`; X two), and
  X is counted the way X charges it (`x_length`: links 23, emoji 2, most non-Latin
  scripts 2; the studio's `xLength` mirrors it). Captions pass through
  `untrusted.strip_invisible` before validation and sending, so zero-width marks,
  bidi controls, soft hyphens and the other invisible characters AI tools leave behind
  never reach a network; emoji and script joiners are kept.

**Other networks** (`publish/networks/`): `linkedin`, `tiktok`, `x`, `pinterest`,
`youtube`, `threads`, `google_business`, `reddit` and `snapchat` subclass
`_common.OAuth2Connector`.

- **Partner-gated networks.** A connector whose API the network must approve first sets
  `approval_env` / `approval_note` (`base.NetworkConnector`). Until that env flag is
  `1`, `availability()` is `approval_required`: `describe()` carries `availability` and
  `availability_note`, `GET /connect/{network}/start` answers 400 with the note, and
  `publish` returns `ok=False` (`code: approval_required`) without a network call
  (`publishers.publish_post` returns it before the token refresh, and the target
  routes answer 409 before any refresh or listing). The Settings panel shows the note
  instead of a Connect button; an existing connection keeps only Disconnect.
- **Reddit** (`networks/reddit.py`): OAuth with `duration=permanent` (HTTP Basic
  client auth, refresh token), scopes `identity submit read`, every call carries the
  `User-Agent` Reddit requires (`REDDIT_USER_AGENT`, via `Http(default_headers=...)`,
  never sent to the upload bucket). The connection posts to the user's profile
  (`u_<name>`); the post option `subreddit` picks a subreddit, whose
  `post_requirements` are checked first (a required flair without `flair_id` is a clear
  error). Image and video posts use Reddit's media upload lease (`/api/media/asset.json`
  then the S3 bucket) and answer without a post id; with no media a link post (else a
  text post) is made. Title = the headline (first paragraph, or option `title`, <= 300),
  body = the rest. NSFW and spoiler are always off. `429` uses `Retry-After` /
  `X-Ratelimit-Reset` (seconds), a `RATELIMIT` answer the wait it names.
  Env: `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`,
  `REDDIT_API_APPROVED`.
- **Snapchat** (`networks/snapchat.py`): Snap Public Profile API (allowlist only, so
  partner-gated: `SNAPCHAT_PUBLIC_PROFILE_APPROVED`). OAuth on accounts.snapchat.com,
  scope `snapchat-profile-api`, 1-hour tokens refreshed before use. Media is encrypted
  (AES-256-CBC, random key/IV per file), registered, uploaded in <= 32 MB parts and
  finalized; then a Story (`post`/`story`: image or MP4) or a Spotlight (`reel`: MP4,
  description <= 160, `locale`). `specs.resolve_format` maps a Snapchat `post` to
  `story`. Env: `SNAPCHAT_CLIENT_ID`, `SNAPCHAT_CLIENT_SECRET`,
  `SNAPCHAT_PUBLIC_PROFILE_APPROVED`, `SNAPCHAT_DEFAULT_LOCALE`.

- `_common.Http` is pinned to each network's API hosts.
- `NetworkError.kind` is one of auth, permission, rate, transient, permanent or
  pending.
- `describe()` adds UI metadata: `label`, `short` (badge text, e.g. `LI`), `glyph`,
  `brand_color` (every connector, from `base.ui_meta`), and for these networks
  `target_label`, `caption_max`, `formats`. `base.network_labels()` is served as
  `labels` by `GET /publish/specs`, and each destination carries `network_short` /
  `brand_color`; the studio's destination chips use them, never a hard-coded guess.
- `_media.load` reads own media only through a verified signed URL and fetches
  external media through netguard.
- `tokens.ensure_fresh` refreshes tokens near expiry, under a per-connection lock.
- `GET /networks`, `GET|POST /networks/{network}/target(s)` and
  `DELETE /networks/{network}/connections` (`routes_networks.py`) report status,
  choose the target and disconnect (owner only; `GET /networks` returns
  `can_manage`). `DELETE /networks/{network}/posts/{post_id}` (editor) takes a live
  post down where the network has a delete API and marks the record `removed`.
- A create call answered 2xx without an id is a success (`accepted_without_id`), never
  a retry. Reconnecting keeps the chosen target when the sign-in still lists it.
- A post record may carry `video`, `media`, `format` and `options`, validated by
  `publishers.clean_extra`. Own media is signed only for the post's own account.
- Results with `retry` are re-scheduled by `scheduler.process_due`, up to
  `MAX_ATTEMPTS`.
- Owner app setup and reviews: `deploy/cloudflare/README.md`.
- **Account insights and the scorecard** (`publish/insights.py`, `score/scorecard.py`,
  `GET /publish/scorecard`, `PUT /publish/scorecard/manual`): `insights.read(conn, aid)`
  never raises; per network it reads followers, the last 28 days of posts and
  interactions per post with the connection's own token (Meta Page, Instagram, YouTube,
  LinkedIn, Pinterest, Threads, X) and answers `available=False` with `reason`
  (`permission` + `missing_permission`, `plan`, `no_insights`, `no_token`, `error`)
  when it cannot. The route caches a reading an hour in the `insights` collection
  (`refresh=true` reads again), merges typed figures (`scorecard_manual`, per brand and
  connection; read figures win) and grades with `score_card`: engagement 55 / cadence
  30 / spread 15 against the published 2026 benchmarks in `BENCH` (source named per
  network), `based_on` says which parts counted, `lever` the next move.
- **Comment-to-DM flows** (`publish/comment_dm.py`, `/publish/dm-flows*`, `dm_flows`
  collection): a flow watches the comments of posts published through AdPilot on a
  Facebook Page or Instagram account (one post or every post of the last 14 days), for
  up to five folded keywords; a match gets one rotated public reply and one private
  reply (`POST /{target}/messages`, `recipient.comment_id`; a button template on
  Facebook, the link in the text on Instagram), each comment answered once (`seen`,
  capped). `run_due` runs from the `/publish/run-due` tick every 15 minutes per flow.
  `capabilities(conn)` derives can_read/can_reply/can_dm from the scopes recorded at
  connect time (`meta.NEED`); `platform_ready` is `meta.dm_scopes()` (the
  `META_DM_SCOPES=1` operator switch adds the messaging scopes to the Facebook login
  once Meta has granted them to the app). A permission error pauses the flow as
  `needs_permission` with the missing permission; a lost token as `needs_reconnect`.
  The studio view is `static/ext/48-engage.js` (view `engage`).

**Rules:**

- Connectors talk only to the network's fixed API hosts.
- Tokens never go into browser URLs or logs.
- A refused post is `PublishResult(ok=False, error=...)`.

### 9. Studio extensions — `adpilot/api/routes_static.py`, `studio.html`

**Serving:**

- `GET /static/{path}` serves files from `adpilot/api/static/`.
  - Only explicitly mapped MIME types are served.
  - Traversal, dot-files and unknown types return 404.
  - Headers: an ETag, `nosniff` and the cache rule below.
- `GET /app/extensions.js` concatenates `adpilot/api/static/ext/*.js` in file-name
  order (rebuilt only when an ext file is added, removed or changed).
  - Each file runs in its own function scope, inside try/catch, so one broken
    extension cannot stop the others.
  - The studio loads it **after** the core script (`/app/studio.js`).
- An extension that injects a stylesheet sets `link.href = AP.cssHref('/static/x.css')`
  (falling back to the bare path when `cssHref` is missing), so it gets the versioned URL.

**The side panel and the shell events** (`studio.html`, "side panel"):

- `AdPilot.registerSidePanel({id, label, icon, order, render(host, {close, context})})`
  registers the one global panel at the right of every view (the Agent,
  `static/ext/49-agent.js`). `render` runs once, when the panel first opens; a second
  registration with another id is refused. `AdPilot.sidePanel` offers `open()`,
  `close()`, `toggle()`, `isOpen()` and `context()` →
  `{view, brand, selection: {kind, id}}`.
- Three layouts: from 1280px a docked column (`--panel-w`, 320–560px, dragged with the
  grip or the arrow keys, saved as localStorage `adpilot.panelW`) that pushes the top bar
  and the content; 901–1279px an overlay with a scrim (closes on Esc, an outside click,
  the close button; never remembered); ≤ 900px a full-height sheet over the tab bar.
  Open/closed is saved as `adpilot.panel` only when the window is wide, as the rail does.
  The toggle sits in the top bar (`#topPanel`, hidden until a panel registers); Alt+A
  toggles; Esc closes the panel only when no dialog, menu, hint or rail overlay is open
  and the panel has no popup of its own (an element marked `data-popup` inside
  `#sidePanelBody`, such as the Agent's `/` skill menu, takes that Esc) (z-index 35 docked / 45 overlay, under the modals at 50 and the editor at 80).
- Shell events (besides `brand:changed`, `adset:generated`, `creative:updated`,
  `locale:changed`, `theme:changed`, `calendar:goto`): `view:changed` `{view}` at the
  end of `switchView`, and `selection:changed` `{kind, id}` from the editor (open:
  `creative` + the creative document id; close: nulls) and from any extension through
  `AdPilot.emit('selection:changed', …)`, which also updates `sidePanel.context()`.
  Only ids travel: a panel never sends DOM text to the backend.

**Asset versioning and caching** (`adpilot/assets.py`, `routes_static.py`):

- Every CSS/JS file a page loads is referenced as `<path>?v=<hash>`, the first 16 hex
  digits of the SHA-256 of its bytes. The hash is computed once per process and
  recomputed only when the file's size or mtime changes. `csp.page_response` stamps
  `?v=` on every `href|src="/static/….css|js"` of every rendered page. `/app` also
  carries `#apAssets` (`application/json`, `{"/static/x.css": "<hash>"}`) for the
  stylesheets the extensions inject. `AdPilot.cssHref(path)` reads it.
- A request carrying the **current** `?v=` gets
  `Cache-Control: public, max-age=31536000, immutable`. Browsers and the edge keep it
  for a year and never revalidate. A deploy that changes a file changes its URL, so a
  browser can no longer combine a new page with an old stylesheet (the cause of the
  "mixed build" screenshots: `max-age=3600` on unversioned URLs).
- No `?v=`, or an old or unknown one, gets `no-cache` plus an ETag (304 when it
  matches). A stale page can therefore never pin an old file.
- Fonts (`.woff2`/`.woff`) get `public, max-age=31536000` and images get
  `public, max-age=2592000` (30 days). They get a new file name when they change.
- Nothing user-specific is ever immutable. Only files shipped with the app are
  versioned.
- Edge cache (`deploy/cloudflare/worker/index.ts`, `withEdgeCache`): the Worker keeps
  GET `/static/*` and `/app/{studio,extensions}.{js,css}` responses in
  `caches.default`. It does so only when the only query parameter is `v=<16 hex>` and
  the origin answered 200 `immutable` with no Set-Cookie. The key is the full URL,
  never cookies. It never caches `/app` HTML, the API, or an old `?v=`. The Cache API
  has no effect on `*.workers.dev` hostnames; it works once the Worker has a route or
  a custom domain.

**The studio page, served split** (`adpilot/api/studio_page.py`):

- `studio.html` stays the single source file. At serve time (once per process,
  rebuilt when the file changes), the big inline `<style>` becomes
  `/app/studio.css?v=` and the big inline `<script>` becomes `/app/studio.js?v=`. The
  script is a classic blocking script in the same place, so script order and
  semantics are unchanged.
- The pre-paint theme script stays inline with the response nonce (no flash). CSP
  stays strict: `script-src 'self' 'nonce-…'`.
- `<head>` gets preloads for studio.js, extensions.js and the four latin font files.
  They come after the stylesheets: a classic script waits for every stylesheet before
  it, so CSS must not queue behind a preload.
- `/app` went from about 570 KB to about 45 KB. `scripts/check_js.py` checks the
  served studio.js, the bundle and the served page's inline blocks.
- **Boot payload.** When the request has a valid session, `/app` embeds
  `<script type="application/json" id="apBoot">{"me": …, "brands": …}</script>`:
  exactly what `/auth/me` and `/brands` return to that user (agency members: their
  clients only). It is JSON-escaped (`<`, `>`, `&`, U+2028/9 as `\uXXXX`), so a
  brand name cannot end the block.
  - Such a response is `Cache-Control: no-store, private`. Every `/app` response has
    `Vary: Cookie`. Without a session there is no payload and the page is `no-cache`.
  - The studio reads the payload once (`bootTake`), then removes the element. It waits
    for `DOMContentLoaded`, so the extensions register their views first, then starts
    without the `/auth/me` and `/brands` round trips.
  - When the payload is missing or invalid, the studio fetches both as before.
- **Start-up calls.** On the dashboard, the selected brand's detail (`/brands/<slug>`)
  is requested together with the dashboard cards, not before them. The list entry
  shows until the detail arrives, then `dashBrandLoaded()` redraws.
  - `/publish/connections` for the checklist goes out with the cards (skipped once the
    checklist is dismissed or done).
  - The bell's three `/publish/posts?status=…` queries are one
    `GET /publish/attention` (`{awaiting_approval, failed (last 14 days),
    needs_reconnect}` counts).
  - Measure with `python scripts/perf_load.py --serve` (Chromium with 300 ms latency
    per request; cold and warm reload; request count, serial depth, time to "dashboard
    data rendered").
- To add an extension, drop a file such as `adpilot/api/static/ext/30-my-feature.js`.
  The sample is `ext/10-copy-caption.js`.
- Shipped extensions: `10-copy-caption.js`, `30-networks.js`, `30-video.js`,
  `40-agency.js`, `40-billing.js`, `40-intel.js`, `40-placements.js`, `40-publish.js`,
  `60-intelligence.js` (+ `.css`), `90-ops.js`, `95-help.js` (illustrated user guide:
  connect Facebook/Instagram; operator card for platform admins; pictures under
  `adpilot/api/static/help/`, generated by `scripts/build_help_art.py`; the pictures with
  text have a per-language copy in `static/help/<lang>/` (ro, el, fr, de), listed in
  `PIC_LOCALIZED` / `PIC_LANGS` and picked by `pic()` for the studio language, with the
  English file as fallback; the `fb-1-settings.png` screenshots are made by
  `scripts/help_shots.py` against a local server). The review page has its own
  `static/review/review.js` and `.css`.

**`window.AdPilot` (version 1, frozen):**

| Member | Contract |
| --- | --- |
| `api(path, {method, body, quiet})` | Same-origin JSON fetch with the session cookie. Resolves to parsed JSON. On error it throws `Error(message)` with `.status`, `.data`, `.code` and `.detail` (the server's English text), and shows a toast unless `quiet` (the message itself, never a generic sentence for its HTTP status). `message` is the translation of the error's machine code (`err.code.<code>` in the i18n table), else the English detail. |
| `esc(s)`, `safeUrl(u, kind)` | Escape for HTML / allow only http(s) and same-origin URLs. **Every value rendered into `innerHTML` goes through `esc()`.** |
| `t(key)` | Translated string for the current UI language. Falls back to English, then to the key. |
| `cssHref(path)` | The versioned URL of a stylesheet under `/static` (`path + '?v=<hash>'` from `#apAssets`; the bare path when unknown). Use it for every `<link href>` an extension injects. |
| `i18n.add(lang, dict)` | Add strings for `en`, `ro`, `el`, `fr` or `de`. Ship all five together. |
| `toast(msg, bad)` | Show a status toast. |
| `generating()` | True while the studio is still generating (a run or a single-card retry): an "all variants" action must wait, it would see only the finished ones. |
| `theme()` | The UI theme: `day` (Daylight, the default) or `dusk`. Listen for `theme:changed` to redraw anything painted with raw colours (canvas, charts). |
| `registerView({id, label, icon, order, render(el)})` | Adds a rail link and a `#view-ext-<id>` section. `render(el)` runs each time the view opens. `id` matches `[a-z][a-z0-9-]{0,31}`. `icon` is one of grid, calendar, chart, image, video, users, link, spark, help, brain, radar, globe, shield, card, remix, cartoon, plan, gear, dot. Dashboard, Create, Calendar (`calendar`), Brand kit and Billing (`billing`) are the top tabs; every other view is an icon in the rail, grouped by `order` (< 50 make, 50-79 grow, 80+ account). |
| `registerCardAction({id, label, order, onClick(variant, ctx)})` | Adds a button on each generated creative card. `ctx` is `{index, brand, card}`. |
| `registerSettingsPanel({id, title, order, render(el)})` | Adds a panel to Settings. `render(el)` runs each time Settings opens. |
| `on(event, fn)` → unsubscribe; `emit(event, detail)` | Events: `brand:changed` (brand object), `adset:generated` (the `/generate` response), `creative:updated` (saved document), `locale:changed` (the new UI language; the active extension view is also re-rendered), `theme:changed` (`dusk` or `day`), `calendar:goto` (`{date:'YYYY-MM-DD', scope:'all'|'brand'}`: the dashboard asks the calendar to open on that day before switching to `ext-calendar`; the publish extension validates the date and marks the day with `.focus` / `aria-current`). |
| `saveCreative(doc, expectedVersion)` | `PUT /creatives/{id}`, then emits `creative:updated`. |

**Rules for extensions:**

- Build DOM with `textContent`, or `esc()` every value.
- No inline event handlers and no `eval`; use `addEventListener`.
- Labels are i18n keys.
- Layouts must work at 390 px width.
- Follow the Machine design system: `--accent`, Archivo / Space Mono / Hanken
  Grotesk, and the 44 px grid.
- Colours come from the theme tokens, never raw values, so both themes stay readable
  (the full list is the comment above `:root` in `studio.html`): `--panel` card (glass),
  `--tile` sub-tile, `--field`/`--field-b` inputs and chips, `--wash` neutral fill,
  `--pop`/`--pop-solid` sheets and menus, `--ink`/`--muted` text, `--accent` fill under
  white text, `--accent2` accent as text, `--ok-ink`/`--bad`/`--warn-ink` status text on
  `--ok-soft`/`--bad-soft`/`--warn-soft`, `--solid`/`--on-solid` dark pills. Editors put
  their work area on `--work`/`--work2` (solid in both themes, no glass); creatives sit on
  `--stage` (opaque neutral grey, `--stage-grid` for the canvas grid). Secondary text that
  sits straight on the scene, with no panel behind it, uses `--on-scene` (+ `--scene-shadow`),
  not `--muted`; a danger button fills with `--bad-btn`.

### 10. Video — `adpilot/video/*`, `adpilot/providers/video_router.py`, `adpilot/api/routes_video.py`

**Flow.** `POST /video` directs the spot (`direct_video`: brief -> storyboard -> master
prompt -> QA), turns the storyboard into a `VideoDoc` (`video/build.py`: beats -> scenes
with on-screen text, voice-over, shot prompt; end card from `brief.end_card`; language),
reserves credits and enqueues the `video.render` job; it answers **202** with the spec
plus `{video_doc_id, job_id, render_id, status_url, credits_reserved, quality}`.
The job (`video/pipeline.py`) ticks: submit each needed shot to the provider chain ->
`jobs.Reschedule(10)` while providers render -> download through `video/fetch.py`
(`netguard.safe_get` on every hop: IP pinned against DNS rebinding, size cap, deadline, key only
to the provider's own host) -> store the
clip in the gallery -> assemble every output aspect with ffmpeg (`video/assemble.py`:
trims, transitions, text overlays, logo/wordmark, burned captions, end card, music
with voice-over ducking, TTS voice-over) -> store MP4 + poster -> commit. Captions come
from `video/captions.py`: five styles (box, highlight, oneword, slam, topline) drawn with
Pillow into one ffconcat overlay list, timed word by word from the voice engine's
character alignment (`tts.synth_timed`) or estimated from the text, and checked before
the final pass against the platform safe zone, a minimum size and contrast, and the
logo, headline, watermark and end card; a failing caption is moved or enlarged, never
dropped, and the job result carries the report (`captions{style, segments, moved, ...}`).

**Providers** (`video_router.py`, all HTTP through one `_http` seam, uploads through
`_http_bytes`): WaveSpeed.ai (`WAVESPEED_API_KEY`; one model per quality in
`ADPILOT_WAVESPEED_MODEL_<Q>`, defaults MiniMax H3 / Seedance 2.5 flash / Veo 3.1 fast;
submit `{model}/{text|image}-to-video`, poll `predictions/{id}/result`, start frames are
uploaded first and passed as the upload's https URL; also the talking-avatar engines for
presenter spots: the standard chain `ADPILOT_WAVESPEED_AVATAR_MODEL` → `_AVATAR_FALLBACK`
(defaults `heygen/avatar-6/turbo` → `bytedance/omni-human-2.0`; a refusing or failing
engine hands the speech to the next) and the premium tier `_AVATAR_PREMIUM` (default
`bytedance/seedance-2.5-flash/talking-avatar`, 130 credits): photo + mp3 uploaded,
`POST {model}`, same poll — `adpilot/video/presenter.py`, house only, billed per 15 s of
speech; and the casting portraits `ADPILOT_WAVESPEED_PORTRAIT_MODEL` (default
`google/nano-banana-3/text-to-image`, 2k, four takes per presenter, falls back to the
house image chain — `adpilot/video/casting.py`, one-time `cast/presenter` fee)), Google Veo
(Gemini API long-running operations; OFF unless a model id is set per quality in
`ADPILOT_VEO_MODEL_<Q>` — the Veo 3.1 preview ids were shut down in the Gemini API on
2026-10-22 and Google's replacement, `gemini-omni-1.2-flash`, uses the Interactions API,
which has no adapter yet),
Kling 3.0 and Seedance 2.0 on the fal.ai queue (`FAL_KEY`), Runway Gen-4.5
(`RUNWAYML_API_SECRET`). Text-to-video, or image-to-video when scene 1 has an owned
gallery image. WaveSpeed leads every house chain and is **house-only**: it has no
customer key name, so a BYO render can never reach it. The browser only sees opaque
engine ids `v1..v5`.

**Own keys (BYO).** `POST /account/keys` accepts four vendors only — `openai` / `google`
(pictures, ids `i1` / `i2`), `elevenlabs` (voice-over) and `fal` (video; Kling and
Seedance on the customer's fal.ai account) — and refuses anything else with
`byo_provider_not_allowed`. `GET /video/catalog` carries the comparison the New video
form shows once a fal key is stored: per quality the credits (and their EUR value) for
15 s on AdPilot's engines, the vendor list price for 15 s on the account's own key
(`byo_usd_per_15s`), where the render runs (`runs_on`), and the own-key units left
(`byo_remaining`). House USD costs never leave the server.
Image engines are `i1..i5` the same way: `GET /intel/router` gives tenants the routing
table with those ids only (`providers.router.describe_public`); provider names, key
status and prices are for platform admins.

**Billing.** Generated footage is reserved per started 15 s block of the seconds that
need generating, at the document's quality (`draft 25 / standard 55 / premium 130 /
4k 200`). Shots no provider could make fall back to a still/brand-colour scene and are
not billed; a render that fails releases everything. `motion` (labelled "motion
graphic": stills + text, no AI footage) costs 2 per 15 s, on creation only. BYO: when
the plan allows it and the account has its own key for a provider of that quality, the
render runs only on the account's keys and draws from the BYO cap; otherwise only on
house keys, with spend recorded against the account and platform ceilings. A BYO render
uses only the account's own TTS key (no house TTS fallback). A finished shot is billed
for at most the footage the provider delivered (a scene longer than the clip is a held
frame). `POST /video` answers 402 before LLM direction when the meter it would draw from
cannot pay one 15 s block. Exactly one of commit/release settles a render's reservation
(atomic `settled` counter on the render), so the job and the status reads that settle
dead renders (`GET /videos`, `GET /videos/{id}`) never refund twice. A provider whose
status polls fail 30 times in a row is abandoned for the next one.

**Editing.** `PUT /videos/{id}` saves an edit; server-owned clip fields are taken from
the stored document by scene id, the duration is recomputed and captions clipped.
`POST /videos/{id}/render` re-generates only scenes whose shot inputs changed (prompt,
start image, source, quality, aspect, engine) or that are marked `regenerate`; text,
captions, order, trims, music, voice and end card re-assemble for free.

| Route | Who | What |
| --- | --- | --- |
| `POST /video` | campaigns.manage, active account | Direct + queue a render (202) |
| `POST /videos/animate` | campaigns.manage, active account | Animate a creative: one 5–10 s image-to-video scene from a gallery image, as a normal VideoDoc + render (202); metered as video |
| `POST /videos/presenter` | campaigns.manage, active account | Presenter spot: an own photo (`image_id`) or a cast presenter (`presenter_id`, 409 `presenter_not_ready`) says a script through the house talking-avatar chain + house voice (202, `video.presenter` job); `tier` standard or premium (402 when the plan lacks it); metered as video of the tier's quality per 15 s of speech, never on an own key; 503 `presenter_unavailable` when off |
| `POST /presenters/cast` | editor, active account | Cast a synthetic presenter for a brand from a brief: four AI-marked portraits (202, `presenter.cast` job), one-time `cast/presenter` fee; 402 `not_in_plan` / `cast_limit` (per-brand number by plan), 503 `casting_unavailable` |
| `GET /presenters?brand=` · `PATCH /presenters/{id}` · `DELETE /presenters/{id}` | viewer · editor · editor | The brand's cast presenters (status, portraits, chosen face, limit per brand, fee) · rename or choose the face · forget (portraits stay for spots already made) |
| `POST /remix/static` | campaigns.manage, active account | Ad remix of an own picture from a prompt (+ up to 4 own reference pictures) on the house image-edit model (202, `remix.run` job); `image/remix` credits; 402 `not_in_plan`, 422 `compliance_blocked` (the Compliance shield refused the text; issues in the detail), 503 `remix_unavailable` |
| `POST /remix/clone` · `POST /remix/restyle` | campaigns.manage, active account | A new ad in the format of an uploaded reference video (prompt and/or script, 8–60 s, 720p/1080p, own product pictures) · the account's own clip (≤ 15 s) in a new look; both need `rights_confirmed: true` (422 `rights_required`) and pass the Compliance shield; `video/clone[_hd]` resp. `video/restyle[_hd]` credits per started 15 s block; results AI-marked (clone `trainedAlgorithmicMedia`, restyle `compositeSynthetic`) |
| `POST /cartoon/stills` | campaigns.manage, active account | One of the account's own pictures redrawn in a cartoon look (9 styles; optional note, format and one of the brand's mascots) on the house image-edit model with a second edit model as the failover (202, `cartoon.run` job); `image/cartoon` credits; the Free plan's stills are watermarked and capped (402 `cartoon_trial`); 422 `compliance_blocked`, 503 `cartoon_unavailable` |
| `GET /cartoon/runs?brand=` · `DELETE /cartoon/runs/{id}` | viewer · editor | The account's stills + the catalog (in the plan, available, credits, styles, the trial) + the brand's ready mascots · hide a still |
| `POST /mascots/cast` · `GET /mascots?brand=` · `PATCH /mascots/{id}` · `DELETE /mascots/{id}` | campaigns.manage · viewer · editor · editor | A brand mascot from a name + brief (or the brand's own drawing): a base picture (portrait model, else the house image chain) plus 4 poses on the house character model (202, `mascot.cast` job), `cast/mascot` credits once, a per-brand number set by the plan (402 `not_in_plan` / `cast_limit`); every sheet picture AI-marked `trainedAlgorithmicMedia` · list · rename / choose the reference picture · forget |
| `GET /remix/runs?brand=` · `DELETE /remix/runs/{id}` · `POST /media/upload-video` | viewer · editor · campaigns.manage | The account's remixes + the catalog (per mode: in the plan, available, credits, limits) · hide a run · store an MP4 (raw body ≤ 32 MB, `ftyp` sniffed, duration probed) for the owner account |
| `GET /videos`, `GET /videos/{id}` | viewer | List; document + latest render + re-render estimate |
| `PUT /videos/{id}?expected_version=` | editor | Save an edit (409 on a stale version) |
| `POST /videos/{id}/render` | campaigns.manage, active account | Re-render changed scenes (202; 409 while rendering) |
| `GET /videos/{id}/render` | viewer | Latest render status |
| `GET /video/catalog` | viewer | Qualities + credit prices, engines, music, voices |
| `GET/HEAD /video/file/{id}` | owner account | MP4 with Range (206/416), ETag, streaming |

Records: `video_renders/<renderId>` (doc snapshot, shot plan, reservation, result),
`video_meta/<docId>` (latest render pointer and outputs). Studio UI:
`static/ext/30-video.js` + `static/video-editor.css`.

### 11. Studio core — `adpilot/api/studio.html`, `adpilot/api/routes_studio.py`

**Flow.** Create → paste a URL → *Create campaign*: extract the brand, save it, map
the site in the background, then generate with `GET /studio/defaults` (objective
from the site's intent, connected platforms, site language, a variant count the
balance covers). The page calls `/generate` once per platform, two at a time, and
fills one slot per expected ad; *Stop* aborts outstanding calls and each failed or
stopped slot has its own retry (`n_variants=1`). *Publish all* is one click: it calls
`window.AdPilotPublish.publishAll(...)` (spaced schedule + Undo toast, section 8);
*More options* opens the publish sheet (`window.AdPilotPublish.open(...)`).

**Shell (AdPilot Glass).** Two themes on `<html data-theme="day|dusk">` (default `day`,
Daylight; a missing or invalid saved value falls back to it, a saved `dusk` is kept),
saved in `localStorage["adpilot.theme"]` and applied by an inline head script before the
first paint; Settings > Appearance and the account menu switch it (`setTheme`). The
`.nav` stays the single source of truth for views (`switchView`, `layoutNav`,
`registerView`); `renderShell()` runs after every `layoutNav()` and derives the top tab
bar (`#tabBar`, `PRIMARY_VIEWS`) and the rail groups (`.prim` / `.grp` classes) from it.
The top bar holds the brand pill (`#topBrand`, opens `#brandMenu`), *Add brand*, the
tabs, the credits pill (`#topCredits`, from `/account`), the bell (`#topBell`: posts
awaiting approval, failed in the last 14 days or needing a reconnect) and the avatar
(`#meBtn`), which opens the account menu (`#acctMenu`: theme, `#uiLang`, Settings, Help,
Report a problem, legal links, `#navAdmin`, Sign out). 901-1100 px: the tabs get their
own scrolling row and the rail becomes a horizontal strip.

*Expandable rail (desktop > 1100 px).* `#railTog` (a `<button>` at the top of the rail,
`aria-expanded`, `aria-controls="railNav"`, translated `rail.expand` / `rail.collapse`
label and title) sets `<html data-rail="open">`: the rail grows to `--rail-open` (248 px)
and every item shows its icon and label (wrapping, never truncated; the groups keep their
separators); the tooltip `#railTip` only runs while collapsed. From 1280 px the open panel
pushes the frame (`--cl` = `--fx` + 248 + 26 px), leaving views at least ~990 px, wider
than the narrowest collapsed desktop view (977 px at 1101 px); the choice is saved in
`localStorage["adpilot.rail"]` (`open` / `closed`, default closed) and the head script
re-applies it before the first paint. From 1101 to 1279 px there is no room to push: the
panel opens over the content with a scrim (`#railScrim`), only for the moment (not saved),
and closes on Esc, an outside click or any navigation (`switchView`). Tablet and phone
ignore it.

*Top tabs are navigation, not ARIA tabs (deliberate).* Each tab switches to a view with
its own deep link (`#dashboard`, `#ext-calendar`, ...), so `#tabBar` is a
`<nav aria-label="Sections">` of `<a href="#view">` links: the active one carries
`aria-current="page"`, Tab moves between them, and there is no `role="tablist"`/`tab`,
`aria-selected` or arrow-key roving (ARIA Authoring Practices: tabs are for panels on one
page, site sections are links). `tests/e2e/test_glass_a11y.py` keeps it that way.

*Tokens and fallbacks.* Every colour is a custom property defined twice, in
`:root,[data-theme="dusk"]` and `[data-theme="day"]` (the list is the comment above
`:root`). Glass degrades in the same pairs: `@supports not (backdrop-filter)` gives
near-opaque panels and `prefers-reduced-transparency` opaque ones, each written as
`:root:not([data-theme="day"])` + `[data-theme="day"]` setting the same variables (so a
Dusk value never leaks into Daylight); `prefers-reduced-motion` stops animation.
Form fields are hardened against an unstyled or stale extension sheet: the shared `.inp`
/ `.pick` fill, ink and select chevron are restated at `html[data-theme]` specificity
(image, `no-repeat` and position in one rule per theme), and every native text field,
select and textarea gets `--field` / `--ink` / `--field-b` at zero specificity
(`:where`), range sliders a themed track and thumb; `color-scheme` (dark = Dusk, light =
Daylight) on `<html>` themes the native popups and pickers.

*One frame.* `--frame` (1240 px) and `--fx` (its inset from the window edge) place the top
bar, the floating rail (at `left:var(--fx)`) and every `.content` view (padding
`var(--fx)` right, `--cl` = `--fx` + 84 px left, clearing the collapsed rail). Tablet sets
`--fx`/`--cl` to 18 px on `:root`, phone overrides `.content` padding. Views and
extension roots do not cap their own width, so every page shares the same left and right
edges; reading columns (Settings `.settings-col`, Help `.hp`) narrow from the left edge.

*Extension views in the shell.* `AP.registerView` inserts a `.nav a[data-view="ext-<id>"]`
by `order`; `renderShell()` then shows it as a top tab if it is in `PRIMARY_VIEWS`
(dashboard, studio, ext-calendar, brandkit, ext-billing), otherwise as a round rail button
(label = tooltip `#railTip` + accessible name), grouped by order (breaks at 50 and 80).
Phones show the first tabs in the bottom bar and the rest in the More sheet.

**Dashboard (Glass stage 2).** `#view-dashboard` is a grid of cards rendered by
`loadDashboard()` from real data only: `/account`, `/billing/summary?invoices=false`
(the plan card skips the Stripe invoice call), `/history?limit=12`, `/publish/posts`
(a window from 14 days back to 92 days ahead; other months on demand) and `/approvals`.
Each card has its own skeleton and its own error state with *Try again*, so one failing
request never blanks the page. Cards: the greeting and summary line (posts still going out
this week, creatives waiting for a client; else the neutral subtitle), the onboarding
strip (`renderOnboarding`, pill steps, hidden when done), the brand card (palette
monogram, quick actions gated by role and by which extensions are present, *Scheduled N*
popover), Recent campaigns / Scheduled posts tiles (a campaign's posts are found by the
gallery ids they carry; the progress bar appears only when it has posts; the favourite
star is saved per user in `localStorage["adpilot.dash.stars:<user id>"]`, never keyed by the email; listed on the privacy / cookie pages), Plan & usage rows
(actions only for `tokens.add` / `members.manage`), a Monday-first publishing calendar
tinted by scheduler status (failed > needs approval > scheduled > published; a click
emits `calendar:goto` when the calendar supports it) and an Activity feed (posts live /
failed / waiting for a reconnect, grouped per publish batch, and approvals; pins in
`localStorage["adpilot.dash.pins:<user id>"]`). Pure helpers (`dashMonthGrid`,
`dashStatusOf`, `dashDayMap`, `dashCounts`, `dashActivity`, `dashPlanRows`,
`dashCampaignTile`) are covered by `tests/test_studio_dashboard.py`.

**Phones (<= 900px).** The rail becomes a bottom tab bar: `layoutNav()` keeps the first
`NAV_TABS` (4) views as tabs and moves the rest into the More sheet (`#moreNav`); the
More tab is highlighted while one of those views is open. Tab labels wrap to two lines
(never ellipsised) and every tab is at least 44 px. It re-runs on `registerView`,
`switchView`, a language change and a viewport change.

**Globals other extensions rely on** (keep them):

| Global | Meaning |
| --- | --- |
| `current` | The selected brand object. |
| `window.__variants` | Ready variants, in the same order as `#results .card` elements (pending / failed slots use `.slot`, never `.card`). |
| `pub()` | Publish the clicked card (overridden by the publish extension). |
| `#vidOut`, `#videoModal` | Video spec output and dialog. |
| `#authWrap.on` | Sign-in screen is showing. |

**Corrections.** The dashboard Plan tile shows the plan name (`planLabel`, Free
for free or trial). First-run step 3 checks `GET /publish/connections`, so any of
the 10 connectors counts. The old Facebook/Instagram panel in Settings is merged into
the *Publishing connections* extension panel: a collapsed *Advanced* form there
pastes a Page / Instagram token (`POST /connections/meta|instagram`). The
`/connections/facebook/*` OAuth routes and the `?fb=` return toast are unchanged.
The account menu and the More sheet link to Terms, Privacy and the Legal notice in the
current language (`legalHref`).

**Studio routes** (`routes_studio.py`, all account-scoped):

| Route | Role | Purpose |
| --- | --- | --- |
| `GET /studio/defaults?brand=` | viewer | One-click campaign defaults and estimated credits. |
| `GET /creatives/{id}/versions/{n}` | viewer | One saved version, for restore. |
| `POST /studio/background` | editor, active | A text-free AI background; metered as one standard image (BYO counts against the BYO allowance). |
| `POST /product-studio/shots` | editor, active | Product photo studio: up to 4 packshot / lifestyle scenes from one uploaded product photo (Product Lock), as a job (202); metered as images (edit mode = 2 per scene). Own-key runs use only the account's keys. |
| `GET /product-studio/runs` | viewer | Recent product-studio runs (engine as opaque id, fidelity verdicts, gallery URLs) + scene presets. |
| `PUT /studio/copy/{key}`, `GET /studio/copy?keys=` | editor / viewer | Edited ad copy and the edited picture for a generated creative, merged; re-checked by the compliance gate. |
| `GET /studio/fonts/{name}` | viewer | The renderer's Inter / Poppins files, so the editor preview matches the PNG export. |

**Editor.** Each placement (feed 1080×1350, square, story, landscape) is its own
CreativeDoc (`ed-<image_id>-<size>` unless the variant carries `creative_doc_id` /
`creatives`). The stage mirrors the renderer: background crop then cover-fit,
CTA radius `radius·min(w,h)`. Text is laid out with the renderer's metrics:
`edFit` runs the same algorithm as `render/text.py fit` (greedy wrap, auto-fit from
`font_size` down to `min_font_size`, `max_lines`, the layer's `line_height`, upper
case, the CTA's 42% / 16% padding, one CTA line) with canvas text metrics in the
renderer's own fonts, and shows the fitted size. A layer is outlined as overflowing
only when the export would cut it (truncated, or overflowing with auto-fit off); it is
measured again once the fonts have loaded. Save writes changed placements with `expected_version` (409 →
confirm overwrite), renders the first one and stores its URL with the copy edits.

**UI rules.** Delegated handlers only (`data-act`, `data-change`, `data-input`,
`data-enter`); dialogs go through `openDialog` / `closeDialog` (focus trap, Esc,
focus return); every string goes through `t()` / `tn()` and exists in all five
tables (`tests/test_studio_ui.py` enforces key and placeholder parity).

### 11b. The creative council — `adpilot/specialists.py`

Every LLM prompt in the product is composed by `specialists.council(*roles, language=, task=,
story=, platform=)`: the named specialists (brand strategist, marketing strategist, SEO + GEO,
social + virality, media budget, copy chief, market + competitor analyst, native linguist, art
director + photographer, film director, comedy writer + character designer, presenter coach,
creative review board), then the shared bar (nothing common, a story with a relief, specificity,
truth, native language, platform fit, the cliché ban), the linguist's note for the language, the
story rules for the medium, the platform's virality rules and finally the call's own task.
Composition is deterministic per arguments so the Anthropic prompt-cache breakpoint on the system
prompt is hit on repeat calls; the brand memory leads it (`MemoryRouter`) and the untrusted rule
closes it (`with_rule`). Call sites: `generate/copy.py`, `generate/director.py` (director +
critic, which now rewrites anything under 8/10), `generate/video_director.py`,
`expand/transcreate.py`, `planner.py`, `brand/extractor.py`, `brand/intelligence.py`,
`brand/structured.py`, `radar/angles.py`, `score/judge.py`. Non-LLM prompts share the same
standards: cartoon stills carry the studio's story direction and mascots the character-design
appeal rules (`video/cartoon.py`); presenter spots get the coach's delivery direction
(`specialists.presenter_direction`); captions default to the lit spoken word (`highlight`).
`tests/test_specialists.py` asserts that every prompt carries the council.

### 12. Intelligence — `adpilot/score`, `brand_memory.py`, `shield`, `radar`, `expand`

Routes live in `adpilot/api/routes_intelligence.py` (it includes `routes_score.py`).
The studio side is `static/ext/60-intelligence.js` plus `.css`.

- **Creative Score** (`score/engine.py`) gives a 0–100 score, a grade and a
  per-component breakdown. Components: hook, contrast, offer, safe_zone,
  attention (spectral-residual saliency), policy, text_density, legibility,
  brand_visibility, cta. A blocked claim caps the score at 20; a high-severity
  policy issue caps it at 59.
  - Fixes for a document are CreativeDoc patches (`score/fixes.py`,
    `{"op": "set"|"add"}`). Fixes for a card's copy are `{"copy": {...}}`.
  - `POST /score/creatives/{id}/fix` applies cached fixes only while the
    document version is unchanged.
- **Brand Memory** (`brand_memory.py`) is a versioned profile per brand.
  - `wrap_router()` adds it to the system prompt of every `/generate`, `/video`
    and `/autopilot/launch` call. On Anthropic that system block carries `cache_control`.
  - Approvals, rejections and performance feed `winning_patterns` and
    `avoid_patterns`.
  - Briefs (`br_<16 hex>`) carry radar counter-concepts and market variants into
    `/generate` through `brief_id`.
- **Shield**:
  - `shield/provenance.py` writes IPTC `DigitalSourceType` into XMP (PNG, JPEG,
    MP4). It also signs C2PA when `c2pa-python` and a certificate are configured.
  - **AI Act Art 50(2) marking points.** Every AI output is marked where it is
    stored. Raw backgrounds are marked `trainedAlgorithmicMedia`: from
    `POST /studio/background`, from `render/pipeline.store_background`, and for
    video clips in `video/pipeline._store_clip` (this includes the "Animate"
    clip of `POST /videos/animate`, which renders through the same pipeline).
    The presenter spot of `video/presenter._store_and_bill` is raw talking-avatar
    output and is stored `trainedAlgorithmicMedia` too (through `pipeline._mark`,
    so the MP4 gets the appended XMP `uuid` box). A composite that holds an AI part
    is marked `compositeSynthetic`: the rendered creative, the product-lock scene
    (`/intel/product-lock` and every picture of the product photo studio's
    `product.shots` job) and the assembled MP4 plus its poster. The MP4 and poster
    are marked only when the script, footage, a still or the voice-over was
    generated. A motion graphic built from the brand's own media with an offline
    script is not claimed as AI. Product-lock pictures are marked only when
    `LockResult.ai_generated` (an accepted edit or a generated scene), never for
    the brand-colour fallback, even when a paid attempt was rejected.
    `VideoDoc.script_ai` comes from `spec.source`.
  - **Provenance record.** `provenance.record()` / `variant_record()` /
    `media_record()` produce `{ai_generated, digitalSourceType,
    digitalSourceTypeUri, generator, created, content}` (plus `embedded:
    "IPTC XMP"` when the file carries the same marking; a variant adds `text` and
    `media` sub-records; a video adds `ai_elements` from script, footage, image,
    voice). The record is in `/generate` variants (`extra.provenance`), `/history`
    (derived from `source` / `image_source` for older campaigns), agency kit jobs
    and `list_creatives` / `get_job` over MCP, `/video` specs and
    video results (job result and `GET /videos/{id}` render, Animate included),
    each picture of a product-studio run (job result and `/product-studio/runs`;
    runs stored before the marking get a record without `embedded`), and
    presenter results, whose record lists `ai_elements: [footage, voice]` and
    `deep_fake: true`. The studio ZIP has `provenance.json` plus three extra
    `copy.csv` columns, and the GDPR export README carries the same AI note.
  - **Visible label (Art 50(4), opt-in).** `shield/ai_label.py`: per brand
    `ai_label` (default off) and `ai_label_text` (≤ 60 chars, default per
    language). When on, `routes_publish` appends it once to every queued or
    published caption. The brand-kit hint explains what Art 50(4) requires (deep
    fakes, and AI text on matters of public interest without human editorial
    review). Whether to add a visible label is left to the publisher. A presenter
    spot is a deep fake: the presenter form and the editor (presenter spots, or a
    render whose record has `deep_fake`) show the Art 50(4) note in the five
    languages, and the form shows whether the chosen brand has `ai_label` on.
  - `shield/flags.py` maps `PostPayload.ai_generated` to each network's AI flag.
    Connectors call `flags.apply(payload, network)`.
  - `shield/rules.py` holds the regulated-claims packs per EU market and injects
    disclaimers.
- **Radar** (`radar/`):
  - Reads competitor ads from the Meta Ad Library `ads_archive`, sending the token
    as a header. Meta's `ad_snapshot_url` embeds that token, so it is never
    stored: ads keep the public `facebook.com/ads/library/?id=` link instead. It
    reads competitor sites with `extract_brand` behind `netguard`.
  - Ads are clustered by angle, hook and offer (LLM, with a heuristic fallback)
    into a gap matrix.
  - "Beat this ad" saves a counter-concept brief.
- **Expand** (`expand/`): EU27 + GB/CH/NO/IS locales, money formatting,
  Western/Orthodox moveable holidays and transcreation.
  - A price keeps its own currency (`price_currency`, default EUR) in the market's
    number format. Nothing is converted; a market with another currency gets an
    `expand.price_currency` issue.
  - Each market yields a brief for `/generate` with `language` and `market`.
- **Metering:**
  - LLM work reserves `copy` units through entitlements: 1 per score, scan or
    beat, and 1 per market.
  - It runs on the account's BYO keys when the plan is BYO.
  - It is rate limited per account (`ADPILOT_RATE_*_PER_MIN`).
- **Records collections:** `brand_memory`, `brand_memory_versions`,
  `brand_memory_seq`, `brand_feedback`, `briefs`, `creative_scores`, `radar_scans`.

---

### 13. Agency features — `adpilot/{team,clients,approvals,whitelabel,apikeys}.py`, `adpilot/ads/`

All agency routes are mounted through one entry in `routers.ROUTERS`
(`routes_agency.router`, which includes `routes_clients`, `routes_approvals`,
`routes_ads` and `routes_api`). The studio UI is `static/ext/40-agency.js`.

**Team permissions** (`team.py`). A member can grant only permissions it holds;
`members.manage` is owner-only; nobody edits their own grants. Every member change is
written to the `audit_log` collection (`GET /agency/audit`, owner). New permissions:
`keys.manage` (BYO keys, API keys), `ads.spend` (paid launches), `clients.manage`.

**Client workspaces** (`clients.py`, Agency plans). Records `clients/<c_id>` group
brands; `client_access/<user id>` restricts a member to some clients. The auth guard
then 404s any other brand named in the path (`/brands|memory|radar|expand/{slug}`), the
`?brand=` query or a JSON body's `brand` (bodies up to 1 MB), and `/brands`, `/history`,
`/publish/posts` are filtered. The middleware is only the first layer (it skips bodies
without a Content-Length, e.g. chunked): every route that takes a brand in its body
checks it itself with `deps.check_brand_access` (or `brand_or_404(slug, aid, user)` /
the routers' `_brand(slug, ..., user)` helpers), and
`tests/test_security_cross_tenant.py::BODY_BRAND_ROUTES` sweeps them with chunked bodies;
a new route whose body model has a `brand` field fails that test until it is added. A restricted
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
`POST /publish` and `POST /publish/all` posts (one per destination) as
`awaiting_approval` under one approval request (`approvals.hold_posts`); the scheduler
never picks them up. They are created held (`scheduler.enqueue(held=True)`, one
write), never queued first, so a cron run can't hand one to Facebook's scheduler
before the request exists; if the request can't be opened the new posts are
cancelled. An idempotent repeat keeps its first request. Approval releases
them to `scheduled`/`pending`; cancelling sets them `canceled`.

**White-label** (`whitelabel.py`). `whitelabel/brand` (name, logo, colours, hide
"Powered by") is shown on review pages. Custom review domains: platform record
`custom_hosts/<host>` maps a hostname to its account; links from another account are
refused on that host. With `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ZONE_ID` the hostname is
created as a Cloudflare for SaaS custom hostname (HTTP DV); otherwise it is "manual".
A hostname is served (bound to its agency) only once verified: Cloudflare reports it
`active`, or, for a manual one, a platform admin calls
`POST /admin/api/domains/{hostname}/verify` after setting it up in the dashboard.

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
`/api/v1` (brands, campaign-kits → job, jobs, creatives, approvals, posts). A queued
campaign-kit job carries its key id and re-checks the key when it starts
(`apikeys.inactive_reason`); a key revoked, expired or narrowed since then fails the job
with that reason before any credits are reserved. The MCP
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

### 14. The Agent — `adpilot/agent/`, `api/routes_agent.py`, `static/ext/49-agent.js`

The studio's global side panel (§9 "The side panel and the shell events"): a conversation
with the specialist council about the brand, the view and the selected object, answered
with typed cards. Design: `docs/superpowers/specs/2026-12-22-agent-panel-design.md`.

- **Routes** (`routes_agent.py`, tenant-scoped through `brand_or_404`, deny-by-default
  router): `POST /agent/messages` (editor) with `MessageIn` {brand, message ≤ 4000,
  tier standard|maxim, skill?, chat_id? `^chat[a-f0-9]{24}$`, context}; `GET
  /agent/chats?brand=`, `GET|DELETE /agent/chats/{cid}` (viewer | editor); `GET
  /agent/suggestions?brand=&view=` (deterministic, free, filtered by plan); `GET
  /agent/usage` (the meter, the tiers and the skills of the plan). Error codes
  `agent_disabled` (404, "agent" missing from `ADPILOT_INTELLIGENCE_TOOLS`, whose
  default now lists it; `features.tool_on`), `agent_no_answer`, `agent_tier_not_in_plan`,
  `agent_skill_not_in_plan` (402), all in the studio's five string tables. Rate limit
  `ADPILOT_RATE_AGENT_PER_MIN` (20).
- **Context** (`agent/context.py`): the browser sends ids only (`Context`: view, brand,
  selection kind + id, ≤ 5 mentions); the backend reads the selected creative document
  (only when its brand matches), the brand memory block, the last radar scan and the
  cached scorecard, strips markup, fences each block and fits them into a token cap.
- **Engine** (`agent/engine.py`): skill catalogue `agent/skills.py` (closed; roles from
  `specialists.ROLES`, `min_plan`, `phase`, per-view `SUGGESTIONS`); one routing call
  (fast model, `IntentPick`) when no skill is given, then one answer call with the
  council system prompt + `CARD_RULES` and a JSON schema of `Answer` (1–6 cards of
  `agent/cards.py`: text, list, draft{copy_key}, error{code, fix_view}). Prose or an
  invalid card → refund + `ErrorCard(agent_no_answer)`; a router failure the same, never
  charged. Caps `agent/costs.py`: Standard 1500/2000/400 tokens (prefix/dynamic/out),
  Maxim 2000/3000/900; `model_for(tier, router)` keeps Standard on the router's first
  configured model and Maxim on `ADPILOT_AGENT_MAXIM_MODEL`.
- **History** (`agent/history.py`, collection `agent_chats`): per brand and account,
  last 40 turns, summarised after 10 with a fast call (≤ 300 tokens); `window()` builds
  the prompt from the summary plus the newest turns that fit.
- **Metering** (`entitlements.take_exchange / refund_exchange`, snapshot `agent`
  block, summary meter `meters.agent`): Standard 5 exchanges per credit (the first of a
  block charges), Maxim 1 per exchange; house allowance per plan
  `PLAN_FEATURES[plan]["agent_credits"]` (3 / 3 / 9 / 27 / 81, owner unlimited) used
  before the plan's credits and never carried over; `agent_maxim` from Business. BYO
  text keys: counted, not charged. Surfaces: compare table row (`cmp_agent`,
  `cmp_maxim`), Stripe product description, Billing usage meter and plan-card line,
  help article `agent`, docs section `agent`, all in five languages.
- **Actions** (`agent/actions.py`, `POST /agent/actions`, phase 3): phase-3 skills may add
  `ActionCard{title, action, args, estimate_credits}` (`remix_static`, `score_variant`,
  `team_intent`, `plan_preview`); `prepare()` keeps only the skill's actions, fills the
  source picture from the selected creative, recomputes the estimate from
  `credits_for` and turns an unsourced proposal into `agent_needs_selection`. `run()`
  calls the existing route functions with the same dependencies (`require_perm`,
  `require_active_account`, `brand_or_404`, media ownership, Compliance shield, credit
  reservation); `plan_preview` goes through `routes_workspace.plan(issue=False)`, so
  nothing is published from the panel. Tests: `tests/test_agent_actions.py`.
- **Context** (`agent/context.py`): every message carries, fenced as data, a KNOWN/UNKNOWN
  line (site read, languages, brand map, radar, memory, connected accounts; a missing piece is
  named with the view that gathers it), the SITE FACTS (`structured.site_facts_text`), the
  PROFILE from the brand kit, the memory, the selection, the radar and the scorecard, within
  the budget in that order. `CARD_RULES` forbid asking for held data or a scan of a site
  already read; `actions.prepare` drops model-written error cards. `Reply.diag` carries the
  failure reason of an unanswered exchange; the route keeps it for the platform admin only.
- **Daily card** (`agent/daily.py`, `GET|POST /agent/daily`, phase 4): the Dashboard's
  "Today the Agent would…" band. `signals()` reads cached data only (first-run guide,
  radar age, next seven calendar days, scorecard, credit balance) into at most three
  steps, each mapped to a view and a panel skill; `today()` builds the day's record once
  per brand (store collection `agent_daily`) and, on plans with `agent_daily` (Business
  and up), asks the council for a two-sentence note on the fast model within
  `costs.DAILY_CAPS` (a house cost bounded in `tests/test_margins.py`). Done ticks, the
  dismissal and the refresh count (three a day, 429 `agent_daily_limit`) live in that
  record. A read re-reads the free signals, so a step whose cause is gone leaves at
  once. Tests: `tests/test_agent_daily.py`.
- **Wire schema** (`agent/wire.py`): the providers' structured output accepts a subset
  of JSON Schema (no `oneOf`/`discriminator`, no string or numeric constraints, objects
  closed with `additionalProperties: false`). `engine.ask` sends `wire_schema()` of the
  pydantic schema (free dicts as key/value pairs) and validates the reply, after
  `unpair()`, against the original model. Tests: `tests/test_agent_wire.py`.
- **Panel** (`49-agent.js` + `.css`): context chips (removable), conversation select
  with new/delete, the thread of cards (draft → Copy; error → "Open <view>" through
  `location.hash`), suggestions while a chat is empty, `/` skill menu and `@` mention
  menu (products from the brand memory, the selection; marked `data-popup` so the
  shell leaves Esc to them), Standard/Maxim chips when the plan has Maxim, the block
  counter and the house credits left. Every string and hint ×5; the DOM is built with
  `textContent` only. Browser tests: `tests/e2e/test_agent_panel.py`.

## Operational notes

**Environment:**

| Variable | Purpose |
| --- | --- |
| `ADPILOT_BACKEND_KEY` | Convex ↔ backend authentication |
| `ADPILOT_ENCRYPTION_KEY` | Encryption at rest |
| `ADPILOT_CRON_SECRET` | `/publish/run-due` (also expires unconfirmed withdrawal links and resends failed order confirmations) and `/jobs/run` |
| `ADPILOT_PUBLIC_ORIGIN` | Signed media URLs and OAuth redirect URIs |
| `META_APP_ID`, `META_APP_SECRET`, `META_LOGIN_CONFIG_ID` (optional) | Meta login, Graph app token, signed_request checks |
| `ADPILOT_FB_NATIVE_SCHEDULE` | `0` keeps Facebook posts in AdPilot's queue instead of Facebook's scheduler |
| `ADPILOT_MONTHLY_CAP` | Platform-wide house-key spend ceiling |
| `ADPILOT_ACCOUNT_SPEND_CAP_USD`, `ADPILOT_USD_PER_CREDIT_CEILING` | Per-account house-key spend cap |
| `ADPILOT_SERVE_LEGACY_MEDIA` | Whether unowned legacy media stays readable (default 1; off by itself once the migration reports 0 remaining) |
| `ADPILOT_JOBS_INPROCESS` | In-process job runner (dev; or a single always-on container) |
| `WAVESPEED_API_KEY`, `FAL_KEY`, `GEMINI_API_KEY`, `RUNWAYML_API_SECRET` | House video providers (WaveSpeed, Kling/Seedance, Veo, Runway) |
| `ELEVENLABS_API_KEY` (or `OPENAI_API_KEY`) | Voice-over TTS |
| `ADPILOT_WAVESPEED_MODEL_<Q>`, `ADPILOT_WAVESPEED_USD_<Q>`, `ADPILOT_WAVESPEED_AVATAR_MODEL`, `ADPILOT_WAVESPEED_AVATAR_USD`, `ADPILOT_VEO_MODEL_<Q>`, `ADPILOT_KLING_ENDPOINT_<Q>`, `ADPILOT_SEEDANCE_ENDPOINT_<Q>`, `ADPILOT_RUNWAY_MODEL` | Provider model / price overrides |
| `ADPILOT_MUSIC_DIR`, `ADPILOT_VIDEO_CACHE_MB` | Licensed music overrides; local cache for ranged video reads |
| `ADPILOT_RATELIMIT_BACKEND` | `store` (shared, default in production) or `memory` |
| `ADPILOT_TRUST_XFF` | `1` only behind your own proxy that appends the caller to `X-Forwarded-For` (its last entry is used). Default: `CF-Connecting-IP`, else the socket peer |
| `ADPILOT_REQUIRE_ADMIN_MFA`, `ADPILOT_REQUIRE_CONSENT` | 2FA for platform admins and terms consent; on by default in production |
| `ADPILOT_TERMS_VERSION`, `ADPILOT_PRIVACY_VERSION` | Consent versions in force |
| `RESEND_API_KEY` / `SMTP_*`, `ADPILOT_EMAIL_FROM` | Reset, invite, verification and billing email |
| `ADPILOT_LOG_FORMAT`, `ADPILOT_LOG_LEVEL`, `SENTRY_DSN` | Logs and error reporting |
| `ADPILOT_MEDIA_RETENTION_DAYS` | Media retention, enforced by the daily maintenance cron |

The full list with defaults is in `.env.example` ("Operations").

**Ops modules** (routes live in `adpilot/api/routes_ops.py`; studio UI in
`adpilot/api/static/ext/90-ops.js`):

- `observability.py`: a request-id middleware that sets `X-Request-ID`, JSON
  logs with secret redaction, per-process metrics flushed to the store, an
  optional Sentry hook and `fetch_error()` for sanitised site-read errors.
  `GET /ops/readyz` (cron secret) is the deploy gate; `GET /admin/api/ops/metrics`
  is the admin view.
- `ratelimit.py`: fixed-window counters in the store (atomic `counters`), so
  limits hold across container instances. It also adds progressive delays on
  failed logins. The Worker adds an edge limiter (`AUTH_LIMITER`) for the auth paths.
- `auth_lifecycle.py`, `mfa.py`, `consent.py`, `email.py`:
  - password reset, change and invites, using hashed single-use tokens delivered in
    the URL fragment;
  - "sign out everywhere", via the session version `sv` claim;
  - TOTP 2FA with recovery codes; the secret is sealed with the encryption key;
  - terms/privacy consent.
- `gdpr.py`: `POST /account/export` queues the export as a background job (`account.export`);
  the ZIP is written to the spool (and durable storage when small) and served by
  `GET /account/export/{id}` for 24 h (a zip of the account's records and media),
  `DELETE /account` (erasure; Convex side in `convex/gdpr.ts`) and media
  retention.
- `csp.py`: a per-response nonce CSP, enforced on every rendered page (studio, admin,
  landing, docs, help): no `'unsafe-inline'` in `script-src`, `script-src-attr 'none'`.
  Every other response gets `csp.DEFAULT` (same-origin external scripts only).
  `style-src` keeps `'unsafe-inline'` for inline style attributes.
- `netguard.guard_browser_context()`: every request the screenshot browser makes
  goes through the same SSRF rules as server-side fetches. Redirects are followed
  hop by hop, and websockets and service workers are blocked.

**Maintenance cron:** the Worker calls `POST /ops/maintenance/run` daily (03:17 UTC),
which runs media retention and flushes metrics.
| `ADPILOT_META_AD_LIBRARY_TOKEN` | Meta Ad Library API token for the competitor radar (sent as a header) |
| `ADPILOT_C2PA_CERT_FILE`, `ADPILOT_C2PA_KEY_FILE`, `ADPILOT_C2PA_ALG`, `ADPILOT_C2PA_TSA_URL` | Optional C2PA signing of generated media (needs `c2pa-python`) |
| `ADPILOT_RATE_SCORE_PER_MIN`, `ADPILOT_RATE_RADAR_PER_MIN`, `ADPILOT_RATE_EXPAND_PER_MIN`, `ADPILOT_RATE_MEMORY_PER_MIN` | Per-account rate limits for the intelligence routes (defaults 30 / 4 / 6 / 60) |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ZONE_ID` | Custom review domains via Cloudflare for SaaS (optional) |
| `WEB_CONCURRENCY` | uvicorn workers per container (Dockerfile: 2); billing writes take a store-level lock (`billing_locks`), so several processes are safe |
| Tuning (`ADPILOT_RATE_*_PER_MIN`, image routing, LLM deadlines, `ADPILOT_MONTHLY_CAP`, ...) | Optional; each one is documented in `.env.example` ("Advanced tuning") and forwarded by the Worker |

**After changing `convex/`,** run `npx convex deploy`. The `records` and `counters`
tables and `convex/records.ts` are required by the records layer.

**Tests:**

- `python -m pytest -q`
- `python scripts/check_js.py`, `python scripts/check_lock.py`,
  `bash tests/worker/run.sh`, `bash scripts/convex_typecheck.sh`, `tests/e2e`
  (Playwright at 390px). CI runs all of them.
- `bash tests/convex/run.sh` for the Convex functions against convex-test (needs npm; CI runs it too).
- Studio JS checks are in `tests/test_studio_extensions.py` (`node --check`),
  `tests/test_studio_ui.py` (i18n parity, no inline handlers, dialogs) and
  `tests/test_p0_xss.py`.

---

## Public site & EU compliance — `adpilot/public_site.py`, `adpilot/company.py`, `adpilot/vat_rates.py`

The shared pieces every public page and the price display build on. Requirements
(EU law in force on 2026-12-12) are summarised in the module docstrings; when a page
and these modules disagree, the modules and their tests decide.

**Company facts — `adpilot/company.py`.** The only place the operator's identity is
written: `NAME` (ADD Individual Solutions Ltd), the legal form per locale (private
company limited by shares, Cyprus), `REGISTRATION_NO` (HE 439793), `VAT_NO`
(CY10439793M), `EMAIL`, `DATA_HOSTING` (Convex, eu-west-1, Ireland).
`REGISTERED_OFFICE` is the owner-confirmed address ("Sunset Valley, 7081 Pyla,
Cyprus", 2026-12-12); `office_parts()` splits it for schema.org `PostalAddress`. Set
to `None`, `registered_office(lang)` returns the localized "to be published" and
nothing is invented. `legal_notice_lines(lang)` gives the `(label, value)` lines for the footer
and `/legal` (e-Commerce Directive Art. 5; Cyprus Cap. 113 s. 103(1A)).
`WITHDRAW_LABEL` / `CONFIRM_WITHDRAWAL_LABEL` hold the Art. 11a labels in the wording
of each language version of Directive (EU) 2023/2673 (EN "Withdraw from contract
here", DE "Vertrag widerrufen", FR "Renoncer au contrat ici", RO "Retrageți-vă din
contract aici", EL "Πατήστε εδώ για υπαναχώρηση"). `GET /plans` publishes
`contact_email` from here (the studio's Enterprise contact link).

**URL scheme.** One path per page; the language is a query parameter, so every
language has its own crawlable URL:

| Path | Page | Source |
| --- | --- | --- |
| `/` | landing, all five languages | `landing.py` (strings, facts) + `landing.html` (template) + `pricing_html` |
| `/docs`, `/help` | documentation, help center, all five languages | `docs_page/` + `docs.html`, `help_center/` + `help.html` |
| `/legal`, `/terms`, `/privacy`, `/cookies`, `/accessibility` | legal notice, terms, privacy policy, cookie list, accessibility statement | `legal_pages/` (all five languages) |
| `/withdraw`, `/withdraw/verify` | withdrawal function (CRD Art. 11a) | `routes_public.py` + `withdrawal.py`, forms in `legal_forms.py` |
| `/report` | notice of illegal content (DSA Art. 16) | `routes_public.py` + `dsa_notices.py`, form in `legal_forms.py` |

**Legal pages (`adpilot/legal_pages/`).** The wording is one module per language
(`en.py` … `de.py`) with the same pages, section ids and placeholders (a test keeps
them in step). `render(path, lang, country=)` fills every fact from the code: company
facts (`company.py`; the registered office shows "to be published" until
`REGISTERED_OFFICE` is set), plans, allowances, packs and credit weights
(`entitlements.py`) with VAT-inclusive prices for the visitor's country
(`vat_rates.visitor_country`), the trial and overage switch, the withdrawal
instructions and model form (`legal_texts.py`), the processor list (`PROCESSORS`, each
checked against the code), and the cookie / web-storage list (`storage()`, checked
against the front-end's `localStorage` / `sessionStorage` keys). Every page shows a
visible "draft, pending legal review" note until counsel has reviewed it.

**Docs and help center (`adpilot/docs_page/`, `adpilot/help_center/`).** Both are in
EN/RO/EL/FR/DE with the same layout as the legal pages: the wording is one module per
language (`en.py` … `de.py`, `en.py` the reference, same keys and list lengths; on
`/docs` a key missing in a language falls back to English), and the page structure plus everything
that is code (routes, scopes, MCP tool names, permission and status keys, env variables,
the curl example) is defined once in `__init__.py`. Facts come from `kb.facts()`, studio
button names are quoted by label key and shown from the studio's own string tables in
the page language (`help_center/labels.py`, regenerated by `scripts/sync_help_labels.py`).
`PAGES` lists all five languages for both paths, so each has its own `?lang=` URL,
hreflang alternates and sitemap entries. `docs_page.TRANSLATED` names the languages whose
coverage `tests/test_docs_i18n.py` enforces (all five), alongside identical facts, code
and tables across languages; `tests/test_kb_pages.py` checks the content against the code.

**Withdrawal and notices.** `/withdraw` works signed in (the owner picks the
contracts) or by email: a logged-out request is stored in `withdrawal_requests` and
answered with a signed, single-use link `/withdraw/verify?r=&s=` valid for 72 hours
(HMAC keyed from the auth secret; the page is `no-store`, `noindex` and
Referrer-Policy `same-origin`: never sent to another site, while `no-referrer` would make
browsers post the form with `Origin: null`, which the CSRF check refuses).
This is the one deliberate token-in-URL exception: it only confirms a request the
mailbox owner started. Statements go to `withdrawals` (with a per-contract claim
counter in `withdrawal_claims`), refunds are pro rata with Stripe idempotency keys: the
used share of a subscription period is the elapsed share or the share of the period's
included credits consumed at the statement, whichever is larger. A statement covers
only contracts concluded before it; a `processing` attempt older than 10 minutes is
resumable (refunds already made are found by their metadata). The operator is emailed
for every logged-out statement and again when its link expires unconfirmed (the
`/publish/run-due` tick runs `withdrawal.sweep_expired_requests`). DSA notices go to
`dsa_notices` with a reference `N-YYYYMMDD-XXXXXXXX`; the operator gets the notice, the
notifier a confirmation with only the reference, time and category (at most three per
address a day). The order confirmation carries the full terms as text; a send the
email provider refuses is queued in `order_mail_retry` and resent by the same tick.

**Landing page.** `adpilot/landing.py` renders `landing.html`: `{{key}}` tokens are
escaped strings from `landing.STRINGS` (EN/RO/EL/FR/DE, formatted with `facts()`, every
number read from code: plans, credit weights, video bounds, networks, markets, approval
link lifetimes, permissions, publish slots, hosting); `<!--L:name-->` blocks are the
meta/OG tags, JSON-LD (Organization, SoftwareApplication offers, FAQPage), the pricing
section, the network list (partner-gated networks labelled until approved), the FAQ and
the language links. Pricing (`payments/pricing_html.py`) shows VAT-inclusive prices for
`?country=` (EU-27) or the visitor's `X-Visitor-Country` (else CY), net with `?tax=excl`,
annual with `?billing=year` — a GET form that works without JavaScript;
`/static/landing-pricing.js` recomputes in place with the same arithmetic. Behaviour
(`/static/landing.js`): phone menu sheet and the dismissible cookie notice. Images are
WebP under `/static/landing/`; the OG image is `/static/landing/og.png`. Tests:
`tests/test_landing_page.py`, `tests/test_landing_pricing.py`, `tests/test_seo_routes.py`.

`/robots.txt` disallows the app surfaces; `/sitemap.xml` lists every non-stub page in
each language of `PAGES` with `xhtml:link` alternates (needs `ADPILOT_PUBLIC_ORIGIN`).

`?lang=en|ro|el|fr|de` selects the language; without it, the best `Accept-Language`
match, else English. An invalid value is ignored (never reflected).

**Serving a public page.** Call `public_site.respond(request, path, html)`:

* `<html lang>` is the language the body is written in. `PAGES[path]` lists the
  languages a page's body exists in; a language not listed gets the English body with
  a footer in the chosen language (`<footer lang="xx">`). Add a language to `PAGES`
  only once the page's content is translated.
* Head: a canonical link (the URL itself; a `?lang=xx` whose body is English is
  canonical to `?lang=en`), `hreflang` alternates for each language in `PAGES[path]`
  and `x-default` = the bare path, all absolute from `ADPILOT_PUBLIC_ORIGIN`
  (root-relative when unset; the Host header is never used), and
  `/static/public-site.css`.
* The shared footer replaces `<!--SITE_FOOTER-->`, or goes right before `</body>`:
  company block, product links, legal links (Terms, Privacy, Legal notice, Cookies,
  Accessibility, Report illegal content), the prominent withdrawal link, and a
  language switcher (links to the same page in each language). Links carry `?lang=`.
* Response: `csp.page_response` (per-response script nonce), `Content-Language`,
  `Vary: Accept-Language`, `Cache-Control: no-cache`.
* New page: add its path to `PAGES` (and `LEGAL_PATHS` / `TITLES` for a legal page),
  a route that calls `respond` or `stub_response`, a `register_public_path`, and the
  path to the reviewed list in `tests/test_route_authorization.py`,
  `tests/test_csp_pages.py` and `tests/test_public_site.py::PUBLIC_PAGES`.

Strings live in `public_site.T` / `TITLES` (EN/RO/EL/FR/DE; formal register in EL and
DE); every value is escaped. `tests/test_public_site.py` checks the footer on every
public page, hreflang/canonical, language negotiation, escaping and table
completeness.

**Prices and VAT.** Catalog prices are NET (ex VAT) in `entitlements.py` and in Stripe
(`tax_behavior=exclusive`); Stripe Tax computes the VAT actually charged, and a
business with a valid VAT ID in another Member State pays none (reverse charge).
Consumers must see VAT-inclusive totals (CRD Art. 6(1)(e), UCPD Art. 7(4)(c)):
`vat_rates.gross(net_cents, country)` returns the gross amount with the country's
standard rate (VAT rounded half-up to the cent). Every gross figure is labelled as
including that country's VAT, with the final amount confirmed at checkout; businesses
may switch to net prices. `vat_rates.STANDARD_RATES` holds the EU-27 standard rates
with their sources and check date in the module docstring (re-check every January and
July). Overage stays off at launch.

**Visitor country.** The Worker (`deploy/cloudflare/worker/index.ts`,
`toContainerRequest`) sets `X-Visitor-Country` from `request.cf.country`, overwriting
any client-sent value and removing the header when Cloudflare gives none.
`vat_rates.visitor_country(request)` accepts only an EU code and otherwise returns
`DEFAULT_COUNTRY` (`CY`). Use it for display only, never for access, tax or billing
decisions.

**Origin.** `ADPILOT_PUBLIC_ORIGIN` and `ADPILOT_ALLOWED_ORIGINS` are `vars` in
`deploy/cloudflare/wrangler.jsonc` (production `https://adpilot.daniel-dobos.workers.dev`,
staging `https://adpilot-staging.daniel-dobos.workers.dev`), so checkout, OAuth redirects
and canonical URLs work without dashboard variables. Delete a Secret with the same
name before deploying.

## Billing — `adpilot/payments/stripe_billing.py`, `adpilot/api/routes_billing.py`

AdPilot bills on ADD Individual Solutions Ltd's own Stripe account (direct charges,
not Connect). The catalog (plans, allowances, add-ons, EUR net prices) lives in
`adpilot/entitlements.py`; Stripe Tax adds VAT at checkout. The app never grants a plan or
credits on a client request: every grant comes from a verified webhook event.

| Route | Guard | Does |
| --- | --- | --- |
| `GET /plans` | public | Catalog: plans, credit weights, add-ons, currency, trial, and `overage` (`available`, unit prices, cap range). It also carries `vat` (`pricing_html.studio_vat`): the visitor's country from `X-Visitor-Country` (default CY), its rate and the landing-page texts in 5 languages. Each plan has `price_gross_eur`, `price_annual_month_gross_eur` and `price_annual_gross_eur`, and each add-on has `price_gross_eur`. The studio Billing view shows these VAT-inclusive prices by default; a business toggle switches to net. |
| `POST /billing/checkout` | `billing.plan` (packs: `tokens.add`) | Checkout Session for a plan (`plan`, `interval` month/year), a credit pack (`pack`) or an add-on (`addon`, `quantity`). A plan change on an existing subscription returns a Customer Portal confirm link instead. |
| `POST /billing/portal` | `billing.plan` | Customer Portal session URL. |
| `POST /billing/webhook` | public, `Stripe-Signature` | Verifies the signature over the raw body (`STRIPE_WEBHOOK_SECRET`, 300 s tolerance), processes each `event.id` once. |
| `GET /billing/summary` | viewer | Plan, status, period end, meters, invoices (Stripe-hosted links). The publishes meter adds `scheduled` (posts queued or held that go live this period, each holding a publish), `available` (what a new post going live this period can use), and `later` (`[{start, end, scheduled, allowance, available}]` per later period with posts in it) with their total `scheduled_later`; the studio shows "N more in later periods". |
| `POST /account/email/verify/start` / `confirm` | owner (`/account/*` middleware) | Email verification code (required before Free-plan generation in production when an email provider is configured). |
| `GET /billing/overage` | viewer | This account's overage state: `offered`, `eligible`, `enabled`, `cap_eur` (+ `cap_min_eur` / `cap_max_eur`), `prices_eur`, and this period's `usage` (`credits`, `publishes`, `cost_eur`, `reserved_eur`). `GET /billing/summary` includes the same object as `overage`. |
| `PUT /billing/overage` | `billing.plan` (owner/admin) | `{enabled, cap_eur}`. Turning it on needs a cap of 10–1000 EUR (400 `overage_cap_required` / `overage_cap_invalid`), a paid, non-internal plan (403 `overage_plan_ineligible`), prices configured (409 `overage_unavailable`) and a live plan subscription (409 `overage_needs_subscription`); it adds the metered price items to that subscription. Rate-limited per account. |
| `GET /admin/api/billing` | platform admin | MRR from stored Stripe subscriptions (metered items count 0). |

`/account/plan` and `/account/topup` return the same checkout URL (or 402 with
`checkout: true` when Stripe is not configured).

**Webhook events.** `checkout.session.completed`, `customer.subscription.created`
/ `updated` / `deleted` / `trial_will_end`, `invoice.paid` (starts the period via
`entitlements.start_period`), `invoice.payment_failed` (past due, 7-day grace, then
read-only), `charge.refunded` and `charge.dispute.created` (proportional claw-back of
pack credits; a dispute also sets an admin hold).

**Periods.** `invoice.paid` starts an allowance period once per (subscription,
period start); `allowancePeriodStart` in `billing/stripe` is written only there, so
the order Stripe delivers subscription and invoice events in doesn't matter. Annual
plans pay for twelve monthly allowances: the first window is one month and
`entitlements._roll_if_due` starts the next window on the first read after it ends,
until `paidThrough` (the paid term). A subscription that ends downgrades the account
to Free only if it is the current plan subscription, and then cancels the account's
recurring add-on subscriptions in Stripe. Opening a plan Checkout expires the
account's previous open plan Checkout. Billing-record updates are serialised per
account in-process (the deployment runs one container instance).

**Metered overage (BIL-04).** Off by default for every account; offered only when
`ADPILOT_OVERAGE_CREDIT_PRICE_EUR` and/or `ADPILOT_OVERAGE_PUBLISH_PRICE_EUR` are set
(EUR per unit, > 0 and ≤ 100; prices are never hard-coded) and Stripe is configured;
Free, credit-pack-only and internal plans cannot enable it. Settings live in the
account record `entitlements/overage` (`enabled`, `capE4`, who changed it); each
change writes an `overage_setting` ledger entry. Enabling adds one metered
subscription item per offered meter (idempotency key per subscription and meter;
an annual subscription is first migrated to `billing_mode=flexible` so monthly
metered prices can sit beside the yearly plan price). Usage is reported with Stripe
Billing Meters: the durable job `billing.overage_report` (`adpilot/jobs.py`, up to
10 attempts with backoff) sends one `v1.billing.meter_events.create` per overage
ledger entry, with `identifier = adpo_<sha256(account|entry)>` also used as the
idempotency key, so a retry never double-bills and a Stripe outage never blocks
generation or publishing. A publish's report waits 15 minutes so a failed post's
refund skips it; a refund after reporting queues `billing.overage_cancel`
(`meter_event_adjustments` cancel). Entries older than 34 days are not sent
(Stripe accepts 35). Known gaps: a report that could not even be queued is only
logged (no reconciliation sweep yet).

**Email verification.** Required before Free-plan generation when
`ADPILOT_REQUIRE_EMAIL_VERIFICATION=1`, and by default in production only when an
email provider (`RESEND_API_KEY` or `SMTP_HOST`) is configured.

**Records.** Account-scoped: `billing/stripe` (customer, subscription, status),
`stripe_subscriptions`, `stripe_payments`, `email_verification`. Platform-scoped:
`stripe_customers` (customer → account), `stripe_events` (processed ids),
`stripe_event_claims` counters (one worker per event).

**Environment.** `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, optional
`STRIPE_PRICE_<PLAN>_<MONTHLY|ANNUAL>`, `STRIPE_PRICE_PACK_<100|500|2000>`,
`STRIPE_PRICE_PUBLISHES_100`, `STRIPE_PRICE_EXTRA_BRAND`, `STRIPE_PRICE_EXTRA_SEAT`,
`STRIPE_PRICE_OVERAGE_CREDIT`, `STRIPE_PRICE_OVERAGE_PUBLISH` (otherwise resolved by
lookup key), `ADPILOT_OVERAGE_CREDIT_PRICE_EUR`, `ADPILOT_OVERAGE_PUBLISH_PRICE_EUR`
(unset = overage not offered), `STRIPE_PORTAL_CONFIGURATION`,
`STRIPE_TRIAL_DAYS`, `STRIPE_REQUIRE_TOS`; email via `RESEND_API_KEY` or `SMTP_*`
and `ADPILOT_EMAIL_FROM`. `scripts/stripe_bootstrap.py` creates the test-mode
catalog and prints these lines.
