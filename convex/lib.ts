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
//
// Enforcement is OPT-IN through a single, dedicated, operator-controlled switch.
// We deliberately do NOT key enforcement off NODE_ENV or a general ADPILOT_ENV
// marker: Convex injects NODE_ENV=production into every production deployment, so
// using it as a trigger silently fails EVERY call closed the moment you deploy —
// even when you have intentionally not set a key yet. That is a footgun, not a
// security control. Turning the store's auth on must be a deliberate choice, made
// by either (a) setting ADPILOT_BACKEND_KEY, or (b) setting
// ADPILOT_ENFORCE_BACKEND_KEY=1 to lock the door before any key is issued.
export function assertBackend(auth: string | undefined): void {
  const expected = process.env.ADPILOT_BACKEND_KEY;
  if (expected) {
    // A key is configured → enforce it. Every call must present the matching key.
    if (!auth || auth !== expected) {
      throw new Error("unauthorized: missing or bad backend key");
    }
    return;
  }
  // No key configured.
  if (process.env.ADPILOT_ENFORCE_BACKEND_KEY === "1") {
    // The operator explicitly demanded enforcement but set no key → fail closed
    // loudly so the misconfiguration is obvious, rather than running open.
    throw new Error("server misconfigured: ADPILOT_BACKEND_KEY is not set");
  }
  // No key, no explicit enforcement → allow (fail open). The store is readable to
  // anyone who knows the deployment URL until you set ADPILOT_BACKEND_KEY on BOTH
  // Convex and the backend. See CONVEX_SECURITY.md.
  return;
}

// Keep at most this many ad-set history rows per brand (prevents unbounded growth,
// since ad sets have no natural id to dedupe on).
export const ADSET_HISTORY_PER_BRAND = 50;
