# 0007. Model concurrency and retry protocols in TLA+, when they carry risk
- Status: Accepted
- Date: 2026-11-29

## Context
Agents that act on real systems (payments, webhooks, queues) fail in interleavings: a retry
after a timeout, a duplicated webhook, two workers on one job. Unit tests rarely reach those
orders; a model checker explores all of them.

## Decision
We will write a small TLA+ spec, checked with TLC, for any flow where duplicated, reordered or
concurrent events could break an invariant that matters (charge once, fulfil once). Specs live
in `specs/`. It is optional for everything else. Lean proofs are out of scope for this repo.

## Alternatives considered
- **Lean or another proof assistant**: stronger guarantees, but days of work, not hours.
- **No formal model**: fine for CRUD, risky for money and state machines.

## Consequences
CI job `tla` runs TLC on every spec when `specs/` changes. Each spec ships with a buggy
variant whose counterexample is checked too, so the model is shown to catch the bug it
guards against. Skill: `tla-spec`.
