// Routes /api/adpilot/* to the container; strips the prefix so the FastAPI app
// sees /generate, /autopilot/launch, etc.
import { Container, getContainer } from "@cloudflare/containers";

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m"; // scale to zero when idle
}

export default {
  async fetch(request: Request, env: any): Promise<Response> {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/api/adpilot")) {
      return new Response("Not found", { status: 404 });
    }
    const target = new URL(request.url);
    target.pathname = url.pathname.replace(/^\/api\/adpilot/, "") || "/";
    const container = getContainer(env.ADPILOT_CONTAINER);
    return container.fetch(new Request(target.toString(), request));
  },
};
