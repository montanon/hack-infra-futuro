# 0006. Track work in Linear: projects for epics, issues for tasks
- Status: Accepted
- Date: 2026-11-29

## Context
Agents need a single place to read what to build and to report progress, and people need to
see it without reading transcripts.

## Decision
We will shape each epic as a Linear project (goal, scope, acceptance) and split it into issues
small enough for one PR each. Branches use Linear's branch name for the issue; PR bodies
carry `Fixes TEAM-123` so Linear links and closes the issue. Agents use the Linear MCP server
declared in `.mcp.json`, each person with their own account.

## Alternatives considered
- **GitHub Issues**: weaker planning views; the team already works in Linear.
- **A TODO file**: no assignment, no status, no history.

## Consequences
Skills `shape-epic`, `split-issues`, `implement-issue` and `ship` read and write Linear. No
token is committed: the Linear MCP uses each person's OAuth sign-in.
