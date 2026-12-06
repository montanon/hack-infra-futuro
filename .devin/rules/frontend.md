---
trigger: glob
globs:
  - "apps/platform/web/**"
---
<!-- Generated from .agents/rules/frontend.md by `make sync-agents`. Edit the source. -->
# Frontend rules

1. **HTTP only through `src/api/client.ts`**, which is typed from the backend's OpenAPI
   schema. ESLint rejects `fetch()` anywhere else. Never hand-write an API type.
2. **Three states, three screens**: loading, error and empty are distinct. An API failure must
   never render as an empty list. Model state as a discriminated union (see `ItemList.tsx`).
3. Strict TypeScript: no `any`, no non-null `!` outside tests, exhaustive `switch` on unions.
4. Components stay under 300 lines and complexity 10 (lint errors). Split by responsibility.
5. Data loading is passed in or lives in a hook, so components are testable without a server.
6. Import with the `@/` alias; type-only imports use `import type`.
7. Before pushing: `npm run lint && npm run typecheck && npm test` in the app's web folder
   (`apps/platform/web`), or `make check`.
