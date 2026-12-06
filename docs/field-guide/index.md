# Field guide

Short, hard-won notes every agent reads at session start (Claude Code and Devin CLI through a
`SessionStart` hook, Kiro through `.kiro/steering/`, others through `AGENTS.md` §1). At most
60 lines, checked by `scripts/checks/field_guide_check.py`. Agents propose entries in their
handoff; a human approves them in a PR. One line each: the trap, then what to do.

## Generated files
- `apps/platform/web/openapi.json` and `apps/platform/web/src/api/schema.gen.ts` conflict on almost every parallel merge:
  never resolve them by hand; take either side, then `make gen-api` and commit.
- Two PRs that each add an Alembic migration leave two heads: the second to merge
  regenerates its migration on top of its base branch (`make migration m="..."`), then `make check-migrations`.
- `apps/platform/api/platform_api/services/seia_fsm_gen.py` is generated from `formal/lean/`: on a conflict or a rule change,
  edit the Lean table, then `make gen-fsm` (needs elan); never set a case's state outside it (ADR-0018).

## Running things
- After any `<person> -> dev` release, every other personal branch is behind `dev`: run
  `make sync-status` (Claude Code and Devin get it at session start) and follow its command.
- `ModuleNotFoundError: No module named 'app'` from a script: run it as a module,
  `uv run python -m scripts.<name>`.
- A new worktree has no `.env` and no `node_modules`: Claude Code copies what
  `.worktreeinclude` lists; otherwise `cp ../<main checkout>/.env .` and `cd apps/platform/web && npm ci`.
- Inside a worktree, `HEAD` is that worktree's checkout: resolve refs to SHAs before entering it.

## Language models
- Every model call goes through `platform_api.services.llm` (ADR-0026): `velum_agent(settings, client,
  OutputType, instructions)` on Velum's Inkling; never build an OpenAI/Pydantic AI client elsewhere.
- In a route take `VelumSettingsDep` and `VelumClientDep` (`platform_api.api.llm`): the app owns the
  client and maps model failures to 503/502. A missing `PLATFORM_VELUM_API_KEY` is a 503, not a crash.
- Each person has their own key (participant platform, Cupones → Velum Labs) in their own `.env`;
  tests never call the network, live checks run with `HIF_LIVE_LLM=1`.

## Swarm
- Workers branch from the commit that holds their task's failing acceptance tests, not from the personal branch.
- A subagent worktree can start at an old commit: hand workers a full SHA, and they check
  `git rev-parse HEAD` against it before editing.
- A worker that relaxes a gate (mypy override, ESLint rule, `noqa`) to reach green: undo it
  and fix the code; write acceptance tests that already pass `make lint`.
- A stack needs linear history: never `pr.sh sync` or `git merge origin/<base>` into a layer;
  `gh stack rebase`, then `make gen-api` and `make check-migrations` on every layer it touched.
- A file over 400 lines fails `scripts/checks/megafile_check.py`: split it into modules
  instead of adding it to the allowlist.
- Cite decisions as `ADR-NNNN` in code comments; `scripts/checks/decision_refs_check.py`
  fails when the ADR is missing or superseded, so the next person sees the change.

More known issues: `.agents/skills/corpus/stack/pitfalls.md`.
