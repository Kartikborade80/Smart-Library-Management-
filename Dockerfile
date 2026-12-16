# Base operating environment: Official lightweight Python 3.11 slim image
FROM python:3.11-slim

# Set environment variables for optimized container execution
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000

# Create dedicated application directory
WORKDIR /app

# Install runtime healthcheck dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Layer caching: copy only requirements first to optimize build times
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code into container
COPY . .

# Security best practice: run application as non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose internal application port
EXPOSE 5000

# Healthcheck probe to monitor container health
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -fsS http://localhost:${PORT:-5000}/api/health || exit 1

# Launch production WSGI server (1 worker + 4 threads preserves shared thread-safe store)
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 4 --timeout 60 --access-logfile - --error-logfile - run:app"]
