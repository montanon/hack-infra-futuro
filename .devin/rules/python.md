---
trigger: glob
globs:
  - "apps/*/api/**"
  - "packages/**"
  - "scripts/**"
---
<!-- Generated from .agents/rules/python.md by `make sync-agents`. Edit the source. -->
# Python rules

1. **Layers** (ADR 0003): per app, `<app>_api.api` → `<app>_api.services` → `hif_db`
   (`packages/db`); the apps never import each other. A layer imports only layers below it; `uv run lint-imports` enforces it. Routes parse, call one service, map errors.
2. **No raw SQL** outside `packages/db/migrations/`: use the SQLAlchemy expression API (`select`, `insert`).
   Ruff's banned-API rule rejects `sqlalchemy.text`.
3. **Types everywhere**: `mypy --strict` covers `apps/*/api/`, `packages/db/`, `scripts/`, `tests/`. No `Any` in a
   signature without a comment saying why. Prefer `Sequence`/`Mapping` in parameters.
4. **Errors**: services raise domain exceptions (`InvalidItemError`); the API maps them to
   status codes. Never `except Exception: pass`. A broad except logs and re-raises, or carries
   a comment saying why swallowing is correct.
5. **Logging**: `logger.info("fetched %s rows", n)`, never f-strings in log calls (ruff `G`).
   Never log secrets, tokens or full request bodies.
6. **Time**: timezone-aware UTC (`datetime.now(UTC)`); naive datetimes are rejected (ruff `DTZ`).
7. **Async**: no blocking I/O inside `async def` (ruff `ASYNC`). If a library is sync, keep the
   route sync too; FastAPI runs it in a thread pool.
8. **Config** comes from each app's `settings.py` (prefix `PLATFORM_`/`CITIZEN_`) and
   `packages/db/hif_db/settings.py` (`DB_*`). Never read `os.environ`
   elsewhere; never hardcode a URL, key or path that differs between machines.
9. **Ignores**: a `# noqa: RULE` or `# type: ignore[code]` always carries a one-line reason.
