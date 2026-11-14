FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TORCH_HOME=/cache/torch \
    BASSTAB_HOST=0.0.0.0 \
    BASSTAB_PORT=8000 \
    BASSTAB_LOG=/logs/logs.txt

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements*.txt prep_requirements.py ./
RUN REQ=$(ls requirements-fijo.txt 2>/dev/null || echo requirements.txt) \
    && echo "Usando $REQ" \
    && python prep_requirements.py "$REQ" requirements-linux.txt \
    && pip install -r requirements-linux.txt

COPY app.py pipeline.py selfimprove.py ./
COPY static ./static

RUN useradd -m app \
    && mkdir -p /cache/torch /logs \
    && chown -R app:app /cache /logs
USER app

EXPOSE 8000
CMD ["python", "app.py"]
