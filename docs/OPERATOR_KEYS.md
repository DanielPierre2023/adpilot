# Operator keys — where every key lives and how to set it (no terminal needed)

AdPilot reads **all** provider keys and app secrets from the environment of the running
container. That environment is built from the **Cloudflare Worker's secrets and
variables**, and the Convex store needs exactly one of them too. Nothing is pasted into
the admin console any more: `POST /settings` and `POST /connections/facebook/config`
answer `410 Gone`, the settings store is ignored for every name in
`adpilot/secrets.py::ENV_ONLY`, and `GET /settings` only reports *set / not set*.

The same guide, illustrated, is in the Studio under **Help** (visible to platform
admins as the "Operator guide" card).

## 1. Cloudflare — the one place for keys

1. Open <https://dash.cloudflare.com>, choose the account, then **Workers & Pages**.
2. Click the Worker **adpilot**.
3. Open **Settings** → **Variables and Secrets**.
4. Click **Add**. Set **Type** to **Secret** for every value you add here (the value is
   encrypted and can never be read back). Do **not** use **Text**: `wrangler.jsonc` has no
   `keep_vars`, so every GitHub deploy replaces the dashboard Text variables with the ones
   in the file. A Text variable you add in the dashboard silently disappears at the next
   deploy; a Secret survives. Plain configuration belongs in `wrangler.jsonc` → `vars`.
