# 0001. Record architecture decisions
- Status: Accepted
- Date: 2026-11-29

## Context
Agents and people both make design choices quickly. Without a record, the next session
re-argues a settled question or silently reverses it.

## Decision
We will record every decision that is expensive to reverse as an ADR in `docs/adr/`, from
`template.md`, numbered in sequence. An ADR is never edited after it is Accepted except for
its Status line; a changed decision is a new ADR that supersedes the old one.

## Alternatives considered
- **Decisions in Linear comments only**: not versioned with the code, invisible to agents.
- **A single DECISIONS.md**: merge conflicts, no stable numbers to cite.

## Consequences
`scripts/checks/adr_index.py` validates headers and keeps `README.md`'s index current (CI job
`contracts`). The `adr` skill writes new ones.
