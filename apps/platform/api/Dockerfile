# platform-api image. Build context is the repo root: docker build -f apps/platform/api/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.17 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock alembic.ini README.md ./
COPY packages/db packages/db
COPY apps/platform/api apps/platform/api
# The other member's pyproject.toml is needed only for uv workspace discovery.
COPY apps/citizen/api/pyproject.toml apps/citizen/api/pyproject.toml
RUN uv sync --frozen --no-dev --package platform-api
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --system --uid 10001 app
USER app
EXPOSE 8000
# Migrations run at start-up; an advisory lock in packages/db/migrations/env.py serialises the two APIs.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn platform_api.main:app --host 0.0.0.0 --port 8000"]
