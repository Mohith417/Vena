# Vena API - one image for local use and for Hugging Face Spaces (CPU only).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    PRELOAD_MODELS=true \
    HF_HOME=/home/vena/.cache/huggingface

WORKDIR /app

# libglib2.0-0/libgomp1 are needed by the OpenCV and torch wheels.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# CPU-only torch keeps the image small; production has no GPU.
RUN python -m pip install --upgrade pip \
    && python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision

COPY requirements.txt ./
RUN python -m pip install -r requirements.txt

COPY app ./app

RUN useradd --create-home --uid 1000 vena && chown -R vena:vena /app
USER vena

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+__import__('os').environ.get('PORT','7860')+'/health').status==200 else 1)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
