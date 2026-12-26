// Cloudflare Worker in front of the FastAPI container.
//
// * fetch     — forwards every request to the container so the full app is served at
//               the root (/ landing, /app studio, /auth/*, /generate, ...). Requests under
//               the legacy /api/adpilot/* prefix are stripped to the bare path.
// * scheduled — the cron trigger in wrangler.jsonc (every minute) POSTs the container's
//               scheduler endpoints with the X-Cron-Secret header.
// * edge cache — versioned static assets (/static/*, /app/{studio,extensions}.{js,css}
//               with a ?v=<content hash>) are kept in the Cloudflare Cache API once the
//               container has marked them immutable (see edgeCacheKey / withEdgeCache).
//
// Secrets: a Cloudflare Container does NOT inherit the Worker's env. Values set with
// `wrangler secret put NAME` (or [vars]) reach the container only when passed as the
// Container's envVars, which @cloudflare/containers hands to the container at start.
// containerEnv() builds that map from an explicit allow-list (never the whole env, so
// bindings and unrelated values are not copied). A running container keeps the env it
// started with: after rotating a secret, redeploy so new instances pick it up.
import { Container, getContainer } from "@cloudflare/containers";

/** Names copied from the Worker env into the container env when set. */
export const CONTAINER_ENV_KEYS: readonly string[] = [
  // platform security
  "ADPILOT_BACKEND_KEY", "ADPILOT_AUTH_SECRET", "ADPILOT_CRON_SECRET", "ADPILOT_SETUP_TOKEN",
  "ADPILOT_ENCRYPTION_KEY", "ADPILOT_ENCRYPTION_KEY_PREVIOUS", "ADPILOT_OPEN_SIGNUP", "ADPILOT_LIVE_CONFIRM",
  "ADPILOT_REQUIRE_EMAIL_VERIFICATION",
  // deployment / runtime configuration
  "ADPILOT_ENV", "ADPILOT_STAGE", "ADPILOT_PUBLIC_ORIGIN", "ADPILOT_ALLOWED_ORIGINS", "ADPILOT_STORE",
  "CONVEX_URL", "CONVEX_SITE_URL", "CONVEX_AUTH_TOKEN",
  "ADPILOT_LLM_CHAIN", "ADPILOT_LLM_PROVIDER", "ADPILOT_IMAGE_PROVIDER", "ADPILOT_VIDEO_PROVIDER",
  "ADPILOT_ANTHROPIC_MODEL", "ADPILOT_ANTHROPIC_FAST_MODEL", "ADPILOT_OPENAI_MODEL",
  "ADPILOT_GEMINI_MODEL", "ADPILOT_OPENROUTER_MODEL", "ADPILOT_OPENAI_IMAGE_MODEL",
  "ADPILOT_GEMINI_IMAGE_MODEL", "ADPILOT_MAX_AI_IMAGES", "META_GRAPH_VERSION",
  "ADPILOT_ANTHROPIC_EFFORT", "ADPILOT_ANTHROPIC_FALLBACKS", "ADPILOT_HOUSE_MODELS", "ADPILOT_HOUSE_CAST",
  "ADPILOT_RATE_GENERATE_PER_MIN", "ADPILOT_RATE_VIDEO_PER_MIN", "ADPILOT_RATE_LAUNCH_PER_MIN",
  "ADPILOT_PAST_DUE_GRACE_DAYS",
  // Stripe (direct account of ADD Individual Solutions Ltd)
  "STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET", "STRIPE_PORTAL_CONFIGURATION", "STRIPE_TRIAL_DAYS",
  "STRIPE_REQUIRE_TOS",
  "STRIPE_PRICE_CREATOR_MONTHLY", "STRIPE_PRICE_CREATOR_ANNUAL", "STRIPE_PRICE_BUSINESS_MONTHLY",
  "STRIPE_PRICE_BUSINESS_ANNUAL", "STRIPE_PRICE_AGENCY_MONTHLY", "STRIPE_PRICE_AGENCY_ANNUAL",
  "STRIPE_PRICE_AGENCY_PRO_MONTHLY", "STRIPE_PRICE_AGENCY_PRO_ANNUAL", "STRIPE_PRICE_PACK_100",
  "STRIPE_PRICE_PACK_500", "STRIPE_PRICE_PACK_2000", "STRIPE_PRICE_PUBLISHES_100",
  "STRIPE_PRICE_EXTRA_BRAND", "STRIPE_PRICE_EXTRA_SEAT",
  // opt-in metered overage (adpilot/billing_overage.py): unit prices + metered Price IDs
  "ADPILOT_OVERAGE_CREDIT_PRICE_EUR", "ADPILOT_OVERAGE_PUBLISH_PRICE_EUR",
  "STRIPE_PRICE_OVERAGE_CREDIT", "STRIPE_PRICE_OVERAGE_PUBLISH",
  // transactional email (verification codes, billing notices)
  "ADPILOT_EMAIL_FROM", "RESEND_API_KEY", "SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD",
  "SMTP_STARTTLS",
  // Meta app (Facebook Login for Pages / Instagram)
  "META_APP_ID", "META_APP_SECRET", "META_OAUTH_REDIRECT",
  // social-network apps for organic publishing (adpilot/publish/networks)
  "LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_API_VERSION",
  "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_PULL_FROM_URL", "TIKTOK_DEFAULT_PRIVACY",
  "X_CLIENT_ID", "X_CLIENT_SECRET", "PINTEREST_APP_ID", "PINTEREST_APP_SECRET",
  "GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET", "THREADS_APP_ID", "THREADS_APP_SECRET",
  "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT", "REDDIT_API_APPROVED",
  "SNAPCHAT_CLIENT_ID", "SNAPCHAT_CLIENT_SECRET", "SNAPCHAT_PUBLIC_PROFILE_APPROVED", "SNAPCHAT_DEFAULT_LOCALE",
  "ADPILOT_PUBLISH_MAX_VIDEO_MB",
  // house AI provider keys
  "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY",
  "REPLICATE_API_TOKEN", "FLUX_API_KEY", "BFL_API_KEY", "KLING_API_KEY", "SEEDANCE_API_KEY",
  "RUNWAY_API_KEY", "IDEOGRAM_API_KEY", "RECRAFT_API_KEY",
  "ADPILOT_OPENROUTER_REFERER", "ADPILOT_OPENROUTER_TITLE",
  // WaveSpeed: the house video engine (adpilot/providers/video/wavespeed.py) and the
  // presenter avatar; never a customer key. Model ids / USD prices are optional overrides.
  "WAVESPEED_API_KEY", "ADPILOT_WAVESPEED_MODEL_DRAFT", "ADPILOT_WAVESPEED_MODEL_STANDARD",
  "ADPILOT_WAVESPEED_MODEL_PREMIUM", "ADPILOT_WAVESPEED_MODEL_4K", "ADPILOT_WAVESPEED_USD_DRAFT",
  "ADPILOT_WAVESPEED_USD_STANDARD", "ADPILOT_WAVESPEED_USD_PREMIUM", "ADPILOT_WAVESPEED_USD_4K",
  "ADPILOT_BASIC_LIP_CORRECTION", // Optional local assembly pass. Unset by default.
  "ADPILOT_WAVESPEED_AVATAR_MODEL", "ADPILOT_WAVESPEED_AVATAR_USD", "ADPILOT_WAVESPEED_AVATAR_FALLBACK",
  "ADPILOT_WAVESPEED_AVATAR_PREMIUM", "ADPILOT_WAVESPEED_PORTRAIT_MODEL", "ADPILOT_WAVESPEED_PORTRAIT_USD",
  "ADPILOT_WAVESPEED_IMAGE_EDIT_MODEL", "ADPILOT_WAVESPEED_IMAGE_EDIT_USD", "ADPILOT_WAVESPEED_CLONE_MODEL",
  "ADPILOT_WAVESPEED_CLONE_USD", "ADPILOT_WAVESPEED_RESTYLE_MODEL", "ADPILOT_WAVESPEED_RESTYLE_USD",
  "ADPILOT_RATE_REMIX_PER_MIN", "ADPILOT_RATE_UPLOAD_VIDEO_PER_MIN",
  "ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_MODEL", "ADPILOT_WAVESPEED_IMAGE_EDIT_FALLBACK_USD",
  "ADPILOT_WAVESPEED_MASCOT_MODEL", "ADPILOT_WAVESPEED_MASCOT_USD", "ADPILOT_RATE_CARTOON_PER_MIN", "ADPILOT_RATE_TEAM_PER_MIN",
  "ADPILOT_RATE_CAST_PER_MIN", "ADPILOT_RATE_TWIN_PER_MIN",
  // video (adpilot/providers/video_router.py, adpilot/video/*)
  "FAL_KEY", "FAL_API_KEY", "RUNWAYML_API_SECRET", "ELEVENLABS_API_KEY", "ADPILOT_JOBS_INPROCESS",
  "ADPILOT_VEO_MODEL_DRAFT", "ADPILOT_VEO_MODEL_STANDARD", "ADPILOT_VEO_MODEL_PREMIUM", "ADPILOT_VEO_MODEL_4K",
  "ADPILOT_KLING_ENDPOINT_DRAFT", "ADPILOT_KLING_ENDPOINT_STANDARD", "ADPILOT_KLING_ENDPOINT_PREMIUM",
  "ADPILOT_KLING_ENDPOINT_4K", "ADPILOT_SEEDANCE_ENDPOINT_DRAFT", "ADPILOT_SEEDANCE_ENDPOINT_STANDARD",
  "ADPILOT_SEEDANCE_ENDPOINT_PREMIUM", "ADPILOT_RUNWAY_MODEL", "ADPILOT_ELEVENLABS_VOICE",
  "ADPILOT_ELEVENLABS_MODEL", "ADPILOT_OPENAI_TTS_MODEL", "ADPILOT_VIDEO_CACHE_MB",
  // ad-platform credentials
  "META_ACCESS_TOKEN", "META_AD_ACCOUNT_ID", "META_PAGE_ID", "META_INSTAGRAM_ID",
  "GOOGLE_ADS_DEVELOPER_TOKEN", "GOOGLE_ADS_CLIENT_ID", "GOOGLE_ADS_CLIENT_SECRET",
  "GOOGLE_ADS_REFRESH_TOKEN", "GOOGLE_ADS_CUSTOMER_ID",
  "TIKTOK_ACCESS_TOKEN", "TIKTOK_ADVERTISER_ID",
  "LINKEDIN_ACCESS_TOKEN", "LINKEDIN_AD_ACCOUNT_ID", "LINKEDIN_ORG_URN",
  // ops: logging, error reporting, auth lifecycle, GDPR retention, email
  "SENTRY_DSN", "SENTRY_ENVIRONMENT", "SENTRY_TRACES_SAMPLE_RATE", "ADPILOT_LOG_LEVEL", "ADPILOT_LOG_FORMAT",
  "ADPILOT_RATELIMIT_BACKEND", "ADPILOT_TRUST_XFF", "ADPILOT_REQUIRE_ADMIN_MFA", "ADPILOT_REQUIRE_CONSENT",
  "ADPILOT_TERMS_VERSION", "ADPILOT_PRIVACY_VERSION", "ADPILOT_MEDIA_RETENTION_DAYS",
  "ADPILOT_CHROMIUM_NO_SANDBOX", "ADPILOT_SESSION_CACHE_S", "ADPILOT_METRICS_FLUSH",
  "ADPILOT_LOG_CONFIG",
  // (email keys are listed once, in the transactional email block above)
  // agency custom review domains (Cloudflare for SaaS custom hostnames)
  "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ZONE_ID",
  // Meta publishing extras
  "META_LOGIN_CONFIG_ID", "META_COMMENT_SCOPES", "META_API_VERSION", "ADPILOT_FB_NATIVE_SCHEDULE",
  // intelligence: competitor radar, C2PA signing, per-account rate limits
  "ADPILOT_META_AD_LIBRARY_TOKEN", "ADPILOT_C2PA_CERT_FILE", "ADPILOT_C2PA_KEY_FILE", "ADPILOT_C2PA_ALG",
  "ADPILOT_C2PA_TSA_URL", "ADPILOT_RATE_SCORE_PER_MIN", "ADPILOT_RATE_RADAR_PER_MIN",
  "ADPILOT_AGENT_MAXIM_MODEL", "ADPILOT_RATE_AGENT_PER_MIN",
  "ADPILOT_RATE_EXPAND_PER_MIN", "ADPILOT_RATE_MEMORY_PER_MIN",
  // rendering, image routing and spend guards (optional tuning)
  "ADPILOT_RATE_APPLY_PER_MIN", "ADPILOT_MAX_PLACEMENTS", "ADPILOT_WEBFONTS",
  "ADPILOT_IMAGE_ROUTES", "ADPILOT_LADDER", "ADPILOT_FAL_T2I_MODEL", "ADPILOT_FAL_EDIT_MODEL", "ADPILOT_RECRAFT_MODEL",
  "ADPILOT_DIRECTOR_CRITIQUE", "ADPILOT_LLM_DEADLINE_S", "ADPILOT_LLM_RETRIES", "ADPILOT_LLM_AUTH_REST_S",
  "ADPILOT_LLM_PREFER_OPENAI", "ADPILOT_LLM_PRICES", "ADPILOT_ACCOUNT_SPEND_CAP_USD",
  "ADPILOT_USD_PER_CREDIT_CEILING", "ADPILOT_MAX_DAILY_BUDGET", "ADPILOT_MAX_TOTAL_BUDGET",
  "ADPILOT_SERVE_LEGACY_MEDIA", "ADPILOT_MONTHLY_CAP", "ADPILOT_RATE_SCRAPE_PER_MIN",
  "ADPILOT_TOOL_CATALOG", "ADPILOT_TOOL_CONTROL", "ADPILOT_TOOL_FREEZE",
  "ADPILOT_INTEL_EXPORT", "ADPILOT_EXPORT_ORIGINS",
  "ADPILOT_INTELLIGENCE", "ADPILOT_INTELLIGENCE_TOOLS", "ADPILOT_CODE_MAP_ACL",
  "ADPILOT_CF_LAYOUT_PILOT",
  "ADPILOT_WEB_TOOLS", "ADPILOT_BROWSER_KEYS", "ADPILOT_PLACES_KEY", "ADPILOT_SITE_TWO_PERSON",
  "ADPILOT_PRIVATE_TOOLS",
  "ADPILOT_CF_ACCOUNT_ID", "ADPILOT_CF_BROWSER_TOKEN",
];

