# AdPilot container image - SLIM: FastAPI + copy engine + Convex store.
# No Chromium or ffmpeg (that image was too big for Cloudflare to pull).
# libfribidi0: Pillow's bundled libraqm loads it at runtime for Arabic/Hebrew (RTL) layout.
# Convex/config baked in as ENV because the worker's envVars don't reach the container.
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libfribidi0 libseccomp2 libstdc++6 && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
# Pinned, hashed dependencies (requirements.lock; `python scripts/check_lock.py` in CI
# fails when requirements.txt and the lock drift). The second install is a no-op when
# they agree and only adds a requirement that a merge left out of the lock.
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock \
    && pip install --no-cache-dir -r requirements.txt
# CPU-only framing weights and isolated SDK. No runtime network downloads.
COPY scripts/install_framing.py scripts/framing.lock ./scripts/
RUN python scripts/install_framing.py
# Unprivileged runtime user (the app writes only under /app/data in dev; production
# state lives in Convex).
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/data && chown app:app /app/data
ENV ADPILOT_DATA_DIR=/app/data ADPILOT_OUT_DIR=/app/data/samples
COPY --chown=root:root adpilot ./adpilot
COPY --chown=root:root brands.yaml ./brands.yaml
COPY --chown=root:root brands.production.yaml ./brands.production.yaml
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
# uvicorn reads its worker count from WEB_CONCURRENCY (2 on a standard-1 instance).
ENV WEB_CONCURRENCY=2
USER app
RUN python -I -B adpilot/twin/_framing_worker.py --check
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4).status == 200 else 1)"]
# Exec form: uvicorn is PID 1 and receives SIGTERM, finishing in-flight requests
# (up to 20 s) before the container stops. Access lines come from adpilot.access
# (JSON, request ids), so uvicorn's own access log is off.
CMD ["uvicorn", "adpilot.api.app:app", "--host", "0.0.0.0", "--port", "8080", \
     "--proxy-headers", "--forwarded-allow-ips", "*", \
     "--timeout-graceful-shutdown", "20", "--no-access-log"]
