# Review guidelines

For automated reviewers (Devin Review reads this file; Codex reads the `Code Review Rules`
section of `AGENTS.md`, which points here) and people. The full checklist is the
`review-pr` skill in `.agents/skills/review-pr/SKILL.md`; the rules are in `AGENTS.md`.

In order:

1. **Acceptance criteria** of the linked Linear issue (`Fixes HIF-NN` in the PR body),
   including error and empty cases.
2. **Edge cases**: empty input, duplicates, retries, concurrent requests, timezones, limits.
3. **Tests**: each behaviour has a test that would fail without the change; a `fix/*` branch
   shows red-first evidence (ADR 0005).
4. **Contracts**: a model change ships a migration (one Alembic head); an API change ships
   regenerated `apps/<app>/web/openapi.json` and `apps/<app>/web/src/api/schema.gen.ts` (ADR 0004); a decision
   that is expensive to reverse has an ADR.
5. **Layers** (ADR 0003): per app, `apps/<app>/api`: api → services → `packages/db`; the apps
   never import each other; frontend HTTP only in `apps/<app>/web/src/api/`.
6. **Parallel work**: the same concept implemented twice in different ways, or calls to
   functions and endpoints that do not exist yet (agents in parallel assume APIs).
7. **SEIA kernel** (ADR-0018; planned, not built yet): a case's state changes only through the
   kernel machine; while its Python is generated from Lean, it is never edited by hand (the
   change belongs in the Lean table); a new or changed transition cites its legal article.
8. **Security**: no secrets, tokens, internal URLs or personal data; the repository is public.

Each finding: what is wrong, a concrete failure scenario, a suggested fix. Skip style and
formatting; ruff, ESLint and Prettier enforce them. A finding without a failure scenario is
an opinion: leave it out.