type Env = Record<string, unknown> & { ADPILOT_CONTAINER: unknown };

/** The env map handed to the container: allow-listed, non-empty string values only.
 *  ADPILOT_ENV defaults to "production" (this Worker is the production entry point). */
export function containerEnv(env: Record<string, unknown>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const k of CONTAINER_ENV_KEYS) {
    const v = env[k];
    if (typeof v === "string" && v.length > 0) out[k] = v;
  }
  delete out.ADPILOT_CF_LAYOUT_PILOT; // derived only for the bound owner deployment
  // Staging uses the shared production image. Never inherit its Convex
  // endpoints. Derive the media endpoint from the same deployment.
  if (out.ADPILOT_STAGE === "staging" ||
      out.ADPILOT_PUBLIC_ORIGIN === "https://adpilot-staging.daniel-dobos.workers.dev") {
    const cloud = (out.CONVEX_URL || "").trim().replace(/\/$/, "").toLowerCase();
    const site = cloud.replace(/\.cloud$/, ".site");
    if (!/^https:\/\/[a-z0-9-]+(?:\.[a-z0-9-]+)?\.convex\.cloud$/.test(cloud) ||
        cloud.startsWith("https://coordinated-otter-408.") ||
        (out.CONVEX_SITE_URL && out.CONVEX_SITE_URL.trim().replace(/\/$/, "").toLowerCase() !== site) ||
        !out.ADPILOT_BACKEND_KEY?.trim() || !out.ADPILOT_AUTH_SECRET?.trim() ||
        !out.ADPILOT_CRON_SECRET?.trim()) {
      throw new Error("Staging requires isolated Convex, auth and scheduler configuration");
    }
    // A previous rehearsal can leave a Places binding on the shared staging Worker.
    if (env.STAGING_DISABLE_PLACES === "1") delete out.ADPILOT_PLACES_KEY;
    out.CONVEX_URL = cloud;
    out.CONVEX_SITE_URL = site;
    out.ADPILOT_STORE = "convex";
    // Include the rollout in the environment fingerprint, not in image attestation.
    if (typeof env.ADPILOT_STAGE_ROLLOUT === "string" && /^[a-f0-9]{40}$/.test(env.ADPILOT_STAGE_ROLLOUT)) {
      out.ADPILOT_STAGE_ROLLOUT = env.ADPILOT_STAGE_ROLLOUT;
    }
    out.ADPILOT_ENV = "production"; // retain strict production authentication
  }
  if (!out.ADPILOT_ENV) out.ADPILOT_ENV = "production";
  // The internal platform account has no subscription tenant ID. AdPilot
  // resolves it to "default". Never grant access based on a customer's role.
  if (env.ADPILOT_OWNER_TOOLS === "1" && out.ADPILOT_ENV === "production" &&
      !out.ADPILOT_STAGE && !env.ADPILOT_STAGE_ROLLOUT &&
      out.ADPILOT_PUBLIC_ORIGIN === "https://adpilot.daniel-dobos.workers.dev") {
    for (const k of ["ADPILOT_INTELLIGENCE", "ADPILOT_INTEL_EXPORT",
                     "ADPILOT_TOOL_CATALOG", "ADPILOT_TOOL_CONTROL"]) {
      const current = (out[k] || "").split(",").map(v => v.trim()).filter(Boolean);
      out[k] = Array.from(new Set([...current, "default"])).join(",");
    }
    const addDefault = (name: string, values: string[]) => {
      // Preserve explicit restrictions, including an empty array, and fail
      // closed for invalid maps instead of discarding existing customer rules.
      try {
        const map = JSON.parse(out[name] || "{}");
        if (map && typeof map === "object" && !Array.isArray(map) &&
            !Object.prototype.hasOwnProperty.call(map, "default")) {
          out[name] = JSON.stringify({ ...map, default: values });
        }
      } catch { /* Invalid settings remain disabled in the API. */ }
    };
    if (env.ADPILOT_CF_LAYOUT_PILOT !== "0" && out.ADPILOT_CRON_SECRET?.trim() &&
        typeof (env.LAYOUT_BROWSER as any)?.script === "function") out.ADPILOT_CF_LAYOUT_PILOT = "1";
    addDefault("ADPILOT_WEB_TOOLS", ["places", "browser", "rebuild"]);
    addDefault("ADPILOT_PRIVATE_TOOLS", ["voice", "desktop"]);
    if (env.ADPILOT_OWNER_EXPORT_ORIGIN === "https://add-individual-solutions.com") {
      addDefault("ADPILOT_EXPORT_ORIGINS", [env.ADPILOT_OWNER_EXPORT_ORIGIN]);
    }
  }
  return out;
}

