---
name: swarm
description: Build one Linear issue with a small agent swarm, with an Opus planner that decides and writes the acceptance tests, Sonnet workers in separate worktrees, two read-only review lenses and a neutral reconciler for merge conflicts, delivered as a stack of PRs (one layer per task), then hand over with `ship`. Use for L issues, or when asked to "use the swarm", "parallelise this issue" or "run workers". S and M issues use `implement-issue` instead.
---

# Build an issue with a swarm

The idea comes from Cursor's "Agent swarms and the new economics of models" (2026): a capable
model plans and decides, cheaper models carry out explicit instructions, and the harness
around them matters more than the model mix. Here it is scaled down to three people, each
running their own small swarm on one issue. ADR 0009 records the decision; ADR 0010 makes the
result a stack of small PRs, one layer per task, instead of one large PR. How stacks behave:
`.agents/skills/corpus/stack/gh-stack.md`.

| Role | Definition | Model | Edits code |
|---|---|---|---|
| Planner | your main session + `.agents/agents/swarm-planner.md` | opus | no (writes acceptance tests only) |
| Worker | `.agents/agents/swarm-worker.md` | sonnet | yes, only its task's files |
| Reconciler | `.agents/agents/swarm-reconciler.md` | sonnet | only to resolve a conflict |
| Review lens: diff | `.agents/agents/review-diff.md` | sonnet | no |
| Review lens: codebase | `.agents/agents/review-codebase.md` | opus | no |

## Rules

1. One issue, one stack: one layer (branch `feat/<issue>-<k>-<task>`, one PR) per task, in the
   plan's order. Workers use their own branches `swarm/<issue>-<task>`; the planner turns
   them into layers. Every layer passes `make check` with only the layers below it.
2. One file, one writer: no file is in two workers' tasks.
3. The acceptance tests come first, written by the planner and failing, before any worker
   starts. They are how "done" is decided.
4. The planner decides; workers carry out. A worker that finds an ambiguity stops and reports.
5. Size decides the swarm, measured in agent time (one Sonnet agent working alone). Only L
   issues use it:
   - **S**: under ~20 minutes, at most ~3 files in one layer. One agent (`implement-issue`).
   - **M**: ~20-60 minutes, possibly across layers (UI, API, DB). One agent
     (`implement-issue`).
   - **L**: over ~60 minutes, with 2 or 3 disjoint sets of files. The swarm, 2-3 workers;
     if it does not split into disjoint sets, split the issue instead.
6. No central integrator: you build the stack from your own workers' branches; the reconciler
   only runs when a rebase conflicts. Only you run `gh stack`; workers never push.
7. Three attempts: a worker that hits the same error three times stops; you reassign or ask
   the human.
8. Reviewers do not edit. Fixes go to a worker, at most two rounds; what is left goes in
   the PR body for the human.
9. Memory is approved by humans: workers propose field-guide notes in their handoff; you add
   the ones worth keeping to `docs/field-guide/index.md` in the PR. No agent edits
   `AGENTS.md` on its own initiative.
10. Generated files are regenerated, never merged by hand (`make gen-api`, `make migration`),
    in every layer that changes the API or the models.
11. Agents never run `gh stack merge` (blocked by `bash_guard.py`), nor `unstack` or `modify`
    on a stack they did not build. A person merges the stack.

## Steps

1. **Load the issue** as in `implement-issue` (Linear `get_issue`, move to In Progress, assign,
   comment `Started: swarm for <person>`, ADR-0015). Post the plan's tasks on the issue once
   approved, and comment each worker's handoff status as it arrives.
   `git fetch origin` and note the base: the SHA of `origin/<person>`, where `<person>` is `git config hif.person` (ADR-0013).
2. **Plan.** Run `swarm-planner` with the issue text. Show the plan to the human (size,
   decisions, layers, tasks, shared files) and get a yes. If it is S or M, switch to
   `implement-issue`.
3. **Write the acceptance tests per task**: for each task, create `swarm/<issue>-<task>-tests`
   from the base (or from the tip of the task it `depends on`), commit that task's failing
   tests there and see them fail on their assertions only: `make lint` (lint and types,
   backend and web) passes on them. Each worker branches `swarm/<issue>-<task>`
   from its own test commit.
4. **Run the workers** in parallel, one per task, each with: the task block from the plan,
   the decisions section, its test commit as a full SHA (`git rev-parse swarm/<issue>-<task>-tests`,
   never a branch name: a new worktree may start at an older commit), and the handoff format
   below. See "Per platform".
   A task that `depends on` another starts once that one's handoff is `done`.
5. **Read every handoff.** `blocked` or `partial` → answer the question or re-plan that task.
   Out-of-scope findings → new Linear issues (rule 9 of `AGENTS.md`), not fixes here.
