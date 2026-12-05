---
name: handoff
description: Write a session hand-off so another person or agent can resume the work cold, with state, open PRs and issues, decisions, next steps and traps. Use at the end of a working session, before a shift change, or when asked to "hand off", "write a summary for the next person" or "save where we are".
---

# Hand off a session

## Steps

1. Gather the state:
   - `git status`, `git log --oneline origin/$(git config hif.person)..HEAD`, `git branch -vv`
   - `gh pr list --author @me --state open`, and `bash .agents/scripts/pr.sh ready N` for each
   - Linear: the issues touched this session (`list_issues` assigned to me, recently updated)
2. Write `docs/handoffs/YYYY-MM-DD_<topic>.md`:

   ```markdown
   # Hand-off: <topic> (YYYY-MM-DD HH:MM)
   ## State
   Branch, last commit, what works, what is half-done.
   ## Open PRs and issues
   | PR / issue | State | What is left |
   ## Decisions made
   With links to ADRs or comments.
   ## Next steps
   1. The very next command to run.
   ## Traps
   What surprised you; what not to try again and why.
   ```

3. Comment the hand-off link on each Linear issue still in progress (`save_comment`).
4. Commit it on the working branch or in its own PR. Never include secrets or personal data.