/** Durable Object storage key holding the fingerprint of the env a container started with. */
export const ENV_FINGERPRINT_KEY = "container-env-fingerprint";

/** SHA-256 over the names and values the container is started with (sorted by name). Only
 *  the digest is stored, never a value. */
export async function envFingerprint(vars: Record<string, string>): Promise<string> {
  const pairs = Object.keys(vars).sort().map((k) => [k, vars[k]]);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(JSON.stringify(pairs)));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** A running container keeps the environment it was started with, and the every-minute
 *  cron keeps it from ever going idle, so a secret added or changed in the dashboard (or
 *  with `wrangler secret put`) would otherwise never reach the app. Every Worker deploy
 *  (a dashboard "Deploy" included) restarts the Durable Object: compare the env with the
 *  one the running container was started with, and stop the container when it differs.
 *  The next request starts it again with the new env. Returns true when it stopped one. */
export async function restartIfEnvChanged(ctx: any, vars: Record<string, string>,
                                          stop: () => Promise<void>): Promise<boolean> {
  const storage = ctx?.storage;
  if (!storage) return false;
  const fp = await envFingerprint(vars);
  if ((await storage.get(ENV_FINGERPRINT_KEY)) === fp) return false;
  let stopped = false;
  if (ctx.container?.running) {
    await stop();
    stopped = true;
  }
  await storage.put(ENV_FINGERPRINT_KEY, fp);
  return stopped;
}

