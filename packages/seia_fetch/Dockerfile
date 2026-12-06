# seia-fetcher image (HIF-228, ADR-0035). Build context is the repo root:
#   docker build -f packages/seia_fetch/Dockerfile .
# The official Playwright image carries the system libraries; only Firefox is installed.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble
COPY --from=ghcr.io/astral-sh/uv:0.11.17 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY packages/db packages/db
COPY packages/seia_fetch packages/seia_fetch
RUN uv sync --frozen --no-dev --package hif-seia-fetch \
    && /app/.venv/bin/playwright install firefox
ENV PATH="/app/.venv/bin:$PATH"
CMD ["python", "-m", "hif_seia_fetch.worker"]
