# NOT USED BY wrangler.jsonc, which builds the slim root ../../Dockerfile.
# Optional larger image with Chromium + ffmpeg for HTML templates and screenshots.
# Build context = project root:
#   docker build -f deploy/cloudflare/Dockerfile -t adpilot .
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg ca-certificates fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-render.txt ./
RUN pip install --no-cache-dir -r requirements-render.txt && pip install --no-cache-dir convex
RUN python -m playwright install --with-deps chromium

COPY adpilot ./adpilot
COPY brands.yaml ./brands.yaml

ENV ADPILOT_STORE=convex
EXPOSE 8080
CMD ["uvicorn", "adpilot.api.app:app", "--host", "0.0.0.0", "--port", "8080"]
