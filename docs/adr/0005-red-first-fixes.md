# 0005. Prove every fix with a test that failed first
- Status: Accepted
- Date: 2026-11-29

## Context
A test written after a fix tends to assert what the code now does, so it passes whether or
not it captures the bug. Agents are especially prone to this.

## Decision
We will fix bugs red-first: write the test that reproduces the bug, see it fail on the
current code, then fix until it passes. Fix branches are named `fix/...`.

## Alternatives considered
- **Reviewer judgement only**: does not scale to agent throughput.

## Consequences
CI job `red-first` runs on `fix/*` branches: it checks out the merge base, applies only the
branch's test files, and requires them to fail there (`scripts/checks/red_first.py`). The
`red-test-fix` skill walks through it.
