# AdPilot container image - SLIM: FastAPI + copy engine + Convex store.
# No Chromium or ffmpeg (that image was too big for Cloudflare to pull).
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir convex
COPY adpilot ./adpilot
COPY brands.yaml ./brands.yaml
ENV ADPILOT_STORE=convex
EXPOSE 8080
CMD uvicorn adpilot.api.app:app --host 0.0.0.0 --port 8080
