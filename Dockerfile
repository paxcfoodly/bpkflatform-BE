# syntax=docker/dockerfile:1
# BPK Hub Backend — Production Dockerfile
# Railway auto-detects Dockerfiles and builds from them.

FROM python:3.13-slim AS base

# System deps for asyncpg & bcrypt
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first for cache efficiency
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser:appuser /app
USER appuser

# Railway injects PORT env var; default to 8000
ENV PORT=8000
EXPOSE ${PORT}

# Run Alembic migrations then start Uvicorn
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers ${WEB_CONCURRENCY:-2} --log-level info"]
