---
name: adr
description: Write an Architecture Decision Record in docs/adr/ for a decision that is expensive to reverse (a library, a data model, a protocol, a boundary). Use when a choice between options is made, when someone asks "why did we do X", or when a rule needs changing.
---

# Write an ADR

## When

Write one when reversing the choice would cost more than a day: a framework or library, a
schema shape, an API contract, a security boundary, a rule in `.agents/rules/`. Not for
naming, formatting or anything a linter decides.

## Steps

1. Next number: the highest `docs/adr/NNNN-*.md` plus one.
2. Copy [the template](../../../docs/adr/template.md) to `docs/adr/NNNN-kebab-title.md`.
3. Fill it: context as facts with links, the decision in "we will" form, at least two real
   alternatives with why not, and consequences, including **which check enforces it**.
   When the facts or the alternatives are not already known, run `research-first` (deep
   level) first; its brief becomes the Context and Alternatives sections.
4. Status `Proposed` while discussed; `Accepted` once the team agrees.
5. Regenerate the index: `make adr-index`. CI fails if it is stale.
6. If it replaces an earlier ADR: set the old one's Status line to `Superseded by NNNN`
   (the only edit allowed to an accepted ADR), and say so in the new one's context.
7. Link the ADR in the Linear issue or project that needed it (`save_comment`).

## Rules

- One decision per ADR. Short beats complete: one page.
- Never rewrite an accepted ADR's reasoning; supersede it.
