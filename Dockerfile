# Use official slim Python 3.14 image (matches pyproject.toml requirement)
FROM python:3.14-slim

# Environment optimizations
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    APP_ENV=production

WORKDIR /app

# Install uv (recommended package manager per README)
RUN pip install --no-cache-dir uv

# Copy dependency manifest first to leverage Docker layer caching
COPY pyproject.toml ./

# Install production dependencies only
# 💡 Tip: Run `uv lock` locally first to generate uv.lock for reproducible builds.
# If uv.lock is missing, uv sync will auto-generate it.
RUN uv sync --no-dev

# Copy application source code
COPY . .

# Create non-root user for security best practices
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

# Expose FastAPI default port
EXPOSE 8000

# Health check matching README endpoint (/health)
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Start the FastAPI server with Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]