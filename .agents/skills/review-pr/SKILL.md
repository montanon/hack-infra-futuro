---
name: review-pr
description: Review a pull request for correctness, tests, contracts and the repo's rules, and leave findings as review comments. Use when asked to review a PR, check a teammate's or agent's work, or before handing a PR over.
---

# Review a PR

Read the diff as the person who will be paged when it breaks.

## Steps

1. Load it: `gh pr view N --json title,body,headRefName,files` and `gh pr diff N`.
   Read the Linear issue it fixes (`get_issue`): review against its acceptance criteria.
2. **Correctness first**, in this order:
   - Does it do what the acceptance criteria say, including the error and empty cases?
   - Edge cases: empty input, duplicates, retries, concurrent requests, timezones, limits.
   - Data: does a model change ship with a migration? Is uniqueness a DB constraint?
   - Money or external calls: idempotency key? What happens on timeout and retry?
3. **Tests**: does each behaviour have a test that would fail without the change? For a
   `fix/*` branch, is there red-first evidence?
4. **Contracts**: API changes regenerated the frontend types; ADR written for a hard-to-
   reverse decision; no secrets, tokens or internal URLs in the diff.
5. **Rules** in `.agents/rules/` for the touched paths.
6. Leave findings as review comments on the lines (`gh pr review N --comment -b ...` or
   line comments via `gh api`). Each finding: what is wrong, a concrete failure scenario,
   a suggested fix. Mark nits as nits.
7. Summarise: blocking findings first, then nits. Do not approve your own work.

## Rules

- A finding without a failure scenario is an opinion: either find the scenario or drop it.
- Do not restyle code the linters accept.
