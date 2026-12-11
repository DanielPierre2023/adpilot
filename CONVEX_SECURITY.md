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

## Rollout (the store FAILS CLOSED)

`assertBackend` and the HTTP actions in `convex/http.ts` **refuse every call while
`ADPILOT_BACKEND_KEY` is unset on Convex** (`server misconfigured`, HTTP 503 on the
HTTP actions). Set the key on both sides as part of the deploy:

1. **Generate a key** (any long random string):
   ```
   openssl rand -hex 32
   ```
2. **Set it on Convex:**
   ```
   npx convex env set ADPILOT_BACKEND_KEY <the-key>
   ```
3. **Set the same value on the container** (Cloudflare Worker secret, passed into the
   container by `deploy/cloudflare/worker/index.ts`), and in `.env` for local runs:
   ```
   cd deploy/cloudflare && npx wrangler secret put ADPILOT_BACKEND_KEY
   ```
   Redeploy (`npx wrangler deploy`). `GET /readyz` reports `ready:false`
   (`status: misconfigured`, HTTP 503) until the backend has the key.
4. **Verify it's enforced** — from a machine that is NOT your backend:
   ```
   curl -s -X POST "$CONVEX_URL/api/query" \
     -H 'content-type: application/json' \
     -d '{"path":"settings:listSettings","args":{},"format":"json"}'
   ```
   This must return an error (`unauthorized` or `server misconfigured`), never data.

Keys are compared in constant time. Rotate the key the same way (set the new value on
Convex and the backend together).

## States

| State | Behaviour |
|-------|-----------|
| `ADPILOT_BACKEND_KEY` set | Enforced — every call must present the matching key. |
| No key | **Fail closed** — every call is refused (`server misconfigured`). |
| No key, `ADPILOT_ALLOW_OPEN_STORE=1` | Open store. Local development only; never set this on a deployment. |

Enforcement is not keyed off `NODE_ENV`: Convex injects `NODE_ENV=production` into every
deployment, so it carries no operator intent. The former `ADPILOT_ENFORCE_BACKEND_KEY`
switch is no longer needed (closed is the default) and is ignored.

## Why not Convex's own auth / an HTTP action?

Either would also work. A shared backend key verified in each function is the
smallest change that keeps the existing HTTP-API calling convention, needs no
browser-facing auth provider, and is enforced server-side in Convex. If you later
want a single locked endpoint, move the gateways behind a `httpAction` that checks
`Authorization: Bearer $ADPILOT_BACKEND_KEY` and dispatches to the same internal
functions — the internal layer is already in place for it.
