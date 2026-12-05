---
name: red-test-fix
description: Fix a bug red-first, by reproducing it with a failing test before touching the code, then fixing until the test passes, with the evidence in the PR. Use for any bug, regression, failing behaviour or "this is broken" report.
---

# Red-first bug fix

The order is the point. A test written after the fix usually asserts what the code now does,
so it would have passed before the fix too, and it proves nothing. CI enforces the order on
`fix/*` branches (`scripts/checks/red_first.py`).

## Steps

1. **Reproduce by hand** (or from the Linear issue's steps). Write down the input, the actual
   result and the expected result.
2. **Branch**: `git switch -c fix/team-123-slug origin/$(git config hif.person)` (the `fix/` prefix is what makes CI
   run the red-first check; label the PR `bug` too).
3. **Write the test** at the lowest layer that shows the bug (service before API, API before
   UI). Name it as the expected behaviour: `test_blank_name_is_rejected`.
4. **Run it and watch it fail** for the right reason:

   ```bash
   uv run pytest tests/test_items.py::test_blank_name_is_rejected -q
   ```

   The failure must be the bug (a wrong value, a wrong status), not an import error or a typo.
   If it passes, the test does not capture the bug: change the test, not the code.
5. **Commit the red test on its own**: `git commit -m "test: reproduce TEAM-123 (red)"`.
   Then push and open a **draft** PR against the person's branch, and comment `Started:` on
   the issue (ADR-0014): `gh pr create --draft --base "$(git config hif.person)" --label bug --title "TEAM-123: <what is fixed>" --body "Fixes TEAM-123"`.
6. **Fix** the smallest thing that makes it pass. Run the test, then `make check`.
7. **Commit the fix**: `git commit -m "fix: <what> (TEAM-123)"`.
8. **PR body**: paste the failing output from step 4 under "Red-first evidence".
9. Run the CI check locally if you want certainty:

   ```bash
   uv run python -m scripts.checks.red_first --base origin/$(git config hif.person)
   ```

## Rules

- Never change a test and the code it tests in the same step.
- Never mark a test `xfail`/`skip` to get green; fix it or open a Linear issue.
- If the bug cannot be reproduced in a test (timing, an external system), say so in the PR
  and add a TLA+ model or a log assertion instead.