function watchEnv(ctx: any, vars: Record<string, string>, stop: () => Promise<void>): void {
  if (typeof ctx?.blockConcurrencyWhile !== "function") return;
  ctx.blockConcurrencyWhile(async () => {
    try {
      if (await restartIfEnvChanged(ctx, vars, stop)) {
        console.log("container env changed: restarted the container to apply it");
      }
    } catch (e) {
      console.error("container env check failed", e instanceof Error ? e.message : String(e));
    }
  });
}

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m"; // scale to zero when idle

  constructor(ctx: any, env: any) {
    super(ctx, env);
    this.envVars = containerEnv(env);
    watchEnv(ctx, this.envVars, () => this.destroy());
  }
}

/** Forward a public request to the container. Tells the app the public scheme and host
 *  (the container itself only ever sees plain http from the Worker). */
export function toContainerRequest(request: Request): Request {
  const url = new URL(request.url);
  const target = new URL(request.url);
  if (url.pathname.startsWith("/api/adpilot")) {
    // Legacy API prefix: strip /api/adpilot so FastAPI sees /generate, etc.
    target.pathname = url.pathname.replace(/^\/api\/adpilot/, "") || "/";
  }
  const headers = new Headers(request.headers);
  headers.set("X-Forwarded-Proto", url.protocol.replace(":", ""));
  headers.set("X-Forwarded-Host", url.host);
  // The visitor's country (Cloudflare's request.cf.country) for VAT-inclusive price
  // display (adpilot/vat_rates.py). Always overwrite a client-sent value; drop the header
  // when Cloudflare gives none or something that is not a two-character code.
  const country = visitorCountry(request);
  if (country) headers.set(VISITOR_COUNTRY_HEADER, country);
  else headers.delete(VISITOR_COUNTRY_HEADER);
  return new Request(target.toString(), new Request(request, { headers }));
}