5. Enter the **Variable name** exactly as in the table below, paste the **Value**, click
   **Add**/**Save**.
6. **Press Deploy.** A running container keeps the environment it started with; the
   Worker allow-list (`deploy/cloudflare/worker/index.ts` → `CONTAINER_ENV_KEYS`) copies
   the new values into fresh container instances on the next deploy. Until you deploy,
   the app does not see the new key.
7. Verify: `GET /settings` (platform admin, in the browser at
   `https://<your host>/settings`) shows `"set": true` for the key, and `/health` is
   green after the deploy. Values are never shown anywhere.

A name that is not on the allow-list is never copied into the container; the test
`tests/test_worker_env_allowlist.py` keeps the list in step with every name the app reads.

### Keys and variables

| Name | Type | What it is for |
| --- | --- | --- |
| `ADPILOT_BACKEND_KEY` | Secret | Shared key between the backend and the Convex functions. **Set the same value in Convex (section 2).** Required — the store fails closed without it. |
| `ADPILOT_AUTH_SECRET` | Secret | Session signing key, 32+ random characters. Required in production. |
| `ADPILOT_ENCRYPTION_KEY` | Secret | At-rest encryption of stored tokens and BYO keys (base64 of 32 random bytes). |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | Secret | House copy/image engines; add the ones you have. `ADPILOT_LLM_CHAIN` (Text) sets the order. |
| `WAVESPEED_API_KEY` | Secret | House video renders (first in every quality chain), the house voice-over and the twin consent check's speech-to-text when no `ELEVENLABS_API_KEY` / `OPENAI_API_KEY` is set, and the six default presenters (`ADPILOT_HOUSE_CAST=0` switches them off; `POST /admin/api/presenters/house` recasts failed ones). Optional tuning: `ADPILOT_WAVESPEED_MODEL_*`, `ADPILOT_WAVESPEED_USD_*`, `ADPILOT_WAVESPEED_AVATAR_MODEL` / `_AVATAR_FALLBACK` / `_AVATAR_PREMIUM` (the presenter engines), `ADPILOT_WAVESPEED_AVATAR_USD`, `ADPILOT_WAVESPEED_PORTRAIT_MODEL` / `_PORTRAIT_USD` (presenter casting portraits), `ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL` / `_CLONE_MODEL` / `_RESTYLE_MODEL` + `_USD` (the ad-remix engines: picture remix, video clone, restyle), `ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_MODEL` / `_USD` (the second cartoon engine), `ADPILOT_WAVESPEED_MASCOT_MODEL` / `_USD` (mascot poses) (Text). |
| `FAL_KEY`, `RUNWAYML_API_SECRET`, `ELEVENLABS_API_KEY` | Secret | Other media providers (optional). |
| `META_APP_ID`, `META_APP_SECRET` | Secret | The platform's Meta app for one-click "Connect with Facebook" (section 3). Both as **Secret**: a dashboard *Text* variable is deleted by the next deploy (see the note under step 4). |
| `ADPILOT_META_AD_LIBRARY_TOKEN` | Secret | Meta Ad Library token for the competitor radar (section 4). Without it the radar silently skips the Ad Library scan; owners are never told to set it. |
| `ADPILOT_PUBLIC_ORIGIN` | Text | `https://adpilot.daniel-dobos.workers.dev` (or your custom domain). Drives the OAuth redirect URI, email links, Secure cookies. |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` | Secret | Billing (before public sign-ups). |
| `RESEND_API_KEY` | Secret | Outgoing email (password reset, invites, verification). |
| `ADPILOT_CRON_SECRET` | Secret | Protects the scheduler endpoints the Worker cron calls. |
| `CONVEX_URL`, `ADPILOT_STORE=convex` | Text | Which Convex deployment the backend talks to. |

## 2. Convex — only one value

1. Open <https://dashboard.convex.dev>, choose the project, then the **production**
   deployment.
2. Open **Settings** → **Environment Variables**.
3. Add `ADPILOT_BACKEND_KEY` with **exactly the same value** as the Cloudflare secret.
4. Save. Convex functions pick it up immediately; no deploy is needed for a variable.

Nothing else goes into Convex. All provider keys stay in Cloudflare.

## 3. Meta app — one-click Facebook / Instagram connect for your users

1. Go to <https://developers.facebook.com/apps> → **Create app** → type **Business**.
2. In the app, add the product **Facebook Login for Business**.
3. **Facebook Login for Business → Settings → Valid OAuth Redirect URIs**: add **both**
   `https://adpilot.daniel-dobos.workers.dev/connect/meta/callback` (the "Connect
   Facebook & Instagram" button in Publishing connections) and
   `https://adpilot.daniel-dobos.workers.dev/connections/facebook/callback` (the
   "Connect with Facebook" button in Social accounts). Replace the host with your
   `ADPILOT_PUBLIC_ORIGIN`. Missing one of them shows Meta's "URL blocked" dialog.
4. **App settings → Basic**: copy **App ID** and **App Secret** (click *Show*).
5. In Cloudflare add `META_APP_ID` and `META_APP_SECRET`, **both as Secret**, press **Deploy**.
6. Verify: Studio → **Settings → Social accounts** shows **Connect with Facebook** to every
   account owner, and `GET /connections/facebook/config` (platform admin) says
   `configured: true, source: env`.
7. Before customers outside your own Business can connect, request **App Review** for
   the permissions AdPilot asks for: `pages_show_list`, `pages_manage_posts`,
   `pages_read_engagement`, `business_management`, `instagram_basic`,
   `instagram_content_publish`. While the app is in *Development* mode only people with
   a role in the app (admins, developers, testers) can connect.

## 4. Meta Ad Library token — competitor radar

The Ad Library API needs a **user access token** from a Meta developer app, held by a
person whose identity Meta has confirmed. It is a platform-level token: one for the whole
platform, set once by you. Account owners never see or set it.

1. **Confirm your identity** at <https://www.facebook.com/ID> (government ID; Meta
   takes a few days). Then at <https://www.facebook.com/ads/library/api> accept the
   Ad Library API terms.
2. In <https://developers.facebook.com/apps> use the app from section 3 (or any app of
   yours).
3. Open <https://developers.facebook.com/tools/explorer>, choose that app, click
   **Generate Access Token**, log in. The default permissions are enough: the Ad Library
   endpoint (`/ads_archive`) needs only a valid user token of a confirmed identity.
4. The token from the explorer lives about an hour. Open
   <https://developers.facebook.com/tools/debug/accesstoken>, paste it, click
   **Extend Access Token** and copy the long-lived token (about 60 days).
5. In Cloudflare add `ADPILOT_META_AD_LIBRARY_TOKEN` (Secret) with that value, press
   **Deploy**.
6. Verify: Studio → **Intelligence → Competitor radar → Scan**: the result now carries
   Ad Library data; `POST /intel/radar/{brand}/scan` returns `ad_library: true`.
7. Put a reminder in your calendar: repeat steps 3–5 before the 60 days end. When the
   token expires the radar logs a warning server-side and returns `ad_library: false`;
   nothing is shown to tenants.

Note: outside political/issue ads, the public Ad Library API only returns ads that ran in
the EU/UK (`ad_reached_countries`); the radar asks for those.

## 5. Admin console sign-in

The admin console (`/admin`) requires a **two-factor** session in production
(`ADPILOT_REQUIRE_ADMIN_MFA`, default on). Enrol the platform admin in the Studio under
**Settings → Security → Two-factor** first; otherwise the console shows "Two-factor
sign-in required" with a link to that panel.

## 6. What changed and why

* Pasting keys into a web form writes them into the database. The database is backed
  up, replicated, and read by Convex functions; a secret in it has a wider blast radius
  than a Cloudflare secret, which is encrypted and write-only.
* One source of truth: the Cloudflare dashboard. Rotation = replace the secret, Deploy.
* The old store path is not just hidden: `get_secret()` refuses to read an `ENV_ONLY`
  name from the store, so a value an old build saved there cannot be revived by accident.
  `GET /settings` lists such leftovers under `legacy_stored` so you can delete them.
