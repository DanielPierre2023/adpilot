// Backend authentication for AdPilot's Convex functions.
//
// These functions are reachable over Convex's public HTTP API, so without a check
// anyone who learns the deployment URL could read the whole store (API keys, user
// password hashes, social tokens, the JWT secret). Every function now requires the
// backend key, verified against the ADPILOT_BACKEND_KEY Convex environment
// variable. The Python backend sends the same value as the `auth` arg.
//
// Rollout (see CONVEX_SECURITY.md): until ADPILOT_BACKEND_KEY is set, calls are
// allowed so a deploy never breaks — but the deployment is INSECURE until you set
// it (on the Convex side AND the backend). Once set, every call must present it.
export function assertBackend(auth: string | undefined): void {
  const expected = process.env.ADPILOT_BACKEND_KEY;
  if (!expected) {
    // No key configured. In production we FAIL CLOSED so the store is never
    // silently world-readable; in dev / the very first deploy we allow it so
    // nothing breaks before the key is set. Set ADPILOT_ENV=production (or
    // ADPILOT_ENFORCE_BACKEND_KEY=1) to force enforcement.
    const enforce =
      process.env.ADPILOT_ENFORCE_BACKEND_KEY === "1" ||
      process.env.ADPILOT_ENV === "production" ||
      process.env.NODE_ENV === "production";
    if (enforce) {
      throw new Error("server misconfigured: ADPILOT_BACKEND_KEY is not set");
    }
    return;
  }
  if (!auth || auth !== expected) {
    throw new Error("unauthorized: missing or bad backend key");
  }
}

// Keep at most this many ad-set history rows per brand (prevents unbounded growth,
// since ad sets have no natural id to dedupe on).
export const ADSET_HISTORY_PER_BRAND = 50;
