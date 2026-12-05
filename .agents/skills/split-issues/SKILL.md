---
name: split-issues
description: Split a shaped Linear project (epic) into small, independently shippable Linear issues with acceptance criteria, order and dependencies. Use after shape-epic, or when asked to "break this down", "create the tickets" or "plan the work".
---

# Split an epic into Linear issues

## Steps

1. Read the project: Linear MCP `get_project` (or `list_projects` to find it). Read the
   ADRs it references in `docs/adr/`.
2. **Find the walking skeleton first**: the thinnest end-to-end slice (UI → API → DB) that
   demos something real. It is issue #1. Everything else thickens it.
3. Split into issues that each fit **one PR, a few hours of work, one reviewer**. Prefer
   vertical slices (a thin feature through every layer) over horizontal ones ("all models").
4. Each issue description:

   ```markdown
   ## Why
   One line linking to the project goal.
   ## Acceptance
   - [ ] Checkable statements. For a bug: the reproduction steps and the expected result.
   ## Decisions
   ADRs this issue follows (`ADR-0003`), and design questions it answers. Two issues never
   answer the same question: settle it here, in one issue, or in an ADR first.
   ## Shared files
   Files other issues also touch (router registration, models, generated API types,
   migrations). Empty for a pure vertical slice.
   ## Notes
   Files likely touched, size (S/M/L in agent time, as in the `swarm` skill), open questions.
   ```

   Size decides how the issue is built: S and M with `implement-issue`, L with `swarm`.

5. Split by vertical feature, one person per feature, so files stay disjoint. Shared
   contracts (API schema, data models, the walking skeleton's registration points) go in
   one early issue with a single owner; feature issues are `blocked by` it.
6. Mark order with `blocks`/`blocked by` relations and dependencies in the description
   only when there is a real one. Parallel work is the point when several agents build at once.
7. Show the list (title, one-line why, size S/M/L, dependencies) and get a yes.
8. Before creating, `list_issues` with each title's keywords to avoid duplicates. Then
   `save_issue` for each (team, project, title, description, labels such as `bug`/`feature`).
9. Reply with the issue identifiers in build order.

## Rules

- An issue nobody can verify is not ready: rewrite its acceptance criteria.
- Spikes (research with a time box) are issues too, with the question they answer.
- L-sized issues get split again.
