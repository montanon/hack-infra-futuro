# 0010. Deliver a swarm issue as a stack of pull requests, one layer per task
- Status: Accepted
- Date: 2026-12-02
- Linear: none yet (the Linear MCP was not signed in when this was written)

## Context
ADR-0009 builds an L issue with a planner and two or three workers, then merges every worker
branch into one integration branch and opens a single pull request. That PR holds the whole
issue, and review (two lenses and a person) is the bottleneck ADR-0009 already names.

GitHub supports stacked pull requests natively: public preview on 2026-07-30, generally
available on all github.com plans on 2026-10-06 (`.agents/skills/corpus/stack/gh-stack.md`).
A stack is a chain of PRs in one repository; the bottom one targets `main`, each one above
targets the branch below, and each shows only its own diff. Branch protection, CODEOWNERS and
the CI that runs for PRs to `main` apply to every layer. Merging a layer lands it with every
layer below; the layers above are rebased and retargeted. The `gh stack` CLI extension
(`github/gh-stack`) builds stacks from existing branches (`gh stack link`, bottom to top).

What we do not know yet: how the flow behaves on a real L issue at the hackathon, and whether
auto-merge for stacks (still rolling out at GA) will matter.

## Decision
We will deliver each swarm issue as one stack: one layer, and one small PR, per worker task,
ordered by the plan. The planner orders the layers (dependencies first, the task that defines
contracts lowest), gives every task its own acceptance-test files, and assigns each shared-file
change to exactly one layer, so that every layer passes `make check` with only the layers below
it. Workers are unchanged: they work on `swarm/<issue>-<task>` and never push or open PRs.
The planner rebases the worker branches into layers, links them with `gh stack link`, and runs
the review lenses per layer. The lower PRs say `Part of <issue>`; the top one says
`Fixes <issue>`. A person merges the stack; agents never run `gh stack merge`
(`.agents/hooks/bash_guard.py` blocks it). S and M issues keep one branch and one PR.

## Alternatives considered
- **One PR per issue (the status quo of ADR-0009)**: simplest, but every swarm PR is the size of
  the whole issue, which is what makes review slow.
- **One Linear issue per task**: small PRs too, but it moves the planner's split into Linear,
  duplicates decisions across issues, and loses the ordering a stack keeps.
- **Stacks built by hand** (PRs based on each other, retargeted manually): works without the
  extension, but every merge of a lower layer needs a manual rebase and retarget of the rest.

## Consequences
Easier: each layer is reviewed alone, by a lens and by a person; a bad layer is fixed without
reopening the others; the lower layers can merge while the top is still in review.

Harder: every layer must be green on its own, so acceptance tests are split per task; the
planner owns the cascading rebase after a fix in a lower layer (`gh stack rebase --upstack`);
generated files and Alembic heads must be right in every layer, not only the top one; each
person needs the `gh-stack` extension.

Enforced by: `.agents/hooks/bash_guard.py` and the `ask` rules in `.claude/settings.json`
(no agent merges a stack), `bash .agents/scripts/pr.sh ready-stack N` (every layer passes the
hand-over gate) and the CI that runs on every layer's PR.
