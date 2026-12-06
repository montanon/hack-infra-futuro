# Hand-off: a proposed demo spine, one ST5 thread through three parties (2026-12-05 23:59)

> **A proposal, not an instruction.** This hand-off is a suggestion and a reference for the team to discuss, adapt or reject. Nothing in it is decided. The Linear issues it names are a possible breakdown, not assigned work.

## State

**No code changed.** This hand-off records a proposal from one working session. The full version is Linear issue **HIF-87** (project P-HIF-1): the rationale, the facts to get right, a draft 90-second script, and the objections judges are likely to raise.

## Open PRs and issues

| PR / issue | State | What is left |
|---|---|---|
| PR #81 (this file) | Open | A person merges it into `seba` |
| HIF-87 | Backlog, unassigned | The team decides whether to take the proposal up |
| HIF-88 | Backlog | Pick three real ST5 threads; recount the script's figures (30 min) |
| HIF-89 | Backlog | The `st5-threads.json` fixture, built by a script from the corpus gold CSVs (1–2 h) |
| HIF-90 | Backlog | Kernel endpoint: allowed moves for a state and an actor, with `legal_source` (1 h) |
| HIF-91 | Backlog | Thread panel in the project card (ST5 only): role switch, three dated stops (2 h). Agree it first with HIF-51's owner |
| HIF-92 | Backlog | Match a typed worry to labelled rows: one AI call, cached demo worries, keyword fallback (1–2 h) |
| HIF-93 | Backlog | Draft observation from a template; the first thing to cut (1 h) |
| HIF-94 | Backlog | Rehearsal: freeze, cold reads, timed runs, recorded fallback |
| HIF-95 | Todo | A person checks whether the `USUARIO` column in the public seed CSV is personal data |

Suggested order: HIF-88; then HIF-89 and HIF-90 in parallel; then HIF-91 and HIF-92; then HIF-93; then HIF-94.

## Decisions made

None. The section below is a proposal.

## What the proposal says

- **The demo could follow one real question a neighbour asked about Datacenter ST5 (Pudahuel)**, through three roles: vecino, evaluador (SEA or an agency) and titular.
  - Reason: "three journeys" read as "e-SEIA with AI". The three parties never share a surface, so following one thread across them is the novel part (P-HIF-1's problem statement).
- **The case would be ST5, not Kimal.** ST5 is the only case with data for all three roles:
  - citizen threads in the second ICSARA;
  - round-1 observations traced to agency letters where one exists;
  - every Adenda answer labelled;
  - a full dated timeline.

  It is also an urban DIA. Sources on `origin/seba`: `.agents/skills/corpus/seia/benchmark-cases.md`, `gold-st5-*.md`, `gold/st5-*.csv`.
- **It would leave out of the demo:**
  - Kimal;
  - the pre-filing journey (J1);
  - the agent panel;
  - the counterfactual "what if" replay;
  - live chapter retrieval;
  - any Lean explanation beyond one clause.
- **Ideas discussed and dropped in the session, and why:**
  - **Letting a user try illegal moves to show the kernel refusing them.** Users have no reason to break the law; the refusal is a safeguard, not a feature.
  - **Cinematic concept screens.** They were a second product that couldn't ship by the freeze.

## Next steps

1. Discuss HIF-87 as a team and decide whether to take it up.
2. If you do, the first command would be:

   ```
   git show "origin/seba:.agents/skills/corpus/seia/gold/st5-icsara2.csv"
   ```

   Pick the three threads (HIF-88) and post the row ids on HIF-87.

## Traps

- **ST5 is a DIA.** Participation is Ley 19.300 **art. 30 bis, 20 días**, not art. 29 (`participation.md`). That PAC was opened is *inferred* in `benchmark-cases.md`.
- **The kernel does not compute deadlines.** It says who may do what, with the article. Dates come from the Plazos view in `benchmark-cases.md`.
- **Two counts of `unanswered_request` in `gold/st5-icsara2.csv` measure different things.** It labels 9 of the 20 citizen (`pac`) items, and 17 of all 46 round-2 items. State which one you quote.
- **Attribution is partial.** 24 round-1 observations have no agency letter behind them (source `sea` in `st5-attribution.csv`). Adenda answer 32 is a copy of the one before it.
- **Dust is unverified.** A reading of the private ICSARA text in this session found dust only in agency observations, not in citizen threads. It is unverified, and the public corpus does not show it. Check `data/seia` before choosing a demo worry.
- **Every label is model-labelled with no human review.** The repo's rules ask that the demo say so.
- **Letters stay out.** The repo's rules (ADR-0014) keep PAC request letters and agency letters out. ICSARA and DIA text from `data/seia` also stays out of the public repository unless a person agrees.
