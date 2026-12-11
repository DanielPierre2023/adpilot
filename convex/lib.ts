// Backend authentication for AdPilot's Convex functions.
//
// These functions are reachable over Convex's public HTTP API, so every call must
// prove it comes from the AdPilot backend: it presents the shared backend key as the
// `auth` arg (functions) or the `x-adpilot-key` header (HTTP actions), verified here
// against the ADPILOT_BACKEND_KEY Convex environment variable.
//
// FAIL CLOSED. With no ADPILOT_BACKEND_KEY configured every call is rejected
// ("server misconfigured"). The only way to run without a key is the explicit
// developer opt-in ADPILOT_ALLOW_OPEN_STORE=1, which must never be set on a
// production deployment. (NODE_ENV is deliberately not consulted: Convex injects
// NODE_ENV=production everywhere, so it says nothing about operator intent.)
//
// Rollout: set the SAME random value on Convex (`npx convex env set
// ADPILOT_BACKEND_KEY <value>`) and on the container (`wrangler secret put
// ADPILOT_BACKEND_KEY`). See CONVEX_SECURITY.md and deploy/cloudflare/README.md.

/** Constant-time string comparison (no early exit on the first differing byte). */
export function constantTimeEqual(a: string, b: string): boolean {
  const ea = new TextEncoder().encode(a);
  const eb = new TextEncoder().encode(b);
  const n = Math.max(ea.length, eb.length);
  let diff = ea.length ^ eb.length;
  for (let i = 0; i < n; i++) {
    diff |= (ea[i] ?? 0) ^ (eb[i] ?? 0);
  }
  return diff === 0;
}

export type BackendAuthResult = "ok" | "unauthorized" | "misconfigured";

/** Classify a presented backend key without throwing (used by HTTP actions). */
export function checkBackendKey(auth: string | null | undefined): BackendAuthResult {
  const expected = process.env.ADPILOT_BACKEND_KEY;
  if (!expected) {
    // No key configured: closed unless a developer explicitly opted into an open store.
    return process.env.ADPILOT_ALLOW_OPEN_STORE === "1" ? "ok" : "misconfigured";
  }
  if (!auth || !constantTimeEqual(auth, expected)) return "unauthorized";
  return "ok";
}

export function assertBackend(auth: string | undefined): void {
  const r = checkBackendKey(auth);
  if (r === "misconfigured") {
    throw new Error("server misconfigured: ADPILOT_BACKEND_KEY is not set");
  }
  if (r === "unauthorized") {
    throw new Error("unauthorized: missing or bad backend key");
  }
}

// Keep at most this many ad-set history rows per brand (prevents unbounded growth,
// since ad sets have no natural id to dedupe on).
export const ADSET_HISTORY_PER_BRAND = 50;
