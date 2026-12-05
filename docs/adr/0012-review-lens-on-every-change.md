# 0012. Run an independent review lens on every change, not only swarm issues
- Status: Accepted
- Date: 2026-12-04
- Linear: ICK-21

## Context
ADR-0009 gave the repository two read-only review lenses, `review-diff` and `review-codebase`,
and scoped them to the `swarm` skill. Since the swarm is only for L issues (rule 5 of that
skill), S and M issues reach a human with no independent review at all: the agent that wrote
the code is the one that declares it ready.

The evidence ADR-0009 itself relied on points the other way. Cursor's "Agent swarms and the
new economics of models" (2026) lists uncorrelated review lenses among the harness features
that mattered more than the model mix; Cognition's "Multi-agents: what's actually working"
(2026) reports that clean-context reviewers pay off; Anthropic's and Addy Osmani's guidance
both say review, not writing, is the bottleneck. None of that evidence is about issue size.

Observed here, 2026-12-04: a review pass over three freshly written issues (ICK-17, ICK-18,
ICK-19) found that one of them specified `GeoJsonLayer` polygons draped over MapLibre terrain,
which deck.gl's own `MapLibreOverlay` documentation says it does not do ("deck.gl layers are
not draped over MapLibre terrain"); the fix for it ([deck.gl#10758](https://github.com/visgl/deck.gl/issues/10758))
is an open RFC. The agent that wrote the issue was the agent that missed it. An author does not
see their own assumptions, whatever the size of the change.

The cost is asymmetric. A lens is read-only, runs on Sonnet or Opus with no worktree, no
`npm ci` and no branch, and two lenses run in parallel. A `swarm-worker`, by contrast, needs
its own working copy and setup, which is why the L threshold for the swarm itself is worth
keeping.

One constraint shapes how this is invoked: Devin CLI's default instruction to its agents is not
to use subagents unless a person explicitly asks. A rule that lives only in a skill would
therefore be skipped by default.

## Decision
We will run an independent review lens on every change before handing it to a human, whatever
the issue's size. `implement-issue` gains a review step before its hand-over: run
`review-diff` against the branch and its acceptance criteria, fix what it finds (red-first
when a finding is a bug), and put what is left in the PR body for the human. L issues keep the
two lenses the `swarm` skill already runs, one `review-diff` per layer plus
`review-codebase` over the result.

We will keep the swarm's L threshold unchanged: S and M issues are still built by one agent
with `implement-issue`. Only the review changes, not who writes the code.

We will state in `AGENTS.md` that invoking the review lens is part of the definition of done,
so the instruction reaches every tool and overrides Devin CLI's default of not using subagents
unprompted. The lens definitions in `.agents/agents/` stop describing themselves as parts of
the `swarm` skill, because they now apply to any branch.

## Alternatives considered
- **Leave review to the human**: free for us and already the fallback, but it spends the
  scarcest resource in the team on what a Sonnet lens catches mechanically, and at the
  hackathon three people cannot review everything three agent fleets produce.
- **Use the `review-pr` skill in the same session instead**: cheaper still, but it is the same
  context that wrote the code. The value in the sources is specifically *clean* context; a
  self-review shares the author's blind spots, which is how the deck.gl error survived.
- **Run both lenses on every issue, not one**: more coverage, but `review-codebase` reads the
  whole result on Opus and its value is cross-task contradictions, which only exist once an
  issue is split across workers. For a single-agent S issue it mostly repeats the diff lens.
- **Extend the swarm to S and M so workers write everything**: maximum consistency, but it
  pays worktree setup and a context hand-off on three-file changes, and the sources cap useful
  concurrency at the number of human reviewers, not at the number of issues.

## Consequences
Easier: every PR a human sees has been read by something that did not write it; the lens
profiles become general tools rather than swarm internals.

Harder: one more step before hand-over on small issues, and a second opinion that sometimes
disagrees without being right — rule 8 of the `swarm` skill still holds, a lens never edits and
unresolved findings go to the human rather than being argued away.

Measured, 2026-12-04, by running a lens both in the foreground and in the background under
Devin CLI and asking it to report its own tool access. Two results, neither the one expected:

- **A subagent has no shell**, foreground or background, whatever the `tools:` line of its file
  in `.agents/agents/` says: it gets read and search only. The lens therefore cannot run
  `git diff` itself, so the caller pastes the diff and the changed paths into the prompt. Both
  `implement-issue` and `review-diff` now say so. A lens left to guess at what changed reviews
  the files it happens to open, which is how a reviewer misses a deletion.
- **`.devin/config.json` permissions do not reach subagents.** The main session is denied
  `.env` (verified in ICK-16), but a lens read it on the first try, in the foreground and in
  the background alike. The deny rules protect the agent, not the agents it spawns. Hard rule 4
  says no agent reads `.env`; today only the top-level one is held to it. Tracked separately —
  this ADR does not fix it, and nobody should assume a subagent is sandboxed by that file.

Enforced by: review (`review-pr`), the hand-over checklist in `AGENTS.md` §5, and
`scripts/checks/skills_check.py` for the agent definitions. Nothing mechanical can prove a lens
ran, so this one rests on the skill and the checklist.