export const VISITOR_COUNTRY_HEADER = "X-Visitor-Country";

/** Cloudflare's country code for the request ("DE", "XX" unknown, "T1" Tor), or "" when
 *  absent or malformed. Never read from a client header. */
export function visitorCountry(request: Request): string {
  const c = (request as unknown as { cf?: { country?: unknown } }).cf?.country;
  return typeof c === "string" && /^[A-Z0-9]{2}$/.test(c) ? c : "";
}

/** Scheduler endpoints the cron drives. /jobs/run may not exist yet (404 tolerated). */
export const CRON_PATHS: readonly string[] = ["/publish/run-due", "/jobs/run"];

export async function runScheduled(
  env: Record<string, unknown>,
  fetcher: { fetch(req: Request): Promise<Response> },
  paths: readonly string[] = CRON_PATHS,
): Promise<Record<string, number>> {
  const secret = env.ADPILOT_CRON_SECRET;
  const results: Record<string, number> = {};
  if (typeof secret !== "string" || !secret) {
    console.warn("adpilot cron: ADPILOT_CRON_SECRET is not set; scheduler not run");
    return results;
  }
  for (const path of paths) {
    try {
      const res = await fetcher.fetch(
        new Request(`http://container${path}`, {
          method: "POST",
          headers: { "X-Cron-Secret": secret, "X-Forwarded-Proto": "https" },
        }),
      );
      results[path] = res.status;
      await res.body?.cancel();
      if (res.status === 404 && path === "/jobs/run") continue; // not deployed yet
      if (res.status >= 400) console.warn(`adpilot cron: ${path} -> HTTP ${res.status}`);
    } catch (e) {
      results[path] = 0;
      console.error(`adpilot cron: ${path} failed: ${(e as Error)?.name ?? "error"}`);
    }
  }
  return results;
}

