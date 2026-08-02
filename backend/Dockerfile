# =============================================================================
# GeoTrace Backend - Dockerfile
# =============================================================================
FROM python:3.11-slim

# Systemabhängigkeiten:
#   - build-essential, libpq-dev: Kompilierung von psycopg2 / nativen Wheels
#   - libjpeg-dev, zlib1g-dev: Pillow-Bildverarbeitung
#   - curl: für den Docker HEALTHCHECK
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libjpeg-dev \
    zlib1g-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Requirements zuerst kopieren, um den Docker-Layer-Cache optimal zu nutzen
# (Abhängigkeiten werden nur neu installiert, wenn sich requirements.txt ändert)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data/images /app/data/faiss_index /app/logs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
