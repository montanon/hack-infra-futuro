---
trigger: glob
globs:
  - "apps/platform/api/**"
  - "packages/**"
  - "scripts/**"
---
<!-- Generated from .agents/rules/python.md by `make sync-agents`. Edit the source. -->
# Python rules

1. **Layers** (ADR 0003): `platform_api.api` → `platform_api.services` → `hif_db`
   (`packages/db`). A layer imports only layers below it; `uv run lint-imports` enforces it. Routes parse, call one service, map errors.
2. **No raw SQL** outside `packages/db/migrations/`: use the SQLAlchemy expression API (`select`, `insert`).
   Ruff's banned-API rule rejects `sqlalchemy.text`.
3. **Types everywhere**: `mypy --strict` covers `apps/platform/api/`, `packages/db/`, `scripts/`, `tests/`. No `Any` in a
   signature without a comment saying why. Prefer `Sequence`/`Mapping` in parameters.
4. **Errors**: services raise domain exceptions (`InvalidItemError`); the API maps them to
   status codes. Never `except Exception: pass`. A broad except logs and re-raises, or carries
   a comment saying why swallowing is correct.
5. **Logging**: `logger.info("fetched %s rows", n)`, never f-strings in log calls (ruff `G`).
   Never log secrets, tokens or full request bodies.
6. **Time**: timezone-aware UTC (`datetime.now(UTC)`); naive datetimes are rejected (ruff `DTZ`).
7. **Async**: no blocking I/O inside `async def` (ruff `ASYNC`). If a library is sync, keep the
   route sync too; FastAPI runs it in a thread pool.
8. **Config** comes from the app's `settings.py` (prefix `PLATFORM_`) and
   `packages/db/hif_db/settings.py` (`DB_*`). Never read `os.environ`
   elsewhere; never hardcode a URL, key or path that differs between machines.
9. **Ignores**: a `# noqa: RULE` or `# type: ignore[code]` always carries a one-line reason.
10. **Language models** (ADR-0026, ADR-0035): every model call goes through `platform_api.services.llm`
    (`model_agent`, `responses_model`, or the Velum-typed `velum_agent`, `velum_model`), over the
    Responses API; never instantiate an OpenAI or Pydantic AI client or model elsewhere. Agents return a Pydantic model, not free text. Tests use a mocked transport or
    `agent.override(model=FunctionModel(...))`, never the network.
