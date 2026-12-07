# Deploy AdPilot on Cloudflare

AdPilot runs as a **Cloudflare Container** (FastAPI + Chromium + ffmpeg, so it does
copy AND rendering) behind a **Worker** that routes `/api/adpilot/*` to it. State
lives in **Convex** (see ../../convex).

## Steps
1. Install Wrangler: `npm i -g wrangler` and `wrangler login`.
2. From `deploy/cloudflare/`: `npm install`.
3. Set secrets (never commit them):
   ```bash
   wrangler secret put ANTHROPIC_API_KEY
   wrangler secret put OPENAI_API_KEY
   wrangler secret put GEMINI_API_KEY
   wrangler secret put OPENROUTER_API_KEY
   wrangler secret put CONVEX_URL
   wrangler secret put ADPILOT_LIVE_CONFIRM
   # ad-platform tokens as needed (META_ACCESS_TOKEN, ...)
   ```
   Set non-secret vars (e.g. `ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter`,
   `ADPILOT_STORE=convex`) in the dashboard or `[vars]`.
4. Deploy: `wrangler deploy` (builds the Dockerfile at the repo root context).
5. Call it: `POST https://adpilot.<you>.workers.dev/api/adpilot/generate`.

## Notes
- The Dockerfile's build context is the **project root**; wrangler builds it for you.
- Containers scale to zero (`sleepAfter`), so rendering jobs spin a warm instance.
- For heavy render volume, raise `max_instances` or split rendering to its own container.
