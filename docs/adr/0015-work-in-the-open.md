# 0015. Work in the open: every agent announces its work as a draft PR and on its Linear issue
- Status: Accepted
- Date: 2026-12-05
- Linear: none (decided at repository setup)

## Context
Three people each run several agents at once (ADR-0013). Without a shared record, nobody
knows what the others' agents are doing until a PR shows up ready, two agents can pick the
same issue, and a person cannot tell whether an agent is stuck. Linear holds the issues but
not what an agent did a minute ago; GitHub only shows a branch once it has a PR.

## Decision
We will make every agent's work visible from the moment it starts, in two places everyone
can see:
1. **Linear**: before writing code the agent moves its issue to In Progress, assigns it to the
   person it works for, and comments `Started: <agent> for <person>, branch <branch>` with its
   three-line plan. It comments again when it opens the PR, when it is blocked, and when it
   hands over.
2. **GitHub**: right after its first commit the agent pushes and opens a **draft** PR against
   the person's branch, with `Fixes HIF-NN`. It turns the PR ready (`gh pr ready N`) only at
   hand-over; `pr.sh ready` refuses a draft.

`make who` (`.agents/hooks/team_activity.py`) lists the open PRs grouped by person; the same
script runs as a SessionStart hook, so every new agent session sees the others' work before it
picks any.

## Alternatives considered
- **A status file in the repository**: every update would be a commit, and parallel updates
  would conflict.
- **A chat channel the agents post to**: needs a bot token per agent and is not linked to
  the code; Linear and GitHub already are.
- **Linear only**: issue states are coarse, and an agent's branch stays invisible until a PR.

## Consequences
- Draft PRs run CI early, so problems show up while the work is small.
- More PRs are open at once; `make who` and the hook keep them readable by person.
- `pr.sh ready` fails on a draft (`tests/repo/test_pr_sh.py`); the hook never blocks a session
  and stays silent without `gh` (`tests/repo/test_team_activity.py`).
- The Linear comments are a rule, not a check: review (`review-pr`) watches for issues worked
  on without them.
