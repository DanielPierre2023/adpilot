# Build from repository root. No app, store, secret or network in the job container.
FROM python:3.11-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browser PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir playwright==1.66.1 beautifulsoup4==4.15.0 \
    && python -m playwright install --with-deps chromium --only-shell \
    && chmod -R a+rX /opt/browser && useradd --uid 11001 --no-create-home apbrowser
WORKDIR /worker
COPY adpilot/__init__.py adpilot/netguard.py ./adpilot/
COPY adpilot/webtools/__init__.py adpilot/webtools/recipe.py ./adpilot/webtools/
USER apbrowser
ENTRYPOINT ["timeout","-k","2","40","python","-m","adpilot.webtools.recipe"]
