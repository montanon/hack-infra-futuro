# 0013. Give each person a branch of their own; it feeds `dev` through a release PR
- Status: Accepted
- Date: 2026-12-05
- Linear: none (decided at repository setup)

## Context
Three people (Ricky, Seba and Alonso) build at once during the hackathon, each with agents that
open stacks of PRs. Under ADR-0011 every stack sat directly on `dev`, so one person's half-done
stack and another's finished work met in `dev` at the same time, and `dev` was rarely demoable.
Each person wants to land small slices often, in their own lane, and release them to `dev` as a
unit.

## Decision
We will keep a long-lived branch per person: `ricky`, `seba` and `alonso`. A person's feature,
fix and docs branches start from `origin/<person>`, and their PRs (and the bottom layer of a
stack) target `<person>`. A person releases to `dev` with a `<person> → dev` PR, and `dev`
reaches `main` with a `dev → main` PR, as in ADR-0011. Both release PRs are merged by a person
with a **merge commit** (never squash or rebase), so the personal branch keeps sharing history
with `dev`. After each release to `dev`, every personal branch merges `dev` back in
(`bash .agents/scripts/pr.sh sync` on an open release PR, or `git merge origin/dev`).

Each clone records whose branch it works on: `git config hif.person <name>`. Agents read it and
ask the person when it is empty.

## Alternatives considered
- **Stacks straight on `dev` (ADR-0011 as it was)**: one hop fewer, but every merge lands in the
  shared branch at once.
- **Personal prefixes only (`seba/feat-x`) with no long-lived branch**: no syncing, but no lane to
  collect several slices before they reach `dev`.

## Consequences
- Skills, `AGENTS.md` and `ONBOARDING.md` say `origin/<person>`; ADR-0011's `dev → main` rule
  still holds.
- `pr.sh` treats the personal branches as trunks: a `<person> → dev` PR is never a stack layer,
  and `ready-stack` stops at it (`tests/repo/test_pr_sh.py`).
- `bash_guard.py` refuses destructive pushes to the personal branches as it does for `main` and
  `dev` (`tests/repo/test_claude_hooks.py`); a GitHub ruleset blocks deleting or force-pushing
  them, and the `main` and `dev` rulesets allow merge commits only and require CI.
- The list of people lives in two places, `pr.sh` and `bash_guard.py`; a test keeps them equal.
- Long-lived branches drift: merge `dev` into them after every release, or the next release PR
  conflicts.
