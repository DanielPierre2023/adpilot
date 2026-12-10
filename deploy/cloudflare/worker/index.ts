// Cloudflare Worker in front of the FastAPI container.
// Forwards every request to the container so the full app is served at the root:
//   /                -> landing page
//   /app             -> studio
//   /admin /docs /help, /auth/*, /account, /generate, /brands, ... -> FastAPI
// Back-compat: requests under /api/adpilot/* keep working — the prefix is
// stripped so old callers of /api/adpilot/generate still reach FastAPI's /generate.
import { Container, getContainer } from "@cloudflare/containers";

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m"; // scale to zero when idle
}

export default {
  async fetch(request: Request, env: any): Promise<Response> {
    const url = new URL(request.url);
    const container = getContainer(env.ADPILOT_CONTAINER);

    // Legacy API prefix: strip /api/adpilot so FastAPI sees /generate, etc.
    if (url.pathname.startsWith("/api/adpilot")) {
      const target = new URL(request.url);
      target.pathname = url.pathname.replace(/^\/api\/adpilot/, "") || "/";
      return container.fetch(new Request(target.toString(), request));
    }

    // Everything else (the UI and the rest of the API) goes straight to FastAPI,
    // so the landing page is served at https://adpilot.<you>.workers.dev/
    return container.fetch(request);
  },
};
