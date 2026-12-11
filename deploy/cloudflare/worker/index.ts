// Cloudflare Worker in front of the FastAPI container.
//
// * fetch     — forwards every request to the container so the full app is served at
//               the root (/ landing, /app studio, /auth/*, /generate, ...). Requests under
//               the legacy /api/adpilot/* prefix are stripped to the bare path.
// * scheduled — the cron trigger in wrangler.jsonc (every minute) POSTs the container's
//               scheduler endpoints with the X-Cron-Secret header.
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
  "ADPILOT_ENCRYPTION_KEY", "ADPILOT_OPEN_SIGNUP", "ADPILOT_LIVE_CONFIRM",
  "ADPILOT_REQUIRE_EMAIL_VERIFICATION",
  // deployment / runtime configuration
  "ADPILOT_ENV", "ADPILOT_PUBLIC_ORIGIN", "ADPILOT_ALLOWED_ORIGINS", "ADPILOT_STORE",
  "CONVEX_URL", "CONVEX_SITE_URL", "CONVEX_AUTH_TOKEN",
  "ADPILOT_LLM_CHAIN", "ADPILOT_LLM_PROVIDER", "ADPILOT_IMAGE_PROVIDER", "ADPILOT_VIDEO_PROVIDER",
  "ADPILOT_ANTHROPIC_MODEL", "ADPILOT_ANTHROPIC_FAST_MODEL", "ADPILOT_OPENAI_MODEL",
  "ADPILOT_GEMINI_MODEL", "ADPILOT_OPENROUTER_MODEL", "ADPILOT_OPENAI_IMAGE_MODEL",
  "ADPILOT_GEMINI_IMAGE_MODEL", "ADPILOT_MAX_AI_IMAGES", "META_GRAPH_VERSION",
  "ADPILOT_ANTHROPIC_EFFORT", "ADPILOT_ANTHROPIC_FALLBACKS", "ADPILOT_HOUSE_MODELS",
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
  "ADPILOT_PUBLISH_MAX_VIDEO_MB",
  // house AI provider keys
  "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY",
  "REPLICATE_API_TOKEN", "FLUX_API_KEY", "BFL_API_KEY", "KLING_API_KEY", "SEEDANCE_API_KEY",
  "RUNWAY_API_KEY",
  // video (adpilot/providers/video_router.py, adpilot/video/*)
  "FAL_KEY", "RUNWAYML_API_SECRET", "ELEVENLABS_API_KEY", "ADPILOT_JOBS_INPROCESS",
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
  if (!out.ADPILOT_ENV) out.ADPILOT_ENV = "production";
  return out;
}

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m"; // scale to zero when idle

  constructor(ctx: any, env: any) {
    super(ctx, env);
    this.envVars = containerEnv(env);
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
  return new Request(target.toString(), new Request(request, { headers }));
}

/** Scheduler endpoints the cron drives. /jobs/run may not exist yet (404 tolerated). */
export const CRON_PATHS: readonly string[] = ["/publish/run-due", "/jobs/run"];

export async function runScheduled(
  env: Record<string, unknown>,
  fetcher: { fetch(req: Request): Promise<Response> },
): Promise<Record<string, number>> {
  const secret = env.ADPILOT_CRON_SECRET;
  const results: Record<string, number> = {};
  if (typeof secret !== "string" || !secret) {
    console.warn("adpilot cron: ADPILOT_CRON_SECRET is not set; scheduler not run");
    return results;
  }
  for (const path of CRON_PATHS) {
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

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const container = getContainer(env.ADPILOT_CONTAINER as any);
    return container.fetch(toContainerRequest(request));
  },

  async scheduled(_controller: unknown, env: Env, ctx: { waitUntil(p: Promise<unknown>): void }): Promise<void> {
    const container = getContainer(env.ADPILOT_CONTAINER as any);
    ctx.waitUntil(runScheduled(env, container));
  },
};
