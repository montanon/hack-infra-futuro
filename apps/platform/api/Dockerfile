# platform-api image. Build context is the repo root: docker build -f apps/platform/api/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.17 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock alembic.ini README.md ./
COPY packages/db packages/db
COPY packages/documents packages/documents
COPY packages/similares packages/similares
COPY apps/platform/api apps/platform/api
# The public seed (HIF-235): `scripts/seed_public.sh` runs from this image as a one-off task. data/seed is public.
COPY scripts scripts
COPY data/seed data/seed
COPY .agents/skills/corpus/seia/gold .agents/skills/corpus/seia/gold
# The SEA's ICSARA observation texts, when the deploy exported them (git-ignored): the directory, whose README is
# always there, so the build works without the export (CI, a public clone).
COPY data/private data/private
RUN uv sync --frozen --no-dev --package platform-api
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --system --uid 10001 app
USER app
EXPOSE 8000
# Migrations run at start-up; an advisory lock in packages/db/migrations/env.py serialises concurrent starts.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn platform_api.main:app --host 0.0.0.0 --port 8000"]
