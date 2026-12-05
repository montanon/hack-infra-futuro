# 0002. Use uv, ruff and strict mypy for Python
- Status: Accepted
- Date: 2026-11-29

## Context
Several people and agents edit the same backend for a short, intense period. Style debates
and "works on my machine" environments cost the most time.

## Decision
We will manage Python with uv (`uv.lock` committed, `uv sync --locked` in CI), format and lint
with ruff using a broad rule set from day one, and type-check `app/`, `scripts/` and `tests/`
with `mypy --strict`. Every ignore in `pyproject.toml` carries its reason.

## Alternatives considered
- **pip + requirements.txt**: no lock of transitive versions, slower.
- **Lenient lint, tighten later**: a line never crossed is cheap to hold; one already crossed
  is expensive to win back.

## Consequences
The `ruff_on_edit` hook formats each Python file Claude edits. CI job `python` fails on any
lint, format or type error.