/** Daily maintenance (retention, metrics flush) — the "17 3 * * *" cron in wrangler.jsonc. */
export const MAINTENANCE_CRON = "17 3 * * *";
export const MAINTENANCE_PATHS: readonly string[] = ["/ops/maintenance/run"];

export function pathsForCron(cron: unknown): readonly string[] {
  return cron === MAINTENANCE_CRON ? MAINTENANCE_PATHS : CRON_PATHS;
}

// --------------------------------------------------------------------------- //
// Edge rate limit for the credential endpoints (Workers rate-limit binding
// AUTH_LIMITER in wrangler.jsonc). The app keeps its own store-backed limits and
// progressive login delays; this stops floods before they reach the container.
// --------------------------------------------------------------------------- //
export const EDGE_LIMITED_PATHS: readonly string[] = [
  "/auth/login", "/auth/signup", "/auth/password/forgot", "/auth/password/reset",
  "/auth/invite/accept", "/auth/mfa/activate",
];

type RateLimiter = { limit(opts: { key: string }): Promise<{ success: boolean }> };

export async function edgeLimit(request: Request, env: Record<string, unknown>): Promise<Response | null> {
  const limiter = env.AUTH_LIMITER as RateLimiter | undefined;
  if (!limiter || request.method !== "POST") return null;
  const path = new URL(request.url).pathname.replace(/^\/api\/adpilot/, "");
  if (!EDGE_LIMITED_PATHS.includes(path)) return null;
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  try {
    const { success } = await limiter.limit({ key: `${ip}:${path}` });
    if (success) return null;
  } catch {
    return null;                                    // fail open: the app still limits
  }
  return new Response(JSON.stringify({ detail: "too many attempts — try again in a minute" }), {
    status: 429,
    headers: { "content-type": "application/json", "retry-after": "60", "cache-control": "no-store" },
  });
}

// --------------------------------------------------------------------------- //
// Routing. Stateless API calls are spread over ADPILOT_API_INSTANCES container
// instances (the app keeps rate limits, sessions and metering in the store, so any
// instance can serve any request). Heavy render calls go to the optional
// ADPILOT_RENDER_CONTAINER binding when it is configured (see README.md, "Render
// container"), otherwise to the API container as before.
// --------------------------------------------------------------------------- //
const RENDER_PATHS = [/^\/creatives\/[^/]+\/render$/, /^\/video$/, /^\/autopilot\/launch$/];

