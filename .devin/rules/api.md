---
trigger: glob
globs:
  - "apps/platform/api/platform_api/api/**"
---
<!-- Generated from .agents/rules/api.md by `make sync-agents`. Edit the source. -->
# API rules

1. Every route declares a response model (return annotation) and an `operation_id`: the
   frontend client and its generated types are built from them.
2. After any change to a route, schema or status code: `make gen-api`, and commit
   `apps/platform/web/openapi.json` and `apps/platform/web/src/api/schema.gen.ts` with the change. CI fails on drift.
3. Status codes: 201 for creates, 204 for deletes with no body, 404 for a missing resource,
   409 for a conflict, 422 for a business-rule violation. Never 200 with `{"error": ...}`.
4. Validate at the edge with Pydantic (`Field(min_length=...)`); business rules stay in services.
5. Paginate every list endpoint (`limit` with an upper bound).
6. Endpoints that move money or call an external system take an idempotency key, so a retry
   is safe (see `specs/webhook_idempotency/`).
7. A route that runs an agent takes `VelumSettingsDep` and `VelumClientDep` from
   `platform_api.api.llm` and builds the agent with `velum_agent`; it does not catch model errors
   (the app maps them to 503/502) and never opens its own HTTP client (ADR-0026).
