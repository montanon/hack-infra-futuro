# 0004. Generate the frontend's API types from the backend's OpenAPI schema
- Status: Accepted
- Date: 2026-11-29

## Context
A hand-written TypeScript copy of the API drifts from the backend within hours, and the
mismatch only shows at runtime, usually during the demo.

## Decision
We will export the FastAPI schema to `web/openapi.json` (`scripts/export_openapi.py`) and
generate `web/src/api/schema.gen.ts` with openapi-typescript. Both files are committed. All
HTTP calls go through the typed client in `web/src/api/`.

## Alternatives considered
- **Hand-written types**: drift.
- **Generate at build time only**: the diff would not show in review.

## Consequences
CI job `contracts` regenerates both files and fails on any diff (`make gen-api` fixes it).
ESLint rejects `fetch()` outside `web/src/api/`.