6. **Build the stack**, bottom layer first, in the plan's layer order:

   ```bash
   git switch -c feat/<issue>-1-<task> swarm/<issue>-<task>              # layer 1 sits on the base
   git switch -c feat/<issue>-2-<task> swarm/<issue>-<task>
   git rebase --onto feat/<issue>-1-<task> <base> feat/<issue>-2-<task>   # layer 2 on layer 1
   ```

   A task that `depends on` the layer below already starts from it: skip its rebase. On each
   layer, make the shared-file changes the plan gives it (router registration, `make gen-api`,
   `make migration`) and commit them there. A rebase conflict → run `swarm-reconciler` on that
   layer with both tasks and handoffs.
7. **Verify every layer yourself**: on each layer branch, bottom up, run its acceptance tests
   and `make check-fast`; on the top layer, `make check`. Do not rely on the handoffs.
   Check that no layer relaxed a gate:
   `git diff <base> feat/<issue>-<n>-<task> -- pyproject.toml apps/platform/web/eslint.config.js apps/platform/web/tsconfig.json Makefile .github`
   prints nothing, and `git diff <base> feat/<issue>-<n>-<task> | grep -E '^\+.*(noqa|type: ignore|eslint-disable)'`
   finds nothing the plan asked for. Undo any you find and fix the code instead.
8. **Review**: one `review-diff` per layer (base: the layer below; for layer 1, the base SHA)
   and one `review-codebase` on the top layer, all in parallel. Keep findings with a real
   failure scenario; send each to the worker of that layer, on the layer branch; then cascade
   with `gh stack rebase --upstack` from that layer. Repeat at most twice.
9. **Hand over** with `ship`:

   ```bash
   gh stack link --base "$(git config hif.person)" --open feat/<issue>-1-<task> feat/<issue>-2-<task>   # bottom to top
   gh pr edit <layer PR> --title "<ISSUE>: <task> (k/n)" --body-file <body>
   bash .agents/scripts/pr.sh ready-stack <top PR>
   ```

   Lower PRs start with `Part of <issue-id>`; the top PR starts with `Fixes <issue-id>` and
   lists the decisions, remaining review findings and field-guide additions. Comment the top
   PR on the issue and move it to In Review. A person merges the stack once `ready-stack`
   prints `READY` for every layer; agents never merge. After a later fix in a lower layer,
   update the rest with `gh stack rebase --upstack` and `gh stack push`, never `pr.sh sync`.

## Per platform

- **Claude Code.** Put the main session on Opus (`/model opus`) and run `swarm-planner` with
  the Agent tool. Start the workers with the Agent tool, `subagent_type: swarm-worker`,
  `isolation: "worktree"`, several in one message so they run in parallel. Subagents cannot
  start subagents, so your session dispatches everyone. `.worktreeinclude` copies the
  git-ignored files a worktree needs. The worktrees live in `.claude/worktrees/`
  (git-ignored); remove leftovers with `git worktree prune` after step 6.
- **Devin CLI.** The same files are read from `.agents/agents/`. Devin subagents share your
  checkout (no worktree of their own), so create one per worker before starting it:
  `git worktree add ../wt-<issue>-<task> swarm/<issue>-<task>-tests`, then
  `cp .env ../wt-<issue>-<task>/ && (cd ../wt-<issue>-<task>/web && npm ci)`. Give each worker
  its worktree path and tell it to `cd` there first and work only inside it. Start them as
  background subagents so they run in parallel. Remove the worktrees after step 6
  (`git worktree remove ../wt-<issue>-<task>`).
- **Kiro.** Use the generated agents in `.kiro/agents/` (`make sync-agents`) with the
  `subagent` tool; they run in parallel. Kiro's model ids are mapped in
  `scripts/sync_agents.py`.
- **Devin cloud.** The coordinator session starts one managed Devin per task, on the Lite
  tier, with the task block as its prompt and `handoff.schema.json` as structured output.
  Each child runs in its own VM and pushes its `swarm/` branch; build the stack as in step 6.

## Worker handoff

Every worker ends with this report. Every section stays, with "None" when empty, so a skipped
section is visible. The JSON form is [handoff.schema.json](handoff.schema.json).

```markdown
## Handoff: <task-id>: <done | partial | blocked | failed>
**Branch/commit:** `swarm/<issue>-<task>` @ `<sha>` (base: `<sha>`)
**Summary:** one sentence.
### Changes
- `path/file.py`: what and why, one line per file
### Verification
- `uv run pytest tests/test_x.py -q`: 12 passed
- Not run: <what>, because <why>
### Assumptions and implicit decisions
### Deviations from the instructions
### Out-of-scope findings
### Risks (including shared files touched)
### Next actions for the planner
### Proposed field-guide note
```

The format draws on Cursor's worker handoffs (notes, concerns, deviations), Devin's
structured output (a small flat schema with a status), Codex's verifiable evidence (commands
and results), and the I-PASS clinical handoff, where the receiver re-checks rather than
trusting the report (step 7).
