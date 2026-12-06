---
trigger: glob
globs:
  - "tests/**"
  - "apps/platform/web/src/**/*.test.ts"
  - "apps/platform/web/src/**/*.test.tsx"
---
<!-- Generated from .agents/rules/testing.md by `make sync-agents`. Edit the source. -->
# Testing rules

1. **Red first for every fix** (ADR 0005): write the test that reproduces the bug, run it, see
   it FAIL for the right reason, then fix. Fix branches are `fix/...`; CI re-runs your new
   tests on the code before the fix and fails if they pass there. Skill: `red-test-fix`.
2. Test behaviour through the public surface (HTTP client, service function, rendered UI),
   not private helpers. One behaviour per test, named as a sentence.
3. **No live network** in tests. Stub external APIs at the client boundary.
4. Python fixtures live in `tests/conftest.py` (`session`: one rolled-back transaction on the
   Postgres test database `hif_test`) and `tests/<app>/conftest.py` (`client`). Start the
   database with `make db`. Do not define a second database fixture layer.
5. Frontend: Testing Library queries by role or text, as a user would. Cover the loading,
   error and empty states, not just the happy path.
6. Run what you changed first (`uv run pytest tests/platform/test_items.py -q`, `npx vitest run path`),
   then `make check` before you push.
7. A flaky test is a bug: fix it or delete it with a Linear issue, never retry it into green.
