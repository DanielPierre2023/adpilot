# AdPilot container image - SLIM: FastAPI + copy engine + Convex store.
# No Chromium or ffmpeg (that image was too big for Cloudflare to pull).
# Convex/config baked in as ENV because the worker's envVars don't reach the container.
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir convex
COPY adpilot ./adpilot
COPY brands.yaml ./brands.yaml
ENV ADPILOT_STORE=convex
# Convex deployment URL = "<deployment>.convex.cloud" — NO region segment. The previous
# value had an extra ".eu-west-1." label that does not resolve, so the container never
# reached Convex (empty tables + 500s on every write). Verify the exact value in the Convex
# dashboard (coordinated-otter-408 -> Settings -> "URL and Deploy Key" -> Deployment URL)
# and confirm with GET /readyz after deploy.
ENV CONVEX_URL=https://coordinated-otter-408.convex.cloud
ENV ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter
# Secures the Convex functions (assertBackend). Inject at BUILD time from a CI secret:
# `--build-arg ADPILOT_BACKEND_KEY=...`, and set the SAME value on Convex with
# `npx convex env set ADPILOT_BACKEND_KEY ...`. Empty (default) = fail-open: the store
# works but is reachable by anyone who knows the URL, so set it before going live.
ARG ADPILOT_BACKEND_KEY=""
ENV ADPILOT_BACKEND_KEY=${ADPILOT_BACKEND_KEY}
# Public origin(s) the browser uses — lets the same-origin CSRF check pass behind the
# Cloudflare Worker (which can present the container a different Host). Comma-separated.
ENV ADPILOT_ALLOWED_ORIGINS=adpilot.daniel-dobos.workers.dev
EXPOSE 8080
CMD uvicorn adpilot.api.app:app --host 0.0.0.0 --port 8080
