# hack-infra-futuro

[![CI](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml/badge.svg)](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml)

A starter for teams that build with AI agents: a Python backend, a TypeScript frontend, and the
guardrails that let several agents and people commit to one repository without breaking it.
Built for the Hack Infra Futuro 2026 hackathon (Santiago, 5-6 December).

- **New to the team?** Start with [ONBOARDING.md](ONBOARDING.md).
- **An agent?** Read [AGENTS.md](AGENTS.md).

## Quick start

```bash
make setup              # deps, pre-push hook, .claude/ links, local .env
make db                 # PostgreSQL 18 + PostGIS (Docker Compose)
make migrate            # apply the migrations
make dev-platform-api   # http://localhost:8000/docs
make dev-platform-web   # http://localhost:5173
make dev-citizen-api    # http://localhost:8001/docs
make dev-citizen-web    # http://localhost:5174
make check              # every gate CI runs (needs make db)
```

Requires git, uv, Node 22, the GitHub CLI 2.90+, jq and the `gh-stack` extension
(`gh extension install github/gh-stack`); Docker or Java 11+ for `make tla`.

## Branches and releases

```
feat/* and fix/* (stacks) → ricky | seba | alonso | trini → dev → main → production
```

- Each person works on their own branch ([ADR 0013](docs/adr/0013-personal-branches-feed-dev.md)):
  run `git config hif.person <your-name>` once per clone. Feature branches start from
  `origin/<person>` and their PRs target `<person>`.
- Release your slices with a `<person> → dev` PR; release `dev` with a `dev → main` PR. Both
  are merged with a **merge commit**, by a person, once CI is green.
- After each release to `dev`, merge `dev` back into every personal branch.
- A push to `main` deploys (`.github/workflows/deploy.yml`, through the `DEPLOY_HOOK_URL` secret).

## Swarm stacks

L issues are built by the `swarm` skill and delivered as a stack of PRs, one per worker task
([ADR 0010](docs/adr/0010-swarm-delivers-a-stack.md),
[how stacks behave](.agents/skills/corpus/stack/gh-stack.md)).

**Setup:** nothing to enable on GitHub. On each machine: `gh` 2.90+, the `gh-stack` extension,
Node 22 (also in non-interactive shells, which agents use), and Linear signed in with `/mcp`.

**Each L issue:**
1. Ask your agent to build it with the swarm, and approve the planner's plan.
2. Review the layers once `bash .agents/scripts/pr.sh ready-stack <top PR>` prints `READY` for each.
3. A person merges the top PR (web or `gh stack merge`): one merge lands the whole stack.
   Agents never merge; the hooks block it.

**Still to do:** a dry run on a small L issue before the hackathon. Record what breaks in
`docs/field-guide/index.md`.

## Guardrails

| Guard | What it does |
|---|---|
| Red-first | On `fix/*` branches, CI runs the new tests on the old code: they must fail there |
| API drift | CI regenerates the frontend's API types and fails on any difference |
| Migrations | One Alembic head; upgrade, downgrade, upgrade; models match migrations |
| TLA+ | Each spec passes, and a planted-bug variant must fail (`specs/`) |
| Hooks | Block rewrites of `main`, merges into it and `gh stack merge`; format Python; send back unproven "ready" claims |

## Layout

```
apps/platform/api/   operator API (api → services → db)  apps/platform/web/  its React + Vite frontend
apps/citizen/api/    citizen API                          apps/citizen/web/   its React + Vite frontend
packages/db/         shared models + migrations           compose.yaml        db, APIs and webs
tests/               backend and tooling tests            scripts/            checks and generators
specs/               TLA+ models                          docs/adr/           decisions
.agents/             skills, rules, hooks, corpus (every agent)
```

The `corpus` skill (`.agents/skills/corpus/`) holds the sourced facts about the hackathon,
sponsors, SEIA and this stack.

## License

[MIT](LICENSE).
