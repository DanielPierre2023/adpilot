# Build from repository root. No app, store, secret or network in the job container.
FROM python:3.11-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browser PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
RUN pip install --no-cache-dir playwright==1.66.1 beautifulsoup4==4.15.0 \
    && python -m playwright install --with-deps chromium --only-shell \
    && chmod -R a+rX /opt/browser && useradd --uid 11001 --no-create-home render
WORKDIR /worker
COPY adpilot/__init__.py adpilot/netguard.py ./adpilot/
COPY adpilot/webtools/__init__.py adpilot/webtools/recipe.py ./adpilot/webtools/
USER render
ENTRYPOINT ["timeout","-k","2","40","python","-m","adpilot.webtools.recipe"]