export function isRenderRequest(request: Request): boolean {
  if (request.method !== "POST") return false;
  const path = new URL(request.url).pathname.replace(/^\/api\/adpilot/, "");
  return RENDER_PATHS.some((re) => re.test(path));
}

export function apiInstanceName(env: Record<string, unknown>, rand: () => number = Math.random): string | undefined {
  const n = Math.max(1, Math.min(10, parseInt(String(env.ADPILOT_API_INSTANCES ?? "1"), 10) || 1));
  const i = Math.floor(rand() * n);
  return i === 0 ? undefined : `api-${i}`;           // instance 0 keeps the original singleton
}

export class AdPilotRenderContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "5m";

  constructor(ctx: any, env: any) {
    super(ctx, env);
    this.envVars = containerEnv(env);
    watchEnv(ctx, this.envVars, () => this.destroy());
  }
}

// --------------------------------------------------------------------------- //
// Edge cache for versioned static assets. The app references every stylesheet and
// script it serves as <path>?v=<first 16 hex of the file's SHA-256> and answers the
// CURRENT version with "Cache-Control: public, max-age=31536000, immutable"
// (adpilot/assets.py, adpilot/api/routes_static.py). Those responses are the same for
// everyone, so the Worker keeps them in caches.default and serves repeat requests
// without waking the container. Only:
//   * GET requests for /static/* or /app/{studio,extensions}.{js,css},
//   * whose only query parameter is v=<16 lowercase hex>,
//   * answered 200 by the origin with "immutable" and no Set-Cookie,
// are cached, keyed by the full URL with no cookies or other request headers. Nothing
// else is ever cached here: not /app (the HTML carries per-user boot data), not the
// API, not an old or unknown ?v= (the origin answers that "no-cache"). The Cache API
// has no effect on *.workers.dev hostnames; it works once the Worker has a route or a
// custom domain.
// --------------------------------------------------------------------------- //
const EDGE_CACHE_PATH = /^\/(?:static\/[A-Za-z0-9_][A-Za-z0-9_.\/-]*|app\/(?:studio|extensions)\.(?:js|css))$/;
const EDGE_VERSION = /^[0-9a-f]{16}$/;

type EdgeCache = { match(key: Request): Promise<Response | undefined>; put(key: Request, res: Response): Promise<void> };
type WaitUntil = { waitUntil(p: Promise<unknown>): void };

/** The cache key for a cacheable asset request, or null when it must go to the origin. */
export function edgeCacheKey(request: Request): Request | null {
  if (request.method !== "GET") return null;
  const url = new URL(request.url);
  if (!EDGE_CACHE_PATH.test(url.pathname) || url.pathname.includes("..") || url.pathname.includes("//")) return null;
  const keys = [...url.searchParams.keys()];
  const v = url.searchParams.get("v");
  if (keys.length !== 1 || keys[0] !== "v" || !v || !EDGE_VERSION.test(v)) return null;
  return new Request(`${url.origin}${url.pathname}?v=${v}`, { method: "GET" });
}

/** Whether an origin response may be stored: 200, marked immutable, sets no cookie. */
export function isEdgeCacheable(res: Response): boolean {
  const cc = (res.headers.get("cache-control") || "").toLowerCase();
  return res.status === 200 && /\bimmutable\b/.test(cc) && !/\b(?:private|no-store|no-cache)\b/.test(cc)
    && !res.headers.has("set-cookie");
}

function defaultEdgeCache(): EdgeCache | null {
  const c = (globalThis as unknown as { caches?: { default?: EdgeCache } }).caches;
  return c?.default ?? null;
}

/** Serve a versioned asset from the edge cache, else from ``origin`` (storing it when the
 *  origin marked it immutable). Every other request goes straight to ``origin``. A cache
 *  failure never fails the request. */
export async function withEdgeCache(request: Request, origin: () => Promise<Response>,
                                    ctx?: WaitUntil, cache: EdgeCache | null = defaultEdgeCache()): Promise<Response> {
  const key = cache ? edgeCacheKey(request) : null;
  if (!key || !cache) return origin();
  try {
    const hit = await cache.match(key);
    if (hit) return hit;
  } catch {
    // a cache read error: fall through to the origin
  }
  const res = await origin();
  if (isEdgeCacheable(res)) {
    const put = cache.put(key, res.clone()).catch(() => undefined);
    if (ctx) ctx.waitUntil(put); else await put;
  }
  return res;
}

