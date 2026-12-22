FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir chatterbox-tts==0.1.7 \
    && useradd --uid 11002 --no-create-home apvoice
WORKDIR /app
COPY adpilot/__init__.py ./adpilot/
COPY adpilot/video/__init__.py adpilot/video/tts.py ./adpilot/video/
COPY adpilot/private_tools/__init__.py adpilot/private_tools/inference.py ./adpilot/private_tools/
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 HOME=/tmp NUMBA_CACHE_DIR=/tmp/numba OMP_NUM_THREADS=4
USER apvoice
ENTRYPOINT ["timeout","-k","3","500","python","-m","adpilot.private_tools.inference"]
