# Versions and pins
- Sources: `pyproject.toml`, `uv.lock`, `packages/web/package.json`, `apps/*/web/package.json`, the root `package-lock.json` (one npm workspace, ADR-0021), `compose.yaml` in this repository; npm peer-dependency errors observed while installing (2026-11-29), https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands, https://docs.github.com/en/pull-requests/get-started/stacked-prs-quickstart
- Last verified: 2026-12-03
- Confidence: official

| Tool | Version | Pinned? | Why |
|---|---|---|---|
| Python | 3.12 (`.python-version`) | yes | Target of ruff and mypy |
| uv | any recent | no | `uv.lock` is the source of truth; CI runs `uv sync --locked` |
| FastAPI, SQLAlchemy 2, Alembic, pydantic-settings | locked in `uv.lock` | lock only | — |
| PostgreSQL + PostGIS | `packages/db/postgis` (compose, ECS: PG 18 + PostGIS 3.7, arm64+amd64); CI uses `postgis/postgis:18-3.7` | yes | the official image is amd64 only; ADR-0022 |
| Node | 22 (`apps/platform/web/.node-version`) | yes | CI and local agree |
| TypeScript | `~5.9` | **yes** | TypeScript 7 and 6 exist, but `typescript-eslint` 8 accepts `<6.1` and `openapi-typescript` 7 requires `^5.x`. Move up when both allow it |
| ESLint | 10 (flat config) | lock only | — |
| Vite / Vitest | 8 / 5 | lock only | — |
| openapi-typescript / openapi-fetch | 7 / 0.17 | lock only | Generator and typed client must stay compatible: upgrade together |
| TLA+ tools | v1.7.4, sha256-pinned in `scripts/checks/tla_check.sh` | **yes** | Latest stable; v1.8.0 is a pre-release |
| gh-stack (`gh` extension) | latest; needs `gh` ≥ 2.90 and Git ≥ 2.36 | no | Builds the swarm's stacks (ADR-0010); see [gh-stack.md](gh-stack.md) |
| docling (`services/docparse`) | 2.156.0, exact in `services/docparse/pyproject.toml` and its own `uv.lock` | **yes** | Parsing output depends on the engine version (ADR-0028). CPU-only torch on Linux via the `pytorch-cpu` index. Released 2026-12-02 (https://pypi.org/project/docling/, read 2026-12-06) |
| Tesseract (docparse image) | Debian `tesseract-ocr` + `spa`, `eng`, `osd` | distro | `osd` is required: docling runs orientation detection on every OCR region |
| gitleaks (CI) | 8.30.1, checksum-verified | **yes** | Reproducible secret scanning |

Upgrading: change one tool at a time, run `make check`, and record the reason in this table.
