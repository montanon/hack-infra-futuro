---
name: ship
description: Bring a pull request to the hand-over gate (current with its base, all checks green, every review thread resolved) and report READY, without merging. Use after opening a PR, when CI fails, when review comments arrive, or when asked "is it ready?".
---

# Ship a PR to READY

A human merges. Claude's job ends at a passing gate. The hooks enforce both: merges into
`main` are blocked (`bash_guard.py`), and a message that calls a PR "ready" without a passing
gate this turn is sent back (`ready_claim_gate.py`).

## Loop

1. `bash .agents/scripts/pr.sh ready N` prints the state: conflicts, commits behind, failing
   checks, unresolved threads.
2. **Behind its base or conflicting**: `bash .agents/scripts/pr.sh sync N`; for a conflict,
   `git fetch origin && git merge origin/<base>` (the person's branch, `git config hif.person`, for a feature PR; ADR-0013), resolve, run `make check`, push.
   Migrations after a merge: `make check-migrations` (one head).
   **A layer of a stack** (its base is not `main`, `dev` or a personal branch, or another PR is based on it): never
   `pr.sh sync` or `git merge`, which break the stack's linear history. Use `gh stack sync`,
   or `gh stack rebase` for a conflict, then `gh stack push`; regenerate `make gen-api` and
   check migrations on every layer the rebase touched. The gate for a stack is
   `bash .agents/scripts/pr.sh ready-stack <top PR>`.
3. **Failing check**: read the log (`gh run view --log-failed`), reproduce locally, fix,
   push. Never re-run a red job hoping it turns green without a reason.
4. **Review threads**: `bash .agents/scripts/pr.sh threads N`. For each: fix it (red-first
   if it reports a bug) or answer why not, then
   `bash .agents/scripts/pr.sh reply-resolve N THREAD_ID "Fixed in <sha>: ..."`.
5. Still a draft? `gh pr ready N` once the work is complete (ADR-0015); a draft never passes.
   Repeat until `pr.sh ready N` prints `READY #N`.
6. Report: `READY #N`, the PR link, and one line per thing that changed since the last
   report. Comment the hand-over on the Linear issue and move it to in-review if it is not
   there yet.

## Rules

- Never `gh pr merge` or `gh stack merge`, never push to `main`, `dev` or a personal branch, never force-push a shared branch.
- "Ready" means `pr.sh ready` printed READY in this turn. Anything else is "not ready yet",
  with the list of what is open.
