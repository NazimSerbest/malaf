# Multi-stage build for optimized production image
# Stage 1: Builder - Install dependencies
FROM python:3.11-slim as builder

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --user --no-cache-dir --no-warn-script-location -r requirements.txt

# Stage 2: Runtime - Minimal production image
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=malaf.settings
ENV DJANGO_ENV=docker

WORKDIR /app

# Install only runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user first
RUN useradd --create-home --shell /bin/bash --uid 1000 app

# Copy Python dependencies from builder
COPY --from=builder /root/.local /home/app/.local
RUN chown -R app:app /home/app/.local
ENV PATH=/home/app/.local/bin:$PATH

# Copy application code (excluding development artifacts)
COPY --chown=app:app . .

# Create necessary directories
RUN mkdir -p /app/logs /app/staticfiles /app/media

# Set Morpheus environment for Docker
ENV MORPHEUS_PATH=/app/morpheus
ENV MORPHEUS_BIN=/app/morpheus/bin/cruncher
ENV MORPHEUS_LIB=/app/morpheus/stemlib

# Set ownership
RUN chown -R app:app /app

# Make entrypoint executable
RUN chmod +x docker-entrypoint.sh

# Switch to non-root user
USER app

# Collect static files (optional, can be done in entrypoint)
# RUN python manage.py collectstatic --noinput

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health/ || exit 1

# Set entrypoint
ENTRYPOINT ["./docker-entrypoint.sh"]

# Default command (can be overridden)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "4", "--threads", "2", "--timeout", "120", "--max-requests", "1000", "--max-requests-jitter", "50", "--access-logfile", "-", "--error-logfile", "-", "malaf.wsgi:application"]