// Only the API can authorize a run. Keep leases and document contents off the client.
async function layout(request: Request, env: Env, container: {fetch(r: Request): Promise<Response>}) {
  const headers = new Headers(request.headers);
  const target = new URL(request.url);
  const created = await container.fetch(request);
  if (created.status !== 202) return created;
  const job = await created.clone().json() as any;
  if (job?.dispatch_layout !== true || job.status !== "queued" || !/^br[a-f0-9]{32}$/.test(job.id)) return created;
  const secret = env.ADPILOT_CRON_SECRET;
  const browser = env.LAYOUT_BROWSER as any;
  if (typeof secret !== "string" || !secret || typeof browser?.script !== "function") return created;
  headers.delete("Content-Length");
  headers.delete("Content-Encoding");
  headers.set("Content-Type","application/json");
  headers.set("X-Cron-Secret", secret);
  const post = (op:string, data:unknown) => container.fetch(new Request(
    target.origin + "/browser-runs/" + job.id + "/internal-" + op,
    {method:"POST", headers, body:JSON.stringify(data), redirect:"manual"}));
  const claim = await post("claim", {});
  if (!claim.ok) return created;
  const {lease,code} = await claim.json() as any;
  if (lease?.id !== job.id || typeof code !== "string") return created;
  let checks = null;
  try {
    const reply = await browser.script(code,{library:"playwright",timeout:15000,keepAlive:10000});
    if (reply.ok) {
      const result = await reply.json() as any;
      if (result?.success === true && Array.isArray(result.result) &&
          result.result.length===2 && result.result[0]?.width===390 && result.result[1]?.width===1440)
        checks = result.result;
    }
  } catch { /* No chargeable retry. Finalize as failed. */ }
  const done = await post("finish",{...lease,checks});
  if (done.status===422 && checks) await post("finish",{...lease,checks:null});
  return created;
}

export default {
  async fetch(request: Request, env: Env, ctx?: WaitUntil): Promise<Response> {
    if (env.ADPILOT_STAGE === "staging" || env.ADPILOT_PUBLIC_ORIGIN === "https://adpilot-staging.daniel-dobos.workers.dev") {
      const deny = (status: number) => new Response(null, {status, headers: {
        "Cache-Control": "no-store", "WWW-Authenticate": 'Basic realm="AdPilot staging"'
      }});
      const password = env.STAGING_PASSWORD;
      if (typeof password !== "string" || !/^[a-f0-9]{64}$/.test(password) ||
          new URL(request.url).origin !== env.ADPILOT_PUBLIC_ORIGIN) return deny(403);
      const auth = request.headers.get("Authorization") || "";
      const basic = auth.startsWith("Basic ");
      const supplied = basic ? auth.slice(6) : request.headers.get("X-Staging-Access");
      const expected = basic ? btoa("staging:" + password) : password;
      if (!supplied || supplied.length !== expected.length) return deny(401);
      let mismatch = 0;
      for (let i = 0; i < expected.length; i++) mismatch |= supplied.charCodeAt(i) ^ expected.charCodeAt(i);
      if (mismatch) return deny(401);
      const headers = new Headers(request.headers);
      if (basic) headers.delete("Authorization");
      headers.delete("X-Staging-Access");
      request = new Request(request, {headers});
    }
    const limited = await edgeLimit(request, env);
    if (limited) return limited;
    if (env.ADPILOT_RENDER_CONTAINER && isRenderRequest(request)) {
      return getContainer(env.ADPILOT_RENDER_CONTAINER as any).fetch(toContainerRequest(request));
    }
    const name = apiInstanceName(env);
    const container = name ? getContainer(env.ADPILOT_CONTAINER as any, name) : getContainer(env.ADPILOT_CONTAINER as any);
    if (request.method==="POST" && ["/browser-runs","/api/adpilot/browser-runs"].includes(new URL(request.url).pathname)
        && env.LAYOUT_BROWSER) return layout(toContainerRequest(request),env,container);
    return withEdgeCache(request, () => container.fetch(toContainerRequest(request)), ctx);
  },

  async scheduled(controller: { cron?: string } | undefined, env: Env,
                  ctx: { waitUntil(p: Promise<unknown>): void }): Promise<void> {
    // scheduler state (due posts, job queue) lives in the store; the singleton runs it
    const container = getContainer(env.ADPILOT_CONTAINER as any);
    ctx.waitUntil(runScheduled(env, container, pathsForCron(controller?.cron)));
  },
};
