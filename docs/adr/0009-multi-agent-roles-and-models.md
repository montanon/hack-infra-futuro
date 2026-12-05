# 0009. Build issues with a planner, workers and review lenses, one model per role
- Status: Accepted
- Date: 2026-12-02

## Context
Three people will build in parallel at the hackathon, each running several coding agents, with
different tools: Claude Code, Devin (CLI and cloud) and Kiro, on their own subscriptions and
with no extra API keys. Until now the repository had rules for one agent per issue but no
roles, no model per role and no way to coordinate several agents on one issue.

Evidence we relied on:
- Cursor, "Agent swarms and the new economics of models" (2026): a frontier planner with
  cheap workers reached the same quality as a frontier model everywhere, at a fraction of the
  cost (1,339 versus 10,565 in the article's units). The harness (shared decision documents,
  a neutral merge agent, blocking oversized files, uncorrelated review lenses, a field guide
  injected at start) mattered more than the model mix.
- Cognition, "Multi-agents: what's actually working" (2026): parallel writers without a
  strong test oracle produce conflicting implicit decisions; clean-context reviewers pay off.
- Anthropic's Claude Code guidance and Addy Osmani: 3-5 concurrent agents, one writer per
  file, short human-written instructions; review is the bottleneck.

What we do not know: how well each tool honours every field of the shared agent files, and
the exact model ids Kiro accepts on each plan.

## Decision
We will build L issues with the `swarm` skill. The main session plans on Opus with the
`swarm-planner` subagent, writes the acceptance tests first, and gives at most three Sonnet
`swarm-worker`s disjoint files in separate worktrees; it integrates their branches itself and
calls the neutral `swarm-reconciler` only on a conflict. Two read-only review lenses
(`review-diff`, `review-codebase`) look at the result before a human. S and M issues stay with one
agent (`implement-issue`). One issue is still one branch and one PR, merged by a person (at
the hackathon, its author, once `pr.sh ready` passes); agents never merge. (Amended by
ADR-0010: a swarm issue now ships as a stack of PRs, one layer per task, instead of one
integration branch. Amended by ADR-0012: the review lenses are no longer scoped to the swarm —
every change gets a `review-diff` lens before hand-over, whatever the issue's size.)

The agent definitions live once in `.agents/agents/`, with a `model` alias (`opus`,
`sonnet`, `haiku`). Claude Code reads them through the `.claude/agents` link, Devin CLI reads
`.agents/agents/` directly, and Kiro gets generated copies in `.kiro/agents/` with its own
model ids (`make sync-agents`). The shared memory is `docs/field-guide/index.md`, injected at
session start and changed only through PRs a person merges.

## Alternatives considered
- **An orchestrator script on the Claude Agent SDK**: more control and cost metrics, but it
  needs API keys and works for one tool only.
- **Devin Dynamic Workflows (`workflow.py`)**: native to Devin cloud, but the syntax for
  pinning a child's tier is not documented yet and it serves one tool. Left for later.
- **One agent per issue, no roles**: simplest, and still the rule for S issues, but it gives
  up the cost split and the independent review on larger issues.
- **Large swarms per person**: the sources agree that review, not writing, is the limit; more
  than three workers per person would outpace three human reviewers.

## Consequences
Easier: running several agents on one issue without them deciding the same thing twice;
using cheaper models for most tokens; the same roles in every tool.

Harder: three adapters to keep in step, and each person needs Opus access for the planner
(without it the planner runs on Sonnet and the rest is unchanged).

Enforced by: `scripts/checks/skills_check.py` (agent files are valid),
`scripts/checks/megafile_check.py` (no file past 400 lines), `scripts/checks/decision_refs_check.py`
(cited ADRs exist and stand), `scripts/checks/field_guide_check.py` (the guide stays short),
`scripts/sync_agents.py --check` (Kiro copies are current) and `tests/repo/test_agent_platforms.py`.

Follow-ups: a per-role token report from session transcripts; Devin Dynamic Workflows; a TLA+
model of claiming issues between agents; Kiro hooks once their stdin format is verified.
