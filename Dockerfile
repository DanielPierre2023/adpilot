# AdPilot container image - SLIM: FastAPI + copy engine + Convex store.
# No Chromium or ffmpeg (that image was too big for Cloudflare to pull).
# libfribidi0: Pillow's bundled libraqm loads it at runtime for Arabic/Hebrew (RTL) layout.
# Convex/config baked in as ENV because the worker's envVars don't reach the container.
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libfribidi0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir convex
COPY adpilot ./adpilot
COPY brands.yaml ./brands.yaml
COPY brands.production.yaml ./brands.production.yaml
ENV ADPILOT_STORE=convex
# No demo/seed brands in production — each account adds its own real brands at runtime
# (Add brand → Map site). The seed in brands.yaml is for the test suite only.
ENV ADPILOT_BRANDS_FILE=/app/brands.production.yaml
# Convex Cloud URL for this deployment. It is REGION-qualified because the deployment is
# in Europe (Ireland): EU Convex deployments are "<name>.eu-west-1.convex.cloud" — the
# region segment IS part of the real URL. This value is the "Cloud URL" shown in the Convex
# dashboard under Settings -> General. (The ".convex.site" one is for HTTP Actions, not this.)
# Confirm connectivity with GET /readyz after deploy -> {"ready":true,"status":"ok"}.
ENV CONVEX_URL=https://coordinated-otter-408.eu-west-1.convex.cloud
# HTTP Actions URL (same deployment, ".convex.site"). This is where convex/http.ts is
# served — used server-to-server for durable image storage (/storeImage, /getImage).
# Never exposed to the browser (images are proxied through the app's own /gallery/<id>).
ENV CONVEX_SITE_URL=https://coordinated-otter-408.eu-west-1.convex.site
ENV ADPILOT_LLM_CHAIN=anthropic,openai,gemini,openrouter
# Public origin(s) the browser uses — lets the same-origin CSRF check pass behind the
# Cloudflare Worker (which can present the container a different Host). Comma-separated.
ENV ADPILOT_ALLOWED_ORIGINS=adpilot.daniel-dobos.workers.dev
EXPOSE 8080
CMD uvicorn adpilot.api.app:app --host 0.0.0.0 --port 8080
