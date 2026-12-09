// Routes the AdPilot app behind the Worker. The whole app (landing, studio,
// docs, help, admin + the API) is served by the FastAPI container at the root.
// Back-compat: /api/adpilot/* strips the prefix so existing API callers that
// POST /api/adpilot/generate etc. keep working.
import { Container, getContainer } from "@cloudflare/containers";

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m"; // scale to zero when idle
}

export default {
  async fetch(request: Request, env: any): Promise<Response> {
    const url = new URL(request.url);
    const container = getContainer(env.ADPILOT_CONTAINER);
    if (url.pathname.startsWith("/api/adpilot")) {
      const target = new URL(request.url);
      target.pathname = url.pathname.replace(/^\/api\/adpilot/, "") || "/";
      return container.fetch(new Request(target.toString(), request));
    }
    return container.fetch(request);
  },
};
