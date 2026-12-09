# Convex backend-key migration (audit finding #4)

**Problem.** AdPilot's Convex functions (`settings`, `brands`, `ads`) were public
`query`/`mutation` functions with no authentication. Convex serves these over its
public HTTP API, so anyone who learned the `CONVEX_URL` could
`POST {CONVEX_URL}/api/query` with path `settings:listSettings` and read the entire
store — API keys, **user password hashes**, social tokens, the JWT signing secret.

**Fix (shipped).** The DB logic now lives in `internalQuery`/`internalMutation`
functions, which Convex does **not** expose on the public API. Each public gateway
(`settings:listSettings`, `brands:saveBrand`, …) authenticates with a shared
**backend key** and delegates to the internal function. The Python `ConvexStore`
sends that key as the `auth` arg on every call. Verified against the
`ADPILOT_BACKEND_KEY` Convex environment variable (`convex/lib.ts::assertBackend`).

The ad-set history is also bounded (`ADSET_HISTORY_PER_BRAND = 50`) to stop the
unbounded row growth that `saveAdset` caused.

## Zero-downtime rollout

`assertBackend` **allows calls while `ADPILOT_BACKEND_KEY` is unset**, so deploying
the new functions never breaks the running app. The deployment is **INSECURE until
you set the key on both sides.** Do this immediately after deploy:

1. **Generate a key** (any long random string):
   ```
   openssl rand -hex 32
   ```
2. **Set it on Convex:**
   ```
   npx convex env set ADPILOT_BACKEND_KEY <the-key>
   ```
3. **Set the same value on the backend** (Cloudflare Worker/container env, and
   `.env` for local): `ADPILOT_BACKEND_KEY=<the-key>`. Redeploy the backend.
4. **Verify it's enforced** — from a machine that is NOT your backend:
   ```
   curl -s -X POST "$CONVEX_URL/api/query" \
     -H 'content-type: application/json' \
     -d '{"path":"settings:listSettings","args":{},"format":"json"}'
   ```
   Before step 2–3 this returns your settings (bad). After, it returns
   `{"status":"error", ... "unauthorized: missing or bad backend key"}` (good).

Keep `ADPILOT_BACKEND_KEY` secret and rotate it the same way (set the new value on
Convex and the backend together).

## Why not Convex's own auth / an HTTP action?

Either would also work. A shared backend key verified in each function is the
smallest change that keeps the existing HTTP-API calling convention, needs no
browser-facing auth provider, and is enforced server-side in Convex. If you later
want a single locked endpoint, move the gateways behind a `httpAction` that checks
`Authorization: Bearer $ADPILOT_BACKEND_KEY` and dispatches to the same internal
functions — the internal layer is already in place for it.
