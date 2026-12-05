---
name: implement-issue
description: Implement one Linear issue end-to-end, from branch to a pull request with checks green, updating the issue in Linear as it goes. Use when given a Linear issue id (TEAM-123) or asked to "pick up", "build" or "implement" a task.
---

# Implement a Linear issue

## 1. Load the issue

- Linear MCP `get_issue` with the id. Read the description, acceptance criteria, comments
  (`list_comments`) and the parent project. Read the ADRs it names.
- If the acceptance criteria are unclear, ask before writing code.
- **Check the size** (S/M/L in agent time, rule 5 of the `swarm` skill): take it from the issue,
  or estimate it if missing. L: stop here and follow the `swarm` skill instead. S or M: go on.
- Move it to the team's in-progress state (`list_issue_statuses` for the name, then
  `save_issue` with `state`) and assign it to the person you work for.

## 2. Branch

```bash
person=$(git config hif.person)   # ricky, seba, alonso or trini; ask the person if empty (ADR-0013)
git fetch origin && git switch -c feat/TEAM-123-short-slug origin/$person    # features
git switch -c fix/TEAM-123-short-slug origin/$person                          # bugs (red-first CI runs on fix/*)
```

The issue id in the branch name makes Linear link the branch and PR automatically. Do **not** use
Linear's suggested branch name as is (`user/hif-23-...`): red-first CI only runs on `fix/*`
branches (or PRs labelled `bug`). Keep the id, change the prefix: `fix/hif-23-short-slug`.

Before the first push, check the pre-push hook is installed: `git config core.hooksPath` must
print `.githooks`. If it prints nothing, run `make setup`.

## 3. Plan in three lines

Which layers change, which tests prove it, and whether a decision is expensive to reverse
(then write an ADR first: skill `adr`). If the flow involves retries, duplicates or
concurrency on money or state, consider a TLA+ model (skill `tla-spec`). If no code, ADR or
corpus entry here shows how to do it (a new kind of feature, a sponsor API, a SEIA rule), run
`research-first` before writing code and put its brief on the Linear issue.

**Announce the work** (ADR-0015): comment on the issue (`save_comment`)
`Started: <agent> for <person>, branch <branch>` and these three lines.

## 4. Build test-first

- For each acceptance criterion: write the test, see it fail, make it pass.
- For a bug, follow `red-test-fix` exactly.
- Backend change to the API → `make gen-api` and commit the regenerated frontend types.
- Model change → `make migration m="..."`, read the migration, run `make check-migrations`.

**Open a draft PR after your first commit** (usually the first failing test), so the team can
see the work (ADR-0015):

```bash
git push -u origin HEAD
gh pr create --draft --base "$person" --title "TEAM-123: <what changes>" --body "Fixes TEAM-123"
```

## 5. Verify

```bash
make check    # lint, types, tests, contracts: the same gates as CI
```

Fix everything it reports. Do not weaken a rule to pass it; if a rule is wrong, say so in
the PR and propose an ADR.

## 6. Fill in the PR

The draft PR you opened in step 4 already exists: write its body now, and keep it a draft until
hand-over (`ship` turns it ready).

```bash
git push
gh pr edit --title "TEAM-123: <what changed>" --body-file <(cat <<'MD'
Fixes TEAM-123

## What
## Why
## How it was verified
- [ ] make check green
- [ ] Red-first evidence (bugs): the failing test output before the fix
MD
)
```

Comment on the issue (`save_comment`) what is done and what is left.

## 7. Review with a clean pair of eyes

Every change gets an independent lens before a human sees it, whatever its size (ADR-0012):
you wrote it, so you cannot review it. Run the `review-diff` subagent with the base, the
branch and the issue's acceptance criteria; it reads only the diff and never edits.

A subagent is stateless and sees nothing of your session, so the prompt carries the work:
the acceptance criteria in full, the files to read, and what you already know is risky. Under
Devin CLI it also has **no shell** (only read and search, whatever the agent file's `tools`
line says, verified 2026-12-04), so **paste the diff and the changed paths into the prompt**
rather than telling it to run `git diff`.

For each finding: fix it (red-first if it reports a bug) or write in the PR body why not.
A disagreement you cannot settle goes to the human, not round in circles.

## 8. Hand over

Run `ship` to bring the PR to the ready gate. Never merge it yourself.
