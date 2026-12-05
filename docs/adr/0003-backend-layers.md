# 0003. Layer the backend as api, services, db
- Status: Accepted
- Date: 2026-11-29

## Context
Generated code drifts toward queries in route handlers and HTTP types in business logic,
which makes both untestable in isolation.

## Decision
We will keep three layers under `app/`: `api` (HTTP: parse, call a service, map errors),
`services` (business rules) and `db` (models, sessions, repositories). A layer imports only
the layers below it. Raw SQL is banned outside migrations.

## Alternatives considered
- **Flat modules**: fastest for the first hour, slowest from the fifth.
- **Hexagonal ports and adapters**: more ceremony than the time box allows.

## Consequences
`import-linter` enforces the layer order (`uv run lint-imports`); ruff's banned-API rule
rejects `sqlalchemy.text`.
