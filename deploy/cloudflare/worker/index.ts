import { Container, getContainer } from "@cloudflare/containers";

export class AdPilotContainer extends Container {
  defaultPort = 8080;
  sleepAfter = "15m";
  envVars = {
    ADPILOT_STORE: "convex",
    CONVEX_URL: "https://coordinated-otter-408.eu-west-1.convex.cloud",
    ADPILOT_LLM_CHAIN: "anthropic,openai,gemini,openrouter",
  };
}

export default {
  async fetch(request: Request, env: any): Promise<Response> {
    const container = getContainer(env.ADPILOT_CONTAINER);
    return container.fetch(request);
  },
};
