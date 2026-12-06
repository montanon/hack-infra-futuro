# Pitfalls already hit
- Sources: errors observed while building this repository (2026-11-29)
- Last verified: 2026-11-29
- Confidence: official

| Symptom | Cause | Fix |
|---|---|---|
| `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated` fails every test | pytest runs with `filterwarnings = error`; Starlette warns about its own client | Filtered by message in `pyproject.toml`. Do not swap in an unvetted replacement package to silence it |
| `'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated` | Starlette renamed the constant | Use `status.HTTP_422_UNPROCESSABLE_CONTENT` |
| `ModuleNotFoundError: No module named 'app'` from a script | Running `python scripts/x.py` puts `scripts/` first on the path, not the repo root | Run as a module: `uv run python -m scripts.x` |
| Same error from Alembic | Alembic does not add the repo root to the path | `prepend_sys_path = .` and `path_separator = os` in `alembic.ini` |
| A Testing Library test sees the previous test's DOM | Without Vitest globals, Testing Library cannot register its automatic cleanup | `afterEach(cleanup)` in `packages/web/src/testing/setup.ts`, which both apps load |
| `Cannot find module 'node:url'` in `vite.config.ts` | Node types missing from `tsconfig.json` | `@types/node` and `"node"` in `compilerOptions.types` |
| npm `ERESOLVE` on install | A peer-dependency range excludes the newest TypeScript | Pin TypeScript (see `versions.md`); never `--force` or `--legacy-peer-deps` |
| A git command inside a temporary worktree reads the wrong commit | In a worktree, `HEAD` is the worktree's own checkout | Resolve refs to SHAs before entering the worktree (`scripts/checks/red_first.py`) |
| A function default captured a module constant that a test patches | Default values are evaluated once, at definition time | Default to `None` and read the constant inside the function |
| A shell command touching `.env` is refused | A local hook protects env files | The template is `.env.sample`; edit env files with the editor, not the shell |
| GitHub shows "Unable to render rich display" for a Mermaid flowchart | Node ids `x`/`o` (any case) are read as edge endings (`--x`, `--o`) | Name nodes with a word; `tests/repo/test_mermaid_blocks.py` checks every block |
| A PostgreSQL 18 container loses its data, or refuses to start with a volume on `/var/lib/postgresql/data` | The PG 18 images keep data in a version subfolder under `/var/lib/postgresql` | Mount the volume at `/var/lib/postgresql` (`compose.yaml`) |
| `alembic check` reports a removed table `spatial_ref_sys` | PostGIS creates that table; it is not in the models | `include_name` in `packages/db/migrations/env.py` skips it |
| A healthcheck says the database is ready during its first init, then connections fail | During init the server listens only on the Unix socket, and `pg_isready` without `-h` checks the socket | `pg_isready -h 127.0.0.1` (TCP), in `compose.yaml` and CI |
| `docker pull minio/minio` fails, or an old MinIO image never gets security fixes | MinIO archived its repository on 2026-04-25 ("no longer maintained"); free images stopped on 2025-10-23 (https://github.com/minio/minio, https://www.chainguard.dev/unchained/secure-and-free-minio-chainguard-containers, checked 2026-12-06) | Use RustFS (`compose.yaml`, ADR-0027), or any S3-compatible image; the code sees only the S3 API |
| An S3-compatible store rejects boto3 uploads with a checksum error | boto3 1.36+ adds checksums by default (https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html) | `request_checksum_calculation` and `response_checksum_validation` = `when_required` in the client config (`hif_documents.settings`) |
